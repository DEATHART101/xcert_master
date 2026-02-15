"""
Certificate Log model for audit trail
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class CertificateLog(Base):
    """
    Audit log for certificate operations
    """
    __tablename__ = "certificate_logs"

    id = Column(Integer, primary_key=True, index=True)

    # Foreign key
    certificate_id = Column(Integer, ForeignKey("certificates.id"), nullable=False)

    # Operation details
    operation = Column(String(50), nullable=False, index=True)
    # Operations: issue, renew, revoke, deploy, download

    status = Column(String(50), nullable=False)
    # Status: success, failed, in_progress

    # Details
    message = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)

    # Additional data (JSON)
    log_metadata = Column(Text, nullable=True)

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    certificate = relationship("Certificate", back_populates="logs")

    def __repr__(self):
        return f"<CertificateLog(id={self.id}, operation={self.operation}, status={self.status})>"
