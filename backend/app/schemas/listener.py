"""
Listener Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ListenerCreate(BaseModel):
    """Schema for creating listener"""
    certificate_id: int = Field(..., description="Certificate ID")
    name: str = Field(..., description="Listener name")
    listener_type: str = Field(..., description="Listener type (ssh, webhook, local, tencent_cdn)")

    # SSH fields
    ssh_host: Optional[str] = Field(None, description="SSH hostname")
    ssh_port: int = Field(22, description="SSH port")
    ssh_user: Optional[str] = Field(None, description="SSH username")
    ssh_auth_type: Optional[str] = Field(None, description="SSH auth type (password, key)")
    ssh_password: Optional[str] = Field(None, description="SSH password")
    ssh_private_key: Optional[str] = Field(None, description="SSH private key")

    # Remote paths
    remote_cert_path: Optional[str] = Field(None, description="Remote certificate path")
    remote_key_path: Optional[str] = Field(None, description="Remote private key path")
    remote_fullchain_path: Optional[str] = Field(None, description="Remote fullchain path")

    # Post-deployment
    post_deploy_command: Optional[str] = Field(None, description="Command to run after deployment")

    # Webhook fields
    webhook_url: Optional[str] = Field(None, description="Webhook URL")
    webhook_headers: Optional[str] = Field(None, description="Webhook headers (JSON)")

    # Cloud API fields
    cloud_secret_id: Optional[str] = Field(None, description="Cloud API secret ID")
    cloud_secret_key: Optional[str] = Field(None, description="Cloud API secret key")
    cdn_domains: Optional[str] = Field(None, description="CDN domains (newline or comma separated)")


class ListenerUpdate(BaseModel):
    """Schema for updating listener"""
    certificate_id: Optional[int] = None
    name: Optional[str] = None
    ssh_host: Optional[str] = None
    ssh_port: Optional[int] = None
    ssh_user: Optional[str] = None
    ssh_auth_type: Optional[str] = None
    ssh_password: Optional[str] = None
    ssh_private_key: Optional[str] = None
    remote_cert_path: Optional[str] = None
    remote_key_path: Optional[str] = None
    remote_fullchain_path: Optional[str] = None
    post_deploy_command: Optional[str] = None
    webhook_url: Optional[str] = None
    webhook_headers: Optional[str] = None
    cloud_secret_id: Optional[str] = None
    cloud_secret_key: Optional[str] = None
    cdn_domains: Optional[str] = None
    is_active: Optional[int] = None


class ListenerResponse(BaseModel):
    """Schema for listener response"""
    id: int
    certificate_id: int
    name: str
    listener_type: str
    ssh_host: Optional[str]
    ssh_port: int
    ssh_user: Optional[str]
    ssh_auth_type: Optional[str]
    remote_cert_path: Optional[str]
    remote_key_path: Optional[str]
    remote_fullchain_path: Optional[str]
    post_deploy_command: Optional[str]
    webhook_url: Optional[str]
    cdn_domains: Optional[str]
    is_active: int
    last_deploy_at: Optional[datetime]
    last_deploy_status: Optional[str]
    last_deploy_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ListenerListResponse(BaseModel):
    """Schema for listener list response"""
    total: int
    items: List[ListenerResponse]
