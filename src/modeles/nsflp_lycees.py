"""
Modèle NSFLP - Lycées d'Avignon
Minimise : coût_transport + beta_j * ségrégation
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

    # ── Beta dynamique par lycée ──────────────────────────────────────────────
    Smin   = 0.01
    beta_j = {
        j: max(d[i, j] for i in carreaux if (i, j) in d) / Smin
        for j in ecoles
    }

    print("\nValeurs de beta_j par lycée :")
    for j in ecoles:
        print(f"  • {j} : beta_j = {beta_j[j]:.2f}")

    # ── Modèle Gurobi ─────────────────────────────────────────────────────────
    model = gp.Model("AffectationCarreauxLycees")

    y       = model.addVars(carreaux, ecoles, vtype=GRB.BINARY, name="y")
    p_prime = model.addVars(ecoles, lb=0, ub=1, name="p_prime")
    S       = model.addVars(ecoles, lb=0, name="S")

    model.setObjective(
        gp.quicksum(h[i] * d[i, j] * y[i, j] for (i, j) in d) +
        gp.quicksum(beta_j[j] * S[j] for j in ecoles),
        GRB.MINIMIZE
    )

    # ── Contraintes ───────────────────────────────────────────────────────────
    for i in carreaux:
        model.addConstr(gp.quicksum(y[i, j] for j in ecoles if (i, j) in d) == 1)

    for j in ecoles:
        pop_tot  = gp.quicksum(h[i] * y[i, j] for i in carreaux if (i, j) in d)
        pop_poor = gp.quicksum(p[i] * h[i] * y[i, j] for i in carreaux if (i, j) in d)
        model.addConstr(pop_poor == p_prime[j] * pop_tot)
        model.addConstr(S[j] >= P - p_prime[j])
        model.addConstr(S[j] >= p_prime[j] - P)

    model.setParam("MIPGap", 0.05)
    model.optimize()

    # ── Résultats ─────────────────────────────────────────────────────────────
    print("\nAffectations et indicateurs :")
    results = []
    for j in ecoles:
        seg = S[j].X
        pau = p_prime[j].X
        print(f"  • {j:<35} | Ségrégation : {seg:.4f} | Pauvreté moyenne : {pau:.4f}")
        results.append({"Lycée": j, "Ségrégation": seg, "Pauvreté_moyenne": pau})

    df_results       = pd.DataFrame(results)
    seg_moyenne      = df_results["Ségrégation"].mean()
    transport_cost   = sum(h[i] * d[i, j] * y[i, j].X for (i, j) in d)
    segregation_cost = sum(S[j].X for j in ecoles)

    print(f"\n Ségrégation moyenne : {seg_moyenne:.4f}")
    print(f"\n--- Décomposition de la fonction objectif ---")
    print(f"  Coût transport           : {transport_cost:.2f}")
    print(f"  Coût ségrégation (brut)  : {segregation_cost:.4f}")
    print(f"  ➤ Objectif total         : {model.ObjVal:.2f}")

    # ── Export CSV ────────────────────────────────────────────────────────────
    out_dir = OUTPUTS / "affectations" / "lycees"
    out_dir.mkdir(parents=True, exist_ok=True)

    carreau_info = (
        df_carreaux.set_index("Idcar_200m")[["adresse_approx", "lat", "lon"]]
        .to_dict("index")
    )

    with open(out_dir / "affectations_avec_segregation.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Carreau", "Ecole_affectee", "Adresse", "Latitude", "Longitude",
                         "Pauvreté moyenne école", "Ségrégation école"])
        for i in carreaux:
            for j in ecoles:
                if (i, j) in d and y[i, j].X > 0.5:
                    info = carreau_info[i]
                    writer.writerow([i, j, info["adresse_approx"], info["lat"], info["lon"],
                                     round(p_prime[j].X, 4), round(S[j].X, 4)])
                    break

    df_results.to_csv(out_dir / "resume_segregation_par_lycee.csv", index=False)
    print("Fichiers d'affectation et de résumé générés dans outputs/affectations/lycees/")


if __name__ == "__main__":
    main()
