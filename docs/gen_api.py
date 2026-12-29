"""
Regenerate the sphinx-apidoc pages without losing per-module customizations.

``sphinx-apidoc -f`` overwrites every generated page, so customizations such as
``:no-index:`` or ``:exclude-members:`` can't live in those pages.
Instead they are kept in ``apidoc_overrides.toml`` and re-applied here after each run.
The same file can also turn on short toctree labels (``mod <pkg.mod>``), see :func:`shorten_toctree_labels`.

This script is not specific to one package: the package to document defaults to the folder that contains
this ``docs`` folder, and everything else comes from ``apidoc_overrides.toml``.
Keep the copies of this file in the other packages identical.

Usage (from the ``docs`` folder)::

    uv run --group docs python gen_api.py            # regenerate and update source/
    uv run --group docs python gen_api.py --check    # only report differences (exit 1 if any)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

DOCS_DIR = Path(__file__).resolve().parent

SETTINGS_TABLE = '_settings'

_AUTOMODULE_RE = re.compile(r'^\.\. automodule:: (?P<name>\S+)\s*$')
_OPTION_RE = re.compile(r'^(?P<indent>\s+):(?P<name>[\w-]+):(?P<value>.*)$')
_TOCTREE_ENTRY_RE = re.compile(r'^(?P<indent>[ \t]+)(?P<full>\w+(?:\.\w+)+)[ \t]*$', re.MULTILINE)
_DEFAULT_INDENT = '   '

OptionValue = bool | str


@dataclass
class SyncResult:
    """The pages that differ between the generated output and the source folder."""

    new: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)

    @property
    def has_differences(self) -> bool:
        """
        Whether any page is new, changed or stale.

        Returns
        -------
        bool
            True if there is at least one difference.
        """
        return bool(self.new or self.changed or self.stale)


@dataclass
class ApidocConfig:
    """The contents of ``apidoc_overrides.toml``."""

    short_toctree_labels: bool = False
    """Show ``mod <pkg.mod>`` instead of ``pkg.mod`` for toctree entries. See :func:`shorten_toctree_labels`."""

    exclude: list[str] = field(default_factory=list)
    """Files or folders (fnmatch patterns, relative to the package folder) that sphinx-apidoc should skip."""

    overrides: dict[str, dict[str, OptionValue]] = field(default_factory=dict)
    """Automodule option overrides by module name."""


def load_config(path: Path) -> ApidocConfig:
    """
    Read and validate the overrides file.

    Parameters
    ----------
    path : Path
        The TOML file. A missing file means no settings and no overrides.
        The ``[_settings]`` table holds the general settings. Every other table is named after a module
        and holds that module's automodule option overrides.

    Returns
    -------
    ApidocConfig
        The settings and the automodule option overrides.

    Raises
    ------
    ValueError
        If a table, setting or override value is not of the expected type, or a setting is not known.
    """
    if not path.exists():
        return ApidocConfig()
    with path.open('rb') as f:
        data = tomllib.load(f)

    config = ApidocConfig()
    settings = data.pop(SETTINGS_TABLE, {})
    unknown_settings = settings.keys() - {'short_toctree_labels', 'exclude'}
    if unknown_settings:
        raise ValueError(f"{path.name}: [{SETTINGS_TABLE}] unknown setting(s): {', '.join(sorted(unknown_settings))}")
    config.short_toctree_labels = settings.get('short_toctree_labels', config.short_toctree_labels)
    if not isinstance(config.short_toctree_labels, bool):
        raise ValueError(f"{path.name}: [{SETTINGS_TABLE}] short_toctree_labels must be true or false")
    config.exclude = settings.get('exclude', config.exclude)
    if not isinstance(config.exclude, list) or not all(isinstance(pattern, str) for pattern in config.exclude):
        raise ValueError(f"{path.name}: [{SETTINGS_TABLE}] exclude must be a list of strings")

    for module_name, options in data.items():
        if not isinstance(options, dict):
            raise ValueError(f"{path.name}: [{module_name}] must be a table of options")
        for option, value in options.items():
            if not isinstance(value, (bool, str)):
                raise ValueError(
                    f"{path.name}: [{module_name}] {option} must be true, false or a string, not {value!r}"
                )
    config.overrides = data
    return config


def apply_overrides(text: str, *, overrides: Mapping[str, Mapping[str, OptionValue]]) -> tuple[str, set[str]]:
    """
    Apply option overrides to each ``.. automodule::`` directive in an rst page.

    Parameters
    ----------
    text : str
        The generated page, using ``\\n`` line endings.
    overrides : Mapping[str, Mapping[str, bool | str]]
        Automodule option overrides by module name. See :func:`load_config`.

    Returns
    -------
    tuple[str, set[str]]
        The updated page and the names of the modules whose overrides were applied.
    """
    lines = text.split('\n')
    result: list[str] = []
    applied: set[str] = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        result.append(line)
        i += 1
        match = _AUTOMODULE_RE.match(line)
        if match is None or match['name'] not in overrides:
            continue

        module_name = match['name']
        options: dict[str, str | None] = {}
        indent = _DEFAULT_INDENT
        while i < len(lines) and (option_match := _OPTION_RE.match(lines[i])):
            indent = option_match['indent']
            value = option_match['value'].strip()
            options[option_match['name']] = value or None
            i += 1

        for name, value in overrides[module_name].items():
            if value is False:
                options.pop(name, None)
            elif value is True:
                options[name] = None
            else:
                options[name] = value

        for name, value in options.items():
            result.append(f"{indent}:{name}:" if value is None else f"{indent}:{name}: {value}")
        applied.add(module_name)
    return '\n'.join(result), applied


def normalize_option_order(text: str) -> str:
    """
    Sort the options that follow each ``.. automodule::`` directive.

    Different Sphinx versions list the options (``:members:``, ``:undoc-members:``, ...) in a different order.
    This is used to compare pages so that a different order alone is not reported as a difference.

    Parameters
    ----------
    text : str
        The page, using ``\\n`` line endings.

    Returns
    -------
    str
        The page with the options of each automodule directive in alphabetical order.
    """
    lines = text.split('\n')
    result: list[str] = []
    i = 0
    while i < len(lines):
        result.append(lines[i])
        is_automodule = _AUTOMODULE_RE.match(lines[i]) is not None
        i += 1
        if is_automodule:
            start = i
            while i < len(lines) and _OPTION_RE.match(lines[i]):
                i += 1
            result.extend(sorted(lines[start:i]))
    return '\n'.join(result)


def shorten_toctree_labels(text: str) -> str:
    """
    Show only the last part of the module name for each toctree entry.

    sphinx-apidoc lists entries by their full dotted name (``pkg.sub.mod``). This changes them to
    ``mod <pkg.sub.mod>`` so that the page titles in the navigation are short.

    Parameters
    ----------
    text : str
        The generated page, using ``\\n`` line endings.

    Returns
    -------
    str
        The page with short toctree labels.
    """
    return _TOCTREE_ENTRY_RE.sub(lambda m: f"{m['indent']}{m['full'].rsplit('.', 1)[-1]} <{m['full']}>", text)


def run_apidoc(*, package_dir: Path, output_dir: Path, exclude: Sequence[str] = ()) -> None:
    """
    Run sphinx-apidoc into an output folder.

    Uses the same options as the original ``gen_api.cmd`` (``-f -d 1 -e``), plus ``-T`` since there is
    no ``modules.rst`` page.

    Parameters
    ----------
    package_dir : Path
        The package to document.
    output_dir : Path
        The folder to write the pages to.
    exclude : Sequence[str], optional
        Files or folders (fnmatch patterns, relative to ``package_dir``) to leave out.

    Raises
    ------
    subprocess.CalledProcessError
        If sphinx-apidoc fails.
    """
    # sphinx-apidoc matches exclude patterns against absolute paths
    exclude_args = [str(package_dir / pattern) for pattern in exclude]
    subprocess.run(
        [
            sys.executable, '-m', 'sphinx.ext.apidoc', '-f', '-T', '-d', '1', '-e',
            '-o', str(output_dir), str(package_dir), *exclude_args,
        ],
        check=True,
    )


def _detect_newline(*, path: Path, fallback: str) -> str:
    """
    Get the line ending used by a file.

    Parameters
    ----------
    path : Path
        The file to check.
    fallback : str
        The line ending to return if the file does not exist.

    Returns
    -------
    str
        ``\\r\\n`` if the file uses Windows line endings, otherwise ``\\n`` (or the fallback if there is no file).
    """
    if not path.exists():
        return fallback
    return '\r\n' if b'\r\n' in path.read_bytes() else '\n'


def sync_pages(
        *,
        generated_dir: Path,
        source_dir: Path,
        package_name: str,
        config: ApidocConfig,
        write: bool,
) -> tuple[SyncResult, set[str]]:
    """
    Apply the customizations to the generated pages and update the source folder with them.

    Only pages whose content changed are written, and each existing page keeps its line ending style.
    Pages in the source folder that were not generated are only reported (they may be hand written).

    Parameters
    ----------
    generated_dir : Path
        The folder sphinx-apidoc wrote to.
    source_dir : Path
        The documentation source folder.
    package_name : str
        The name of the documented package. Only pages in the source folder that start with this
        name are checked for being stale.
    config : ApidocConfig
        The settings and automodule option overrides.
    write : bool
        If False, only report the differences.

    Returns
    -------
    tuple[SyncResult, set[str]]
        The differences found, and the names of the modules whose overrides were applied.
    """
    result = SyncResult()
    applied_all: set[str] = set()
    default_newline = _detect_newline(path=source_dir / 'index.rst', fallback='\n')
    generated_names = set()

    for generated_path in sorted(generated_dir.glob('*.rst')):
        generated_names.add(generated_path.name)
        text = generated_path.read_text(encoding='utf-8').replace('\r\n', '\n')
        text, applied = apply_overrides(text, overrides=config.overrides)
        if config.short_toctree_labels:
            text = shorten_toctree_labels(text)
        applied_all |= applied

        target = source_dir / generated_path.name
        if target.exists():
            existing = target.read_text(encoding='utf-8').replace('\r\n', '\n')
            if normalize_option_order(existing) == normalize_option_order(text):
                continue
            result.changed.append(target.name)
        else:
            result.new.append(target.name)

        if write:
            newline = _detect_newline(path=target, fallback=default_newline)
            target.write_bytes(text.replace('\n', newline).encode('utf-8'))

    for existing_path in sorted(source_dir.glob(f'{package_name}*.rst')):
        if existing_path.name not in generated_names:
            result.stale.append(existing_path.name)
    return result, applied_all


def main(argv: list[str] | None = None) -> int:
    """
    Regenerate the API pages, keeping the customizations in ``apidoc_overrides.toml``.

    Parameters
    ----------
    argv : list[str], optional
        Command line arguments. Defaults to ``sys.argv``.

    Returns
    -------
    int
        0 on success. With ``--check``, 1 if the source folder is not up to date or an override is unused.
    """
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--check', action='store_true', help="Only report differences; don't update any page.")
    parser.add_argument('--source-dir', type=Path, default=DOCS_DIR / 'source')
    parser.add_argument(
        '--package-dir',
        type=Path,
        default=DOCS_DIR.parent / DOCS_DIR.parent.name,
        help="The package to document. Defaults to the folder named like the project folder.",
    )
    parser.add_argument('--overrides', type=Path, default=DOCS_DIR / 'apidoc_overrides.toml')
    args = parser.parse_args(argv)

    config = load_config(args.overrides)

    with tempfile.TemporaryDirectory() as tmp:
        generated_dir = Path(tmp)
        run_apidoc(
            package_dir=args.package_dir, 
            output_dir=generated_dir, 
            exclude=config.exclude
        )
        result, applied = sync_pages(
            generated_dir=generated_dir,
            source_dir=args.source_dir,
            package_name=args.package_dir.name,
            config=config,
            write=not args.check,
        )

    verb = 'would be ' if args.check else ''
    for name in result.new:
        print(f"{verb}added:   {name}")
    for name in result.changed:
        print(f"{verb}updated: {name}")
    for name in result.stale:
        print(f"not generated (hand written, or its module was removed?): {name}")
    unused = sorted(set(config.overrides) - applied)
    for module_name in unused:
        print(f"WARNING: override for {module_name} was not used (no automodule directive with that name)")

    if not (result.new or result.changed):
        print("API pages are up to date.")
    return 1 if args.check and (result.new or result.changed or unused) else 0


if __name__ == '__main__':
    sys.exit(main())