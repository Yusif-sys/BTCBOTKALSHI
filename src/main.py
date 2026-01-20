"""
Main trading bot script.

This is the entry point for the Kalshi trading bot. It:
1. Checks network connectivity
2. Verifies authentication
3. Fetches series and markets from non-sports series
4. Filters for binary markets with orderbook support
5. Analyzes orderbooks for arbitrage opportunities
6. Prints signals (no orders placed yet)
"""

import sys
import os
import csv
import time
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional
from .config import validate_config
from .network_check import verify_network_connectivity
from .client import KalshiClient
from .strategy import detect_arbitrage, format_arbitrage_signal
from .orderbook import has_orderbook_data
from .notify import notify, test_notification, is_telegram_enabled, get_telegram_config, send_telegram_message


def parse_price(market: dict, field: str) -> Optional[float]:
    """
    Parse price from market data, handling both dollars and cents formats.
    
    Prefers *_dollars fields if present, else converts cents to dollars.
    
    Args:
        market: Market data dictionary
        field: Field name without suffix (e.g., "yes_bid")
        
    Returns:
        Price in dollars (0-1.0), or None if not available
    """
    # Try dollars field first
    dollars_field = f"{field}_dollars"
    if dollars_field in market:
        dollars_str = market.get(dollars_field)
        if dollars_str:
            try:
                return float(dollars_str)
            except (ValueError, TypeError):
                pass
    
    # Fall back to cents field
    cents_field = field
    if cents_field in market:
        cents = market.get(cents_field)
        if cents is not None:
            try:
                cents_float = float(cents)
                return cents_float / 100.0  # Convert cents to dollars
            except (ValueError, TypeError):
                pass
    
    return None


def check_orderbook_support(client: KalshiClient, ticker: str, cache: dict) -> bool:
    """
    Check if a market supports the orderbook endpoint.
    
    Caches results in memory to avoid repeated API calls.
    
    Args:
        client: Kalshi API client
        ticker: Market ticker
        cache: Dictionary to cache results (ticker -> bool)
        
    Returns:
        True if orderbook is supported and has data, False otherwise
    """
    if ticker in cache:
        return cache[ticker]
    
    try:
        orderbook = client.get_orderbook(ticker)
        has_data = has_orderbook_data(orderbook)
        cache[ticker] = has_data
        return has_data
    except Exception as e:
        error_msg = str(e)
        # 404 or "not found" means orderbook not supported
        if "404" in error_msg or "not found" in error_msg.lower():
            cache[ticker] = False
            return False
        # Other errors - assume not supported for safety
        cache[ticker] = False
        return False


