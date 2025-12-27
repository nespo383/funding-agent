#!/usr/bin/env python3
"""
test_fase3.py
Test Fase 3: Exit Engine
"""

import sys
import time
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def cleanup():
    """Pulisce file di test"""
    from pathlib import Path
    test_file = Path("data/state.json")
    if test_file.exists():
        test_file.unlink()


async def test_pnl_calculation():
    """Test calcolo PnL"""
    print("=" * 60)
    print("TEST 1: Calcolo PnL")
    print("=" * 60)
    
    from engines.exit import ExitEngine
    from core import ActiveTrade
    
    engine = ExitEngine()
    
    # Trade LONG: entry $100, size 1, leva 10x
    trade_long = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=-0.002,
        stop_loss_price=97.0, take_profit_price=112.0
    )
    
    # Prezzo sale a $105 (+5%)
    pnl_usd, pnl_pct = engine.calculate_pnl(trade_long, 105.0)
    print(f"  LONG: $100 → $105")
    print(f"  PnL: ${pnl_usd:.2f} ({pnl_pct:+.1f}%)")
    
    # Con leva 10x, +5% = +50% sul margine
    # Margine = 100/10 = $10, PnL = $10 * 50% = $5
    if abs(pnl_usd - 5.0) < 0.01:
        print("  ✅ PnL LONG corretto")
    else:
        print(f"  ❌ PnL LONG errato (atteso $5)")
        return False
    
    # Trade SHORT: entry $100, prezzo scende a $95 (+5% profit)
    trade_short = ActiveTrade(
        coin="TEST", side="short", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=0.002,
        stop_loss_price=103.0, take_profit_price=88.0
    )
    
    pnl_usd, pnl_pct = engine.calculate_pnl(trade_short, 95.0)
    print(f"  SHORT: $100 → $95")
    print(f"  PnL: ${pnl_usd:.2f} ({pnl_pct:+.1f}%)")
    
    if abs(pnl_usd - 5.0) < 0.01:
        print("  ✅ PnL SHORT corretto")
    else:
        print(f"  ❌ PnL SHORT errato (atteso $5)")
        return False
    
    print()
    return True


async def test_stop_loss():
    """Test condizione Stop Loss"""
    print("=" * 60)
    print("TEST 2: Stop Loss")
    print("=" * 60)
    
    from engines.exit import ExitEngine
    from core import ActiveTrade
    
    engine = ExitEngine()
    
    # LONG con SL a $97
    trade = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=-0.002,
        stop_loss_price=97.0, take_profit_price=112.0
    )
    
    # Prezzo sopra SL
    hit = engine.check_stop_loss(trade, 98.0)
    print(f"  LONG SL=$97, price=$98: hit={hit}")
    if hit:
        print("  ❌ SL non doveva triggerare")
        return False
    
    # Prezzo sotto SL
    hit = engine.check_stop_loss(trade, 96.0)
    print(f"  LONG SL=$97, price=$96: hit={hit}")
    if not hit:
        print("  ❌ SL doveva triggerare")
        return False
    
    # SHORT con SL a $103
    trade_short = ActiveTrade(
        coin="TEST", side="short", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=0.002,
        stop_loss_price=103.0, take_profit_price=88.0
    )
    
    hit = engine.check_stop_loss(trade_short, 104.0)
    print(f"  SHORT SL=$103, price=$104: hit={hit}")
    if not hit:
        print("  ❌ SL SHORT doveva triggerare")
        return False
    
    print("  ✅ Stop Loss corretto")
    print()
    return True


