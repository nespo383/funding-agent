"""
engines/exit.py
Exit Engine - Fase 3: Logica di uscita
"""

import time
import asyncio
from typing import List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from config import settings
from core import get_state_manager, ActiveTrade
from exchange import get_client, FundingData
from utils import logger

log = logger.get_logger("funding_agent.exit")


# ============================================
# EXIT REASONS
# ============================================
class ExitReason(Enum):
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    FUNDING_FLIP = "funding_flip"
    FUNDING_MIN = "funding_below_min"
    TIMEOUT = "hard_timeout"
    MANUAL = "manual"


# ============================================
# DATA STRUCTURES
# ============================================
@dataclass
class ExitSignal:
    """Segnale di exit"""
    trade: ActiveTrade
    reason: ExitReason
    current_price: float
    current_funding: float
    pnl_usd: float
    pnl_pct: float
    
    def __str__(self):
        return (
            f"EXIT {self.trade.side.upper()} {self.trade.coin} | "
            f"Reason: {self.reason.value} | "
            f"PnL: ${self.pnl_usd:+.2f} ({self.pnl_pct:+.1f}%)"
        )


@dataclass
class ExitResult:
    """Risultato di un'uscita"""
    success: bool
    signal: Optional[ExitSignal] = None
    message: str = ""
    exit_price: Optional[float] = None


