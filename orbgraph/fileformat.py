"""The file format's version (Kayra, 2026-12-02: v1 freezes the rules and the file format).

Part files (`parts/*.json`, search results' hits.json) carry `"format": 1` in their "meta"; a .orb text
file may say `format 1` on a line of its own. A file without it is format 1: every file made before the
version number existed loads exactly as before.

**Later fields are optional, with defaults**, so an old file always keeps loading. Every field added
after the first graphs already works that way, and every field a later version adds must too:
- "rears" missing: every rear is the sender;
- "wells" missing: no wells;
- "delays" missing: every edge's delay is 1 (the old tick);
- "outputs" missing: one exit, whose target is the part's "target";
- (v2, decided, not built) an edge speed: missing means speed 1.
A reader refuses a file whose format is newer than the one it knows, with a clear error, instead of
reading it wrong.
"""

FORMAT = 1


def stamp(meta):
    """The same meta dict with this format's number in it (for a file being written)."""
    return dict(meta, format=FORMAT)


def check(meta, where="this file"):
    """Raise if `meta` (a file's "meta", or None) says a format newer than FORMAT. Returns its format."""
    v = int((meta or {}).get("format", 1))
    if v > FORMAT:
        raise ValueError(f"{where} is file format {v}; this code reads format {FORMAT} and older")
    return v


def load(path):
    """A part file (`{"meta": ..., "hits": [...]}`) read as JSON, after checking its format: a newer
    format is refused here, before anything reads its parts."""
    import json
    with open(path) as fh:
        d = json.load(fh)
    if isinstance(d, dict):
        check(d.get("meta"), path)
    return d
