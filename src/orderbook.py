"""
Orderbook parsing and analysis utilities.

This module helps extract useful information from Kalshi orderbook data,
such as the best bid/ask prices for YES and NO contracts.
"""

from typing import Dict, Any, Optional, Tuple


def get_best_price(orderbook_side: list) -> Optional[float]:
    """
    Gets the best (highest) price from an orderbook side.
    
    In an orderbook, "bids" are buy orders and "asks" are sell orders.
    The best bid is the highest price someone is willing to pay.
    The best ask is the lowest price someone is willing to sell at.
    
    Args:
        orderbook_side: List of price levels from the orderbook
                       Each level is [price, size] or {"price": price, "size": size}
        
    Returns:
        The best price (highest in the list), or None if empty
    """
    if not orderbook_side or len(orderbook_side) == 0:
        return None
    
    # Handle both list format [price, size] and dict format {"price": price, "size": size}
    prices = []
    for level in orderbook_side:
        if isinstance(level, (list, tuple)) and len(level) >= 1:
            prices.append(level[0])
        elif isinstance(level, dict) and "price" in level:
            prices.append(level["price"])
    
    return max(prices) if prices else None


def get_best_price_and_size(orderbook_side: list) -> Tuple[Optional[float], Optional[int]]:
    """
    Gets the best (highest) price and its size from an orderbook side.
    
    Args:
        orderbook_side: List of price levels from the orderbook
                       Each level is [price, size] or {"price": price, "size": size}
        
    Returns:
        Tuple of (best_price, best_size) or (None, None) if empty
    """
    if not orderbook_side or len(orderbook_side) == 0:
        return None, None
    
    best_price = None
    best_size = None
    
    for level in orderbook_side:
        price = None
        size = None
        
        if isinstance(level, (list, tuple)) and len(level) >= 2:
            price = level[0]
            size = int(level[1])
        elif isinstance(level, dict):
            if "price" in level:
                price = level["price"]
            if "size" in level:
                size = int(level["size"])
        
        if price is not None:
            if best_price is None or price > best_price:
                best_price = price
                best_size = size
    
    return best_price, best_size


def parse_orderbook(orderbook_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses Kalshi orderbook data into a more usable format.
    
    Kalshi markets have two sides: YES and NO.
    Each side has bids (buy orders) and asks (sell orders).
    
    Args:
        orderbook_data: Raw orderbook response from Kalshi API
        
    Returns:
        Dictionary with parsed orderbook data:
        {
            "yes_bid": best YES bid price (in cents),
            "yes_bid_size": size at best YES bid,
            "yes_ask": best YES ask price (in cents),
            "yes_ask_size": size at best YES ask,
            "no_bid": best NO bid price (in cents),
            "no_bid_size": size at best NO bid,
            "no_ask": best NO ask price (in cents),
            "no_ask_size": size at best NO ask,
        }
    """
    result = {
        "yes_bid": None,
        "yes_bid_size": None,
        "yes_ask": None,
        "yes_ask_size": None,
        "no_bid": None,
        "no_bid_size": None,
        "no_ask": None,
        "no_ask_size": None,
    }
    
    # Kalshi orderbook structure can be:
    # Option 1: Direct structure
    # {
    #   "yes": [[price, size], ...],  # List of [price, size] pairs
    #   "no": [[price, size], ...]
    # }
    # Option 2: Nested structure
    # {
    #   "yes": {
    #     "bids": [[price, size], ...],
    #     "asks": [[price, size], ...]
    #   },
    #   "no": {
    #     "bids": [[price, size], ...],
    #     "asks": [[price, size], ...]
    #   }
    # }
    # Note: "yes" or "no" can be null if there's no data
    
    # Handle YES side
    yes_data = orderbook_data.get("yes")
    if yes_data is not None:
        if isinstance(yes_data, list):
            # Direct list format - treat as bids
            price, size = get_best_price_and_size(yes_data)
            result["yes_bid"] = price
            result["yes_bid_size"] = size
        elif isinstance(yes_data, dict):
            # Nested structure
            if "bids" in yes_data:
                price, size = get_best_price_and_size(yes_data["bids"])
                result["yes_bid"] = price
                result["yes_bid_size"] = size
            if "asks" in yes_data:
                price, size = get_best_price_and_size(yes_data["asks"])
                result["yes_ask"] = price
                result["yes_ask_size"] = size
    
    # Handle NO side
    no_data = orderbook_data.get("no")
    if no_data is not None:
        if isinstance(no_data, list):
            # Direct list format - treat as bids
            price, size = get_best_price_and_size(no_data)
            result["no_bid"] = price
            result["no_bid_size"] = size
        elif isinstance(no_data, dict):
            # Nested structure
            if "bids" in no_data:
                price, size = get_best_price_and_size(no_data["bids"])
                result["no_bid"] = price
                result["no_bid_size"] = size
            if "asks" in no_data:
                price, size = get_best_price_and_size(no_data["asks"])
                result["no_ask"] = price
                result["no_ask_size"] = size
    
    return result


def calculate_implied_asks(
    yes_bid: Optional[float],
    no_bid: Optional[float]
) -> Tuple[Optional[float], Optional[float]]:
    """
    Calculates implied ask prices from bid prices.
    
    In a binary market, YES + NO always equals 100.
    So if someone is bidding 60 for YES, they're implicitly
    offering to sell NO at 40 (100 - 60).
    
    This is useful for finding arbitrage opportunities:
    - If YES ask + NO ask < 100, there's an arbitrage opportunity
    - We can calculate implied asks from bids to check this
    
    Args:
        yes_bid: Best YES bid price (0-100)
        no_bid: Best NO bid price (0-100)
        
    Returns:
        Tuple of (implied_yes_ask, implied_no_ask)
        These are calculated as: 100 - opposite_bid
    """
    implied_yes_ask = 100 - no_bid if no_bid is not None else None
    implied_no_ask = 100 - yes_bid if yes_bid is not None else None
    
    return implied_yes_ask, implied_no_ask


def has_orderbook_data(orderbook_data: Dict[str, Any]) -> bool:
    """
    Checks if orderbook has any YES/NO bid/ask data.
    
    Args:
        orderbook_data: Raw orderbook response from Kalshi API
        
    Returns:
        True if orderbook has at least one bid or ask, False otherwise
    """
    if not isinstance(orderbook_data, dict):
        return False
    
    yes_data = orderbook_data.get("yes")
    no_data = orderbook_data.get("no")
    
    # Check if yes/no data exists and is not null
    has_yes = yes_data is not None
    has_no = no_data is not None
    
    if not has_yes and not has_no:
        return False
    
    # Check if data has actual entries
    if has_yes:
        if isinstance(yes_data, list) and len(yes_data) > 0:
            return True
        elif isinstance(yes_data, dict):
            yes_bids = yes_data.get("bids", [])
            yes_asks = yes_data.get("asks", [])
            if len(yes_bids) > 0 or len(yes_asks) > 0:
                return True
    
    if has_no:
        if isinstance(no_data, list) and len(no_data) > 0:
            return True
        elif isinstance(no_data, dict):
            no_bids = no_data.get("bids", [])
            no_asks = no_data.get("asks", [])
            if len(no_bids) > 0 or len(no_asks) > 0:
                return True
    
    return False
