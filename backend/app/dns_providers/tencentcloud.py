"""
TencentCloud DNS provider implementation
"""
import logging
from typing import Optional
from tencentcloud.common import credential
from tencentcloud.dnspod.v20210323 import dnspod_client, models

from app.dns_providers.base import BaseDNSProvider
from app.core.exceptions import DNSException

logger = logging.getLogger(__name__)


class TencentCloudDNSProvider(BaseDNSProvider):
    """
    TencentCloud DNSPod provider for DNS-01 challenge
    """

    def __init__(self, access_key: str, secret_key: str, **kwargs):
        super().__init__(access_key, secret_key, **kwargs)
        cred = credential.Credential(access_key, secret_key)
        self.client = dnspod_client.DnspodClient(cred, "")

    async def add_txt_record(self, domain: str, record_name: str, value: str) -> bool:
        """
        Add TXT record to TencentCloud DNS

        Args:
            domain: Base domain
            record_name: Full record name
            value: TXT record value

        Returns:
            True if successful
        """
        try:
            root_domain = self.get_root_domain(record_name)
            subdomain = self.get_subdomain(record_name, root_domain)

            # Always create a new record (multiple TXT records with the same
            # name are needed for wildcard + apex certificate challenges)
            request = models.CreateRecordRequest()
            request.Domain = root_domain
            request.RecordType = 'TXT'
            request.RecordLine = '默认'
            request.Value = value
            request.SubDomain = subdomain

            self.client.CreateRecord(request)
            logger.info(f"Added TencentCloud TXT record: {record_name} = {value}")

            return True

        except Exception as e:
            logger.error(f"Failed to add TencentCloud TXT record: {str(e)}")
            raise DNSException(f"TencentCloud DNS error: {str(e)}")

    async def delete_txt_record(self, domain: str, record_name: str) -> bool:
        """
        Delete all TXT records matching the record name from TencentCloud DNS

        Args:
            domain: Base domain
            record_name: Full record name

        Returns:
            True if successful
        """
        try:
            root_domain = self.get_root_domain(record_name)
            subdomain = self.get_subdomain(record_name, root_domain)

            # Get all matching records
            records = await self._get_all_records(root_domain, subdomain, 'TXT')

            if not records:
                logger.warning(f"TXT record not found: {record_name}")
                return True

            # Delete all matching records
            for record in records:
                request = models.DeleteRecordRequest()
                request.Domain = root_domain
                request.RecordId = record['RecordId']

                self.client.DeleteRecord(request)
                logger.info(f"Deleted TencentCloud TXT record: {record_name} (ID: {record['RecordId']})")

            return True

        except Exception as e:
            logger.error(f"Failed to delete TencentCloud TXT record: {str(e)}")
            raise DNSException(f"TencentCloud DNS error: {str(e)}")

    async def _get_record(self, domain: str, subdomain: str, record_type: str) -> Optional[dict]:
        """
        Get first record by domain and subdomain

        Args:
            domain: Root domain
            subdomain: Subdomain
            record_type: Record type

        Returns:
            Record dict if found, None otherwise
        """
        records = await self._get_all_records(domain, subdomain, record_type)
        return records[0] if records else None

    async def _get_all_records(self, domain: str, subdomain: str, record_type: str) -> list:
        """
        Get all records by domain, subdomain, and type

        Args:
            domain: Root domain
            subdomain: Subdomain
            record_type: Record type

        Returns:
            List of record dicts
        """
        try:
            request = models.DescribeRecordListRequest()
            request.Domain = domain
            request.Subdomain = subdomain
            request.RecordType = record_type

            response = self.client.DescribeRecordList(request)

            if response.RecordList and len(response.RecordList) > 0:
                return [
                    {
                        'RecordId': record.RecordId,
                        'Name': record.Name,
                        'Value': record.Value,
                        'Type': record.Type
                    }
                    for record in response.RecordList
                ]

            return []

        except Exception as e:
            logger.error(f"Failed to get TencentCloud record: {str(e)}")
            return []
