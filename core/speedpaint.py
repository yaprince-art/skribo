"""Styles « peinture » : SpeedPaint et Colorisation.

SpeedPaint : l'image source est peinte par touches (ellipses) réparties un
peu partout (ordre mélangé, reproductible), puis l'image finale est
exactement la source.

Colorisation : l'image apparaît d'abord en noir et blanc ; la main passe
ensuite et la couleur apparaît sous elle (mêmes touches, cette fois colorées).
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw


COLOR_PHASE = 0.2  # part du temps où l'image reste en noir & blanc
ORDER_SEED = 20261224  # ordre mélangé mais reproductible d'un rendu à l'autre


def _make_dabs(width, height):
    """Touches de peinture : liste de (masque 'L', boîte, centre).

    Les ellipses se chevauchent (rx = cellule, ry = 0,6 cellule), si bien
    qu'après la dernière touche, toute l'image est couverte. Les touches
    sont mélangées : la main va un peu partout, pas ligne après ligne.
    """
    cell = max(16, int(min(width, height) / 20))

    cols = math.ceil(width / cell)
    rows = math.ceil(height / cell)

    rx = cell
    ry = max(4, int(cell * 0.6))

    dabs = []

    for row in range(rows):
        for col in range(cols):
            cx = col * cell + cell / 2
            cy = row * cell + cell / 2

            x0 = max(0, int(cx - rx))
            y0 = max(0, int(cy - ry))
            x1 = min(width, int(cx + rx))
            y1 = min(height, int(cy + ry))

            if x1 <= x0 or y1 <= y0:
                continue

            mask = Image.new("L", (x1 - x0, y1 - y0), 0)
            ImageDraw.Draw(mask).ellipse(
                [cx - rx - x0, cy - ry - y0, cx + rx - x0, cy + ry - y0],
                fill=255
            )

            dabs.append((mask, (x0, y0, x1, y1), (int(cx), int(cy))))

    random.Random(ORDER_SEED).shuffle(dabs)

    return dabs


class _DabPainter:
    """Base commune : peint les touches une à une (ordre mélangé, reproductible)."""

    def __init__(self, source, start_image=None):
        self.source = source.convert("RGB")
        self.width, self.height = self.source.size
        self.dabs = _make_dabs(self.width, self.height)
        self.total = len(self.dabs)

        self.base = (start_image or Image.new("RGB", (self.width, self.height), (255, 255, 255))).convert("RGB")
        self.canvas = self.base.copy()
        self._applied = 0

    def _apply(self, count):
        while self._applied < count:
            mask, box, _ = self.dabs[self._applied]
            self.canvas.paste(self.source.crop(box), box[:2], mask)
            self._applied += 1

    def _rewind(self, count):
        self.canvas = self.base.copy()
        self._applied = 0
        self._apply(count)

    def _count_for(self, progress):
        raise NotImplementedError

    def image(self, progress):
        count = self._count_for(progress)

        if count < self._applied:
            self._rewind(count)
        else:
            self._apply(count)

        if count >= self.total:
            return self.source.copy()

        return self.canvas.copy()

    def hand_position(self, progress):
        count = self._count_for(progress)

        if count <= 0:
            return None

        return self.dabs[min(count, self.total) - 1][2]


class SpeedPaintPainter(_DabPainter):
    """L'image se peint par touches réparties un peu partout."""

    def _count_for(self, progress):
        progress = min(max(float(progress), 0.0), 1.0)
        return int(round(progress * self.total))


class ColorisationPainter(_DabPainter):
    """Noir & blanc d'abord, puis la couleur apparaît sous la main."""

    def __init__(self, source):
        gray = source.convert("L").convert("RGB")
        super().__init__(source, start_image=gray)
        self._gray = gray.copy()

    def _count_for(self, progress):
        progress = min(max(float(progress), 0.0), 1.0)

        if progress <= COLOR_PHASE:
            return 0

        share = (progress - COLOR_PHASE) / (1.0 - COLOR_PHASE)
        return int(round(share * self.total))

    def hand_position(self, progress):
        if progress <= COLOR_PHASE:
            return None

        return super().hand_position(progress)


def painter_from_source(style, source):
    """Construit le peintre d'un style « peinture » à partir de l'image source."""
    if style == "Colorisation":
        return ColorisationPainter(source)

    return SpeedPaintPainter(source)
