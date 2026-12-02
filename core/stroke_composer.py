
import cv2
import numpy as np
from PIL import Image


def extract_strokes(sketch_image):
    """
    Transforme un croquis en liste de contours.
    Les contours sont triés selon leur priorité puis leur longueur.
    """

    img = np.array(sketch_image.convert("L"))

    # Les traits noirs deviennent blancs
    inverted = cv2.bitwise_not(img)

    contours, _ = cv2.findContours(
        inverted,
        cv2.RETR_LIST,
        cv2.CHAIN_APPROX_NONE
    )

    strokes = []

    for i, contour in enumerate(contours):

        length = cv2.arcLength(contour, False)

        # Ignore les très petits contours
        if length < 25:
            continue

        points = contour.reshape(-1, 2).tolist()

        # Priorité automatique
        if length > 600:
            priority = 1
        elif length > 300:
            priority = 2
        elif length > 120:
            priority = 3
        else:
            priority = 4

        strokes.append({
            "id": i,
            "points": points,
            "length": length,
            "priority": priority
        })

    # Tri intelligent : priorité puis longueur
    strokes.sort(
        key=lambda s: (s["priority"], -s["length"])
    )

    return strokes


def visualize_strokes(sketch_image, strokes, limit=50):
    """
    Affiche les contours détectés avec des couleurs différentes
    et un numéro pour chaque contour.
    """

    canvas = np.ones(
        (sketch_image.height, sketch_image.width, 3),
        dtype=np.uint8
    ) * 255

    colors = [
        (255, 0, 0),      # Bleu
        (0, 180, 0),      # Vert
        (0, 0, 255),      # Rouge
        (255, 140, 0),    # Orange
        (180, 0, 255),    # Violet
        (0, 180, 180),    # Cyan
    ]

    font = cv2.FONT_HERSHEY_SIMPLEX

    for index, stroke in enumerate(strokes[:limit]):

        pts = np.array(stroke["points"], dtype=np.int32).reshape(-1, 1, 2)

        color = colors[index % len(colors)]

        cv2.polylines(canvas, [pts], False, color, 2)

        x, y = stroke["points"][0]

        cv2.putText(
            canvas,
            str(index + 1),
            (x, y),
            font,
            0.5,
            color,
            1,
            cv2.LINE_AA
        )

    return Image.fromarray(canvas)