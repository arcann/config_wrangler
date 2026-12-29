import importlib.util
import sys
from pathlib import Path

import pytest

_GEN_API_PATH = Path(__file__).resolve().parent.parent / 'docs' / 'gen_api.py'
_spec = importlib.util.spec_from_file_location('gen_api', _GEN_API_PATH)
gen_api = importlib.util.module_from_spec(_spec)
# dataclasses looks the module up in sys.modules while resolving annotations
sys.modules['gen_api'] = gen_api
_spec.loader.exec_module(gen_api)

PAGE = """\
pkg.mod module
==============

.. automodule:: pkg.mod
   :members:
   :undoc-members:
   :show-inheritance:
"""


def test_adds_valued_option_after_existing_options():
    text, applied = gen_api.apply_overrides(PAGE, overrides={'pkg.mod': {'exclude-members': 'A, B'}})
    assert applied == {'pkg.mod'}
    assert text.splitlines()[-2:] == ["   :show-inheritance:", "   :exclude-members: A, B"]


def test_adds_flag_option():
    text, _ = gen_api.apply_overrides(PAGE, overrides={'pkg.mod': {'no-index': True}})
    assert text.splitlines()[-1] == "   :no-index:"


def test_removes_option_with_false():
    text, _ = gen_api.apply_overrides(PAGE, overrides={'pkg.mod': {'undoc-members': False}})
    assert ':undoc-members:' not in text
    assert ':members:' in text and ':show-inheritance:' in text


def test_replaces_existing_valued_option():
    text, _ = gen_api.apply_overrides(PAGE, overrides={'pkg.mod': {'members': 'a, b'}})
    assert '   :members: a, b\n' in text
    assert text.count(':members:') == 1


def test_other_modules_unchanged():
    text, applied = gen_api.apply_overrides(PAGE, overrides={'pkg.other': {'no-index': True}})
    assert text == PAGE
    assert applied == set()


def test_shorten_toctree_labels():
    page = ".. toctree::\n   :maxdepth: 1\n\n   pkg.sub.mod_a\n   pkg.sub.mod_b\n\n.. automodule:: pkg.sub\n"
    result = gen_api.shorten_toctree_labels(page)
    assert "   mod_a <pkg.sub.mod_a>\n" in result
    assert "   mod_b <pkg.sub.mod_b>\n" in result
    assert "   :maxdepth: 1\n" in result
    assert ".. automodule:: pkg.sub\n" in result


def test_shorten_toctree_labels_is_idempotent():
    once = gen_api.shorten_toctree_labels("   pkg.mod\n")
    assert gen_api.shorten_toctree_labels(once) == once


def test_normalize_option_order_ignores_option_order():
    reordered = PAGE.replace("   :undoc-members:\n   :show-inheritance:\n", "   :show-inheritance:\n   :undoc-members:\n")
    assert reordered != PAGE
    assert gen_api.normalize_option_order(reordered) == gen_api.normalize_option_order(PAGE)


def test_normalize_option_order_does_not_hide_real_differences():
    other = PAGE.replace("   :undoc-members:\n", "")
    assert gen_api.normalize_option_order(other) != gen_api.normalize_option_order(PAGE)


def test_sync_pages_ignores_option_order_only_differences(tmp_path):
    generated, source = _make_folders(tmp_path)
    (generated / 'pkg.mod.rst').write_text(PAGE, encoding='utf-8', newline='\n')
    reordered = PAGE.replace("   :undoc-members:\n   :show-inheritance:\n", "   :show-inheritance:\n   :undoc-members:\n")
    (source / 'pkg.mod.rst').write_text(reordered, encoding='utf-8', newline='\n')

    result, _ = gen_api.sync_pages(
        generated_dir=generated,
        source_dir=source,
        package_name='pkg',
        config=gen_api.ApidocConfig(),
        write=True,
    )

    assert not result.has_differences
    assert (source / 'pkg.mod.rst').read_text(encoding='utf-8') == reordered


def test_load_config_missing_file(tmp_path):
    config = gen_api.load_config(tmp_path / 'nope.toml')
    assert config.overrides == {}
    assert config.short_toctree_labels is False


