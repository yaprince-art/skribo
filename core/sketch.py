import cv2
import numpy as np
from PIL import Image


def convert_to_sketch(image_input):
	"""
	Convertit une image en dessin Whiteboard.
	Retourne une image PIL en noir et blanc.
	"""
	if isinstance(image_input, str):
		image = cv2.imread(image_input)
	else:
		image = cv2.cvtColor(np.array(image_input), cv2.COLOR_RGB2BGR)

	if image is None:
		raise ValueError("Impossible de charger l'image.")

	gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
	blur = cv2.GaussianBlur(gray, (5, 5), 0)
	edges = cv2.Canny(blur, 50, 150)
	sketch = cv2.bitwise_not(edges)

	return Image.fromarray(sketch)
