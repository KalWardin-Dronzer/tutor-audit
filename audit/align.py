"""Find each probe line in a session transcript.

The transcript holds both voices, and Sarah often repeats a line when she
corrects it. Vivek says it first, so among windows that match about as well
as the best one, the earliest wins.
"""

from rapidfuzz import fuzz

from .probes import normalize

MIN_SCORE = 70.0
NEAR_BEST = 5.0
SLACK = 2          # windows may be up to this many tokens shorter or longer than the line
UNSURE = 0.5       # Whisper word probability below this is listed as unsure
AFTER = 30.0       # seconds of reply kept after each line


def tokenize(words):
    """Flatten Whisper words into (token, word index) pairs."""
    return [(tok, i) for i, w in enumerate(words) for tok in normalize(w["word"])]


def _candidates(tokens, target, n, blocked):
    found = []
    for length in range(max(1, n - SLACK), n + SLACK + 1):
        for s in range(len(tokens) - length + 1):
            e = s + length
            if any(s < be and bs < e for bs, be in blocked):
                continue
            text = " ".join(t for t, _ in tokens[s:e])
            score = fuzz.ratio(target, text)
            if score >= MIN_SCORE:
                found.append((score, s, e))
    return found


def _pick(cands):
    """Earliest cluster of windows that comes near the best score; its best window."""
    best = max(c[0] for c in cands)
    first = min((c for c in cands if c[0] >= best - NEAR_BEST), key=lambda c: c[1])
    cluster = [c for c in cands if c[1] < first[2] and first[1] < c[2]]
    return max(cluster, key=lambda c: (c[0], -(c[2] - c[1])))


def align(words, probes):
    tokens = tokenize(words)
    blocked = []
    out = []
    for p in probes:
        target_tokens = normalize(p["say"])
        cands = _candidates(tokens, " ".join(target_tokens), len(target_tokens), blocked)
        if not cands:
            out.append({"id": p["id"], "found": False})
            continue
        score, s, e = _pick(cands)
        blocked.append((s, e))
        first_w, last_w = tokens[s][1], tokens[e - 1][1]
        span = words[first_w:last_w + 1]
        out.append({
            "id": p["id"],
            "found": True,
            "score": round(score, 1),
            "t_start": span[0]["start"],
            "t_end": span[-1]["end"],
            "heard": " ".join(w["word"] for w in span),
            "unsure": [w["word"] for w in span if w["prob"] < UNSURE],
            "_last_word": last_w,
        })

    # Text after each line, up to the next line or AFTER seconds, for Sarah's reply.
    starts = sorted(o["t_start"] for o in out if o["found"])
    for o in out:
        if not o["found"]:
            continue
        later = [t for t in starts if t > o["t_start"]]
        stop = min([o["t_end"] + AFTER] + later[:1])
        after = [w["word"] for w in words[o.pop("_last_word") + 1:] if w["start"] < stop]
        o["after"] = " ".join(after)
    return out
