# Déployer SKRIBO

Trois cibles, du plus simple au plus durable. Le code est le même ; seule
la variable `SKRIBO_DATA_DIR` change le comportement du stockage.

| Cible | Coût | Données | Pour quoi |
|---|---|---|---|
| Streamlit Community Cloud | gratuit | **éphémères** | faire tester rapidement |
| Render (Docker + disque) | ~7 $/mois | **persistantes** | bêta privée |
| VPS (Docker Compose) | 4-8 €/mois | persistantes | production |

---

## 0. Avant de déployer

```powershell
.venv\Scripts\python.exe -m pytest -m "not slow" -q
```

Tant que ce n'est pas vert, on ne déploie pas.

---

## 1. Streamlit Community Cloud — 10 minutes, gratuit

**Limite à connaître** : le disque est éphémère. Un redémarrage ou un
redéploiement efface les projets des testeurs. Acceptable pour une
première salve de retours, pas pour une bêta sérieuse.

1. Pousser le dépôt sur GitHub (déjà fait : `yaprince-art/skribo`).
2. Aller sur <https://share.streamlit.io> → **New app**.
3. Repository : `yaprince-art/skribo` · Branch : `feature/studio-alpha-0.2`
   (ou `main` après fusion) · Main file : `app.py`.
4. **Advanced settings** → Python **3.14**.
5. Deploy.

L'application est en ligne sur `https://<nom>.streamlit.app`.

**Ne pas définir** `SKRIBO_DATA_DIR` : le stockage reste dans le dossier
de l'app (éphémère, mais fonctionnel).

---

## 2. Render — bêta privée, données conservées

1. Créer un compte sur <https://render.com> (le dépôt GitHub suffit).
2. **New → Web Service** → sélectionner le dépôt.
3. Runtime : **Docker** (le `Dockerfile` est à la racine).
4. Instance : **Starter** (7 $/mois). Le plan gratuit s'endort et n'a pas
   de disque.
5. **Environment** :
   | Clé | Valeur |
   |---|---|
   | `SKRIBO_DATA_DIR` | `/data` |
6. **Disk** → **Add Disk** :
   - Name : `skribo-data`
   - Mount Path : `/data`
   - Size : 1 GB (suffisant pour des centaines de projets)
7. Health check path : `/_stcore/health`.
8. Deploy.

À chaque `git push`, Render reconstruit l'image et redéploie. Les données
survivent, car elles sont sur le disque monté.

> Le chemin `/data/...` est enregistré dans les JSON des projets. Si tu
> démontes le disque un jour, monte-le **au même endroit**.

---

## 3. VPS — production

Sur un serveur Debian/Ubuntu (Scaleway Paris, Hetzner, OVH) :

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin git
git clone https://github.com/yaprince-art/skribo.git
cd skribo
git checkout feature/studio-alpha-0.2

docker build -t skribo .
docker run -d --name skribo --restart unless-stopped \
  -p 127.0.0.1:8501:8501 \
  -v /srv/skribo-data:/data \
  skribo
```

Reverse proxy + HTTPS :

```nginx
server {
    server_name skribo.example.com;
    client_max_body_size 50M;   # imports d'images et de sons

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 3600;   # un export long ne doit pas couper
    }
}
```

`sudo certbot --nginx -d skribo.example.com` pour le certificat.

---

## 4. Sauvegardes (à faire le jour du déploiement, pas après)

Le dossier `/data` contient **tout ce qui a de la valeur** :

```bash
# archive quotidienne, 14 jours de rétention
tar czf /srv/backup/skribo-$(date +%F).tar.gz -C /srv skribo-data
find /srv/backup -name 'skribo-*.tar.gz' -mtime +14 -delete
```

À mettre en `cron` :

```cron
0 3 * * * /usr/local/bin/skribo-backup.sh
```

Sur Render, le disque peut être exporté depuis le tableau de bord.

---

## 5. Vérifications après déploiement

```bash
curl -f https://<domaine>/_stcore/health     # doit répondre "ok"
```

Puis, dans l'interface :

1. La sidebar affiche **« 💾 Stockage persistant »** si `SKRIBO_DATA_DIR` est défini.
2. Créer une scène, **redémarrer le service**.
3. Recharger : la scène est toujours là → le disque fonctionne.
4. Exporter un petit film → vérifier qu'il se télécharge.

La dernière étape est celle qui compte : un déploiement où l'export échoue
ne sert à rien.

---

## 6. Dépannage

| Symptôme | Cause probable |
|---|---|
| `ImportError` sur `import cv2` | ancienne variante GUI d'OpenCV. Le projet utilise `opencv-python-headless`, qui n'exige pas `libGL`. |
| `xargs: unmatched single quote` au build | `packages.txt` contient autre chose que des noms de paquets (commentaires, accents, apostrophes). Il n'y en a pas ici, volontairement. |
| `ffmpeg not found` | image construite sans `ffmpeg`. Le Dockerfile l'installe ; sinon `apt install ffmpeg`. |
| Les projets disparaissent | `SKRIBO_DATA_DIR` absent, ou disque non monté. |
| `Permission denied` sur `/data` | l'utilisateur du conteneur n'écrit pas sur le volume. |
| Export coupé au bout de 30 s | timeout du proxy : augmenter `proxy_read_timeout`. |
| `Connection closed` pendant un long export | idem, ou instance trop petite (mémoire). |
| La voix off absente du film | vérifier qu'un segment de voix est bien associé aux scènes (onglet Scènes). |

---

## 7. Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `SKRIBO_DATA_DIR` | `.` | Racine des projets, imports, exports |
| `PORT` | `8501` | Port d'écoute (fourni par certains hébergeurs) |
| `STREAMLIT_SERVER_HEADLESS` | `true` | Pas de navigateur dans le conteneur |

Aucune clé secrète n'est nécessaire aujourd'hui. L'authentification et le
paiement ajouteront leurs propres variables.
