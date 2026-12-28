import os
from copy import deepcopy
from pathlib import Path
from typing import *

from pydicti import Dicti

from config_wrangler.config_data_loaders.base_config_data_loader import BaseConfigDataLoader
from config_wrangler.config_root import ConfigRoot
from config_wrangler.utils import merge_configs, match_config_data_to_model


class FileConfigDataLoader(BaseConfigDataLoader):
    config_inheritance_section: str = 'Config'
    config_inheritance_field_name_prefix: str = 'parent'

    def __init__(
            self,
            file_name: str,
            start_path: Path | str | None = None,
    ):
        """
        Create a loader that reads config data from files with a given name.

        Parameters
        ----------
        file_name
            Name of the config file to look for in ``start_path`` and its parent directories.
        start_path
            Directory to start looking for the file in. Defaults to the current working directory.
        """
        super().__init__()
        self.start_path = start_path or os.getcwd()
        self.file_name = file_name
        self.files_read = []

    def __str__(self) -> str:
        keys = ', '.join(self._init_config_data.keys())
        return f"{self.__class__.__module__}.{self.__class__.__name__}({self.file_name=}, {keys})"

    def _read_file(self, file_path: Path) -> MutableMapping:
        """
        Read a single config file. Must be implemented by subclasses.

        Parameters
        ----------
        file_path
            Path of the file to read.

        Returns
        -------
        MutableMapping
            The contents of the file.

        Raises
        ------
        NotImplementedError
            Always, in the base class.
        """
        raise NotImplementedError()

    def _read_file_case_insensitive(self, file_path: Path) -> MutableMapping:
        """
        Read a single config file and record it in ``files_read``.

        Parameters
        ----------
        file_path
            Path of the file to read.

        Returns
        -------
        MutableMapping
            The result of :meth:`_read_file` wrapped in a case insensitive mapping.
        """
        self.files_read.append(file_path)
        return Dicti(self._read_file(file_path))

    def _merge_files_into_config_data(
            self, config_data: MutableMapping,
            path: Path,
            file_name: str,
            fail_on_does_not_exist: bool = True
    ):
        """
        Read a (parent) config file, including any files it inherits from, and merge it into the config data.

        Parameters
        ----------
        config_data
            The config data to merge into. Modified in place.
        path
            Directory used to resolve ``file_name`` when it is not an absolute path.
        file_name
            Name or path of the file to merge.
        fail_on_does_not_exist
            If True, raise an error when the file does not exist. Otherwise a missing file is skipped.

        Returns
        -------
        MutableMapping
            The ``config_data`` that was passed in, after merging.

        Raises
        ------
        FileNotFoundError
            If the file does not exist and ``fail_on_does_not_exist`` is True.
        """
        full_path = Path(file_name)
        if not full_path.is_absolute():
            full_path = Path(path, file_name)

        if full_path.exists():
            file_config_data: MutableMapping = Dicti(self._read_file_plus_inherited(full_path))
            # Check for and remove any [Config] parent settings.
            # They should have already been used, but we don't want to merge them up
            if self.config_inheritance_section in file_config_data:
                for field_name in list(file_config_data[self.config_inheritance_section]):
                    if field_name.startswith(self.config_inheritance_field_name_prefix):
                        del file_config_data[self.config_inheritance_section][field_name]
            merge_configs(config_data, file_config_data)
        elif fail_on_does_not_exist:
            raise FileNotFoundError(f"{file_name} not found with path = {path}")
        return config_data

    def _check_inherited_files(
            self,
            config_data: MutableMapping,
            path: Path,

    ) -> MutableMapping:
        """
        Merge in any files named by the parent settings in the config inheritance section.

        Parameters
        ----------
        config_data
            Config data that may have a parent file setting in its inheritance section. Modified in place.
        path
            Directory used to resolve relative parent file names.

        Returns
        -------
        MutableMapping
            The ``config_data`` that was passed in, after merging inherited files.
        """
        if self.config_inheritance_section in config_data:
            for field_name in config_data[self.config_inheritance_section]:
                if field_name.startswith(self.config_inheritance_field_name_prefix):
                    file_name = config_data[self.config_inheritance_section][field_name]
                    if '\n' in file_name:
                        for file_name_part in file_name.split('\n'):
                            self._merge_files_into_config_data(config_data, path, file_name_part)
                    else:
                        self._merge_files_into_config_data(config_data, path, file_name)
        return config_data

    def _read_file_plus_inherited(self, file_path: Path):
        """
        Read a config file and merge in any files it inherits from.

        Parameters
        ----------
        file_path
            Path of the file to read.

        Returns
        -------
        MutableMapping
            The config data from the file with its parent files merged in.
        """
        file_config_data = self._read_file_case_insensitive(file_path)
        folder = file_path.parents[0]
        with_parents_added = self._check_inherited_files(file_config_data, path=folder)
        return with_parents_added

    def find_config_files(self, file_name: str | None = None) -> list[Path]:
        """
        Find the config files in the start path and each of its parent directories.

        Parameters
        ----------
        file_name
            Name of the file to look for. Defaults to the ``file_name`` given to :meth:`__init__`.

        Returns
        -------
        list[Path]
            Paths of the files that exist, starting with the one closest to the start path.
        """
        if file_name is None:
            file_name = self.file_name

        found_files = []

        full_path = Path(self.start_path, file_name)

        if full_path.exists():
            found_files.append(full_path)

        for parent_dir in full_path.parents:
            parent_path = Path(parent_dir, file_name)
            if parent_path != full_path:
                if parent_path.exists():
                    found_files.append(parent_path)
        return found_files

    def read_config_data(self, model: type[ConfigRoot]) -> MutableMapping:
        """
        Read and merge all of the config files found.

        Implements :meth:`BaseConfigDataLoader.read_config_data`.

        Parameters
        ----------
        model
            The :class:`~config_wrangler.config_root.ConfigRoot` subclass used to match the
            file's section and field names to the model.

        Returns
        -------
        MutableMapping
            The merged config data.

        Raises
        ------
        FileNotFoundError
            If no config file was found in the start path or its parent directories.
        """
        config_data: MutableMapping = deepcopy(self._init_config_data)

        for full_path in self.find_config_files():
            file_config_data = self._read_file_plus_inherited(full_path)
            merge_configs(config_data, file_config_data)

        if len(self.files_read) == 0:
            raise FileNotFoundError(f"{self.file_name} in {self.start_path} or parent directories")

        # noinspection non-overlapping-comparison
        if config_data is not None:
            match_config_data_to_model(model, config_data)
        return config_data
