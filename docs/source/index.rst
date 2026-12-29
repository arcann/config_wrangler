#################################
Config Wrangler (config_wrangler)
#################################

pydantic based configuration wrangler. Handles reading multiple **ini** or **toml** files with inheritance rules and variable expansions.

This tool grew out of the limitations discovered using ConfigParser with a multiple large ETL loads using the
`bi_etl <https://bietl.dev/bi_etl/>`_ framework.

    - Validate the configuration files at startup and not hours into the program run.
        e.g. ConfigParser.getint() would fail deep into a run when reading a non-integer value
    - Needed a clean way to support configuration items that might be either environment specific or shared across environments (checked into git).
    - Needed to have configuration items that are shared across multiple programs while also having some that are specific to each program. Also wanted to avoid a single huge monolith config file -- that due to the validation had to all be valid in order for any single program that used part of it to startup successfully.

This project on PyPI: `config-wrangler <https://pypi.org/project/config-wrangler>`_

*************************
Installation
*************************

Install using your package manager of choice:
  - `poetry add config-wrangler`
  - `pip install -U config-wrangler`
  - `conda install config-wrangler -c conda-forge`.


*************************
Config specs are pydantic
*************************

A config "spec" (the definition of what a config file may contain) is a normal Python class. Each section of the
config is a class based on a `pydantic <https://docs.pydantic.dev/>`_ ``BaseModel``, and each setting is a typed
attribute of that class. When the config files are loaded, the values are converted to those types and validated
using pydantic. So a bad value is reported when the program starts, with the name of the section and setting that is wrong.

Because the specs are just classes you can:

    - Use the pydantic types and features you already know (``int``, ``date``, ``AnyHttpUrl``, ``Field``,
      ``field_validator``, ``model_validator`` etc.).
    - Build bigger specs by composing or sub-classing smaller ones.
    - Add your own validation or helper methods to a section.

The pre-built :doc:`config templates <config_templates_modules>` and :doc:`config types <config_types_modules>`
are provided in the same way, and many of them include extra validation or automation:

    - **Validations**. For example,
      :data:`~config_wrangler.config_types.path_types.PathFindUp` fails unless the path can be found in the
      current directory or one of its parents, and :class:`~config_wrangler.config_templates.credentials.Credentials`
      checks that the settings required by the chosen ``password_source`` are present
      (and that the password can be retrieved).
    - **Automated actions**. For example,
      :data:`~config_wrangler.config_types.path_types.AutoCreateDirectoryPath` creates the directory if it does not already exist,
      and :class:`~config_wrangler.config_templates.sqlalchemy_database.SQLAlchemyDatabase` converts older setting names to the current ones.

************************
Parts of config_wrangler
************************

.. toctree::
    :maxdepth: 1

    config_templates_modules
    config_types_modules
    config_loaders_modules
    simple_example
    documentation_standards

************
Modules APIs
************
.. toctree::
   :maxdepth: 3

   config_wrangler


******************
Indices and tables
******************

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`

