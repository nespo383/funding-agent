"""
engines/entry.py
Entry Engine - Fase 2: Logica di entry
"""

import time
import asyncio
from typing import List, Optional, Tuple
from dataclasses import dataclass

from config import settings
from core import get_state_manager, ActiveTrade
from exchange import get_client, FundingData
from utils import logger

log = logger.get_logger("funding_agent.entry")


# ============================================
# DATA STRUCTURES
# ============================================
@dataclass
class EntrySignal:
    """Segnale di entry pronto per esecuzione"""
    coin: str
    side: str  # 'long' o 'short'
    funding_rate_1h: float
    mark_price: float
    open_interest_usd: float
    leverage: float
    size: float  # in coin units
    margin: float  # in USD
    limit_price: float
    stop_loss_price: float
    take_profit_price: float
    
    def __str__(self):
        return (
            f"{self.side.upper()} {self.coin} | "
            f"FR: {self.funding_rate_1h*100:+.3f}%/h | "
            f"Lev: {self.leverage}x | "
            f"Limit: ${self.limit_price:.4f}"
        )


@dataclass
class EntryResult:
    """Risultato di un tentativo di entry"""
    success: bool
    signal: Optional[EntrySignal] = None
    message: str = ""
    filled_price: Optional[float] = None
    filled_size: Optional[float] = None


