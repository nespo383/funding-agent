#!/usr/bin/env python3
"""
test_fase1_2.py
Test Fase 1.2: Telegram base

⚠️ PRIMA DI ESEGUIRE:
Crea un file .env con:
    TELEGRAM_BOT_TOKEN=il_tuo_token
    TELEGRAM_CHAT_ID=il_tuo_chat_id
"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


async def test_config():
    """Test configurazione Telegram"""
    print("=" * 60)
    print("TEST 1: Configurazione Telegram")
    print("=" * 60)
    
    from config import settings
    
    has_token = bool(settings.TELEGRAM_BOT_TOKEN)
    has_chat = bool(settings.TELEGRAM_CHAT_ID)
    
    print(f"  Bot Token: {'✅ Configurato' if has_token else '❌ Mancante'}")
    print(f"  Chat ID:   {'✅ Configurato' if has_chat else '❌ Mancante'}")
    
    if not has_token or not has_chat:
        print("\n  ⚠️ Crea un file .env con TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID")
        return False
    
    print()
    return True


async def test_send_message():
    """Test invio messaggio"""
    print("=" * 60)
    print("TEST 2: Invio messaggio di test")
    print("=" * 60)
    
    from telegram import send_message, close_bot
    
    message = "🧪 *TEST FUNDING AGENT v2.0*\n\nSe vedi questo messaggio, Fase 1.2 completata!"
    
    print("  Invio messaggio...")
    success = await send_message(message)
    
    await close_bot()
    
    if success:
        print("  ✅ Messaggio inviato! Controlla Telegram.")
    else:
        print("  ❌ Invio fallito. Verifica token e chat_id.")
    
    print()
    return success


async def test_send_alert():
    """Test invio alert formattato"""
    print("=" * 60)
    print("TEST 3: Invio alert formattato")
    print("=" * 60)
    
    from telegram import send_alert, close_bot
    
    title = "🚀 ALERT TEST"
    body = """Questo è un alert di test.

• Parametro 1: OK
• Parametro 2: OK
• Parametro 3: OK

_Funding Agent v2.0_"""
    
    print("  Invio alert...")
    success = await send_alert(title, body)
    
    await close_bot()
    
    if success:
        print("  ✅ Alert inviato! Controlla Telegram.")
    else:
        print("  ❌ Invio fallito.")
    
    print()
    return success


async def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 1.2")
    print("=" * 60)
    print()
    
    # Test config prima
    config_ok = await test_config()
    
    if not config_ok:
        print("=" * 60)
        print("⚠️ Configura .env prima di continuare")
        print("=" * 60)
        return False
    
    # Test invio
    tests = [
        test_send_message,
        test_send_alert,
    ]
    
    passed = 1  # config già passato
    for test_func in tests:
        try:
            if await test_func():
                passed += 1
        except Exception as e:
            print(f"  ❌ ERRORE: {e}")
    
    total = len(tests) + 1
    
    print("=" * 60)
    print(f"RISULTATO: {passed}/{total} test passati")
    print("=" * 60)
    
    if passed == total:
        print("\n✅ FASE 1.2 COMPLETATA CON SUCCESSO!")
        print("\nProssimo step: Fase 1.3 - State Manager")
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
