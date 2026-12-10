"""
ACME Service for Let's Encrypt certificate issuance

Implements ACME protocol for certificate automation
"""
import logging
import time
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from datetime import datetime, timedelta

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtensionOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend

from acme import client, messages, challenges
from acme.client import ClientV2
from josepy import JWKRSA, JWK

from app.config import settings
from app.core.exceptions import ACMEException

logger = logging.getLogger(__name__)


class ACMEService:
    """
    Service for ACME protocol operations with Let's Encrypt
    """

    def __init__(self, directory_url: Optional[str] = None, account_key_pem: Optional[str] = None, account_uri: Optional[str] = None):
        """
        Initialize ACME service

        Args:
            directory_url: ACME directory URL (defaults to production)
            account_key_pem: Account private key in PEM format
            account_uri: Existing account URI for registration lookup
        """
        self.directory_url = directory_url or settings.ACME_DIRECTORY_URL
        self.account_key_pem = account_key_pem
        self.account_uri = account_uri
        self._client: Optional[ClientV2] = None
        self._account_key: Optional[JWK] = None

    def _get_or_create_account_key(self) -> JWK:
        """
        Get existing account key or generate new one

        Returns:
            JWKRSA key
        """
        if self._account_key:
            return self._account_key

        if self.account_key_pem:
            # Load existing key
            private_key = serialization.load_pem_private_key(
                self.account_key_pem.encode(),
                password=None,
                backend=default_backend()
            )
            self._account_key = JWKRSA(key=private_key)
        else:
            # Generate new key
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
                backend=default_backend()
            )
            self._account_key = JWKRSA(key=private_key)

        return self._account_key

    def get_account_key_pem(self) -> str:
        """
        Get account private key in PEM format

        Returns:
            PEM encoded private key
        """
        key = self._get_or_create_account_key()
        pem = key.key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        return pem.decode()

    def _get_client(self) -> ClientV2:
        """
        Get or create ACME client

        Returns:
            ACME client instance
        """
        if self._client:
            return self._client

        # Create network client
        net = client.ClientNetwork(
            self._get_or_create_account_key(),
            user_agent=f"{settings.APP_NAME}/{settings.APP_VERSION}"
        )

        # Create directory
        directory = client.ClientV2.get_directory(self.directory_url, net)

        # Create client
        self._client = client.ClientV2(directory, net)

        # Associate with existing account if URI is known
        if self.account_uri:
            regr = messages.RegistrationResource(
                uri=self.account_uri,
                body=messages.Registration()
            )
            self._client.query_registration(regr)

        return self._client

    def register_account(self, email: str) -> Tuple[str, str]:
        """
        Register new ACME account

        Args:
            email: Contact email

        Returns:
            Tuple of (account_uri, account_key_pem)

        Raises:
            ACMEException: If registration fails
        """
        try:
            acme_client = self._get_client()

            # Register account
            registration = messages.NewRegistration.from_data(
                email=email,
                terms_of_service_agreed=True
            )

            account = acme_client.new_account(registration)

            logger.info(f"Registered ACME account: {account.uri}")

            return account.uri, self.get_account_key_pem()

        except Exception as e:
            logger.error(f"Failed to register ACME account: {str(e)}")
            raise ACMEException(f"Account registration failed: {str(e)}")

    def generate_private_key(self, key_size: int = 2048) -> rsa.RSAPrivateKey:
        """
        Generate RSA private key for certificate

        Args:
            key_size: Key size in bits (2048 or 4096)

        Returns:
            RSA private key
        """
        return rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
            backend=default_backend()
        )

    def generate_csr(
        self,
        private_key: rsa.RSAPrivateKey,
        domain: str,
        san_domains: Optional[List[str]] = None
    ) -> x509.CertificateSigningRequest:
        """
        Generate Certificate Signing Request

        Args:
            private_key: Private key for the certificate
            domain: Primary domain name
            san_domains: Subject Alternative Names

        Returns:
            CSR object
        """
        # Build subject
        subject = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, domain)
        ])

        # Build SAN extension
        all_domains = [domain]
        if san_domains:
            all_domains.extend(san_domains)

        san_extension = x509.SubjectAlternativeName([
            x509.DNSName(d) for d in all_domains
        ])

        # Generate CSR
        csr = x509.CertificateSigningRequestBuilder().subject_name(
            subject
        ).add_extension(
            san_extension,
            critical=False
        ).sign(private_key, hashes.SHA256(), backend=default_backend())

        return csr

    def issue_certificate(
        self,
        domain: str,
        san_domains: Optional[List[str]] = None,
        key_size: int = 2048,
        dns_challenge_handler=None
    ) -> Dict[str, str]:
        """
        Issue new certificate using DNS-01 challenge

        Args:
            domain: Primary domain name
            san_domains: Subject Alternative Names
            key_size: Private key size
            dns_challenge_handler: Callable for DNS challenge handling
                                  Should accept (domain, record_name, record_value)
                                  and return bool

        Returns:
            Dict with keys: private_key, certificate, fullchain, csr

        Raises:
            ACMEException: If certificate issuance fails
        """
        try:
            logger.info(f"Starting certificate issuance for {domain}")

            # Generate private key
            private_key = self.generate_private_key(key_size)

            # Generate CSR
            csr = self.generate_csr(private_key, domain, san_domains)

            # Get ACME client
            acme_client = self._get_client()

            # Create new order
            all_domains = [domain]
            if san_domains:
                all_domains.extend(san_domains)

            order = acme_client.new_order(csr.public_bytes(serialization.Encoding.PEM))

            logger.info(f"Created order for domains: {all_domains}")

            # Process authorizations
            dns_records = []
            for authz in order.authorizations:
                # Get DNS-01 challenge
                dns_challenge = None
                for challenge_obj in authz.body.challenges:
                    if isinstance(challenge_obj.chall, challenges.DNS01):
                        dns_challenge = challenge_obj
                        break

                if not dns_challenge:
                    raise ACMEException("No DNS-01 challenge found")

                # Get domain and validation value
                authz_domain = authz.body.identifier.value
                validation = dns_challenge.validation(self._get_or_create_account_key())

                # Record name: _acme-challenge.domain.com
                record_name = f"_acme-challenge.{authz_domain}"

                logger.info(f"Adding DNS TXT record: {record_name} = {validation}")

                # Add DNS record via handler
                if dns_challenge_handler:
                    success = dns_challenge_handler(authz_domain, record_name, validation)
                    if not success:
                        raise ACMEException(f"Failed to add DNS record for {authz_domain}")

                dns_records.append((authz_domain, record_name, validation, dns_challenge, authz))

            # Wait for DNS propagation
            logger.info(f"Waiting {settings.DNS_PROPAGATION_WAIT}s for DNS propagation...")
            time.sleep(settings.DNS_PROPAGATION_WAIT)

            # Answer challenges
            for authz_domain, record_name, validation, dns_challenge, authz in dns_records:
                logger.info(f"Answering challenge for {authz_domain}")
                acme_client.answer_challenge(dns_challenge, dns_challenge.response(self._get_or_create_account_key()))

                # Poll authorization for validation
                max_attempts = 30
                for attempt in range(max_attempts):
                    time.sleep(2)
                    updated_authz, _ = acme_client.poll(authz)
                    if updated_authz.body.status == messages.STATUS_VALID:
                        logger.info(f"Challenge validated for {authz_domain}")
                        break
                    elif updated_authz.body.status == messages.STATUS_INVALID:
                        raise ACMEException(f"Challenge validation failed for {authz_domain}")

                    if attempt == max_attempts - 1:
                        raise ACMEException(f"Challenge validation timeout for {authz_domain}")

            # Finalize order
            logger.info("Finalizing order...")
            finalized_order = acme_client.poll_and_finalize(order)

            # Download certificate
            cert_pem = finalized_order.fullchain_pem

            # Parse certificate and chain
            cert_lines = cert_pem.strip().split('\n')
            cert_parts = []
            current_part = []

            for line in cert_lines:
                current_part.append(line)
                if line == '-----END CERTIFICATE-----':
                    cert_parts.append('\n'.join(current_part))
                    current_part = []

            certificate = cert_parts[0] if cert_parts else cert_pem
            fullchain = cert_pem

            # Convert private key to PEM
            private_key_pem = private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ).decode()

            # Convert CSR to PEM
            csr_pem = csr.public_bytes(serialization.Encoding.PEM).decode()

            logger.info(f"Certificate issued successfully for {domain}")

            return {
                "private_key": private_key_pem,
                "certificate": certificate,
                "fullchain": fullchain,
                "csr": csr_pem
            }

        except ACMEException:
            raise
        except Exception as e:
            logger.error(f"Failed to issue certificate: {str(e)}")
            raise ACMEException(f"Certificate issuance failed: {str(e)}")

    def revoke_certificate(self, cert_pem: str, reason: int = 0) -> bool:
        """
        Revoke certificate

        Args:
            cert_pem: Certificate in PEM format
            reason: Revocation reason code (0=unspecified)

        Returns:
            True if revocation successful

        Raises:
            ACMEException: If revocation fails
        """
        try:
            acme_client = self._get_client()

            # Parse certificate
            cert = x509.load_pem_x509_certificate(cert_pem.encode(), default_backend())

            # Revoke
            acme_client.revoke(
                messages.Revocation(
                    certificate=messages.CertificateResource(
                        body=cert
                    ),
                    reason=reason
                )
            )

            logger.info("Certificate revoked successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to revoke certificate: {str(e)}")
            raise ACMEException(f"Certificate revocation failed: {str(e)}")
