"""Main animée du moteur SKRIBO.

Ce module ne dépend pas de Streamlit : il est utilisé aussi bien par
l'aperçu temps réel (core/director_preview.py) que par le rendu MP4
(video_builder.py), et pourra tourner dans un worker FastAPI.
"""

from functools import lru_cache
from pathlib import Path

from PIL import Image


HAND_PATH = Path("assets/images/hand.png")
HAND_SIZE = 160
HAND_RATIO = 0.22


def hand_size_for(width, height):
    """Taille de main cohérente avec la taille du cadre.

    Une main de 160 px sur un cadre de 536 px de large paraît énorme :
    la taille suit donc le plus petit côté.
    """
    return max(48, int(min(width, height) * HAND_RATIO))



@lru_cache(maxsize=8)
def load_hand(hand_path: str, size: int) -> Image.Image:
    """Charge et redimensionne la main une seule fois (cache mémoire).

    Le décodage du PNG était refait à chaque image de chaque scène :
    c'est le poste de coût le plus facile à supprimer.
    """
    hand = Image.open(hand_path).convert("RGBA")
    return hand.resize((size, size), Image.LANCZOS)


def get_current_tip(strokes, progress):
    """Retourne la position actuelle de la pointe du marqueur
    en parcourant progressivement tous les points des contours.
    """
    total_points = sum(len(s["points"]) for s in strokes)

    if total_points == 0:
        return (0, 0)

    target = int(progress * (total_points - 1))

    count = 0

    for stroke in strokes:
        pts = stroke["points"]

        if count + len(pts) > target:
            return tuple(map(int, pts[target - count]))

        count += len(pts)

    last = strokes[-1]["points"][-1]
    return tuple(map(int, last))


def overlay_hand(frame, position, hand_path=None, size=HAND_SIZE):
    """Colle la main sur l'image en gardant la transparence."""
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
