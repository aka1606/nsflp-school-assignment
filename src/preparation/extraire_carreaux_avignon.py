"""
Extraction des carreaux 200m d'Avignon depuis la base INSEE FILOSOFI.

Pipeline :
  1. Lit Filosofi2017_carreaux_200m_met.csv (461 Mo) par chunks
  2. Filtre les carreaux de la commune d'Avignon (lcog_geo == 84007)
  3. Décode les coordonnées EPSG:3035 encodées dans Idcar_200m
  4. Convertit le centroïde en WGS84 (lat/lon) via pyproj
  5. Exporte :
       - data/processed/carreaux/avignon_filtre.csv   (toutes colonnes FILOSOFI)
       - data/processed/carreaux/carreaux_pret_pour_gurobi.csv (colonnes utiles + prop_pauvre)

Étape suivante : geocoder_carreaux.py ajoute adresse_approx → carreaux_avec_adresses.csv
"""
import re
import pandas as pd
from pyproj import Transformer
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_RAW       = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"

FILOSOFI_PATH = DATA_RAW / "Filosofi2017_carreaux_200m_met.csv"
CODE_AVIGNON  = 84007
CHUNK_SIZE    = 50_000

# Colonnes à conserver pour Gurobi
COLS_GUROBI = ["Idcar_200m", "Ind", "Men", "Men_pauv", "prop_pauvre", "lat", "lon"]

# Convertisseur EPSG:3035 → WGS84 (latitude/longitude)
_transformer = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=False)

# Pattern d'extraction des coordonnées depuis l'identifiant
# Format : CRS3035RES200mN{northing}E{easting}
_ID_PATTERN = re.compile(r"N(\d+)E(\d+)$")


def parse_centroid(idcar: str):
    """Retourne (lat, lon) du centroïde du carreau à partir de son identifiant."""
    m = _ID_PATTERN.search(idcar)
    if not m:
        return None, None
    northing = int(m.group(1)) + 100  # centre du carreau de 200m
    easting  = int(m.group(2)) + 100
    lat, lon = _transformer.transform(northing, easting)
    return round(lat, 8), round(lon, 8)


def main():
    out_dir = DATA_PROCESSED / "carreaux"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Lecture de {FILOSOFI_PATH.name} par chunks de {CHUNK_SIZE} lignes...")

    chunks_avignon = []
    total_lu = 0

    for chunk in pd.read_csv(FILOSOFI_PATH, sep=",", chunksize=CHUNK_SIZE,
                              dtype={"lcog_geo": str}, low_memory=False):
        total_lu += len(chunk)
        filtre = chunk[chunk["lcog_geo"].astype(str).str.strip() == str(CODE_AVIGNON)]
        if not filtre.empty:
            chunks_avignon.append(filtre)
        print(f"  {total_lu:,} lignes lues — {sum(len(c) for c in chunks_avignon)} carreaux Avignon", end="\r")

    print()
    if not chunks_avignon:
        print(f"Aucun carreau trouvé pour lcog_geo={CODE_AVIGNON}. Vérifiez le fichier source.")
        return

    df = pd.concat(chunks_avignon, ignore_index=True)
    print(f"{len(df)} carreaux d'Avignon extraits.")

    # Sauvegarde brute (toutes colonnes FILOSOFI)
    df.to_csv(out_dir / "avignon_filtre.csv", index=False)
    print("avignon_filtre.csv sauvegardé.")

    # Calcul des coordonnées centroïde
    print("Conversion des coordonnées EPSG:3035 → WGS84...")
    coords = df["Idcar_200m"].map(parse_centroid)
    df["lat"] = [c[0] for c in coords]
    df["lon"] = [c[1] for c in coords]

    # Filtrage et calcul de prop_pauvre
    df = df[df["Men"] > 0].copy()
    df["prop_pauvre"] = df["Men_pauv"] / df["Men"]

    print(f"{len(df)} carreaux retenus après filtre Men > 0.")

    df[COLS_GUROBI].to_csv(out_dir / "carreaux_pret_pour_gurobi.csv", index=False)
    print("carreaux_pret_pour_gurobi.csv sauvegardé.")
    print("\nÉtape suivante : python src/preparation/geocoder_carreaux.py")


if __name__ == "__main__":
    main()
