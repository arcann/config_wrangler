from enum import auto
from typing import Annotated, Any

from strenum import StrEnum


class PasswordSource(StrEnum):
    """
    The places a password can be retrieved from.

    Set in the ``password_source`` setting of a
    :class:`~config_wrangler.config_templates.credentials.Credentials` section.
    Names are not case sensitive in config files.

    * ``CONFIG_FILE``: the ``raw_password`` setting. Not secure. Only suitable for local prototypes.
    * ``ENVIRONMENT``: an environment variable such as ``<user_id>_PASSWORD``
      (or ``raw_password`` if the environment config loader already set it).
    * ``KEYRING``: the system keyring, using the ``keyring_section`` setting.
    * ``KEEPASS``: a keepass database. See :class:`~config_wrangler.config_templates.keepass_config.KeepassConfig`.
    * ``AWS_ASSUME_ROLE``: no password is read. The AWS credentials of the current environment are used.
    * ``DATABRICKS_WORKSPACE_SECRET``: a secret in a Databricks workspace secret scope.
    * ``DATABRICKS_CATALOG_SECRET``: a secret in a Databricks Unity Catalog.
    * ``DATABRICKS_SERVICE_CREDENTIALS``: no password is read. Databricks service credentials are used.
    """
    CONFIG_FILE = auto()
    ENVIRONMENT = auto()
    KEYRING = auto()
    KEEPASS = auto()
    AWS_ASSUME_ROLE = auto()
    DATABRICKS_WORKSPACE_SECRET = auto()
    DATABRICKS_CATALOG_SECRET = auto()
    DATABRICKS_SERVICE_CREDENTIALS = auto()


def _check_password_source(value: Any) -> PasswordSource:
    """
    Convert a value (case-insensitive name) into a :class:`PasswordSource`.

    Parameters
    ----------
    value : Any
        The value to convert. Strings are upper-cased before being looked up by member name.

    Returns
    -------
    PasswordSource
        The matching :class:`PasswordSource` member.

    Raises
    ------
    KeyError
        If ``value`` is not the name of a :class:`PasswordSource` member.
    """
    if isinstance(value, str):
        value = value.upper()
    return PasswordSource[value]


PasswordSourceValidated = Annotated[
    PasswordSource,
    _check_password_source,
]