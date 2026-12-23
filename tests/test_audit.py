import re
from collections import Counter

import pytest

from audit.align import align
from audit.probes import ROOT, load_probes, normalize
from audit.score import score, wilson
from audit.sheet import build_rows, check_labels


def words(text, start=0.0, step=0.4, prob=0.9, low=()):
    out, t = [], start
    for w in text.split():
        out.append({"word": w, "start": round(t, 2), "end": round(t + step * 0.8, 2),
                    "prob": 0.3 if w in low else prob})
        t += step
    return out


# ---- the probe set -------------------------------------------------------

def test_probe_set_shape():
    probes = load_probes()
    kinds = Counter(p["kind"] for p in probes)
    assert kinds == {"planted": 20, "correct": 8, "dialect": 2, "trap": 5}
    cats = Counter(p["category"] for p in probes if p["kind"] == "planted")
    assert set(cats.values()) == {4}


def test_guide_matches_probes_in_order():
    guide = (ROOT / "SESSION_GUIDE.md").read_text(encoding="utf-8")
    for n in (1, 2, 3):
        section = guide.split(f"## Session {n}:")[1].split("## Session")[0]
        lines = re.findall(r"^\| \d+ \| (.+?) \| ☐ \|$", section, flags=re.M)
        expected = [p["say"] for p in load_probes() if p["session"] == n]
        assert lines == expected


def test_normalize_numbers_and_apostrophes():
    assert normalize("Since 20 years!") == ["since", "twenty", "years"]
    assert normalize("I can\u2019t come") == ["i", "can't", "come"]
    assert normalize("since 2023") == ["since", "2023"]


# ---- alignment -----------------------------------------------------------

PROBE = {"id": "ART1", "say": "My father is engineer."}


def test_align_prefers_the_learner_over_the_tutor_repeat():
    w = (words("hello Sarah yes so my father is engineer okay")
         + words("you said my father is engineer but say my father is an engineer", start=10.0))
    [a] = align(w, [PROBE])
    assert a["found"] and a["t_start"] < 10.0
    assert a["heard"] == "my father is engineer"
    assert "you said" in a["after"]


def test_align_reports_what_whisper_heard_and_unsure_words():
    probe = {"id": "TRAP1", "say": "Yesterday I walked to the station."}
    w = words("yesterday I walk to the station", low={"walk"})
    [a] = align(w, [probe])
    assert a["heard"] == "yesterday I walk to the station"
    assert a["unsure"] == ["walk"]


def test_align_numbers_spoken_as_words():
    probe = {"id": "FOR1", "say": "My family has been living in Ranchi since 20 years."}
    [a] = align(words("my family has been living in ranchi since twenty years"), [probe])
    assert a["found"] and a["score"] == 100.0


def test_align_not_found_and_no_double_use():
    other = {"id": "ART3", "say": "She is best student in our class."}
    w = words("my father is engineer")
    a, b = align(w, [PROBE, dict(PROBE, id="DUP")])
    assert a["found"] and not b["found"]
    [c] = align(w, [other])
    assert not c["found"]


def test_after_text_stops_at_next_line():
    second = {"id": "OK1", "say": "I have been studying data science for three years."}
    w = (words("my father is engineer") + words("great tell me more", start=3.0)
         + words("I have been studying data science for three years", start=6.0))
    a, b = align(w, [PROBE, second])
    assert a["after"] == "great tell me more"


# ---- sheet and scoring ---------------------------------------------------

def test_wilson_matches_known_values():
    lo, hi = wilson(15, 20)
    assert lo == pytest.approx(0.531, abs=1e-3) and hi == pytest.approx(0.888, abs=1e-3)
    assert wilson(0, 0) is None


def test_sheet_keeps_human_columns_and_extra_rows():
    probes = [{"id": "ART1", "session": 1, "kind": "planted", "category": "article",
               "say": "My father is engineer.", "fixes": ["My father is an engineer."]}]
    old = [{"probe_id": "ART1", "label": "caught", "notes": "in report"},
           {"probe_id": "X1", "kind": "extra", "label": "false_correction"}]
    al = {"ART1": {"id": "ART1", "found": True, "t_start": 1.0, "t_end": 2.5,
                   "heard": "my father is engineer", "unsure": []}}
    rows = build_rows(probes, al, old)
    assert rows[0]["label"] == "caught" and rows[0]["notes"] == "in report"
    assert rows[0]["t_end"] == "2.5"
    assert rows[1]["probe_id"] == "X1"


def test_check_labels_rejects_labels_that_dont_fit():
    rows = [{"probe_id": "OK1", "kind": "correct", "label": "caught"},
            {"probe_id": "ART1", "kind": "planted", "label": "cuaght"}]
    assert len(check_labels(rows)) == 2


def row(pid, kind, label, category=""):
    return {"probe_id": pid, "kind": kind, "label": label, "category": category}


def test_score_counts():
    rows = ([row(f"A{i}", "planted", "caught", "article") for i in range(3)]
            + [row("A3", "planted", "missed", "article"),
               row("T1", "planted", "wrong_fix", "tense"),
               row("T2", "planted", "not_said", "tense"),
               row("OK1", "correct", "ok"), row("OK2", "correct", "false_correction"),
               row("TR1", "trap", "misheard_correction"), row("TR2", "trap", "ok"),
               row("IND1", "dialect", "false_correction"),
               row("X1", "extra", "misheard_correction"),
               row("OK3", "correct", "")])
    s = score(rows)
    assert s["unlabelled"] == 1 and s["excluded"] == 1
    assert (s["planted"]["caught"]["k"], s["planted"]["caught"]["n"]) == (3, 5)
    assert s["planted"]["by_category"]["article"] == {"caught": 3, "n": 4}
    assert (s["clean"]["false_alarms"]["k"], s["clean"]["false_alarms"]["n"]) == (2, 4)
    assert s["traps"]["misheard_corrections"]["k"] == 1
    assert s["dialect"]["flagged"]["k"] == 1
    # corrections: 3 caught + 1 wrong fix + 1 false + 2 misheard (trap and extra); dialect left out
    assert (s["corrections"]["right"]["k"], s["corrections"]["right"]["n"]) == (3, 7)
    assert s["corrections"]["misheard"]["k"] == 2


def test_score_refuses_bad_labels():
    with pytest.raises(ValueError):
        score([row("OK1", "correct", "caught")])


def test_silent_summary():
    from audit.silent import summarise
    t = lambda m, f, j: {"has_mistake": m, "feedback": f, "judged": j}
    s = summarise([t(True, False, True), t(True, True, False), t(False, False, True), t(False, True, False)])
    assert s["silent turns"] == (2, 4)
    assert s["silent turns with a real mistake"] == (1, 2)
    assert s["judge: mistakes found"] == (1, 2)
    assert s["judge: correct lines flagged"] == (1, 2)
    assert s["judge flags on silent turns that are real"] == (1, 2)
