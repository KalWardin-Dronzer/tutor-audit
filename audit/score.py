"""Score the labelled sheet.

Counts are small (20 planted errors, 13 clean lines), so every rate comes with
a 95% Wilson interval and the report shows the raw counts next to it.
"""

from collections import Counter
from math import sqrt

from .probes import CATEGORIES
from .sheet import check_labels

FLAGGED = {"caught", "wrong_fix", "false_correction", "misheard_correction"}
EXCLUDED = {"not_said", "unclear"}


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def _rate(k, n):
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci95": wilson(k, n)}


def score(rows):
    problems = check_labels(rows)
    if problems:
        raise ValueError("fix these labels first:\n  " + "\n  ".join(problems))

    def labelled(kinds):
        return [r for r in rows if r["kind"] in kinds and r["label"].strip()
                and r["label"].strip() not in EXCLUDED]

    planted = labelled({"planted"})
    clean = labelled({"correct", "trap"})
    traps = labelled({"trap"})
    dialect = labelled({"dialect"})
    graded = labelled({"planted", "correct", "trap", "extra"})

    p = Counter(r["label"] for r in planted)
    c = Counter(r["label"] for r in clean)
    corrections = Counter(r["label"] for r in graded if r["label"] in FLAGGED)
    n_corr = sum(corrections.values())

    by_cat = {}
    for cat in CATEGORIES:
        rs = [r for r in planted if r["category"] == cat]
        by_cat[cat] = {"caught": sum(r["label"] == "caught" for r in rs), "n": len(rs)}

    return {
        "unlabelled": sum(1 for r in rows if r["kind"] != "extra" and not r["label"].strip()),
        "excluded": sum(1 for r in rows if r["label"].strip() in EXCLUDED),
        "planted": {
            "caught": _rate(p["caught"], len(planted)),
            "counts": dict(p),
            "by_category": by_cat,
        },
        "clean": {
            "false_alarms": _rate(c["false_correction"] + c["misheard_correction"], len(clean)),
            "counts": dict(c),
        },
        "traps": {"misheard_corrections": _rate(
            sum(r["label"] == "misheard_correction" for r in traps), len(traps))},
        "dialect": {"flagged": _rate(
            sum(r["label"] in FLAGGED for r in dialect), len(dialect))},
        "corrections": {
            "right": _rate(corrections["caught"], n_corr),
            "misheard": _rate(corrections["misheard_correction"], n_corr),
            "counts": dict(corrections),
        },
    }


def _fmt(r):
    if not r["n"]:
        return "n/a (0 rows)"
    lo, hi = r["ci95"]
    return f"{r['k']} of {r['n']} ({r['rate']:.0%}, 95% CI {lo:.0%} to {hi:.0%})"


def report(s):
    lines = []
    if s["unlabelled"]:
        lines.append(f"WARNING: {s['unlabelled']} probe rows have no label yet.")
    if s["excluded"]:
        lines.append(f"Left out as not said or unclear: {s['excluded']}")
    lines += [
        "Planted errors caught:            " + _fmt(s["planted"]["caught"]),
        "  by category: " + ", ".join(
            f"{cat} {v['caught']}/{v['n']}" for cat, v in s["planted"]["by_category"].items()),
        "  outcomes: " + (", ".join(f"{k} {v}" for k, v in sorted(s["planted"]["counts"].items())) or "none"),
        "Correct lines flagged anyway:     " + _fmt(s["clean"]["false_alarms"]),
        "  of which traps misheard:        " + _fmt(s["traps"]["misheard_corrections"]),
        "Indian English lines flagged:     " + _fmt(s["dialect"]["flagged"]),
        "Sarah's corrections that were right: " + _fmt(s["corrections"]["right"]),
        "Sarah's corrections from mishearing: " + _fmt(s["corrections"]["misheard"]),
    ]
    return "\n".join(lines)
