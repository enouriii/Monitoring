# Mini-monitoring d'infrastructure

Outil en ligne de commande, écrit en Python, qui surveille des sites web,
des services réseau et des machines : il vérifie leur disponibilité,
mesure leur temps de réponse et conserve l'historique dans une base SQLite.

Projet réalisé dans le cadre du cours de Python.

## Fonctionnalités (version 0.1)

- Trois types de vérifications : **HTTP** (code de réponse), **port TCP** et **ping**
- Gestion des pannes : timeout, DNS introuvable, connexion refusée, certificat SSL invalide
- Cibles décrites dans un fichier de configuration **YAML**
- Tableau coloré dans le terminal (OK en vert, KO en rouge)
- Historique enregistré en **SQLite** et taux de disponibilité par cible
- Journal d'activité dans `monitor.log`
- Tests automatiques avec **pytest**

## Prérequis

- Python 3.12 ou plus récent
- Git

## Installation

```bash
git clone <url-du-depot>
cd monitoring
python -m venv .venv
```

Activer l'environnement virtuel :

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate
```

Installer les dépendances :

```bash
pip install -r requirements.txt
```

## Utilisation

```bash
python main.py                              # lance les vérifications (config.yaml)
python main.py --config autre.yaml          # utilise un autre fichier de configuration
python main.py --log-level DEBUG            # journal plus détaillé dans monitor.log
python main.py --historique                 # affiche l'historique enregistré
python main.py --historique --nombre 10     # 10 résultats récents par cible
python main.py --help                       # aide
```

## Configuration

Les cibles se décrivent dans `config.yaml` :

```yaml
seuil_echecs: 3
cibles:
  - nom: Site Python
    type: http
    host: https://www.python.org

  - nom: GitHub (HTTPS)
    type: port
    host: github.com
    port: 443

  - nom: DNS Google
    type: ping
    host: 8.8.8.8
```

| Champ | Obligatoire | Description |
|---|---|---|
| `nom` | oui | Nom unique de la cible |
| `type` | oui | `http`, `port` ou `ping` |
| `host` | oui | URL complète (`http`), nom ou IP (`port`, `ping`) |
| `port` | pour `port` | Numéro de port TCP |
| `seuil_echecs` | non | Échecs consécutifs avant alerte (défaut 3), au niveau global ou par cible |

## Codes de sortie

| Code | Signification |
|---|---|
| 0 | Toutes les cibles sont OK |
| 1 | Erreur de configuration |
| 2 | Au moins une cible est en échec |
| 3 | Erreur de base de données |

Ces codes permettent d'utiliser l'outil dans un script ou un planificateur de tâches.

## Fichiers générés

- `monitor.db` : base SQLite (tables `cibles` et `resultats`)
- `monitor.log` : journal d'activité

Ces fichiers ne sont pas versionnés (voir `.gitignore`).

## Tests

```bash
pytest
```

## Structure du projet

```
monitoring/
├── main.py              # point d'entrée (ligne de commande)
├── config.yaml          # cibles à surveiller
├── requirements.txt     # dépendances
├── pytest.ini           # configuration des tests
├── src/monitor/
│   ├── checks.py        # vérifications HTTP, port TCP, ping
│   ├── config.py        # lecture et validation du YAML
│   └── storage.py       # base SQLite et statistiques
├── tests/
    └── test_checks.py

```

## Sécurité

- Requêtes SQL toujours paramétrées (pas d'injection SQL)
- Commande `ping` lancée avec une liste d'arguments et un nom d'hôte validé (pas d'injection de commande)
- Lecture du YAML avec `safe_load`

## Feuille de route

- Alertes par e-mail et Telegram
- Exécution concurrente et planification
- Vérification des certificats SSL et des ressources locales
- Statistiques et tableau de bord Streamlit
- Docker et intégration continue

## Alertes par e-mail (configuration)

Copier `.env.example` en `.env` et y mettre les identifiants SMTP (mot de passe
d'application Gmail). La fonction `envoyer_email` est disponible dans
`src/monitor/alerts.py`, mais `main.py` ne l'appelle pas encore.

## Alertes e-mail et Telegram

Copier `.env.example` en `.env` et le remplir. `python main.py` envoie une alerte
après `seuil_echecs` échecs consécutifs, puis une seule à la récupération.
L'historique des alertes envoyées est dans la table `alertes`.

## Surveillance continue

`python main.py --intervalle 60` relance les vérifications après 60 secondes de
pause, jusqu'à `Ctrl+C`.

## Performance

Les cibles sont vérifiées en parallèle (10 threads au maximum).

## Certificats SSL

Une cible `type: ssl` (host sans `https://`) échoue s'il reste moins de 15 jours
avant l'expiration du certificat.

## Ressources système

Une cible `type: ressources` (host `localhost`) surveille le CPU, la RAM et le
disque de la machine qui exécute l'outil. Seuils : `cpu_max`, `ram_max`,
`disque_max` (90 % par défaut).
## Statistiques

`python main.py --stats` affiche la disponibilité sur 24 h et 7 jours, ainsi que
le temps moyen et le pire temps des vérifications réussies sur 7 jours.

## Graphiques

`python main.py --graphique "NOM"` crée dans `rapports/` un PNG du temps de
réponse de la cible.

## Tableau de bord

`streamlit run dashboard.py` affiche l'état actuel des cibles sur
`http://localhost:8501`. Les données viennent de `python main.py`.

La page permet de choisir une cible pour voir sa disponibilité (24 h et 7 jours)
et la courbe de ses temps de réponse. Le bouton « Actualiser » relit la base.
## Qualité du code

`ruff check .` vérifie le style du projet (règles dans `ruff.toml`).

## Tests

`pytest` lance les tests. `pytest --cov --cov-report=term-missing` affiche la
couverture.

## Docker

```bash
docker build -t monitoring .
docker run -d --name monitoring --env-file .env monitoring
docker logs -f monitoring
```