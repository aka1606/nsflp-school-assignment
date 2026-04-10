"""
Variation beta - Lycées d'Avignon
Lance le modèle NSFLP en parallèle pour beta ∈ {0, 10, 50, 100, 500, 1000}
et exporte un fichier d'affectation + un résumé des métriques par beta.
"""
import gc
import time
import pandas as pd
import gurobipy as gp
from gurobipy import GRB
from joblib import Parallel, delayed
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS        = ROOT / "outputs" / "affectations" / "lycees"


def run_model_with_beta(beta, carreaux, ecoles, h, p, P, d, Smin, beta_j_original):
    print(f"\n=========== CALCUL AVEC BETA = {beta} ===========")

    beta_j = {j: beta * beta_j_original[j] for j in ecoles}

    model = gp.Model("AffectationCarreauxLycees")
    model.setParam("OutputFlag", 0)

    y       = model.addVars(carreaux, ecoles, vtype=GRB.BINARY, name="y")
    p_prime = model.addVars(ecoles, lb=0, ub=1, name="p_prime")
    S       = model.addVars(ecoles, lb=0, name="S")

    model.setObjective(
        gp.quicksum(h[i] * d[i, j] * y[i, j] for (i, j) in d) +
        gp.quicksum(beta_j[j] * S[j] for j in ecoles),
        GRB.MINIMIZE
    )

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

    if model.status == GRB.OPTIMAL:
        affectations = [
            {"Idcar_200m": i, "lycee": j}
            for i in carreaux
            for j in ecoles
            if (i, j) in d and y[i, j].X > 0.5
        ]
        pd.DataFrame(affectations).to_csv(
            OUTPUTS / f"affectations_beta_{beta}.csv", index=False
        )

        results_beta = [
            {"Lycée": j, "Ségrégation": S[j].X, "Pauvreté_moyenne": p_prime[j].X}
            for j in ecoles
        ]
        df_results           = pd.DataFrame(results_beta)
        transport_cost       = sum(h[i] * d[i, j] * y[i, j].X for (i, j) in d)
        segregation_cost     = sum(S[j].X for j in ecoles)
        weighted_segregation = sum(beta_j[j] * S[j].X for j in ecoles)
        obj_val              = model.ObjVal  # lire avant dispose()

        model.dispose()
        gc.collect()

        return {
            "beta":                 beta,
            "transport_cost":       transport_cost,
            "segregation_cost":     segregation_cost,
            "weighted_segregation": weighted_segregation,
            "total_objective":      obj_val,
            "segregation_moyenne":  df_results["Ségrégation"].mean(),
            "segregation_min":      df_results["Ségrégation"].min(),
            "segregation_max":      df_results["Ségrégation"].max(),
            "details":              df_results,
        }
    else:
        status = model.status
        model.dispose()
        gc.collect()
        print(f"  Échec de l'optimisation pour beta = {beta}")
        return {"beta": beta, "error": f"Optimization failed with status {status}"}


def main():
    OUTPUTS.mkdir(parents=True, exist_ok=True)

    start_time = time.time()
    print("Chargement des données...")

    df_carreaux  = pd.read_csv(DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv")
    df_distances = pd.read_csv(DATA_PROCESSED / "matrices" / "matrice_distance_carreaux_lycees.csv")

    carreaux = df_carreaux["Idcar_200m"].tolist()
    ecoles   = list(df_distances["lycee"].unique())

    h = dict(zip(df_carreaux["Idcar_200m"], df_carreaux["Ind"]))
    p = dict(zip(df_carreaux["Idcar_200m"], df_carreaux["prop_pauvre"]))

    total_population = sum(h[i] for i in carreaux)
    P = sum(h[i] * p[i] for i in carreaux) / total_population

    d = {
        (row["Idcar_200m"], row["lycee"]): row["distance_km"]
        for _, row in df_distances.iterrows()
    }

    Smin            = 0.01
    beta_j_original = {
        j: max(d[i, j] for i in carreaux if (i, j) in d) / Smin
        for j in ecoles
    }

    gc.collect()
    print("Données chargées. Lancement des optimisations parallèles...")

    beta_values  = [0, 10, 50, 100, 500, 1000]
    results_list = Parallel(n_jobs=-1, verbose=10)(
        delayed(run_model_with_beta)(
            beta, carreaux, ecoles, h, p, P, d, Smin, beta_j_original
        )
        for beta in beta_values
    )

    results = {res["beta"]: res for res in results_list if "error" not in res}

    print("\n" + "=" * 60)
    print("RÉSUMÉ FINAL - COMPROMIS TRANSPORT VS. SÉGRÉGATION")
    print("=" * 60)
    print(f"{'Beta':>5} | {'Coût Transport':>15} | {'Coût Ségrégation':>20} | {'Total':>10}")
    print("-" * 60)
    for beta, values in sorted(results.items()):
        print(f"{beta:5d} | {values['transport_cost']:15.2f} | "
              f"{values['segregation_cost']:20.4f} | {values['total_objective']:10.2f}")

    df_summary = pd.DataFrame.from_dict(results, orient="index")
    df_summary.index.name = "beta"
    df_summary.to_csv(OUTPUTS / "variation_beta_results.csv")
    print(f"\nRésultats complets sauvegardés dans variation_beta_results.csv")
    print(f"Temps d'exécution total: {time.time() - start_time:.2f} secondes")
    gc.collect()


if __name__ == "__main__":
    main()
