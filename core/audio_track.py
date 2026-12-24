"""Outils audio : durée, forme d'onde, silences, découpage.

Skribo ne synthétise plus de voix : le créateur importe la sienne, puis la
découpe. Tout est **non destructif** : on garde le fichier d'origine et on
mémorise des bornes (début / fin), les segments sont extraits à la volée.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


SAMPLE_RATE = 8000
DEFAULT_NOISE_DB = -35.0
DEFAULT_MIN_SILENCE = 0.35
WAVE_COLOR = (120, 88, 245)
CUT_COLOR = (230, 60, 60)


def _ffmpeg():
    from imageio_ffmpeg import get_ffmpeg_exe

    return get_ffmpeg_exe()


def audio_duration(path):
    """Durée d'un fichier audio, en secondes."""
    from moviepy import AudioFileClip

    with AudioFileClip(str(path)) as clip:
        return float(clip.duration)


def waveform(path, columns=400):
    """Enveloppe 0..1 du fichier, en `columns` valeurs."""
    result = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"
        ],
        capture_output=True
    )

    if result.returncode != 0:
        raise ValueError(
            "Lecture audio impossible : "
            + result.stderr.decode("utf-8", "replace")[-200:]
        )

    samples = np.frombuffer(result.stdout, dtype=np.int16).astype(np.float32)

    if samples.size == 0:
        return [0.0] * columns

    chunks = np.array_split(samples, columns)
    peaks = np.array([
        float(np.abs(chunk).max()) if chunk.size else 0.0
        for chunk in chunks
    ])

    maximum = peaks.max() or 1.0

    return (peaks / maximum).round(3).tolist()


def detect_silences(path, noise_db=DEFAULT_NOISE_DB, min_duration=DEFAULT_MIN_SILENCE):
    """Liste des silences (début, fin) trouvés par ffmpeg."""
    result = subprocess.run(
        [
            _ffmpeg(), "-hide_banner", "-i", str(path),
            "-af", f"silencedetect=noise={noise_db}dB:d={min_duration}",
            "-f", "null", "-"
        ],
        capture_output=True,
        text=True,
        errors="replace"
    )

    starts = re.findall(r"silence_start:\s*(-?[0-9.]+)", result.stderr)
    ends = re.findall(r"silence_end:\s*([0-9.]+)", result.stderr)

    silences = []

    for index, start_text in enumerate(starts):
        start = max(0.0, float(start_text))
        end = float(ends[index]) if index < len(ends) else None

        if end is not None and end > start:
            silences.append((start, end))

    return silences


def silence_cuts(path, noise_db=DEFAULT_NOISE_DB, min_duration=DEFAULT_MIN_SILENCE):
    """Points de coupe suggérés : le milieu de chaque silence."""
    return sorted({
        round((start + end) / 2, 2)
        for start, end in detect_silences(path, noise_db, min_duration)
    })


def extract_clip(source, start, end, destination):
    """Écrit l'extrait [start, end] dans `destination` (WAV)."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    length = max(0.05, float(end) - float(start))

    result = subprocess.run(
        [
            _ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{max(0.0, float(start)):.3f}",
            "-t", f"{length:.3f}",
            "-i", str(source),
            "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "1",
            str(destination)
        ],
        capture_output=True,
        text=True,
        errors="replace"
    )

    if result.returncode != 0 or not destination.exists():
        raise ValueError(result.stderr[-300:] or "Découpage impossible.")

    return destination


def waveform_image(peaks, width=900, height=110, cuts=None, duration=1.0, highlight=None):
    """Dessine la forme d'onde et les points de coupe (image PIL).

    `highlight` = (début, fin) en secondes : la portion d'une scène est
    mise en couleur, le reste est estompé.
    """
    image = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(image)

    count = max(1, len(peaks))
    middle = height // 2
    dim = (196, 196, 210)

    for index, value in enumerate(peaks):
        bar = int(value * (height - 8) / 2)
        x = int(index * width / count)

        color = WAVE_COLOR

        if highlight is not None and duration > 0:
            moment = (index + 0.5) / count * duration

            if not (highlight[0] <= moment <= highlight[1]):
                color = dim

        if bar > 0:
            draw.line(
                [(x, middle - bar), (x, middle + bar)],
                fill=color,
                width=max(1, width // count)
            )

    if cuts and duration > 0:
        for cut in cuts:
            x = int(min(max(cut / duration, 0.0), 1.0) * width)
            draw.line([(x, 0), (x, height)], fill=CUT_COLOR, width=2)

    return image
