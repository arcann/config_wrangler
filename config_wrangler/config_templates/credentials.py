import os
import warnings
from typing import Optional

from pydantic import PrivateAttr, model_validator, Field

from config_wrangler.config_templates.config_hierarchy import ConfigHierarchy
from config_wrangler.config_templates.keepass_config import KeepassConfig
from config_wrangler.config_templates.password_defaults import PasswordDefaults
from config_wrangler.config_templates.password_source import PasswordSource, PasswordSourceValidated

__all__ = ['Credentials', 'PasswordDefaults', 'PasswordSource']

from config_wrangler.validate_config_hierarchy import config_hierarchy_validator


class Credentials(ConfigHierarchy):
    """
    A user id and the settings needed to retrieve the password for that user.

    The password is not normally stored in the config. It is retrieved from the place named by
    ``password_source`` (see :class:`~config_wrangler.config_templates.password_source.PasswordSource`)
    when :meth:`get_password` is called. It can also be checked when the config is loaded
    (see ``validate_password_on_load``), so that a missing password is found at startup.
    If ``password_source`` is not set, the default from the ``passwords`` section at the root of the config is used
    (see :class:`~config_wrangler.config_templates.password_defaults.PasswordDefaults`).

    Sub-class this to create the config section for any service that needs a login.
    """
    user_id: Optional[str] = None
    """
    The user ID to use
    """

    password_source: Optional[PasswordSourceValidated] = None
    """
    The source to use when getting a password for the user.  
    See :py:class:`PasswordSource` for valid values.
    """

    raw_password: Optional[str] = Field(repr=False, default=None)
    """
    This is only used for the extremely non-secure `CONFIG_FILE` password source.
    The password is stored directly in the config file next to the user_id with
    the setting name `raw_password`
    """

    keyring_section: Optional[str] = None
    """
    If the password_source is KEYRING, then which section (AKA system)
    should this module look for the password in.
    
    See https://pypi.org/project/keyring/
    or https://github.com/jaraco/keyring
    """

    keepass_config: Optional[str] = 'keepass'
    """
    If the password_source is KEEPASS, then which root level config item contains
    the settings for Keepass (must be an instance of 
    :py:class:`config_wrangler.config_templates.keepass_config.KeepassConfig`)
    """

    keepass: Optional[KeepassConfig] = None
    """
    If the password_source is KEEPASS, then load a sub-section with the 
    :py:class:`config_wrangler.config_templates.keepass_config.KeepassConfig`) settings
    """

    keepass_group: Optional[str] = None
    """
    If the password_source is KEEPASS, which group in the Keepass database should
    be searched for an entry with a matching entry.
    
    If is None, then the `KeepassConfig.default_group` value will be checked.
    If that is also None, then a ValueError will be raised.
    """

    keepass_title: Optional[str] = None
    """
    If the password_source is KEEPASS, this is an optional filter on the title
    of the keepass entries in the group.
    """

    databricks_secret_scope: Optional[str] = None
    """
    If the password_source is DATABRICKS_WORKSPACE_SECRET, then which secret scope
    should this module look for the password in.
    
    See https://docs.databricks.com/aws/en/security/secrets/
    """

    databricks_secret_catalog: Optional[str] = None
    """
    If the password_source is DATABRICKS_CATALOG_SECRET, then which catalog
    should this module look for the password in.
    
    See https://docs.databricks.com/aws/en/security/secrets/unity-catalog-secrets
    """

    databricks_secret_schema: Optional[str] = None
    """
    If the password_source is DATABRICKS_CATALOG_SECRET, then which schema
    should this module look for the password in.
    
    See https://docs.databricks.com/aws/en/security/secrets/unity-catalog-secrets
    """

    validate_password_on_load: bool = True
    """
    Should config_wrangler query the password source for this password at 
    load (startup) time? If so, it will raise an error if the password is 
    None or an empty string. It **does not** actually connect or 
    authenticate the user_id & password combination.
    """

    # Values to hide from config exports
    _private_value_atts = PrivateAttr(default={'raw_password'})

    def _get_password_keyring(self):
        """
        Get the password from the keyring service.

        Returns
        -------
        Tuple[Optional[str], str]
            The password (``None`` if not found) and a description of where it was searched for.

        Raises
        ------
        ValueError
            If `keyring_section` is None.
        """
        if self.keyring_section is None:
            raise ValueError(f"{self.full_item_name()} password_source is KEYRING but keyring_section is None")
        import keyring
        password = keyring.get_password(self.keyring_section, self.user_id)
        search_info = f"{self.keyring_section} {self.user_id}"
        return password, search_info

    def _get_password_config(self):
        """
        Get the password stored directly in the config as `raw_password`.

        Issues a warning because storing passwords in config is not safe.

        Returns
        -------
        Tuple[Optional[str], str]
            The password and a description of where it was searched for.
        """
        warnings.warn(
            'Passwords stored directly in config or worse in code are not safe. Please make sure to fix this before deploying.',
            stacklevel=3,
        )
        password = self.raw_password
        search_info = f"{self.full_item_name()}.raw_password"
        return password, search_info

    @staticmethod
    def _get_envt_name(search_name: str) -> Optional[str]:
        """
        Find the actual name of an environment variable, ignoring case if there is no exact match.

        Parameters
        ----------
        search_name : str
            The name of the environment variable to look for.

        Returns
        -------
        Optional[str]
            The name of the matching environment variable as it exists in the environment,
            or None if there is no match.
        """
        if search_name in os.environ:
            return search_name
        else:
            search_name_upper = search_name.upper()
            for envt_var in os.environ:
                envt_var_upper = envt_var.upper()
                if envt_var_upper == search_name_upper:
                    return envt_var
            return None

    def _get_password_environment(self):
        """
        Get the password from the environment variables.

        If `raw_password` is already set (it may have been loaded from the environment
        by the config loader) it is used. Otherwise, the environment is searched for
        ``PASSWORD_<user_id>``, ``<user_id>_PASSWORD``, ``<user_id>`` and
        ``<full item name>_PASSWORD`` (see :meth:`_get_envt_name`).

        Returns
        -------
        Tuple[str, str]
            The password and a description of where it was searched for.

        Raises
        ------
        ValueError
            If the password is not found in any of the searched environment variables.
        """
        password = self.raw_password
        if password is not None and password != '':
            # Env loader might have already found it for us. At least we'll assume that's where it came from.
            search_info = f"{self.full_item_name()}.raw_password"
            return password, search_info
        else:
            name_in_envt = self.full_item_name(delimiter='_').replace('.', '_')
            search_info_list = []
            password = None
            for envt_name_search in [
                f"PASSWORD_{self.user_id}",
                f"{self.user_id}_PASSWORD",
                self.user_id,
                f"{name_in_envt}_PASSWORD",
            ]:
                search_info_list.append(envt_name_search)
                envt_name_found = self._get_envt_name(envt_name_search)
                if envt_name_found is not None:
                    if envt_name_found in os.environ:
                        password = os.environ[envt_name_found]
                        break
            if password is None:
                raise ValueError(f"{self.full_item_name()} password_source = ENVIRONMENT. Value not found in {search_info_list}")
            else:
                return password, ','.join(search_info_list)

    def _get_keepass_config_str_ref(self) -> KeepassConfig:
        """
        Get the Keepass config using the older `keepass_config` string reference to a root level config item.

        Returns
        -------
        :class:`~config_wrangler.config_templates.keepass_config.KeepassConfig`
            The referenced Keepass config, or None if `keepass_config` is not set or the
            referenced item does not exist in the root config.

        Raises
        ------
        ValueError
            If `keepass_config` is set but these credentials are not part of a
            :class:`~config_wrangler.config_templates.config_hierarchy.ConfigHierarchy`
            with a root config, or the referenced item is not a
            :class:`~config_wrangler.config_templates.keepass_config.KeepassConfig`.
        """
        # Try older keepass_config string reference
        keepass_config = None
        if self.keepass_config is not None:
            try:
                if self._root_config is None:
                    raise ValueError("get_password called on Credentials that are not part of a ConfigRoot hierarchy (and keepass_config used)")
                keepass_config = getattr(self._root_config, self.keepass_config)
                if not isinstance(keepass_config, KeepassConfig):
                    raise ValueError(f"{self.full_item_name()} keepass_config is {type(keepass_config)} = {keepass_config} not KeepassConfig instance")
            except (KeyError, AttributeError):
                pass
        return keepass_config

    def _get_keepass_config_sub_section(self) -> KeepassConfig:
        """
        Get the Keepass config from the local `keepass` sub-section or the root `passwords` section.

        Returns
        -------
        :class:`~config_wrangler.config_templates.keepass_config.KeepassConfig`
            The local `keepass` sub-section if it is set, otherwise the `keepass` setting
            of the root config's `passwords` section.

        Raises
        ------
        ValueError
            If no Keepass config can be found, or what was found is not a
            :class:`~config_wrangler.config_templates.keepass_config.KeepassConfig`.
        """
        if self.keepass is not None:
            keepass_config = self.keepass
        else:
            # Try root passwords subsection definition
            if self._root_config is None:
                raise ValueError(
                    "get_password called on Credentials that are not part of a ConfigRoot hierarchy "
                    "and does not have a local keepass_config or keepass sub-section"
                )
            if self._root_config.passwords is None:
                raise ValueError(
                    f"{self.full_item_name()} get_password called with PasswordSource = KEEPASS, "
                    f"but keepass_config/keepass is not in "
                    f"local section and yet the root passwords section is missing."
                )
            if self._root_config.passwords.keepass is None:
                raise ValueError(
                    f"{self.full_item_name()} get_password called with PasswordSource = KEEPASS, but keepass_config/keepass is not in "
                    f"local section and yet the root passwords section is also missing keepass_config."
                )
            keepass_config = self._root_config.passwords.keepass

        if not isinstance(keepass_config, KeepassConfig):
            raise ValueError(f"{self.full_item_name()} keepass_config is {type(keepass_config)} = {keepass_config} not KeepassConfig instance")

        return keepass_config

    def _get_password_keepass(self):
        """
        Get the password from a Keepass database.

        The Keepass config is found using :meth:`_get_keepass_config_str_ref` and then
        :meth:`_get_keepass_config_sub_section`.

        Returns
        -------
        Tuple[str, str]
            The password and a description of where it was searched for.

        Raises
        ------
        ValueError
            If the Keepass config is invalid or the password lookup fails.
        """
        keepass_config = self._get_keepass_config_str_ref()
        if keepass_config is None:
            keepass_config = self._get_keepass_config_sub_section()

        try:
            search_info = keepass_config.full_item_name()
            get_password = keepass_config.get_password
            try:
                password = get_password(self.keepass_group, self.keepass_title, self.user_id)
            except ValueError as e:
                raise ValueError(f"{self.full_item_name()} -> keepass config {keepass_config.full_item_name()} error {e}")
        except AttributeError as e:
            raise ValueError(
                f"{self.full_item_name()} -> keepass config {keepass_config.full_item_name()} does not appear to be valid. "
                f"{e}"
            )

        return password, search_info

    def _get_password_databricks(self):
        """
        Get the password from Databricks secrets, based on `password_source`.

        Returns
        -------
        str
            The secret value from the workspace secret scope or catalog secret, or a
            placeholder value for ``DATABRICKS_SERVICE_CREDENTIALS``.

        Raises
        ------
        RuntimeError
            If ``databricks.sdk`` is not available.
        ValueError
            If `password_source` is not a Databricks source.
        """
        try:
            from databricks.sdk.runtime import dbutils
        except ImportError as e:
            raise RuntimeError(
                "DATABRICKS_SERVICE_CREDENTIALS password mode needs to run in an environment "
                f"that includes databricks.sdk (got {repr(e)})."
            )
        if self.password_source == PasswordSource.DATABRICKS_WORKSPACE_SECRET:
            return dbutils.secrets.get(
                scope=self.databricks_secret_scope,
                key=self.user_id,
            )
        elif self.password_source == PasswordSource.DATABRICKS_CATALOG_SECRET:
            return dbutils.secrets.get(
                catalog=self.databricks_secret_catalog,
                schema=self.databricks_secret_schema,
                key=self.user_id,
            )
        elif self.password_source == PasswordSource.DATABRICKS_SERVICE_CREDENTIALS:
            return 'NOT A REAL PASSWORD'
        else:
            raise ValueError("_get_password_databricks called for non databricks source")

    def get_password(self) -> str:
        """
        Get the password for this resource.
        `password_source` controls where it looks for the password.
        If that is None, then the root level `passwords` container is checked for `password_source` value.

        Returns
        -------
        str
            The password.

        Raises
        ------
        ValueError
            If the `password_source` cannot be determined, the password cannot be retrieved
            from the source, or the password is None or empty.
        """
        if self.password_source is None:
            if self._root_config is None:
                raise ValueError("get_password called on Credentials that are not part of a ConfigRoot hierarchy")
            try:
                passwords_defaults = getattr(self._root_config, 'passwords')
            except AttributeError:
                raise ValueError(
                    f"{self.full_item_name()} password_source not provided and 'passwords' section not found"
                )
            if passwords_defaults is None:
                raise ValueError(
                    f"{self.full_item_name()} password_source not provided "
                    f"and 'passwords' section does not exist."
                )
            else:
                try:
                    self.password_source = passwords_defaults.password_source
                except AttributeError as e:
                    raise ValueError(
                        f"{self.full_item_name()} password_source not provided "
                        f"and 'passwords' section does not have 'password_source' {e} "
                    )

        search_info = 'N/A'
        try:
            if self.password_source == PasswordSource.KEYRING:
                password, search_info = self._get_password_keyring()
            elif self.password_source == PasswordSource.CONFIG_FILE:
                password, search_info = self._get_password_config()
            elif self.password_source == PasswordSource.ENVIRONMENT:
                password, search_info = self._get_password_environment()
            elif self.password_source == PasswordSource.KEEPASS:
                password, search_info = self._get_password_keepass()
            elif self.password_source == PasswordSource.AWS_ASSUME_ROLE:
                password = 'NOT A REAL PASSWORD'
            elif self.password_source in {
                PasswordSource.DATABRICKS_WORKSPACE_SECRET,
                PasswordSource.DATABRICKS_CATALOG_SECRET,
                PasswordSource.DATABRICKS_SERVICE_CREDENTIALS,
            }:
                password = self._get_password_databricks()
            else:
                raise ValueError(f"invalid password_source")
        except Exception as e:
            raise ValueError(f"{self.full_item_name()} with password_source={self.password_source} got error {e}")

        if password is None or password == '':
            raise ValueError(
                f"{self.full_item_name()} password is not set. "
                f"Source is {self.password_source} location = {search_info}"
            )

        return password

    @model_validator(mode='after')
    def check_model(self):
        """
        Validate that the settings required by the selected `password_source` are present.

        Returns
        -------
        :class:`~config_wrangler.config_templates.credentials.Credentials`
            This instance (as required by a pydantic ``after`` model validator).

        Raises
        ------
        ValueError
            If `user_id` is missing when it is required, `keyring_section` is missing
            for ``KEYRING``, or `raw_password` is missing for ``CONFIG_FILE``.
        """
        user_id = self.user_id
        if user_id == '' or user_id is None:
            if self.password_source not in {
                PasswordSource.AWS_ASSUME_ROLE,
                PasswordSource.DATABRICKS_SERVICE_CREDENTIALS
            }:
                raise ValueError("user_id not provided")

        if self.password_source == PasswordSource.KEYRING:
            keyring_section = self.keyring_section
            if keyring_section is None:
                raise ValueError(f"{self.full_item_name()} password_source is KEYRING but keyring_section is None")
        elif self.password_source == PasswordSource.CONFIG_FILE:
            password = self.raw_password
            if password is None or password == '':
                raise ValueError(f"{self} password_source is Config but password is not set")
        # elif self.password_source == PasswordSource.KEEPASS:
        # TODO: Need to check _get_keepass_config_sub_section() and local model for keepass_group
        return self

    @config_hierarchy_validator
    def _check_config_hierarchy(self):
        """
        Validator for checking that credentials are valid.
        The validation is performed if all of these are True:
        - validate_credentials is True or not set in the root model_config object.
        - validate_default is True or not set in the root model_config object.
        - validate_password_on_load is True (defaults to True) in this Credentials based object.

        Raises
        ------
        ValueError
            If these credentials are not part of a ConfigRoot hierarchy, or if
            :meth:`get_password` fails.
        """
        if self._root_config is None:
            raise ValueError("Credentials are not part of a ConfigRoot hierarchy")
        else:
            model_config = self._root_config.model_config
            validate_credentials = getattr(model_config, 'validate_credentials', True)
            if model_config.get('validate_default', True) and validate_credentials and self.validate_password_on_load:
                root_config = self._root_config.model_config
                root_validate_credentials = root_config.get('validate_credentials', True)
                if root_validate_credentials:
                    _ = self.get_password()
