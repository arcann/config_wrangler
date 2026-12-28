from strenum import StrEnum
from enum import auto


def auto_str():
    """
    Create an automatically assigned enum value for use in a :class:`~strenum.StrEnum`.

    Returns
    -------
    enum.auto
        An :class:`enum.auto` instance.
    """
    # noinspection PyArgumentList
    return auto()


__all__ = ['StrEnum', 'auto_str']

# Convenience module so that enum configs don't have to do imports from two locations
