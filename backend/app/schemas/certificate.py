"""
Certificate Pydantic schemas for API validation
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class CertificateCreate(BaseModel):
    """Schema for creating a new certificate"""
    domain: str = Field(..., description="Primary domain name (e.g., *.example.com)")
    san_domains: Optional[List[str]] = Field(None, description="Subject Alternative Names")
    dns_provider_id: int = Field(..., description="DNS provider ID")
    acme_account_id: Optional[int] = Field(None, description="ACME account ID (optional)")
    auto_renew: bool = Field(True, description="Enable automatic renewal")
    renew_days: int = Field(5, description="Days before expiry to renew", ge=1, le=30)
    key_size: int = Field(2048, description="RSA key size", ge=2048, le=4096)


class CertificateUpdate(BaseModel):
    """Schema for updating certificate configuration"""
    dns_provider_id: Optional[int] = None
    auto_renew: Optional[bool] = None
    renew_days: Optional[int] = Field(None, ge=1, le=30)


class CertificateResponse(BaseModel):
    """Schema for certificate response"""
    id: int
    domain: str
    san_domains: Optional[str]
    status: str
    issuer: Optional[str]
    serial_number: Optional[str]
    issued_at: Optional[datetime]
    expire_at: Optional[datetime]
    auto_renew: bool
    renew_days: int
    key_type: str
    key_size: int
    dns_provider_id: int
    acme_account_id: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CertificateListResponse(BaseModel):
    """Schema for certificate list response"""
    total: int
    items: List[CertificateResponse]
