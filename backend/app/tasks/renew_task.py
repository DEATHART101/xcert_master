"""
Certificate renewal background task
"""
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Certificate
from app.services.certificate_service import CertificateService
from app.services.ssh_service import SSHService
from app.core.exceptions import CertificateException, SSHException

logger = logging.getLogger(__name__)


async def check_and_renew_certificates():
    """
    Check for certificates that need renewal and renew them

    This task runs periodically to ensure certificates are renewed before expiry
    """
    logger.info("Starting certificate renewal check")

    db: Session = SessionLocal()

    try:
        # Get certificate service
        cert_service = CertificateService(db)

        # Get certificates that need renewal
        certificates = cert_service.get_certificates_for_renewal()

        if not certificates:
            logger.info("No certificates need renewal at this time")
            return

        logger.info(f"Found {len(certificates)} certificate(s) for renewal")

        # Renew each certificate
        for certificate in certificates:
            try:
                logger.info(f"Renewing certificate {certificate.id} for {certificate.domain}")

                # Attempt renewal
                renewed_cert = await cert_service.renew_certificate(certificate.id)

                logger.info(f"Certificate {certificate.id} renewed successfully")

                # Deploy to all listeners
                await deploy_to_listeners(db, renewed_cert)

            except CertificateException as e:
                logger.error(f"Failed to renew certificate {certificate.id}: {str(e)}")

                # Update failure count
                certificate.renew_failure_count += 1
                certificate.last_renew_attempt = datetime.utcnow()
                db.commit()

                # Alert if too many failures
                if certificate.renew_failure_count >= 5:
                    logger.critical(
                        f"Certificate {certificate.id} has failed renewal {certificate.renew_failure_count} times. "
                        f"Manual intervention required!"
                    )
                    # TODO: Send notification (email, webhook, etc.)

            except Exception as e:
                logger.error(f"Unexpected error renewing certificate {certificate.id}: {str(e)}")

        logger.info("Certificate renewal check completed")

    except Exception as e:
        logger.error(f"Error in renewal check task: {str(e)}")

    finally:
        db.close()


async def deploy_to_listeners(db: Session, certificate: Certificate):
    """
    Deploy certificate to all active listeners

    Args:
        db: Database session
        certificate: Certificate to deploy
    """
    if not certificate.listeners:
        logger.info(f"Certificate {certificate.id} has no listeners")
        return

    active_listeners = [l for l in certificate.listeners if l.is_active]

    if not active_listeners:
        logger.info(f"Certificate {certificate.id} has no active listeners")
        return

    logger.info(f"Deploying certificate {certificate.id} to {len(active_listeners)} listener(s)")

    for listener in active_listeners:
        try:
            # Only handle SSH listeners for now
            if listener.listener_type != 'ssh':
                logger.warning(f"Listener {listener.id} type '{listener.listener_type}' not supported yet")
                continue

            logger.info(f"Deploying to listener {listener.id} ({listener.name})")

            # Create SSH service
            ssh_service = SSHService(listener)

            # Deploy certificate
            result = ssh_service.deploy_certificate(certificate)

            # Update listener status
            listener.last_deploy_at = datetime.utcnow()
            listener.last_deploy_status = 'success'
            listener.last_deploy_message = 'Certificate deployed successfully'
            db.commit()

            logger.info(f"Successfully deployed to listener {listener.id}")

        except SSHException as e:
            logger.error(f"Failed to deploy to listener {listener.id}: {str(e)}")

            listener.last_deploy_at = datetime.utcnow()
            listener.last_deploy_status = 'failed'
            listener.last_deploy_message = str(e)
            db.commit()

        except Exception as e:
            logger.error(f"Unexpected error deploying to listener {listener.id}: {str(e)}")

            listener.last_deploy_at = datetime.utcnow()
            listener.last_deploy_status = 'failed'
            listener.last_deploy_message = str(e)
            db.commit()


async def cleanup_expired_certificates():
    """
    Clean up expired certificates

    Updates status of expired certificates and optionally removes old certificate files
    """
    logger.info("Starting expired certificate cleanup")

    db: Session = SessionLocal()

    try:
        now = datetime.utcnow()

        # Find expired certificates
        expired = db.query(Certificate).filter(
            Certificate.status == "active",
            Certificate.expire_at < now
        ).all()

        if not expired:
            logger.info("No expired certificates found")
            return

        logger.info(f"Found {len(expired)} expired certificate(s)")

        # Update status
        for certificate in expired:
            logger.info(f"Marking certificate {certificate.id} ({certificate.domain}) as expired")
            certificate.status = "expired"
            certificate.updated_at = now

        db.commit()

        logger.info("Expired certificate cleanup completed")

    except Exception as e:
        logger.error(f"Error in cleanup task: {str(e)}")

    finally:
        db.close()
