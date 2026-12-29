from typing import Optional

from config_wrangler.config_templates.config_hierarchy import ConfigHierarchy
from config_wrangler.config_templates.keepass_config import KeepassConfig
from config_wrangler.config_templates.password_source import PasswordSourceValidated


class PasswordDefaults(ConfigHierarchy):
    """
    The default password settings for a config. This is the type of the ``passwords`` section at the root of the config.

    A :class:`~config_wrangler.config_templates.credentials.Credentials` section that does not set its own
    ``password_source`` uses the ``password_source`` given here. Likewise, a section whose ``password_source`` is
    ``KEEPASS`` and that has no ``keepass`` sub-section of its own uses the ``keepass`` settings given here.
    """
    password_source: Optional[PasswordSourceValidated] = None

    keepass_config: str = 'keepass'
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
