
import cv2
import numpy as np
from PIL import Image


def convert_to_sketch(image):
    """
    Convertit une image en croquis Whiteboard.
    Retourne une image PIL.
    """

    # PIL -> OpenCV
    img = np.array(image.convert("RGB"))
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    # Niveaux de gris
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Flou
    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    # Détection des contours
    edges = cv2.Canny(blur, 50, 150)

    # Fond blanc + traits noirs
    sketch = cv2.bitwise_not(edges)

    # Retour en PIL
    return Image.fromarray(sketch)