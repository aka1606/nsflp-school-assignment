"""
Filtre les IRIS d'Avignon (code INSEE 84007) depuis la base INSEE complète
et exporte le résultat dans data/processed/iris/.
"""
import pandas as pd
import numpy as np
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_RAW       = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"


def main():
    out_dir = DATA_PROCESSED / "iris"
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_RAW / "BASE_iris.csv", sep=";")
    df["IRIS"] = df["IRIS"].astype(str)

    col = "DISP_RD21"
    if col in df.columns:
        df[col] = pd.to_numeric(
            df[col].astype(str).str.replace(",", "."), errors="coerce"
        )

    df_avignon = df[df["IRIS"].str.startswith("84007")]
    print(f"{len(df_avignon)} IRIS d'Avignon trouvés.")

    df_avignon.to_csv(out_dir / "iris_avignon_quartiers.csv", index=False)
    print("Fichier iris_avignon_quartiers.csv sauvegardé.")


if __name__ == "__main__":
    main()
