"""Générateur de visuels whiteboard.

Permet de créer une image sans aucun fichier de départ : un texte, un
pictogramme dessiné au trait, un format. Le résultat est un PNG en
registre « tableau blanc », directement utilisable comme scène.

Ce module ne dépend pas de Streamlit.
"""

from __future__ import annotations

import hashlib
import math
import re
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from core.text import load_font, wrap_text


GENERATED_DIR = Path("assets/generated")

FORMATS = {
    "Paysage 16:9": (1280, 720),
    "Carré": (900, 900),
    "Portrait 9:16": (720, 1280),
}

COLORS = {
    "Noir": (0, 0, 0),
    "Violet SKRIBO": (120, 88, 245),
    "Bleu nuit": (8, 22, 47),
    "Vert": (0, 150, 136),
    "Orange": (230, 120, 60),
}

BACKGROUNDS = {
    "Blanc": (255, 255, 255),
    "Crème": (255, 248, 240),
}

CAPTIONS = {
    "aucun": "Aucun",
    "fleche": "Flèche",
    "cercle": "Cercle",
    "etoile": "Étoile",
    "coeur": "Cœur",
    "ampoule": "Ampoule",
    "coche": "Coche",
    "croix": "Croix",
    "soleil": "Soleil",
    "arbre": "Arbre",
    "livre": "Livre",
    "ordinateur": "Ordinateur",
    "graphique": "Graphique",
    "personne": "Personne",
}


# ------------------------------------------------------------------
# Pictogrammes (dessinés au trait, dans un cadre normalisé)
# ------------------------------------------------------------------