def test_load_config_reads_settings_and_overrides(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text(
        '[_settings]\nshort_toctree_labels = true\n\n["pkg.mod"]\nno-index = true\nmembers = "a, b"\n',
        encoding='utf-8',
    )
    config = gen_api.load_config(path)
    assert config.short_toctree_labels is True
    assert config.overrides == {'pkg.mod': {'no-index': True, 'members': 'a, b'}}


def test_load_config_rejects_bad_value(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text('["pkg.mod"]\nmembers = 3\n', encoding='utf-8')
    with pytest.raises(ValueError, match='members'):
        gen_api.load_config(path)


def test_load_config_rejects_unknown_setting(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text('[_settings]\nshort_toctree_label = true\n', encoding='utf-8')
    with pytest.raises(ValueError, match='short_toctree_label'):
        gen_api.load_config(path)


def test_load_config_rejects_non_bool_setting(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text('[_settings]\nshort_toctree_labels = "yes"\n', encoding='utf-8')
    with pytest.raises(ValueError, match='short_toctree_labels'):
        gen_api.load_config(path)


def test_load_config_reads_exclude(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text('[_settings]\nexclude = ["notifiers/retry.py", "*/old"]\n', encoding='utf-8')
    assert gen_api.load_config(path).exclude == ['notifiers/retry.py', '*/old']


@pytest.mark.parametrize('value', ['"retry.py"', '[1, 2]'])
def test_load_config_rejects_bad_exclude(tmp_path, value):
    path = tmp_path / 'o.toml'
    path.write_text(f'[_settings]\nexclude = {value}\n', encoding='utf-8')
    with pytest.raises(ValueError, match='exclude'):
        gen_api.load_config(path)


def test_run_apidoc_passes_exclude_as_absolute_paths(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(gen_api.subprocess, 'run', lambda args, **kwargs: calls.append(args))

    gen_api.run_apidoc(package_dir=tmp_path / 'pkg', output_dir=tmp_path / 'out', exclude=['sub/mod.py'])

    args = calls[0]
    assert args[args.index(str(tmp_path / 'pkg')) + 1:] == [str(tmp_path / 'pkg' / 'sub' / 'mod.py')]


def test_run_apidoc_without_exclude(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(gen_api.subprocess, 'run', lambda args, **kwargs: calls.append(args))

    gen_api.run_apidoc(package_dir=tmp_path / 'pkg', output_dir=tmp_path / 'out')

    assert calls[0][-1] == str(tmp_path / 'pkg')


def _make_folders(tmp_path):
    generated = tmp_path / 'generated'
    source = tmp_path / 'source'
    generated.mkdir()
    source.mkdir()
    return generated, source


def test_sync_pages_keeps_line_endings_and_reports_stale(tmp_path):
    generated, source = _make_folders(tmp_path)
    (generated / 'pkg.mod.rst').write_text(PAGE, encoding='utf-8', newline='\n')
    (source / 'pkg.mod.rst').write_bytes(b'old\r\n')
    (source / 'pkg.gone.rst').write_text('x', encoding='utf-8')
    (source / 'other_package.rst').write_text('x', encoding='utf-8')
    (source / 'index.rst').write_text('x', encoding='utf-8')

    result, applied = gen_api.sync_pages(
        generated_dir=generated,
        source_dir=source,
        package_name='pkg',
        config=gen_api.ApidocConfig(overrides={'pkg.mod': {'no-index': True}}),
        write=True,
    )

    assert result.changed == ['pkg.mod.rst']
    assert result.stale == ['pkg.gone.rst']  # only pages that start with the package name are checked
    assert applied == {'pkg.mod'}
    written = (source / 'pkg.mod.rst').read_bytes()
    assert b'\r\n' in written and b'\n' not in written.replace(b'\r\n', b'')
    assert b':no-index:' in written


def test_sync_pages_check_mode_does_not_write(tmp_path):
    generated, source = _make_folders(tmp_path)
    (generated / 'pkg.new.rst').write_text(PAGE, encoding='utf-8', newline='\n')

    result, _ = gen_api.sync_pages(
        generated_dir=generated,
        source_dir=source,
        package_name='pkg',
        config=gen_api.ApidocConfig(),
        write=False,
    )

    assert result.new == ['pkg.new.rst']
    assert not (source / 'pkg.new.rst').exists()


@pytest.mark.parametrize(
    'short_toctree_labels, expected',
    [(False, '   pkg.sub.mod_a\n'), (True, '   mod_a <pkg.sub.mod_a>\n')],
)
def test_sync_pages_short_toctree_labels_setting(tmp_path, short_toctree_labels, expected):
    generated, source = _make_folders(tmp_path)
    (generated / 'pkg.sub.rst').write_text(".. toctree::\n\n   pkg.sub.mod_a\n", encoding='utf-8', newline='\n')

    gen_api.sync_pages(
        generated_dir=generated,
        source_dir=source,
        package_name='pkg',
        config=gen_api.ApidocConfig(short_toctree_labels=short_toctree_labels),
        write=True,
    )

    assert expected in (source / 'pkg.sub.rst').read_text(encoding='utf-8').replace('\r\n', '\n')