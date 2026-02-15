"""
Certificate model
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class Certificate(Base):
    """
    Certificate model for storing SSL/TLS certificate information
    """
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True, index=True)

    # Domain information
    domain = Column(String(255), nullable=False, index=True)
    san_domains = Column(Text, nullable=True)  # JSON array of SAN domains

    # File paths
    cert_path = Column(String(512), nullable=True)
    key_path = Column(String(512), nullable=True)
    fullchain_path = Column(String(512), nullable=True)
    csr_path = Column(String(512), nullable=True)

    # Certificate details
    issuer = Column(String(255), nullable=True)
    serial_number = Column(String(255), nullable=True)
    key_type = Column(String(50), default="RSA")
    key_size = Column(Integer, default=2048)

    # Validity
    issued_at = Column(DateTime, nullable=True)
    expire_at = Column(DateTime, nullable=True)

    # Status
    status = Column(String(50), default="pending", index=True)
    # Status values: pending, processing, active, expired, revoked, failed

    # Auto-renewal configuration
    auto_renew = Column(Boolean, default=True)
    renew_days = Column(Integer, default=5)  # Renew N days before expiry
    last_renew_attempt = Column(DateTime, nullable=True)
    renew_failure_count = Column(Integer, default=0)

    # Foreign keys
    dns_provider_id = Column(Integer, ForeignKey("dns_providers.id"), nullable=False)
    acme_account_id = Column(Integer, ForeignKey("acme_accounts.id"), nullable=True)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    dns_provider = relationship("DNSProvider", back_populates="certificates")
    acme_account = relationship("ACMEAccount", back_populates="certificates")
    listeners = relationship("Listener", back_populates="certificate", cascade="all, delete-orphan")
    logs = relationship("CertificateLog", back_populates="certificate", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Certificate(id={self.id}, domain={self.domain}, status={self.status})>"
