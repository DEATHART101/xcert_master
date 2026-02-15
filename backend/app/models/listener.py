"""
Listener model for certificate deployment
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
from app.services.encryption_service import EncryptionService


class Listener(Base):
    """
    Listener configuration for certificate deployment (SSH, webhook, local)
    """
    __tablename__ = "listeners"

    id = Column(Integer, primary_key=True, index=True)

    # Foreign key
    certificate_id = Column(Integer, ForeignKey("certificates.id"), nullable=False)

    # Basic information
    name = Column(String(255), nullable=False)
    listener_type = Column(String(50), nullable=False)
    # Listener types: ssh, webhook, local

    # SSH configuration
    ssh_host = Column(String(255), nullable=True)
    ssh_port = Column(Integer, default=22)
    ssh_user = Column(String(100), nullable=True)
    ssh_auth_type = Column(String(50), nullable=True)  # password, key
    _ssh_password = Column("ssh_password", Text, nullable=True)  # Encrypted
    _ssh_private_key = Column("ssh_private_key", Text, nullable=True)  # Encrypted

    # Remote paths
    remote_cert_path = Column(String(512), nullable=True)
    remote_key_path = Column(String(512), nullable=True)
    remote_fullchain_path = Column(String(512), nullable=True)

    # Post-deployment
    post_deploy_command = Column(Text, nullable=True)

    # Webhook configuration
    webhook_url = Column(String(512), nullable=True)
    webhook_headers = Column(Text, nullable=True)  # JSON

    # Status
    is_active = Column(Integer, default=1)
    last_deploy_at = Column(DateTime, nullable=True)
    last_deploy_status = Column(String(50), nullable=True)
    last_deploy_message = Column(Text, nullable=True)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    certificate = relationship("Certificate", back_populates="listeners")

    @property
    def ssh_password(self) -> str:
        """Decrypt and return SSH password"""
        if self._ssh_password:
            return EncryptionService.decrypt(self._ssh_password)
        return ""

    @ssh_password.setter
    def ssh_password(self, value: str):
        """Encrypt and store SSH password"""
        if value:
            self._ssh_password = EncryptionService.encrypt(value)
        else:
            self._ssh_password = ""

    @property
    def ssh_private_key(self) -> str:
        """Decrypt and return SSH private key"""
        if self._ssh_private_key:
            return EncryptionService.decrypt(self._ssh_private_key)
        return ""

    @ssh_private_key.setter
    def ssh_private_key(self, value: str):
        """Encrypt and store SSH private key"""
        if value:
            self._ssh_private_key = EncryptionService.encrypt(value)
        else:
            self._ssh_private_key = ""

    def __repr__(self):
        return f"<Listener(id={self.id}, name={self.name}, type={self.listener_type})>"