async def test_take_profit():
    """Test condizione Take Profit"""
    print("=" * 60)
    print("TEST 3: Take Profit")
    print("=" * 60)
    
    from engines.exit import ExitEngine
    from core import ActiveTrade
    
    engine = ExitEngine()
    
    # LONG con TP a $112
    trade = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=-0.002,
        stop_loss_price=97.0, take_profit_price=112.0
    )
    
    hit = engine.check_take_profit(trade, 115.0)
    print(f"  LONG TP=$112, price=$115: hit={hit}")
    if not hit:
        print("  ❌ TP doveva triggerare")
        return False
    
    # SHORT con TP a $88
    trade_short = ActiveTrade(
        coin="TEST", side="short", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=0.002,
        stop_loss_price=103.0, take_profit_price=88.0
    )
    
    hit = engine.check_take_profit(trade_short, 85.0)
    print(f"  SHORT TP=$88, price=$85: hit={hit}")
    if not hit:
        print("  ❌ TP SHORT doveva triggerare")
        return False
    
    print("  ✅ Take Profit corretto")
    print()
    return True


async def test_funding_flip():
    """Test condizione Funding Flip"""
    print("=" * 60)
    print("TEST 4: Funding Flip")
    print("=" * 60)
    
    from engines.exit import ExitEngine
    from core import ActiveTrade
    
    engine = ExitEngine()
    
    # LONG entrato su funding negativo
    trade_long = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), 
        funding_at_entry=-0.002,  # Negativo
        stop_loss_price=97.0, take_profit_price=112.0
    )
    
    # Funding diventa positivo → exit
    flip = engine.check_funding_flip(trade_long, 0.001)
    print(f"  LONG (entry FR=-0.2%/h), current FR=+0.1%/h: flip={flip}")
    if not flip:
        print("  ❌ Funding flip doveva triggerare")
        return False
    
    # SHORT entrato su funding positivo
    trade_short = ActiveTrade(
        coin="TEST", side="short", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), 
        funding_at_entry=0.002,  # Positivo
        stop_loss_price=103.0, take_profit_price=88.0
    )
    
    # Funding diventa negativo → exit
    flip = engine.check_funding_flip(trade_short, -0.001)
    print(f"  SHORT (entry FR=+0.2%/h), current FR=-0.1%/h: flip={flip}")
    if not flip:
        print("  ❌ Funding flip SHORT doveva triggerare")
        return False
    
    print("  ✅ Funding Flip corretto")
    print()
    return True


async def test_timeout():
    """Test condizione Hard Timeout"""
    print("=" * 60)
    print("TEST 5: Hard Timeout")
    print("=" * 60)
    
    from engines.exit import ExitEngine
    from core import ActiveTrade
    from config import settings
    
    engine = ExitEngine()
    
    timeout_hours = settings.get_hard_timeout_hours()
    print(f"  Hard timeout: {timeout_hours}h")
    
    # Trade aperto 2 ore fa → no timeout
    trade_new = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time() - (2 * 3600),
        funding_at_entry=-0.002, stop_loss_price=97.0, take_profit_price=112.0
    )
    
    timeout = engine.check_timeout(trade_new)
    print(f"  Trade 2h old: timeout={timeout}")
    if timeout:
        print("  ❌ Timeout non doveva triggerare")
        return False
    
    # Trade aperto 50 ore fa → timeout
    trade_old = ActiveTrade(
        coin="TEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time() - (50 * 3600),
        funding_at_entry=-0.002, stop_loss_price=97.0, take_profit_price=112.0
    )
    
    timeout = engine.check_timeout(trade_old)
    print(f"  Trade 50h old: timeout={timeout}")
    if not timeout:
        print("  ❌ Timeout doveva triggerare")
        return False
    
    print("  ✅ Timeout corretto")
    print()
    return True


