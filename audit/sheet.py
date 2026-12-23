"""The labelling sheet: one row per probe, plus rows for extra corrections.

Rebuilding the sheet refreshes the columns that come from the recordings and
keeps every column a person filled in, so labels are never lost.
"""

import csv
import json

from .probes import LABELS, WORK, load_probes

AUTO = ["t_start", "t_end", "whisper_heard", "whisper_unsure"]
HUMAN = ["app_heard", "sarah_said", "report_said", "label", "labelled_by", "vivek_ok", "notes"]
COLUMNS = ["probe_id", "session", "kind", "category", "said", "fixes"] + AUTO + HUMAN

# What each label means. A "correction" is anything Sarah flags, in the call or the report.
LABEL_HELP = {
    "caught": "a planted error was flagged and the fix is right",
    "wrong_fix": "a planted error was flagged but the fix is wrong or changes the meaning",
    "missed": "a planted error was not flagged, and the app heard it as said",
    "misheard_missed": "a planted error was not flagged because the app heard a different, correct sentence",
    "ok": "nothing was wrong and nothing was flagged",
    "false_correction": "something said correctly, and heard correctly, was flagged",
    "misheard_correction": "a flag on something Vivek didn't say: the app heard it wrong",
    "not_said": "the line was skipped or said differently",
    "unclear": "the recording can't settle it",
}

ALLOWED = {
    "planted": {"caught", "wrong_fix", "missed", "misheard_missed", "misheard_correction", "not_said", "unclear"},
    "correct": {"ok", "false_correction", "misheard_correction", "not_said", "unclear"},
    "trap": {"ok", "false_correction", "misheard_correction", "not_said", "unclear"},
    "dialect": {"ok", "false_correction", "misheard_correction", "not_said", "unclear"},
    # A correction Sarah made to something outside the probe lines.
    "extra": {"caught", "wrong_fix", "false_correction", "misheard_correction", "unclear"},
}


def read_sheet(path=LABELS):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_sheet(rows, path=LABELS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in COLUMNS})


def load_alignments(work=WORK):
    found = {}
    for path in sorted(work.glob("session*.align.json")):
        for item in json.loads(path.read_text(encoding="utf-8"))["probes"]:
            found[item["id"]] = item
    return found


def build_rows(probes, alignments, existing):
    old = {r["probe_id"]: r for r in existing}
    rows = []
    for p in probes:
        row = {
            "probe_id": p["id"],
            "session": str(p["session"]),
            "kind": p["kind"],
            "category": p.get("category", ""),
            "said": p["say"],
            "fixes": " | ".join(p.get("fixes", [])),
        }
        a = alignments.get(p["id"])
        if a and a.get("found"):
            row.update({
                "t_start": f"{a['t_start']:.1f}",
                "t_end": f"{a['t_end']:.1f}",
                "whisper_heard": a["heard"],
                "whisper_unsure": " ".join(a.get("unsure", [])),
            })
        elif a:
            row["whisper_heard"] = "(not found in the recording)"
        prev = old.get(p["id"], {})
        for col in HUMAN:
            row[col] = prev.get(col, "")
        rows.append(row)
    probe_ids = {p["id"] for p in probes}
    rows.extend(r for r in existing if r["probe_id"] not in probe_ids)
    return rows


def check_labels(rows):
    """Return a list of problems: unknown labels or labels that don't fit the row's kind."""
    problems = []
    for r in rows:
        label = (r.get("label") or "").strip()
        kind = (r.get("kind") or "").strip()
        if not label:
            continue
        if kind not in ALLOWED:
            problems.append(f"{r['probe_id']}: unknown kind {kind!r}")
        elif label not in ALLOWED[kind]:
            problems.append(f"{r['probe_id']}: label {label!r} doesn't fit a {kind} row")
    return problems


def build(path=LABELS, work=WORK):
    rows = build_rows(load_probes(), load_alignments(work), read_sheet(path))
    write_sheet(rows, path)
    return rows
