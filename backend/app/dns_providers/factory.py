"""
DNS Provider factory for creating provider instances
"""
import logging
from typing import Optional
import json

from app.dns_providers.base import BaseDNSProvider
from app.dns_providers.aliyun import AliyunDNSProvider
from app.dns_providers.tencentcloud import TencentCloudDNSProvider
from app.dns_providers.cloudflare import CloudflareDNSProvider
from app.models.dns_provider import DNSProvider
from app.core.exceptions import DNSException

logger = logging.getLogger(__name__)


class DNSProviderFactory:
    """
    Factory for creating DNS provider instances
    """

    _providers = {
        'aliyun': AliyunDNSProvider,
        'tencentcloud': TencentCloudDNSProvider,
        'cloudflare': CloudflareDNSProvider,
    }

    @classmethod
    def create(cls, dns_provider: DNSProvider) -> BaseDNSProvider:
        """
        Create DNS provider instance from database model

        Args:
            dns_provider: DNSProvider model instance

        Returns:
            DNS provider instance

        Raises:
            DNSException: If provider type is not supported
        """
        provider_type = dns_provider.provider_type.lower()

        if provider_type not in cls._providers:
            raise DNSException(f"Unsupported DNS provider type: {provider_type}")

        # Get provider class
        provider_class = cls._providers[provider_type]

        # Parse additional config
        config = {}
        if dns_provider.config:
            try:
                config = json.loads(dns_provider.config)
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON config for DNS provider {dns_provider.id}")

        # Create provider instance
        try:
            provider = provider_class(
                access_key=dns_provider.access_key,
                secret_key=dns_provider.secret_key,
                **config
            )
            logger.info(f"Created DNS provider: {provider_type}")
            return provider

        except Exception as e:
            logger.error(f"Failed to create DNS provider: {str(e)}")
            raise DNSException(f"Failed to create DNS provider: {str(e)}")

    @classmethod
    def get_supported_providers(cls) -> list:
        """
        Get list of supported provider types

        Returns:
            List of provider type strings
        """
        return list(cls._providers.keys())
