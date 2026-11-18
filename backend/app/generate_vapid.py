"""Run in the API container; prints a new key pair for .env once.

IMPORTANT: creating a new pair invalidates previous push subscriptions.
"""
from __future__ import annotations
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization


def generate() -> dict[str, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return {
        "VAPID_PRIVATE_KEY": base64.urlsafe_b64encode(private).decode().rstrip("="),
        "VAPID_PUBLIC_KEY": base64.urlsafe_b64encode(public).decode().rstrip("="),
    }


if __name__ == "__main__":
    for key, value in generate().items():
        print(f"{key}={value}")
