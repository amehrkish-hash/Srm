"""Password hashing primitives (PBKDF2-HMAC-SHA256)."""

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
SALT_BYTES = 16
KEY_BYTES = 32
MIN_PASSWORD_LENGTH = 12


def hash_password(password: str) -> str:
    """Return a salted, versioned password hash. Never store plaintext passwords."""
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > 1024:
        raise ValueError("Password is too long.")
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=KEY_BYTES)
    return f"{ALGORITHM}\u0024{ITERATIONS}\u0024{salt.hex()}\u0024{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification; malformed/unsupported hashes fail closed."""
    try:
        algorithm, iterations_text, salt_hex, digest_hex = stored_hash.split("\u0024", 3)
        iterations = int(iterations_text)
        if algorithm != ALGORITHM or not 100_000 <= iterations <= 2_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        if len(salt) != SALT_BYTES or len(expected) != KEY_BYTES:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=KEY_BYTES)
        return hmac.compare_digest(actual, expected)
    except (AttributeError, TypeError, ValueError):
        return False
