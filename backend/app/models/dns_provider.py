"""
DNS Provider model
"""
from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
from app.services.encryption_service import EncryptionService


class DNSProvider(Base):
    """
    DNS provider configuration for DNS-01 ACME challenges
    """
    __tablename__ = "dns_providers"

    id = Column(Integer, primary_key=True, index=True)

    # Provider information
    name = Column(String(255), nullable=False)
    provider_type = Column(String(50), nullable=False)
    # Provider types: aliyun, tencentcloud, cloudflare

    # API credentials (encrypted)
    _access_key = Column("access_key", Text, nullable=False)
    _secret_key = Column("secret_key", Text, nullable=False)

    # Additional configuration (JSON)
    config = Column(Text, nullable=True)

    # Metadata
    is_active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    certificates = relationship("Certificate", back_populates="dns_provider")

    @property
    def access_key(self) -> str:
        """Decrypt and return access key"""
        if self._access_key:
            return EncryptionService.decrypt(self._access_key)
        return ""

    @access_key.setter
    def access_key(self, value: str):
        """Encrypt and store access key"""
        if value:
            self._access_key = EncryptionService.encrypt(value)
        else:
            self._access_key = ""

    @property
    def secret_key(self) -> str:
        """Decrypt and return secret key"""
        if self._secret_key:
            return EncryptionService.decrypt(self._secret_key)
        return ""

    @secret_key.setter
    def secret_key(self, value: str):
        """Encrypt and store secret key"""
        if value:
            self._secret_key = EncryptionService.encrypt(value)
        else:
            self._secret_key = ""

    def __repr__(self):
        return f"<DNSProvider(id={self.id}, name={self.name}, type={self.provider_type})>"
