#!/usr/bin/env python3
"""
main.py
Funding Agent v2.0 - Main Loop
"""

import sys
import signal
import asyncio
import argparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config import settings, constants
from core import get_state_manager
from engines import get_entry_engine, get_exit_engine
from exchange import get_client, close_client
from telegram import get_bot, close_bot
from utils import logger

log = logger.get_logger("funding_agent.main")


class FundingAgent:
    """Main bot class"""
    
    def __init__(self):
        self.running = False
        self.paused = False
        
        # Components
        self.state = get_state_manager()
        self.entry_engine = get_entry_engine()
        self.exit_engine = get_exit_engine()
        self.client = get_client()
        self.bot = get_bot()
        
        # Register commands
        self._register_commands()
        
        log.info("FundingAgent initialized")
    
    def _register_commands(self):
        """Registra comandi Telegram"""
        self.bot.register_command('start', self._cmd_start)
        self.bot.register_command('help', self._cmd_help)
        self.bot.register_command('status', self._cmd_status)
        self.bot.register_command('positions', self._cmd_positions)
        self.bot.register_command('stats', self._cmd_stats)
        self.bot.register_command('balance', self._cmd_balance)
        self.bot.register_command('pause', self._cmd_pause)
        self.bot.register_command('resume', self._cmd_resume)
        self.bot.register_command('close', self._cmd_close)
        self.bot.register_command('closeall', self._cmd_closeall)
    
    # ============================================
    # TELEGRAM COMMANDS
    # ============================================
    async def _cmd_start(self, args):
        await self._cmd_help(args)
    
    async def _cmd_help(self, args):
        text = """📋 *COMANDI DISPONIBILI*

/status - Stato bot
/positions - Posizioni attive
/stats - Statistiche
/balance - Bilancio
/pause - Pausa bot
/resume - Riprendi bot
/close COIN - Chiudi posizione
/closeall - Chiudi tutte"""
        await self.bot.send_message(text)
    
    async def _cmd_status(self, args):
        mode = "🔴 LIVE" if settings.LIVE_MODE else "🟢 PAPER"
        style = "🎰 DEGEN" if settings.DEGEN_MODE else "🛡️ SAFETY"
        status = "⏸️ PAUSED" if self.paused else "▶️ RUNNING"
        lock = "🔒 LOCKED" if self.state.is_safety_locked() else "🔓 OK"
        positions = self.state.count_positions()
        
        text = f"""📊 *BOT STATUS*

Status: {status}
Mode: {mode} | {style}
Safety Lock: {lock}

Positions: {positions['total']}/{settings.MAX_POSITIONS}
├ Long: {positions['long']}
└ Short: {positions['short']}"""
        await self.bot.send_message(text)
    
    async def _cmd_positions(self, args):
        trades = self.state.get_all_trades()
        
        if not trades:
            await self.bot.send_message("📭 Nessuna posizione attiva")
            return
        
        text = f"📊 *POSIZIONI ATTIVE* ({len(trades)})\n\n"
        
        for t in trades:
            emoji = "🟢" if t.side == "long" else "🔴"
            age = t.get_age_hours()
            text += f"{emoji} *{t.coin}* {t.side.upper()}\n"
            text += f"   Entry: ${t.entry_price:.4f} | {t.leverage}x\n"
            text += f"   Age: {age:.1f}h\n\n"
        
        await self.bot.send_message(text)
    
    async def _cmd_stats(self, args):
        stats = self.state.get_stats()
        
        text = f"""📈 *STATISTICHE*

Total Trades: {stats['total_trades']}
Win Rate: {stats['win_rate']:.1f}%
PnL: *${stats['total_pnl']:.2f}*

Wins: {stats['winning_trades']}
Losses: {stats['losing_trades']}
Streak Losses: {stats['consecutive_losses']}

Degen Eligible: {'✅' if stats['degen_eligible'] else '❌'}"""
        await self.bot.send_message(text)
    
    async def _cmd_balance(self, args):
        margin_used = len(self.state.get_all_trades()) * settings.MARGIN_PER_TRADE
        available = settings.TOTAL_CAPITAL - margin_used
        
        text = f"""💰 *BALANCE*

Total Capital: ${settings.TOTAL_CAPITAL:.0f}
Margin Used: ${margin_used:.0f}
Available: ${available:.0f}
PnL: ${self.state.state.total_pnl:.2f}"""
        await self.bot.send_message(text)
    
    async def _cmd_pause(self, args):
        self.paused = True
        await self.bot.send_message("⏸️ Bot in pausa. Usa /resume per riprendere.")
    
    async def _cmd_resume(self, args):
        self.paused = False
        await self.bot.send_message("▶️ Bot ripreso!")
    
    async def _cmd_close(self, args):
        if not args:
            await self.bot.send_message("❌ Uso: /close COIN")
            return
        
        coin = args[0].upper()
        result = await self.exit_engine.close_position(coin)
        
        if result.success:
            await self.bot.send_message(f"✅ Chiusa posizione {coin}")
        else:
            await self.bot.send_message(f"❌ {result.message}")
    
    async def _cmd_closeall(self, args):
        results = await self.exit_engine.close_all()
        
        if results:
            closed = sum(1 for r in results if r.success)
            await self.bot.send_message(f"✅ Chiuse {closed} posizioni")
        else:
            await self.bot.send_message("📭 Nessuna posizione da chiudere")
    
    # ============================================
    # MAIN LOOPS
    # ============================================
    async def funding_scan_loop(self):
        """Loop scan funding rates"""
        log.info("Funding scan loop started")
        
        while self.running:
            try:
                if not self.paused:
                    results = await self.entry_engine.process()
                    
                    for r in results:
                        if r.success and r.signal:
                            s = r.signal
                            await self.bot.send_entry_alert(
                                coin=s.coin,
                                side=s.side,
                                price=r.filled_price,
                                leverage=s.leverage,
                                funding=s.funding_rate_1h,
                                sl=s.stop_loss_price,
                                tp=s.take_profit_price
                            )
                
            except Exception as e:
                log.error(f"Funding scan error: {e}")
            
            await asyncio.sleep(settings.FUNDING_POLL_INTERVAL)
    
    async def position_check_loop(self):
        """Loop check posizioni"""
        log.info("Position check loop started")
        
        while self.running:
            try:
                if not self.paused:
                    results = await self.exit_engine.process()
                    
                    for r in results:
                        if r.success and r.signal:
                            s = r.signal
                            
                            # Check Three-Strikes
                            if self.state.is_safety_locked() and s.pnl_usd < 0:
                                if self.state.state.consecutive_losses == settings.THREE_STRIKES_LIMIT:
                                    await self.bot.send_three_strikes_alert()
                            
                            await self.bot.send_exit_alert(
                                coin=s.trade.coin,
                                side=s.trade.side,
                                reason=s.reason.value,
                                entry_price=s.trade.entry_price,
                                exit_price=r.exit_price,
                                pnl_usd=s.pnl_usd,
                                pnl_pct=s.pnl_pct
                            )
                
            except Exception as e:
                log.error(f"Position check error: {e}")
            
            await asyncio.sleep(settings.POSITION_CHECK_INTERVAL)
    
    async def telegram_loop(self):
        """Loop polling Telegram"""
        await self.bot.start_polling()
    
    # ============================================
    # LIFECYCLE
    # ============================================
    async def start(self):
        """Avvia il bot"""
        log.info("=" * 50)
        log.info(f"FUNDING AGENT v{constants.VERSION} STARTING")
        log.info("=" * 50)
        
        # Valida config
        errors = settings.validate()
        if errors and settings.LIVE_MODE:
            for e in errors:
                log.error(f"Config error: {e}")
            return False
        
        # Print summary
        settings.print_summary()
        
        # Mode
        mode = "LIVE" if settings.LIVE_MODE else "PAPER"
        if settings.DEGEN_MODE:
            mode += " DEGEN"
        
        # Send startup alert
        positions = self.state.count_positions()['total']
        await self.bot.send_startup_alert(mode, positions)
        
        self.running = True
        
        # Start loops
        tasks = [
            asyncio.create_task(self.funding_scan_loop()),
            asyncio.create_task(self.position_check_loop()),
            asyncio.create_task(self.telegram_loop()),
        ]
        
        log.info("All loops started")
        
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            log.info("Tasks cancelled")
        
        return True
    
    async def stop(self):
        """Ferma il bot"""
        log.info("Stopping bot...")
        self.running = False
        self.bot.stop_polling()
        
        await close_client()
        await close_bot()
        
        log.info("Bot stopped")


# ============================================
# SIGNAL HANDLERS
# ============================================
def setup_signal_handlers(agent: FundingAgent, loop: asyncio.AbstractEventLoop):
    """Setup signal handlers per shutdown graceful"""
    
    def handle_signal(signum, frame):
        log.info(f"Received signal {signum}")
        asyncio.run_coroutine_threadsafe(agent.stop(), loop)
    
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)


# ============================================
# MAIN
# ============================================
async def main():
    parser = argparse.ArgumentParser(description='Funding Agent v2.0')
    parser.add_argument('--paper', action='store_true', help='Force paper trading')
    parser.add_argument('--status', action='store_true', help='Show status and exit')
    args = parser.parse_args()
    
    if args.paper:
        settings.LIVE_MODE = False
    
    if args.status:
        state = get_state_manager()
        settings.print_summary()
        print(state.format_stats())
        return
    
    agent = FundingAgent()
    
    # Setup signal handlers
    loop = asyncio.get_event_loop()
    setup_signal_handlers(agent, loop)
    
    try:
        await agent.start()
    except KeyboardInterrupt:
        log.info("Keyboard interrupt")
    finally:
        await agent.stop()


if __name__ == "__main__":
    asyncio.run(main())
