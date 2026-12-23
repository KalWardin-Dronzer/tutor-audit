"""Transcribe a session recording with Whisper, keeping each word's time and confidence.

Whisper is a second, independent listener. It is given no prompt, and above
all not the probe script, so that where it hears "walked" and the app shows
"walk" the disagreement means something.
"""

import json

RATE = 16000


def load_audio(path, rate=RATE):
    """Mono float32 samples at 16 kHz from any audio or video file.

    Decoded here rather than by faster-whisper, whose own decoder passes an
    argument newer PyAV releases no longer accept.
    """
    import av
    import numpy as np

    chunks = []
    with av.open(str(path)) as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
        for frame in container.decode(container.streams.audio[0]):
            chunks.extend(f.to_ndarray() for f in resampler.resample(frame))
        chunks.extend(f.to_ndarray() for f in resampler.resample(None))
    return np.concatenate(chunks, axis=1).reshape(-1).astype(np.float32) / 32768.0


def transcribe(path, model_size="small.en", device="cpu", compute_type="int8"):
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        load_audio(path),
        language="en",
        word_timestamps=True,
        vad_filter=True,
        condition_on_previous_text=False,
        beam_size=5,
    )
    words = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if text:
                words.append({
                    "word": text,
                    "start": round(w.start, 2),
                    "end": round(w.end, 2),
                    "prob": round(w.probability, 3),
                })
    return {
        "source": path.name,
        "model": model_size,
        "duration": round(info.duration, 2),
        "words": words,
    }


def save(result, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
