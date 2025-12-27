"""
exchange/hyperliquid.py
Client Hyperliquid - Fase 1.1: Solo lettura
"""

import ssl
import asyncio
import aiohttp
import certifi
from typing import List, Optional, Any
from dataclasses import dataclass

from config import settings
from utils import logger

log = logger.get_logger("funding_agent.exchange")


@dataclass
class FundingData:
    """Dati funding per un asset"""
    coin: str
    funding_rate_1h: float
    mark_price: float
    open_interest_usd: float
    
    def __str__(self):
        direction = "← SHORT" if self.funding_rate_1h > 0 else "← LONG"
        return (
            f"{self.coin}: {self.funding_rate_1h*100:+.4f}%/h | "
            f"${self.mark_price:.4f} | OI: ${self.open_interest_usd/1e6:.2f}M {direction}"
        )


class HyperliquidClient:
    """Client per Hyperliquid API - solo lettura"""
    
    def __init__(self):
        self.api_url = settings.HL_API_URL
        self.ssl_ctx = ssl.create_default_context(cafile=certifi.where())
        self._session: Optional[aiohttp.ClientSession] = None
        log.info(f"HyperliquidClient initialized | API: {self.api_url}")
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(ssl=self.ssl_ctx)
            self._session = aiohttp.ClientSession(connector=connector)
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def _post(self, payload: dict) -> Any:
        session = await self._get_session()
        url = f"{self.api_url}/info"
        try:
            async with session.post(url, json=payload, timeout=20) as resp:
                if resp.status != 200:
                    log.error(f"API error: {resp.status}")
                    return None
                return await resp.json()
        except Exception as e:
            log.error(f"API exception: {e}")
            return None
    
    async def get_all_funding_rates(self) -> List[FundingData]:
        """Ottiene tutti i funding rates"""
        results = []
        
        # 1. Predicted fundings
        pred_data = await self._post({'type': 'predictedFundings'})
        pred_map = {}
        if isinstance(pred_data, list):
            for item in pred_data:
                if not isinstance(item, dict):
                    continue
                coin = (item.get('coin') or '').upper()
                rate = None
                for key in ('fundingRate', 'funding'):
                    if key in item:
                        try:
                            rate = float(item[key])
                            break
                        except:
                            pass
                if coin and rate is not None:
                    if abs(rate) > 1:
                        rate /= 100.0
                    pred_map[coin] = rate / 8.0  # 8h -> 1h
        
        # 2. Meta + contexts
        meta_data = await self._post({'type': 'metaAndAssetCtxs'})
        coin_ctx = {}
        if isinstance(meta_data, list) and len(meta_data) >= 2:
            universe = meta_data[0].get('universe', [])
            ctxs = meta_data[1]
            if isinstance(ctxs, list) and len(ctxs) == len(universe):
                for i, u in enumerate(universe):
                    name = (u.get('name') or u.get('coin') or '').upper()
                    if name and i < len(ctxs):
                        coin_ctx[name] = ctxs[i]
        
        # 3. Combina
        all_coins = set(pred_map.keys()) | set(coin_ctx.keys())
        
        for coin in all_coins:
            funding_1h = pred_map.get(coin)
            ctx = coin_ctx.get(coin, {})
            
            if funding_1h is None and isinstance(ctx, dict):
                val = ctx.get('funding')
                if val is not None:
                    try:
                        v = float(val)
                        if abs(v) > 1:
                            v /= 100.0
                        funding_1h = v
                    except:
                        pass
            
            if funding_1h is None:
                continue
            
            mark_price = None
            for key in ('markPx', 'markPrice', 'mark'):
                if key in ctx:
                    try:
                        mark_price = float(ctx[key])
                        break
                    except:
                        pass
            
            if mark_price is None or mark_price == 0:
                continue
            
            oi = ctx.get('openInterest') or ctx.get('oi')
            try:
                oi_usd = float(oi) * mark_price if oi else 0.0
            except:
                oi_usd = 0.0
            
            results.append(FundingData(
                coin=coin,
                funding_rate_1h=funding_1h,
                mark_price=mark_price,
                open_interest_usd=oi_usd
            ))
        
        log.info(f"Fetched {len(results)} assets with funding data")
        return results
    
    def filter_entry_signals(self, data: List[FundingData]) -> List[FundingData]:
        """Filtra per segnali di entry validi"""
        signals = []
        for d in data:
            if d.open_interest_usd < settings.MIN_OI:
                continue
            if d.funding_rate_1h >= settings.ENTRY_LONG_THRESHOLD:
                signals.append(d)  # SHORT opportunity
            elif d.funding_rate_1h <= settings.ENTRY_SHORT_THRESHOLD:
                signals.append(d)  # LONG opportunity
        signals.sort(key=lambda x: abs(x.funding_rate_1h), reverse=True)
        return signals


_client: Optional[HyperliquidClient] = None

def get_client() -> HyperliquidClient:
    global _client
    if _client is None:
        _client = HyperliquidClient()
    return _client

async def close_client():
    global _client
    if _client:
        await _client.close()
        _client = None
