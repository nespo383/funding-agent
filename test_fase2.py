#!/usr/bin/env python3
"""
test_fase2.py
Test Fase 2: Entry Engine
"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# File di test
TEST_STATE_FILE = "data/test_state.json"


def cleanup():
    """Pulisce file di test"""
    test_file = Path(TEST_STATE_FILE)
    if test_file.exists():
        test_file.unlink()


async def test_momentum_calculation():
    """Test calcolo momentum"""
    print("=" * 60)
    print("TEST 1: Calcolo Momentum")
    print("=" * 60)
    
    from engines.entry import EntryEngine
    
    engine = EntryEngine()
    
    # Simula price history con time.time() reale
    import time
    now = time.time()
    
    # Prezzo che sale del 2% in 5 minuti
    engine._price_history['TEST'] = [
        (now - 290, 100.0),  # ~5 min fa: $100
        (now - 200, 101.0),
        (now - 100, 101.5),
        (now - 1, 102.0),   # ~Ora: $102
    ]
    
    momentum = engine.get_momentum_5m('TEST')
    print(f"  Price history: $100 → $102 (5min)")
    print(f"  Momentum: {momentum*100:.2f}%")
    
    # Tolleranza per timing
    if momentum and momentum > 0.015:  # Almeno +1.5%
        print("  ✅ Momentum calcolato correttamente")
    else:
        print(f"  ❌ Momentum troppo basso o None")
        return False
    
    print()
    return True


async def test_limit_offset():
    """Test calcolo offset limit"""
    print("=" * 60)
    print("TEST 2: Offset Limit Price")
    print("=" * 60)
    
    from engines.entry import EntryEngine
    
    engine = EntryEngine()
    
    test_cases = [
        (0.020, "Pump violento +2%", -0.0060),
        (0.008, "Trend forte +0.8%", -0.0035),
        (-0.020, "Dump violento -2%", -0.0010),
        (-0.008, "Trend ribassista", -0.0020),
        (0.002, "Range laterale", -0.0008),
        (None, "No momentum", -0.0020),
    ]
    
    all_ok = True
    for momentum, desc, expected in test_cases:
        offset = engine.calculate_limit_offset(momentum)
        status = "✅" if offset == expected else "❌"
        print(f"  {status} {desc}: offset = {offset*100:.2f}%")
        if offset != expected:
            all_ok = False
    
    print()
    return all_ok


async def test_limit_price():
    """Test calcolo prezzo limit"""
    print("=" * 60)
    print("TEST 3: Calcolo Limit Price")
    print("=" * 60)
    
    from engines.entry import EntryEngine
    
    engine = EntryEngine()
    
    mark = 1000.0
    momentum = 0.001  # Range → offset -0.08%
    
    long_limit = engine.calculate_limit_price(mark, 'long', momentum)
    short_limit = engine.calculate_limit_price(mark, 'short', momentum)
    
    print(f"  Mark price: ${mark}")
    print(f"  Momentum: {momentum*100:.2f}% (range)")
    print(f"  LONG limit: ${long_limit:.2f} (sotto mark)")
    print(f"  SHORT limit: ${short_limit:.2f} (sopra mark)")
    
    # Long dovrebbe essere sotto mark, short sopra
    if long_limit < mark and short_limit > mark:
        print("  ✅ Limit prices corretti")
    else:
        print("  ❌ Limit prices errati")
        return False
    
    print()
    return True


async def test_signal_generation():
    """Test generazione segnali"""
    print("=" * 60)
    print("TEST 4: Generazione Segnali")
    print("=" * 60)
    
    from config import settings
    from engines import get_entry_engine, reset_entry_engine
    from core import reset_state_manager
    
    # Reset per test pulito
    reset_entry_engine()
    reset_state_manager()
    
    engine = get_entry_engine()
    
    print(f"  Soglie entry:")
    print(f"    LONG:  FR ≤ {settings.ENTRY_SHORT_THRESHOLD*100:.2f}%/h")
    print(f"    SHORT: FR ≥ {settings.ENTRY_LONG_THRESHOLD*100:.2f}%/h")
    print(f"    OI min: ${settings.MIN_OI/1e6:.1f}M")
    print()
    
    # Scan segnali reali da Hyperliquid
    signals = await engine.scan_signals()
    
    print(f"  Segnali trovati: {len(signals)}")
    
    if signals:
        print(f"\n  Top 5 segnali:")
        for i, s in enumerate(signals[:5], 1):
            print(f"    {i}. {s}")
        print("  ✅ Segnali generati")
    else:
        print("  ⚠️ Nessun segnale (normale se mercato calmo)")
    
    print()
    return True


async def test_paper_entry():
    """Test paper trading entry"""
    print("=" * 60)
    print("TEST 5: Paper Trading Entry")
    print("=" * 60)
    
    from config import settings
    from engines import get_entry_engine
    from engines.entry import EntrySignal
    from core import get_state_manager
    
    engine = get_entry_engine()
    state = get_state_manager()
    
    # Verifica paper mode
    print(f"  Live mode: {settings.LIVE_MODE}")
    
    if settings.LIVE_MODE:
        print("  ⚠️ Live mode attivo - skip paper test")
        return True
    
    # Crea segnale di test
    test_signal = EntrySignal(
        coin="TEST",
        side="long",
        funding_rate_1h=-0.0020,
        mark_price=100.0,
        open_interest_usd=5000000,
        leverage=10.0,
        size=25.0,  # $250 margin * 10x / $100
        margin=250.0,
        limit_price=99.92,
        stop_loss_price=97.12,
        take_profit_price=111.90
    )
    
    print(f"  Segnale test: {test_signal}")
    
    # Esegui paper entry
    result = await engine.execute_entry(test_signal)
    
    print(f"  Success: {result.success}")
    print(f"  Message: {result.message}")
    
    if result.success:
        print(f"  Filled @ ${result.filled_price:.2f}")
        
        # Verifica trade salvato
        trades = state.get_all_trades()
        if any(t.coin == "TEST" for t in trades):
            print("  ✅ Trade salvato in state")
        else:
            print("  ❌ Trade non salvato")
            return False
    else:
        print("  ❌ Entry fallita")
        return False
    
    print()
    return True


async def test_full_process():
    """Test processo completo"""
    print("=" * 60)
    print("TEST 6: Processo Completo")
    print("=" * 60)
    
    from engines import get_entry_engine
    from core import get_state_manager
    
    engine = get_entry_engine()
    state = get_state_manager()
    
    positions_before = state.count_positions()['total']
    print(f"  Posizioni prima: {positions_before}")
    
    # Esegui processo
    results = await engine.process()
    
    positions_after = state.count_positions()['total']
    print(f"  Posizioni dopo: {positions_after}")
    print(f"  Entries eseguite: {len(results)}")
    
    for r in results:
        status = "✅" if r.success else "❌"
        print(f"    {status} {r.message}")
    
    print("  ✅ Processo completato")
    print()
    return True


async def test_cleanup():
    """Cleanup"""
    print("=" * 60)
    print("CLEANUP")
    print("=" * 60)
    
    from core import get_state_manager
    
    state = get_state_manager()
    
    # Rimuovi trade di test
    state.remove_trade("TEST", "long")
    
    # Rimuovi tutti i trade attivi
    for trade in state.get_all_trades().copy():
        state.remove_trade(trade.coin, trade.side)
    
    print(f"  Trade rimanenti: {len(state.get_all_trades())}")
    
    cleanup()
    print("  ✅ Cleanup completato")
    print()
    return True


async def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 2")
    print("=" * 60)
    print()
    
    tests = [
        test_momentum_calculation,
        test_limit_offset,
        test_limit_price,
        test_signal_generation,
        test_paper_entry,
        test_full_process,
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
        print("\n✅ FASE 2 COMPLETATA CON SUCCESSO!")
        print("\nProssimo step: Fase 3 - Exit Engine")
    
    return passed == len(tests)


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
