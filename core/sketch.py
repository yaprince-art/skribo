"""Conversion d'une image en croquis Whiteboard (Canny + inversion)."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def convert_to_sketch(image_input):
    """Convertit une image (chemin ou image PIL) en croquis noir et blanc.

    Retourne une image PIL en mode « L » : fond blanc, traits noirs.
    """
    if isinstance(image_input, (str, Path)):
        image = cv2.imread(str(image_input))

        if image is None:
            raise ValueError(f"Impossible de charger l'image : {image_input}")

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        # On force le RGB : un PNG peut arriver en RGBA ou en niveaux de gris.
        rgb = np.array(image_input.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)

    return Image.fromarray(cv2.bitwise_not(edges))
