"""
Configuration module for loading environment variables.

This module safely loads configuration from the .env file and provides
default values. It also validates that required settings are present.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
# This must be called before accessing os.environ
load_dotenv()


def get_base_url() -> str:
    """
    Returns the Kalshi API base URL based on KALSHI_ENV.
    
    Returns:
        str: The base URL for the Kalshi API
        - 'demo' → https://demo-api.kalshi.co
        - 'prod' → https://api.elections.kalshi.com
        - Defaults to demo if not set
    """
    env = os.getenv("KALSHI_ENV", "demo").lower()
    
    if env == "prod":
        return "https://api.elections.kalshi.com"
    elif env == "demo":
        return "https://demo-api.kalshi.co"
    else:
        # Default to demo for safety
        print(f"Warning: Unknown KALSHI_ENV='{env}', defaulting to 'demo'")
        return "https://demo-api.kalshi.co"


def get_api_key() -> str:
    """
    Gets the Kalshi API access key from environment.
    
    Returns:
        str: The API access key
        
    Raises:
        ValueError: If KALSHI_ACCESS_KEY is not set
    """
    api_key = os.getenv("KALSHI_ACCESS_KEY")
    if not api_key:
        raise ValueError(
            "KALSHI_ACCESS_KEY not found in environment. "
            "Please set it in your .env file."
        )
    return api_key


def get_private_key_path() -> str:
    """
    Gets the path to the private key file from environment.
    
    Returns:
        str: Path to the private key file
        
    Raises:
        ValueError: If KALSHI_PRIVATE_KEY_PATH is not set
    """
    key_path = os.getenv("KALSHI_PRIVATE_KEY_PATH")
    if not key_path:
        raise ValueError(
            "KALSHI_PRIVATE_KEY_PATH not found in environment. "
            "Please set it in your .env file."
        )
    
    # Convert relative paths to absolute paths
    # This makes it easier to work with paths from different directories
    if not os.path.isabs(key_path):
        # Get the project root (parent of src/)
        project_root = Path(__file__).parent.parent
        key_path = str(project_root / key_path)
    
    return key_path


def get_series_tickers() -> list:
    """
    Gets the list of series tickers to scan from environment.
    
    Returns:
        list: List of series tickers, or default non-sports series if not set
    """
    series_tickers_str = os.getenv("KALSHI_SERIES_TICKERS", "")
    
    if series_tickers_str:
        # Parse comma-separated list
        return [ticker.strip() for ticker in series_tickers_str.split(",") if ticker.strip()]
    else:
        # Default non-sports series (politics, economics, weather)
        # These are actual series that exist on Kalshi and typically have binary markets
        return [
            "KXDCMAYORD",  # Elections
            "CPICN",  # Economics - China inflation
            "KXMINWAGE",  # Politics - Minimum wage
            "KXHOUSEMINORITY",  # Politics - House Minority Leader
            "PRESPARTYNE2",  # Politics - Presidential
            "SENATENM",  # Politics - Senate
            "KXHIGHHOU",  # Climate and Weather
            "TESLACEOCHANGE",  # Companies
        ]


def get_notify_min_edge() -> float:
    """
    Gets the minimum edge threshold for notifications.
    
    Returns:
        Minimum edge in dollars (default: 0.0)
    """
    return float(os.getenv("NOTIFY_MIN_EDGE", "0.0"))


def get_min_size() -> int:
    """
    Gets the minimum size threshold for notifications.
    
    Returns:
        Minimum size (default: 5)
    """
    return int(os.getenv("MIN_SIZE", "5"))


def get_check_interval() -> int:
    """
    Gets the check interval in seconds for continuous monitoring.
    
    Returns:
        Check interval in seconds (default: 30)
    """
    return int(os.getenv("CHECK_INTERVAL_SECONDS", "30"))


def is_test_mode() -> bool:
    """
    Check if test mode is enabled.
    
    Returns:
        True if TEST_MODE is set to 'true', False otherwise
    """
    return os.getenv("TEST_MODE", "").lower() == "true"


def get_market_fetch_limit() -> int:
    """
    Gets the limit for fetching markets per API call (for pagination).
    
    Returns:
        Market fetch limit (default: 100)
    """
    return int(os.getenv("MARKET_FETCH_LIMIT", "100"))


def get_max_markets_per_cycle() -> int:
    """
    Gets the maximum number of markets to analyze per cycle.
    
    Returns:
        Maximum markets per cycle (default: 50)
    """
    return int(os.getenv("MAX_MARKETS_PER_CYCLE", "50"))


def validate_config() -> dict:
    """
    Validates that all required configuration is present.
    
    Returns:
        dict: Dictionary with configuration values
        
    Raises:
        ValueError: If any required configuration is missing
        FileNotFoundError: If the private key file doesn't exist
    """
    config = {
        "base_url": get_base_url(),
        "api_key": get_api_key(),
        "private_key_path": get_private_key_path(),
        "series_tickers": get_series_tickers(),
        "notify_min_edge": get_notify_min_edge(),
        "min_size": get_min_size(),
        "check_interval": get_check_interval(),
        "test_mode": is_test_mode(),
        "market_fetch_limit": get_market_fetch_limit(),
        "max_markets_per_cycle": get_max_markets_per_cycle(),
    }
    
    # Check if private key file exists
    if not os.path.exists(config["private_key_path"]):
        raise FileNotFoundError(
            f"Private key file not found: {config['private_key_path']}\n"
            f"Please ensure your private key file exists at this path."
        )
    
    return config
