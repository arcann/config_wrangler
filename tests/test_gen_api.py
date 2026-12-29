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


def test_load_overrides_missing_file(tmp_path):
    assert gen_api.load_overrides(tmp_path / 'nope.toml') == {}


def test_load_overrides_rejects_bad_value(tmp_path):
    path = tmp_path / 'o.toml'
    path.write_text('["pkg.mod"]\nmembers = 3\n', encoding='utf-8')
    with pytest.raises(ValueError, match='members'):
        gen_api.load_overrides(path)


def test_sync_pages_keeps_line_endings_and_reports_stale(tmp_path):
    generated = tmp_path / 'generated'
    source = tmp_path / 'source'
    generated.mkdir()
    source.mkdir()
    (generated / 'pkg.mod.rst').write_text(PAGE, encoding='utf-8', newline='\n')
    (source / 'pkg.mod.rst').write_bytes(b'old\r\n')
    (source / 'pkg.gone.rst').write_text('x', encoding='utf-8')

    result, applied = gen_api.sync_pages(
        generated_dir=generated,
        source_dir=source,
        overrides={'pkg.mod': {'no-index': True}},
        write=True,
    )

    assert result.changed == ['pkg.mod.rst']
    assert result.stale == []  # only config_wrangler*.rst pages are checked for staleness
    assert applied == {'pkg.mod'}
    written = (source / 'pkg.mod.rst').read_bytes()
    assert b'\r\n' in written and b'\n' not in written.replace(b'\r\n', b'')
    assert b':no-index:' in written


def test_sync_pages_check_mode_does_not_write(tmp_path):
    generated = tmp_path / 'generated'
    source = tmp_path / 'source'
    generated.mkdir()
    source.mkdir()
    (generated / 'config_wrangler.new.rst').write_text(PAGE, encoding='utf-8', newline='\n')

    result, _ = gen_api.sync_pages(generated_dir=generated, source_dir=source, overrides={}, write=False)

    assert result.new == ['config_wrangler.new.rst']
    assert not (source / 'config_wrangler.new.rst').exists()