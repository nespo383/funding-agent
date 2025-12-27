#!/usr/bin/env python3
"""
test_fase1_1.py
Test Fase 1.1: Connessione Hyperliquid (solo lettura)
"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


async def test_connection():
    """Test connessione API"""
    print("=" * 60)
    print("TEST 1: Connessione API Hyperliquid")
    print("=" * 60)
    
    from exchange import get_client, close_client
    
    client = get_client()
    print(f"  API URL: {client.api_url}")
    
    # Test fetch
    data = await client.get_all_funding_rates()
    
    if data:
        print(f"  ✅ Connessione OK - {len(data)} assets trovati")
    else:
        print("  ❌ Nessun dato ricevuto")
        return False
    
    await close_client()
    print()
    return True


async def test_funding_rates():
    """Test fetch funding rates"""
    print("=" * 60)
    print("TEST 2: Funding Rates")
    print("=" * 60)
    
    from exchange import get_client, close_client
    
    client = get_client()
    data = await client.get_all_funding_rates()
    
    # Ordina per funding rate
    sorted_data = sorted(data, key=lambda x: x.funding_rate_1h, reverse=True)
    
    print("\n  📈 TOP 5 Funding POSITIVI (opportunità SHORT):")
    for d in sorted_data[:5]:
        print(f"    {d}")
    
    print("\n  📉 TOP 5 Funding NEGATIVI (opportunità LONG):")
    for d in sorted_data[-5:]:
        print(f"    {d}")
    
    await close_client()
    print()
    return True


async def test_entry_signals():
    """Test filtro segnali entry"""
    print("=" * 60)
    print("TEST 3: Segnali Entry (filtrati)")
    print("=" * 60)
    
    from config import settings
    from exchange import get_client, close_client
    
    print(f"  Soglie configurate:")
    print(f"    LONG:  funding ≤ {settings.ENTRY_SHORT_THRESHOLD*100:.2f}%/h")
    print(f"    SHORT: funding ≥ {settings.ENTRY_LONG_THRESHOLD*100:.2f}%/h")
    print(f"    OI min: ${settings.MIN_OI/1e6:.1f}M")
    print()
    
    client = get_client()
    data = await client.get_all_funding_rates()
    signals = client.filter_entry_signals(data)
    
    if signals:
        print(f"  ✅ {len(signals)} segnali trovati:\n")
        for s in signals[:10]:  # Max 10
            print(f"    {s}")
        if len(signals) > 10:
            print(f"    ... e altri {len(signals) - 10}")
    else:
        print("  ⚠️ Nessun segnale entry al momento (normale se mercato calmo)")
    
    await close_client()
    print()
    return True


async def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 1.1")
    print("=" * 60)
    print()
    
    tests = [
        test_connection,
        test_funding_rates,
        test_entry_signals,
    ]
    
    passed = 0
    for test_func in tests:
        try:
            if await test_func():
                passed += 1
        except Exception as e:
            print(f"  ❌ ERRORE: {e}")
    
    print("=" * 60)
    print(f"RISULTATO: {passed}/{len(tests)} test passati")
    print("=" * 60)
    
    if passed == len(tests):
        print("\n✅ FASE 1.1 COMPLETATA CON SUCCESSO!")
        print("\nProssimo step: Fase 1.2 - Telegram base")
    
    return passed == len(tests)


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
