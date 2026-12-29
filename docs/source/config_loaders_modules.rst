**************
Config Loaders
**************

A config loader is the part of config_wrangler that reads the raw config data (from files, environment variables, etc.).
The data from all of the loaders is merged, then section inheritance and variable interpolation are processed,
and the result is validated by your pydantic based :doc:`config classes <config_types_modules>`.

.. contents::
    :local:
    :depth: 2

Available loaders
~~~~~~~~~~~~~~~~~

All of the loaders are in the ``config_wrangler.config_data_loaders`` package
(:doc:`package API <config_wrangler.config_data_loaders>`).

.. list-table::
    :header-rows: 1
    :widths: 40 60

    * - Loader
      - Reads from
    * - :class:`~config_wrangler.config_data_loaders.base_config_data_loader.BaseConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.base_config_data_loader>`)
      - Base class for all loaders. By itself it only supplies the initial config data given to it
        (``config_data_dict`` and keyword arguments). Sub-class it to create your own loader.
    * - :class:`~config_wrangler.config_data_loaders.env_config_data_loader.EnvConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.env_config_data_loader>`)
      - Environment variables. The names are matched (case-insensitive) to the fields of your config model,
        optionally with an ``env_prefix``.
    * - :class:`~config_wrangler.config_data_loaders.file_config_data_loader.FileConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.file_config_data_loader>`)
      - Base class for the file based loaders. It finds the files and handles file inheritance
        (see :ref:`config_loaders_files`). Sub-classes only need to read a single file.
    * - :class:`~config_wrangler.config_data_loaders.ini_config_data_loader.IniConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.ini_config_data_loader>`)
      - ``.ini`` files.
    * - :class:`~config_wrangler.config_data_loaders.toml_config_data_loader.TomlConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.toml_config_data_loader>`)
      - ``.toml`` files.
    * - :class:`~config_wrangler.config_data_loaders.yaml_config_data_loader.YamlConfigDataLoader`
        (:doc:`API <config_wrangler.config_data_loaders.yaml_config_data_loader>`)
      - ``.yaml`` files. Requires the ``yaml`` package.

Using loaders
~~~~~~~~~~~~~

Pass a list of loaders to
:meth:`ConfigRoot.build_config_from_loaders <config_wrangler.config_root.ConfigRoot.build_config_from_loaders>`.
**Data from earlier loaders takes precedence**: a later loader only fills in values that are still missing.
So put the loaders you want to be able to override the others (such as environment variables) first.

.. code-block:: python

    from config_wrangler.config_data_loaders.env_config_data_loader import EnvConfigDataLoader
    from config_wrangler.config_data_loaders.toml_config_data_loader import TomlConfigDataLoader
    from config_wrangler.config_root import ConfigRoot


    class MyConfig(ConfigRoot):
        ...


    config = MyConfig.build_config_from_loaders(
        config_data_loaders=[
            EnvConfigDataLoader(),
            TomlConfigDataLoader(file_name='config.toml'),
        ]
    )

Convenience builders
--------------------

For the common cases, :class:`~config_wrangler.config_root.ConfigRoot` has builder methods that create the loaders for you.
Where environment variables are used, they take precedence over the file.

.. list-table::
    :header-rows: 1
    :widths: 45 55

    * - Builder
      - Loaders used (in order)
    * - :meth:`~config_wrangler.config_root.ConfigRoot.build_config_from_ini`
      - ``IniConfigDataLoader``
    * - :meth:`~config_wrangler.config_root.ConfigRoot.build_config_from_ini_env`
      - ``EnvConfigDataLoader``, ``IniConfigDataLoader``
    * - :meth:`~config_wrangler.config_root.ConfigRoot.build_config_from_toml_env`
      - ``EnvConfigDataLoader``, ``TomlConfigDataLoader``
    * - :meth:`~config_wrangler.config_root.ConfigRoot.build_config_from_yaml_env`
      - ``EnvConfigDataLoader``, ``YamlConfigDataLoader``
    * - :meth:`~config_wrangler.config_root.ConfigRoot.build_config_from_many_file_env`
      - ``EnvConfigDataLoader``, then the ``.ini``, ``.toml`` and ``.yaml`` files that share a base name.
        Files that are not found are ignored.

Older root classes
------------------

These older classes do the same job as the builders above. The ``ConfigFromIni`` and ``ConfigFromIniEnv`` classes are deprecated
in favor of the :class:`~config_wrangler.config_root.ConfigRoot` builder methods.

* :class:`~config_wrangler.config_from_loaders.ConfigFromLoaders`
  (:doc:`API <config_wrangler.config_from_loaders>`): base class that takes a list of loaders.
* :class:`~config_wrangler.config_from_ini.ConfigFromIni`
  (:doc:`API <config_wrangler.config_from_ini>`)
* :class:`~config_wrangler.config_from_ini_env.ConfigFromIniEnv`
  (:doc:`API <config_wrangler.config_from_ini_env>`)
* :class:`~config_wrangler.config_from_toml_env.ConfigFromTomlEnv`
  (:doc:`API <config_wrangler.config_from_toml_env>`)
* :class:`~config_wrangler.config_from_yaml_env.ConfigFromYamlEnv`
  (:doc:`API <config_wrangler.config_from_yaml_env>`)

.. _config_loaders_files:

File based loaders
~~~~~~~~~~~~~~~~~~

The ini, toml and yaml loaders all share the behavior of
:class:`~config_wrangler.config_data_loaders.file_config_data_loader.FileConfigDataLoader`:

* **Finding files**. The loader looks for ``file_name`` in ``start_path`` (default: the current working directory)
  **and in each of its parent directories**. Every file found is read and merged, with the file closest to
  ``start_path`` taking precedence. If no file is found a ``FileNotFoundError`` is raised.
* **File inheritance**. A file can name other files to inherit from using ``parent`` settings in its ``[Config]`` section.
  Values in the file itself take precedence over those in its parents.
  Relative parent names are resolved from the folder of the file that names them.
  Several parent files can be given on separate lines.

Writing your own loader
~~~~~~~~~~~~~~~~~~~~~~~

Sub-class :class:`~config_wrangler.config_data_loaders.base_config_data_loader.BaseConfigDataLoader`
and override :meth:`~config_wrangler.config_data_loaders.base_config_data_loader.BaseConfigDataLoader.read_config_data`
to return a (possibly nested) mapping of section names to values.
To support another file format, sub-class
:class:`~config_wrangler.config_data_loaders.file_config_data_loader.FileConfigDataLoader` instead and
implement ``_read_file``. The file finding and inheritance behavior above is then inherited.