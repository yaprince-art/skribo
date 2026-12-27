"""Adaptation des images de scène au cadre 9:16 (1080×1920 par défaut).

Trois modes :
* remplir : l'image couvre tout le cadre (cover + recadrage au centre) ;
* flou    : l'image entière, sur un fond flou et assombri ;
* blanc   : l'image entière, centrée sur un fond blanc uni.

L'image d'origine n'est jamais modifiée : tout se fait en mémoire.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps


ADAPTATION_MODES = ("remplir", "flou", "blanc")
DEFAULT_ADAPTATION = "remplir"
DEFAULT_BLUR = 40
MIN_BLUR = 0
MAX_BLUR = 80
BLUR_DARKEN = 0.7  # le fond flou garde 70 % de sa luminosité


def _charger(image):
    if isinstance(image, (str, Path)):
        with Image.open(image) as source:
            return source.convert("RGB")

    return image.convert("RGB")


def _contenir(image, largeur, hauteur):
    """Redimensionne l'image pour qu'elle tienne entière dans le cadre."""
    ratio = min(largeur / image.width, hauteur / image.height)

    taille = (
        max(1, round(image.width * ratio)),
        max(1, round(image.height * ratio))
    )

    return image.resize(taille, Image.LANCZOS)


def adapter_format(image_path, largeur=1080, hauteur=1920, mode="remplir",
                   intensite_flou=DEFAULT_BLUR):
    """Adapte une image au cadre largeur × hauteur. Retourne une image PIL RGB.

    `image_path` : chemin d'une image (ou image PIL).
    `mode` : "remplir" | "flou" | "blanc".
    `intensite_flou` : rayon du GaussianBlur (0–80) pour le mode « flou ».
    """
    image = _charger(image_path)

    largeur = max(1, int(largeur))
    hauteur = max(1, int(hauteur))

    mode = str(mode or "").strip().lower()

    if mode not in ADAPTATION_MODES:
        mode = DEFAULT_ADAPTATION

    if mode == "remplir":
        # Couvre tout le cadre puis recadre au centre : aucune barre.
        return ImageOps.fit(
            image,
            (largeur, hauteur),
            Image.LANCZOS,
            centering=(0.5, 0.5)
        )

    nette = _contenir(image, largeur, hauteur)
    position = ((largeur - nette.width) // 2, (hauteur - nette.height) // 2)

    if mode == "blanc":
        fond = Image.new("RGB", (largeur, hauteur), (255, 255, 255))
    else:
        fond = ImageOps.fit(
            image,
            (largeur, hauteur),
            Image.LANCZOS,
            centering=(0.5, 0.5)
        )

        try:
            rayon = int(round(float(intensite_flou)))
        except (TypeError, ValueError):
            rayon = DEFAULT_BLUR

        rayon = min(max(rayon, MIN_BLUR), MAX_BLUR)

        if rayon > 0:
            fond = fond.filter(ImageFilter.GaussianBlur(radius=rayon))

        fond = ImageEnhance.Brightness(fond).enhance(BLUR_DARKEN)

    fond.paste(nette, position)

    return fond
