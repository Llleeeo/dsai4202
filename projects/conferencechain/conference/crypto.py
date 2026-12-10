"""RSA-PSS signatures and password-encrypted local wallets."""

import base64
import hashlib
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def public_pem(private_key):
    return private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def attendee_id(public_key):
    """Identity is bound to the complete public-key fingerprint."""
    return hashlib.sha256(public_key.encode("ascii")).hexdigest()


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def save_wallet(path, private_key, password):
    if not password:
        raise ValueError("Wallet password cannot be empty")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pem = private_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode("utf-8")),
    )
    # Exclusive creation prevents accidentally replacing someone's existing key.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(pem)


def load_wallet(path, password):
    key = serialization.load_pem_private_key(
        Path(path).read_bytes(), password=password.encode("utf-8"))
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048:
        raise ValueError("Expected an RSA wallet with at least 2048 bits")
    return key


def _padding():
    return padding.PSS(mgf=padding.MGF1(hashes.SHA256()),
                       salt_length=padding.PSS.MAX_LENGTH)


def sign(payload, private_key):
    signature = private_key.sign(canonical(payload), _padding(), hashes.SHA256())
    record = {"payload": payload, "signature": base64.b64encode(signature).decode("ascii")}
    record["tx_id"] = digest(record)
    return record


def verify(record, public_key):
    try:
        if set(record) != {"payload", "signature", "tx_id"}:
            return False
        if record["tx_id"] != digest({"payload": record["payload"],
                                     "signature": record["signature"]}):
            return False
        key = serialization.load_pem_public_key(public_key.encode("ascii"))
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
            return False
        key.verify(base64.b64decode(record["signature"], validate=True),
                   canonical(record["payload"]), _padding(), hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError, KeyError, UnicodeError):
        return False
