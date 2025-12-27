#!/usr/bin/env python3
"""
test_fase4.py
Test Fase 4: Main Loop + Telegram Integration

⚠️ Richiede .env con TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID
"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def cleanup():
    """Pulisce file di test"""
    test_file = Path("data/state.json")
    if test_file.exists():
        test_file.unlink()


async def test_telegram_alerts():
    """Test alert Telegram"""
    print("=" * 60)
    print("TEST 1: Telegram Alerts")
    print("=" * 60)
    
    from config import settings
    
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
        print("  ⚠️ Telegram non configurato, skip test")
        print()
        return True
    
    from telegram import get_bot, close_bot
    
    bot = get_bot()
    
    # Test entry alert
    print("  Invio entry alert...")
    await bot.send_entry_alert(
        coin="TEST",
        side="long",
        price=100.0,
        leverage=10.0,
        funding=-0.0025,
        sl=97.0,
        tp=112.0
    )
    
    # Test exit alert
    print("  Invio exit alert...")
    await bot.send_exit_alert(
        coin="TEST",
        side="long",
        reason="take_profit",
        entry_price=100.0,
        exit_price=112.0,
        pnl_usd=30.0,
        pnl_pct=12.0
    )
    
    await close_bot()
    
    print("  ✅ Alert inviati! Controlla Telegram.")
    print()
    return True


async def test_commands_registration():
    """Test registrazione comandi"""
    print("=" * 60)
    print("TEST 2: Registrazione Comandi")
    print("=" * 60)
    
    from main import FundingAgent
    
    agent = FundingAgent()
    
    expected_commands = [
        'start', 'help', 'status', 'positions',
        'stats', 'balance', 'pause', 'resume',
        'close', 'closeall'
    ]
    
    registered = list(agent.bot._commands.keys())
    
    print(f"  Comandi registrati: {len(registered)}")
    
    all_found = True
    for cmd in expected_commands:
        if cmd in registered:
            print(f"    ✅ /{cmd}")
        else:
            print(f"    ❌ /{cmd} mancante")
            all_found = False
    
    if all_found:
        print("  ✅ Tutti i comandi registrati")
    
    print()
    return all_found


async def test_status_command():
    """Test comando status"""
    print("=" * 60)
    print("TEST 3: Comando /status")
    print("=" * 60)
    
    from config import settings
    
    if not settings.TELEGRAM_BOT_TOKEN:
        print("  ⚠️ Telegram non configurato, skip")
        print()
        return True
    
    from main import FundingAgent
    
    agent = FundingAgent()
    
    print("  Eseguo /status...")
    await agent._cmd_status([])
    
    print("  ✅ Controlla Telegram per il messaggio")
    print()
    return True


async def test_positions_command():
    """Test comando positions"""
    print("=" * 60)
    print("TEST 4: Comando /positions")
    print("=" * 60)
    
    from config import settings
    from core import get_state_manager, ActiveTrade
    import time
    
    if not settings.TELEGRAM_BOT_TOKEN:
        print("  ⚠️ Telegram non configurato, skip")
        print()
        return True
    
    from main import FundingAgent
    
    # Aggiungi trade di test
    state = get_state_manager()
    trade = ActiveTrade(
        coin="BTCTEST",
        side="long",
        entry_price=42000.0,
        size=0.01,
        leverage=10.0,
        entry_timestamp=time.time() - 3600,  # 1h fa
        funding_at_entry=-0.002,
        stop_loss_price=40000.0,
        take_profit_price=47000.0
    )
    state.add_trade(trade)
    
    agent = FundingAgent()
    
    print("  Eseguo /positions...")
    await agent._cmd_positions([])
    
    # Cleanup
    state.remove_trade("BTCTEST", "long")
    
    print("  ✅ Controlla Telegram per il messaggio")
    print()
    return True


async def test_stats_command():
    """Test comando stats"""
    print("=" * 60)
    print("TEST 5: Comando /stats")
    print("=" * 60)
    
    from config import settings
    
    if not settings.TELEGRAM_BOT_TOKEN:
        print("  ⚠️ Telegram non configurato, skip")
        print()
        return True
    
    from main import FundingAgent
    
    agent = FundingAgent()
    
    print("  Eseguo /stats...")
    await agent._cmd_stats([])
    
    print("  ✅ Controlla Telegram per il messaggio")
    print()
    return True


async def test_pause_resume():
    """Test pause/resume"""
    print("=" * 60)
    print("TEST 6: Pause/Resume")
    print("=" * 60)
    
    from main import FundingAgent
    
    agent = FundingAgent()
    
    print(f"  Stato iniziale paused: {agent.paused}")
    
    await agent._cmd_pause([])
    print(f"  Dopo /pause: {agent.paused}")
    
    if not agent.paused:
        print("  ❌ Pause non funziona")
        return False
    
    await agent._cmd_resume([])
    print(f"  Dopo /resume: {agent.paused}")
    
    if agent.paused:
        print("  ❌ Resume non funziona")
        return False
    
    print("  ✅ Pause/Resume funzionanti")
    print()
    return True


async def test_main_initialization():
    """Test inizializzazione main"""
    print("=" * 60)
    print("TEST 7: Inizializzazione Bot")
    print("=" * 60)
    
    from main import FundingAgent
    
    agent = FundingAgent()
    
    print(f"  State manager: {'✅' if agent.state else '❌'}")
    print(f"  Entry engine: {'✅' if agent.entry_engine else '❌'}")
    print(f"  Exit engine: {'✅' if agent.exit_engine else '❌'}")
    print(f"  HL client: {'✅' if agent.client else '❌'}")
    print(f"  TG bot: {'✅' if agent.bot else '❌'}")
    
    all_ok = all([
        agent.state,
        agent.entry_engine,
        agent.exit_engine,
        agent.client,
        agent.bot
    ])
    
    if all_ok:
        print("  ✅ Tutti i componenti inizializzati")
    
    print()
    return all_ok


async def test_cleanup():
    """Cleanup"""
    print("=" * 60)
    print("CLEANUP")
    print("=" * 60)
    
    from telegram import close_bot
    from exchange import close_client
    
    await close_bot()
    await close_client()
    
    cleanup()
    print("  ✅ Cleanup completato")
    print()
    return True


async def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 4")
    print("=" * 60)
    print()
    
    tests = [
        test_telegram_alerts,
        test_commands_registration,
        test_status_command,
        test_positions_command,
        test_stats_command,
        test_pause_resume,
        test_main_initialization,
        test_cleanup,
    ]
    
    passed = 0
    for test_func in tests:
        try:
            if await test_func():
                passed += 1
        except Exception as e:
            print(f"  ❌ ERRORE: {e}")
            import traceback
            traceback.print_exc()
    
    print("=" * 60)
    print(f"RISULTATO: {passed}/{len(tests)} test passati")
    print("=" * 60)
    
    if passed == len(tests):
        print("\n✅ FASE 4 COMPLETATA CON SUCCESSO!")
        print("\n" + "=" * 60)
        print("🎉 FUNDING AGENT v2.0 PRONTO!")
        print("=" * 60)
        print("\nPer avviare il bot:")
        print("  python main.py          # Paper trading")
        print("  python main.py --status # Mostra stato")
        print()
    
    return passed == len(tests)


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
