"""Script scénarisé (import) et sous-titres."""

from core.script_import import parse_script
from core.subtitles import build_cues, cue_at, split_chunks


SAMPLE = """SCRIPT SCENARISE (scène par scène)

SCENE 1
Narration : La justice, ça veut dire quoi exactement ? Ce n'est pas juste punir les méchants.

SCENE 2
Narration : La justice, c'est voir les choses telles qu'elles sont vraiment.

SCENE 3
Narration : Voir avec les deux yeux.
"""


def test_parse_script_retire_entete_et_prefixe():
    blocs = parse_script(SAMPLE)

    assert len(blocs) == 3
    assert blocs[0].startswith("La justice")
    assert "Narration" not in blocs[0]
    assert blocs[2] == "Voir avec les deux yeux."


def test_parse_script_casse_et_accents():
    blocs = parse_script("scene 1\nalpha\n\nSCÈNE 2\nNarration : beta")

    assert blocs == ["alpha", "beta"]


def test_parse_script_sans_entete_paragraphes():
    assert parse_script("Premier paragraphe.\n\nDeuxième paragraphe.") == [
        "Premier paragraphe.", "Deuxième paragraphe."
    ]


def test_parse_script_vide():
    assert parse_script("") == []
    assert parse_script("   ") == []


def test_split_chunks_par_phrase():
    chunks = split_chunks("Une phrase. Une autre phrase ! Et une troisième ?")

    assert chunks == ["Une phrase.", "Une autre phrase !", "Et une troisième ?"]


def test_split_chunks_lignes_courtes():
    chunks = split_chunks("mot " * 60)

    assert chunks
    assert all(len(chunk) <= 80 for chunk in chunks)


def test_build_cues_partage_le_temps():
    cues = build_cues("Un. Deux. Trois.", 3.0)

    assert len(cues) == 3
    assert cues[0][0] == 0.0
    assert abs(cues[-1][1] - 3.0) < 0.01

    for start, end, _ in cues:
        assert end > start


def test_cue_at():
    cues = build_cues("Un. Deux.", 2.0)

    assert cue_at(cues, 0.2) == "Un."
    assert cue_at(cues, 1.5) == "Deux."
    assert cue_at(cues, 5.0) is None


def test_texte_vide_sans_cue():
    assert build_cues("", 2.0) == []
    assert build_cues("Bonjour.", 0) == []
