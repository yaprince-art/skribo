"""Transitions animées entre deux scènes : Zoom et Glissement.

Coupure et Fondu restent gérés dans video_builder.py (inchangés).
Les deux nouvelles transitions durent 0,5 s et s'appliquent aux premières
images de la scène suivante, par-dessus la dernière image de la précédente.
"""

from __future__ import annotations

from PIL import Image


TRANSITION_SECONDS = 0.5
ZOOM_START = 0.86


def transition_frame_count(fps):
    """Nombre d'images de la transition (0,5 s), au moins 2."""
    return max(2, int(round(float(fps) * TRANSITION_SECONDS)))


def _lissage(progress):
    """Courbe douce (ease in-out) sur 0..1."""
    progress = min(max(float(progress), 0.0), 1.0)
    return progress * progress * (3.0 - 2.0 * progress)


def slide_frame(previous, current, progress):
    """La scène suivante glisse depuis la droite, par-dessus la précédente."""
    progress = min(max(float(progress), 0.0), 1.0)

    largeur, hauteur = current.size
    x = int(round(largeur * (1.0 - progress)))

    frame = previous.copy().convert("RGB")

    if x < largeur:
        morceau = current.crop((0, 0, largeur - x, hauteur))
        frame.paste(morceau, (x, 0))

    return frame


def zoom_frame(previous, current, progress):
    """Zoom avant doux sur la scène suivante : elle grossit jusqu'à remplir."""
    progress = min(max(float(progress), 0.0), 1.0)
    eased = _lissage(progress)

    largeur, hauteur = current.size
    echelle = ZOOM_START + (1.0 - ZOOM_START) * eased

    nouvelle_largeur = max(2, int(round(largeur * echelle)))
    nouvelle_hauteur = max(2, int(round(hauteur * echelle)))

    reduction = current.convert("RGB").resize(
        (nouvelle_largeur, nouvelle_hauteur), Image.LANCZOS
    )

    fond = previous.copy().convert("RGB")
    fond.paste(
        reduction,
        ((largeur - nouvelle_largeur) // 2, (hauteur - nouvelle_hauteur) // 2)
    )

    # le zoom est accompagné d'un fondu doux
    return Image.blend(previous.convert("RGB"), fond, eased)
