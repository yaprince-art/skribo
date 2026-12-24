"""Outils audio : durée, forme d'onde, silences, découpe non destructive."""

from pathlib import Path

from core.audio_track import (
    audio_duration,
    detect_silences,
    extract_clip,
    silence_cuts,
    waveform,
    waveform_image,
)

from conftest import make_audio, make_audio_with_silence


def test_duree(workspace):
    path = make_audio(Path("assets/audio/test.mp3"), seconds=1.5)

    assert abs(audio_duration(path) - 1.5) < 0.25


def test_forme_donde(workspace):
    path = make_audio(Path("assets/audio/test.mp3"), seconds=1.0)

    peaks = waveform(path, columns=200)

    assert len(peaks) == 200
    assert all(0.0 <= value <= 1.0 for value in peaks)
    assert max(peaks) > 0.5


def test_detection_des_silences(workspace):
    path = make_audio_with_silence(Path("assets/audio/avec_silence.mp3"))

    silences = detect_silences(path, noise_db=-35.0, min_duration=0.35)

    assert silences, "un silence d'une seconde doit être détecté"
    start, end = silences[0]

    assert abs(start - 1.0) < 0.3
    assert abs(end - 2.0) < 0.3


def test_points_de_coupe_au_milieu_des_silences(workspace):
    path = make_audio_with_silence(Path("assets/audio/avec_silence.mp3"))

    cuts = silence_cuts(path)

    assert any(abs(cut - 1.5) < 0.3 for cut in cuts)


def test_extrait_non_destructif(workspace):
    path = make_audio(Path("assets/audio/source.mp3"), seconds=2.0)
    avant = path.read_bytes()

    clip = extract_clip(path, 0.5, 1.5, Path("temp/extrait.wav"))

    assert clip.exists()
    assert abs(audio_duration(clip) - 1.0) < 0.25
    assert path.read_bytes() == avant  # la source n'est pas modifiée


def test_image_forme_donde(workspace):
    image = waveform_image([0.1, 0.5, 1.0, 0.3], width=300, height=80,
                           cuts=[0.5], duration=1.0)

    assert image.size == (300, 80)
    assert image.mode == "RGB"