def _center(box):
    x0, y0, x1, y1 = box
    return (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0


def _polyline(draw, points, ink, width, close=False):
    points = list(points)

    if close:
        points.append(points[0])

    draw.line(points, fill=ink, width=width, joint="curve")


def _fleche(draw, box, ink, width):
    _, cy, bw, bh = _center(box)
    x0, _, x1, _ = box

    head = bw * 0.26

    draw.line([(x0 + bw * 0.06, cy), (x1 - bw * 0.06, cy)], fill=ink, width=width)
    draw.line(
        [(x1 - bw * 0.06, cy), (x1 - bw * 0.06 - head, cy - bh * 0.22)],
        fill=ink,
        width=width
    )
    draw.line(
        [(x1 - bw * 0.06, cy), (x1 - bw * 0.06 - head, cy + bh * 0.22)],
        fill=ink,
        width=width
    )


def _cercle(draw, box, ink, width):
    draw.ellipse(box, outline=ink, width=width)


def _etoile(draw, box, ink, width):
    cx, cy, bw, bh = _center(box)
    radius = min(bw, bh) / 2

    points = []
    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        r = radius if index % 2 == 0 else radius * 0.44
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

    _polyline(draw, points, ink, width, close=True)


def _coeur(draw, box, ink, width):
    cx, cy, bw, bh = _center(box)
    scale = min(bw, bh) / 34

    points = []
    for index in range(61):
        t = 2 * math.pi * index / 60
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points.append((cx + x * scale, cy - y * scale * 1.05))

    _polyline(draw, points, ink, width, close=True)


def _ampoule(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2

    radius = min(bw, bh) * 0.23
    bulb_cy = y0 + bh * 0.28

    draw.ellipse(
        [cx - radius, bulb_cy - radius, cx + radius, bulb_cy + radius],
        outline=ink,
        width=width
    )

    neck_half = radius * 0.42
    neck_top = bulb_cy + radius * 0.85
    neck_bottom = y0 + bh * 0.72

    draw.line([(cx - neck_half, neck_top), (cx - neck_half, neck_bottom)],
              fill=ink, width=width)
    draw.line([(cx + neck_half, neck_top), (cx + neck_half, neck_bottom)],
              fill=ink, width=width)
    draw.line([(cx - neck_half, neck_bottom), (cx + neck_half, neck_bottom)],
              fill=ink, width=width)

    base = neck_half * 0.72
    draw.line([(cx - base, neck_bottom + bh * 0.08), (cx + base, neck_bottom + bh * 0.08)],
              fill=ink, width=width)


def _coche(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0

    _polyline(
        draw,
        [(x0 + bw * 0.10, y0 + bh * 0.55),
         (x0 + bw * 0.38, y1 - bh * 0.12),
         (x0 + bw * 0.92, y0 + bh * 0.14)],
        ink,
        width
    )


def _croix(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0

    _polyline(draw, [(x0 + bw * 0.14, y0 + bh * 0.14), (x1 - bw * 0.14, y1 - bh * 0.14)],
              ink, width)
    _polyline(draw, [(x1 - bw * 0.14, y0 + bh * 0.14), (x0 + bw * 0.14, y1 - bh * 0.14)],
              ink, width)


def _soleil(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    radius = min(bw, bh) * 0.22

    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                 outline=ink, width=width)

    for index in range(8):
        angle = index * math.pi / 4
        inner = radius * 1.45
        outer = radius * 2.0
        draw.line(
            [(cx + inner * math.cos(angle), cy + inner * math.sin(angle)),
             (cx + outer * math.cos(angle), cy + outer * math.sin(angle))],
            fill=ink,
            width=width
        )


def _arbre(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2

    draw.line([(cx, y0 + bh * 0.74), (cx, y1 - bh * 0.02)], fill=ink, width=width)

    # Trois étages de sapin : base large en haut du tronc, rétrécissant vers le haut.
    tiers = [
        (0.42, 0.76, 0.32),
        (0.26, 0.58, 0.24),
        (0.10, 0.40, 0.16),
    ]

    for apex, base_y, half in tiers:
        _polyline(
            draw,
            [(cx, y0 + bh * apex),
             (cx + bw * half, y0 + bh * base_y),
             (cx - bw * half, y0 + bh * base_y)],
            ink,
            width,
            close=True
        )


def _livre(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0

    top = y0 + bh * 0.18
    bottom = y1 - bh * 0.14
    middle = (x0 + x1) / 2

    draw.line([(middle, top), (middle, bottom)], fill=ink, width=width)
    _polyline(draw, [(middle, top), (x0 + bw * 0.10, top + bh * 0.08),
                     (x0 + bw * 0.10, bottom), (middle, bottom)], ink, width)
    _polyline(draw, [(middle, top), (x1 - bw * 0.10, top + bh * 0.08),
                     (x1 - bw * 0.10, bottom), (middle, bottom)], ink, width)


def _ordinateur(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0

    screen = [x0 + bw * 0.10, y0 + bh * 0.10, x1 - bw * 0.10, y0 + bh * 0.66]
    draw.rectangle(screen, outline=ink, width=width)

    cx = (x0 + x1) / 2
    draw.line([(cx, y0 + bh * 0.66), (cx, y0 + bh * 0.80)], fill=ink, width=width)
    draw.line([(x0 + bw * 0.26, y0 + bh * 0.80), (x1 - bw * 0.26, y0 + bh * 0.80)],
              fill=ink, width=width)


def _graphique(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0

    axis_x = x0 + bw * 0.14
    axis_y = y1 - bh * 0.12

    draw.line([(axis_x, y0 + bh * 0.08), (axis_x, axis_y)], fill=ink, width=width)
    draw.line([(axis_x, axis_y), (x1 - bw * 0.06, axis_y)], fill=ink, width=width)

    heights = (0.30, 0.52, 0.74)
    bar_width = bw * 0.16
    gap = bw * 0.08

    for index, ratio in enumerate(heights):
        left = axis_x + gap + index * (bar_width + gap)
        draw.rectangle(
            [left, axis_y - bh * ratio, left + bar_width, axis_y],
            outline=ink,
            width=width
        )


def _personne(draw, box, ink, width):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2

    head = min(bw, bh) * 0.20
    head_cy = y0 + bh * 0.26

    draw.ellipse(
        [cx - head, head_cy - head, cx + head, head_cy + head],
        outline=ink,
        width=width
    )

    shoulders_top = y0 + bh * 0.52
    draw.arc(
        [cx - bw * 0.34, shoulders_top, cx + bw * 0.34, y1 + bh * 0.30],
        start=180,
        end=360,
        fill=ink,
        width=width
    )


PICTOGRAMS = {
    "fleche": _fleche,
    "cercle": _cercle,
    "etoile": _etoile,
    "coeur": _coeur,
    "ampoule": _ampoule,
    "coche": _coche,
    "croix": _croix,
    "soleil": _soleil,
    "arbre": _arbre,
    "livre": _livre,
    "ordinateur": _ordinateur,
    "graphique": _graphique,
    "personne": _personne,
}

PICTOGRAM_CHOICES = ["aucun"] + list(PICTOGRAMS)


# ------------------------------------------------------------------
# Génération
# ------------------------------------------------------------------

def generate_image(
    text="",
    pictogram="aucun",
    size=(1280, 720),
    background=(255, 255, 255),
    ink=(0, 0, 0)
):
    """Construit un visuel : texte, pictogramme, ou les deux."""
    text = str(text or "").strip()
    draw_pictogram = PICTOGRAMS.get(pictogram)

    width, height = size
    image = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(image)

    stroke = max(3, int(min(width, height) * 0.012))

    if text and draw_pictogram:
        font_size = int(height * 0.095)
        pict_box = (
            width * 0.26, height * 0.44,
            width * 0.74, height * 0.90
        )
        text_top = height * 0.12
    elif text:
        font_size = int(height * 0.13)
        pict_box = None
        text_top = None
    else:
        font_size = int(height * 0.10)
        pict_box = (
            width * 0.22, height * 0.22,
            width * 0.78, height * 0.78
        )
        text_top = None

    font = load_font(font_size)

    if text:
        lines = wrap_text(text, font, int(width * 0.84))
        line_height = font_size * 1.22
        block_height = line_height * len(lines)

        if text_top is None:
            text_top = (height - block_height) / 2

        for index, line in enumerate(lines):
            line_width = font.getlength(line)
            draw.text(
                ((width - line_width) / 2, text_top + index * line_height),
                line,
                font=font,
                fill=ink
            )

    if draw_pictogram and pict_box:
        draw_pictogram(draw, pict_box, ink, stroke)

    return image


def safe_slug(name, fallback="visuel"):
    """Nom de fichier lisible."""
    normalized = str(name or "").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")[:40]
    return slug or fallback


def save_generated(image, name="visuel"):
    """Enregistre le visuel et retourne son chemin relatif."""
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    data = buffer.getvalue()

    digest = hashlib.sha1(data).hexdigest()[:10]
    path = GENERATED_DIR / f"{safe_slug(name)}-{digest}.png"
    path.write_bytes(data)

    return path.as_posix()
