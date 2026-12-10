"""
DNS Provider API endpoints
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DNSProvider
from app.schemas.dns_provider import (
    DNSProviderCreate,
    DNSProviderUpdate,
    DNSProviderResponse,
    DNSProviderListResponse
)
from app.dns_providers.factory import DNSProviderFactory
from app.core.security import get_current_user_optional
from app.core.exceptions import DNSException

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=DNSProviderListResponse)
async def list_dns_providers(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    List DNS providers

    Args:
        skip: Number of records to skip
        limit: Maximum number of records to return
    """
    query = db.query(DNSProvider)

    # Get total count
    total = query.count()

    # Get paginated results
    providers = query.order_by(DNSProvider.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "total": total,
        "items": providers
    }


@router.post("", response_model=DNSProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_dns_provider(
    provider_data: DNSProviderCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Create new DNS provider

    Args:
        provider_data: DNS provider creation data
    """
    # Validate provider type
    supported_providers = DNSProviderFactory.get_supported_providers()
    if provider_data.provider_type.lower() not in supported_providers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider type. Supported types: {', '.join(supported_providers)}"
        )

    # Create provider
    provider = DNSProvider(
        name=provider_data.name,
        provider_type=provider_data.provider_type.lower(),
        config=provider_data.config
    )

    # Set encrypted credentials
    provider.access_key = provider_data.access_key
    provider.secret_key = provider_data.secret_key or ""

    db.add(provider)
    db.commit()
    db.refresh(provider)

    logger.info(f"Created DNS provider: {provider.name} ({provider.provider_type})")

    return provider


@router.get("/{provider_id}", response_model=DNSProviderResponse)
async def get_dns_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Get DNS provider details

    Args:
        provider_id: DNS provider ID
    """
    provider = db.query(DNSProvider).filter(DNSProvider.id == provider_id).first()

    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNS provider not found")

    return provider


@router.put("/{provider_id}", response_model=DNSProviderResponse)
async def update_dns_provider(
    provider_id: int,
    provider_data: DNSProviderUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Update DNS provider

    Args:
        provider_id: DNS provider ID
        provider_data: DNS provider update data
    """
    provider = db.query(DNSProvider).filter(DNSProvider.id == provider_id).first()

    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNS provider not found")

    # Update fields
    if provider_data.name is not None:
        provider.name = provider_data.name

    if provider_data.access_key is not None:
        provider.access_key = provider_data.access_key

    if provider_data.secret_key is not None:
        provider.secret_key = provider_data.secret_key

    if provider_data.config is not None:
        provider.config = provider_data.config

    if provider_data.is_active is not None:
        provider.is_active = provider_data.is_active

    db.commit()
    db.refresh(provider)

    logger.info(f"Updated DNS provider: {provider.name}")

    return provider


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dns_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Delete DNS provider

    Args:
        provider_id: DNS provider ID
    """
    provider = db.query(DNSProvider).filter(DNSProvider.id == provider_id).first()

    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNS provider not found")

    # Check if provider is in use
    if provider.certificates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete DNS provider that is in use by certificates"
        )

    db.delete(provider)
    db.commit()

    logger.info(f"Deleted DNS provider: {provider.name}")

    return None


@router.post("/{provider_id}/test")
async def test_dns_provider(
    provider_id: int,
    test_domain: str = Query(..., description="Domain to test with"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_optional)
):
    """
    Test DNS provider connection

    Args:
        provider_id: DNS provider ID
        test_domain: Domain to test with
    """
    provider = db.query(DNSProvider).filter(DNSProvider.id == provider_id).first()

    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNS provider not found")

    try:
        # Create provider instance
        dns_provider = DNSProviderFactory.create(provider)

        # Test by adding and removing a TXT record
        test_record_name = f"_acme-challenge-test.{test_domain}"
        test_value = "xcert-test-value"

        # Add record
        await dns_provider.add_txt_record(test_domain, test_record_name, test_value)

        logger.info(f"Successfully added test TXT record for {provider.name}")

        # Clean up - delete record
        try:
            await dns_provider.delete_txt_record(test_domain, test_record_name)
        except Exception as e:
            logger.warning(f"Failed to cleanup test record: {str(e)}")

        return {
            "success": True,
            "message": f"DNS provider '{provider.name}' is working correctly"
        }

    except DNSException as e:
        logger.error(f"DNS provider test failed: {str(e)}")
        return {
            "success": False,
            "message": str(e)
        }

    except Exception as e:
        logger.error(f"DNS provider test failed: {str(e)}")
        return {
            "success": False,
            "message": f"Test failed: {str(e)}"
        }


@router.get("/supported-types")
async def get_supported_types():
    """
    Get list of supported DNS provider types
    """
    return {
        "types": DNSProviderFactory.get_supported_providers()
    }
