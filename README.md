# EMS Textile — ISO 50001 Digital Twin

Application web complète de supervision énergétique et de jumeau numérique (Digital Twin) conforme à la norme **ISO 50001** pour une usine textile.

## Prérequis (Windows)
- **Python 3.10+** installé ([python.org](https://www.python.org/downloads/) — cochez *Add Python to PATH* lors de l'installation).
- *(Optionnel)* **InfluxDB 2** en cours d'exécution sur `http://localhost:8086` (org `textile`, bucket `ems`, token `ems-super-token`). Si InfluxDB n'est pas joignable, l'application bascule automatiquement sur un mode démonstration réaliste.

## Installation et démarrage (PowerShell ou Invite de commandes Windows)

1. Ouvrez un terminal dans le dossier du projet :
   ```powershell
   cd c:\ems-app
   ```

2. Créez et activez un environnement virtuel Python (recommandé) :
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(Si PowerShell bloque l'activation, utilisez `.\.venv\Scripts\activate.bat` dans `cmd` ou exécutez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)*

3. Installez les dépendances :
   ```powershell
   pip install -r requirements.txt
   ```

4. Lancez le serveur FastAPI :
   ```powershell
   uvicorn main:app --reload --port 8000
   ```

5. Ouvrez votre navigateur à l'adresse :
   [http://localhost:8000](http://localhost:8000)

## Comptes de démonstration
| Utilisateur | Mot de passe | Rôle | Droits |
| :--- | :--- | :--- | :--- |
| `admin` | `Admin@2026` | Administrateur | Accès complet (toutes les pages + rapports PDF) |
| `operateur` | `Oper@2026` | Opérateur | Lecture seule (tableaux de bord, schéma, capteurs) |
| `auditeur` | `Audit@2026` | Auditeur | Lecture + génération et téléchargement de rapports PDF |

## Configuration (`.env`)
Les paramètres InfluxDB, le secret JWT et les constantes énergétiques (tarif par défaut `1.10 DH/kWh`, puissance souscrite `450 kW`) sont configurés dans le fichier `.env`.
Les capteurs sont définis dans `sensors_registry.json` et peuvent être édités librement.

---

## Hébergement en ligne (accessible depuis Internet)

Le projet est prêt pour un déploiement cloud grâce aux fichiers `render.yaml`, `Procfile` et `Dockerfile` ainsi qu'à la route `/health`.
*(Note : en ligne sans serveur InfluxDB distant, l'application bascule automatiquement sur le mode démonstration réaliste, sauf si vous renseignez un `INFLUX_URL` public, par exemple InfluxDB Cloud).*

### Option 1 : Déploiement permanent gratuit sur **Render.com** (recommandé)
1. Créez un dépôt GitHub et poussez le dossier `c:\ems-app` :
   ```powershell
   cd c:\ems-app
   git init
   git add .
   git commit -m "Initial EMS Textile ISO 50001"
   git branch -M main
   git remote add origin https://github.com/<votre-compte>/ems-textile.git
   git push -u origin main
   ```
2. Connectez-vous sur [render.com](https://render.com) → **New +** → **Blueprint** (ou **Web Service**), sélectionnez votre dépôt GitHub.
3. Render détecte automatiquement `render.yaml` (`pip install -r requirements.txt` et `uvicorn main:app --host 0.0.0.0 --port $PORT`).
4. Cliquez sur **Apply / Deploy**. Au bout de ~2 minutes, vous obtenez une URL publique HTTPS (ex: `https://ems-textile-digital-twin.onrender.com`).

### Option 2 : **Railway.app** ou **Docker**
- **Railway** : importez le dépôt GitHub sur [railway.app](https://railway.app) ; `Procfile` et `Dockerfile` sont détectés automatiquement.
- **Docker** (sur VPS / Cloud Run / Fly.io) :
  ```powershell
  docker build -t ems-textile .
  docker run -p 8000:8000 --env-file .env ems-textile
  ```

### Option 3 : Partage instantané pour une démo (sans déploiement)
Si votre serveur local tourne sur le port `8000` et que vous voulez juste un lien public immédiat (avec votre InfluxDB local actif) :
- Avec **Cloudflare Tunnel** (`cloudflared`) :
  ```powershell
  cloudflared tunnel --url http://localhost:8000
  ```
- Ou avec **ngrok** :
  ```powershell
  ngrok http 8000
  ```