# ============================================
# EXIT ENGINE
# ============================================
class ExitEngine:
    """Motore di exit per chiusura posizioni"""
    
    def __init__(self):
        self.client = get_client()
        self.state = get_state_manager()
        log.info("ExitEngine initialized")
    
    # ============================================
    # PNL CALCULATION
    # ============================================
    def calculate_pnl(self, trade: ActiveTrade, current_price: float) -> Tuple[float, float]:
        """
        Calcola PnL in USD e percentuale.
        Returns: (pnl_usd, pnl_pct)
        """
        if trade.side == 'long':
            pnl_pct = (current_price - trade.entry_price) / trade.entry_price
        else:
            pnl_pct = (trade.entry_price - current_price) / trade.entry_price
        
        # PnL in USD (considerando leva)
        notional = trade.size * trade.entry_price
        margin = notional / trade.leverage
        pnl_usd = margin * pnl_pct * trade.leverage
        
        return pnl_usd, pnl_pct * 100
    
    # ============================================
    # EXIT CONDITIONS
    # ============================================
    def check_stop_loss(self, trade: ActiveTrade, current_price: float) -> bool:
        """Verifica se stop loss raggiunto"""
        if trade.side == 'long':
            return current_price <= trade.stop_loss_price
        else:
            return current_price >= trade.stop_loss_price
    
    def check_take_profit(self, trade: ActiveTrade, current_price: float) -> bool:
        """Verifica se take profit raggiunto"""
        if trade.side == 'long':
            return current_price >= trade.take_profit_price
        else:
            return current_price <= trade.take_profit_price
    
    def check_funding_flip(self, trade: ActiveTrade, current_funding: float) -> bool:
        """
        Verifica se funding ha cambiato segno.
        - LONG: entrato con funding negativo, esce se positivo
        - SHORT: entrato con funding positivo, esce se negativo
        """
        if trade.side == 'long':
            # Entrato su funding negativo (incassiamo), esce se positivo
            return current_funding > 0
        else:
            # Entrato su funding positivo (incassiamo), esce se negativo
            return current_funding < 0
    
    def check_funding_min(self, trade: ActiveTrade, current_funding: float) -> bool:
        """
        Verifica se funding è sceso sotto soglia minima.
        Il funding deve rimanere abbastanza "interessante".
        """
        min_funding = settings.get_exit_funding_min()
        
        if trade.side == 'long':
            # Per long, vogliamo funding negativo abbastanza grande
            return current_funding > -min_funding
        else:
            # Per short, vogliamo funding positivo abbastanza grande
            return current_funding < min_funding
    
    def check_timeout(self, trade: ActiveTrade) -> bool:
        """Verifica se hard timeout raggiunto"""
        max_hours = settings.get_hard_timeout_hours()
        age_hours = trade.get_age_hours()
        return age_hours >= max_hours
    
    # ============================================
    # SIGNAL GENERATION
    # ============================================
    async def check_exits(self) -> List[ExitSignal]:
        """
        Controlla tutte le posizioni e genera segnali di exit.
        """
        exit_signals = []
        
        # Fetch prezzi e funding attuali
        all_rates = await self.client.get_all_funding_rates()
        
        # Mappa per lookup veloce
        rate_map = {r.coin: r for r in all_rates}
        
        # Controlla ogni trade attivo
        for trade in self.state.get_all_trades():
            signal = self._check_trade(trade, rate_map)
            if signal:
                exit_signals.append(signal)
        
        if exit_signals:
            log.info(f"Exit signals found: {len(exit_signals)}")
        
        return exit_signals
    
    def _check_trade(self, trade: ActiveTrade, rate_map: dict) -> Optional[ExitSignal]:
        """Controlla un singolo trade per condizioni di exit"""
        
        # Ottieni dati correnti
        data = rate_map.get(trade.coin)
        
        if data is None:
            # Coin non trovato, usa prezzo di entry come fallback
            current_price = trade.entry_price
            current_funding = 0.0
            log.warning(f"No data for {trade.coin}, using entry price")
        else:
            current_price = data.mark_price
            current_funding = data.funding_rate_1h
        
        # Calcola PnL
        pnl_usd, pnl_pct = self.calculate_pnl(trade, current_price)
        
        # Check condizioni in ordine di priorità
        reason = None
        
        # 1. Stop Loss (priorità massima)
        if self.check_stop_loss(trade, current_price):
            reason = ExitReason.STOP_LOSS
        
        # 2. Take Profit
        elif self.check_take_profit(trade, current_price):
            reason = ExitReason.TAKE_PROFIT
        
        # 3. Funding Flip
        elif self.check_funding_flip(trade, current_funding):
            reason = ExitReason.FUNDING_FLIP
        
        # 4. Funding sotto minimo
        elif self.check_funding_min(trade, current_funding):
            reason = ExitReason.FUNDING_MIN
        
        # 5. Hard Timeout
        elif self.check_timeout(trade):
            reason = ExitReason.TIMEOUT
        
        if reason:
            return ExitSignal(
                trade=trade,
                reason=reason,
                current_price=current_price,
                current_funding=current_funding,
                pnl_usd=pnl_usd,
                pnl_pct=pnl_pct
            )
        
        return None
    
    # ============================================
    # EXIT EXECUTION
    # ============================================
    async def execute_exit(self, signal: ExitSignal) -> ExitResult:
        """
        Esegue exit (paper trading).
        """
        log.info(f"Executing exit: {signal}")
        
        # Paper trading
        if not settings.LIVE_MODE:
            return await self._paper_execute(signal)
        
        # Live trading (da implementare)
        return ExitResult(
            success=False,
            signal=signal,
            message="Live trading not yet implemented"
        )
    
    async def _paper_execute(self, signal: ExitSignal) -> ExitResult:
        """Esegue exit in paper trading mode"""
        
        # Simula latenza
        await asyncio.sleep(0.3)
        
        trade = signal.trade
        exit_price = signal.current_price
        
        # Rimuovi trade dallo state
        self.state.remove_trade(trade.coin, trade.side)
        
        # Registra win/loss
        if signal.pnl_usd >= 0:
            self.state.record_win(signal.pnl_usd)
            emoji = "✅"
        else:
            self.state.record_loss(signal.pnl_usd)
            emoji = "❌"
        
        log.info(f"{emoji} Paper exit: {trade.coin} {trade.side} | {signal.reason.value} | PnL: ${signal.pnl_usd:+.2f}")
        
        return ExitResult(
            success=True,
            signal=signal,
            message=f"Exit {trade.side.upper()} {trade.coin}: {signal.reason.value}",
            exit_price=exit_price
        )
    
    # ============================================
    # MANUAL EXIT
    # ============================================
    async def close_position(self, coin: str, side: str = None) -> ExitResult:
        """Chiude manualmente una posizione"""
        
        trades = self.state.get_all_trades()
        
        for trade in trades:
            if trade.coin.upper() == coin.upper():
                if side is None or trade.side == side:
                    # Fetch prezzo corrente
                    data = await self.client.get_all_funding_rates()
                    rate_map = {r.coin: r for r in data}
                    
                    current = rate_map.get(trade.coin)
                    current_price = current.mark_price if current else trade.entry_price
                    current_funding = current.funding_rate_1h if current else 0
                    
                    pnl_usd, pnl_pct = self.calculate_pnl(trade, current_price)
                    
                    signal = ExitSignal(
                        trade=trade,
                        reason=ExitReason.MANUAL,
                        current_price=current_price,
                        current_funding=current_funding,
                        pnl_usd=pnl_usd,
                        pnl_pct=pnl_pct
                    )
                    
                    return await self.execute_exit(signal)
        
        return ExitResult(
            success=False,
            message=f"Position not found: {coin}"
        )
    
    async def close_all(self) -> List[ExitResult]:
        """Chiude tutte le posizioni"""
        results = []
        
        trades = self.state.get_all_trades().copy()
        
        for trade in trades:
            result = await self.close_position(trade.coin, trade.side)
            results.append(result)
        
        return results
    
    # ============================================
    # MAIN PROCESS
    # ============================================
    async def process(self) -> List[ExitResult]:
        """
        Processo principale: check + execute exits.
        """
        results = []
        
        # Check exit signals
        signals = await self.check_exits()
        
        if not signals:
            return results
        
        # Esegui exits
        for signal in signals:
            result = await self.execute_exit(signal)
            results.append(result)
            
            if result.success:
                log.info(f"Exit success: {result.message}")
            else:
                log.warning(f"Exit failed: {result.message}")
        
        return results


# ============================================
# SINGLETON
# ============================================
_engine: Optional[ExitEngine] = None

def get_exit_engine() -> ExitEngine:
    global _engine
    if _engine is None:
        _engine = ExitEngine()
    return _engine

def reset_exit_engine():
    global _engine
    _engine = None