async def test_paper_exit():
    """Test paper trading exit"""
    print("=" * 60)
    print("TEST 6: Paper Exit")
    print("=" * 60)
    
    from engines.exit import ExitEngine, ExitSignal, ExitReason
    from core import ActiveTrade, get_state_manager, reset_state_manager
    
    reset_state_manager()
    state = get_state_manager()
    engine = ExitEngine()
    
    # Crea e aggiungi trade
    trade = ActiveTrade(
        coin="EXITEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=-0.002,
        stop_loss_price=97.0, take_profit_price=112.0
    )
    state.add_trade(trade)
    
    print(f"  Trade aggiunto: {trade}")
    print(f"  Trades attivi: {len(state.get_all_trades())}")
    
    # Crea signal di exit (TP hit)
    signal = ExitSignal(
        trade=trade,
        reason=ExitReason.TAKE_PROFIT,
        current_price=115.0,
        current_funding=-0.001,
        pnl_usd=15.0,
        pnl_pct=15.0
    )
    
    # Esegui exit
    result = await engine.execute_exit(signal)
    
    print(f"  Exit success: {result.success}")
    print(f"  Message: {result.message}")
    print(f"  Trades attivi dopo: {len(state.get_all_trades())}")
    
    # Verifica
    if result.success and len(state.get_all_trades()) == 0:
        # Verifica win recorded
        stats = state.get_stats()
        if stats['winning_trades'] == 1:
            print("  ✅ Paper exit e win tracking corretti")
        else:
            print("  ❌ Win non registrata")
            return False
    else:
        print("  ❌ Exit fallita")
        return False
    
    print()
    return True


async def test_three_strikes_integration():
    """Test integrazione Three-Strikes"""
    print("=" * 60)
    print("TEST 7: Three-Strikes Integration")
    print("=" * 60)
    
    from engines.exit import ExitEngine, ExitSignal, ExitReason
    from core import ActiveTrade, get_state_manager
    
    state = get_state_manager()
    engine = ExitEngine()
    
    # Reset consecutive losses
    state.state.consecutive_losses = 2
    state.state.safety_lock_until = None
    state.save()
    
    print(f"  Consecutive losses: {state.state.consecutive_losses}")
    
    # Crea trade perdente
    trade = ActiveTrade(
        coin="LOSETEST", side="long", entry_price=100.0, size=1.0,
        leverage=10.0, entry_timestamp=time.time(), funding_at_entry=-0.002,
        stop_loss_price=97.0, take_profit_price=112.0
    )
    state.add_trade(trade)
    
    # Exit con perdita (SL)
    signal = ExitSignal(
        trade=trade,
        reason=ExitReason.STOP_LOSS,
        current_price=96.0,
        current_funding=-0.001,
        pnl_usd=-4.0,
        pnl_pct=-4.0
    )
    
    await engine.execute_exit(signal)
    
    print(f"  Consecutive losses dopo: {state.state.consecutive_losses}")
    print(f"  Safety locked: {state.is_safety_locked()}")
    
    if state.state.consecutive_losses == 3 and state.is_safety_locked():
        print("  ✅ Three-Strikes attivato correttamente")
    else:
        print("  ❌ Three-Strikes non attivato")
        return False
    
    print()
    return True


async def test_cleanup():
    """Cleanup"""
    print("=" * 60)
    print("CLEANUP")
    print("=" * 60)
    
    from core import get_state_manager
    
    state = get_state_manager()
    
    # Rimuovi tutti i trade
    for trade in state.get_all_trades().copy():
        state.remove_trade(trade.coin, trade.side)
    
    print(f"  Trade rimanenti: {len(state.get_all_trades())}")
    
    cleanup()
    print("  ✅ Cleanup completato")
    print()
    return True


async def main():
    print()
    print("🧪 FUNDING AGENT v2.0 - TEST FASE 3")
    print("=" * 60)
    print()
    
    tests = [
        test_pnl_calculation,
        test_stop_loss,
        test_take_profit,
        test_funding_flip,
        test_timeout,
        test_paper_exit,
        test_three_strikes_integration,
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
        print("\n✅ FASE 3 COMPLETATA CON SUCCESSO!")
        print("\nProssimo step: Fase 4 - Main Loop + Telegram Integration")
    
    return passed == len(tests)


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
