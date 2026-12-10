"""
Tencent CDN certificate deployment service.
"""
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import requests

from app.core.exceptions import CertificateException
from app.models import Certificate, Listener

logger = logging.getLogger(__name__)


class TencentCDNService:
    """
    Deploy certificates to Tencent Cloud CDN HTTPS configuration.
    """

    def __init__(self, listener: Listener):
        self.listener = listener
        self.secret_id = listener.cloud_secret_id
        self.secret_key = listener.cloud_secret_key

    def _parse_domains(self) -> List[str]:
        raw_domains = self.listener.cdn_domains or ""
        domains = [
            domain.strip()
            for part in raw_domains.splitlines()
            for domain in part.split(",")
            if domain.strip()
        ]
        if not domains:
            raise CertificateException("At least one CDN domain is required")
        return domains

    def _require_credentials(self):
        if not self.secret_id or not self.secret_key:
            raise CertificateException("Tencent Cloud SecretId and SecretKey are required")

    def _sign_request(self, service: str, host: str, action: str, version: str, body: str) -> Dict[str, str]:
        algorithm = "TC3-HMAC-SHA256"
        timestamp = int(time.time())
        date = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")
        content_type = "application/json; charset=utf-8"

        canonical_headers = f"content-type:{content_type}\nhost:{host}\nx-tc-action:{action.lower()}\n"
        signed_headers = "content-type;host;x-tc-action"
        hashed_payload = hashlib.sha256(body.encode("utf-8")).hexdigest()
        canonical_request = "\n".join(["POST", "/", "", canonical_headers, signed_headers, hashed_payload])

        credential_scope = f"{date}/{service}/tc3_request"
        string_to_sign = "\n".join([
            algorithm,
            str(timestamp),
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ])

        def sign(key, message: str):
            key_bytes = key if isinstance(key, bytes) else key.encode("utf-8")
            return hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).digest()

        signing_key = sign(sign(sign(f"TC3{self.secret_key}", date), service), "tc3_request")
        signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
        authorization = (
            f"{algorithm} Credential={self.secret_id}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        return {
            "Authorization": authorization,
            "Content-Type": content_type,
            "Host": host,
            "X-TC-Action": action,
            "X-TC-Timestamp": str(timestamp),
            "X-TC-Version": version,
        }

    def _call_tencent_api(self, service: str, host: str, action: str, version: str, payload: Dict) -> Dict:
        body = json.dumps(payload, separators=(",", ":"))
        headers = self._sign_request(service, host, action, version, body)
        response = requests.post(f"https://{host}", headers=headers, data=body.encode("utf-8"), timeout=30)

        try:
            data = response.json()
        except ValueError as e:
            raise CertificateException(f"Tencent Cloud API returned non-JSON response: {response.text}") from e

        if response.status_code >= 400:
            raise CertificateException(f"Tencent Cloud API HTTP {response.status_code}: {data}")

        api_response = data.get("Response", {})
        if "Error" in api_response:
            error = api_response["Error"]
            raise CertificateException(
                f"Tencent Cloud API {action} failed: {error.get('Code')} - {error.get('Message')}"
            )

        return api_response

    def upload_certificate(self, certificate: Certificate) -> str:
        cert_path = certificate.fullchain_path or certificate.cert_path
        key_path = certificate.key_path
        if not cert_path or not key_path:
            raise CertificateException("Certificate files are not available")

        cert_pem = Path(cert_path).read_text().strip()
        key_pem = Path(key_path).read_text().strip()
        alias = f"{certificate.domain.replace('*.', 'wildcard-')}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        response = self._call_tencent_api(
            service="ssl",
            host="ssl.tencentcloudapi.com",
            action="UploadCertificate",
            version="2019-12-05",
            payload={
                "CertificatePublicKey": cert_pem,
                "CertificatePrivateKey": key_pem,
                "Alias": alias,
                "CertificateType": "SVR",
            },
        )
        certificate_id = response.get("CertificateId")
        if not certificate_id:
            raise CertificateException(f"Tencent SSL upload did not return CertificateId: {response}")
        return certificate_id

    def update_cdn_domain(self, domain: str, certificate_id: str):
        self._call_tencent_api(
            service="cdn",
            host="cdn.tencentcloudapi.com",
            action="UpdateDomainConfig",
            version="2018-06-06",
            payload={
                "Domain": domain,
                "Https": {
                    "Switch": "on",
                    "CertInfo": {"CertId": certificate_id},
                },
            },
        )

    def deploy_certificate(self, certificate: Certificate) -> Dict:
        self._require_credentials()
        domains = self._parse_domains()

        logger.info(f"Uploading certificate {certificate.id} to Tencent SSL")
        certificate_id = self.upload_certificate(certificate)

        updated_domains = []
        for domain in domains:
            logger.info(f"Updating Tencent CDN HTTPS certificate for {domain}")
            self.update_cdn_domain(domain, certificate_id)
            updated_domains.append(domain)

        return {
            "certificate_id": certificate_id,
            "updated_domains": updated_domains,
        }

    def test_connection(self) -> Dict:
        self._require_credentials()
        domains = self._parse_domains()
        return {
            "success": True,
            "message": f"Tencent CDN listener is configured for {len(domains)} domain(s)",
        }
