"""Lecture d'un script scénarisé collé par le créateur.

Format attendu (souple) :

    SCRIPT SCENARISE (scène par scène)

    SCENE 1
    Narration : La justice, ça veut dire quoi exactement ? ...

    SCENE 2
    Narration : ...

Le titre d'en-tête est ignoré. Chaque bloc « SCENE n » fournit le texte
d'une scène. Sans en-têtes SCENE, on retombe sur : un paragraphe = une scène.
"""

from __future__ import annotations

import re


_SCENE_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:sc[eè]ne|scene)\s*(\d+)\b[^\n]*$",
    re.IGNORECASE
)

_NARRATION_RE = re.compile(
    r"^\s*(?:narration|texte|voix(?:\s*off)?)\s*[:\-–—]\s*(.*)$",
    re.IGNORECASE
)


def _clean(text):
    return " ".join(str(text or "").split())


def parse_script(text):
    """Retourne la liste des textes de narration, un par scène (ordre du texte)."""
    if not text or not str(text).strip():
        return []

    lines = str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n")

    blocks = []
    current = None

    for line in lines:
        if _SCENE_RE.match(line):
            current = []
            blocks.append(current)
        elif current is not None:
            current.append(line)

    if not blocks:
        # Repli : un paragraphe (séparé par une ligne vide) = une scène.
        return [
            _clean(paragraph)
            for paragraph in re.split(r"\n\s*\n", str(text).strip())
            if _clean(paragraph)
        ]

    result = []

    for block_lines in blocks:
        texts = []
        started = False

        for line in block_lines:
            match = _NARRATION_RE.match(line)

            if match and not started:
                started = True
                texts.append(match.group(1))
            elif started:
                texts.append(line)

        if not started:
            texts = block_lines

        result.append(_clean(" ".join(texts)))

    return result
