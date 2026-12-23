"""Verifies that an update really comes from Nordlicht before it is installed."""
import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

# Nordlicht's release signing key (public half). The private half never leaves the release pipeline.
RELEASE_KEY = serialization.load_pem_public_key(b"""-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE51H+VcRHzYBr0/T91g2E0hFc5QTZ
VfOE2lhEKLXisjlkYE/5buum15qrHhC5Ca600R0zbbzZ5wPgzNfuoDNwfw==
-----END PUBLIC KEY-----
""")


class InvalidRelease(Exception):
    pass


def verify(data: bytes, bundle: str) -> None:
    """Checks a Sigstore bundle written by 'cosign sign-blob --bundle' against the release key."""
    try:
        sig = json.loads(bundle)["messageSignature"]
        digest = base64.b64decode(sig["messageDigest"]["digest"])
        signature = base64.b64decode(sig["signature"])
    except (ValueError, KeyError, TypeError) as e:
        raise InvalidRelease(f"unreadable signature bundle: {e}")
    if digest != hashlib.sha256(data).digest():
        raise InvalidRelease("file does not match the signed digest")
    try:
        RELEASE_KEY.verify(signature, data, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise InvalidRelease("signature is not from Nordlicht's release key")
