"""
Modèle NSFLP - Lycées, transport seul (beta = 0)
Minimise uniquement le coût de transport et calcule ensuite les indicateurs
de ségrégation à titre de comparaison.
"""
import csv
import pandas as pd
import gurobipy as gp
from gurobipy import GRB
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS        = ROOT / "outputs"


def main():
    # ── Chargement des données ────────────────────────────────────────────────
    df_carreaux  = pd.read_csv(DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv")
    df_distances = pd.read_csv(DATA_PROCESSED / "matrices" / "matrice_distance_carreaux_lycees.csv")

    carreaux = df_carreaux["Idcar_200m"].tolist()
    ecoles   = df_distances["lycee"].unique().tolist()

    h = dict(zip(df_carreaux["Idcar_200m"], df_carreaux["Ind"]))
    p = dict(zip(df_carreaux["Idcar_200m"], df_carreaux["prop_pauvre"]))

    total_population = sum(h[i] for i in carreaux)
    P = sum(h[i] * p[i] for i in carreaux) / total_population

    d = {
        (row["Idcar_200m"], row["lycee"]): row["distance_km"]
        for _, row in df_distances.iterrows()
    }

    # ── Modèle Gurobi ─────────────────────────────────────────────────────────
    model = gp.Model("AffectationCarreauxLycees_SansSegregation")

    y = model.addVars(carreaux, ecoles, vtype=GRB.BINARY, name="y")

    model.setObjective(
        gp.quicksum(h[i] * d[i, j] * y[i, j] for (i, j) in d),
        GRB.MINIMIZE
    )

    for i in carreaux:
        model.addConstr(gp.quicksum(y[i, j] for j in ecoles if (i, j) in d) == 1)

    model.setParam("MIPGap", 0.05)
    model.optimize()

    # ── Résultats transport ───────────────────────────────────────────────────
    transport_cost = sum(h[i] * d[i, j] * y[i, j].X for (i, j) in d)
    print(f"\nCoût total du transport : {transport_cost:.2f}")

    # ── Indicateurs de ségrégation (comparaison) ─────────────────────────────
    print("\nSégrégation (pour comparaison) :")
    for j in ecoles:
        pop_tot  = sum(h[i] * y[i, j].X for i in carreaux if (i, j) in d)
        pop_poor = sum(h[i] * p[i] * y[i, j].X for i in carreaux if (i, j) in d)
        if pop_tot > 0:
            p_prime = pop_poor / pop_tot
            S_j     = abs(p_prime - P)
            print(f"  • {j}: S_j = {S_j:.4f}, Pauvreté moyenne = {p_prime:.4f}")
        else:
            print(f"  • {j}: Aucun élève affecté.")

    print("\nDétail du coût de transport par lycée :")
    for j in ecoles:
        cost_j = sum(h[i] * d[i, j] * y[i, j].X for i in carreaux if (i, j) in d)
        print(f"  • {j}: {cost_j:.2f}")

    # ── Export CSV ────────────────────────────────────────────────────────────
    out_path = OUTPUTS / "affectations" / "lycees" / "affectations_sans_segregation.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    carreau_info = (
        df_carreaux.set_index("Idcar_200m")[["adresse_approx", "lat", "lon"]]
        .to_dict("index")
    )

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Carreau", "Ecole_affectee", "Adresse", "Latitude", "Longitude"])
        for i in carreaux:
            for j in ecoles:
                if (i, j) in d and y[i, j].X > 0.5:
                    info = carreau_info[i]
                    writer.writerow([i, j, info["adresse_approx"], info["lat"], info["lon"]])
                    break

    print(f"\nFichier '{out_path.name}' généré avec succès.")


if __name__ == "__main__":
    main()
