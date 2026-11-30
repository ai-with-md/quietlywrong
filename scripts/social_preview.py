"""Render docs/social-preview.png, the card GitHub shows when the repo is shared.

Same palette as a study page: dark surface, one finding as a number, and where to
read the rest. GitHub has no API for the social preview, so the file is set in the
repository settings. Run with `python scripts/social_preview.py`.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "social-preview.png"

WIDTH, HEIGHT = 1280, 640
MARGIN = 72
SURFACE = "#111116"
INK = "#F4F1EA"
INK_2 = "#B9B5C2"
MUTED = "#85818F"
LIME = "#D4FF3F"
CORAL = "#F0563F"

SANS = ["Avenir Next", "Avenir", "Helvetica Neue", "DejaVu Sans"]
MONO = ["Menlo", "DejaVu Sans Mono"]


def font(family: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """The first font of the stack that this machine has."""
    props = font_manager.FontProperties(family=family, weight="bold" if bold else "normal")
    try:
        path = font_manager.findfont(props, fallback_to_default=False)
    except ValueError:
        return ImageFont.load_default()
    return ImageFont.truetype(path, size)


def fit(draw, lines, size, stack, bold=True):
    """Largest size at which every line still fits the card."""
    limit = WIDTH - MARGIN * 2
    while size > 10:
        candidate = font(stack, size, bold=bold)
        if all(draw.textlength(line, font=candidate) <= limit for line in lines):
            return candidate
        size -= 1
    return font(stack, size, bold=bold)


def main() -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), SURFACE)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, WIDTH, 10], fill=LIME)

    eyebrow = font(SANS, 30, bold=True)
    draw.text((MARGIN, 76), "quietlywrong", font=eyebrow, fill=LIME)

    headline = ["A query that runs can", "still be wrong"]
    head = fit(draw, headline, 64, SANS)
    y = 134
    for line in headline:
        draw.text((MARGIN, y), line, font=head, fill=INK)
        y += int(head.size * 1.14)

    number = "44 of 52"
    big = font(SANS, 92, bold=True)
    draw.text((MARGIN, 340), number, font=big, fill=CORAL)

    caption_left = MARGIN + draw.textlength(number, font=big) + 40
    caption = [
        "confirmed mistakes ran with no",
        "error at all, so checking for a",
        "crash misses most of them",
    ]
    note = font(SANS, 26)
    caption_y = 356
    for line in caption:
        draw.text((caption_left, caption_y), line, font=note, fill=INK_2)
        caption_y += int(note.size * 1.42)

    foot = font(MONO, 21)
    footer_y = HEIGHT - 72
    draw.text((MARGIN, footer_y), "github.com/ai-with-md/quietlywrong", font=foot, fill=MUTED)
    right = "Spider, 267 questions, hand-checked"
    draw.text((WIDTH - MARGIN - draw.textlength(right, font=foot), footer_y),
              right, font=foot, fill=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
