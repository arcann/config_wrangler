from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from typing import *

from pydantic import BaseModel

from config_wrangler.config_data_loaders.file_config_data_loader import FileConfigDataLoader
from config_wrangler.config_root import ConfigRoot
from config_wrangler.config_types.dynamically_referenced import ListDynamicallyReferenced
from config_wrangler.utils import lenient_issubclass


class YamlConfigDataLoader(FileConfigDataLoader):
    def __init__(
            self,
            file_name: str,
            start_path: Path | str | None = None,
    ):
        """
        Create a loader that reads config data from yaml files.

        Parameters
        ----------
        file_name
            Name of the config file to look for in ``start_path`` and its parent directories.
        start_path
            Directory to start looking for the file in. Defaults to the current working directory.

        Raises
        ------
        RuntimeError
            If the ``yaml`` package is not installed.
        """
        super().__init__(
            start_path=start_path,
            file_name=file_name,
        )
        try:
            import yaml
        except ImportError:
            raise RuntimeError(f"Module yaml required for YamlConfigDataLoader. "
                               f"Use pip install toml or uv / poetry add toml as appropriate.")
        self.yaml = yaml

    def _read_file(self, file_path: Path) -> MutableMapping:
        """
        Read a yaml file.

        Implements :meth:`FileConfigDataLoader._read_file`.

        Parameters
        ----------
        file_path
            Path of the yaml file to read.

        Returns
        -------
        MutableMapping
            The contents of the yaml file.
        """
        self.log.info(f"Reading {file_path}")
        self.files_read.append(file_path)
        with file_path.open('rt', encoding='utf8') as yaml_content:
            config_data = self.yaml.safe_load(yaml_content)
        return config_data

    def save_config_data(self, config_data: ConfigRoot):
        """
        Save config data to a yaml file.

        Implements :meth:`BaseConfigDataLoader.save_config_data`.

        Parameters
        ----------
        config_data
            The config model instance to save.
        """
        file_path = Path(self.start_path, self.file_name)
        config_data_yaml_ready = YamlConfigDataLoader.prepare_config_data_for_save(config_data)
        with file_path.open('wt', encoding='utf8') as config_file:
            self.yaml.dump(config_data_yaml_ready, config_file)
        self.log.info(f"Created {file_path}")

    @staticmethod
    def format_value_for_save(field_value):
        """
        Convert a value to a type that can be written to a yaml file.

        Parameters
        ----------
        field_value
            The value to convert.

        Returns
        -------
        object
            The value unchanged if its type is directly supported (bool, int, float, date and time types),
            bytes decoded as UTF-8, dictionaries with each value converted, or otherwise the value as a string.
        """
        if isinstance(field_value, bool):
            pass
        elif isinstance(field_value, int):
            pass
        elif isinstance(field_value, float):
            pass
        elif isinstance(field_value, datetime):
            pass
        elif isinstance(field_value, date):
            pass
        elif isinstance(field_value, time):
            pass
        elif isinstance(field_value, bytes):
            field_value = field_value.decode('utf8')
        elif isinstance(field_value, Path):
            field_value = str(field_value)
        elif isinstance(field_value, Enum):
            field_value = str(field_value)
        elif isinstance(field_value, dict):
            str_keys = True
            for key, value in field_value.items():
                if not isinstance(key, str):
                    str_keys = False
                field_value[key] = YamlConfigDataLoader.format_value_for_save(value)
            if not str_keys:
                field_value = str(field_value)
            else:
                pass
        else:
            field_value = str(field_value)
        return field_value

    @staticmethod
    def prepare_config_data_for_save(config: ConfigRoot, default_delimiter='\n', parents=None) -> dict:
        """
        Convert a config model into a dictionary ready to be saved as a yaml file.

        Parameters
        ----------
        config
            The config model (or sub-model) to convert.
        default_delimiter
            Not used by yaml. Kept for consistency with the other loaders.
        parents
            Names of the parent sections of ``config``. Defaults to no parents.

        Returns
        -------
        dict
            The field values of ``config`` converted with :meth:`format_value_for_save`.
        """
        if parents is None:
            parents = []
        config_data_dict = config.model_dump()
        for field_name, field_info in config.model_fields.items():
            field_name = field_info.alias or field_name
            field_value = config_data_dict[field_name]
            if lenient_issubclass(field_info.annotation, BaseModel):
                config_data_dict[field_name] = YamlConfigDataLoader.prepare_config_data_for_save(
                    getattr(config, field_name),
                    parents=parents + [field_name]
                )
            elif lenient_issubclass(field_info.annotation, ListDynamicallyReferenced):
                section_name_list = []
                for sub_section_number, sub_section_value in enumerate(getattr(config, field_name)):
                    sub_section_id = f"{field_name}_{sub_section_number}"
                    section_name_list.append(sub_section_id)
                    config_data_dict[sub_section_id] = YamlConfigDataLoader.prepare_config_data_for_save(
                        sub_section_value,
                    )
                config_data_dict[field_name] = section_name_list
            elif lenient_issubclass(field_info.annotation, List):
                value_list = [YamlConfigDataLoader.format_value_for_save(v) for v in field_value]
                config_data_dict[field_name] = value_list
            elif lenient_issubclass(field_info.annotation, Set):
                value_list = [YamlConfigDataLoader.format_value_for_save(v) for v in field_value]
                config_data_dict[field_name] = value_list
            else:
                # Use python format
                config_data_dict[field_name] = YamlConfigDataLoader.format_value_for_save(field_value)

        return config_data_dict
