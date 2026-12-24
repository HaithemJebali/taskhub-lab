"""Verifies that an update really comes from Nordlicht before it is installed."""
import base64
import email.parser
import hashlib
import io
import json
import zipfile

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


def check_version(wheel: bytes, offered: str, installed: str) -> None:
    """Refuses a signed but older package: the version inside the wheel must be the one offered,
    and newer than the installed one. A signature says who built a package, not that it is current."""
    try:
        with zipfile.ZipFile(io.BytesIO(wheel)) as z:
            name = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
            version = email.parser.Parser().parsestr(z.read(name).decode())["Version"]
    except (zipfile.BadZipFile, StopIteration, KeyError, UnicodeDecodeError) as e:
        raise InvalidRelease(f"not a readable wheel: {e}")
    if version != offered:
        raise InvalidRelease(f"the package is version {version}, not the offered {offered}")
    if _tuple(version) <= _tuple(installed):
        raise InvalidRelease(f"version {version} is not newer than the installed {installed}")


def _tuple(v: str):
    return tuple(int(part) for part in v.split("."))
