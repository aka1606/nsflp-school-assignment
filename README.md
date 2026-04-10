# Optimisation de la Sectorisation Scolaire à Avignon

Projet de stage — Réduction de la ségrégation socioéconomique dans l'affectation
des élèves aux lycées d'Avignon via le modèle **NSFLP** (Non-Symmetric Location-Flow Problem),
résolu avec **Gurobi** (MIP).

---

## Structure du projet

```
Stage_NSLFP/
├── data/
│   ├── raw/                  # Sources d'origine (FILOSOFI, BASE_iris)
│   ├── processed/            # Données filtrées et transformées
│   │   ├── carreaux/         # Carreaux 200m d'Avignon
│   │   ├── iris/             # Données IRIS (quartiers, ségrégation)
│   │   ├── ecoles/           # Écoles primaires et lycées
│   │   └── matrices/         # Matrices de distances
│   └── reference/            # Sectorisation officielle, adresses
├── src/
│   ├── preparation/          # Étape 1 : traitement des données
│   ├── modeles/              # Étape 2 : optimisation Gurobi
│   └── analyse/              # Étape 3 : analyse et cartographie
└── outputs/
    ├── affectations/         # Résultats CSV par beta
    ├── cartes/               # Cartes HTML interactives
    ├── figures/              # Graphiques PNG
    └── rapports/             # Rapports Markdown et PDF
```

---

## Installation

```bash
pip install -r requirements.txt
```

> **Gurobi** requiert une licence séparée (académique gratuite sur [gurobi.com](https://www.gurobi.com/academia/academic-program-and-licenses/)).

---

## Ordre d'exécution

### 1. Préparation des données

```bash
# 1a. Carreaux 200m : extraction depuis FILOSOFI + coordonnées WGS84
#     Requiert : data/raw/Filosofi2017_carreaux_200m_met.csv (461 Mo, voir section Données)
python src/preparation/extraire_carreaux_avignon.py

# 1b. Géocodage inverse des carreaux (~15 min, appels Nominatim OSM)
python src/preparation/geocoder_carreaux.py

# 1c. Données IRIS d'Avignon
python src/preparation/filtrer_iris_avignon.py
python src/preparation/acp_kmeans.py
python src/preparation/indicateurs_segregation.py

# 1d. Matrices de distances carreaux ↔ lycées / écoles
python src/preparation/construire_matrices.py
```

### 2. Optimisation (requiert Gurobi)

```bash
# Variation beta complète — sweep β ∈ {0,10,50,100,500,1000} en parallèle
python src/modeles/variation_beta.py

# Run unique avec ségrégation (beta dynamique par lycée)
python src/modeles/nsflp_lycees.py

# Transport seul (beta = 0, référence)
python src/modeles/nsflp_lycees_distance.py

# Écoles primaires
python src/modeles/nsflp_ecoles_primaires.py
```

### 3. Analyse et visualisation

```bash
python src/analyse/cartographie_beta.py          # cartes Folium par beta
python src/analyse/cartographie_sectorisation.py # sectorisation officielle
python src/analyse/comparaison_sectorisation.py  # réel vs optimisé
python src/analyse/analyse_beta_adaptatif.py     # détection automatique du beta optimal
python src/analyse/variation_interactive.py      # heuristique greedy sans Gurobi
```

---

## Résultats clés (lycées, beta sweep)

| β    | Coût Transport | Ségrégation | Variation transport |
|------|---------------|-------------|---------------------|
| 0    | 113 435 km    | 4.000       | référence           |
| 10   | 113 435 km    | 0.168       | 0%                  |
| 50   | 114 279 km    | 0.092       | +0.7%               |
| 100  | 114 877 km    | 0.059       | +1.3%               |
| 500  | 119 069 km    | 0.006       | +4.9%               |
| 1000 | 118 872 km    | 0.0008      | +4.8%               |

**β = 10** est le point optimal : −95,8 % de ségrégation, 0 % d'augmentation du transport.

---

## Données sources

Les fichiers volumineux ne sont pas inclus dans le dépôt (> 100 Mo). À télécharger manuellement :

| Fichier | Source | Destination |
|---------|--------|-------------|
| `Filosofi2017_carreaux_200m_met.csv` | [INSEE FILOSOFI 2017 – carreaux 200m](https://www.insee.fr/fr/statistiques/7655475) | `data/raw/` |
| `population.csv` | INSEE RP 2021 | `data/raw/` |

- **INSEE IRIS** — revenus, pauvreté par quartier (`data/raw/BASE_iris.csv`) — inclus
- **OpenStreetMap / Nominatim** — localisation des écoles et géocodage inverse
- **Sectorisation officielle** — `data/reference/` (GeoJSON, PDF, adresses) — inclus
