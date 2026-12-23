"""Turn the screenshots of a voice search, made by check_live.mjs, into the GIF in the README.

uv run --with pillow python scripts/make_gif.py <folder with the screenshots> docs/voice-search.gif
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

frames, durations = [], []
for path in sorted(Path(sys.argv[1]).glob("*.png")):
    frame = Image.open(path).convert("RGB")
    frame = frame.resize((760, round(frame.height * 760 / frame.width)), Image.Resampling.LANCZOS)
    if frames and ImageChops.difference(frames[-1], frame).getbbox() is None:
        durations[-1] += 200
    else:
        frames.append(frame)
        durations.append(200)
durations[-1] = 2500
colours = frames[-1].quantize(64)
small = [frame.quantize(palette=colours, dither=Image.Dither.NONE) for frame in frames]
small[0].save(sys.argv[2], save_all=True, append_images=small[1:], duration=durations, loop=0, optimize=True)
print(len(frames), "frames,", Path(sys.argv[2]).stat().st_size // 1024, "KB")
