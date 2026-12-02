"""tools/library.py must read every saved card in the repo (Kayra, 2026-11-30: it crashed on old
cards twice that day). Cards made before a format change lack newer fields (for example "exits",
added with several exits); the report and the card lines must still work on them."""

import glob
import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))

import library as L  # noqa: E402
from check_parts import card_line  # noqa: E402

CARD_FILES = sorted(os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(ROOT, "results", "**", "*cards.json"),
                                                                    recursive=True))


def test_there_are_saved_cards():
    assert set(L.CARDS) <= set(CARD_FILES)
    assert len(CARD_FILES) >= 5


@pytest.mark.parametrize("f", CARD_FILES)
def test_every_saved_card_gives_a_card_line(f):
    cards = json.load(open(os.path.join(ROOT, f)))
    assert cards, f
    for c in cards:
        assert c["name"] in card_line(c)
        L.function_of(c)


def test_library_report_over_every_saved_card(monkeypatch):
    monkeypatch.chdir(ROOT)
    text, data = L.build(CARD_FILES)
    assert "P = 3k from 12 to 24" in text
    assert [f["function"] for f in data["functions"]] == [p["function"] for p in json.load(open("parts/library.json"))["parts"]]


def test_library_report_matches_the_saved_one(monkeypatch):
    monkeypatch.chdir(ROOT)
    text, _ = L.build()
    assert open("results/part-check/library.txt").read() == text + "\n"
