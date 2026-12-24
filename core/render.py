"""Moteur de rendu commun à l'aperçu et à l'export.

Ce module ne dépend pas de Streamlit : il contient la préparation des
scènes, les styles visuels et la peinture incrémentale des traits.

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

# P4 : les styles ne sont plus décoratifs, ils changent le rendu.
STYLE_LOOKS = {
    "Whiteboard": {
        "background": (255, 255, 255),
        "ink": (0, 0, 0),
        "colors": None,
    },
    "Whiteboard Couleur": {
        "background": (255, 255, 255),
        "ink": (120, 88, 245),
        "colors": None,
        # Chaque trait prend la couleur de l'image source autour de lui.
        "from_image": True,
    },
    "Story": {
        "background": (255, 248, 240),
        "ink": (58, 40, 24),
        "colors": None,
    },
    "Mixte": {
        "background": (255, 255, 255),
        "ink": (0, 0, 0),
        # Les traits sont colorés selon leur priorité.
        "colors": [(30, 30, 30), (120, 88, 245), (0, 150, 136), (230, 120, 60)],
    },
}


def style_look(style):
    """Couleurs et fond associés à un style."""
    return STYLE_LOOKS.get(style, STYLE_LOOKS["Whiteboard"])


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


def sample_stroke_colors(strokes, image, size):
    """Couleur dominante du voisinage de chaque trait, prise dans l'image source.

    Sert au style « Whiteboard Couleur » : le contour d'un t-shirt jaune est
    peint en jaune, celui des cheveux en brun, etc. On ignore le fond clair
    pour ne pas choisir le blanc autour de l'objet.
    """
    source = image.convert("RGB").resize(size, Image.LANCZOS)
    array = np.asarray(source, dtype=np.uint8)
    height, width = array.shape[:2]

    colors = []

    for stroke in strokes:
        points = np.asarray(stroke.get("points") or [], dtype=np.int32)

        if points.size == 0:
            colors.append(None)
            continue

        step = max(1, len(points) // 300)
        points = points[::step]

        xs = np.clip(points[:, 0], 0, width - 1)
        ys = np.clip(points[:, 1], 0, height - 1)

        samples = []

        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                samples.append(array[
                    np.clip(ys + dy, 0, height - 1),
                    np.clip(xs + dx, 0, width - 1)
                ])

        pixels = np.concatenate(samples, axis=0).astype(np.int32)
        brightness = pixels.mean(axis=1)

        # On écarte le fond clair (blanc, crème) pour prendre la couleur de
        # l'objet. 215 garde assez de couleurs vives tout en évitant le
        # beige très pâle des zones peu contrastées.
        kept = pixels[brightness < 215]

        if len(kept) < 3:
            kept = pixels

        quantized = kept // 32
        keys = quantized[:, 0] * 10000 + quantized[:, 1] * 100 + quantized[:, 2]

        values, counts = np.unique(keys, return_counts=True)
        key = values[counts.argmax()]

        color = kept[keys == key].mean(axis=0).round().astype(int)
        colors.append(tuple(int(value) for value in color))

    return colors


def prepare_scene(image, size):
    """Croquis et traits d'une scène, à la résolution de sortie.

    `image` est un chemin ou une image PIL.
    Retourne (croquis PIL, liste de traits). Chaque trait porte aussi une
    clé « color » : la couleur de l'image source autour de ce trait.
    """
    if isinstance(image, (str, Path)):
        image = load_image(image)

    sketch = convert_to_sketch(image)

    width, height = fit_size(sketch.width, sketch.height, *size)

    if (width, height) != sketch.size:
        sketch = sketch.resize((width, height), Image.LANCZOS)

    strokes = extract_strokes(sketch)

    palette = sample_stroke_colors(strokes, image, (width, height))

    for stroke, color in zip(strokes, palette):
        stroke["color"] = color

    return sketch, strokes


class StrokePainter:
    """Peint les traits progressivement sans tout redessiner.

    Le canvas de base contient les traits déjà terminés. À chaque image,
    on ne peint que le trait en cours et on copie la base.
    """

    def __init__(
        self,
        strokes,
        width,
        height,
        thickness=2,
        background=(255, 255, 255),
        ink=(0, 0, 0),
        colors=None,
        stroke_colors=None
    ):
        self.width = width
        self.height = height
        self.thickness = thickness

        self.points = [
            np.array(stroke["points"], dtype=np.int32)
            for stroke in strokes
        ]
        self.priorities = [
            int(stroke.get("priority", 4))
            for stroke in strokes
        ]
        self.total = len(self.points)

        self.background = tuple(background)
        self.ink = tuple(ink)
        self.colors = colors
        self.stroke_colors = stroke_colors

        self.base = np.full((height, width, 3), self.background, dtype=np.uint8)
        self._completed = 0
        self._last_progress = 0.0

    def color_for(self, index):
        """Couleur d'un trait : couleur de l'image, palette par priorité, ou encre."""
        if self.stroke_colors:
            color = self.stroke_colors[index] if index < len(self.stroke_colors) else None

            if color:
                return tuple(color)

        if not self.colors:
            return self.ink

        priority = self.priorities[index]
        return self.colors[min(max(priority - 1, 0), len(self.colors) - 1)]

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
            self.color_for(index),
            self.thickness
        )

    def _reset(self):
        self.base[:] = self.background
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

            # Rien à peindre tant que le trait en cours n'a pas commencé :
            # sinon l'animation s'ouvre sur un point isolé.
            if ratio > 0:
                self._paint(
                    canvas,
                    completed,
                    upto=int(len(self.points[completed]) * ratio)
                )

        return canvas

    def image(self, progress):
        """Même chose, en image PIL."""
        return Image.fromarray(self.frame(progress))


def painter_for(strokes, width, height, style="Whiteboard", thickness=2):
    """Construit un peintre configuré pour un style."""
    look = style_look(style)

    stroke_colors = None

    if look.get("from_image"):
        stroke_colors = [stroke.get("color") for stroke in strokes]

    return StrokePainter(
        strokes,
        width,
        height,
        thickness=thickness,
        background=look["background"],
        ink=look["ink"],
        colors=look["colors"],
        stroke_colors=stroke_colors
    )
