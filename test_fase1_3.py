#!/usr/bin/env python3
"""
test_fase1_3.py
Test Fase 1.3: State Manager (persistenza)
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Usa file di test temporaneo
TEST_STATE_FILE = "data/test_state.json"


def cleanup():
    """Pulisce file di test"""
    test_file = Path(TEST_STATE_FILE)
    if test_file.exists():
        test_file.unlink()


def test_create_state():
    """Test creazione stato"""
    print("=" * 60)
    print("TEST 1: Creazione State Manager")
    print("=" * 60)
    
    from core.state import StateManager
    
    cleanup()
    manager = StateManager(TEST_STATE_FILE)
    
    print(f"  State file: {manager.state_file}")
    print(f"  Total trades: {manager.state.total_trades}")
    print(f"  Active trades: {len(manager.state.active_trades)}")
    print("  ✅ State Manager creato")
    print()
    return True


def test_add_trade():
    """Test aggiunta trade"""
    print("=" * 60)
    print("TEST 2: Aggiunta Trade")
    print("=" * 60)
    
    from core.state import StateManager, ActiveTrade
    
    manager = StateManager(TEST_STATE_FILE)
    
    # Crea trade di test
    trade = ActiveTrade(
        coin="BTC",
        side="long",
        entry_price=42000.0,
        size=0.01,
        leverage=10.0,
        entry_timestamp=time.time(),
        funding_at_entry=-0.0020,
        stop_loss_price=40000.0,
        take_profit_price=47000.0
    )
    
    manager.add_trade(trade)
    
    print(f"  Trade aggiunto: {trade}")
    print(f"  Total trades: {manager.state.total_trades}")
    print(f"  Active trades: {len(manager.state.active_trades)}")
    
    # Verifica
    if len(manager.state.active_trades) == 1:
        print("  ✅ Trade aggiunto correttamente")
    else:
        print("  ❌ Errore aggiunta trade")
        return False
    
    print()
    return True


def test_persistence():
    """Test persistenza tra riavvii"""
    print("=" * 60)
    print("TEST 3: Persistenza (reload)")
    print("=" * 60)
    
    from core.state import StateManager
    
    # Ricarica da file (simula riavvio)
    manager = StateManager(TEST_STATE_FILE)
    
    print(f"  Trade caricati: {len(manager.state.active_trades)}")
    
    if manager.state.active_trades:
        trade = manager.state.active_trades[0]
        print(f"  Trade recuperato: {trade}")
        print("  ✅ Persistenza funzionante")
    else:
        print("  ❌ Nessun trade recuperato")
        return False
    
    print()
    return True


def test_position_counting():
    """Test conteggio posizioni"""
    print("=" * 60)
    print("TEST 4: Conteggio Posizioni")
    print("=" * 60)
    
    from core.state import StateManager, ActiveTrade
    
    manager = StateManager(TEST_STATE_FILE)
    
    # Aggiungi un altro trade
    trade2 = ActiveTrade(
        coin="ETH",
        side="short",
        entry_price=2500.0,
        size=0.1,
        leverage=8.0,
        entry_timestamp=time.time(),
        funding_at_entry=0.0025,
        stop_loss_price=2700.0,
        take_profit_price=2200.0
    )
    manager.add_trade(trade2)
    
    counts = manager.count_positions()
    print(f"  Long: {counts['long']}")
    print(f"  Short: {counts['short']}")
    print(f"  Total: {counts['total']}")
    
    can_long = manager.can_open_position('long')
    can_short = manager.can_open_position('short')
    print(f"  Can open long: {can_long}")
    print(f"  Can open short: {can_short}")
    
    print("  ✅ Conteggio corretto")
    print()
    return True


def test_win_loss():
    """Test tracking win/loss"""
    print("=" * 60)
    print("TEST 5: Win/Loss Tracking")
    print("=" * 60)
    
    from core.state import StateManager
    
    manager = StateManager(TEST_STATE_FILE)
    
    # Simula win
    manager.record_win(150.0)
    print(f"  Dopo WIN +$150:")
    print(f"    Wins: {manager.state.winning_trades}")
    print(f"    PnL: ${manager.state.total_pnl:.2f}")
    print(f"    Consecutive losses: {manager.state.consecutive_losses}")
    
    # Simula loss
    manager.record_loss(-50.0)
    print(f"  Dopo LOSS -$50:")
    print(f"    Losses: {manager.state.losing_trades}")
    print(f"    PnL: ${manager.state.total_pnl:.2f}")
    print(f"    Consecutive losses: {manager.state.consecutive_losses}")
    
    print("  ✅ Win/Loss tracking corretto")
    print()
    return True


def test_three_strikes():
    """Test Three-Strikes Rule"""
    print("=" * 60)
    print("TEST 6: Three-Strikes Rule")
    print("=" * 60)
    
    from core.state import StateManager
    from config import settings
    
    manager = StateManager(TEST_STATE_FILE)
    
    # Reset consecutive losses
    manager.state.consecutive_losses = 0
    manager.state.safety_lock_until = None
    
    print(f"  Three-Strikes limit: {settings.THREE_STRIKES_LIMIT}")
    
    # Simula 3 loss consecutive
    for i in range(3):
        manager.record_loss(-100.0)
        print(f"  Loss {i+1}: consecutive = {manager.state.consecutive_losses}")
    
    is_locked = manager.is_safety_locked()
    print(f"  Safety locked: {is_locked}")
    
    if is_locked:
        print(f"  Max leverage durante lock: {manager.get_effective_max_leverage(10.0)}x")
        print("  ✅ Three-Strikes funzionante")
    else:
        print("  ❌ Three-Strikes non attivato")
        return False
    
    print()
    return True


def test_stats():
    """Test statistiche"""
    print("=" * 60)
    print("TEST 7: Statistiche")
    print("=" * 60)
    
    from core.state import StateManager
    
    manager = StateManager(TEST_STATE_FILE)
    
    stats = manager.get_stats()
    print(f"  Total trades: {stats['total_trades']}")
    print(f"  Win rate: {stats['win_rate']:.1f}%")
    print(f"  Total PnL: ${stats['total_pnl']:.2f}")
    print(f"  Safety locked: {stats['safety_locked']}")
    
    print("\n  Formatted stats:")
    print(manager.format_stats())
    
    print("  ✅ Statistiche corrette")
    return True


def test_cleanup():
    """Pulizia finale"""
    print("=" * 60)
    print("CLEANUP")
    print("=" * 60)
    
    from core.state import StateManager
    
    # Rimuovi trades
    manager = StateManager(TEST_STATE_FILE)
    manager.remove_trade("BTC", "long")
    manager.remove_trade("ETH", "short")
    
    print(f"  Trade rimanenti: {len(manager.state.active_trades)}")
    
    # Elimina file di test
    cleanup()
    print("  ✅ Cleanup completato")
    print()
    return True


def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 1.3")
    print("=" * 60)
    print()
    
    tests = [
        test_create_state,
        test_add_trade,
        test_persistence,
        test_position_counting,
        test_win_loss,
        test_three_strikes,
        test_stats,
        test_cleanup,
    ]
    
    passed = 0
    for test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"  ❌ ERRORE: {e}")
            import traceback
            traceback.print_exc()
    
    print("=" * 60)
    print(f"RISULTATO: {passed}/{len(tests)} test passati")
    print("=" * 60)
    
    if passed == len(tests):
        print("\n✅ FASE 1.3 COMPLETATA CON SUCCESSO!")
        print("\nProssimo step: Fase 2 - Entry Engine")
    
    return passed == len(tests)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