def main():
    """
    Main function that runs the trading bot.
    """
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Kalshi Trading Bot - Arbitrage Detector")
    parser.add_argument(
        "--test-notify",
        action="store_true",
        help="Send a test Telegram notification and exit"
    )
    args = parser.parse_args()
    
    # Handle test notification flag
    if args.test_notify:
        print("Sending test Telegram notification...", flush=True)
        if test_notification():
            print("✓ Test notification sent successfully!", flush=True)
        else:
            print("❌ Failed to send test notification", flush=True)
            print("   Check your Telegram configuration in .env:", flush=True)
            print("   - NOTIFY_TELEGRAM=true", flush=True)
            print("   - TELEGRAM_BOT_TOKEN=your_bot_token", flush=True)
            print("   - TELEGRAM_CHAT_ID=your_chat_id", flush=True)
            sys.exit(1)
        sys.exit(0)
    
    print("=" * 60, flush=True)
    print("Kalshi Trading Bot - Arbitrage Detector", flush=True)
    print("=" * 60, flush=True)
    print(flush=True)
    
    # Step 1: Load and validate configuration
    print("Step 1: Loading configuration...", flush=True)
    try:
        config = validate_config()
        print(f"✓ Configuration loaded", flush=True)
        print(f"  Environment: {config['base_url']}", flush=True)
        print(f"  API Key: {config['api_key'][:8]}...", flush=True)
        print(f"  Private Key: {config['private_key_path']}", flush=True)
        print(f"  Series to scan: {', '.join(config['series_tickers'][:5])}{'...' if len(config['series_tickers']) > 5 else ''}", flush=True)
        if config.get("test_mode", False):
            print(f"  🧪 TEST MODE ENABLED - Testing real arbitrage detection on live markets", flush=True)
        print(flush=True)
    except (ValueError, FileNotFoundError) as e:
        print(f"❌ Configuration error: {e}", flush=True)
        print("\nPlease check your .env file and ensure all required values are set.", flush=True)
        sys.exit(1)
    
    # Step 2: Check network connectivity
    print("Step 2: Checking network connectivity...", flush=True)
    if not verify_network_connectivity(config["base_url"]):
        print("❌ Network connectivity check failed. Please fix network issues and try again.", flush=True)
        sys.exit(1)
    
    # Step 3: Initialize API client
    print("Step 3: Initializing API client...", flush=True)
    try:
        client = KalshiClient(
            base_url=config["base_url"],
            api_key=config["api_key"],
            private_key_path=config["private_key_path"]
        )
        print("✓ API client initialized", flush=True)
        print(flush=True)
    except Exception as e:
        print(f"❌ Failed to initialize API client: {e}", flush=True)
        sys.exit(1)
    
    # Step 4: Verify authentication by fetching balance
    print("Step 4: Verifying authentication...", flush=True)
    try:
        balance = client.get_balance()
        print("✓ Authentication successful!", flush=True)
        print(f"  Portfolio balance: ${balance.get('balance', 'N/A')}", flush=True)
        print(flush=True)
    except Exception as e:
        print(f"❌ Authentication failed: {e}", flush=True)
        print("\nCommon issues:", flush=True)
        print("  - Check that your API key is correct", flush=True)
        print("  - Verify your private key file is valid", flush=True)
        print("  - Ensure your API key has the necessary permissions", flush=True)
        sys.exit(1)
    
    # Get check interval
    check_interval = config.get("check_interval", 30)
    print(f"✓ Bot configured for continuous monitoring (interval: {check_interval}s)", flush=True)
    print("  Press Ctrl+C to stop gracefully", flush=True)
    print("=" * 60, flush=True)
    print(flush=True)
    
    # Continuous monitoring loop
    cycle_count = 0
    
    try:
        while True:
            cycle_count += 1
            cycle_start_time = datetime.now()
            
            # Heartbeat: Start of cycle
            print(f"\n[{cycle_start_time.strftime('%Y-%m-%d %H:%M:%S')}] 🔄 Cycle #{cycle_count} starting...", flush=True)
            
            # Test mode: Run actual arbitrage detection (no fake notifications)
            if config.get("test_mode", False):
                print(f"  🧪 TEST MODE: Running real arbitrage detection on live markets...", flush=True)
            
            # Step 5: Get series to scan
            print("Step 5: Determining series to scan...", flush=True)
            configured_tickers = config["series_tickers"]
            
            # Try to fetch all series to verify which ones exist and are non-sports
            try:
                series_response = client.get_series(limit=200)
                all_series = series_response.get("series", [])
                
                # Build a map of ticker -> series info
                series_map = {}
                for series in all_series:
                    ticker = series.get("ticker", "")
                    category = series.get("category", "").lower()
                    
                    # Skip sports categories
                    if "sport" in category:
                        continue
                    
                    series_map[ticker] = series
                
                # Use configured tickers, but verify they exist and are non-sports
                non_sports_series = []
                for ticker in configured_tickers:
                    if ticker in series_map:
                        non_sports_series.append(series_map[ticker])
                    else:
                        # Still try it even if not in the series list (might be a valid ticker)
                        non_sports_series.append({"ticker": ticker})
                
                print(f"✓ Will scan {len(non_sports_series)} configured series", flush=True)
                print(flush=True)
            except Exception as e:
                print(f"⚠️  Failed to fetch series list: {e}", flush=True)
                print("Using configured series tickers directly...", flush=True)
                non_sports_series = [{"ticker": ticker} for ticker in configured_tickers]
        
            # Step 6: Fetch markets from selected series (with pagination)
            print("Step 6: Fetching markets from selected series (with pagination)...", flush=True)
            all_markets = []
            market_fetch_limit = config.get("market_fetch_limit", 100)
            
            for series in non_sports_series:
                series_ticker = series.get("ticker")
                if not series_ticker:
                    continue
                
                try:
                    # Fetch ALL markets for this series using pagination
                    markets = client.get_all_markets_by_series(
                        series_ticker=series_ticker,
                        fetch_limit=market_fetch_limit,
                        status="open"
                    )
                    if markets:
                        all_markets.extend(markets)
                        print(f"  {series_ticker}: {len(markets)} markets (fetched all pages)", flush=True)
                except Exception as e:
                    error_msg = str(e)
                    # Skip 404s silently (series might not exist)
                    if "404" not in error_msg:
                        print(f"  {series_ticker}: Error - {str(e)[:50]}", flush=True)
                    continue
            
            # Initialize cycle variables
            arbitrage_found = False
            markets_analyzed = 0
            
            if not all_markets:
                print("⚠️  No markets found from selected series in this cycle", flush=True)
                print("   Will retry in next cycle...", flush=True)
            else:
                print(f"✓ Found {len(all_markets)} total markets", flush=True)
                print(flush=True)
                
                # Step 7: Filter binary markets
                print("Step 7: Filtering binary markets...", flush=True)
                
                # Filter criteria:
                # 1. Market type is "binary" (2 outcomes: YES/NO)
                # 2. Have yes_bid and/or no_bid data
                # 3. Don't start with "KXMVE" or "KXMVEN" (multivariate/venue sports)
                binary_markets = []
                for market in all_markets:
                    ticker = market.get("ticker", "")
                    market_type = market.get("market_type", "")
                    
                    # Skip multivariate/venue sports markets
                    if ticker.startswith("KXMVE") or ticker.startswith("KXMVEN"):
                        continue
                    
                    # Check if it's a binary market
                    if market_type != "binary":
                        continue
                    
                    # Check if it has bid data
                    yes_bid = parse_price(market, "yes_bid")
                    no_bid = parse_price(market, "no_bid")
                    has_bid_data = (yes_bid is not None) or (no_bid is not None)
                    
                    if has_bid_data:
                        binary_markets.append(market)
                
                if not binary_markets:
                    print("⚠️  No binary markets found after filtering", flush=True)
                else:
                    print(f"✓ Found {len(binary_markets)} binary markets (after filtering)", flush=True)
                    print(flush=True)
                    
                    # Step 8: Check orderbook support and filter
                    print("Step 8: Checking orderbook support...", flush=True)
                    orderbook_cache = {}  # Cache orderbook support checks (reset each cycle)
                    supported_markets = []
                    
                    # Check all binary markets for orderbook support (no hardcoded limit)
                    total_binary = len(binary_markets)
                    for i, market in enumerate(binary_markets, 1):
                        ticker = market.get("ticker")
                        if not ticker:
                            continue
                        
                        if (i % 10 == 0) or i == 1:
                            print(f"  Checking {i}/{total_binary} markets...", flush=True)
                        
                        if check_orderbook_support(client, ticker, orderbook_cache):
                            supported_markets.append(market)
                    
                    if not supported_markets:
                        print("⚠️  No markets with supported orderbooks found", flush=True)
                    else:
                        print(f"✓ Found {len(supported_markets)} markets with supported orderbooks", flush=True)
                        print(flush=True)
        
                        # Step 9: Rank markets by preference
                        def score_market(market):
                            """Score market for preference. Higher score = better."""
                            score = 0
                            
                            # Prefer markets with reasonable volume
                            volume_24h = market.get("volume_24h", 0) or 0
                            if volume_24h > 10000:  # More than $100
                                score += 100
                            elif volume_24h > 1000:  # More than $10
                                score += 50
                            elif volume_24h > 0:
                                score += 10
                            
                            # Prefer markets with clear settlement
                            result = market.get("result", "")
                            settlement_timer = market.get("settlement_timer_seconds", 0) or 0
                            if not result and settlement_timer > 0:
                                score += 50
                            
                            # Prefer active markets
                            if market.get("status") == "active":
                                score += 25
                            
                            # Prefer markets with liquidity
                            liquidity = market.get("liquidity", 0) or 0
                            if liquidity > 10000:
                                score += 25
                            
                            return score
                        
                        supported_markets.sort(key=score_market, reverse=True)
                    
                    # Step 10: Analyze orderbooks for arbitrage
                    print("Step 9: Analyzing orderbooks for arbitrage opportunities...", flush=True)
                    print(flush=True)
                    
                    # Create logs directory if it doesn't exist
                    logs_dir = Path(__file__).parent.parent / "logs"
                    logs_dir.mkdir(exist_ok=True)
                    signals_file = logs_dir / "signals.csv"
                    
                    # Initialize CSV file with headers if it doesn't exist
                    csv_exists = signals_file.exists()
                    with open(signals_file, "a", newline="") as f:
                        writer = csv.writer(f)
                        if not csv_exists:
                            writer.writerow([
                                "timestamp", "ticker", "yes_bid", "no_bid", "yes_ask", "no_ask",
                                "buy_both_cost", "edge", "yes_bid_size", "no_bid_size", "volume_24h"
                            ])
                    
                    max_markets_to_analyze = config.get("max_markets_per_cycle", 50)
                    
                    # Arbitrage detection parameters
                    fee_estimate = 0.01  # 1 cent per contract
                    buffer = 0.005  # 0.5 cents buffer
                    min_volume_24h = 10.0  # $10 minimum volume
                    min_size = config.get("min_size", 5)  # Minimum size on both sides
                    
                    # Analyze top N markets per cycle (after ranking)
                    markets_to_analyze = supported_markets[:max_markets_to_analyze]
                    for market in markets_to_analyze:
                        ticker = market.get("ticker")
                        title = market.get("title", "Unknown")
                        volume_24h_cents = market.get("volume_24h", 0) or 0
                        volume_24h_dollars = volume_24h_cents / 100.0
                        score = score_market(market)
                        
                        if not ticker:
                            continue
                        
                        markets_analyzed += 1
                        
                        print(f"Analyzing market {markets_analyzed}/{len(markets_to_analyze)}: {ticker}", flush=True)
                        print(f"  {title[:80]}", flush=True)
                        
                        try:
                            # Fetch orderbook (we know it's supported from cache)
                            orderbook = client.get_orderbook(ticker)
                            
                            # Double-check it has data
                            if not has_orderbook_data(orderbook):
                                print(f"  ⚠️  Skipping: Orderbook is empty", flush=True)
                                print(flush=True)
                                continue
                            
                            # Detect arbitrage
                            arb_data = detect_arbitrage(orderbook, fee_estimate=fee_estimate, buffer=buffer)
                            
                            # Extract bid prices and sizes
                            yes_bid = arb_data.get("yes_bid")
                            no_bid = arb_data.get("no_bid")
                            yes_bid_size = arb_data.get("yes_bid_size", 0) or 0
                            no_bid_size = arb_data.get("no_bid_size", 0) or 0
                            
                            # Calculate executable ask prices
                            yes_ask = arb_data.get("yes_ask")
                            no_ask = arb_data.get("no_ask")
                            buy_both_cost = arb_data.get("buy_both_cost")
                            edge = arb_data.get("edge")
                            
                            # Format prices for display (convert cents to dollars)
                            yes_bid_str = f"${yes_bid/100:.4f}" if yes_bid is not None else "N/A"
                            no_bid_str = f"${no_bid/100:.4f}" if no_bid is not None else "N/A"
                            yes_ask_str = f"${yes_ask/100:.4f}" if yes_ask is not None else "N/A"
                            no_ask_str = f"${no_ask/100:.4f}" if no_ask is not None else "N/A"
                            buy_both_cost_str = f"${buy_both_cost/100:.4f}" if buy_both_cost is not None else "N/A"
                            
                            print(f"  YES bid: {yes_bid_str} (size: {yes_bid_size}), NO bid: {no_bid_str} (size: {no_bid_size})", flush=True)
                            print(f"  YES ask: {yes_ask_str}, NO ask: {no_ask_str}", flush=True)
                            print(f"  Buy both cost: {buy_both_cost_str}, Edge: ${edge:.4f}" if edge is not None else f"  Buy both cost: {buy_both_cost_str}", flush=True)
                            print(f"  24h volume: ${volume_24h_dollars:.2f}", flush=True)
                            
                            # Check arbitrage conditions:
                            # 1. edge > 0
                            # 2. Both bids > 0
                            # 3. volume_24h >= 10.0
                            # 4. Both sizes >= 5
                            is_potential_arb = False
                            if edge is not None and edge > 0:
                                if yes_bid is not None and yes_bid > 0 and no_bid is not None and no_bid > 0:
                                    if volume_24h_dollars >= min_volume_24h:
                                        if yes_bid_size >= min_size and no_bid_size >= min_size:
                                            is_potential_arb = True
                            
                            if is_potential_arb:
                                arbitrage_found = True
                                print(f"  🚨 POTENTIAL ARB DETECTED! 🚨", flush=True)
                                
                                # Write to CSV
                                timestamp = datetime.now().isoformat()
                                with open(signals_file, "a", newline="") as f:
                                    writer = csv.writer(f)
                                    writer.writerow([
                                        timestamp,
                                        ticker,
                                        yes_bid / 100.0 if yes_bid is not None else None,
                                        no_bid / 100.0 if no_bid is not None else None,
                                        yes_ask / 100.0 if yes_ask is not None else None,
                                        no_ask / 100.0 if no_ask is not None else None,
                                        buy_both_cost / 100.0 if buy_both_cost is not None else None,
                                        edge,
                                        yes_bid_size,
                                        no_bid_size,
                                        volume_24h_dollars,
                                    ])
                                
                                signal = format_arbitrage_signal(ticker, arb_data, volume_24h_cents)
                                print(signal, flush=True)
                                
                                # Send Telegram notification if enabled and thresholds met
                                # Check notification-specific thresholds: edge > NOTIFY_MIN_EDGE and size >= MIN_SIZE
                                notify_min_edge = config.get("notify_min_edge", 0.0)
                                notify_min_size = config.get("min_size", 5)
                                
                                should_notify = False
                                if edge is not None and edge > notify_min_edge:
                                    if yes_bid_size >= notify_min_size and no_bid_size >= notify_min_size:
                                        should_notify = True
                                
                                if should_notify:
                                    # Format notification message
                                    notify_message = (
                                        f"🚨 <b>POTENTIAL ARB DETECTED</b>\n\n"
                                        f"<b>Ticker:</b> {ticker}\n"
                                        f"<b>Title:</b> {title[:60]}...\n\n"
                                        f"<b>Prices:</b>\n"
                                        f"YES bid: {yes_bid_str} (size: {yes_bid_size})\n"
                                        f"NO bid: {no_bid_str} (size: {no_bid_size})\n"
                                        f"YES ask: {yes_ask_str}\n"
                                        f"NO ask: {no_ask_str}\n\n"
                                        f"<b>Cost:</b> {buy_both_cost_str}\n"
                                        f"<b>Edge:</b> ${edge:.4f}\n"
                                        f"<b>24h Volume:</b> ${volume_24h_dollars:.2f}"
                                    )
                                    
                                    if notify(notify_message, ticker=ticker):
                                        print(f"  ✓ Telegram notification sent", flush=True)
                                    else:
                                        print(f"  ⚠️  Telegram notification skipped (cooldown or disabled)", flush=True)
                            else:
                                # Show why it's not an arb
                                reasons = []
                                if edge is None or edge <= 0:
                                    reasons.append("edge <= 0")
                                if yes_bid is None or yes_bid <= 0 or no_bid is None or no_bid <= 0:
                                    reasons.append("missing or zero bids")
                                if volume_24h_dollars < min_volume_24h:
                                    reasons.append(f"volume < ${min_volume_24h}")
                                if yes_bid_size < min_size or no_bid_size < min_size:
                                    reasons.append(f"size < {min_size}")
                                
                                if reasons:
                                    print(f"  ❌ No arbitrage: {', '.join(reasons)}", flush=True)
                                print(flush=True)
                        
                        except Exception as e:
                            error_msg = str(e)
                            print(f"  ❌ Error: {error_msg[:100]}", flush=True)
                            print(flush=True)
                            continue
                        
            # Summary for this cycle
            cycle_end_time = datetime.now()
            cycle_duration = (cycle_end_time - cycle_start_time).total_seconds()
            
            # Heartbeat: End of cycle
            print("=" * 60, flush=True)
            if arbitrage_found:
                print(f"[{cycle_end_time.strftime('%Y-%m-%d %H:%M:%S')}] ✓ Cycle #{cycle_count} complete: {markets_analyzed} markets analyzed, 1 arbitrage found", flush=True)
                if all_markets:
                    print(f"  Signals logged to: {signals_file}", flush=True)
            else:
                print(f"[{cycle_end_time.strftime('%Y-%m-%d %H:%M:%S')}] ✓ Cycle #{cycle_count} complete: {markets_analyzed} markets analyzed, 0 arbitrages found", flush=True)
            print(f"  Duration: {cycle_duration:.1f}s | Next cycle in {check_interval}s", flush=True)
            print("=" * 60, flush=True)
            
            # Sleep until next cycle
            print(f"\n💤 Sleeping for {check_interval} seconds until next cycle...\n", flush=True)
            time.sleep(check_interval)
            
    except KeyboardInterrupt:
        print("\n\n" + "=" * 60, flush=True)
        print(f"🛑 Shutdown requested (Ctrl+C)", flush=True)
        print(f"   Completed {cycle_count} cycle(s)", flush=True)
        print(f"   Exiting gracefully...", flush=True)
        print("=" * 60 + "\n", flush=True)
        sys.exit(0)


if __name__ == "__main__":
    main()
