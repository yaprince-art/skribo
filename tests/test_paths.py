"""Emplacement des données : comportement local et surcharge SKRIBO_DATA_DIR."""

import os
import subprocess
import sys

from conftest import ROOT


def run(code, env_override=None):
    env = {**os.environ, **(env_override or {})}

    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120
    )


def test_par_defaut_tout_est_relatif():
    result = run(
        "import core.paths as p; print(p.PROJECTS_DIR); print(p.OUTPUT_DIR)",
        {"SKRIBO_DATA_DIR": ""}
    )

    lignes = result.stdout.split()

    assert result.returncode == 0, result.stderr
    assert lignes == ["projects", "output"]


def test_surcharge_par_disque_persistant(tmp_path):
    result = run(
        "import core.paths as p; "
        "print(p.PROJECTS_DIR); print(p.OUTPUT_DIR); print(p.AUDIO_CACHE_DIR)",
        {"SKRIBO_DATA_DIR": str(tmp_path)}
    )

    assert result.returncode == 0, result.stderr
    assert str(tmp_path / "projects") in result.stdout
    assert str(tmp_path / "output") in result.stdout
    assert str(tmp_path / "assets" / "audio") in result.stdout


def test_les_assets_statiques_ne_bougent_pas(tmp_path):
    """Le logo et la main voyagent avec le code, pas sur le disque de données."""
    result = run(
        "import core.paths as p; print(p.STATIC_IMAGES)",
        {"SKRIBO_DATA_DIR": str(tmp_path)}
    )

    assert result.stdout.strip().replace("\\", "/") == "assets/images"


def test_projet_ecrit_sur_le_disque_persistant(tmp_path):
    code = (
        "import sys; sys.path.insert(0, '.')\n"
        "from core.project_store import load_project, save_project\n"
        "save_project('Mon test', [{'id': 1, 'title': 'A', 'duration': 2,\n"
        "    'style': 'Whiteboard', 'image': 'assets/images/Nur.jpeg'}])\n"
        "print(load_project('mon-test')['name'])\n"
    )

    result = run(code, {"SKRIBO_DATA_DIR": str(tmp_path)})

    assert result.returncode == 0, result.stderr
    assert "Mon test" in result.stdout
    assert (tmp_path / "projects" / "mon-test.json").exists()


def test_describe_indique_la_persistance(tmp_path):
    assert "True" in run(
        "import core.paths as p; print(p.describe()['persistant'])",
        {"SKRIBO_DATA_DIR": str(tmp_path)}
    ).stdout

    assert "False" in run(
        "import core.paths as p; print(p.describe()['persistant'])",
        {"SKRIBO_DATA_DIR": ""}
    ).stdout
