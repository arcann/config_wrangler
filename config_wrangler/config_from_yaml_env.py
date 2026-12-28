import logging
from pathlib import Path
from typing import *

from typing_extensions import deprecated

from config_wrangler.config_data_loaders.env_config_data_loader import EnvConfigDataLoader
from config_wrangler.config_data_loaders.yaml_config_data_loader import YamlConfigDataLoader
from config_wrangler.config_from_loaders import ConfigFromLoaders


@deprecated("Please use ConfigRoot.build_config_from_yaml_env instead.")
class ConfigFromYamlEnv(ConfigFromLoaders):
    # noinspection PyMethodParameters
    def __init__(
            __pydantic_self__,
            file_name: str = 'config.yaml',
            start_path: Optional[Union[str, Path]] = None,
            config_load_log_level: int = logging.INFO,
            **kwargs: Dict[str, Any]
    ) -> None:
        """
        Create a config from environment variables and a yaml file.

        Environment variables take precedence over values in the file.

        Parameters
        ----------
        __pydantic_self__
            The instance being initialized (named this way to allow ``self`` as a field name).
        file_name
            Name of the yaml file to look for in ``start_path`` and its parent directories.
        start_path
            Directory to start looking for the file in. Defaults to the current working directory.
        config_load_log_level
            Logging level used while the config data is loaded.
        **kwargs
            Additional config values. These are used as the starting config data.
        """
        env_loader = EnvConfigDataLoader()
        ini_loader = YamlConfigDataLoader(start_path=start_path, file_name=file_name)
        super().__init__(
            _config_data_loaders=[env_loader, ini_loader],
            config_load_log_level=config_load_log_level,
            **kwargs
        )
