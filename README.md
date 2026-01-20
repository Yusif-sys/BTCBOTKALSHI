# Kalshi Trading Bot - Arbitrage Detector

A beginner-friendly Python trading bot for detecting complement arbitrage opportunities on Kalshi markets.

## What This Bot Does

This bot:
- ✅ Authenticates with the Kalshi DEMO API
- ✅ Fetches market orderbooks
- ✅ Detects complement arbitrage opportunities (YES ask + NO ask < 100)
- ✅ Prints signals (no orders are placed)

**This is a DEMO bot - it only detects opportunities, it doesn't place trades.**

## Prerequisites

- Python 3.11 or higher
- macOS (or Linux/Windows with minor adjustments)
- A Kalshi account with API access
- Your Kalshi API key and private key file

## Setup Instructions

### 1. Clone or Download This Project

```bash
cd /path/to/Kalshi-bot
```

### 2. Create a Virtual Environment (Recommended)

```bash
python3.11 -m venv venv
source venv/bin/activate  # On macOS/Linux
# On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `python-dotenv` - For loading environment variables
- `cryptography` - For RSA signing
- `requests` - For HTTP requests

### 4. Get Your Kalshi API Credentials

1. Log into your Kalshi account
2. Go to API settings
3. Generate an API key (you'll get a Key ID)
4. Download your private key file (PEM format)

### 5. Set Up Your Environment Variables

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and fill in your credentials:
   ```bash
   nano .env  # or use your favorite editor
   ```

3. Update these values:
   ```
   KALSHI_ENV=demo
   KALSHI_ACCESS_KEY=your_actual_api_key_id_here
   KALSHI_PRIVATE_KEY_PATH=./secrets/kalshi.key
   ```

### 6. Place Your Private Key File

1. Put your private key file in the `secrets/` directory
2. Name it `kalshi.key` (or update `KALSHI_PRIVATE_KEY_PATH` in `.env`)
3. Make sure the file is readable:
   ```bash
   chmod 600 secrets/kalshi.key
   ```

## Running the Bot

### Test Authentication First

Before running the main bot, test your authentication:

```bash
python scripts/test_auth.py
```

You should see:
```
✓ Authentication successful!
Response:
{
  "balance": 10000,
  ...
}
```

If you see an error, check the troubleshooting section below.

### Run the Main Bot

```bash
python -m src.main
```

Or from the project root:
```bash
python -m src.main
```

The bot will:
1. Check network connectivity
2. Verify authentication
3. Fetch open markets
4. Analyze orderbooks for arbitrage
5. Print any opportunities found

## Project Structure

```
kalshi-bot/
├── .env                    # Your credentials (not in git)
├── .env.example            # Template for .env
├── .gitignore              # Git ignore rules
├── README.md               # This file
├── requirements.txt        # Python dependencies
├── secrets/                # Private key storage
│   └── kalshi.key         # Your private key (not in git)
├── src/                    # Source code
│   ├── __init__.py
│   ├── config.py          # Configuration loading
│   ├── signer.py          # RSA signing logic
│   ├── client.py          # Kalshi API client
│   ├── network_check.py   # Network connectivity checks
│   ├── orderbook.py       # Orderbook parsing
│   ├── strategy.py        # Arbitrage detection
│   └── main.py            # Main bot script
└── scripts/
    └── test_auth.py       # Authentication test script
```

## How It Works

### Authentication

Kalshi uses RSA-PSS signing for API authentication:
1. Create a message: `timestamp(ms) + METHOD + PATH`
2. Sign with your private key using RSA-PSS-SHA256
3. Base64 encode the signature
4. Send in the `KALSHI-ACCESS-SIGNATURE` header

### Arbitrage Detection

In binary markets, YES + NO always equals 100.

**Arbitrage exists when:** YES ask + NO ask < 100

**Example:**
- YES ask = $0.48
- NO ask = $0.49
- Sum = $0.97
- Profit = $0.03 per contract pair

If you buy both YES and NO:
- Cost: $0.97
- Guaranteed payout: $1.00 (one will win)
- Profit: $0.03

## Common Errors and Fixes

### 401 Unauthorized

**Error:** `Failed to get balance: 401 - Unauthorized`

**Causes:**
- Incorrect API key
- Invalid private key file
- Wrong environment (demo vs prod)
- Key file permissions issue

**Fixes:**
1. Verify `KALSHI_ACCESS_KEY` in `.env` matches your Key ID
2. Check that `KALSHI_PRIVATE_KEY_PATH` points to the correct file
3. Ensure your private key is in PEM format
4. Verify you're using the correct environment (demo vs prod)

### DNS Resolution Failed

**Error:** `DNS resolution failed: ...`

**Causes:**
- No internet connection
- Firewall blocking DNS
- Incorrect base URL

**Fixes:**
1. Check your internet connection
2. Try: `nslookup demo-api.kalshi.co`
3. Verify `KALSHI_ENV=demo` in `.env`

### File Not Found

**Error:** `Private key file not found: ...`

**Causes:**
- Private key file doesn't exist
- Incorrect path in `.env`
- Relative path issue

**Fixes:**
1. Verify the file exists: `ls -la secrets/kalshi.key`
2. Check `KALSHI_PRIVATE_KEY_PATH` in `.env`
3. Use absolute path if relative path doesn't work

### Module Not Found

**Error:** `ModuleNotFoundError: No module named 'dotenv'`

**Causes:**
- Dependencies not installed
- Wrong virtual environment

**Fixes:**
1. Activate your virtual environment
2. Run: `pip install -r requirements.txt`

## Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `KALSHI_ENV` | Environment: `demo` or `prod` | `demo` |
| `KALSHI_ACCESS_KEY` | Your API Key ID | `abc123xyz` |
| `KALSHI_PRIVATE_KEY_PATH` | Path to private key file | `./secrets/kalshi.key` |

## Safety Notes

- ⚠️ **This bot runs in DEMO mode by default** - no real money
- ⚠️ **Never commit your `.env` file or private keys to git**
- ⚠️ **The bot only detects opportunities - it doesn't place orders**
- ⚠️ **Always test with small amounts first**
- ⚠️ **Arbitrage opportunities are rare and may disappear quickly**

## Next Steps

Once you're comfortable with the bot:
1. Add order placement logic (carefully!)
2. Add more sophisticated strategies
3. Add logging and monitoring
4. Add risk management
5. Backtest strategies

## Support

For issues:
1. Check the troubleshooting section above
2. Verify your API credentials
3. Test with `scripts/test_auth.py` first
4. Check Kalshi API documentation: https://trading-api.kalshi.com/

## License

This is an educational project. Use at your own risk.
