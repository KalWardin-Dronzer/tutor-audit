"""Find mistakes in turns where the tutor's report said nothing.

    python -m audit.silent            uses data/turns.json and a local Ollama model

The judge sees only the sentence. It never sees the answer key, the label or
whether the report gave feedback. Its answers are then scored against the key.
"""

import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .probes import ROOT
from .score import wilson

MODEL = os.environ.get("AUDIT_MODEL", "heretic4b")
PROMPT = """A learner of English said this sentence aloud:

"{text}"

Does it contain a grammar mistake that an English tutor should correct?
Ignore style, punctuation and vocabulary that is normal in Indian English.
Give the corrected sentence, or repeat the sentence unchanged if it is right."""
SCHEMA = {"type": "object",
          "properties": {"corrected": {"type": "string"}, "has_mistake": {"type": "boolean"}},
          "required": ["corrected", "has_mistake"]}


def judge(text, model=MODEL):
    body = {"model": model, "stream": False, "think": False, "format": SCHEMA,
            "options": {"temperature": 0, "seed": 1, "num_predict": 200},
            "messages": [{"role": "user", "content": PROMPT.format(text=text)}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def summarise(turns):
    """Counts as (k, n) pairs. Each turn needs has_mistake, feedback and judged."""
    silent = [t for t in turns if not t["feedback"]]
    wrong = [t for t in turns if t["has_mistake"]]
    right = [t for t in turns if not t["has_mistake"]]
    flagged = [t for t in silent if t["judged"]]
    return {
        "silent turns": (len(silent), len(turns)),
        "silent turns with a real mistake": (sum(t["has_mistake"] for t in silent), len(silent)),
        "judge: mistakes found": (sum(t["judged"] for t in wrong), len(wrong)),
        "judge: correct lines flagged": (sum(t["judged"] for t in right), len(right)),
        "judge flags on silent turns that are real": (sum(t["has_mistake"] for t in flagged), len(flagged)),
    }


def main():
    turns = json.loads((ROOT / "data/turns.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as ex:
        for t, a in zip(turns, ex.map(lambda t: judge(t["said"]), turns)):
            t["judged"], t["judge_fix"] = a["has_mistake"], a["corrected"]
    out = ROOT / f"data/silent_{MODEL.replace(':', '_')}.json"
    out.write_text(json.dumps(turns, indent=1, ensure_ascii=False), encoding="utf-8")
    print("model:", MODEL)
    for name, (k, n) in summarise(turns).items():
        ci = wilson(k, n)
        print(f"{name:43} {k} of {n}" + (f"  ({k/n:.0%}, 95% CI {ci[0]:.0%} to {ci[1]:.0%})" if n else ""))
    for t in turns:
        if t["judged"] != t["has_mistake"]:
            print("  judge wrong:", t["id"], "|", t["said"], "->", t["judge_fix"], "| judged", t["judged"])


if __name__ == "__main__":
    main()
