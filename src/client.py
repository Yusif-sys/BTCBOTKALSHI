"""
Kalshi REST API client.

This module provides a simple client for making authenticated requests
to the Kalshi API. It handles request signing and error handling.
"""

import time
import requests
from typing import Dict, Any, Optional
from .config import get_base_url, get_api_key
from .signer import load_private_key, sign_request


class KalshiClient:
    """
    Client for interacting with the Kalshi API.
    
    This class handles authentication, request signing, and API calls.
    All requests are automatically signed with your private key.
    """
    
    def __init__(self, base_url: str, api_key: str, private_key_path: str):
        """
        Initialize the Kalshi API client.
        
        Args:
            base_url: Base URL of the Kalshi API
            api_key: Your Kalshi API access key
            private_key_path: Path to your private key file
        """
        self.base_url = base_url.rstrip("/")  # Remove trailing slash
        self.api_key = api_key
        self.private_key = load_private_key(private_key_path)
    
    def _make_request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        timeout: int = 20
    ) -> requests.Response:
        """
        Makes an authenticated request to the Kalshi API.
        
        This method handles:
        - Creating the signature
        - Adding required headers
        - Making the HTTP request
        - Basic error handling
        
        Args:
            method: HTTP method (GET, POST, etc.)
            path: API path (e.g., "/trade-api/v2/portfolio/balance")
            params: Query parameters (optional)
            json_data: JSON body for POST/PUT requests (optional)
            timeout: Request timeout in seconds
            
        Returns:
            The requests.Response object
            
        Raises:
            requests.exceptions.RequestException: If the request fails
        """
        # Generate timestamp in milliseconds (as string)
        # Use time.time() for better precision and ensure we're using UTC
        # Kalshi requires timestamps to be within a small window, so generate fresh timestamp
        timestamp_ms = str(int(time.time() * 1000))
        
        # Build the full path with query parameters for the actual request
        # But sign only the path without query parameters
        full_path = path
        if params:
            # Build query string
            query_string = "&".join(f"{k}={v}" for k, v in params.items())
            full_path = f"{path}?{query_string}"
        
        # Sign the request (path without query params)
        signature = sign_request(
            self.private_key,
            timestamp_ms,
            method,
            path  # Sign with path only, no query params
        )
        
        # Build headers required by Kalshi
        headers = {
            "KALSHI-ACCESS-KEY": self.api_key,
            "KALSHI-ACCESS-TIMESTAMP": timestamp_ms,
            "KALSHI-ACCESS-SIGNATURE": signature,
            "Content-Type": "application/json",
        }
        
        # Make the request
        url = self.base_url + full_path
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, headers=headers, params=params, timeout=timeout)
            elif method.upper() == "POST":
                response = requests.post(url, headers=headers, json=json_data, timeout=timeout)
            elif method.upper() == "PUT":
                response = requests.put(url, headers=headers, json=json_data, timeout=timeout)
            elif method.upper() == "DELETE":
                response = requests.delete(url, headers=headers, timeout=timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            return response
        except requests.exceptions.Timeout:
            raise Exception(f"Request to {url} timed out after {timeout} seconds")
        except requests.exceptions.ConnectionError as e:
            error_msg = str(e)
            if "nodename nor servname provided" in error_msg or "Name or service not known" in error_msg:
                raise Exception(
                    f"DNS resolution failed for {self.base_url}. "
                    f"This usually means:\n"
                    f"  1. You're not connected to the internet\n"
                    f"  2. DNS servers are not responding\n"
                    f"  3. The domain name is incorrect\n"
                    f"  4. A firewall/VPN is blocking the connection\n\n"
                    f"Try: ping {self.base_url.replace('https://', '')} or check your network settings."
                )
            raise Exception(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Request failed: {e}")
    
    def get_balance(self) -> Dict[str, Any]:
        """
        Fetches the current portfolio balance.
        
        This is a good endpoint to test authentication.
        
        Returns:
            Dictionary containing balance information
            
        Raises:
            Exception: If the request fails or returns an error
        """
        response = self._make_request("GET", "/trade-api/v2/portfolio/balance")
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(
                f"Failed to get balance: {response.status_code} - {response.text}"
            )
    
    def get_markets(
        self,
        limit: int = 10,
        cursor: Optional[str] = None,
        status: str = "open"
    ) -> Dict[str, Any]:
        """
        Fetches a list of markets.
        
        Args:
            limit: Maximum number of markets to return
            cursor: Pagination cursor (for getting more results)
            status: Market status filter ("open", "closed", etc.)
            
        Returns:
            Dictionary containing market list and pagination info
        """
        params = {
            "limit": limit,
            "status": status,
        }
        if cursor:
            params["cursor"] = cursor
        
        # Build query string manually since _make_request handles params differently
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        path_with_params = f"/trade-api/v2/markets?{query_string}"
        response = self._make_request("GET", path_with_params)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(
                f"Failed to get markets: {response.status_code} - {response.text}"
            )
    
    def get_series(self, limit: int = 200) -> Dict[str, Any]:
        """
        Fetches a list of series.
        
        Args:
            limit: Maximum number of series to return
            
        Returns:
            Dictionary containing series list
        """
        query_string = f"limit={limit}"
        path_with_params = f"/trade-api/v2/series?{query_string}"
        response = self._make_request("GET", path_with_params)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(
                f"Failed to get series: {response.status_code} - {response.text}"
            )
    
    def get_markets_by_series(
        self,
        series_ticker: str,
        limit: int = 100,
        cursor: Optional[str] = None,
        status: str = "open"
    ) -> Dict[str, Any]:
        """
        Fetches markets for a specific series with pagination support.
        
        Args:
            series_ticker: Series ticker (e.g., "INX")
            limit: Maximum number of markets to return per page
            cursor: Pagination cursor (for getting more results)
            status: Market status filter ("open", "closed", etc.)
            
        Returns:
            Dictionary containing market list and pagination info (cursor, etc.)
        """
        params = {
            "series_ticker": series_ticker,
            "limit": limit,
            "status": status,
        }
        if cursor:
            params["cursor"] = cursor
        
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        path_with_params = f"/trade-api/v2/markets?{query_string}"
        response = self._make_request("GET", path_with_params)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(
                f"Failed to get markets for series {series_ticker}: "
                f"{response.status_code} - {response.text}"
            )
    
    def get_all_markets_by_series(
        self,
        series_ticker: str,
        fetch_limit: int = 100,
        status: str = "open"
    ) -> list:
        """
        Fetches ALL markets for a series using pagination.
        
        Args:
            series_ticker: Series ticker (e.g., "INX")
            fetch_limit: Number of markets to fetch per API call
            status: Market status filter ("open", "closed", etc.)
            
        Returns:
            List of all markets for the series
        """
        all_markets = []
        cursor = None
        
        while True:
            response = self.get_markets_by_series(
                series_ticker=series_ticker,
                limit=fetch_limit,
                cursor=cursor,
                status=status
            )
            
            markets = response.get("markets", [])
            if not markets:
                break
            
            all_markets.extend(markets)
            
            # Check if there are more pages
            cursor = response.get("cursor")
            if not cursor:
                break
            
            # Safety limit: don't fetch more than 1000 markets per series
            if len(all_markets) >= 1000:
                break
        
        return all_markets
    
    def get_orderbook(self, ticker: str) -> Dict[str, Any]:
        """
        Fetches the orderbook for a specific market.
        
        The orderbook contains all current buy and sell orders for a market.
        This is what we use to detect arbitrage opportunities.
        
        Args:
            ticker: Market ticker (e.g., "INX-23DEC31-T5000")
            
        Returns:
            Dictionary containing orderbook data (extracted from nested "orderbook" key if present)
            
        Raises:
            Exception: If the request fails or returns 404
        """
        path = f"/trade-api/v2/markets/{ticker}/orderbook"
        response = self._make_request("GET", path)
        
        if response.status_code == 200:
            data = response.json()
            # Handle nested structure: {"orderbook": {...}} -> {...}
            if isinstance(data, dict) and "orderbook" in data:
                return data["orderbook"]
            return data
        elif response.status_code == 404:
            raise Exception(f"Orderbook not found (404) for {ticker}")
        else:
            raise Exception(
                f"Failed to get orderbook for {ticker}: "
                f"{response.status_code} - {response.text}"
            )
