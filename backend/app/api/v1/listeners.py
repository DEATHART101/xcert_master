"""
Listener API endpoints
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import Listener, Certificate
from app.schemas.listener import (
    ListenerCreate,
    ListenerUpdate,
    ListenerResponse,
    ListenerListResponse
)
from app.services.ssh_service import SSHService
from app.services.tencent_cdn_service import TencentCDNService
from app.core.security import get_current_user_optional
from app.core.exceptions import CertificateException, SSHException

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=ListenerListResponse)
async def list_listeners(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    certificate_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    List listeners with optional filtering

    Args:
        skip: Number of records to skip
        limit: Maximum number of records to return
        certificate_id: Filter by certificate ID
    """
    query = db.query(Listener)

    # Apply filters
    if certificate_id:
        query = query.filter(Listener.certificate_id == certificate_id)

    # Get total count
    total = query.count()

    # Get paginated results
    listeners = query.order_by(Listener.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "total": total,
        "items": listeners
    }


@router.post("", response_model=ListenerResponse, status_code=status.HTTP_201_CREATED)
async def create_listener(
    listener_data: ListenerCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Create new listener

    Args:
        listener_data: Listener creation data
    """
    # Verify certificate exists
    certificate = db.query(Certificate).filter(
        Certificate.id == listener_data.certificate_id
    ).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    # Validate listener type
    if listener_data.listener_type not in ['ssh', 'webhook', 'local', 'tencent_cdn']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid listener type. Supported types: ssh, webhook, local, tencent_cdn"
        )

    # Validate SSH configuration
    if listener_data.listener_type == 'ssh':
        if not all([listener_data.ssh_host, listener_data.ssh_user, listener_data.ssh_auth_type]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SSH host, user, and auth type are required for SSH listeners"
            )

        if listener_data.ssh_auth_type == 'password' and not listener_data.ssh_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SSH password is required for password authentication"
            )

        if listener_data.ssh_auth_type == 'key' and not listener_data.ssh_private_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SSH private key is required for key authentication"
            )

    if listener_data.listener_type == 'tencent_cdn':
        if not all([listener_data.cloud_secret_id, listener_data.cloud_secret_key, listener_data.cdn_domains]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tencent Cloud SecretId, SecretKey, and CDN domains are required"
            )

    # Create listener
    listener = Listener(
        certificate_id=listener_data.certificate_id,
        name=listener_data.name,
        listener_type=listener_data.listener_type,
        ssh_host=listener_data.ssh_host,
        ssh_port=listener_data.ssh_port,
        ssh_user=listener_data.ssh_user,
        ssh_auth_type=listener_data.ssh_auth_type,
        remote_cert_path=listener_data.remote_cert_path,
        remote_key_path=listener_data.remote_key_path,
        remote_fullchain_path=listener_data.remote_fullchain_path,
        post_deploy_command=listener_data.post_deploy_command,
        webhook_url=listener_data.webhook_url,
        webhook_headers=listener_data.webhook_headers,
        cdn_domains=listener_data.cdn_domains,
    )

    # Set encrypted credentials
    if listener_data.ssh_password:
        listener.ssh_password = listener_data.ssh_password

    if listener_data.ssh_private_key:
        listener.ssh_private_key = listener_data.ssh_private_key

    if listener_data.cloud_secret_id:
        listener.cloud_secret_id = listener_data.cloud_secret_id

    if listener_data.cloud_secret_key:
        listener.cloud_secret_key = listener_data.cloud_secret_key

    db.add(listener)
    db.commit()
    db.refresh(listener)

    logger.info(f"Created listener: {listener.name} ({listener.listener_type})")

    return listener


@router.get("/{listener_id}", response_model=ListenerResponse)
async def get_listener(
    listener_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Get listener details

    Args:
        listener_id: Listener ID
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    return listener


@router.post("/{listener_id}/duplicate", response_model=ListenerResponse, status_code=status.HTTP_201_CREATED)
async def duplicate_listener(
    listener_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Duplicate listener with the same configuration.

    The duplicated listener is created deactivated by default and its name
    receives a copy suffix.
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    duplicated_listener = Listener(
        certificate_id=listener.certificate_id,
        name=f"{listener.name} Copy",
        listener_type=listener.listener_type,
        ssh_host=listener.ssh_host,
        ssh_port=listener.ssh_port,
        ssh_user=listener.ssh_user,
        ssh_auth_type=listener.ssh_auth_type,
        remote_cert_path=listener.remote_cert_path,
        remote_key_path=listener.remote_key_path,
        remote_fullchain_path=listener.remote_fullchain_path,
        post_deploy_command=listener.post_deploy_command,
        webhook_url=listener.webhook_url,
        webhook_headers=listener.webhook_headers,
        cdn_domains=listener.cdn_domains,
        is_active=0,
    )

    # Copy encrypted credentials without exposing them via the API.
    duplicated_listener._ssh_password = listener._ssh_password
    duplicated_listener._ssh_private_key = listener._ssh_private_key
    duplicated_listener._cloud_secret_id = listener._cloud_secret_id
    duplicated_listener._cloud_secret_key = listener._cloud_secret_key

    db.add(duplicated_listener)
    db.commit()
    db.refresh(duplicated_listener)

    logger.info(f"Duplicated listener {listener.id} -> {duplicated_listener.id}")

    return duplicated_listener


@router.put("/{listener_id}", response_model=ListenerResponse)
async def update_listener(
    listener_id: int,
    listener_data: ListenerUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Update listener

    Args:
        listener_id: Listener ID
        listener_data: Listener update data
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    if listener_data.certificate_id is not None:
        certificate = db.query(Certificate).filter(
            Certificate.id == listener_data.certificate_id
        ).first()

        if not certificate:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

        listener.certificate_id = listener_data.certificate_id

    # Update fields
    if listener_data.name is not None:
        listener.name = listener_data.name

    if listener_data.ssh_host is not None:
        listener.ssh_host = listener_data.ssh_host

    if listener_data.ssh_port is not None:
        listener.ssh_port = listener_data.ssh_port

    if listener_data.ssh_user is not None:
        listener.ssh_user = listener_data.ssh_user

    if listener_data.ssh_auth_type is not None:
        listener.ssh_auth_type = listener_data.ssh_auth_type

    if listener_data.ssh_password is not None:
        listener.ssh_password = listener_data.ssh_password

    if listener_data.ssh_private_key is not None:
        listener.ssh_private_key = listener_data.ssh_private_key

    if listener_data.remote_cert_path is not None:
        listener.remote_cert_path = listener_data.remote_cert_path

    if listener_data.remote_key_path is not None:
        listener.remote_key_path = listener_data.remote_key_path

    if listener_data.remote_fullchain_path is not None:
        listener.remote_fullchain_path = listener_data.remote_fullchain_path

    if listener_data.post_deploy_command is not None:
        listener.post_deploy_command = listener_data.post_deploy_command

    if listener_data.webhook_url is not None:
        listener.webhook_url = listener_data.webhook_url

    if listener_data.webhook_headers is not None:
        listener.webhook_headers = listener_data.webhook_headers

    if listener_data.cloud_secret_id is not None:
        listener.cloud_secret_id = listener_data.cloud_secret_id

    if listener_data.cloud_secret_key is not None:
        listener.cloud_secret_key = listener_data.cloud_secret_key

    if listener_data.cdn_domains is not None:
        listener.cdn_domains = listener_data.cdn_domains

    if listener_data.is_active is not None:
        listener.is_active = listener_data.is_active

    db.commit()
    db.refresh(listener)

    logger.info(f"Updated listener: {listener.name}")

    return listener


@router.delete("/{listener_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_listener(
    listener_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Delete listener

    Args:
        listener_id: Listener ID
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    db.delete(listener)
    db.commit()

    logger.info(f"Deleted listener: {listener.name}")

    return None


@router.post("/{listener_id}/test")
async def test_listener(
    listener_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Test listener connection

    Args:
        listener_id: Listener ID
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    if listener.listener_type == 'tencent_cdn':
        try:
            return TencentCDNService(listener).test_connection()
        except CertificateException as e:
            return {
                "success": False,
                "message": str(e)
            }

    if listener.listener_type != 'ssh':
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Testing not supported for listener type '{listener.listener_type}'"
        )

    try:
        ssh_service = SSHService(listener)
        result = ssh_service.test_connection()

        return result

    except SSHException as e:
        return {
            "success": False,
            "message": str(e)
        }


@router.post("/{listener_id}/push")
async def push_to_listener(
    listener_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Push certificate to specific listener

    Args:
        listener_id: Listener ID
    """
    listener = db.query(Listener).filter(Listener.id == listener_id).first()

    if not listener:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listener not found")

    certificate = listener.certificate

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    if not certificate.cert_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Certificate files not available"
        )

    try:
        if listener.listener_type == 'ssh':
            ssh_service = SSHService(listener)
            result = ssh_service.deploy_certificate(certificate)
        elif listener.listener_type == 'tencent_cdn':
            result = TencentCDNService(listener).deploy_certificate(certificate)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Push not supported for listener type '{listener.listener_type}'"
            )

        listener.last_deploy_at = datetime.utcnow()
        listener.last_deploy_status = 'success'
        listener.last_deploy_message = 'Certificate deployed successfully'
        db.commit()

        return {
            "success": True,
            "message": "Certificate deployed successfully",
            "details": result
        }

    except (CertificateException, SSHException) as e:
        listener.last_deploy_at = datetime.utcnow()
        listener.last_deploy_status = 'failed'
        listener.last_deploy_message = str(e)
        db.commit()

        return {
            "success": False,
            "message": str(e)
        }
