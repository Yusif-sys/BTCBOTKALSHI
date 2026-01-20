"""
Arbitrage detection strategy.

This module implements the complement arbitrage detection logic.
In binary markets, YES + NO always equals 100, so if the sum of
ask prices is less than 100, there's a risk-free profit opportunity.
"""

from typing import Dict, Any, Optional, Tuple
from .orderbook import parse_orderbook, calculate_implied_asks


def detect_arbitrage(
    orderbook_data: Dict[str, Any],
    fee_estimate: float = 0.01,
    buffer: float = 0.005
) -> Dict[str, Any]:
    """
    Detects complement arbitrage opportunities in a Kalshi market.
    
    For Kalshi bids-only orderbook:
    - YES_ask = 100 - NO_bid (if someone bids NO at 40, they're offering YES at 60)
    - NO_ask = 100 - YES_bid (if someone bids YES at 60, they're offering NO at 40)
    
    Complement arbitrage occurs when:
    YES_ask + NO_ask < 100 - fees - buffer
    
    Args:
        orderbook_data: Raw orderbook response from Kalshi API
        fee_estimate: Estimated fee per contract in dollars (default 0.01 = 1 cent)
        buffer: Safety buffer in dollars (default 0.005 = 0.5 cents)
        
    Returns:
        Dictionary containing:
        {
            "yes_bid": best YES bid price (in cents),
            "yes_bid_size": size at best YES bid,
            "no_bid": best NO bid price (in cents),
            "no_bid_size": size at best NO bid,
            "yes_ask": executable YES ask price (in cents) = 100 - NO_bid,
            "no_ask": executable NO ask price (in cents) = 100 - YES_bid,
            "buy_both_cost": YES_ask + NO_ask (in cents),
            "edge": edge after fees and buffer (in dollars),
            "has_arbitrage": bool,
        }
    """
    # Parse the orderbook to get best prices and sizes
    parsed = parse_orderbook(orderbook_data)
    
    yes_bid = parsed["yes_bid"]  # in cents
    yes_bid_size = parsed["yes_bid_size"]
    no_bid = parsed["no_bid"]  # in cents
    no_bid_size = parsed["no_bid_size"]
    
    # Calculate executable ask prices from bids (Kalshi bids-only book)
    # YES_ask = 100 - NO_bid
    # NO_ask = 100 - YES_bid
    yes_ask = (100 - no_bid) if no_bid is not None else None
    no_ask = (100 - yes_bid) if yes_bid is not None else None
    
    # Calculate buy both cost (in cents)
    buy_both_cost = None
    if yes_ask is not None and no_ask is not None:
        buy_both_cost = yes_ask + no_ask
    
    # Calculate edge (in dollars)
    # edge = 1.0 - (buy_both_cost / 100) - fee_estimate - buffer
    edge = None
    if buy_both_cost is not None:
        buy_both_cost_dollars = buy_both_cost / 100.0
        edge = 1.0 - buy_both_cost_dollars - fee_estimate - buffer
    
    # Check for arbitrage
    has_arbitrage = False
    if edge is not None and edge > 0:
        has_arbitrage = True
    
    return {
        "yes_bid": yes_bid,
        "yes_bid_size": yes_bid_size,
        "no_bid": no_bid,
        "no_bid_size": no_bid_size,
        "yes_ask": yes_ask,
        "no_ask": no_ask,
        "buy_both_cost": buy_both_cost,
        "edge": edge,
        "has_arbitrage": has_arbitrage,
    }


def format_arbitrage_signal(ticker: str, arb_data: Dict[str, Any], volume_24h: float = 0) -> str:
    """
    Formats an arbitrage signal into a human-readable string.
    
    Args:
        ticker: Market ticker
        arb_data: Result from detect_arbitrage()
        
    Returns:
        Formatted string describing the arbitrage opportunity
    """
    lines = [f"\n{'='*60}", f"Market: {ticker}", f"{'='*60}"]
    
    # Helper to format price (orderbook prices are in cents 0-100)
    def fmt_price(price):
        if price is None:
            return "N/A"
        # Orderbook prices are in cents, convert to dollars for display
        return f"${price/100:.4f}"
    
    # Show bid/ask prices
    if arb_data["yes_bid"] is not None:
        size_str = f" (size: {arb_data.get('yes_bid_size', 'N/A')})" if arb_data.get("yes_bid_size") else ""
        lines.append(f"YES Bid: {fmt_price(arb_data['yes_bid'])}{size_str}")
    if arb_data["yes_ask"] is not None:
        lines.append(f"YES Ask: {fmt_price(arb_data['yes_ask'])} (executable = 1.0 - NO_bid)")
    if arb_data["no_bid"] is not None:
        size_str = f" (size: {arb_data.get('no_bid_size', 'N/A')})" if arb_data.get("no_bid_size") else ""
        lines.append(f"NO Bid:  {fmt_price(arb_data['no_bid'])}{size_str}")
    if arb_data["no_ask"] is not None:
        lines.append(f"NO Ask:  {fmt_price(arb_data['no_ask'])} (executable = 1.0 - YES_bid)")
    
    lines.append("")
    
    # Show arbitrage analysis
    if arb_data["buy_both_cost"] is not None:
        lines.append(f"Buy both cost (YES_ask + NO_ask): {fmt_price(arb_data['buy_both_cost'])}")
        
        if arb_data["edge"] is not None:
            lines.append(f"Edge (after fees & buffer): ${arb_data['edge']:.4f}")
            lines.append(f"24h Volume: ${volume_24h/100:.2f}")
        
        if arb_data["has_arbitrage"]:
            lines.append(f"\n🚨 POTENTIAL ARB DETECTED! 🚨")
            lines.append(f"Strategy:")
            lines.append(f"  1. Buy YES at {fmt_price(arb_data['yes_ask'])}")
            lines.append(f"  2. Buy NO at {fmt_price(arb_data['no_ask'])}")
            lines.append(f"  3. Total cost: {fmt_price(arb_data['buy_both_cost'])}")
            lines.append(f"  4. Guaranteed payout: $1.00")
            lines.append(f"  5. Edge: ${arb_data['edge']:.4f}")
        else:
            lines.append(f"❌ No arbitrage (edge <= 0 or conditions not met)")
    
    lines.append(f"{'='*60}\n")
    
    return "\n".join(lines)
