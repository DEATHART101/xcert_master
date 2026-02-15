"""
Custom exceptions for the application
"""


class XCertException(Exception):
    """Base exception for XCert"""
    pass


class ACMEException(XCertException):
    """ACME protocol related exceptions"""
    pass


class DNSException(XCertException):
    """DNS provider related exceptions"""
    pass


class SSHException(XCertException):
    """SSH deployment related exceptions"""
    pass


class CertificateException(XCertException):
    """Certificate management exceptions"""
    pass


class EncryptionException(XCertException):
    """Encryption/decryption exceptions"""
    pass


class AuthenticationException(XCertException):
    """Authentication related exceptions"""
    pass


class ValidationException(XCertException):
    """Input validation exceptions"""
    pass
