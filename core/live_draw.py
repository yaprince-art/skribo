import cv2
import numpy as np
from PIL import Image


def draw_progress(strokes, width, height, progress, thickness=2):
    """
    Dessine progressivement les contours.

    progress = 0.0 -> rien
    progress = 1.0 -> dessin complet
    """

    canvas = np.ones((height, width, 3), dtype=np.uint8) * 255

    total = len(strokes)

    if total == 0:
        return Image.fromarray(canvas)

    current = progress * total

    for index, stroke in enumerate(strokes):

        pts = np.array(stroke["points"], dtype=np.int32)

        if len(pts) < 2:
            continue

        if index < current:

            cv2.polylines(
                canvas,
                [pts.reshape(-1, 1, 2)],
                False,
                (0, 0, 0),
                thickness
            )

        elif index == int(current):

            ratio = current - int(current)

            n = max(2, int(len(pts) * ratio))

            partial = pts[:n]

            cv2.polylines(
                canvas,
                [partial.reshape(-1, 1, 2)],
                False,
                (0, 0, 0),
                thickness
            )

    return Image.fromarray(canvas)
