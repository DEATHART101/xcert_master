"""
Base DNS provider interface

All DNS providers must implement this interface
"""
from abc import ABC, abstractmethod
import logging
import time
import dns.resolver

logger = logging.getLogger(__name__)


class BaseDNSProvider(ABC):
    """
    Abstract base class for DNS providers
    """

    def __init__(self, access_key: str, secret_key: str, **kwargs):
        """
        Initialize DNS provider

        Args:
            access_key: API access key
            secret_key: API secret key
            **kwargs: Additional provider-specific configuration
        """
        self.access_key = access_key
        self.secret_key = secret_key
        self.config = kwargs

    @abstractmethod
    async def add_txt_record(self, domain: str, record_name: str, value: str) -> bool:
        """
        Add TXT record for DNS-01 challenge

        Args:
            domain: Base domain (e.g., example.com)
            record_name: Full record name (e.g., _acme-challenge.example.com)
            value: TXT record value

        Returns:
            True if successful

        Raises:
            DNSException: If operation fails
        """
        pass

    @abstractmethod
    async def delete_txt_record(self, domain: str, record_name: str) -> bool:
        """
        Delete TXT record after challenge

        Args:
            domain: Base domain
            record_name: Full record name

        Returns:
            True if successful

        Raises:
            DNSException: If operation fails
        """
        pass

    async def verify_txt_record(
        self,
        record_name: str,
        expected_value: str,
        max_attempts: int = 10,
        delay: int = 5
    ) -> bool:
        """
        Verify TXT record is propagated

        Args:
            record_name: Record name to verify
            expected_value: Expected value
            max_attempts: Maximum verification attempts
            delay: Delay between attempts in seconds

        Returns:
            True if verified
        """
        for attempt in range(max_attempts):
            try:
                answers = dns.resolver.resolve(record_name, 'TXT')
                for rdata in answers:
                    for txt_string in rdata.strings:
                        if txt_string.decode() == expected_value:
                            logger.info(f"TXT record verified: {record_name}")
                            return True

                logger.warning(f"TXT record not yet propagated (attempt {attempt + 1}/{max_attempts})")
                time.sleep(delay)

            except dns.resolver.NXDOMAIN:
                logger.warning(f"Domain not found (attempt {attempt + 1}/{max_attempts})")
                time.sleep(delay)
            except Exception as e:
                logger.error(f"Error verifying TXT record: {str(e)}")
                time.sleep(delay)

        return False

    def get_root_domain(self, domain: str) -> str:
        """
        Extract root domain from FQDN

        Args:
            domain: Full domain name (e.g., _acme-challenge.sub.example.com)

        Returns:
            Root domain (e.g., example.com)
        """
        parts = domain.rstrip('.').split('.')
        if len(parts) >= 2:
            # Handle common TLDs and country codes
            # For simplicity, assume last two parts are the root domain
            # TODO: Use public suffix list for more accurate detection
            return '.'.join(parts[-2:])
        return domain

    def get_subdomain(self, full_domain: str, root_domain: str) -> str:
        """
        Extract subdomain from full domain

        Args:
            full_domain: Full domain (e.g., _acme-challenge.sub.example.com)
            root_domain: Root domain (e.g., example.com)

        Returns:
            Subdomain (e.g., _acme-challenge.sub)
        """
        if full_domain.endswith('.' + root_domain):
            return full_domain[:-len(root_domain) - 1]
        elif full_domain == root_domain:
            return '@'
        return full_domain
