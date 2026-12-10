"""
Certificate API endpoints
"""
from datetime import datetime
import logging
import json
import zipfile
import io
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Certificate, DNSProvider
from app.schemas.certificate import (
    CertificateCreate,
    CertificateUpdate,
    CertificateResponse,
    CertificateListResponse
)
from app.services.certificate_service import CertificateService
from app.services.ssh_service import SSHService
from app.services.tencent_cdn_service import TencentCDNService
from app.core.security import get_current_user_optional
from app.core.exceptions import CertificateException

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=CertificateListResponse)
async def list_certificates(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status_filter: Optional[str] = Query(None),
    dns_provider_id: Optional[int] = Query(None),
    domain: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    List certificates with optional filtering

    Args:
        skip: Number of records to skip
        limit: Maximum number of records to return
        status_filter: Filter by status
        dns_provider_id: Filter by DNS provider ID
        domain: Filter by domain (partial match)
    """
    query = db.query(Certificate)

    # Apply filters
    if status_filter:
        query = query.filter(Certificate.status == status_filter)

    if dns_provider_id:
        query = query.filter(Certificate.dns_provider_id == dns_provider_id)

    if domain:
        query = query.filter(Certificate.domain.like(f"%{domain}%"))

    # Get total count
    total = query.count()

    # Get paginated results
    certificates = query.order_by(Certificate.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "total": total,
        "items": certificates
    }


@router.post("", response_model=CertificateResponse, status_code=status.HTTP_201_CREATED)
async def create_certificate(
    cert_data: CertificateCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Issue new certificate

    Args:
        cert_data: Certificate creation data
    """
    try:
        cert_service = CertificateService(db)

        certificate = await cert_service.issue_certificate(
            domain=cert_data.domain,
            san_domains=cert_data.san_domains,
            dns_provider_id=cert_data.dns_provider_id,
            acme_account_id=cert_data.acme_account_id,
            auto_renew=cert_data.auto_renew,
            renew_days=cert_data.renew_days,
            key_size=cert_data.key_size
        )

        return certificate

    except CertificateException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{certificate_id}", response_model=CertificateResponse)
async def get_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Get certificate details

    Args:
        certificate_id: Certificate ID
    """
    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    return certificate


@router.put("/{certificate_id}", response_model=CertificateResponse)
async def update_certificate(
    certificate_id: int,
    cert_data: CertificateUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Update certificate configuration

    Args:
        certificate_id: Certificate ID
        cert_data: Certificate update data
    """
    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    # Update fields
    if cert_data.dns_provider_id is not None:
        dns_provider = db.query(DNSProvider).filter(DNSProvider.id == cert_data.dns_provider_id).first()
        if not dns_provider:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNS provider not found")
        certificate.dns_provider_id = cert_data.dns_provider_id

    if cert_data.auto_renew is not None:
        certificate.auto_renew = cert_data.auto_renew

    if cert_data.renew_days is not None:
        certificate.renew_days = cert_data.renew_days

    db.commit()
    db.refresh(certificate)

    return certificate


@router.delete("/{certificate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Delete certificate

    Args:
        certificate_id: Certificate ID
    """
    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    db.delete(certificate)
    db.commit()

    return None


@router.post("/{certificate_id}/renew", response_model=CertificateResponse)
async def renew_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Manually renew certificate

    Args:
        certificate_id: Certificate ID
    """
    try:
        cert_service = CertificateService(db)
        certificate = await cert_service.renew_certificate(certificate_id)

        return certificate

    except CertificateException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{certificate_id}/download")
async def download_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Download certificate files as ZIP

    Args:
        certificate_id: Certificate ID
    """
    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    if not certificate.cert_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Certificate files not found")

    try:
        # Create ZIP file in memory
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add certificate files
            if certificate.cert_path and Path(certificate.cert_path).exists():
                zip_file.write(certificate.cert_path, 'cert.pem')

            if certificate.key_path and Path(certificate.key_path).exists():
                zip_file.write(certificate.key_path, 'privkey.pem')

            if certificate.fullchain_path and Path(certificate.fullchain_path).exists():
                zip_file.write(certificate.fullchain_path, 'fullchain.pem')

            if certificate.csr_path and Path(certificate.csr_path).exists():
                zip_file.write(certificate.csr_path, 'csr.pem')

        zip_buffer.seek(0)

        # Return as streaming response
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename=certificate_{certificate_id}.zip"
            }
        )

    except Exception as e:
        logger.error(f"Failed to create certificate ZIP: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create ZIP file")


@router.post("/{certificate_id}/push")
async def push_certificate(
    certificate_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Push certificate to all active listeners

    Args:
        certificate_id: Certificate ID
    """
    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()

    if not certificate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")

    active_listeners = [l for l in certificate.listeners if l.is_active]

    if not active_listeners:
        return {"message": "No active listeners found", "results": []}

    results = []

    for listener in active_listeners:
        try:
            if listener.listener_type == 'ssh':
                ssh_service = SSHService(listener)
                result = ssh_service.deploy_certificate(certificate)
            elif listener.listener_type == 'tencent_cdn':
                result = TencentCDNService(listener).deploy_certificate(certificate)
            else:
                results.append({
                    "listener_id": listener.id,
                    "listener_name": listener.name,
                    "status": "skipped",
                    "message": f"Listener type '{listener.listener_type}' not supported"
                })
                continue

            listener.last_deploy_at = datetime.utcnow()
            listener.last_deploy_status = 'success'
            listener.last_deploy_message = 'Certificate deployed successfully'

            results.append({
                "listener_id": listener.id,
                "listener_name": listener.name,
                "status": "success",
                "message": f"Certificate deployed successfully: {result}"
            })

        except Exception as e:
            logger.error(f"Failed to deploy to listener {listener.id}: {str(e)}")

            listener.last_deploy_at = datetime.utcnow()
            listener.last_deploy_status = 'failed'
            listener.last_deploy_message = str(e)

            results.append({
                "listener_id": listener.id,
                "listener_name": listener.name,
                "status": "failed",
                "message": str(e)
            })

    db.commit()

    return {
        "message": f"Pushed to {len(active_listeners)} listener(s)",
        "results": results
    }
