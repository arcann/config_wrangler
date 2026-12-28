import logging
from typing import *

from config_wrangler.config_data_loaders.base_config_data_loader import BaseConfigDataLoader
from config_wrangler.config_root import ConfigRoot


class ConfigFromLoaders(ConfigRoot):
    """
    Base class for settings, allowing values to be set by files or environment variables.
    """

    # noinspection PyMethodParameters
    def __init__(
        __pydantic_self__,
        _config_data_loaders: List[BaseConfigDataLoader] | None = None,
        config_load_log_level: int = logging.INFO,
        **kwargs: Dict[str, Any]
    ) -> None:
        """
        Create a config from the data provided by a list of config data loaders.

        Parameters
        ----------
        __pydantic_self__
            The instance being initialized (named this way to allow ``self`` as a field name).
        _config_data_loaders
            The :class:`~config_wrangler.config_data_loaders.base_config_data_loader.BaseConfigDataLoader`
            objects to read config data from. If None, only ``kwargs`` are used.
        config_load_log_level
            Logging level used while the config data is loaded.
        **kwargs
            Additional config values. These are used as the starting config data.
        """
        if _config_data_loaders is not None:
            config_data = __pydantic_self__._get_config_data_from_loaders(
                config_data_loaders=_config_data_loaders,
                config_load_log_level=config_load_log_level,
                starting_config_data=kwargs,
            )
        else:
            config_data = kwargs
        # Pass to pydantic
        super().__init__(**config_data)




