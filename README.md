# Tournoi Beach

Application Streamlit pour gérer un tournoi de beach-volley de 20 à 25 équipes,
depuis la saisie des équipes jusqu'à l'identification des quatre demi-finalistes.

## Fonctionnalités

- Saisie des équipes (nom, établissement, niveau A/B/C).
- Génération automatique des poules par serpentin, avec équilibrage des niveaux
  et tentative d'éviter deux équipes du même établissement dans la même poule.
- Trois manches de phase 1 (gagne-terrain) avec :
  - saisie des scores par poule,
  - classement de poule automatique (1er → 1 pt, 2e → 2 pts, 3e et 4e → 3 pts),
  - re-brassage automatique des poules entre les manches à partir du classement
    général provisoire.
- Classement général calculé en continu : moins de pénalité, puis points bruts
  cumulés, puis nombre de 1res places.
- Tableau final à élimination directe avec byes pour les meilleurs seeds,
  joué jusqu'aux quarts de finale pour déterminer les 4 demi-finalistes.
- Persistance robuste : `tournament.json` écrit de façon atomique, backup
  horodaté avant chaque modification, possibilité de télécharger / importer
  le fichier à tout moment.
- Exports CSV (poules, classement, tableau) et Excel multi-onglets.

## Lancement local

### Windows (utilisateur non technique)

1. Installez [Python 3.10+](https://www.python.org/downloads/windows/) en
   cochant **« Add Python to PATH »** pendant l'installation.
2. Double-cliquez sur `launch.bat`.
3. L'application s'ouvre automatiquement dans votre navigateur. Pour l'arrêter,
   fermez la fenêtre noire.

### Autres systèmes (manuel)

```bash
python -m venv .venv
source .venv/bin/activate            # sous Windows : .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Déploiement sur Streamlit Community Cloud

1. Poussez ce dépôt sur GitHub.
2. Sur [share.streamlit.io](https://share.streamlit.io), créez une nouvelle app
   en pointant vers ce dépôt et `app.py`.
3. Pas de configuration nécessaire : `requirements.txt` est détecté automatiquement.

Sur Streamlit Cloud, le disque est éphémère : utilisez **« Télécharger
tournament.json »** dans la barre latérale après chaque action importante,
et rechargez-le via « Importer un tournoi existant » au prochain lancement.

## Format de sauvegarde

Tout l'état du tournoi est stocké dans un unique fichier JSON :

```
tournaments/<slug-du-tournoi>/
├── tournament.json
└── backups/
    ├── backup_2026-05-19_14-32-05_validation_manche_1.json
    └── ...
```

L'application écrit toujours `tournament.json` de façon atomique (fichier
temporaire + `os.replace`) afin d'éviter toute corruption en cas de crash
pendant la sauvegarde. Un backup horodaté est créé avant chaque modification
importante. Le format JSON est portable : il peut être ouvert dans n'importe
quel éditeur de texte et partagé par e-mail / clé USB.

## Structure du code

```
tournyr/
├── app.py                  # Entrée Streamlit (sidebar + routage)
├── launch.bat              # Lanceur Windows
├── requirements.txt
├── README.md
├── src/                    # Logique métier pure (sans Streamlit)
│   ├── models.py           # Schéma + helpers
│   ├── pools.py            # Génération des poules (serpentin + anti-collision)
│   ├── ranking.py          # Pénalités + classement général
│   ├── bracket.py          # Tableau final + propagation
│   ├── storage.py          # Persistance atomique + backups
│   └── exports.py          # CSV / Excel
├── views/                  # Pages Streamlit (orientation IHM uniquement)
│   ├── home.py
│   ├── teams.py
│   ├── pools_view.py
│   ├── ranking_view.py
│   └── bracket_view.py
└── tournaments/            # Créé automatiquement à l'usage (mode local)
```

La séparation `src/` / `views/` permet de tester la logique métier
indépendamment de l'IHM. Les fonctions de `src/` sont déterministes et ne
dépendent d'aucun framework.

## Pénalités et règles de classement

- **Phase 1** : trois manches, chaque équipe joue dans une poule de 3 ou 4
  équipes par manche.
  - Poule de 3 : 1er → **1 pt**, 2e → **2 pts**, 3e → **3 pts**.
  - Poule de 4 : 1er → **1 pt**, 2e → **2 pts**, 3e et 4e → **3 pts**.
- **Classement général** : tri par pénalité cumulée croissante, puis points
  bruts cumulés décroissants, puis nombre de 1res places décroissant.
- **Tableau final** : tous les seeds (1 à N) entrent dans le bracket, les
  meilleurs reçoivent les byes nécessaires pour atteindre la puissance de 2.
  On joue jusqu'aux quarts de finale inclus pour obtenir les 4 demi-finalistes.

## Génération des poules

L'algorithme est déterministe :

1. `compute_pool_sizes(n)` décide du nombre de poules de 3 et 4 (résout
   `3a + 4b = n` avec `b = n % 3`, donc :
   - 20 → 2 poules de 4 + 4 poules de 3.
   - 21 → 7 poules de 3.
   - 22 → 1 poule de 4 + 6 poules de 3.
   - 23 → 2 poules de 4 + 5 poules de 3.
   - 24 → 8 poules de 3.
   - 25 → 1 poule de 4 + 7 poules de 3.
2. Les équipes sont triées (par niveau pour la manche 1, par classement général
   pour les suivantes) puis distribuées en **serpentin** sur les poules.
3. Une passe de **best-effort anti-collision** tente quelques swaps pour
   séparer deux équipes du même établissement dans la même poule, sans
   compromettre la balance.

## Licence

Outil interne, fourni tel quel.
# tournyr
