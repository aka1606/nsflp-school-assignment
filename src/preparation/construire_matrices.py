"""
Construit les matrices de distances :
  - quartiers <-> écoles primaires (en mètres, géodésique)
  - carreaux  <-> lycées (en km, géodésique)
"""
import pandas as pd
from geopy.distance import geodesic
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"

LYCEES = [
    {"lycee": "Lycée René Char",          "lat": 43.946173, "lon": 4.854034},
    {"lycee": "Lycée Frédéric Mistral",   "lat": 43.946092, "lon": 4.800366},
    {"lycee": "Lycée Théodore Aubanel",   "lat": 43.952151, "lon": 4.812892},
    {"lycee": "Lycée Philippe-de-Girard", "lat": 43.925168, "lon": 4.806755},
]


def construire_matrice_ecoles():
    """Matrice distances (m) entre quartiers IRIS et écoles primaires."""
    df_quartiers = pd.read_csv(
        DATA_PROCESSED / "iris" / "quartiers_coordonnees_segregations_gps.csv"
    )
    df_ecoles = pd.read_csv(
        DATA_PROCESSED / "ecoles" / "ecoles_primaires_osm_avignon.csv"
    )

    df_ecoles["Nom de l'école"] = df_ecoles["Nom de l'école"].fillna("École inconnue")
    df_ecoles["Nom court"] = (
        df_ecoles["Nom de l'école"]
        .str.strip().str.lower()
        .str.replace(" ", "_", regex=False)
        .str.replace("'", "", regex=False)
        .str.replace("é", "e", regex=False)
        .str.replace("à", "a", regex=False)
        .str.replace(",", "", regex=False)
    )

    rows = []
    for _, q in df_quartiers.iterrows():
        ligne = {"Quartier": q["nom_quartier"]}
        coord_q = (q["latitude"], q["longitude"])
        for _, e in df_ecoles.iterrows():
            ligne[e["Nom court"]] = round(
                geodesic(coord_q, (e["Latitude"], e["Longitude"])).meters, 2
            )
        rows.append(ligne)

    pd.DataFrame(rows).to_csv(
        DATA_PROCESSED / "matrices" / "matrice_distances_quartiers_ecoles.csv",
        index=False, encoding="utf-8",
    )
    df_ecoles[["Nom court", "Nom de l'école"]].drop_duplicates().to_csv(
        DATA_PROCESSED / "ecoles" / "ecoles_noms_clean.csv", index=False
    )
    print("Matrice quartiers <-> écoles primaires sauvegardée.")


def construire_matrice_lycees():
    """Matrice distances (km) entre carreaux 200m et lycées."""
    df_carreaux = pd.read_csv(
        DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv"
    )

    rows = [
        {
            "Idcar_200m":  carreau["Idcar_200m"],
            "lycee":       lycee["lycee"],
            "distance_km": round(
                geodesic((carreau["lat"], carreau["lon"]),
                         (lycee["lat"], lycee["lon"])).km, 4
            ),
        }
        for _, carreau in df_carreaux.iterrows()
        for lycee in LYCEES
    ]

    pd.DataFrame(rows).to_csv(
        DATA_PROCESSED / "matrices" / "matrice_distance_carreaux_lycees.csv",
        index=False,
    )
    print("Matrice carreaux <-> lycées sauvegardée.")


def main():
    (DATA_PROCESSED / "matrices").mkdir(parents=True, exist_ok=True)
    construire_matrice_ecoles()
    construire_matrice_lycees()


if __name__ == "__main__":
    main()
