"""
Cloudflare DNS provider implementation
"""
import logging
from typing import List, Optional
import CloudFlare

from app.dns_providers.base import BaseDNSProvider
from app.core.exceptions import DNSException

logger = logging.getLogger(__name__)


class CloudflareDNSProvider(BaseDNSProvider):
    """
    Cloudflare DNS provider for DNS-01 challenge
    """

    def __init__(self, access_key: str, secret_key: str, **kwargs):
        """
        Initialize Cloudflare DNS provider

        Args:
            access_key: API token or email (for legacy API key)
            secret_key: API key (empty if using API token)
        """
        super().__init__(access_key, secret_key, **kwargs)

        # If secret_key is empty, access_key is an API token
        if not secret_key:
            self.client = CloudFlare.CloudFlare(token=access_key)
        else:
            # Legacy API key authentication
            self.client = CloudFlare.CloudFlare(email=access_key, token=secret_key)

    async def add_txt_record(self, domain: str, record_name: str, value: str) -> bool:
        """
        Add TXT record to Cloudflare DNS

        Args:
            domain: Base domain
            record_name: Full record name
            value: TXT record value

        Returns:
            True if successful
        """
        try:
            root_domain = self.get_root_domain(record_name)

            # Get zone ID
            zone_id = await self._get_zone_id(root_domain)
            if not zone_id:
                raise DNSException(f"Zone not found for domain: {root_domain}")

            existing_records = await self._get_records(zone_id, record_name, 'TXT')
            if any(record.get('content') == value for record in existing_records):
                logger.info(f"Cloudflare TXT record already exists: {record_name} = {value}")
                return True

            dns_record = {
                'name': record_name,
                'type': 'TXT',
                'content': value,
                'ttl': 120
            }

            self.client.zones.dns_records.post(zone_id, data=dns_record)
            logger.info(f"Added Cloudflare TXT record: {record_name} = {value}")

            return True

        except CloudFlare.exceptions.CloudFlareAPIError as e:
            logger.error(f"Cloudflare API error: {str(e)}")
            raise DNSException(f"Cloudflare DNS error: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to add Cloudflare TXT record: {str(e)}")
            raise DNSException(f"Cloudflare DNS error: {str(e)}")

    async def delete_txt_record(self, domain: str, record_name: str) -> bool:
        """
        Delete TXT record from Cloudflare DNS

        Args:
            domain: Base domain
            record_name: Full record name

        Returns:
            True if successful
        """
        try:
            root_domain = self.get_root_domain(record_name)

            # Get zone ID
            zone_id = await self._get_zone_id(root_domain)
            if not zone_id:
                logger.warning(f"Zone not found for domain: {root_domain}")
                return True

            records = await self._get_records(zone_id, record_name, 'TXT')
            if not records:
                logger.warning(f"TXT record not found: {record_name}")
                return True

            for record in records:
                self.client.zones.dns_records.delete(zone_id, record['id'])

            logger.info(f"Deleted {len(records)} Cloudflare TXT record(s): {record_name}")

            return True

        except CloudFlare.exceptions.CloudFlareAPIError as e:
            logger.error(f"Cloudflare API error: {str(e)}")
            raise DNSException(f"Cloudflare DNS error: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to delete Cloudflare TXT record: {str(e)}")
            raise DNSException(f"Cloudflare DNS error: {str(e)}")

    async def _get_zone_id(self, domain: str) -> Optional[str]:
        """
        Get Cloudflare zone ID for domain

        Args:
            domain: Domain name

        Returns:
            Zone ID if found
        """
        try:
            zones = self.client.zones.get(params={'name': domain})
            if zones and len(zones) > 0:
                return zones[0]['id']
            return None

        except Exception as e:
            logger.error(f"Failed to get Cloudflare zone ID: {str(e)}")
            return None

    async def _get_record(self, zone_id: str, record_name: str, record_type: str) -> Optional[dict]:
        """
        Get DNS record by name and type

        Args:
            zone_id: Cloudflare zone ID
            record_name: Record name
            record_type: Record type

        Returns:
            Record dict if found
        """
        try:
            records = self.client.zones.dns_records.get(
                zone_id,
                params={'name': record_name, 'type': record_type}
            )

            if records and len(records) > 0:
                return records[0]
            return None

        except Exception as e:
            logger.error(f"Failed to get Cloudflare record: {str(e)}")
            return None

    async def _get_records(self, zone_id: str, record_name: str, record_type: str) -> List[dict]:
        """
        Get DNS records by name and type.

        Cloudflare allows multiple TXT records with the same name. DNS-01 for
        wildcard plus apex domains depends on preserving all validation values.
        """
        try:
            records = self.client.zones.dns_records.get(
                zone_id,
                params={'name': record_name, 'type': record_type}
            )
            return list(records or [])

        except Exception as e:
            logger.error(f"Failed to get Cloudflare records: {str(e)}")
            return []
