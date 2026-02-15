"""
Aliyun (Alibaba Cloud) DNS provider implementation
"""
import logging
from typing import Optional
from aliyunsdkcore.client import AcsClient
from aliyunsdkalidns.request.v20150109 import (
    AddDomainRecordRequest,
    DeleteDomainRecordRequest,
    DescribeDomainRecordsRequest,
    UpdateDomainRecordRequest
)

from app.dns_providers.base import BaseDNSProvider
from app.core.exceptions import DNSException

logger = logging.getLogger(__name__)


class AliyunDNSProvider(BaseDNSProvider):
    """
    Aliyun DNS provider for DNS-01 challenge
    """

    def __init__(self, access_key: str, secret_key: str, **kwargs):
        super().__init__(access_key, secret_key, **kwargs)
        self.region = kwargs.get('region', 'cn-hangzhou')
        self.client = AcsClient(access_key, secret_key, self.region)

    async def add_txt_record(self, domain: str, record_name: str, value: str) -> bool:
        """
        Add TXT record to Aliyun DNS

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

            # Check if record already exists
            existing_record_id = await self._get_record_id(root_domain, subdomain, 'TXT')

            if existing_record_id:
                # Update existing record
                request = UpdateDomainRecordRequest.UpdateDomainRecordRequest()
                request.set_RecordId(existing_record_id)
                request.set_RR(subdomain)
                request.set_Type('TXT')
                request.set_Value(value)

                self.client.do_action_with_exception(request)
                logger.info(f"Updated Aliyun TXT record: {record_name} = {value}")
            else:
                # Add new record
                request = AddDomainRecordRequest.AddDomainRecordRequest()
                request.set_DomainName(root_domain)
                request.set_RR(subdomain)
                request.set_Type('TXT')
                request.set_Value(value)

                self.client.do_action_with_exception(request)
                logger.info(f"Added Aliyun TXT record: {record_name} = {value}")

            return True

        except Exception as e:
            logger.error(f"Failed to add Aliyun TXT record: {str(e)}")
            raise DNSException(f"Aliyun DNS error: {str(e)}")

    async def delete_txt_record(self, domain: str, record_name: str) -> bool:
        """
        Delete TXT record from Aliyun DNS

        Args:
            domain: Base domain
            record_name: Full record name

        Returns:
            True if successful
        """
        try:
            root_domain = self.get_root_domain(record_name)
            subdomain = self.get_subdomain(record_name, root_domain)

            # Get record ID
            record_id = await self._get_record_id(root_domain, subdomain, 'TXT')

            if not record_id:
                logger.warning(f"TXT record not found: {record_name}")
                return True

            # Delete record
            request = DeleteDomainRecordRequest.DeleteDomainRecordRequest()
            request.set_RecordId(record_id)

            self.client.do_action_with_exception(request)
            logger.info(f"Deleted Aliyun TXT record: {record_name}")

            return True

        except Exception as e:
            logger.error(f"Failed to delete Aliyun TXT record: {str(e)}")
            raise DNSException(f"Aliyun DNS error: {str(e)}")

    async def _get_record_id(self, domain: str, subdomain: str, record_type: str) -> Optional[str]:
        """
        Get record ID by domain and subdomain

        Args:
            domain: Root domain
            subdomain: Subdomain
            record_type: Record type (e.g., TXT)

        Returns:
            Record ID if found, None otherwise
        """
        try:
            request = DescribeDomainRecordsRequest.DescribeDomainRecordsRequest()
            request.set_DomainName(domain)
            request.set_RRKeyWord(subdomain)
            request.set_TypeKeyWord(record_type)

            response = self.client.do_action_with_exception(request)
            import json
            result = json.loads(response)

            records = result.get('DomainRecords', {}).get('Record', [])
            for record in records:
                if record.get('RR') == subdomain and record.get('Type') == record_type:
                    return record.get('RecordId')

            return None

        except Exception as e:
            logger.error(f"Failed to get Aliyun record ID: {str(e)}")
            return None
