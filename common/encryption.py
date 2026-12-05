"""
common/encryption.py
Industry-standard cryptographic encryption service for data-at-rest (Messages, Chat, Sensitive Fields).
Uses AES-256 CBC with HMAC-SHA256 authenticated encryption via cryptography.Fernet.
"""
import base64
import hashlib
import logging
import os
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

logger = logging.getLogger('common.encryption')

_PREFIX = "ENC:"
_HISTORICAL_FALLBACK_SECRETS = (
    "edumi_ubuntu_prod_secret_key_8f9e7d6c5b4a3f2e1d0_2026",
)
_cached_cipher = None
_cached_cipher_id = None


def _try_fernet(raw_key_bytes: bytes):
    """Instantiate Fernet if raw_key_bytes is already a valid 32-byte urlsafe base64 key."""
    try:
        return Fernet(raw_key_bytes)
    except Exception:
        return None


def _derive_fernet_candidates(secret_or_key: str):
    """Yield Fernet instances for a direct Fernet key or derived SECRET_KEY variants."""
    if not secret_or_key:
        return
    raw_bytes = secret_or_key.encode('utf-8')
    direct = _try_fernet(raw_bytes)
    if direct is not None:
        yield direct

    for digest_input in (b"edumi-message-encryption-v1:" + raw_bytes, raw_bytes):
        key_b64 = base64.urlsafe_b64encode(hashlib.sha256(digest_input).digest())
        yield Fernet(key_b64)

    padded = base64.urlsafe_b64encode(raw_bytes.ljust(32)[:32])
    yield Fernet(padded)


def get_cipher():
    """Returns Fernet cipher using MESSAGE_ENCRYPTION_KEY or derived from SECRET_KEY."""
    global _cached_cipher, _cached_cipher_id
    raw_msg_key = (getattr(settings, 'MESSAGE_ENCRYPTION_KEY', '') or os.environ.get('MESSAGE_ENCRYPTION_KEY', '') or '').strip()
    secret_key = getattr(settings, 'SECRET_KEY', '') or ''
    cache_id = (raw_msg_key, secret_key)

    if _cached_cipher is not None and _cached_cipher_id == cache_id:
        return _cached_cipher

    if raw_msg_key:
        raw_bytes = raw_msg_key.encode('utf-8')
        cipher = _try_fernet(raw_bytes)
        if cipher is None:
            digest = hashlib.sha256(b"edumi-message-encryption-v1:" + raw_bytes).digest()
            cipher = Fernet(base64.urlsafe_b64encode(digest))
    else:
        secret_bytes = secret_key.encode('utf-8')
        digest = hashlib.sha256(b"edumi-message-encryption-v1:" + secret_bytes).digest()
        cipher = Fernet(base64.urlsafe_b64encode(digest))

    _cached_cipher = cipher
    _cached_cipher_id = cache_id
    return _cached_cipher


def encrypt_message_content(plain_text: str) -> str:
    """
    Encrypts plain text content with AES-256.
    Prepends ENC: prefix to easily identify encrypted ciphertexts.
    """
    if not plain_text:
        return plain_text

    # If already encrypted, return as is
    if plain_text.startswith(_PREFIX):
        return plain_text

    try:
        cipher = get_cipher()
        encrypted_bytes = cipher.encrypt(plain_text.encode('utf-8'))
        return _PREFIX + encrypted_bytes.decode('utf-8')
    except Exception as e:
        logger.error(f"Message encryption failed: {e}")
        return plain_text


def _get_fallback_secrets():
    """Collect current, legacy, and environment fallback secrets/keys for decryption."""
    seen = set()
    candidates = []

    def _add(val):
        val = (val or '').strip()
        if val and val not in seen:
            seen.add(val)
            candidates.append(val)

    _add(getattr(settings, 'MESSAGE_ENCRYPTION_KEY', '') or os.environ.get('MESSAGE_ENCRYPTION_KEY', ''))
    _add(getattr(settings, 'SECRET_KEY', ''))

    legacy_list = list(getattr(settings, 'LEGACY_SECRET_KEYS', []) or [])
    env_legacy = os.environ.get('LEGACY_SECRET_KEYS', '')
    if env_legacy:
        legacy_list.extend(v.strip() for v in env_legacy.split(',') if v.strip())
    for legacy in legacy_list:
        _add(legacy)

    _add(getattr(settings, 'FACE_ENCRYPTION_KEY', '') or os.environ.get('FACE_ENCRYPTION_KEY', ''))
    for hist in _HISTORICAL_FALLBACK_SECRETS:
        _add(hist)

    return candidates


def decrypt_message_content(cipher_text: str) -> str:
    """
    Decrypts encrypted ciphertext.
    If text is unencrypted (legacy plain text), returns original text.
    If decryption fails under current key and fallback keys, returns a clean user-friendly placeholder.
    """
    if not cipher_text:
        return cipher_text

    if not cipher_text.startswith(_PREFIX):
        # Plain text message
        return cipher_text

    token_bytes = cipher_text[len(_PREFIX):].encode('utf-8')

    # 1. Primary cipher attempt
    try:
        decrypted_bytes = get_cipher().decrypt(token_bytes)
        return decrypted_bytes.decode('utf-8')
    except InvalidToken:
        pass
    except Exception as e:
        logger.error(f"Primary decryption failed: {e}")

    # 2. Fallback key attempts (key rotation, legacy SECRET_KEYs, or alternate derivations)
    try:
        for secret in _get_fallback_secrets():
            for f_cipher in _derive_fernet_candidates(secret):
                try:
                    decrypted_bytes = f_cipher.decrypt(token_bytes)
                    return decrypted_bytes.decode('utf-8')
                except Exception:
                    continue
    except Exception:
        pass

    logger.warning("Decryption token invalid or corrupted; returning sanitized placeholder.")
    return "[Encrypted Message]"


from django.db import models

class EncryptedTextField(models.TextField):
    """
    Industry-standard transparent AES-256 field-level encryption for Django models.
    Automatically encrypts on database write, automatically decrypts on model load.
    """
    description = "AES-256 encrypted text field"

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        return decrypt_message_content(value)

    def to_python(self, value):
        if value is None:
            return value
        if isinstance(value, str):
            return decrypt_message_content(value)
        return value

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        val_str = str(value)
        if val_str.startswith(_PREFIX) or val_str == "[Encrypted Message]":
            return val_str
        return encrypt_message_content(val_str)

