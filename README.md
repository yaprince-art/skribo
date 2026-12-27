# SKRIBO

Transformer une image — ou une simple idée — en vidéo d'animation
« whiteboard » : le dessin prend vie trait par trait, guidé par une main,
scène par scène.

> Un trait. Une scène. Une histoire.

## Ce que fait SKRIBO

- Convertit une image en croquis, détecte les traits et les trie par priorité.
- Anime le tracé avec une main synchronisée, dans 3 styles visuels :
  **Whiteboard** (trait aux contours), **SpeedPaint** (l'image se peint par
  touches réparties un peu partout) et **Colorisation** (noir & blanc, puis la
  main fait apparaître la couleur).
- Compose un storyboard (scènes, durées, réglages).
- **Format vidéo au choix** dans l'onglet Scènes : paysage 16:9 ou portrait 9:16
  (enregistré avec le projet).
- **Adaptation des images au 9:16** (1080×1920) : `Remplir` (l'image couvre le
  cadre, recadrée au centre), `Flou` (fond flouté/assombri, intensité 0–80) ou
  `Blanc`. Réglage global dans le Réalisateur, surcharge par scène dans Scènes.
- **Main illustrée au crayon** (3 teintes de peau : claire, moyenne, foncée) pour
  SpeedPaint et Colorisation, main photo + marqueur pour Whiteboard. Taille
  **Auto** selon le style (Grande en Whiteboard, Moyenne en SpeedPaint, Aucune =
  crayon seul en Colorisation), réglable dans le Réalisateur et surchargeable
  par scène ; la pointe est ancrée sur le tracé.
- **Texte de narration par scène** : découpe automatique de la voix selon le script,
  et **sous-titres incrustés** en option.
- Exporte un film **MP4** avec transitions, vitesse et **voix off importée**.
  4 transitions au choix (réglage global en haut de Scènes) : **Coupure**,
  **Fondu**, **Zoom** (zoom avant doux, 0,5 s) et **Glissement** (la scène
  suivante glisse depuis la droite, 0,5 s).
- **Découpe la voix off** : un seul fichier importé, des points de coupe
  (à la main ou aux silences), un segment par scène.
- Génère des visuels si l'on n'a pas d'image à importer.
- Enregistre les projets : rien ne se perd au rechargement.

## Les trois onglets

| Onglet | À quoi ça sert |
|---|---|
| 🎨 **Labo** | Importer une image, générer un visuel, importer la voix off, créer une scène |
| 🎬 **Scènes** | Le storyboard : cartes, édition, découpage de la voix, « Ajuster la durée à la voix » |
| 🎥 **Réalisateur** | Lire le film complet avec son et l'exporter en MP4 |

## Installation

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Lancer l'application

```powershell
.venv\Scripts\python.exe -m streamlit run app.py
```

Puis ouvrir <http://localhost:8501>.

**À lancer depuis la racine du projet** : les images, les projets et les
exports sont référencés par des chemins relatifs.

**Après une mise à jour du code** : fermer la fenêtre du serveur (Ctrl+C) et
relancer. Un simple F5 dans le navigateur relance l'app mais les modules
Python déjà importés restent l'ancienne version en mémoire.

## Tester

```powershell
# Suite rapide (~25 s) : unitaires, projets, interface, non-régression
.venv\Scripts\python.exe -m pytest -m "not slow" -q

# Suite complète, encodage vidéo compris (~35 s)
.venv\Scripts\python.exe -m pytest -q

# Cibler un domaine
.venv\Scripts\python.exe -m pytest tests\test_ui.py -q
```

Les tests d'export portent le marqueur `slow` ; ceux qui exigent Internet
porteraient `network`. La CI (`.github/workflows/tests.yml`) exécute les
deux suites à chaque push.

## Déployer

Voir [deploy.md](deploy.md) : Streamlit Community Cloud (gratuit, données
éphémères), Render (disque persistant, ~7 $/mois) ou VPS.

Le code est identique dans les trois cas : seule la variable
`SKRIBO_DATA_DIR` change l'emplacement des données.

```powershell
# mode production local : données hors du dossier du code
$env:SKRIBO_DATA_DIR="D:\skribo-data"
.venv\Scripts\python.exe -m streamlit run app.py
```

Une image Docker est fournie (`Dockerfile`, écoute sur `$PORT`, health
check sur `/_stcore/health`).

## Organisation

```
app.py                 Studio : les 3 onglets (Labo, Scènes, Réalisateur)
video_builder.py       Rendu MP4 (transitions, vitesse, audio, sous-titres)
core/
  sketch.py            Image -> croquis (Canny)
  stroke_composer.py   Détection et tri des traits
  render.py            Peinture incrémentale (style Whiteboard)
  speedpaint.py        Styles SpeedPaint et Colorisation (touches peintes)
  hand.py              Main animée, synchronisée avec l'encre
  audio_track.py       Durée, forme d'onde, silences, découpage audio
  project_store.py     Projets JSON, images et sons importés
  generator.py         Génération de visuels (texte + pictogrammes)
  text.py              Texte incrusté (sous-titres)
  script_import.py     Lecture d'un script scénarisé (SCENE n / Narration : ...)
  subtitles.py         Découpage en lignes et horaires des sous-titres
  scenes.py            Storyboard par défaut
tests/                 Suite pytest
docs/                  Vision, architecture, devlog
```

## Données locales

Tous ces dossiers peuvent être déplacés d'un bloc grâce à `SKRIBO_DATA_DIR`
(voir [deploy.md](deploy.md)).

| Dossier | Contenu | Versionné |
|---|---|---|
| `projects/` | Projets JSON | non |
| `assets/uploads/` | Images importées | non |
| `assets/generated/` | Visuels générés | non |
| `assets/audio/` | Voix off importées | non |
| `output/` | Films MP4 exportés | non |

## Prérequis

- Python 3.14
- FFmpeg (fourni par `imageio-ffmpeg`)

## Limites connues

- La première génération d'un film prend quelques secondes (encodage).
- La voix off est **importée** : Skribo ne synthétise plus de voix.
- La génération d'images est vectorielle (texte + pictogrammes), pas d'IA.