# ============================================
# ENTRY ENGINE
# ============================================
class EntryEngine:
    """Motore di entry per apertura posizioni"""
    
    def __init__(self):
        self.client = get_client()
        self.state = get_state_manager()
        self._price_history = {}  # coin -> [(timestamp, price)]
        log.info("EntryEngine initialized")
    
    # ============================================
    # PRICE HISTORY (per momentum)
    # ============================================
    def update_price_history(self, coin: str, price: float):
        """Aggiorna storico prezzi per calcolo momentum"""
        now = time.time()
        if coin not in self._price_history:
            self._price_history[coin] = []
        
        self._price_history[coin].append((now, price))
        
        # Mantieni solo ultimi 10 minuti
        cutoff = now - 600
        self._price_history[coin] = [
            (ts, p) for ts, p in self._price_history[coin] if ts >= cutoff
        ]
    
    def get_momentum_5m(self, coin: str) -> Optional[float]:
        """Calcola momentum ultimi 5 minuti"""
        if coin not in self._price_history:
            return None
        
        history = self._price_history[coin]
        if len(history) < 2:
            return None
        
        now = time.time()
        cutoff = now - 300  # 5 minuti
        
        # Trova prezzo più vecchio nel window
        old_price = None
        for ts, price in history:
            if ts >= cutoff:
                old_price = price
                break
        
        if old_price is None or old_price == 0:
            return None
        
        current_price = history[-1][1]
        return (current_price - old_price) / old_price
    
    # ============================================
    # LIMIT PRICE CALCULATION
    # ============================================
    def calculate_limit_offset(self, momentum: Optional[float]) -> float:
        """
        Calcola offset per limit order basato su momentum.
        Ritorna valore negativo (es. -0.0035 = 0.35% sotto mark)
        """
        if momentum is None:
            return -0.0020  # Default -0.20%
        
        if momentum > 0.015:      # Pump violento +1.5%
            return -0.0060        # -0.60%
        elif momentum > 0.005:    # Trend forte +0.5%
            return -0.0035        # -0.35%
        elif momentum < -0.015:   # Dump violento -1.5%
            return -0.0010        # -0.10% (quasi market)
        elif momentum < -0.005:   # Trend ribassista
            return -0.0020        # -0.20%
        else:                     # Range
            return -0.0008        # -0.08%
    
    def calculate_limit_price(self, mark_price: float, side: str, momentum: Optional[float]) -> float:
        """Calcola prezzo limit ottimale"""
        offset = self.calculate_limit_offset(momentum)
        
        if side == 'long':
            # Per long, limit sotto il mark
            return mark_price * (1 + offset)
        else:
            # Per short, limit sopra il mark
            return mark_price * (1 - offset)
    
    # ============================================
    # SIGNAL GENERATION
    # ============================================
    async def scan_signals(self) -> List[EntrySignal]:
        """
        Scansiona mercato e genera segnali di entry pronti.
        Ritorna lista ordinata per priorità (funding più estremo).
        """
        signals = []
        
        # Fetch funding rates
        all_rates = await self.client.get_all_funding_rates()
        
        # Aggiorna price history
        for data in all_rates:
            self.update_price_history(data.coin, data.mark_price)
        
        # Filtra segnali validi
        filtered = self.client.filter_entry_signals(all_rates)
        
        # Conta posizioni attuali
        positions = self.state.count_positions()
        open_trades = positions['total']
        
        for data in filtered:
            signal = self._create_signal(data, open_trades)
            if signal:
                signals.append(signal)
                open_trades += 1  # Simula apertura per calcolo leva successivo
        
        log.info(f"Scan complete: {len(signals)} signals found")
        return signals
    
    def _create_signal(self, data: FundingData, open_trades: int) -> Optional[EntrySignal]:
        """Crea un EntrySignal da FundingData"""
        
        # Determina side
        if data.funding_rate_1h >= settings.ENTRY_LONG_THRESHOLD:
            side = 'short'
        elif data.funding_rate_1h <= settings.ENTRY_SHORT_THRESHOLD:
            side = 'long'
        else:
            return None
        
        # Verifica se possiamo aprire
        if not self.state.can_open_position(side):
            return None
        
        # Verifica se già abbiamo posizione su questo coin
        if self.state.get_trade(data.coin, side):
            return None
        
        # Calcola leva
        base_leverage = settings.calculate_final_leverage(open_trades, data.mark_price)
        leverage = self.state.get_effective_max_leverage(base_leverage)
        
        # Calcola size
        margin = settings.MARGIN_PER_TRADE
        notional = margin * leverage
        size = notional / data.mark_price
        
        # Calcola limit price
        momentum = self.get_momentum_5m(data.coin)
        limit_price = self.calculate_limit_price(data.mark_price, side, momentum)
        
        # Calcola SL/TP
        sl_pct = settings.get_stop_loss_pct(data.mark_price)
        tp_pct = settings.get_take_profit_pct()
        
        if side == 'long':
            stop_loss = limit_price * (1 - sl_pct)
            take_profit = limit_price * (1 + tp_pct)
        else:
            stop_loss = limit_price * (1 + sl_pct)
            take_profit = limit_price * (1 - tp_pct)
        
        return EntrySignal(
            coin=data.coin,
            side=side,
            funding_rate_1h=data.funding_rate_1h,
            mark_price=data.mark_price,
            open_interest_usd=data.open_interest_usd,
            leverage=leverage,
            size=size,
            margin=margin,
            limit_price=round(limit_price, 6),
            stop_loss_price=round(stop_loss, 6),
            take_profit_price=round(take_profit, 6)
        )
    
    # ============================================
    # ORDER EXECUTION (Paper Trading)
    # ============================================
    async def execute_entry(self, signal: EntrySignal) -> EntryResult:
        """
        Esegue entry (paper trading).
        In futuro: integrazione con Hyperliquid SDK per ordini reali.
        """
        log.info(f"Executing entry: {signal}")
        
        # Paper trading: simula fill immediato al limit price
        if not settings.LIVE_MODE:
            return await self._paper_execute(signal)
        
        # Live trading (da implementare in fasi successive)
        return EntryResult(
            success=False,
            signal=signal,
            message="Live trading not yet implemented"
        )
    
    async def _paper_execute(self, signal: EntrySignal) -> EntryResult:
        """Esegue entry in paper trading mode"""
        
        # Simula latenza ordine
        await asyncio.sleep(0.5)
        
        # Simula fill al limit price
        filled_price = signal.limit_price
        filled_size = signal.size
        
        # Crea trade e salva in state
        trade = ActiveTrade(
            coin=signal.coin,
            side=signal.side,
            entry_price=filled_price,
            size=filled_size,
            leverage=signal.leverage,
            entry_timestamp=time.time(),
            funding_at_entry=signal.funding_rate_1h,
            stop_loss_price=signal.stop_loss_price,
            take_profit_price=signal.take_profit_price,
            order_id=f"paper_{int(time.time()*1000)}"
        )
        
        self.state.add_trade(trade)
        
        log.info(f"✅ Paper entry filled: {signal.coin} {signal.side} @ ${filled_price:.4f}")
        
        return EntryResult(
            success=True,
            signal=signal,
            message=f"Paper entry: {signal.side.upper()} {signal.coin}",
            filled_price=filled_price,
            filled_size=filled_size
        )
    
    # ============================================
    # MAIN PROCESS
    # ============================================
    async def process(self) -> List[EntryResult]:
        """
        Processo principale: scan + execute entries.
        Ritorna lista di risultati.
        """
        results = []
        
        # Check slot disponibili
        positions = self.state.count_positions()
        available = settings.MAX_POSITIONS - positions['total']
        
        if available <= 0:
            log.info(f"No slots available ({positions['total']}/{settings.MAX_POSITIONS})")
            return results
        
        # Scan segnali
        signals = await self.scan_signals()
        
        if not signals:
            log.info("No entry signals found")
            return results
        
        # Esegui entry per segnali disponibili
        for signal in signals[:available]:
            result = await self.execute_entry(signal)
            results.append(result)
            
            if result.success:
                log.info(f"Entry success: {result.message}")
            else:
                log.warning(f"Entry failed: {result.message}")
        
        return results


# ============================================
# SINGLETON
# ============================================
_engine: Optional[EntryEngine] = None

def get_entry_engine() -> EntryEngine:
    global _engine
    if _engine is None:
        _engine = EntryEngine()
    return _engine

def reset_entry_engine():
    global _engine
    _engine = None
