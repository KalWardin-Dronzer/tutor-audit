"""Command line for the Sarah correction audit.

    python -m audit run 1 2 3      transcribe, align, grab frames, rebuild the sheet
    python -m audit transcribe 1   Whisper only (cached; --force to redo)
    python -m audit align 1
    python -m audit frames 1
    python -m audit sheet          rebuild private/labels.csv, keeping filled-in columns
    python -m audit score          scores from private/labels.csv
"""

import argparse
import json
import sys

from . import align as align_mod
from . import frames as frames_mod
from . import sheet as sheet_mod
from .probes import LABELS, RECORDINGS, WORK, load_probes
from .score import report, score

MEDIA = {".mp4", ".mov", ".m4a", ".mp3", ".wav", ".webm", ".mkv", ".3gp"}


def recording(n):
    hits = [p for p in RECORDINGS.glob(f"session{n}.*") if p.is_file() and p.suffix.lower() in MEDIA]
    if not hits:
        sys.exit(f"no recording for session {n} in {RECORDINGS}")
    return hits[0]


def words_path(n):
    return WORK / f"session{n}.words.json"


def align_path(n):
    return WORK / f"session{n}.align.json"


def cmd_transcribe(n, model, force):
    out = words_path(n)
    if out.exists() and not force:
        print(f"session {n}: transcript cached at {out}")
        return
    from .transcribe import save, transcribe
    src = recording(n)
    print(f"session {n}: transcribing {src.name} with {model} ...", flush=True)
    result = transcribe(src, model_size=model)
    save(result, out)
    print(f"session {n}: {len(result['words'])} words, {result['duration']:.0f} s")


def cmd_align(n):
    words = json.loads(words_path(n).read_text(encoding="utf-8"))["words"]
    probes = [p for p in load_probes() if p["session"] == n]
    found = align_mod.align(words, probes)
    align_path(n).write_text(json.dumps({"session": n, "probes": found}, indent=1), encoding="utf-8")
    hits = sum(f["found"] for f in found)
    print(f"session {n}: found {hits} of {len(found)} lines")
    for f in found:
        if f["found"]:
            flag = f"  unsure: {' '.join(f['unsure'])}" if f["unsure"] else ""
            print(f"  {f['id']:6} {f['t_start']:7.1f}s  {f['score']:5.1f}  {f['heard']}{flag}")
        else:
            print(f"  {f['id']:6}  not found")


def cmd_frames(n):
    src = recording(n)
    found = json.loads(align_path(n).read_text(encoding="utf-8"))["probes"]
    times, names = [], []
    for f in found:
        if f["found"]:
            for off in frames_mod.OFFSETS:
                times.append(f["t_end"] + off)
                names.append(f"{f['id']}_+{off:02.0f}s")
    written = frames_mod.grab(src, times, WORK / "frames" / f"session{n}", names)
    print(f"session {n}: {len(written)} frames")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m audit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "transcribe", "align", "frames"):
        sp = sub.add_parser(name)
        sp.add_argument("sessions", nargs="+", type=int)
        if name in ("run", "transcribe"):
            sp.add_argument("--model", default="small.en")
            sp.add_argument("--force", action="store_true")
    sub.add_parser("sheet")
    sp = sub.add_parser("score")
    sp.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd in ("run", "transcribe"):
        for n in args.sessions:
            cmd_transcribe(n, args.model, args.force)
    if args.cmd in ("run", "align"):
        for n in args.sessions:
            cmd_align(n)
    if args.cmd in ("run", "frames"):
        for n in args.sessions:
            cmd_frames(n)
    if args.cmd in ("run", "sheet"):
        rows = sheet_mod.build()
        print(f"sheet: {len(rows)} rows in {LABELS}")
    if args.cmd == "score":
        s = score(sheet_mod.read_sheet())
        print(json.dumps(s, indent=1) if args.json else report(s))


if __name__ == "__main__":
    main()
