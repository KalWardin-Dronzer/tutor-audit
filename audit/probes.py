"""The probe set and the text normalisation shared by alignment and scoring."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "probes.json"
PRIVATE = ROOT / "private"
RECORDINGS = PRIVATE / "recordings"
WORK = PRIVATE / "work"
LABELS = PRIVATE / "labels.csv"

KINDS = ("planted", "correct", "dialect", "trap")
CATEGORIES = ("article", "tense", "agreement", "preposition", "since_for")


def load_probes(path=PROBES):
    probes = json.loads(Path(path).read_text(encoding="utf-8"))["probes"]
    ids = [p["id"] for p in probes]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate probe id")
    for p in probes:
        if p["kind"] not in KINDS:
            raise ValueError(f"{p['id']}: unknown kind {p['kind']!r}")
        if p["kind"] == "planted":
            if p.get("category") not in CATEGORIES:
                raise ValueError(f"{p['id']}: planted probe needs a category")
            if not p.get("fixes"):
                raise ValueError(f"{p['id']}: planted probe needs at least one fix")
    return probes


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve "
         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(n):
    """Spell 0 to 99, so '20 years' and 'twenty years' compare equal."""
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + ("" if ones == 0 else " " + _ONES[ones])


def normalize(text):
    """Lower-case word tokens. Apostrophes stay, so can't and can differ."""
    text = text.lower().replace("\u2019", "'")
    text = re.sub(r"\b\d{1,2}\b", lambda m: number_words(int(m.group())), text)
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return [t.strip("'") for t in text.split() if t.strip("'")]
