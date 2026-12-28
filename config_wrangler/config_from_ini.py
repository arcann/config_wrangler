from typing import *

from typing_extensions import deprecated

from config_wrangler.config_data_loaders.ini_config_data_loader import IniConfigDataLoader
from config_wrangler.config_from_loaders import ConfigFromLoaders


@deprecated("Please use ConfigRoot.build_config_from_ini instead.")
class ConfigFromIni(ConfigFromLoaders):
    # noinspection PyMethodParameters
    def __init__(
            __pydantic_self__,
            file_name: str = 'config.ini',
            start_path: Optional[str] = None,
            **kwargs: Dict[str, Any]
    ) -> None:
        """
        Create a config from an ini file.

        Note: Uses something other than `self` the first arg to allow "self" as a settable attribute

        Parameters
        ----------
        __pydantic_self__
            The instance being initialized (named this way to allow ``self`` as a field name).
        file_name
            Name of the ini file to look for in ``start_path`` and its parent directories.
        start_path
            Directory to start looking for the file in. Defaults to the current working directory.
        **kwargs
            Additional config values. These are used as the starting config data.
        """
        ini_loader = IniConfigDataLoader(start_path=start_path, file_name=file_name)
        super().__init__(
            _config_data_loaders=[ini_loader],
            **kwargs
        )
