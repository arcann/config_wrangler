from collections import defaultdict
from types import MethodType
from typing import Set

from pydantic import BaseModel

class_registry = defaultdict(set)


def get_class_that_defined_method(method: MethodType) -> str:
    """
    Get the qualified name of the class that defined a method.

    Parameters
    ----------
    method
        The method to look up.

    Returns
    -------
    str
        The qualified name of the method with the method name removed.
    """
    parts = method.__qualname__.split('.')
    return '.'.join(parts[:-1])


def config_hierarchy_validator(validation_fn: MethodType):
    """
    Mark a method as a validator to be run when the config hierarchy is filled in.

    See :meth:`~config_wrangler.config_root.ConfigRoot.fill_hierarchy`.

    Parameters
    ----------
    validation_fn
        The validation method. It should raise an error if the config is not valid.

    Returns
    -------
    Callable
        A wrapper around ``validation_fn`` flagged as a config hierarchy validator.
    """
    # validation_fn._is_config_hierarchy_validator = True

    def decorated_validator(*args, **kwargs):
        """
        Call the wrapped validation function.

        Parameters
        ----------
        *args
            Positional arguments passed to the wrapped function.
        **kwargs
            Keyword arguments passed to the wrapped function.
        """
        validation_fn(*args, **kwargs)

    decorated_validator._is_config_hierarchy_validator = True
    return decorated_validator


def get_validation_functions(model_level: BaseModel) -> Set[str]:
    """
    Get the registered validation function names for the class of a model.

    Parameters
    ----------
    model_level
        The model instance to look up.

    Returns
    -------
    Set[str]
        The names registered in ``class_registry`` for the model's class, or an empty set.
    """
    return class_registry.get(model_level.__class__.__qualname__, set())
