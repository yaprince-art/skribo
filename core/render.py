"""Moteur de rendu commun à l'aperçu et à l'export.

Ce module ne dépend pas de Streamlit : il contient la préparation des
scènes et la peinture incrémentale des traits, partagées par
`core/playback.py` (Directeur Preview) et `video_builder.py` (MP4).

Principe de la peinture incrémentale : le canvas des traits déjà terminés
est conservé entre deux images. On n'ajoute que les nouveaux segments au
lieu de redessiner les 56 000 points de l'image à chaque frame.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from core.sketch import convert_to_sketch
from core.stroke_composer import extract_strokes


DEFAULT_FPS = 24
BACKGROUND = 255
INK = (0, 0, 0)


def fit_size(src_w, src_h, dst_w, dst_h):
    """Taille dans laquelle l'image rentre sans déformation."""
    scale = min(dst_w / src_w, dst_h / src_h)
    return max(1, int(src_w * scale)), max(1, int(src_h * scale))


def frame_count(duration, fps=DEFAULT_FPS):
    """Nombre d'images à produire pour une durée donnée."""
    return max(1, int(round(float(duration) * fps)))


def load_image(path):
    """Charge une image en RGB, avec un message d'erreur lisible."""
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Image introuvable : {path}")

    with Image.open(path) as image:
        return image.convert("RGB")


def prepare_scene(image, size):
    """Croquis et traits d'une scène, à la résolution de sortie.

    `image` est un chemin ou une image PIL.
    Retourne (croquis PIL, liste de traits).
    """
    if isinstance(image, (str, Path)):
        image = load_image(image)

    sketch = convert_to_sketch(image)

    width, height = fit_size(sketch.width, sketch.height, *size)

    if (width, height) != sketch.size:
        sketch = sketch.resize((width, height), Image.LANCZOS)

    strokes = extract_strokes(sketch)

    return sketch, strokes


class StrokePainter:
    """Peint les traits progressivement sans tout redessiner.

    Le canvas de base contient les traits déjà terminés. À chaque image,
    on ne peint que le trait en cours et on copie la base.
    """

    def __init__(self, strokes, width, height, thickness=2):
        self.width = width
        self.height = height
        self.thickness = thickness

        self.points = [
            np.array(stroke["points"], dtype=np.int32)
            for stroke in strokes
        ]
        self.total = len(self.points)

        self.base = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
        self._completed = 0
        self._last_progress = 0.0

    def _paint(self, canvas, index, upto=None):
        pts = self.points[index]

        if upto is not None:
            pts = pts[:max(2, upto)]

        if len(pts) < 2:
            return

        cv2.polylines(
            canvas,
            [pts.reshape(-1, 1, 2)],
            False,
            INK,
            self.thickness
        )

    def _reset(self):
        self.base[:] = BACKGROUND
        self._completed = 0

    def frame(self, progress):
        """Image (numpy RGB) correspondant à une progression de 0 à 1."""
        progress = min(max(float(progress), 0.0), 1.0)

        # Retour en arrière (curseur manuel) : on repart de zéro.
        if progress < self._last_progress:
            self._reset()

        self._last_progress = progress

        if self.total == 0:
            return self.base.copy()

        current = progress * self.total
        completed = min(int(current), self.total)

        while self._completed < completed:
            self._paint(self.base, self._completed)
            self._completed += 1

        canvas = self.base.copy()

        if completed < self.total:
            ratio = current - completed
            self._paint(
                canvas,
                completed,
                upto=int(len(self.points[completed]) * ratio)
            )

        return canvas

    def image(self, progress):
        """Même chose, en image PIL."""
        return Image.fromarray(self.frame(progress))
