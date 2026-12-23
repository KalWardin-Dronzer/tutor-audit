"""Grab screen frames just after each probe line, to read what the app showed."""

OFFSETS = (1.0, 6.0, 12.0)  # seconds after the line ends
WIDTH = 720


def grab(video, times, out_dir, names):
    """Save one PNG per time. Returns the paths written."""
    import av

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with av.open(str(video)) as container:
        if not container.streams.video:
            return written
        stream = container.streams.video[0]
        for t, name in sorted(zip(times, names)):
            container.seek(int(t / stream.time_base), stream=stream, backward=True)
            for frame in container.decode(stream):
                if frame.time is not None and frame.time >= t:
                    img = frame.to_image()
                    if img.width > WIDTH:
                        img = img.resize((WIDTH, round(img.height * WIDTH / img.width)))
                    path = out_dir / f"{name}.png"
                    img.save(path)
                    written.append(path)
                    break
    return written
