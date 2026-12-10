"""
DNS Provider Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class DNSProviderCreate(BaseModel):
    """Schema for creating DNS provider"""
    name: str = Field(..., description="Provider name")
    provider_type: str = Field(..., description="Provider type (aliyun, tencentcloud, cloudflare)")
    access_key: str = Field(..., description="API access key or email")
    secret_key: Optional[str] = Field("", description="API secret key or token")
    config: Optional[str] = Field(None, description="Additional configuration (JSON)")


class DNSProviderUpdate(BaseModel):
    """Schema for updating DNS provider"""
    name: Optional[str] = None
    access_key: Optional[str] = None
    secret_key: Optional[str] = None
    config: Optional[str] = None
    is_active: Optional[int] = None


class DNSProviderResponse(BaseModel):
    """Schema for DNS provider response"""
    id: int
    name: str
    provider_type: str
    is_active: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DNSProviderListResponse(BaseModel):
    """Schema for DNS provider list response"""
    total: int
    items: List[DNSProviderResponse]
