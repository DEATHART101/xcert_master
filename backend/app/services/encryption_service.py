"""
Encryption service for sensitive data

Uses Fernet symmetric encryption to protect:
- DNS provider API keys
- SSH passwords and private keys
- ACME account private keys
"""
from cryptography.fernet import Fernet
from typing import Optional
from app.config import settings


class EncryptionService:
    """
    Singleton encryption service using Fernet symmetric encryption
    """

    _instance: Optional['EncryptionService'] = None
    _cipher: Optional[Fernet] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            # Initialize cipher with key from settings
            key = settings.ENCRYPTION_KEY
            if isinstance(key, str):
                key = key.encode()
            cls._cipher = Fernet(key)
        return cls._instance

    @classmethod
    def encrypt(cls, plaintext: str) -> str:
        """
        Encrypt plaintext string

        Args:
            plaintext: String to encrypt

        Returns:
            Encrypted string (base64 encoded)
        """
        if not plaintext:
            return ""

        instance = cls()
        encrypted = instance._cipher.encrypt(plaintext.encode())
        return encrypted.decode()

    @classmethod
    def decrypt(cls, ciphertext: str) -> str:
        """
        Decrypt ciphertext string

        Args:
            ciphertext: Encrypted string (base64 encoded)

        Returns:
            Decrypted plaintext string
        """
        if not ciphertext:
            return ""

        instance = cls()
        try:
            decrypted = instance._cipher.decrypt(ciphertext.encode())
            return decrypted.decode()
        except Exception as e:
            raise ValueError(f"Failed to decrypt data: {str(e)}")

    @classmethod
    def encrypt_bytes(cls, plaintext: bytes) -> bytes:
        """
        Encrypt plaintext bytes

        Args:
            plaintext: Bytes to encrypt

        Returns:
            Encrypted bytes
        """
        if not plaintext:
            return b""

        instance = cls()
        return instance._cipher.encrypt(plaintext)

    @classmethod
    def decrypt_bytes(cls, ciphertext: bytes) -> bytes:
        """
        Decrypt ciphertext bytes

        Args:
            ciphertext: Encrypted bytes

        Returns:
            Decrypted plaintext bytes
        """
        if not ciphertext:
            return b""

        instance = cls()
        try:
            return instance._cipher.decrypt(ciphertext)
        except Exception as e:
            raise ValueError(f"Failed to decrypt data: {str(e)}")


# Convenience functions
def encrypt(plaintext: str) -> str:
    """Encrypt plaintext string"""
    return EncryptionService.encrypt(plaintext)


def decrypt(ciphertext: str) -> str:
    """Decrypt ciphertext string"""
    return EncryptionService.decrypt(ciphertext)
