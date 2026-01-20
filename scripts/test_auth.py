"""
Minimal authentication test script.

This script tests your Kalshi API authentication by:
1. Loading your credentials from .env
2. Signing a request
3. Calling the portfolio balance endpoint
4. Printing the response

Use this to verify your setup is correct before running the main bot.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path so we can import from src
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from src.config import validate_config
from src.client import KalshiClient

# Load environment variables
load_dotenv()


def main():
    """
    Test authentication with Kalshi API.
    """
    print("=" * 60)
    print("Kalshi Authentication Test")
    print("=" * 60)
    print()
    
    # Load configuration
    print("Loading configuration...")
    try:
        config = validate_config()
        print(f"✓ Configuration loaded")
        print(f"  Base URL: {config['base_url']}")
        print(f"  API Key: {config['api_key'][:8]}...")
        print(f"  Private Key: {config['private_key_path']}")
        print()
    except (ValueError, FileNotFoundError) as e:
        print(f"❌ Configuration error: {e}")
        print("\nPlease check your .env file.")
        sys.exit(1)
    
    # Initialize client
    print("Initializing API client...")
    try:
        client = KalshiClient(
            base_url=config["base_url"],
            api_key=config["api_key"],
            private_key_path=config["private_key_path"]
        )
        print("✓ Client initialized")
        print()
    except Exception as e:
        print(f"❌ Failed to initialize client: {e}")
        sys.exit(1)
    
    # Test authentication
    print("Testing authentication...")
    print("Calling GET /trade-api/v2/portfolio/balance")
    print()
    
    try:
        balance = client.get_balance()
        print("✓ Authentication successful!")
        print()
        print("Response:")
        print("-" * 60)
        import json
        print(json.dumps(balance, indent=2))
        print("-" * 60)
        print()
        print("Your API credentials are working correctly!")
        
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        print()
        print("Common issues:")
        print("  1. Check that KALSHI_ACCESS_KEY is correct")
        print("  2. Verify KALSHI_PRIVATE_KEY_PATH points to a valid key file")
        print("  3. Ensure your private key is in PEM format")
        print("  4. Check that your API key has the necessary permissions")
        print("  5. Verify you're using the correct environment (demo vs prod)")
        sys.exit(1)


if __name__ == "__main__":
    main()
