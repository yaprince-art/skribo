"""Main animée du moteur SKRIBO.

Deux familles d'assets :
* Whiteboard : la photo d'origine main + marqueur (`hand.png`) ;
* SpeedPaint / Colorisation : mains illustrées au crayon (3 teintes de peau)
  et un crayon seul, détourés depuis les visuels fournis.

Chaque nouvel asset porte une ancre « pointe » (`hand_pencil.json`) : c'est
le point qu'on pose exactement sur le tracé.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from PIL import Image


HAND_PATH = Path("assets/images/hand.png")  # Whiteboard : photo main + marqueur
HAND_SIZE = 160
HAND_RATIO = 0.32          # « Grande »
HAND_RATIO_MOYENNE = 0.22  # « Moyenne »

HAND_SIZES = ("aucune", "moyenne", "grande")
HAND_SIZE_CHOICES = ("auto",) + HAND_SIZES
HAND_TONES = ("claire", "moyenne", "foncee")
DEFAULT_HAND_TONE = "moyenne"
DEFAULT_HAND_SIZE = "auto"
DEFAULT_HAND_BY_STYLE = {
    "Whiteboard": "grande",
    "SpeedPaint": "moyenne",
    "Colorisation": "aucune",
}
METADATA_PATH = Path("assets/images/hand_pencil.json")
ASSET_DIR = Path("assets/images")


def hand_ratio(size_name):
    """0,32 pour Grande, 0,22 pour Moyenne."""
    return HAND_RATIO_MOYENNE if size_name == "moyenne" else HAND_RATIO


def hand_size_for(width, height, size_name="grande"):
    """Taille (côté du carré) pour la main photo du Whiteboard."""
    return max(48, int(min(width, height) * hand_ratio(size_name)))


def resolve_hand_size(style, global_choice="auto", scene_choice=""):
    """Taille effective : surcharge de la scène > réglage global > défaut du style."""
    choice = str(scene_choice or "").strip().lower()

    if not choice:
        choice = str(global_choice or "auto").strip().lower()

    if choice == "auto":
        return DEFAULT_HAND_BY_STYLE.get(style, "grande")

    if choice in HAND_SIZES:
        return choice

    return DEFAULT_HAND_BY_STYLE.get(style, "grande")


@lru_cache(maxsize=8)
def _metadata():
    return json.loads(METADATA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def load_illustration(asset, width):
    """Redimensionne un asset illustré et retourne (image, ancre de pointe).

    `asset` : une teinte ("claire", "moyenne", "foncee") pour la main
    illustrée, ou "pencil" pour le crayon seul.
    """
    meta = _metadata()[asset]
    image = Image.open(ASSET_DIR / meta["file"]).convert("RGBA")

    ratio = float(width) / image.width
    size = (int(round(width)), max(1, int(round(image.height * ratio))))
    image = image.resize(size, Image.LANCZOS)
    anchor = (meta["tip"][0] * ratio, meta["tip"][1] * ratio)

    return image, anchor


def pencil_width_for(width, height):
    """Largeur du crayon seul, à la même échelle que dans la main « moyenne »."""
    meta = _metadata()
    base = int(min(width, height) * HAND_RATIO_MOYENNE)
    return max(1, int(round(base * meta["pencil"]["width"] / meta["moyenne"]["width"])))


def _composite_clipped(frame, image, dest):
    """Colle image (RGBA) sur frame en gérant les débords hors du cadre."""
    frame = frame.convert("RGBA")
    dx, dy = dest

    sx0, sy0 = max(0, -dx), max(0, -dy)
    sx1 = min(image.width, frame.width - dx)
    sy1 = min(image.height, frame.height - dy)

    if sx1 <= sx0 or sy1 <= sy0:
        return frame

    piece = image.crop((sx0, sy0, sx1, sy1))
    frame.alpha_composite(piece, dest=(dx + sx0, dy + sy0))
    return frame


def overlay_illustrated_hand(frame, position, width, tone="moyenne"):
    """Main illustrée au crayon : la pointe de l'asset est posée sur position."""
    asset = tone if tone in HAND_TONES else DEFAULT_HAND_TONE
    image, anchor = load_illustration(asset, width)
    dest = (
        int(round(position[0] - anchor[0])),
        int(round(position[1] - anchor[1]))
    )
    return _composite_clipped(frame, image, dest)


def overlay_pencil(frame, position, width):
    """Crayon seul (mode « Aucune ») : pointe posée sur position."""
    image, anchor = load_illustration("pencil", width)
    dest = (
        int(round(position[0] - anchor[0])),
        int(round(position[1] - anchor[1]))
    )
    return _composite_clipped(frame, image, dest)


@lru_cache(maxsize=8)
def load_hand(hand_path: str, size: int) -> Image.Image:
    """Charge et redimensionne la main photo (Whiteboard) une seule fois."""
    hand = Image.open(hand_path).convert("RGBA")
    return hand.resize((size, size), Image.LANCZOS)


def get_current_tip(strokes, progress):
    """Position de la pointe du marqueur, sur la même horloge que l'encre.

    Le peintre (core/render.py) avance trait par trait : `progress * total`
    donne l'indice du trait courant, le reste une proportion dans ce trait.
    La main doit utiliser exactement ce découpage, sinon l'encre prend de
    l'avance sur le stylo.
    """
    total = len(strokes)

    if total == 0:
        return (0, 0)

    progress = min(max(float(progress), 0.0), 1.0)

    current = progress * total
    index = min(int(current), total - 1)

    points = strokes[index]["points"]

    if not points:
        return (0, 0)

    ratio = current - index

    if ratio <= 0:
        x, y = points[0]
    else:
        count = min(max(2, int(len(points) * ratio)), len(points))
        x, y = points[count - 1]

    return (int(x), int(y))


def overlay_hand(frame, position, hand_path=None, size=HAND_SIZE):
    """Colle la photo main + marqueur (Whiteboard) en gardant la transparence."""
    path = Path(hand_path) if hand_path else HAND_PATH

    if not path.exists():
        return frame

    hand = load_hand(str(path), size)

    frame = frame.convert("RGBA")

    x, y = position

    offset = (
        int(x - hand.width * 0.18),
        int(y - hand.height * 0.12)
    )

    frame.alpha_composite(hand, dest=offset)

    return frame
