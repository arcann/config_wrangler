from enum import auto
from typing import Annotated, Any

from strenum import StrEnum


class PasswordSource(StrEnum):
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