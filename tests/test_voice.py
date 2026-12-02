"""Voix off : cache, erreurs et nettoyage (sans réseau)."""

import sys
from pathlib import Path

import pytest

import core.voice as voice


class FakeTTS:
    """Remplace gTTS : écrit un faux MP3 et compte les appels."""

    calls = []

    def __init__(self, text, lang="fr", slow=False):
        self.text = text
        self.lang = lang
        FakeTTS.calls.append((text, lang))

    def save(self, path):
        Path(path).write_bytes(b"FAUX-MP3")
        return path


@pytest.fixture
def fake_tts(monkeypatch):
    FakeTTS.calls = []
    monkeypatch.setattr("gtts.gTTS", FakeTTS)
    return FakeTTS


def test_texte_vide(workspace):
    assert voice.synthesize("") is None
    assert voice.synthesize("   ") is None


def test_chemin_de_cache_stable(workspace):
    assert voice.audio_path("Bonjour") == voice.audio_path("Bonjour")
    assert voice.audio_path("Bonjour") != voice.audio_path("Salut")
    assert voice.audio_path("Bonjour", "en") != voice.audio_path("Bonjour", "fr")


def test_synthese_et_cache(workspace, fake_tts):
    first = voice.synthesize("Bonjour SKRIBO")
    second = voice.synthesize("Bonjour SKRIBO")

    assert first == second
    assert first.exists()
    assert first.parent.as_posix() == "assets/audio"
    assert len(fake_tts.calls) == 1  # le cache a évité le second appel


def test_force_regenere(workspace, fake_tts):
    voice.synthesize("Bonjour")
    voice.synthesize("Bonjour", force=True)

    assert len(fake_tts.calls) == 2


def test_langue_transmise(workspace, fake_tts):
    voice.synthesize("Hello", lang="en")

    assert fake_tts.calls[0] == ("Hello", "en")


def test_clear_cache(workspace, fake_tts):
    voice.synthesize("Un")
    voice.synthesize("Deux")

    assert len(list(Path("assets/audio").glob("*.mp3"))) == 2

    assert voice.clear_cache() == 2
    assert list(Path("assets/audio").glob("*.mp3")) == []


def test_clear_cache_epargne_les_imports(workspace, fake_tts):
    """Les voix importées ne doivent jamais être supprimées par le cache."""
    imported = Path("assets/audio/imports/voix.mp3")
    imported.write_bytes(b"IMPORTEE")
    voice.synthesize("Un")

    voice.clear_cache()

    assert imported.exists()


def test_gtts_absent(workspace, monkeypatch):
    monkeypatch.setitem(sys.modules, "gtts", None)

    with pytest.raises(voice.VoiceError):
        voice.synthesize("Bonjour")
