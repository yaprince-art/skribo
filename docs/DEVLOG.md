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

# DEVLOG — P2 : Fluide

## Date

1er décembre 2026

## Le constat

L'aperçu recalculait 101 images de 1536x2752 pixels pour chaque scène : 8,33 s de calcul pour une scène de 2 s, soit 4x trop lent. Chaque image reconstruisait en plus tous les tableaux numpy des 56 334 points.

## Réalisé

* core/render.py : peinture incrémentale (StrokePainter). Les traits déjà terminés sont conservés dans un canvas de base ; chaque image n'ajoute que les nouveaux segments. Les tableaux numpy ne sont plus reconstruits à chaque image.
* core/playback.py : les images d'une scène sont calculées une fois, encodées en PNG et gardées en cache (empreinte = chemin + date + taille de l'image).
* core/director_preview.py : lecture depuis le cache, spinner de préparation, et respect strict de la durée (le retard éventuel n'est jamais cumulé).
* Résolution d'aperçu ramenée à 960 px max au lieu de la résolution source.
* Main redimensionnée proportionnellement au cadre (elle paraissait énorme sur une petite image).
* pages/02_Live_Draw.py : utilise le même moteur incrémental.
* Export : écriture des images temporaires en PNG compress_level=1.

## Mesures

* Aperçu, 1re lecture d'une scène de 2 s : **8,33 s -> 1,36 s** (82 -> 28 ms par image).
* Relecture de la même scène : **0,5 ms** (cache).
* Mémoire du cache : 2,2 Mo pour 48 images.
* Export du film de 3 scènes (7 s) : **20,83 s -> 15,65 s**.

## Effet secondaire bénéfique

L'ancien rendu faisait apparaître les traits entier d'un coup. Les traits se dessinent désormais progressivement, dans le même ordre que la pointe de la main : l'encre et le stylo sont enfin synchronisés.

## Prochaine étape

P3 — Persistance : sauvegarde/chargement du projet et upload d'images.

# DEVLOG — P3 : Persistant

## Date

1er décembre 2026

## Le constat

Le projet vivait uniquement en mémoire : un refresh du navigateur effaçait tout. Et pour choisir une image, il fallait saisir à la main un chemin disque.

## Réalisé

* core/project_store.py : projets enregistrés en JSON dans projects/, écriture atomique (fichier temporaire puis remplacement), validation des scènes (identifiants uniques, durées bornées, styles connus).
* Rechargement automatique du dernier projet ouvert au démarrage.
* Barre latérale « Projet » : enregistrer, enregistrer sous, ouvrir, supprimer (double confirmation), nouveau projet.
* Sauvegarde automatique à chaque modification : ajout, édition, suppression, réorganisation.
* Import d'images : copie dans ssets/uploads/, dédoublonnage par empreinte SHA-1, sélecteur d'image dans les formulaires (fini la saisie de chemin).
* Création d'une scène en un clic depuis une image importée.
* Bug corrigé : la suppression d'un projet levait StreamlitWidgetAlreadyInstantiatedError (clé de widget modifiée après instanciation). Remplacée par une confirmation en deux clics sur un état hors widget.

## Vérifications

* Ajout d'une scène -> projects/mon-film.json mis à jour.
* Nouvelle session -> 4 scènes rechargées, la scène ajoutée est présente.
* Réorganisation, édition, suppression -> le JSON suit.
* « Enregistrer sous » crée un second projet ; la session suivante rouvre le bon.
* Import d'une même image deux fois -> un seul fichier.
* Export MP4 toujours fonctionnel après modifications.

## Prochaine étape

P4 — Fini : transitions, titres, vitesse, voix off et dette technique.


# DEVLOG — P4 : Fini

## Date

2 décembre 2026

## Réalisé

* Styles réels : Whiteboard, Whiteboard Couleur, Story et Mixte changent l'encre et le fond du rendu (core/render.py). Le sélecteur de style n'est plus décoratif.
* Titres incrustés : core/text.py, bandeau translucide, retour à la ligne automatique, police proportionnelle à la hauteur de l'image.
* Transitions : coupure ou fondu de 0,3 s vers la couleur de fond du style, entre les scènes, à l'export.
* Vitesse : 0,5x à 2x dans l'aperçu, 1x à 2x à l'export. Le retard n'est jamais cumulé.
* Voix off : core/voice.py (gTTS, cache par empreinte du texte). Une scène trop courte pour sa narration est rallongée à l'export, et l'ajustement est affiché à l'utilisateur.
* Projet : champ transition enregistré (schéma v2) ; les scènes portent caption et narration.
* Dette : image_processing.py supprimé (doublon identique de core/sketch.py), convert_to_sketch durci pour les PNG en RGBA, page Timeline branchée sur le vrai projet enregistré.

## Vérifications

* Les 4 écrans se lancent sans exception.
* Scène avec titre et narration : enregistrée puis rechargée (schéma v2).
* Aperçu en 2x : lecture accélérée, mesures cohérentes.
* Export fondu + voix off : 275 images, 11,47 s, piste audio AAC confirmée par ffmpeg.
* Narration de 4,22 s dans une scène de 2 s : scène rallongée à 4,47 s, message affiché.
* Vitesse 2x + voix off : refusé avec un message explicite.
* Titres vérifiés sur des images extraites du MP4 ; fondu vérifié de la même façon.

## Bilan du plan

* P1 — Productible : thème réparé, export MP4.
* P2 — Fluide : aperçu 6x plus rapide, encre et main synchronisées.
* P3 — Persistant : projets en JSON, images importées.
* P4 — Fini : styles, titres, transitions, vitesse, voix off.

## Suite possible

* Transitions personnalisées (balayage, fondu enchaîné entre deux scènes).
* Voix off avec choix de langue et de vitesse de parole.
* Tests automatisés et intégration continue.


# DEVLOG — Générateur de visuels et voix off importée

## Date

2 décembre 2026

## Le constat

Deux manques : un créateur sans image n'avait rien à importer, et une voix off produite ailleurs (ElevenLabs, enregistrement humain) ne pouvait pas entrer dans Skribo.

## Réalisé

* core/generator.py : génération de visuels sans fichier de départ. Texte, 13 pictogrammes dessinés au trait, 3 formats (16:9, carré, 9:16), 5 couleurs, 2 fonds. Le PNG est écrit dans assets/generated/ et devient une scène en un clic.
* Voix off importée : champ audio dans la scène (schéma v3), core.project_store.store_audio() avec dédoublonnage par empreinte, formats mp3, wav, m4a, ogg, aac, flac, opus.
* Priorité audio à l'export : le fichier importé passe avant la synthèse gTTS ; à défaut la narration est synthétisée.
* Interface : nouvel expander « Générer une image » (aperçu temps réel), uploader audio dans les formulaires d'ajout et d'édition, suppression possible d'une voix off.
* Les visuels générés passent par le moteur whiteboard : 52 traits détectés sur un visuel titre + flèche, rendu au contour.

## Vérifications

* Import audio : dédoublonné, format refusé proprement, chemin stocké en assets/audio/imports/.
* Export avec voix importée : scène rallongée de 1,5 s à 3,28 s pour un clip de 3,03 s, piste AAC présente.
* Audio introuvable : message explicite, pas de plantage.
* Génération : scène créée avec assets/generated/une-idee-*.png, fichier présent.
* Persistance : champ audio relu depuis le JSON (schéma v3).
* Les 4 écrans sans exception ; 2 uploaders présents (image et audio).


# DEVLOG — Suite de tests permanente

## Date

2 décembre 2026

## Le constat

Toutes les vérifications des étapes précédentes étaient des scripts jetables. Aucune régression ne pouvait être détectée automatiquement.

## Réalisé

* Dossier tests/ (9 fichiers, 138 tests) exécutable en une commande.
* conftest.py : chaque test travaille dans un dossier temporaire isolé (assets copiés, projets et exports jetables). Les données réelles ne sont jamais touchées.
* Étage unitaire : croquis, traits, peinture incrémentale, styles, texte, générateur, projets, voix.
* Étage interface : les 4 écrans et les parcours complets (ajout, édition, suppression en deux clics, réorganisation, enregistrer sous, ouvrir, supprimer, générateur).
* Étage export (marqueur slow) : MP4, pistes audio, vitesse, ajustement des durées.
* Étage non-régression : un test par bug déjà rencontré (thème, widget Streamlit, encodage UTF-8, API dépréciée, trait partiel, cache d'aperçu).
* pytest.ini (marqueurs slow et network), requirements-dev.txt, workflow GitHub Actions en deux jobs.
* README réécrit : installation, lancement, tests, organisation, limites connues.
* Correction trouvée par les tests : à progression 0, le moteur dessinait un point isolé (max(2, ...) sur un trait non commencé). L'animation démarre maintenant sur une image vide.

## Vérifications

* 138 tests passent en 35 s (134 rapides en 25 s, 4 exports en 8 s).
* Contrôle par casse volontaire : thème modifié -> le test de non-régression échoue ; restauré -> tout repasse au vert.

## Limites

* Les tests ne jugent pas la qualité visuelle ni le rendu réel dans un navigateur.
* Aucun test réseau par défaut : gTTS est simulé.

## Anomalie constatée

* docs/ROADMAP.md est un dossier vide, pas un fichier. À vérifier de ton côté.


# DEVLOG — Socle de déploiement

## Date

10 décembre 2026

## Le constat

Le code fonctionnait, mais les projets vivaient dans des chemins relatifs : sur un serveur à disque éphémère, tout disparaissait au redémarrage. Aucune image Docker, aucun guide de déploiement.

## Réalisé

* core/paths.py : emplacements centralisés. Les assets statiques (logo, main) restent avec le code ; les données utilisateur suivent SKRIBO_DATA_DIR (disque persistant en production). Sans variable, le comportement local et les tests sont inchangés.
* Branchement de project_store, generator, voice, video_builder et app.py sur ces chemins.
* Sidebar : indique si le stockage est persistant ou non.
* Dockerfile (python:3.14-slim + ffmpeg, utilisateur /data, health check, port via ) et .dockerignore.
* deploy.md : Streamlit Community Cloud, Render avec disque, VPS avec Nginx, sauvegardes, dépannage.
* Nettoyage : audio_generator.py (0 octet, jamais importé) supprimé.
* tests/test_paths.py : 5 tests qui vérifient le comportement relatif et la surcharge par SKRIBO_DATA_DIR.

## Vérifications

* 143 tests passent (dont 5 nouveaux).
* Démarrage réel avec SKRIBO_DATA_DIR : health 200 ok, projet écrit sur le disque cible, .current correct.
* Limite : Docker n'est pas installé sur le poste, l'image n'a donc pas été construite localement. À valider au premier déploiement.

## Note

core/animation.py (GIF, J2) et core/timeline.py (modèle cible) ne sont importés nulle part : vestiges conservés, sans impact.


# DEVLOG — Correctif de déploiement : OpenCV headless

## Date

10 décembre 2026

## Le problème

Premier déploiement sur Streamlit Community Cloud : ImportError à import cv2.
Cause : opencv-python (variante GUI) exige libGL.so.1, absent des conteneurs Linux headless.

## Réalisé

* requirements.txt : opencv-python remplacé par opencv-python-headless (même API, sans dépendance graphique).
* packages.txt : libgl1 et libglib2.0-0 installés par la plateforme, en filet de sécurité.
* Dockerfile : mêmes paquets système ajoutés, pour que l'image reste alignée.
* deploy.md : ligne de dépannage ajoutée.

## Vérifications

* import cv2 fonctionne en headless 5.1.0.
* 143 tests passent avec cette variante, y compris les exports MP4 (Canny, contours, polylines).


# DEVLOG — Correctif : packages.txt invalide

## Date

10 décembre 2026

## Le problème

Le rebuild a échoué avec « xargs: unmatched single quote », puis une série de
« Unable to locate package Paquets / système / n'ont ». Streamlit passe chaque
mot de packages.txt à apt-get : les commentaires français (apostrophes, accents)
ont été traités comme des noms de paquets.

## Réalisé

* packages.txt supprimé : opencv-python-headless n'a besoin d'aucun paquet système.
* requirements.txt : commentaire en ASCII, sans apostrophe ni accent.
* deploy.md : ligne de dépannage ajoutée sur ce piège.

## Leçon

packages.txt ne doit contenir que des noms de paquets, une ligne par paquet,
sans commentaire ni caractère spécial.


# DEVLOG — Correctif : la main suit la même horloge que l'encre

## Date

24 décembre 2026

## Le retour des testeurs

« Le dessin apparaît plus rapidement que le tracé ne termine » : l'encre prend de l'avance sur la main.

## La cause

Deux horloges différentes : le peintre avance en progress x nombre de traits,
la main en progress x nombre de points. Un trait de 850 points et un trait de
30 points ne défilent donc pas au même rythme.

## Réalisé

* core/hand.py : get_current_tip utilise désormais l'indice du trait et la
  proportion dans ce trait, exactement comme StrokePainter.
* tests/test_hand.py : 8 tests, dont « la pointe est sur un pixel dessiné ».

## Vérifications

* 147 tests rapides passent (8 nouveaux).


# DEVLOG — Refonte : 3 onglets, film complet, voix découpée

## Date

24 décembre 2026

## Les retours des testeurs

* L'encre prend de l'avance sur la main (corrigé au commit precedent).
* Trop d'accordéons : on se perd pour trouver où créer.
* Le panneau de lecture occupe tout l'écran ; le film généré est tout en bas.
* La voix n'est pas calée sur les visuels : il faut pouvoir découper une seule voix off en segments.

## Réalisé

* Trois onglets : Labo (images, visuels, voix, ajout de scène), Scènes
  (storyboard, édition, découpage de la voix), Réalisateur (lecture du film complet avec son, export).
* Le Réalisateur génère un vrai MP4 et le joue dans st.video : plus de flux d'images,
  le son est inclus, la hauteur est fixe.
* core/audio_track.py : durée, forme d'onde, détection des silences (ffmpeg),
  extraction d'un extrait. Le découpage est non destructif (bornes audio_start / audio_end).
* Voix off du projet : un fichier importé + points de coupe. « Couper aux silences »,
  ajout/suppression manuelle, écoute des segments, « Répartir sur les scènes ».
* Bouton « Ajuster la durée à la voix » par scène.
* La synthèse gTTS est retirée (requirements, code, interface) ; le champ narration disparaît.
* Les pages labo (Stroke Lab, Live Draw, Timeline) sont supprimées, ainsi que
  les modules devenus inutiles (playback, director_preview, live_draw, animation, timeline).
* Schéma de projet v4 : champ voice {audio, cuts} et audio_start / audio_end par scène.

## Vérifications

* 154 tests passent (148 rapides + 6 lents), dont :
  * export avec segment découpé (audio_start=1, audio_end=2 → 1 s + marge),
  * répartition des segments sur les scènes depuis l'interface,
  * « Ajuster la durée à la voix »,
  * test_hand.py : la pointe est sur l'encre.


# DEVLOG — Retours testeurs : import multiple, sélecteur d'images, voix sous les scènes

## Date

24 décembre 2026

## Réalisé

* Labo : import de plusieurs images d'un coup (accept_multiple_files). Chaque image
  déposée crée immédiatement une scène (titre = nom du fichier). Dédoublonnage par
  empreinte via st.session_state.imported_uploads.
* Sélecteur d'images : available_images() ne propose plus que les imports et les
  visuels générés (logo.png, hand.png, Nur.jpeg retirés). Noms lisibles
  (<nom>-<hash>.jpg) via store_upload. Plus de présélection de Nur.jpeg.
* Formulaire « Ajouter une scène » et formulaire d'édition : champ d'import d'image
  directement dans le formulaire.
* Onglet Scènes réorganisé : cartes en haut (avec bouton « Sélectionner »),
  panneau voix en dessous. La forme d'onde met en évidence la portion de la scène
  sélectionnée. Champ « Fin de la voix de cette scène » + « Appliquer cette coupe ».
* Découpage séquentiel automatique : plus de bouton « Répartir ». Le chargement,
  l'ajout, la suppression et la réorganisation des scènes synchronisent les bornes
  (voice.cuts) sur les scènes. Si le nombre de coupes ne correspond plus, on coupe
  ou fusionne le dernier intervalle.
* « Couper aux silences » choisit n-1 coupes parmi les silences, au plus près
  d'un partage égal. « Répartir également » réinitialise le découpage.
* Le bouton « Ajuster la durée à la voix » existe sur chaque carte et dans le panneau.

## Vérifications

* 155 tests passent (149 rapides + 6 lents).
* Sur le vrai projet local (2 scènes, voix 54,9 s, coupe 27,6 s) : au chargement,
  scène 1 -> 0..27,6 s, scène 2 -> 27,6..54,85 s.


# DEVLOG — Nouveau projet vide (plus de scènes de démo)

## Date

24 décembre 2026

## Le retour

Après suppression du projet, « Nouveau projet » réaffiche les 3 scènes de démonstration (Nur.jpeg).

## La cause

Nouveau projet recopiait DEFAULT_SCENES (storyboard de démo) et le démarrage sans projet aussi.

## Réalisé

* Nouveau projet : storyboard vide (0 scène), voix vidée, uploaders vidés.
* Démarrage sans projet enregistré : storyboard vide également.
* Suppression du projet courant : la session repart sur un storyboard vide (au lieu de garder les scènes en mémoire, qui auraient recréé le fichier à la prochaine modification).
* start_blank_project() centralise la remise à zéro (scènes, voix, uploaders, sélection).
* core/scenes.py : SCENES (storyboard de démo) supprimé, il ne reste que STYLES.

## Vérifications

* 158 tests passent (152 rapides + 6 lents), dont 3 nouveaux :
  - démarrage sans projet = 0 scène,
  - Nouveau projet = 0 scène,
  - supprimer le projet courant vide le storyboard.
* Sur l'état local (projet supprimé) : l'app démarre, 0 scène, aucune exception.


# DEVLOG — Script par scène, découpe automatique, sous-titres, retrait des titres

## Date

24 décembre 2026

## Réalisé

* Retrait des champs de scène « title » et « caption » : les cartes affichent « Scène N ».
  Schéma de projet v5 (les anciens champs sont ignorés au chargement).
* Champ « Texte de la narration (script) » par scène (formulaire d'édition et d'ajout).
* Bloc « Importer un script complet » dans l'onglet Scènes : format SCENE n / Narration : ...,
  parseur core/script_import.py (casse et accents tolérés, préfixe Narration optionnel,
  repli un paragraphe = une scène).
* Bouton « Découper la voix selon le script » : parts de caractères, calage de chaque
  borne sur le silence le plus proche (2 s de tolérance). Mesuré sur l'audio « La justice »
  (54,85 s) : bornes proportionnelles à 0,70 s max des silences réels.
* Sous-titres incrustés (case dans le Réalisateur) : core/subtitles.py découpe chaque
  texte en phrases de 80 caractères max, durée répartie au prorata des caractères.
* Sans coupes, le partage de la voix entre les scènes est désormais égal (et non en
  divisant toujours le dernier intervalle).

## Vérifications

* 171 tests passent (164 rapides + 7 lents).
* Nouveaux tests : parseur de script, sous-titres (chunking, cues), import du script
  dans l'interface, découpe selon le script, export avec sous-titres.
* Projet local « Short 2_La justice » (6 scènes) chargé sans exception : champs title
  et caption retirés, champ script ajouté, partage égal par défaut.

# DEVLOG — « Whiteboard Couleur » reprend les couleurs de l'image

## Date

24 décembre 2026

## Le retour

Le style Whiteboard Couleur peint toutes les scènes en violet (perçu bleu), pas aux couleurs des images.

## Réalisé

* core/render.py : sample_stroke_colors() — pour chaque trait, couleur dominante du voisinage (3x3) des points dans l'image source ; le fond clair est ignoré (seuil 215), les couleurs sont quantifiées par 32 avant vote.
* prepare_scene() attache stroke["color"] à chaque trait.
* STYLE_LOOKS["Whiteboard Couleur"] : from_image=True ; painter_for transmet stroke_colors ; StrokePainter.color_for() utilise la couleur du trait en priorité.
* Les autres styles sont inchangés (Whiteboard noir, Story brun, Mixte par priorité).
* 3 tests ajoutés (couleurs par trait, Whiteboard reste noir, bord rouge d'un carré).

## Vérifications

* 174 tests passent (167 rapides + 7 lents).
* Sur l'image de la scène 6 : 253 traits, 239 couleurs distinctes (cheveux bruns, t-shirt jaune, short bleu, chaussures rouges).
* prepare_scene sur une scène 1280x720 : ~0,6 s.

# DEVLOG — Styles SpeedPaint & Colorisation, main agrandie

## Date

24 décembre 2026

## Les retours

Les images se dessinent au trait ; le créateur veut deux styles « peinture » : l'image se construit par touches (SpeedPaint) et l'image noir & blanc se colore sous la main (Colorisation). La main et le stylo sont trop petits.

## Réalisé

* core/speedpaint.py : SpeedPaintPainter — l'image source est peinte par touches elliptiques, en balayage ordonné haut → bas ; la dernière image est exactement la source. ColorisationPainter — noir & blanc pendant les 20 % premiers, puis la couleur apparaît sous la main (mêmes touches).
* Styles : STYLES = Whiteboard, SpeedPaint, Colorisation. Les styles Whiteboard Couleur, Story et Mixte sont retirés (ainsi que la couleur par trait).
* video_builder : _prepare fournit aussi l'image source ; _scene_frames sait piloter les deux nouveaux peintres ; la main suit la touche en cours et disparaît pendant la phase noir & blanc.
* HAND_RATIO : 0,22 → 0,32 (la main et son stylo, même PNG). Épaisseur du trait inchangée (3 px).
* Projets supprimés (demande du créateur) : on repart de zéro.

## Vérifications

* 182 tests passent, dont 9 nouveaux sur les peintres et 2 sur l'export des nouveaux styles.
* Image finale = image source exacte pour SpeedPaint et Colorisation.

# DEVLOG — Format de la vidéo : paysage 16:9 / portrait 9:16

## Date

24 décembre 2026

## Réalisé

* Onglet Scènes : nouveau sélecteur « Format de la vidéo » à côté de la transition et du style global — Paysage 16:9 (1280×720) ou Portrait 9:16 (720×1280).
* Le choix est enregistré dans le projet (champ « format », schéma v6, défaut « 16:9 ») ; les anciens projets prennent 16:9.
* L'export passe la taille correspondante à build_film ; le format fait partie de la signature de génération (avertir si on le change après coup).

## Vérifications

* 187 tests passent, dont format par défaut / portrait persisté / format inconnu, et un export portrait 720×1280 en UI.

# DEVLOG — Balayage mélangé pour SpeedPaint et Colorisation

## Date

24 décembre 2026

## Demande

Le balayage ordonné haut → bas fatigue l'œil ; la main doit aller un peu partout, pour les deux styles.

## Réalisé

* core/speedpaint.py : les touches sont mélangées (random.Random(ORDER_SEED)) au lieu d'être ordonnées ligne par ligne. Ordre reproductible : un même export donne toujours le même rendu.
* La main suit ce nouvel ordre pour SpeedPaint et Colorisation (elle va un peu partout, remonte, change de zone).
* Tests adaptés : touches réparties dès le premier quart, ordre reproductible, main qui ne descend pas toujours.

## Vérifications

* 10 tests speedpaint passent ; rendu mi-parcours contrôlé à l'œil (touches éparpillées sur toute l'image).

# DEVLOG — Nouveau projet : le Labo repart vraiment à vide

## Date

24 décembre 2026

## Le retour

Après « Nouveau projet », les éléments du Labo du projet précédent restaient affichés.

## Cause

Les widgets Streamlit gardent leur état en session : gen_text, gen_picto, les uploaders, le formulaire d'ajout, etc. start_blank_project ne vidait que scenes / voice et deux clés d'uploader ; le reste revenait à l'écran suivant (aperçu du visuel généré, texte, champs remplis).

## Réalisé

* reset_project_widgets() : vide PROJECT_WIDGET_KEYS (Labo générateur, formulaire d'ajout, style global, script importé, édition, nom du film, fps, main, vitesse, sous-titres), purge delete_confirm_* et cut_end_*, remet imported_uploads à vide et incrémente labo_epoch.
* Les file_uploaders (studio_upload, labo_voice_upload, {prefix}_image_file, edit_image_file) utilisent une clé suffixée par labo_epoch : un nouveau widget vide à chaque changement de projet (leur état navigateur résiste à un simple pop).
* reset_project_widgets() est aussi appelé à l'ouverture d'un projet (open_project).

## Vérifications

* 189 tests passent, dont test_nouveau_projet_vide_les_widgets_du_labo (gen_text vide, labo_script vide, gen_picto aucun, global_style Whiteboard, export_name = nouveau projet, uploader sur une clé neuve et vide).

# DEVLOG — Adaptation des images en 9:16 (Remplir / Flou / Blanc)

## Date

27 décembre 2026

## Réalisé

* core/image_fit.py : adapter_format(image_path, largeur=1080, hauteur=1920, mode="remplir", intensite_flou=40) — en mémoire, retourne une image PIL RGB.
  - remplir : ImageOps.fit (cover + recadrage au centre), aucune barre ;
  - flou : image nette « contain » centrée sur un fond cover flouté (GaussianBlur, rayon 0–80, défaut 40) et assombri (luminosité × 0,7) ;
  - blanc : même mise en page sur fond blanc uni.
* Réalisateur (format 9:16 seulement) : sélecteur « Mode d'adaptation 9:16 » (Remplir / Flou / Blanc, défaut Remplir) + curseur « Intensité du flou » 0–80 (défaut 40), visible si le mode global est Flou ou si au moins une scène est forcée Flou.
* Onglet Scènes : sur chaque carte, menu « Adaptation 9:16 » : Hériter du réglage global (défaut) / Remplir / Flou / Blanc.
* Le format 9:16 passe de 720×1280 à 1080×1920.
* build_film(..., adaptation=None, intensite_flou=40) ; _prepare adapte chaque image au cadre du film avant le croquis. Une scène peut forcer son mode via son champ « adaptation ». Sans adaptation (16:9), comportement inchangé. L'image d'origine n'est jamais modifiée.
* Persistance schéma v7 : scène.adaptation ("" = hérite), projet.mode_adaptation, projet.intensite_flou. Anciens projets : héritent (Remplir, flou 40).
* tests/test_image_fit.py (8 tests) + persistance, préparation vidéo et interface.

## Vérifications

* 213 tests passent, dont l'export réel en 1080×1920.

# DEVLOG — Main illustrée au crayon : tailles, teintes de peau, ancrage de la pointe

## Date

27 décembre 2026

## Réalisé

* assets/images : hand_pencil_{claire,moyenne,foncee}.png (mains au crayon, découpées des 3 visuels fournis : fond blanc -> alpha, bords décontaminés) + pencil_seul.png (crayon seul reconstruit depuis la référence moyenne) + hand_pencil.json (fichier, taille, ancre de pointe).
* core/hand.py : tailles aucune / moyenne / grande ; ratios 0,32 (Grande) et 0,22 (Moyenne) ; resolve_hand_size(style, global, scene) -> Grande en Whiteboard, Moyenne en SpeedPaint, Aucune en Colorisation ; load_illustration (redim + ancre), overlay_illustrated_hand, overlay_pencil (avec clipping), pencil_width_for ; hand_size_for accepte la taille.
* video_builder.py : _scene_frames(hand_size=, hand_tone=) -> Whiteboard = photo main + marqueur, SpeedPaint / Colorisation = main illustrée, « aucune » = crayon seul. build_film(..., hand_size="auto", hand_tone="moyenne") résout la taille de chaque scène (surcharge de scène prioritaire).
* app.py : Réalisateur -> sélecteur « Taille de la main » (Selon le style (auto) / Aucune (crayon seul) / Moyenne / Grande) et « Teinte de peau » (Claire / Moyenne / Foncée), visible seulement si une main est affichée ; la case « Main animée » est retirée. Onglet Scènes -> menu « Taille de la main » par scène (Hériter du réglage global / Aucune / Moyenne / Grande).
* Persistance schéma v8 : projet hand_size (« auto ») et hand_tone (« moyenne ») ; scène hand_size ("" = hérite). Anciens projets : valeurs par défaut.

## Vérifications

* 234 tests passent (dont nouveaux : ancres, résolution par style, surcharges, overlays, UI, export réel).

# DEVLOG — Nouveaux logos : clair, sombre (sidebar) et icône

## Date

27 décembre 2026

## Réalisé

* assets/images/logo_clair.png : logo clair détouré (JPEG 1024×576 fourni -> 612×386 RGBA, fond transparent).
* assets/images/logo_sombre.png : logo sombre détouré (-> 771×244 RGBA).
* assets/images/logo_icone.png : icône seule détourée (856×856 RGBA ; le crayon blanc intérieur est conservé) + logo_icone_256.png + logo.ico multi-tailles.
* app.py : page_icon = icône seule (favicon / onglet) ; en-tête d'accueil = logo clair dans une colonne (largeur souple : desktop et mobile) ; sidebar = logo sombre en haut à gauche.
* .streamlit/config.toml : [theme.sidebar] bleu nuit (#15274F), texte clair (#F4F7FF), widgets (#1E3255), accent (#8B7BFF) — la sidebar passe de blanche à bleu nuit pour accueillir le logo sombre.
* tests/test_logos.py : transparence, proportions, icône carrée + .ico.

## Note

* Il n'y a pas encore de page de connexion (comptes reportés) : le logo clair est utilisé sur l'en-tête / accueil clair et servira tel quel pour la future page de connexion.

## Vérifications

* 237 tests passent (234 + 3 tests logos).

# DEVLOG — Deux nouvelles transitions : Zoom et Glissement (0,5 s)

## Date

27 décembre 2026

## Réalisé

* core/transitions.py : zoom_frame (la scène suivante part à 86 % puis grossit jusqu'à 100 %, avec un fondu doux), slide_frame (elle glisse depuis la droite par-dessus la scène précédente), transition_frame_count = arrondi(fps × 0,5 s), au moins 2.
* video_builder.py : TRANSITIONS vaut cut / fade / zoom / slide ; build_film applique Zoom ou Glissement aux premières images de la scène suivante, composées avec la dernière image de la précédente (nombre d'images et durées inchangés). Coupure et Fondu (0,3 s) restent exactement comme avant.
* core/project_store.py : TRANSITIONS accepte zoom et slide.
* app.py : le sélecteur « Transition entre les scènes », en haut de Scènes, propose Coupure / Fondu / Zoom / Glissement (réglage global, pas de surcharge par scène). Aide : Zoom et Glissement durent 0,5 s.
* Tests : tests/test_transitions.py (5), persistance, interface (4 options), export réel en zoom et en slide ; deux tests qui prenaient « zoom » pour une valeur invalide utilisent maintenant « bizarre ».

## Vérifications

* 246 tests passent.
