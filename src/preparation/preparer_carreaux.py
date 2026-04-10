"""
Prépare les carreaux 200m pour Gurobi : filtre les carreaux valides,
calcule la proportion de ménages pauvres et sélectionne les colonnes utiles.
"""
import pandas as pd
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"


def main():
    out_dir = DATA_PROCESSED / "carreaux"
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv")

    df = df[df["Men"] > 0]
    df["prop_pauvre"] = df["Men_pauv"] / df["Men"]

    df_final = df[["Idcar_200m", "Ind", "Men", "Men_pauv", "prop_pauvre", "lat", "lon"]]
    df_final.to_csv(out_dir / "carreaux_pret_pour_gurobi.csv", index=False)
    print(f"{len(df_final)} carreaux retenus.")
    print("Fichier carreaux_pret_pour_gurobi.csv sauvegardé.")


if __name__ == "__main__":
    main()
