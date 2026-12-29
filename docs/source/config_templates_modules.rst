****************
Config Templates
****************

The config_templates package contains some templates for configuring common services.
Each template is a pydantic based Python class that you use as the type of a section in your config
(or sub-class to add your own settings). The templates include validation, such as checking that the settings
needed for the chosen password source are present. See also :doc:`config_types_modules` for reusable field types.

.. image:: config_templates_modules.drawio.svg

Credentials and passwords
~~~~~~~~~~~~~~~~~~~~~~~~~

* :class:`config_wrangler.config_templates.credentials.Credentials`:
  a user id and a password that is read from the source selected by ``password_source``.
* :class:`config_wrangler.config_templates.password_source.PasswordSource`:
  the enum of places a password can come from (config file, environment, keyring, keepass, AWS assume role, Databricks secrets, etc.).
* :class:`config_wrangler.config_templates.password_defaults.PasswordDefaults`:
  default password settings, including an optional keepass section, shared by the credentials in a config.
* :class:`config_wrangler.config_templates.keepass_config.KeepassConfig`:
  settings for reading passwords from a keepass database.

Databases
~~~~~~~~~

* :class:`config_wrangler.config_templates.sqlalchemy_database.SQLAlchemyDatabase`:
  the settings needed to connect to a database with SQLAlchemy (extends ``Credentials``).

Logging
~~~~~~~

* :class:`config_wrangler.config_templates.logging_config.LoggingConfig`:
  console and log file settings, including rotating files.
  Uses the enums :class:`~config_wrangler.config_templates.logging_config.LogLevel`
  and :class:`~config_wrangler.config_templates.logging_config.FileHandlerClass`.

AWS
~~~

All of the AWS templates extend ``AWS_Session``.

* :class:`config_wrangler.config_templates.aws.aws_session.AWS_Session`
* :class:`config_wrangler.config_templates.aws.dynamodb.DynamoDB`
* :class:`config_wrangler.config_templates.aws.dynamodb.DynamoDBTable`
* :class:`config_wrangler.config_templates.aws.lambda.Lambda`:
  invoke Lambda functions.
* :class:`config_wrangler.config_templates.aws.secrets_manager.SecretsManager`:
  read secrets by id.
* :class:`config_wrangler.config_templates.aws.secrets_manager.SecretValue`:
  a single named secret (extends ``SecretsManager``).
* :class:`config_wrangler.config_templates.aws.ssm.SSM`:
  read Systems Manager parameters.
* :class:`config_wrangler.config_templates.aws.ssm.SSM_Parameter`:
  a single named parameter (extends ``SSM``).
* :class:`config_wrangler.config_templates.aws.s3_bucket.S3_Bucket`:
  a pathlib-like interface for an S3 bucket.
* :class:`config_wrangler.config_templates.aws.s3_bucket.S3_Bucket_Folder`:
  a folder within a bucket.
* :class:`config_wrangler.config_templates.aws.s3_bucket.S3_Bucket_Folder_File`:
  a unique folder and file name within a bucket.
* :class:`config_wrangler.config_templates.aws.s3_bucket.S3_Bucket_Key`:
  a unique file (key) within a bucket.
* :class:`config_wrangler.config_templates.aws.s3_bucket.S3_Bucket_Key_Version`:
  a specific version of a key.
