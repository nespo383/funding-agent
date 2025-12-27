"""
config/settings.py
Parametri da .env con helper functions.
"""

import os
from pathlib import Path
from typing import Dict, List, Tuple
from dotenv import load_dotenv

from .constants import HL_MAINNET_API, HL_TESTNET_API

# Load .env
_PROJECT_ROOT = Path(__file__).parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)
else:
    load_dotenv()


# ============================================
# PARSERS
# ============================================
def _parse_leverage_map(raw: str) -> Dict[int, float]:
    result = {}
    if not raw:
        return result
    for pair in raw.split(','):
        if ':' in pair:
            k, v = pair.split(':')
            result[int(k.strip())] = float(v.strip())
    return result


def _parse_price_map(raw: str) -> List[Tuple[float, float]]:
    result = []
    if not raw:
        return result
    for pair in raw.split(','):
        if ':' in pair:
            k, v = pair.split(':')
            result.append((float(k.strip()), float(v.strip())))
    return sorted(result, key=lambda x: x[0])


# ============================================
# CREDENTIALS
# ============================================
HL_WALLET_ADDRESS: str = os.getenv('HL_WALLET_ADDRESS', '')
HL_PRIVATE_KEY: str = os.getenv('HL_PRIVATE_KEY', '')
HL_TESTNET: bool = os.getenv('HL_TESTNET', '1') == '1'
HL_API_URL: str = HL_TESTNET_API if HL_TESTNET else HL_MAINNET_API

