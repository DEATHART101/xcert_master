"""
Certificate management service

Orchestrates certificate lifecycle: issue, renew, revoke
"""
import logging
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from cryptography import x509
from cryptography.hazmat.backends import default_backend

from app.config import settings
from app.models import Certificate, DNSProvider, CertificateLog, ACMEAccount
from app.services.acme_service import ACMEService
from app.dns_providers.factory import DNSProviderFactory
from app.core.exceptions import CertificateException, DNSException, ACMEException

logger = logging.getLogger(__name__)


class CertificateService:
    """
    Service for certificate management operations
    """

    def __init__(self, db: Session):
        """
        Initialize certificate service

        Args:
            db: Database session
        """
        self.db = db

    def _save_certificate_files(
        self,
        cert_id: int,
        domain: str,
        cert_data: Dict[str, str]
    ) -> Dict[str, str]:
        """
        Save certificate files to filesystem

        Args:
            cert_id: Certificate ID
            domain: Domain name
            cert_data: Dictionary with private_key, certificate, fullchain, csr

        Returns:
            Dictionary with file paths
        """
        # Create certificate directory
        cert_dir = settings.CERT_DIR / str(cert_id)
        cert_dir.mkdir(parents=True, exist_ok=True)

        paths = {}

        # Save private key
        key_path = cert_dir / "privkey.pem"
        key_path.write_text(cert_data['private_key'])
        key_path.chmod(0o600)
        paths['key_path'] = str(key_path)

        # Save certificate
        cert_path = cert_dir / "cert.pem"
        cert_path.write_text(cert_data['certificate'])
        cert_path.chmod(0o644)
        paths['cert_path'] = str(cert_path)

        # Save fullchain
        fullchain_path = cert_dir / "fullchain.pem"
        fullchain_path.write_text(cert_data['fullchain'])
        fullchain_path.chmod(0o644)
        paths['fullchain_path'] = str(fullchain_path)

        # Save CSR
        csr_path = cert_dir / "csr.pem"
        csr_path.write_text(cert_data['csr'])
        csr_path.chmod(0o644)
        paths['csr_path'] = str(csr_path)

        logger.info(f"Saved certificate files for {domain} to {cert_dir}")

        return paths

    def _parse_certificate(self, cert_pem: str) -> Dict:
        """
        Parse certificate to extract information

        Args:
            cert_pem: Certificate in PEM format

        Returns:
            Dictionary with certificate information
        """
        cert = x509.load_pem_x509_certificate(cert_pem.encode(), default_backend())

        return {
            'issuer': cert.issuer.rfc4514_string(),
            'serial_number': str(cert.serial_number),
            'issued_at': getattr(cert, 'not_valid_before_utc', cert.not_valid_before),
            'expire_at': getattr(cert, 'not_valid_after_utc', cert.not_valid_after)
        }

    def _log_operation(
        self,
        certificate_id: int,
        operation: str,
        status: str,
        message: Optional[str] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        """
        Log certificate operation

        Args:
            certificate_id: Certificate ID
            operation: Operation type
            status: Operation status
            message: Success message
            error_message: Error message
            metadata: Additional metadata
        """
        log = CertificateLog(
            certificate_id=certificate_id,
            operation=operation,
            status=status,
            message=message,
            error_message=error_message,
            log_metadata=json.dumps(metadata) if metadata else None
        )
        self.db.add(log)
        self.db.commit()

    async def issue_certificate(
        self,
        domain: str,
        san_domains: Optional[List[str]],
        dns_provider_id: int,
        acme_account_id: Optional[int] = None,
        auto_renew: bool = True,
        renew_days: int = 5,
        key_size: int = 2048
    ) -> Certificate:
        """
        Issue new certificate

        Args:
            domain: Primary domain name
            san_domains: Subject Alternative Names
            dns_provider_id: DNS provider ID
            acme_account_id: ACME account ID (optional)
            auto_renew: Enable auto-renewal
            renew_days: Days before expiry to renew
            key_size: Private key size

        Returns:
            Certificate instance

        Raises:
            CertificateException: If issuance fails
        """
        try:
            # Get DNS provider
            dns_provider_model = self.db.query(DNSProvider).filter(
                DNSProvider.id == dns_provider_id
            ).first()

            if not dns_provider_model:
                raise CertificateException(f"DNS provider not found: {dns_provider_id}")

            # Create DNS provider instance
            dns_provider = DNSProviderFactory.create(dns_provider_model)

            # Get or create ACME account
            if acme_account_id:
                acme_account = self.db.query(ACMEAccount).filter(
                    ACMEAccount.id == acme_account_id
                ).first()
                if not acme_account:
                    raise CertificateException(f"ACME account not found: {acme_account_id}")
            else:
                # Use default account or create one
                acme_account = self.db.query(ACMEAccount).filter(
                    ACMEAccount.status == "valid"
                ).first()

            # Create certificate record
            certificate = Certificate(
                domain=domain,
                san_domains=json.dumps(san_domains) if san_domains else None,
                status="processing",
                dns_provider_id=dns_provider_id,
                acme_account_id=acme_account.id if acme_account else None,
                auto_renew=auto_renew,
                renew_days=renew_days,
                key_size=key_size
            )
            self.db.add(certificate)
            self.db.commit()
            self.db.refresh(certificate)

            logger.info(f"Starting certificate issuance for {domain} (ID: {certificate.id})")

            self._log_operation(
                certificate.id,
                "issue",
                "in_progress",
                f"Starting certificate issuance for {domain}"
            )

            # Create ACME service
            acme_service = ACMEService(
                directory_url=acme_account.directory_url if acme_account else None,
                account_key_pem=acme_account.account_key if acme_account else None,
                account_uri=acme_account.account_uri if acme_account else None
            )

            # DNS challenge handler (sync wrapper for async DNS provider methods)
            import asyncio
            def dns_challenge_handler(auth_domain: str, record_name: str, validation: str) -> bool:
                try:
                    root_domain = dns_provider.get_root_domain(auth_domain)
                    coro = dns_provider.add_txt_record(root_domain, record_name, validation)
                    # We're inside an async context, so use a new thread to run the coroutine
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        future = pool.submit(asyncio.run, coro)
                        future.result()
                    return True
                except DNSException as e:
                    logger.error(f"DNS challenge failed: {str(e)}")
                    return False

            # Issue certificate
            cert_data = acme_service.issue_certificate(
                domain=domain,
                san_domains=san_domains,
                key_size=key_size,
                dns_challenge_handler=dns_challenge_handler
            )

            # Save certificate files
            file_paths = self._save_certificate_files(certificate.id, domain, cert_data)

            # Parse certificate details
            cert_info = self._parse_certificate(cert_data['certificate'])

            # Update certificate record
            certificate.cert_path = file_paths['cert_path']
            certificate.key_path = file_paths['key_path']
            certificate.fullchain_path = file_paths['fullchain_path']
            certificate.csr_path = file_paths['csr_path']
            certificate.issuer = cert_info['issuer']
            certificate.serial_number = cert_info['serial_number']
            certificate.issued_at = cert_info['issued_at']
            certificate.expire_at = cert_info['expire_at']
            certificate.status = "active"
            certificate.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(certificate)

            # Clean up DNS records (use base domains, stripping wildcard prefix)
            try:
                cleanup_domains = set()
                all_domains = [domain]
                if san_domains:
                    all_domains.extend(san_domains)
                for d in all_domains:
                    cleanup_domains.add(d.lstrip('*.'))

                for auth_domain in cleanup_domains:
                    record_name = f"_acme-challenge.{auth_domain}"
                    root_domain = dns_provider.get_root_domain(auth_domain)
                    await dns_provider.delete_txt_record(root_domain, record_name)
            except Exception as e:
                logger.warning(f"Failed to clean up DNS records: {str(e)}")

            self._log_operation(
                certificate.id,
                "issue",
                "success",
                f"Certificate issued successfully for {domain}",
                metadata={'expire_at': cert_info['expire_at'].isoformat()}
            )

            logger.info(f"Certificate issued successfully for {domain} (expires: {cert_info['expire_at']})")

            return certificate

        except (ACMEException, DNSException) as e:
            if 'certificate' in locals():
                certificate.status = "failed"
                certificate.updated_at = datetime.utcnow()
                self.db.commit()

                self._log_operation(
                    certificate.id,
                    "issue",
                    "failed",
                    error_message=str(e)
                )

            raise CertificateException(f"Certificate issuance failed: {str(e)}")

        except Exception as e:
            logger.error(f"Unexpected error during certificate issuance: {str(e)}")
            if 'certificate' in locals():
                certificate.status = "failed"
                certificate.updated_at = datetime.utcnow()
                self.db.commit()

                self._log_operation(
                    certificate.id,
                    "issue",
                    "failed",
                    error_message=str(e)
                )

            raise CertificateException(f"Certificate issuance failed: {str(e)}")

    async def renew_certificate(self, certificate_id: int) -> Certificate:
        """
        Renew existing certificate

        Args:
            certificate_id: Certificate ID

        Returns:
            Updated certificate instance

        Raises:
            CertificateException: If renewal fails
        """
        certificate = self.db.query(Certificate).filter(
            Certificate.id == certificate_id
        ).first()

        if not certificate:
            raise CertificateException(f"Certificate not found: {certificate_id}")

        logger.info(f"Renewing certificate {certificate_id} for {certificate.domain}")

        try:
            dns_provider_model = self.db.query(DNSProvider).filter(
                DNSProvider.id == certificate.dns_provider_id
            ).first()

            if not dns_provider_model:
                raise CertificateException(f"DNS provider not found: {certificate.dns_provider_id}")

            dns_provider = DNSProviderFactory.create(dns_provider_model)
            acme_account = certificate.acme_account

            san_domains = None
            if certificate.san_domains:
                try:
                    san_domains = json.loads(certificate.san_domains)
                except json.JSONDecodeError:
                    pass

            self._log_operation(
                certificate.id,
                "renew",
                "in_progress",
                f"Starting certificate renewal for {certificate.domain}"
            )

            acme_service = ACMEService(
                directory_url=acme_account.directory_url if acme_account else None,
                account_key_pem=acme_account.account_key if acme_account else None,
                account_uri=acme_account.account_uri if acme_account else None
            )

            import asyncio

            def dns_challenge_handler(auth_domain: str, record_name: str, validation: str) -> bool:
                try:
                    root_domain = dns_provider.get_root_domain(auth_domain)
                    coro = dns_provider.add_txt_record(root_domain, record_name, validation)
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        future = pool.submit(asyncio.run, coro)
                        future.result()
                    return True
                except DNSException as e:
                    logger.error(f"DNS challenge failed: {str(e)}")
                    return False

            cert_data = acme_service.issue_certificate(
                domain=certificate.domain,
                san_domains=san_domains,
                key_size=certificate.key_size,
                dns_challenge_handler=dns_challenge_handler
            )

            file_paths = self._save_certificate_files(certificate.id, certificate.domain, cert_data)
            cert_info = self._parse_certificate(cert_data['certificate'])

            certificate.cert_path = file_paths['cert_path']
            certificate.key_path = file_paths['key_path']
            certificate.fullchain_path = file_paths['fullchain_path']
            certificate.csr_path = file_paths['csr_path']
            certificate.issuer = cert_info['issuer']
            certificate.serial_number = cert_info['serial_number']
            certificate.issued_at = cert_info['issued_at']
            certificate.expire_at = cert_info['expire_at']
            certificate.status = "active"
            certificate.last_renew_attempt = datetime.utcnow()
            certificate.renew_failure_count = 0
            certificate.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(certificate)

            try:
                cleanup_domains = set()
                all_domains = [certificate.domain]
                if san_domains:
                    all_domains.extend(san_domains)
                for d in all_domains:
                    cleanup_domains.add(d.lstrip('*.'))

                for auth_domain in cleanup_domains:
                    record_name = f"_acme-challenge.{auth_domain}"
                    root_domain = dns_provider.get_root_domain(auth_domain)
                    await dns_provider.delete_txt_record(root_domain, record_name)
            except Exception as e:
                logger.warning(f"Failed to clean up DNS records: {str(e)}")

            self._log_operation(
                certificate.id,
                "renew",
                "success",
                f"Certificate renewed successfully for {certificate.domain}",
                metadata={'expire_at': certificate.expire_at.isoformat()}
            )

            logger.info(f"Certificate renewed successfully for {certificate.domain}")

            return certificate

        except (ACMEException, DNSException, CertificateException) as e:
            self._log_operation(
                certificate.id,
                "renew",
                "failed",
                error_message=str(e)
            )
            raise CertificateException(f"Certificate renewal failed: {str(e)}")

        except Exception as e:
            logger.error(f"Unexpected error during certificate renewal: {str(e)}")
            self._log_operation(
                certificate.id,
                "renew",
                "failed",
                error_message=str(e)
            )
            raise CertificateException(f"Certificate renewal failed: {str(e)}")

    def revoke_certificate(self, certificate_id: int, reason: int = 0) -> bool:
        """
        Revoke certificate

        Args:
            certificate_id: Certificate ID
            reason: Revocation reason code

        Returns:
            True if successful

        Raises:
            CertificateException: If revocation fails
        """
        certificate = self.db.query(Certificate).filter(
            Certificate.id == certificate_id
        ).first()

        if not certificate:
            raise CertificateException(f"Certificate not found: {certificate_id}")

        if not certificate.cert_path:
            raise CertificateException("Certificate file not found")

        try:
            # Read certificate
            cert_pem = Path(certificate.cert_path).read_text()

            # Get ACME account
            acme_account = certificate.acme_account
            if not acme_account:
                raise CertificateException("ACME account not found")

            # Create ACME service
            acme_service = ACMEService(
                directory_url=acme_account.directory_url,
                account_key_pem=acme_account.account_key
            )

            # Revoke certificate
            acme_service.revoke_certificate(cert_pem, reason)

            # Update certificate status
            certificate.status = "revoked"
            certificate.updated_at = datetime.utcnow()
            self.db.commit()

            self._log_operation(
                certificate.id,
                "revoke",
                "success",
                f"Certificate revoked for {certificate.domain}"
            )

            logger.info(f"Certificate revoked for {certificate.domain}")

            return True

        except ACMEException as e:
            self._log_operation(
                certificate.id,
                "revoke",
                "failed",
                error_message=str(e)
            )
            raise CertificateException(f"Certificate revocation failed: {str(e)}")

    def get_certificates_for_renewal(self) -> List[Certificate]:
        """
        Get certificates that need renewal

        Returns:
            List of certificates to renew
        """
        now = datetime.utcnow()

        certificates = self.db.query(Certificate).filter(
            Certificate.auto_renew == True,
            Certificate.status == "active"
        ).all()

        to_renew = []
        for cert in certificates:
            if not cert.expire_at:
                continue

            # Check if renewal is due
            renew_date = cert.expire_at - timedelta(days=cert.renew_days)
            if now >= renew_date:
                # Check last attempt (avoid too frequent retries)
                if cert.last_renew_attempt:
                    hours_since_attempt = (now - cert.last_renew_attempt).total_seconds() / 3600
                    if hours_since_attempt < 6:  # Wait at least 6 hours between attempts
                        continue

                to_renew.append(cert)

        return to_renew
