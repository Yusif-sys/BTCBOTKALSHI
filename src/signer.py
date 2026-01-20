"""
RSA signing module for Kalshi API authentication.

Kalshi uses RSA-PSS signing to authenticate API requests. This module
handles loading the private key and creating signatures for requests.

How Kalshi signing works:
1. Create a message: timestamp(ms) + HTTP_METHOD + PATH (no query params)
2. Sign the message with your private key using RSA-PSS-SHA256
3. Base64 encode the signature
4. Send the signature in the KALSHI-ACCESS-SIGNATURE header
"""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding


def load_private_key(key_path: str):
    """
    Loads a private key from a PEM file.
    
    Args:
        key_path: Path to the private key file (PEM format)
        
    Returns:
        The loaded private key object
        
    Raises:
        FileNotFoundError: If the key file doesn't exist
        ValueError: If the key file is invalid or password-protected
    """
    key_path = Path(key_path)
    
    if not key_path.exists():
        raise FileNotFoundError(f"Private key file not found: {key_path}")
    
    try:
        with open(key_path, "rb") as f:
            key_data = f.read()
        
        # Load the private key (assumes no password)
        # If your key is password-protected, you'll need to provide the password
        private_key = serialization.load_pem_private_key(
            key_data,
            password=None  # Change to b"your_password" if your key is encrypted
        )
        
        return private_key
    except Exception as e:
        raise ValueError(f"Failed to load private key: {e}")


def sign_request(private_key, timestamp_ms: str, method: str, path: str) -> str:
    """
    Signs a Kalshi API request using RSA-PSS-SHA256.
    
    The signature format is:
    message = timestamp_ms + METHOD + PATH (without query parameters)
    
    Args:
        private_key: The loaded RSA private key
        timestamp_ms: Timestamp in milliseconds (as string)
        method: HTTP method (GET, POST, etc.)
        path: API path (e.g., "/trade-api/v2/portfolio/balance")
               Query parameters are automatically stripped
        
    Returns:
        Base64-encoded signature string
    """
    # Remove query parameters from path (Kalshi doesn't include them in signature)
    # Example: "/api/v1/markets?limit=10" → "/api/v1/markets"
    path_no_query = path.split("?")[0]
    
    # Create the message to sign
    # Format: timestamp(ms) + METHOD + PATH
    # Example: "1704672000000GET/trade-api/v2/portfolio/balance"
    message = f"{timestamp_ms}{method.upper()}{path_no_query}".encode("utf-8")
    
    # Sign using RSA-PSS with SHA-256
    # PSS (Probabilistic Signature Scheme) is a secure padding scheme
    signature = private_key.sign(
        message,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),  # Mask generation function
            salt_length=padding.PSS.DIGEST_LENGTH,  # Salt length
        ),
        hashes.SHA256(),  # Hash algorithm
    )
    
    # Base64 encode the signature for transmission
    return base64.b64encode(signature).decode("utf-8")
