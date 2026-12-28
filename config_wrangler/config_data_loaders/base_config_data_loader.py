import logging
from typing import *

from pydantic import BaseModel

from config_wrangler.config_root import ConfigRoot


class BaseConfigDataLoader:
    def __init__(self, config_data_dict: Dict[str, Any] | None = None, **kwargs):
        """
        Create a loader that provides initial config data without reading any files.

        Parameters
        ----------
        config_data_dict
            Optional dictionary of initial config data.
        **kwargs
            Additional initial config data values (field name to value).
        """
        self.log = logging.getLogger(f"{self.__class__.__module__}.{self.__class__.__name__}")
        if config_data_dict is None:
            self._init_config_data = dict(**kwargs)
        else:
            self._init_config_data = dict(**kwargs).update(config_data_dict)

    def __str__(self) -> str:
        keys = ', '.join(self._init_config_data.keys())
        return f"{self.__class__.__module__}.{self.__class__.__name__}({keys})"

    def read_config_data(self, model: type[ConfigRoot]) -> MutableMapping:
        """
        Read the config data from this loader.

        The base implementation only returns the initial config data given to :meth:`__init__`.
        Subclasses override this to read from files, the environment, etc.

        Parameters
        ----------
        model
            The :class:`~config_wrangler.config_root.ConfigRoot` subclass the data will be used to build.

        Returns
        -------
        MutableMapping
            The config data as a (possibly nested) mapping of field names to values.
        """
        return self._init_config_data

    def save_config_data(self, config_data: BaseModel):
        """
        Save config data. Not supported by the base loader.

        Parameters
        ----------
        config_data
            The config model instance to save.

        Raises
        ------
        RuntimeError
            Always, since the base loader doesn't deal with files.
        """
        raise RuntimeError(f"{self.__class__.__name__} doesn't deal with files")
