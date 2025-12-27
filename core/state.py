"""
core/state.py
State Manager - Fase 1.3: Persistenza stato
"""

import os
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field

from config import settings
from utils import logger

log = logger.get_logger("funding_agent.state")


# ============================================
# DATA CLASSES
# ============================================
@dataclass
class ActiveTrade:
    """Rappresenta un trade attivo"""
    coin: str
    side: str  # 'long' o 'short'
    entry_price: float
    size: float
    leverage: float
    entry_timestamp: float
    funding_at_entry: float
    stop_loss_price: float
    take_profit_price: float
    order_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ActiveTrade':
        return cls(**data)
    
    def get_age_hours(self) -> float:
        """Età del trade in ore"""
        return (time.time() - self.entry_timestamp) / 3600
    
    def __str__(self):
        age = self.get_age_hours()
        return f"{self.side.upper()} {self.coin} @ ${self.entry_price:.4f} | {self.leverage}x | {age:.1f}h"


@dataclass
class BotState:
    """Stato completo del bot"""
    # Trade attivi
    active_trades: List[ActiveTrade] = field(default_factory=list)
    
    # Three-Strikes
    consecutive_losses: int = 0
    last_loss_timestamp: Optional[float] = None
    safety_lock_until: Optional[float] = None
    
    # Statistiche
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    total_pnl: float = 0.0
    
    # Degen eligibility
    degen_eligible: bool = False
    
    # Metadata
    last_update: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict:
        return {
            'active_trades': [t.to_dict() for t in self.active_trades],
            'consecutive_losses': self.consecutive_losses,
            'last_loss_timestamp': self.last_loss_timestamp,
            'safety_lock_until': self.safety_lock_until,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'total_pnl': self.total_pnl,
            'degen_eligible': self.degen_eligible,
            'last_update': self.last_update
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'BotState':
        trades = [ActiveTrade.from_dict(t) for t in data.get('active_trades', [])]
        return cls(
            active_trades=trades,
            consecutive_losses=data.get('consecutive_losses', 0),
            last_loss_timestamp=data.get('last_loss_timestamp'),
            safety_lock_until=data.get('safety_lock_until'),
            total_trades=data.get('total_trades', 0),
            winning_trades=data.get('winning_trades', 0),
            losing_trades=data.get('losing_trades', 0),
            total_pnl=data.get('total_pnl', 0.0),
            degen_eligible=data.get('degen_eligible', False),
            last_update=data.get('last_update', time.time())
        )


# ============================================
# STATE MANAGER
# ============================================
class StateManager:
    """Gestisce lo stato persistente del bot"""
    
    def __init__(self, state_file: str = None):
        self.state_file = Path(state_file or settings.STATE_FILE)
        self.state = self._load()
        log.info(f"StateManager initialized | File: {self.state_file}")
    
    def _load(self) -> BotState:
        """Carica stato da file o crea nuovo"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    data = json.load(f)
                log.info(f"State loaded from {self.state_file}")
                return BotState.from_dict(data)
            except Exception as e:
                log.warning(f"Error loading state: {e}. Creating new.")
        return BotState()
    
    def save(self):
        """Salva stato su file"""
        self.state.last_update = time.time()
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_file, 'w') as f:
                json.dump(self.state.to_dict(), f, indent=2)
            log.debug("State saved")
        except Exception as e:
            log.error(f"Error saving state: {e}")
    
    # ============================================
    # TRADE MANAGEMENT
    # ============================================
    def add_trade(self, trade: ActiveTrade):
        """Aggiunge un trade attivo"""
        self.state.active_trades.append(trade)
        self.state.total_trades += 1
        self.save()
        log.info(f"Trade added: {trade}")
    
    def remove_trade(self, coin: str, side: str) -> Optional[ActiveTrade]:
        """Rimuove e ritorna un trade"""
        for i, t in enumerate(self.state.active_trades):
            if t.coin.upper() == coin.upper() and t.side == side:
                trade = self.state.active_trades.pop(i)
                self.save()
                log.info(f"Trade removed: {trade}")
                return trade
        return None
    
    def get_trade(self, coin: str, side: str) -> Optional[ActiveTrade]:
        """Ottiene un trade specifico"""
        for t in self.state.active_trades:
            if t.coin.upper() == coin.upper() and t.side == side:
                return t
        return None
    
    def get_all_trades(self) -> List[ActiveTrade]:
        """Ritorna tutti i trade attivi"""
        return self.state.active_trades.copy()
    
    def count_positions(self) -> Dict[str, int]:
        """Conta posizioni per tipo"""
        longs = sum(1 for t in self.state.active_trades if t.side == 'long')
        shorts = sum(1 for t in self.state.active_trades if t.side == 'short')
        return {'long': longs, 'short': shorts, 'total': longs + shorts}
    
    def can_open_position(self, side: str) -> bool:
        """Verifica se possiamo aprire una nuova posizione"""
        counts = self.count_positions()
        
        # Max positions
        if counts['total'] >= settings.MAX_POSITIONS:
            return False
        
        # Long/short ratio (max 3:1)
        if side == 'long':
            max_longs = min(settings.MAX_POSITIONS - 1, settings.MAX_LONG_SHORT_RATIO)
            if counts['long'] >= max_longs:
                return False
        
        return True
    
    # ============================================
    # WIN/LOSS TRACKING
    # ============================================
    def record_win(self, pnl: float):
        """Registra un trade vincente"""
        self.state.winning_trades += 1
        self.state.total_pnl += pnl
        self.state.consecutive_losses = 0
        
        # Check Degen eligibility (50 wins)
        if self.state.winning_trades >= 50 and not self.state.degen_eligible:
            self.state.degen_eligible = True
            log.info("🎰 DEGEN MODE UNLOCKED! (50 wins)")
        
        self.save()
        log.info(f"WIN recorded: +${pnl:.2f}")
    
    def record_loss(self, pnl: float):
        """Registra un trade perdente"""
        self.state.losing_trades += 1
        self.state.total_pnl += pnl  # pnl è negativo
        self.state.consecutive_losses += 1
        self.state.last_loss_timestamp = time.time()
        
        # Three-Strikes check
        if self.state.consecutive_losses >= settings.THREE_STRIKES_LIMIT:
            lock_days = settings.SAFETY_LOCK_DAYS
            self.state.safety_lock_until = time.time() + (lock_days * 24 * 3600)
            log.warning(f"⚠️ THREE-STRIKES! Safety lock for {lock_days} days")
        
        self.save()
        log.info(f"LOSS recorded: ${pnl:.2f}")
    
    def is_safety_locked(self) -> bool:
        """Verifica se bot è in safety lock"""
        if self.state.safety_lock_until is None:
            return False
        return time.time() < self.state.safety_lock_until
    
    def get_effective_max_leverage(self, base_leverage: float) -> float:
        """Ritorna leva effettiva considerando safety lock"""
        if self.is_safety_locked():
            return min(base_leverage, settings.SAFETY_LOCK_MAX_LEVERAGE)
        return base_leverage
    
    # ============================================
    # STATISTICS
    # ============================================
    def get_stats(self) -> Dict[str, Any]:
        """Ritorna statistiche"""
        win_rate = 0.0
        if self.state.total_trades > 0:
            win_rate = (self.state.winning_trades / self.state.total_trades) * 100
        
        return {
            'total_trades': self.state.total_trades,
            'winning_trades': self.state.winning_trades,
            'losing_trades': self.state.losing_trades,
            'win_rate': win_rate,
            'total_pnl': self.state.total_pnl,
            'consecutive_losses': self.state.consecutive_losses,
            'safety_locked': self.is_safety_locked(),
            'degen_eligible': self.state.degen_eligible,
            'active_positions': self.count_positions()['total']
        }
    
    def format_stats(self) -> str:
        """Formatta statistiche per display"""
        stats = self.get_stats()
        lock_status = "🔒 LOCKED" if stats['safety_locked'] else "🔓 OK"
        degen_status = "✅" if stats['degen_eligible'] else "❌"
        
        return f"""
📊 FUNDING AGENT STATS

Trades: {stats['total_trades']} totali
Win Rate: {stats['win_rate']:.1f}%
PnL Totale: ${stats['total_pnl']:.2f}

Vincite: {stats['winning_trades']} | Perdite: {stats['losing_trades']}
Streak Perdite: {stats['consecutive_losses']}

Safety Lock: {lock_status}
Degen Eligible: {degen_status}
Posizioni Aperte: {stats['active_positions']}/{settings.MAX_POSITIONS}
"""


# ============================================
# SINGLETON
# ============================================
_manager: Optional[StateManager] = None

def get_state_manager() -> StateManager:
    global _manager
    if _manager is None:
        _manager = StateManager()
    return _manager

def reset_state_manager():
    """Reset per testing"""
    global _manager
    _manager = None
