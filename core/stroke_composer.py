
import cv2
import numpy as np


def extract_strokes(sketch_image):
    """
    Transforme un croquis en liste de contours.
    Les contours sont triés du plus long au plus court.
    """

    img = np.array(sketch_image.convert("L"))

    inverted = cv2.bitwise_not(img)

    contours, _ = cv2.findContours(
        inverted,
        cv2.RETR_LIST,
        cv2.CHAIN_APPROX_NONE
    )

    strokes = []

    for i, contour in enumerate(contours):

        length = cv2.arcLength(contour, False)

        if length < 25:
            continue

        points = contour.reshape(-1, 2).tolist()

        strokes.append({
            "id": i,
            "points": points,
            "length": length,
            "priority": 1
        })

    strokes.sort(key=lambda s: s["length"], reverse=True)

    return strokes