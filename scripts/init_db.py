#!/usr/bin/env python3
"""
Database initialization script

Creates database tables and optionally creates a default ACME account
"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.database import init_db
from app.config import settings
from app.models import ACMEAccount
from app.database import SessionLocal
from app.services.acme_service import ACMEService


def main():
    """Initialize database and create default ACME account"""

    print(f"Initializing {settings.APP_NAME} database...")

    # Create tables
    try:
        init_db()
        print("✓ Database tables created successfully")
    except Exception as e:
        print(f"✗ Failed to create database tables: {str(e)}")
        return 1

    # Create default ACME account if email is configured
    if settings.ACME_EMAIL:
        db = SessionLocal()

        try:
            # Check if account already exists
            existing = db.query(ACMEAccount).filter(
                ACMEAccount.email == settings.ACME_EMAIL
            ).first()

            if existing:
                print(f"✓ ACME account already exists for {settings.ACME_EMAIL}")
            else:
                # Create new ACME account
                print(f"Creating ACME account for {settings.ACME_EMAIL}...")

                acme_service = ACMEService(directory_url=settings.ACME_DIRECTORY_URL)
                account_uri, account_key_pem = acme_service.register_account(settings.ACME_EMAIL)

                # Save to database
                acme_account = ACMEAccount(
                    email=settings.ACME_EMAIL,
                    directory_url=settings.ACME_DIRECTORY_URL,
                    account_uri=account_uri,
                    status="valid",
                    terms_of_service_agreed=1
                )
                acme_account.account_key = account_key_pem

                db.add(acme_account)
                db.commit()

                print(f"✓ ACME account created successfully")
                print(f"  Email: {settings.ACME_EMAIL}")
                print(f"  URI: {account_uri}")

        except Exception as e:
            print(f"✗ Failed to create ACME account: {str(e)}")
            db.rollback()

        finally:
            db.close()

    else:
        print("⚠ ACME_EMAIL not set - skipping ACME account creation")
        print("  You can create an account later via the API")

    print("\nDatabase initialization complete!")
    print(f"\nNext steps:")
    print(f"1. Start the application: uvicorn app.main:app --reload")
    print(f"2. Access API docs: http://localhost:8000/docs")
    print(f"3. Configure DNS providers via the API")
    print(f"4. Start issuing certificates!")

    return 0


if __name__ == "__main__":
    sys.exit(main())
