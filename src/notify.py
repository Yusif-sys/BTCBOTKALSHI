"""
Telegram notification module for arbitrage alerts.

This module handles sending Telegram notifications when arbitrage
opportunities are detected, with cooldown support to prevent spam.
"""

import os
import time
import requests
from typing import Dict, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Cooldown tracking: ticker -> last_notification_timestamp
_cooldown_cache: Dict[str, float] = {}


def is_telegram_enabled() -> bool:
    """
    Check if Telegram notifications are enabled.
    
    Returns:
        True if NOTIFY_TELEGRAM is set to 'true', False otherwise
    """
    return os.getenv("NOTIFY_TELEGRAM", "").lower() == "true"


def get_telegram_config() -> Optional[Dict[str, str]]:
    """
    Get Telegram configuration from environment variables.
    
    Returns:
        Dictionary with bot_token and chat_id, or None if not configured
    """
    if not is_telegram_enabled():
        return None
    
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    if not bot_token or not chat_id:
        return None
    
    return {
        "bot_token": bot_token,
        "chat_id": chat_id,
    }


def get_cooldown_seconds() -> int:
    """
    Get the cooldown period in seconds from environment.
    
    Returns:
        Cooldown in seconds (default: 300 = 5 minutes)
    """
    return int(os.getenv("NOTIFY_COOLDOWN_SECONDS", "300"))


def is_on_cooldown(ticker: str) -> bool:
    """
    Check if a ticker is currently on cooldown.
    
    Args:
        ticker: Market ticker to check
        
    Returns:
        True if ticker is on cooldown, False otherwise
    """
    cooldown_seconds = get_cooldown_seconds()
    
    if ticker not in _cooldown_cache:
        return False
    
    last_notification = _cooldown_cache[ticker]
    elapsed = time.time() - last_notification
    
    return elapsed < cooldown_seconds


def set_cooldown(ticker: str):
    """
    Set cooldown timestamp for a ticker.
    
    Args:
        ticker: Market ticker to set cooldown for
    """
    _cooldown_cache[ticker] = time.time()


def send_telegram_message(message: str, bot_token: str, chat_id: str) -> bool:
    """
    Send a message via Telegram Bot API.
    
    Args:
        message: Message text to send
        bot_token: Telegram bot token
        chat_id: Telegram chat ID
        
    Returns:
        True if message was sent successfully, False otherwise
    """
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",  # Enable HTML formatting
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        print(f"⚠️  Failed to send Telegram notification: {e}")
        return False


def notify(message: str, ticker: Optional[str] = None) -> bool:
    """
    Send a Telegram notification if enabled and not on cooldown.
    
    Args:
        message: Message text to send
        ticker: Optional ticker to check cooldown for
        
    Returns:
        True if notification was sent, False otherwise
    """
    # Check if Telegram is enabled
    if not is_telegram_enabled():
        return False
    
    # Get Telegram configuration
    config = get_telegram_config()
    if not config:
        print("⚠️  Telegram notifications enabled but bot_token or chat_id not configured")
        return False
    
    # Check cooldown if ticker provided
    if ticker and is_on_cooldown(ticker):
        return False
    
    # Send message
    success = send_telegram_message(message, config["bot_token"], config["chat_id"])
    
    # Set cooldown if successful and ticker provided
    if success and ticker:
        set_cooldown(ticker)
    
    return success


def test_notification() -> bool:
    """
    Send a test notification to verify Telegram configuration.
    
    Returns:
        True if test notification was sent successfully, False otherwise
    """
    test_message = (
        "🧪 <b>Kalshi Arb Bot - Test Notification</b>\n\n"
        "This is a test message to verify Telegram integration is working correctly."
    )
    
    return notify(test_message)
