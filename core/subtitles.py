"""Sous-titres : découpage du texte en lignes et calcul des horaires.

Pas de reconnaissance vocale : le texte d'une scène est réparti sur la
durée de cette scène au prorata des caractères.
"""

from __future__ import annotations

import re


MAX_CHARS = 80


def _clean(text):
    return " ".join(str(text or "").split())


def split_chunks(text, max_chars=MAX_CHARS):
    """Découpe un texte en lignes de sous-titres (phrase par phrase)."""
    text = _clean(text)

    if not text:
        return []

    sentences = re.split(r"(?<=[.!?…])\s+", text)
    chunks = []

    for sentence in sentences:
        sentence = sentence.strip()

        if not sentence:
            continue

        if len(sentence) <= max_chars:
            chunks.append(sentence)
            continue

        current = ""

        for word in sentence.split():
            candidate = f"{current} {word}".strip()

            if len(candidate) <= max_chars or not current:
                current = candidate
            else:
                chunks.append(current)
                current = word

        if current:
            chunks.append(current)

    return chunks


def build_cues(text, duration, max_chars=MAX_CHARS):
    """Liste (début, fin, texte) en secondes, relatives au début de la scène."""
    chunks = split_chunks(text, max_chars)
    duration = max(0.0, float(duration))

    if not chunks or duration <= 0:
        return []

    total = sum(len(chunk) for chunk in chunks)
    cues = []
    moment = 0.0

    for chunk in chunks:
        share = duration * len(chunk) / total
        cues.append((round(moment, 3), round(moment + share, 3), chunk))
        moment += share

    return cues


def cue_at(cues, moment):
    """Texte du sous-titre actif à cet instant, ou None."""
    for start, end, text in cues:
        if start <= moment < end:
            return text

    return None
