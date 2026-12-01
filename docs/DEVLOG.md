# DEVLOG — SKRIBO

## J0 — Les Fondations

* Installation de Python
* Git
* FFmpeg
* VS Code

## J1 — Le Premier Trait

* Croquis Whiteboard avec OpenCV
* Interface Streamlit

## J2 — Le Crayon Prend Vie

* Architecture `core`
* Animation GIF
* Dépôt GitHub créé
* Première version `v0.3.0`
# DEVLOG — J3.1 : Stroke Intelligence Layer

## Date

23 septembre 2026

## Réalisé

* Création du Laboratoire SKRIBO.
* Détection des contours avec OpenCV.
* Visualisation colorée des contours.
* Numérotation automatique.
* Classement des contours par priorité.
* Mesure du temps d'analyse.

## Résultat

SKRIBO commence à décider dans quel ordre les traits devront être dessinés.

C'est la première brique du futur moteur Whiteboard professionnel.
# J3.2 – Première démonstration vidéo de SKRIBO

## Date

23 septembre 2026

## Événement

Première démonstration enregistrée du moteur Live Draw.

## Fonctionnalités validées

* Dessin progressif interactif.
* Lecture automatique.
* Contrôle de la progression.
* Architecture stable (`core`, `pages`, `docs`).

## Importance

C'est la première version où SKRIBO produit une démonstration montrable à une autre personne.

# DEVLOG — P1 : Productible

## Date

1er décembre 2026

## Réalisé

* Correction du thème : le fichier de thème était rangé dans .streamlit/.streamlit/, un niveau de dossier de trop. Le thème SKRIBO n'était donc jamais chargé.
* ideo_builder.py : rendu d'un storyboard complet en MP4 (H.264, 1280x720, 24 i/s), main animée incluse, fond blanc et cadrage sans déformation.
* Extraction de la main dans core/hand.py : module sans Streamlit, image mise en cache au lieu d'être redécodée à chaque image.
* Studio : bouton « Exporter le film », barre de progression, prévisualisation vidéo et téléchargement du MP4.
* Migration de use_container_width vers width="stretch" (déprécié dans Streamlit 1.64).

## Résultat

SKRIBO produit enfin une vidéo. Le film de démonstration (3 scènes, 7 s) s'exporte en ~21 s et pèse 187 Ko.

## Prochaine étape

P2 — Fluidité : cache de frames et rendu incrémental pour la lecture temps réel.
