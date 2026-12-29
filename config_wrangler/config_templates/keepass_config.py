from typing import *

from auto_all import public
from pydantic import PrivateAttr

from config_wrangler.config_templates.config_hierarchy import ConfigHierarchy
from config_wrangler.config_templates.password_source import PasswordSource, PasswordSourceValidated
from config_wrangler.config_types.path_types import PathFindUpExpandUser


@public
class KeepassConfig(ConfigHierarchy):
    """
    Read passwords from a keepass database.

    Performance Note
    ----------------

    The default Key function AES-KDF is very slow in Python.
    Argon2d is better with Python and still secure.
    https://keepass.info/help/base/security.html#secdictprotect

    Decryption Key
    --------------

    Note: A password is still needed to open & decrypt the keepass database.
    The default source of that password is KEYRING. However, any valid `PasswordSource`
    can be used. This allows environment variables and other sources.
    """

    user_id: str = 'KEEPASS'
    database_path: PathFindUpExpandUser
    default_group: Optional[str] = None
    password_source: PasswordSourceValidated = PasswordSource.KEYRING
    raw_password: Optional[str] = None
    keyring_section: Optional[str] = None
    keyring_user_id: Optional[str] = None
    alternate_group_names: Dict[str, str] = {}

    # noinspection PyDataclass
    _db = PrivateAttr(default=None)
    # noinspection PyDataclass
    _alternate_group_names_lower = PrivateAttr(default=None)
    # noinspection PyDataclass
    _keepass_credentials = PrivateAttr(default=None)

    def open_database(self, force_refresh: bool = False) -> 'pykeepass.PyKeePass':
        """
        Open the keepass database (if it is not already open).

        The password used to decrypt the database is retrieved using
        :class:`~config_wrangler.config_templates.credentials.Credentials`
        built from this config's settings.

        Parameters
        ----------
        force_refresh : bool, default False
            Open the database again even if it was already opened.

        Returns
        -------
        pykeepass.PyKeePass
            The opened keepass database.

        Raises
        ------
        ValueError
            If `password_source` is ``KEYRING`` and `keyring_user_id` or `keyring_section`
            is not set, or if the database cannot be opened.
        """
        if self._db is None or force_refresh:
            # noinspection PyUnresolvedReferences
            from pykeepass import PyKeePass

            credentials_args = dict(**self.__dict__)
            if self.password_source == PasswordSource.KEYRING:
                if self.keyring_user_id is None:
                    raise ValueError(f"Keepass set to get password from KEYRING but keyring_user_id is not set")
                if self.keyring_section is None:
                    raise ValueError(f"Keepass set to get password from KEYRING but keyring_section is not set")
                credentials_args['user_id'] = self.keyring_user_id
            else:
                credentials_args['user_id'] = 'KEEPASS'

            from config_wrangler.config_templates.credentials import Credentials
            self._keepass_credentials = Credentials(**credentials_args)
            self.add_child('_keepass_credentials', self._keepass_credentials)
            keepass_encryption_password = self._keepass_credentials.get_password()
            try:
                self._db = PyKeePass(self.database_path, password=keepass_encryption_password)
            except Exception as e:
                raise ValueError(f"PyKeePass error from {self.database_path}: {repr(e)}")

            self._alternate_group_names_lower = {k.lower(): v.lower() for k, v in self.alternate_group_names.items()}
        return self._db

    def get_group_contents(self, group: str) -> Iterable['pykeepass.entry.Entry']:
        """
        Get the entries of the keepass groups with a given name.

        Parameters
        ----------
        group : str
            The name of the group (case-insensitive).

        Returns
        -------
        Iterable[pykeepass.entry.Entry]
            The entries in all groups whose name matches `group`.
        """
        kp = self.open_database()
        results = list()
        for group_object in kp.groups:
            if group_object.name is not None and group_object.name.lower() == group.lower():
                for entry in group_object.entries:
                    results.append(entry)
        return results

    def get_group_list_contents(self, group_list: Iterable[str]) -> Iterable['pykeepass.entry.Entry']:
        """
        Get the entries of all of the keepass groups in a list of group names.

        Parameters
        ----------
        group_list : Iterable[str]
            The names of the groups (case-insensitive). Duplicates are ignored.

        Returns
        -------
        Iterable[pykeepass.entry.Entry]
            The combined entries of the groups (see :meth:`get_group_contents`).
        """
        results = list()
        # Make a unique set of lower case group names
        group_set = {g.lower() for g in group_list}
        for group in group_set:
            results.extend(self.get_group_contents(group))
        return results

    @staticmethod
    def _get_entry_str_value(entry_value: Any) -> str:
        """
        Convert a keepass entry value to a string.

        Parameters
        ----------
        entry_value : Any
            The value of an entry attribute (such as the title or user name).

        Returns
        -------
        str
            An empty string if `entry_value` is None, otherwise ``str(entry_value)``.
        """
        if entry_value is None:
            return ''
        else:
            return str(entry_value)

    def get_password(self, group: Optional[str], title: Optional[str], user_id: Optional[str]):
        """
        Get a password from the keepass database.

        Parameters
        ----------
        group : str, optional
            The name of the group to search (case-insensitive). Any alternate names for the group
            (see `alternate_group_names`) are also searched. If None, `default_group` is used.
        title : str, optional
            If provided, only entries with this title (case-insensitive) are matched.
        user_id : str, optional
            If provided, only entries with this user name (case-insensitive) are matched.

        Returns
        -------
        str
            The password of the single matching entry.

        Raises
        ------
        ValueError
            If `group` and `default_group` are both None, or if there is not exactly one
            matching entry.
        """
        if group is None:
            if self.default_group is not None:
                group = self.default_group
            else:
                raise ValueError(f"keepass_group not provided and keepass:default_group also not provided")
        group_lower = group.lower()
        group_search_set = {group_lower}
        if self._alternate_group_names_lower is not None:
            alt_group_lower = self._alternate_group_names_lower.get(group_lower)
            if alt_group_lower is not None:
                group_search_set.add(alt_group_lower)

        selectors = [f"group.lower in {group_search_set}"]
        if title is not None:
            selectors.append(f"Title.lower = '{title.lower()}'")
            title_lower = title.lower()
        else:
            title_lower = None

        if user_id is not None:
            selectors.append(f"User_name.lower = '{user_id.lower()}'")
            user_id_lower = user_id.lower()
        else:
            user_id_lower = None

        selectors_str = ' and '.join(selectors)
        entry_matches = list()
        for entry in self.get_group_list_contents(group_search_set):
            match = True
            if title is not None:
                if self._get_entry_str_value(entry.title).lower() != title_lower:
                    match = False
            if user_id is not None:
                if self._get_entry_str_value(entry.username).lower() != user_id_lower:
                    match = False
            if match:
                entry_matches.append(entry)
        if len(entry_matches) == 0:
            raise ValueError(f"Keepass does not have entry for {selectors_str} in {self.database_path}")
        elif len(entry_matches) > 1:
            selectors_str = ' and '.join(selectors)
            matches_description_parts = list()
            for entry in entry_matches:
                matches_description_parts.append(f"<group='{entry.group}' title='{entry.title}'/>")
            raise ValueError(
                f"Keepass has multiple matches for entry for {selectors_str} in {self.database_path}."
                f"{', '.join(matches_description_parts)}"
            )
        else:
            entry_password = entry_matches[0].password
            return entry_password
