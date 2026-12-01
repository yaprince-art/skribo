"""Texte incrusté dans les images (titres de scène)."""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont


FONT_FILES = (
    "arialbd.ttf",
    "Arial Bold.ttf",
    "segoeuib.ttf",
    "DejaVuSans-Bold.ttf",
    "LiberationSans-Bold.ttf",
)

MIN_SIZE = 16
MAX_RATIO = 0.86
BOTTOM_MARGIN = 0.045
LINE_SPACING = 1.28
BAND_COLOR = (255, 255, 255, 200)


@lru_cache(maxsize=16)
def load_font(size):
    """Charge une police grasse, avec repli sur la police par défaut."""
    for name in FONT_FILES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def wrap_text(text, font, max_width):
    """Découpe un texte pour tenir dans max_width."""
    lines = []

    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        current = ""

        for word in words:
            candidate = f"{current} {word}".strip()

            if font.getlength(candidate) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word

        lines.append(current)

    return [line for line in lines if line] or [""]


def draw_caption(image, text, ink=(25, 25, 25), band=BAND_COLOR):
    """Incruste un texte en bas de l'image, sur un bandeau translucide.

    Le bandeau garantit la lisibilité même quand le dessin occupe le bas
    de l'image.
    """
    text = str(text or "").strip()

    if not text:
        return image

    image = image.convert("RGB")

    size = max(MIN_SIZE, int(image.height * 0.052))
    font = load_font(size)

    max_width = int(image.width * MAX_RATIO)
    lines = wrap_text(text, font, max_width)

    line_height = size * LINE_SPACING
    block_height = line_height * len(lines)

    bottom = image.height - int(image.height * BOTTOM_MARGIN)
    top = max(0, bottom - block_height)

    widest = max(font.getlength(line) for line in lines)

    if band:
        pad_x = int(size * 0.5)
        pad_y = int(size * 0.35)

        left = max(0, (image.width - widest) / 2 - pad_x)
        right = min(image.width, (image.width + widest) / 2 + pad_x)

        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        ImageDraw.Draw(overlay).rounded_rectangle(
            [left, max(0, top - pad_y), right, min(image.height, bottom + pad_y)],
            radius=int(size * 0.5),
            fill=band
        )

        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(image)

    for index, line in enumerate(lines):
        width = font.getlength(line)
        x = (image.width - width) / 2
        y = top + index * line_height

        draw.text((x, y), line, font=font, fill=ink)

    return image
