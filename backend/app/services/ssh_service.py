"""
SSH service for deploying certificates to remote servers
"""
import logging
from pathlib import Path
from typing import Dict, Optional
import paramiko
from io import StringIO
from datetime import datetime

from app.models import Listener, Certificate
from app.core.exceptions import SSHException

logger = logging.getLogger(__name__)


class SSHService:
    """
    Service for SSH operations and certificate deployment
    """

    def __init__(self, listener: Listener):
        """
        Initialize SSH service

        Args:
            listener: Listener configuration
        """
        self.listener = listener
        self.client: Optional[paramiko.SSHClient] = None
        self.sftp: Optional[paramiko.SFTPClient] = None

    def connect(self) -> bool:
        """
        Establish SSH connection

        Returns:
            True if connected successfully

        Raises:
            SSHException: If connection fails
        """
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            # Prepare connection parameters
            connect_params = {
                'hostname': self.listener.ssh_host,
                'port': self.listener.ssh_port,
                'username': self.listener.ssh_user,
                'timeout': 30
            }

            # Authentication
            if self.listener.ssh_auth_type == 'password':
                connect_params['password'] = self.listener.ssh_password
            elif self.listener.ssh_auth_type == 'key':
                # Load private key
                key_str = self.listener.ssh_private_key
                key_file = StringIO(key_str)
                try:
                    # Try RSA key
                    private_key = paramiko.RSAKey.from_private_key(key_file)
                except:
                    key_file.seek(0)
                    try:
                        # Try ED25519 key
                        private_key = paramiko.Ed25519Key.from_private_key(key_file)
                    except:
                        key_file.seek(0)
                        # Try ECDSA key
                        private_key = paramiko.ECDSAKey.from_private_key(key_file)

                connect_params['pkey'] = private_key

            # Connect
            self.client.connect(**connect_params)

            logger.info(f"Connected to {self.listener.ssh_host}:{self.listener.ssh_port}")

            return True

        except paramiko.AuthenticationException as e:
            logger.error(f"SSH authentication failed: {str(e)}")
            raise SSHException(f"SSH authentication failed: {str(e)}")
        except paramiko.SSHException as e:
            logger.error(f"SSH connection failed: {str(e)}")
            raise SSHException(f"SSH connection failed: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to connect via SSH: {str(e)}")
            raise SSHException(f"SSH connection failed: {str(e)}")

    def disconnect(self):
        """
        Close SSH connection
        """
        if self.sftp:
            self.sftp.close()
            self.sftp = None

        if self.client:
            self.client.close()
            self.client = None

        logger.info(f"Disconnected from {self.listener.ssh_host}")

    def _get_sftp(self) -> paramiko.SFTPClient:
        """
        Get or create SFTP client

        Returns:
            SFTP client

        Raises:
            SSHException: If SFTP creation fails
        """
        if not self.client:
            raise SSHException("Not connected to SSH server")

        if not self.sftp:
            try:
                self.sftp = self.client.open_sftp()
            except Exception as e:
                raise SSHException(f"Failed to open SFTP: {str(e)}")

        return self.sftp

    def _ensure_remote_directory(self, remote_path: str):
        """
        Ensure remote directory exists

        Args:
            remote_path: Remote file path

        Raises:
            SSHException: If directory creation fails
        """
        try:
            sftp = self._get_sftp()
            remote_dir = str(Path(remote_path).parent)

            # Check if directory exists
            try:
                sftp.stat(remote_dir)
            except FileNotFoundError:
                # Create directory
                stdin, stdout, stderr = self.client.exec_command(f"mkdir -p {remote_dir}")
                exit_status = stdout.channel.recv_exit_status()

                if exit_status != 0:
                    error = stderr.read().decode()
                    raise SSHException(f"Failed to create directory {remote_dir}: {error}")

                logger.info(f"Created remote directory: {remote_dir}")

        except SSHException:
            raise
        except Exception as e:
            raise SSHException(f"Failed to ensure directory exists: {str(e)}")

    def upload_file(self, local_path: str, remote_path: str, permissions: int = 0o644) -> bool:
        """
        Upload file via SFTP

        Args:
            local_path: Local file path
            remote_path: Remote file path
            permissions: File permissions (octal)

        Returns:
            True if successful

        Raises:
            SSHException: If upload fails
        """
        try:
            # Ensure remote directory exists
            self._ensure_remote_directory(remote_path)

            # Upload file
            sftp = self._get_sftp()
            sftp.put(local_path, remote_path)

            # Set permissions
            sftp.chmod(remote_path, permissions)

            logger.info(f"Uploaded {local_path} to {remote_path} with permissions {oct(permissions)}")

            return True

        except Exception as e:
            logger.error(f"Failed to upload file: {str(e)}")
            raise SSHException(f"File upload failed: {str(e)}")

    def execute_command(self, command: str) -> Dict[str, any]:
        """
        Execute command on remote server

        Args:
            command: Command to execute

        Returns:
            Dictionary with exit_code, stdout, stderr

        Raises:
            SSHException: If command execution fails
        """
        try:
            if not self.client:
                raise SSHException("Not connected to SSH server")

            logger.info(f"Executing command: {command}")

            stdin, stdout, stderr = self.client.exec_command(command)
            exit_code = stdout.channel.recv_exit_status()
            stdout_text = stdout.read().decode()
            stderr_text = stderr.read().decode()

            result = {
                'exit_code': exit_code,
                'stdout': stdout_text,
                'stderr': stderr_text
            }

            if exit_code != 0:
                logger.warning(f"Command exited with code {exit_code}: {stderr_text}")
            else:
                logger.info(f"Command executed successfully")

            return result

        except Exception as e:
            logger.error(f"Failed to execute command: {str(e)}")
            raise SSHException(f"Command execution failed: {str(e)}")

    def _resolve_remote_path(self, remote_path: str, default_filename: str) -> str:
        """
        If remote_path is a directory (ends with /), append the default filename.

        Args:
            remote_path: Remote path from listener config
            default_filename: Default filename to use if path is a directory

        Returns:
            Resolved remote file path
        """
        if remote_path.endswith('/'):
            return remote_path + default_filename
        return remote_path

    def deploy_certificate(self, certificate: Certificate) -> Dict[str, any]:
        """
        Deploy certificate to remote server

        Args:
            certificate: Certificate to deploy

        Returns:
            Deployment result dictionary

        Raises:
            SSHException: If deployment fails
        """
        try:
            logger.info(f"Deploying certificate {certificate.id} to {self.listener.name}")

            # Connect
            self.connect()

            results = {}

            # Upload certificate
            if self.listener.remote_cert_path and certificate.cert_path:
                dest = self._resolve_remote_path(self.listener.remote_cert_path, 'cert.pem')
                self.upload_file(
                    certificate.cert_path,
                    dest,
                    permissions=0o644
                )
                results['cert_uploaded'] = True

            # Upload private key
            if self.listener.remote_key_path and certificate.key_path:
                dest = self._resolve_remote_path(self.listener.remote_key_path, 'privkey.pem')
                self.upload_file(
                    certificate.key_path,
                    dest,
                    permissions=0o600  # Private key should be read-only by owner
                )
                results['key_uploaded'] = True

            # Upload fullchain
            if self.listener.remote_fullchain_path and certificate.fullchain_path:
                dest = self._resolve_remote_path(self.listener.remote_fullchain_path, 'fullchain.pem')
                self.upload_file(
                    certificate.fullchain_path,
                    dest,
                    permissions=0o644
                )
                results['fullchain_uploaded'] = True

            # Execute post-deploy command
            if self.listener.post_deploy_command:
                cmd_result = self.execute_command(self.listener.post_deploy_command)
                results['post_deploy_command'] = cmd_result

                if cmd_result['exit_code'] != 0:
                    details = []
                    if cmd_result.get('stderr'):
                        details.append(f"stderr:\n{cmd_result['stderr'].strip()}")
                    if cmd_result.get('stdout'):
                        details.append(f"stdout:\n{cmd_result['stdout'].strip()}")

                    message = (
                        f"Post-deploy command failed with exit code {cmd_result['exit_code']}: "
                        f"{self.listener.post_deploy_command}"
                    )
                    if details:
                        message = f"{message}\n" + "\n".join(details)

                    logger.warning(message)
                    raise SSHException(message)

            # Disconnect
            self.disconnect()

            logger.info(f"Certificate deployed successfully to {self.listener.name}")

            return results

        except SSHException:
            self.disconnect()
            raise
        except Exception as e:
            self.disconnect()
            logger.error(f"Failed to deploy certificate: {str(e)}")
            raise SSHException(f"Certificate deployment failed: {str(e)}")

    def test_connection(self) -> Dict[str, any]:
        """
        Test SSH connection

        Returns:
            Test result dictionary with success status and message

        Raises:
            SSHException: If test fails
        """
        try:
            self.connect()

            # Execute simple test command
            result = self.execute_command("echo 'SSH connection test successful'")

            self.disconnect()

            return {
                'success': result['exit_code'] == 0,
                'message': result['stdout'].strip() if result['exit_code'] == 0 else result['stderr'],
                'exit_code': result['exit_code']
            }

        except SSHException as e:
            self.disconnect()
            return {
                'success': False,
                'message': str(e),
                'exit_code': -1
            }
