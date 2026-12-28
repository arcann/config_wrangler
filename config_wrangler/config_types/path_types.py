import os
import shutil
from pathlib import Path
from typing import Any

from pydantic import DirectoryPath, FilePath, BeforeValidator
from typing_extensions import Annotated

# Make sure these can be imported from here and not just from pydantic
DirectoryPath = DirectoryPath
FilePath = FilePath


def _path_validator(value: Any) -> Path | None:
    """
    Convert a value to a :class:`~pathlib.Path`.

    Parameters
    ----------
    value : Any
        The value to convert.

    Returns
    -------
    Path | None
        A :class:`~pathlib.Path` built from the value, or None if the value is None.
    """
    if value is None:
        return None
    return Path(value)


def _file_validator(p: Path) -> Path:
    """
    Validate that a path is an existing file.

    Parameters
    ----------
    p : Path
        The path to check.

    Returns
    -------
    Path
        The unchanged path.

    Raises
    ------
    ValueError
        If the path is None or is not a file.
    """
    if p is None:
        raise ValueError(f"{p} is not a file")
    if not p.is_file():
        raise ValueError(f"{p} is not a file")
    return p


def _writable_file_validator(p: Path) -> Path:
    """
    Validate that a file is writable, or can be created in an existing writable directory.

    Parameters
    ----------
    p : Path
        The path to check.

    Returns
    -------
    Path
        The unchanged path.

    Raises
    ------
    ValueError
        If the path is None, the existing file is not writable, or the file does not exist and
        its parent is not a writable directory.
    """
    if p is None:
        raise ValueError(f"{p} is not a file")

    if p.is_file():
        if not os.access(p, os.W_OK):
            raise ValueError(f"{p} exists and is not writable")
    else:
        parent = p.parent
        if not parent.is_dir():
            raise ValueError(f"{p} error {parent} is not a directory")
        else:
            if not os.access(parent, os.W_OK):
                raise ValueError(f"{p.name} can't be created in {parent}")
    return p


def _directory_validator(p: Path) -> Path:
    """
    Validate that a path is an existing directory.

    Parameters
    ----------
    p : Path
        The path to check.

    Returns
    -------
    Path
        The unchanged path.

    Raises
    ------
    ValueError
        If the path is None or is not a directory.
    """
    if p is None:
        raise ValueError(f"{p} is not a directory")

    if not p.is_dir():
        raise ValueError(f"{p} is not a directory")
    return p


def _expand_user_validator(p: Path | None) -> Path | None:
    """
    Expand a leading ``~`` in a path to the user's home directory.

    Parameters
    ----------
    p : Path | None
        The path to expand.

    Returns
    -------
    Path | None
        The path with the user directory expanded, or None if the path is None.
    """
    if p is None:
        return None
    return p.expanduser()


def _path_exists(p: Path) -> Path:
    """
    Validate that a path exists.

    Parameters
    ----------
    p : Path
        The path to check.

    Returns
    -------
    Path
        The unchanged path.

    Raises
    ------
    ValueError
        If the path is None or does not exist.
    """
    if p is None:
        raise ValueError(f"Could not find path {p}")

    if not p.exists():
        raise ValueError(f"Could not find path {p}")
    return p


def _ensure_exists_validator(p: Path) -> Path:
    """
    Create a directory (and any missing parents) if the path does not already exist.

    Parameters
    ----------
    p : Path
        The directory path to create if missing.

    Returns
    -------
    Path
        The unchanged path.

    Raises
    ------
    ValueError
        If the path is None or the directory could not be created.
    """
    if p is None:
        raise ValueError(f"Can't make None path")

    if not p.exists():
        try:
            p.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                raise ValueError(f"Could not create directory {p}")
        except Exception as e:
            raise ValueError(f"make dir {p} yields error: {e}")
    return p


def _find_up(path: Path) -> Path:
    """
    Find a path as given or relative to the parents of the current working directory.

    Parameters
    ----------
    path : Path
        The path to find. If it exists as given, it is returned as is.
        Otherwise each parent of the current working directory is searched.

    Returns
    -------
    Path
        The first existing path found.

    Raises
    ------
    ValueError
        If the path is None or is not found in the current directory or any of its parents.
    """
    if path is None:
        raise ValueError(f"Can't find None path")
    if path.exists():
        return path
    else:
        start_dir = Path(os.getcwd())
        for parent_dir in start_dir.parents:
            parent_path = parent_dir / path
            if parent_path.exists():
                return parent_path
        raise ValueError(f"{path} not found in {start_dir} or parents")


def _find_in_system_path(path: Path) -> Path:
    """
    Find an executable using the system ``PATH``.

    Parameters
    ----------
    path : Path
        The name of the executable to find.

    Returns
    -------
    Path
        The full path of the executable found.

    Raises
    ------
    ValueError
        If the path is None, the executable is not found, or the file found is not executable.
    """
    if path is None:
        raise ValueError(f"Can't find None path")

    # noinspection PyDeprecation
    full_path = shutil.which(str(path))
    if full_path is None:
        raise ValueError(f"{path} not found")
    # Note: on Windows any existing file appears as executable
    elif not os.access(full_path, os.X_OK):
        raise ValueError(f"{path} found at {full_path} but is not executable")
    return Path(full_path)


WritableFile = Annotated[
    Path,
    BeforeValidator(_writable_file_validator),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]

PathExpandUser = Annotated[
    Path,
    BeforeValidator(_path_exists),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]


DirectoryExpandUser = Annotated[
    Path,
    BeforeValidator(_directory_validator),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]


AutoCreateDirectoryPath = Annotated[
    Path,
    BeforeValidator(_directory_validator),
    BeforeValidator(_ensure_exists_validator),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]


PathFindUp = Annotated[
    Path,
    BeforeValidator(_find_up),
    BeforeValidator(_path_validator)
]


DirectoryFindUp = Annotated[
    Path,
    BeforeValidator(_directory_validator),
    BeforeValidator(_find_up),
    BeforeValidator(_path_validator)
]

PathFindUpExpandUser = Annotated[
    Path,
    BeforeValidator(_find_up),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]

DirectoryFindUpExpandUser = Annotated[
    Path,
    BeforeValidator(_directory_validator),
    BeforeValidator(_find_up),
    BeforeValidator(_expand_user_validator),
    BeforeValidator(_path_validator)
]


ExecutablePath = Annotated[
    Path,
    BeforeValidator(_file_validator),
    BeforeValidator(_find_in_system_path),
    BeforeValidator(_path_validator)
]