TELEGRAM_BOT_TOKEN: str = os.getenv('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_ID: str = os.getenv('TELEGRAM_CHAT_ID', '')


# ============================================
# MODALITÀ
# ============================================
LIVE_MODE: bool = os.getenv('LIVE_MODE', '0') == '1'
DEGEN_MODE: bool = os.getenv('DEGEN_MODE', '0') == '1'


# ============================================
# CAPITALE
# ============================================
TOTAL_CAPITAL: float = float(os.getenv('TOTAL_CAPITAL', '1000'))
MARGIN_PER_TRADE: float = float(os.getenv('MARGIN_PER_TRADE', '250'))
MAX_POSITIONS: int = int(os.getenv('MAX_POSITIONS', '4'))
MAX_LONG_SHORT_RATIO: int = int(os.getenv('MAX_LONG_SHORT_RATIO', '3'))


# ============================================
# SOGLIE ENTRY
# ============================================
ENTRY_LONG_THRESHOLD: float = float(os.getenv('ENTRY_LONG_THRESHOLD', '0.0017'))
ENTRY_SHORT_THRESHOLD: float = float(os.getenv('ENTRY_SHORT_THRESHOLD', '-0.0015'))
MIN_OI: float = float(os.getenv('MIN_OI', '1500000'))


# ============================================
# LEVA DINAMICA
# ============================================
LEVERAGE_BY_TRADES_SAFETY = _parse_leverage_map(os.getenv('LEVERAGE_BY_TRADES_SAFETY', '1:10,2:9,3:7,4:5'))
LEVERAGE_BY_TRADES_DEGEN = _parse_leverage_map(os.getenv('LEVERAGE_BY_TRADES_DEGEN', '1:12,2:11,3:9,4:7'))
LEVERAGE_BY_PRICE_SAFETY = _parse_price_map(os.getenv('LEVERAGE_BY_PRICE_SAFETY', '0.30:5,2.00:6,10.00:7,999999:8'))
LEVERAGE_BY_PRICE_DEGEN = _parse_price_map(os.getenv('LEVERAGE_BY_PRICE_DEGEN', '0.30:7,2.00:8,10.00:9,999999:10'))


# ============================================
# STOP LOSS / TAKE PROFIT
# ============================================
STOP_LOSS_BY_PRICE = _parse_price_map(os.getenv('STOP_LOSS_BY_PRICE', '0.30:2.8,2.00:3.3,10.00:3.8,999999:4.5'))
TAKE_PROFIT_SAFETY: float = float(os.getenv('TAKE_PROFIT_SAFETY', '12.0'))
TAKE_PROFIT_DEGEN: float = float(os.getenv('TAKE_PROFIT_DEGEN', '15.0'))


# ============================================
# EXIT CONDITIONS
# ============================================
EXIT_FUNDING_MIN_SAFETY: float = float(os.getenv('EXIT_FUNDING_MIN_SAFETY', '0.0010'))
EXIT_FUNDING_MIN_DEGEN: float = float(os.getenv('EXIT_FUNDING_MIN_DEGEN', '0.0008'))
HARD_TIMEOUT_HOURS_SAFETY: int = int(os.getenv('HARD_TIMEOUT_HOURS_SAFETY', '48'))
HARD_TIMEOUT_HOURS_DEGEN: int = int(os.getenv('HARD_TIMEOUT_HOURS_DEGEN', '60'))


# ============================================
# ORDER EXECUTION
# ============================================
LIMIT_ORDER_TIMEOUT_SAFETY: int = int(os.getenv('LIMIT_ORDER_TIMEOUT_SAFETY', '90'))
LIMIT_ORDER_TIMEOUT_DEGEN: int = int(os.getenv('LIMIT_ORDER_TIMEOUT_DEGEN', '120'))
MAX_ORDER_ATTEMPTS_SAFETY: int = int(os.getenv('MAX_ORDER_ATTEMPTS_SAFETY', '3'))
MAX_ORDER_ATTEMPTS_DEGEN: int = int(os.getenv('MAX_ORDER_ATTEMPTS_DEGEN', '4'))


# ============================================
# THREE-STRIKES
# ============================================
THREE_STRIKES_LIMIT: int = int(os.getenv('THREE_STRIKES_LIMIT', '3'))
SAFETY_LOCK_DAYS: int = int(os.getenv('SAFETY_LOCK_DAYS', '30'))
SAFETY_LOCK_MAX_LEVERAGE: float = float(os.getenv('SAFETY_LOCK_MAX_LEVERAGE', '5'))


# ============================================
# POLLING
# ============================================
FUNDING_POLL_INTERVAL: int = int(os.getenv('FUNDING_POLL_INTERVAL', '60'))
POSITION_CHECK_INTERVAL: int = int(os.getenv('POSITION_CHECK_INTERVAL', '30'))
MOMENTUM_WINDOW_MINUTES: int = int(os.getenv('MOMENTUM_WINDOW_MINUTES', '5'))


# ============================================
# LOGGING
# ============================================
LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
LOG_FILE: str = os.getenv('LOG_FILE', 'logs/funding_agent.log')
STATE_FILE: str = os.getenv('STATE_FILE', 'data/state.json')


# ============================================
# HELPER FUNCTIONS
# ============================================
def get_leverage_by_trades(open_trades: int) -> float:
    leverage_map = LEVERAGE_BY_TRADES_DEGEN if DEGEN_MODE else LEVERAGE_BY_TRADES_SAFETY
    key = open_trades + 1
    if key in leverage_map:
        return leverage_map[key]
    return leverage_map.get(max(leverage_map.keys()), 5.0)


def get_max_leverage_by_price(token_price: float) -> float:
    price_map = LEVERAGE_BY_PRICE_DEGEN if DEGEN_MODE else LEVERAGE_BY_PRICE_SAFETY
    for max_price, max_lev in price_map:
        if token_price <= max_price:
            return max_lev
    return price_map[-1][1] if price_map else 5.0


def get_stop_loss_pct(token_price: float) -> float:
    for max_price, sl_pct in STOP_LOSS_BY_PRICE:
        if token_price <= max_price:
            return sl_pct / 100.0
    return STOP_LOSS_BY_PRICE[-1][1] / 100.0 if STOP_LOSS_BY_PRICE else 0.045


def get_take_profit_pct() -> float:
    tp = TAKE_PROFIT_DEGEN if DEGEN_MODE else TAKE_PROFIT_SAFETY
    return tp / 100.0


def get_exit_funding_min() -> float:
    return EXIT_FUNDING_MIN_DEGEN if DEGEN_MODE else EXIT_FUNDING_MIN_SAFETY


def get_hard_timeout_hours() -> int:
    return HARD_TIMEOUT_HOURS_DEGEN if DEGEN_MODE else HARD_TIMEOUT_HOURS_SAFETY


def get_limit_order_timeout() -> int:
    return LIMIT_ORDER_TIMEOUT_DEGEN if DEGEN_MODE else LIMIT_ORDER_TIMEOUT_SAFETY


def get_max_order_attempts() -> int:
    return MAX_ORDER_ATTEMPTS_DEGEN if DEGEN_MODE else MAX_ORDER_ATTEMPTS_SAFETY


def calculate_final_leverage(open_trades: int, token_price: float) -> float:
    lev_by_trades = get_leverage_by_trades(open_trades)
    lev_by_price = get_max_leverage_by_price(token_price)
    return min(lev_by_trades, lev_by_price)


def validate() -> List[str]:
    errors = []
    if LIVE_MODE:
        if not HL_WALLET_ADDRESS or not HL_WALLET_ADDRESS.startswith('0x'):
            errors.append("HL_WALLET_ADDRESS mancante o invalido")
        if not HL_PRIVATE_KEY or len(HL_PRIVATE_KEY) < 64:
            errors.append("HL_PRIVATE_KEY mancante o invalido")
    if not TELEGRAM_BOT_TOKEN:
        errors.append("TELEGRAM_BOT_TOKEN mancante")
    if not TELEGRAM_CHAT_ID:
        errors.append("TELEGRAM_CHAT_ID mancante")
    if MARGIN_PER_TRADE * MAX_POSITIONS > TOTAL_CAPITAL:
        errors.append(f"MARGIN_PER_TRADE × MAX_POSITIONS supera TOTAL_CAPITAL")
    return errors


def print_summary():
    mode = "🔴 LIVE" if LIVE_MODE else "🟢 PAPER"
    style = "🎰 DEGEN" if DEGEN_MODE else "🛡️ SAFETY"
    network = "TESTNET" if HL_TESTNET else "MAINNET"
    
    print(f"""
╔══════════════════════════════════════════════════════════╗
║           FUNDING AGENT v2.0 - CONFIGURATION             ║
╠══════════════════════════════════════════════════════════╣
║ Mode: {mode} | Style: {style} | Network: {network}
║ Capital: ${TOTAL_CAPITAL:.0f} | Margin/Trade: ${MARGIN_PER_TRADE:.0f}
║ Max Positions: {MAX_POSITIONS} | Long/Short Ratio: {MAX_LONG_SHORT_RATIO}:1
╠══════════════════════════════════════════════════════════╣
║ Entry LONG: ≥ {ENTRY_LONG_THRESHOLD*100:.2f}%/h | SHORT: ≤ {ENTRY_SHORT_THRESHOLD*100:.2f}%/h
║ Min OI: ${MIN_OI/1e6:.1f}M
╚══════════════════════════════════════════════════════════╝
""")
