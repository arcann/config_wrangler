************
Config Types
************

The ``config_types`` package contains reusable field types and helpers that you can use as the type
annotations of the fields in your config classes.
They plug into pydantic's validation, so a value is checked (and often converted) when the
config is loaded -- not hours later when the program first uses it.

.. contents::
    :local:
    :depth: 2

How these types work
~~~~~~~~~~~~~~~~~~~~

Like the :doc:`config templates <config_templates_modules>`, the config types are plain Python built on
`pydantic <https://docs.pydantic.dev/>`_.
Most of the path types are ``Annotated[Path, BeforeValidator(...), ...]`` aliases, so you use them
exactly like any other type annotation::

    from config_wrangler.config_templates.config_hierarchy import ConfigHierarchy
    from config_wrangler.config_types.path_types import AutoCreateDirectoryPath, ExecutablePath


    class Environment(ConfigHierarchy):
        temp_data_dir: AutoCreateDirectoryPath
        git_exe: ExecutablePath

Types fall into two groups:

* **Validations** only check the value and raise a ``ValueError`` (reported by pydantic as a
  ``ValidationError``) when it is not acceptable.
  For example :data:`~config_wrangler.config_types.path_types.PathFindUp` fails if the path can't be found.
* **Automated actions** also change something to make the value valid.
  For example :data:`~config_wrangler.config_types.path_types.AutoCreateDirectoryPath` creates the directory
  (and any missing parents) if it does not exist.

.. note::
    The validators of an ``Annotated`` type are applied from **right to left** (the last
    ``BeforeValidator`` in the definition runs first).
    So :data:`~config_wrangler.config_types.path_types.AutoCreateDirectoryPath` first converts the value to a
    :class:`~pathlib.Path`, then expands ``~``, then creates the directory, and finally checks that the result is a directory.

.. _config_types_path_types:

Path types
~~~~~~~~~~

Module: :mod:`config_wrangler.config_types.path_types`

All of these produce a :class:`~pathlib.Path`.

.. list-table::
    :header-rows: 1
    :widths: 28 14 58

    * - Type
      - Kind
      - What it does
    * - :data:`~config_wrangler.config_types.path_types.PathExpandUser`
      - Validation
      - Expands a leading ``~`` to the user's home directory. The path must exist.
    * - :data:`~config_wrangler.config_types.path_types.DirectoryExpandUser`
      - Validation
      - Expands a leading ``~``. The path must be an existing directory.
    * - :data:`~config_wrangler.config_types.path_types.WritableFile`
      - Validation
      - Expands a leading ``~``. The file must be writable, or (if it does not exist yet)
        its parent must be an existing, writable directory. The file is **not** created.
    * - :data:`~config_wrangler.config_types.path_types.AutoCreateDirectoryPath`
      - Action
      - Expands a leading ``~`` and creates the directory (and any missing parents) if it does not exist.
        Fails if the path exists but is not a directory.
    * - :data:`~config_wrangler.config_types.path_types.PathFindUp`
      - Action
      - If the path exists as given it is used. Otherwise each parent of the current working directory is searched for it,
        and the first match is returned. Fails if it is not found.
    * - :data:`~config_wrangler.config_types.path_types.DirectoryFindUp`
      - Action
      - Same as ``PathFindUp`` but the path found must be a directory.
    * - :data:`~config_wrangler.config_types.path_types.PathFindUpExpandUser`
      - Action
      - ``PathFindUp`` after expanding a leading ``~``.
    * - :data:`~config_wrangler.config_types.path_types.DirectoryFindUpExpandUser`
      - Action
      - ``DirectoryFindUp`` after expanding a leading ``~``.
    * - :data:`~config_wrangler.config_types.path_types.ExecutablePath`
      - Action
      - Finds the executable using the system ``PATH`` and returns its full path.
        The result must be a file that is executable (on Windows any existing file appears to be executable).

``DirectoryPath`` and ``FilePath`` are also importable from this module, but they are simply the standard pydantic types.

.. _config_types_delimited_field:

Delimited list fields
~~~~~~~~~~~~~~~~~~~~~

Module: :mod:`config_wrangler.config_types.delimited_field`

:func:`~config_wrangler.config_types.delimited_field.DelimitedListField` is used in place of
:func:`pydantic.Field` for a ``list``, ``tuple`` etc. value that is stored in the config file as a single delimited string
(for example ``a,b,c``, or one item per line).
The ``delimiter`` argument (default ``,``) says how to split the string. All of the other arguments are the same as for :func:`pydantic.Field`.
Items are then validated against the element type, so a field of ``typing.List[int]`` rejects ``1,x,3``.

.. code-block:: python

    class MySection(ConfigHierarchy):
        my_list_c: typing.List[int] = DelimitedListField(delimiter=',')
        my_list_nl: list = DelimitedListField(delimiter='\n')

.. _config_types_dynamically_referenced:

Dynamic references
~~~~~~~~~~~~~~~~~~

Module: :mod:`config_wrangler.config_types.dynamically_referenced`

Lets one config item refer, by name, to another section of the same config instead of copying its settings.

* :class:`~config_wrangler.config_types.dynamically_referenced.DynamicallyReferenced` holds the dotted name
  (``ref``) of a section. It validates that the name is not blank and that the section exists in the root config.
  :meth:`~config_wrangler.config_types.dynamically_referenced.DynamicallyReferenced.get_referenced` returns that section.
* :class:`~config_wrangler.config_types.dynamically_referenced.ListDynamicallyReferenced` is a list of such references.
* :func:`~config_wrangler.config_types.dynamically_referenced.DynamicField` is used in place of :func:`pydantic.Field`
  on a field whose type is a config class (or a ``List``, ``Set``, ``FrozenSet`` or ``Dict`` of them).
  The config file contains the name(s) of the sections, and the loaded config contains the instantiated, validated section object(s).
  Like :func:`~config_wrangler.config_types.delimited_field.DelimitedListField`, it accepts a ``delimiter``.

.. code-block:: python

    class ProductSection(ConfigHierarchy):
        best: Product = DynamicField()
        all_products: typing.List[Product] = DynamicField()

.. _config_types_enum:

Enum
~~~~

Module: :mod:`config_wrangler.config_types.enum`

A convenience module so that config classes with enum fields can import everything from one place:
``StrEnum`` (from the ``strenum`` package) and :func:`~config_wrangler.config_types.enum.auto_str`
(which gives the enum member a value equal to its name).