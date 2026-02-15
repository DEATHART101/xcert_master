"""
ACME Account model
"""
from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
from app.services.encryption_service import EncryptionService


class ACMEAccount(Base):
    """
    ACME account for Let's Encrypt or other ACME CAs
    """
    __tablename__ = "acme_accounts"

    id = Column(Integer, primary_key=True, index=True)

    # Account information
    email = Column(String(255), nullable=False, unique=True, index=True)
    directory_url = Column(String(512), nullable=False)
    # Directory URL: https://acme-v02.api.letsencrypt.org/directory (production)
    #                https://acme-staging-v02.api.letsencrypt.org/directory (staging)

    # Account key (encrypted private key in PEM format)
    _account_key = Column("account_key", Text, nullable=False)

    # Account URI from ACME server
    account_uri = Column(String(512), nullable=True)

    # Registration details
    status = Column(String(50), default="valid")
    # Status values: valid, deactivated, revoked

    terms_of_service_agreed = Column(Integer, default=0)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    certificates = relationship("Certificate", back_populates="acme_account")

    @property
    def account_key(self) -> str:
        """Decrypt and return account private key"""
        if self._account_key:
            return EncryptionService.decrypt(self._account_key)
        return ""

    @account_key.setter
    def account_key(self, value: str):
        """Encrypt and store account private key"""
        if value:
            self._account_key = EncryptionService.encrypt(value)
        else:
            self._account_key = ""

    def __repr__(self):
        return f"<ACMEAccount(id={self.id}, email={self.email}, status={self.status})>"
