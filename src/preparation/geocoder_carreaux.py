"""
Géocodage inverse des carreaux : associe une adresse approximative à chaque
centroïde de carreau (lat/lon) via Nominatim (OpenStreetMap).
Limite de débit : 1 requête/seconde. Reprend automatiquement si interrompu.
"""
import time
import pandas as pd
from geopy.geocoders import Nominatim
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"

FICHIER_ENTREE       = DATA_PROCESSED / "carreaux" / "carreaux_pret_pour_gurobi.csv"
FICHIER_SORTIE       = DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv"
SAUVEGARDE_INTERVALLE = 10  # lignes entre chaque sauvegarde automatique
TEMPS_PAUSE          = 1   # Nominatim : 1 requête/seconde max


def main():
    geolocator = Nominatim(user_agent="carreaux_geocoder")

    df = pd.read_csv(FICHIER_ENTREE)

    if FICHIER_SORTIE.exists():
        df_out = pd.read_csv(FICHIER_SORTIE)
        print(f"Reprise à partir de {len(df_out)} lignes déjà traitées.")
    else:
        df_out = df.copy()
        df_out["adresse_approx"] = None

    cache = {
        (round(row["lat"], 6), round(row["lon"], 6)): row["adresse_approx"]
        for _, row in df_out.iterrows()
        if pd.notna(row.get("adresse_approx"))
    }

    for i in range(len(df_out)):
        if pd.notna(df_out.loc[i, "adresse_approx"]):
            continue

        lat = df_out.loc[i, "lat"]
        lon = df_out.loc[i, "lon"]
        key = (round(lat, 6), round(lon, 6))

        if key in cache:
            adresse = cache[key]
        else:
            try:
                location = geolocator.reverse((lat, lon), timeout=10)
                adresse  = location.address if location else None
                cache[key] = adresse
            except Exception as e:
                print(f"Erreur à ({lat}, {lon}) : {e}")
                adresse = None
            time.sleep(TEMPS_PAUSE)

        df_out.loc[i, "adresse_approx"] = adresse

        if i % SAUVEGARDE_INTERVALLE == 0:
            df_out.to_csv(FICHIER_SORTIE, index=False)
            print(f"Sauvegarde automatique à la ligne {i}")

    df_out.to_csv(FICHIER_SORTIE, index=False)
    print(f"Géocodage terminé. Fichier : {FICHIER_SORTIE}")


if __name__ == "__main__":
    main()
