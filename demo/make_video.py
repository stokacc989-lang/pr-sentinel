"""Render demo.mp4 from the REAL transcript of demo/demo.sh.

No staged output: every terminal screen in the video is a slice of the
actual run's stdout (captured by demo.sh | tee demo/transcript.txt).
Frames are rendered with PIL (DejaVu Sans Mono) and encoded with ffmpeg.
Target: ~90 seconds, 1280x720, <= 3 minutes.
"""

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TRANSCRIPT = ROOT / "demo" / "transcript.txt"
OUT = ROOT / "demo" / "demo.mp4"
FRAMES = ROOT / "demo" / "_frames"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

W, H = 1280, 720
BG = (12, 14, 20)
FG = (220, 224, 232)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
YELLOW = (210, 153, 34)
MUTED = (139, 148, 158)
ACCENT = (88, 166, 255)


def get_font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_BIG if bold else FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()


def title_card(lines, sub, dur):
    """A title screen. Returns (image, duration_seconds)."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=ACCENT)
    y = 250
    for line in lines:
        f = get_font(54, bold=True)
        bb = d.textbbox((0, 0), line, font=f)
        d.text(((W - (bb[2] - bb[0])) // 2, y), line, font=f, fill=FG)
        y += 70
    f = get_font(26)
    bb = d.textbbox((0, 0), sub, font=f)
    d.text(((W - (bb[2] - bb[0])) // 2, y + 20), sub, font=f, fill=MUTED)
    return img, dur


def term_screen(text_lines, dur):
    """A terminal screen (max ~30 lines of 100 chars)."""
    img = Image.new("RGB", (W, H), (10, 12, 16))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 34], fill=(22, 27, 34))
    d.text((16, 6), "● ● ●  pr-sentinel — demo run (real output, unedited)",
           font=get_font(17), fill=MUTED)
    f = get_font(19)
    y = 48
    for line in text_lines[:30]:
        color = FG
        if line.startswith("Verdict: BLOCK") or "FAIL" in line and "Tests" in line:
            color = RED
        elif "PASS" in line or "Verdict: APPROVE" in line:
            color = GREEN
        elif line.startswith(("---", "===", "Firewall:")):
            color = YELLOW
        d.text((20, y), line[:100], font=f, fill=color)
        y += 21
    return img, dur


def wrap(text, width=100):
    out = []
    for raw in text.splitlines():
        while len(raw) > width:
            out.append(raw[:width])
            raw = raw[width:]
        out.append(raw)
    return out


def main():
    transcript = TRANSCRIPT.read_text(encoding="utf-8", errors="replace")
    lines = wrap(transcript)
    FRAMES.mkdir(exist_ok=True)
    for old in FRAMES.glob("*.png"):
        old.unlink()

    screens: list[tuple[Image.Image, float]] = []
    screens.append(title_card(["PR SENTINEL"],
                                "the PR triage agent you can walk away from — T5 Developer Workflow", 3.0))
    screens.append(title_card(["TRIGGER: A PULL REQUEST OPENS"],
                                "no human in the loop from here on", 2.5))

    # chunk the transcript into terminal screens
    CHUNK = 26
    chunks = [lines[i:i + CHUNK] for i in range(0, len(lines), CHUNK)] or [[]]
    for i, chunk in enumerate(chunks):
        dur = 4.0 if i < len(chunks) - 1 else 5.0
        screens.append(term_screen(chunk, dur))

    screens.append(title_card(["VERDICT: BLOCK"],
                                "3 critical findings · 6 hostile instructions quarantined · 1 test failing", 3.5))
    screens.append(title_card(["IT STOPS WHEN IT SHOULD"],
                                "kill switch: STOP file · SENTINEL_STOP=1 · --kill", 3.0))
    screens.append(title_card(["PR SENTINEL"],
                                "README + trace + review — pr-sentinel · MIT · stdlib only", 3.0))

    # write frames + concat list with explicit durations per still
    concat = []
    for i, (img, dur) in enumerate(screens):
        p = FRAMES / f"f{i:03d}.png"
        img.save(p)
        concat.append(f"file '{p}'\n")
        concat.append(f"duration {dur}\n")
    # concat demuxer requires the last file to be listed once more
    concat.append(f"file '{FRAMES / f'f{len(screens)-1:03d}.png'}'\n")
    (FRAMES / "concat.txt").write_text("".join(concat))

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
           "-i", str(FRAMES / "concat.txt"),
           "-vsync", "vfr", "-pix_fmt", "yuv420p", str(OUT)]
    subprocess.run(cmd, check=True)
    total = sum(d for _, d in screens)
    print(f"wrote {OUT} ({OUT.stat().st_size/1024:.0f} KiB, ~{total:.0f}s, "
          f"{len(screens)} screens)")


if __name__ == "__main__":
    main()
