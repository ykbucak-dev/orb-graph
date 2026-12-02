"""The file format version (orbgraph/fileformat.py; Kayra 2026-12-02, v1 freezes the file format).

- every part file in parts/ says format 1, and every .orb text says `format 1`;
- a file without a format line loads as format 1 (old files keep loading);
- a newer format is refused with a clear error, in JSON and in text.
"""

import glob
import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

from orbgraph import fileformat as F  # noqa: E402
from orbgraph import text as T  # noqa: E402


def test_v1_is_format_1():
    assert F.FORMAT == 1


def test_every_part_file_says_its_format():
    for f in sorted(glob.glob(os.path.join(ROOT, "parts", "*.json"))):
        d = json.load(open(f))
        if "hits" in d:
            assert d["meta"].get("format") == 1, f
            assert F.load(f) == d


def test_every_orb_text_says_its_format():
    for f in sorted(glob.glob(os.path.join(ROOT, "parts", "text", "*.orb"))):
        assert "\nformat 1\n" in "\n" + open(f).read(), f


def test_missing_format_is_format_1(tmp_path):
    assert F.check(None) == 1 and F.check({}) == 1
    p = tmp_path / "old.json"
    p.write_text(json.dumps({"meta": {"about": "made before 2026-12-02"}, "hits": []}))
    assert F.load(str(p))["hits"] == []
    # a .orb text without its format line reads the same part
    text = open(os.path.join(ROOT, "parts", "text", "refusal-or.orb")).read()
    old = "\n".join(l for l in text.splitlines() if l.strip() != "format 1") + "\n"
    assert T.same_part(T.read(old)[0], T.read(text)[0])


def test_newer_format_is_refused(tmp_path):
    with pytest.raises(ValueError, match="format 2"):
        F.check({"format": 2})
    p = tmp_path / "new.json"
    p.write_text(json.dumps({"meta": {"format": 2}, "hits": []}))
    with pytest.raises(ValueError, match="reads format 1 and older"):
        F.load(str(p))
    text = open(os.path.join(ROOT, "parts", "text", "refusal-or.orb")).read().replace("format 1", "format 2")
    with pytest.raises(T.FormatError):
        T.read(text)


def test_stamp_puts_the_format_in():
    assert F.stamp({"about": "x"}) == {"about": "x", "format": 1}
