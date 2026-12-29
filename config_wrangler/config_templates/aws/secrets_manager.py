from typing import TYPE_CHECKING

from pydantic import PrivateAttr

from config_wrangler.config_templates.aws.aws_session import AWS_Session

if TYPE_CHECKING:
    # https://youtype.github.io/boto3_stubs_docs/mypy_boto3_ssm/
    from mypy_boto3_secretsmanager.client import SecretsManagerClient
    from mypy_boto3_secretsmanager.type_defs import GetSecretValueResponseTypeDef


class SecretsManager(AWS_Session):
    """
    The settings for connecting to AWS Secrets Manager, with methods to read secrets by id.

    A ``region_name`` is required.
    See :class:`SecretValue` for a config section that is tied to one secret.
    """
    _service: str = PrivateAttr(default='secretsmanager')
    # Region is not optional for SecretsManager
    region_name: str

    @property
    def client(self) -> 'SecretsManagerClient':
        """
        Get the boto3 Secrets Manager client.

        Returns
        -------
        SecretsManagerClient
            The boto3 Secrets Manager client.
        """
        return super().client

    def get_secret_value_response(self, secret_id: str) -> 'GetSecretValueResponseTypeDef':
        """
        Get the full Secrets Manager response for a secret.

        Parameters
        ----------
        secret_id : str
            Name or ARN of the secret.

        Returns
        -------
        GetSecretValueResponseTypeDef
            The response from the Secrets Manager get_secret_value call.
        """
        return self.client.get_secret_value(SecretId=secret_id)

    def get_secret_value_by_id(self, secret_id: str) -> str:
        """
        Get the string value of a secret.

        Parameters
        ----------
        secret_id : str
            Name or ARN of the secret.

        Returns
        -------
        str
            The ``SecretString`` of the secret.

        Raises
        ------
        ValueError
            If the secret does not have a ``SecretString`` (it may be binary).
        """
        response = self.get_secret_value_response(secret_id=secret_id)
        try:
            return response['SecretString']
        except KeyError:
            raise ValueError(f"{secret_id} did not have SecretString. Maybe it's binary?")

    def get_secret_value_bytes_by_id(self, secret_id: str) -> bytes:
        """
        Get the binary value of a secret.

        Parameters
        ----------
        secret_id : str
            Name or ARN of the secret.

        Returns
        -------
        bytes
            The ``SecretBinary`` of the secret.

        Raises
        ------
        ValueError
            If the secret does not have a ``SecretBinary`` (it may be a string).
        """
        response = self.get_secret_value_response(secret_id=secret_id)
        try:
            return response['SecretBinary']
        except KeyError:
            raise ValueError(f"{secret_id} did not have SecretBinary. Maybe it's string?")


class SecretValue(SecretsManager):
    """
    A single AWS Secrets Manager secret, identified by ``secret_id`` (its name or ARN).

    See :meth:`get_secret_value` and :meth:`get_secret_value_bytes`.
    """
    secret_id: str

    def get_secret_value(self) -> str:
        """
        Get the string value of the configured secret.

        See :meth:`SecretsManager.get_secret_value_by_id`.

        Returns
        -------
        str
            The ``SecretString`` of the secret named by ``secret_id``.
        """
        return self.get_secret_value_by_id(secret_id=self.secret_id)

    def get_secret_value_bytes(self) -> bytes:
        """
        Get the binary value of the configured secret.

        See :meth:`SecretsManager.get_secret_value_bytes_by_id`.

        Returns
        -------
        bytes
            The ``SecretBinary`` of the secret named by ``secret_id``.
        """
        return self.get_secret_value_bytes_by_id(secret_id=self.secret_id)
