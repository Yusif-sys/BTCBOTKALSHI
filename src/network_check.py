"""
Network connectivity checks for the Kalshi API.

This module verifies that we can reach the Kalshi API servers before
attempting to make API calls. This helps provide better error messages
if there are network issues.
"""

import socket
import requests
from typing import Tuple, Optional


def check_dns(hostname: str) -> Tuple[bool, Optional[str]]:
    """
    Checks if a hostname can be resolved via DNS.
    
    This is like running 'nslookup' or 'ping' - it verifies that
    the domain name can be converted to an IP address.
    
    Args:
        hostname: The hostname to check (e.g., "demo-api.kalshi.co")
        
    Returns:
        Tuple of (success: bool, error_message: Optional[str])
        If successful, returns (True, None)
        If failed, returns (False, error_message)
    """
    try:
        # Extract hostname from URL if full URL is provided
        if "://" in hostname:
            from urllib.parse import urlparse
            hostname = urlparse(hostname).netloc
        
        # Try to resolve the hostname to an IP address
        # This will raise an exception if DNS resolution fails
        socket.getaddrinfo(hostname, None)
        return True, None
    except socket.gaierror as e:
        return False, f"DNS resolution failed: {e}"
    except Exception as e:
        return False, f"Unexpected error during DNS check: {e}"


def check_https_connectivity(url: str, timeout: int = 5) -> Tuple[bool, Optional[str]]:
    """
    Checks if we can establish an HTTPS connection to a URL.
    
    This verifies both DNS resolution and network connectivity.
    
    Args:
        url: The full URL to check (e.g., "https://demo-api.kalshi.co")
        timeout: Connection timeout in seconds
        
    Returns:
        Tuple of (success: bool, error_message: Optional[str])
    """
    try:
        # Try to make a simple HEAD request (faster than GET)
        # This checks if we can reach the server
        response = requests.head(url, timeout=timeout, allow_redirects=True)
        return True, None
    except requests.exceptions.Timeout:
        return False, f"Connection timeout after {timeout} seconds"
    except requests.exceptions.ConnectionError as e:
        return False, f"Connection error: {e}"
    except requests.exceptions.RequestException as e:
        return False, f"Request error: {e}"


def verify_network_connectivity(base_url: str) -> bool:
    """
    Performs comprehensive network connectivity checks.
    
    This function checks both DNS resolution and HTTPS connectivity,
    and prints helpful error messages if anything fails.
    
    Args:
        base_url: The base URL of the Kalshi API
        
    Returns:
        True if connectivity is good, False otherwise
    """
    print("Checking network connectivity...")
    
    # Check DNS first
    dns_ok, dns_error = check_dns(base_url)
    if not dns_ok:
        print(f"❌ DNS check failed: {dns_error}")
        print(f"\nTroubleshooting:")
        print(f"  - Check your internet connection")
        print(f"  - Verify the URL is correct: {base_url}")
        print(f"  - Try running: nslookup {base_url.replace('https://', '')}")
        return False
    
    print("✓ DNS resolution successful")
    
    # Check HTTPS connectivity
    https_ok, https_error = check_https_connectivity(base_url)
    if not https_ok:
        print(f"❌ HTTPS connectivity check failed: {https_error}")
        print(f"\nTroubleshooting:")
        print(f"  - Check your internet connection")
        print(f"  - Check if you're behind a firewall or proxy")
        print(f"  - Try accessing {base_url} in your browser")
        return False
    
    print("✓ HTTPS connectivity successful")
    print("Network connectivity verified!\n")
    return True
