# Funding Agent v2.0

Automated funding rate arbitrage bot for Hyperliquid.

## Features

- 🔄 Automated funding rate monitoring
- 📊 Dynamic leverage management
- 🛡️ Three-Strikes safety system
- 📱 Telegram alerts & commands
- 📈 Paper & Live trading modes

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
nano .env  # Edit with your credentials

# 3. Run tests
python test_fase4.py

# 4. Start bot
python main.py
```

## Configuration (.env)

```env
# Hyperliquid
HL_WALLET_ADDRESS=0x...
HL_PRIVATE_KEY=...
HL_TESTNET=1

# Telegram
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

# Mode
LIVE_MODE=0        # 0=paper, 1=live
DEGEN_MODE=0       # 0=safety, 1=degen

# Capital
TOTAL_CAPITAL=1000
MARGIN_PER_TRADE=250
MAX_POSITIONS=4
```

## Telegram Commands

| Command | Description |
|---------|-------------|
| `/status` | Bot status |
| `/positions` | Active positions |
| `/stats` | Trading statistics |
| `/balance` | Account balance |
| `/pause` | Pause bot |
| `/resume` | Resume bot |
| `/close COIN` | Close position |
| `/closeall` | Close all |

## Architecture

```
funding_agent/
├── config/          # Settings & constants
├── core/            # State management
├── engines/         # Entry & Exit logic
├── exchange/        # Hyperliquid client
├── telegram/        # Bot & alerts
├── utils/           # Logger
└── main.py          # Main loop
```

## Trading Logic

### Entry Conditions
- Funding ≥ +0.17%/h → SHORT
- Funding ≤ -0.15%/h → LONG
- Open Interest ≥ $1.5M

### Exit Conditions (priority order)
1. Stop Loss
2. Take Profit (+12%/+15%)
3. Funding Flip
4. Funding Below Min
5. Hard Timeout (48h/60h)

### Risk Management
- Dynamic leverage by # trades
- Dynamic leverage by price tier
- Three-Strikes Rule (3 consecutive losses → 30 day safety lock)
- Max 4 positions, 3:1 long/short ratio

## License

MIT
