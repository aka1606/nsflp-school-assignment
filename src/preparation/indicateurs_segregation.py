"""
Calcule les indicateurs de ségrégation par quartier (IRIS) :
proportion de pauvres (pj) et indice de ségrégation S_j = |pj - P|.
"""
import pandas as pd
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"


def main():
    df = pd.read_csv(DATA_PROCESSED / "iris" / "donnees_avec_profil_et_population.csv")

    df = df[["nom_quartier", "P21_POP", "DISP_PPEN21"]].copy()
    df["DISP_PPEN21"] = pd.to_numeric(
        df["DISP_PPEN21"].astype(str).str.replace(",", "."), errors="coerce"
    )
    df["P21_POP"] = pd.to_numeric(df["P21_POP"], errors="coerce")

    df["nb_pauvres"] = (df["P21_POP"] * df["DISP_PPEN21"] / 100).round(0).astype(int)
    df["pj"] = df["DISP_PPEN21"] / 100

    P = df["nb_pauvres"].sum() / df["P21_POP"].sum()
    print(f"\nProportion globale de pauvres (P) : {P:.3f}\n")

    df["S_j"] = (df["pj"] - P).abs().round(3)
    df["pj"]  = df["pj"].round(3)

    cols = ["nom_quartier", "P21_POP", "DISP_PPEN21", "nb_pauvres", "pj", "S_j"]
    print(df[cols].to_string(index=False))

    df[cols].to_csv(
        DATA_PROCESSED / "iris" / "quartiers_indicateurs_segregation.csv", index=False
    )
    print("\nFichier quartiers_indicateurs_segregation.csv sauvegardé.")


if __name__ == "__main__":
    main()
