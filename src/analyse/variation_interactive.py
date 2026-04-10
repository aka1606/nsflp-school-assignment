"""
Version interactive de l'optimisation.
Demande les valeurs beta à l'utilisateur, puis lance une heuristique greedy
(sans Gurobi) pour chaque beta et exporte les affectations.
"""
import pandas as pd
import numpy as np
import sys
from scipy.spatial.distance import cdist
from pathlib import Path

ROOT        = Path(__file__).resolve().parents[2]
DATA_PROC   = ROOT / "data" / "processed"
OUTPUTS_AFF = ROOT / "outputs" / "affectations" / "lycees"


def saisir_beta_values():
    print("\n" + "=" * 70)
    print("SAISIE DES VALEURS BETA".center(70))
    print("=" * 70)
    while True:
        choice = input("\nChoisissez une option:\n"
                       "1. Valeurs beta par défaut [0, 10, 50, 100, 500, 1000]\n"
                       "2. Saisir une seule valeur beta\n"
                       "3. Saisir plusieurs valeurs beta\n"
                       "Votre choix (1-3): ")
        if choice == "1":
            return [0, 10, 50, 100, 500, 1000]
        elif choice == "2":
            try:
                beta = float(input("Entrez la valeur beta : "))
                if beta < 0:
                    print("Beta doit être positif ou nul.")
                    continue
                return [beta]
            except ValueError:
                print("Valeur invalide.")
        elif choice == "3":
            try:
                betas = [float(b) for b in input("Valeurs séparées par des espaces : ").split()]
                if not betas or any(b < 0 for b in betas):
                    print("Valeurs invalides.")
                    continue
                return sorted(betas)
            except ValueError:
                print("Format incorrect. Exemple : '0 10 50 100'")
        else:
            print("Option non reconnue.")


def charger_donnees():
    print("\nChargement des données...")
    try:
        carreaux = pd.read_csv(DATA_PROC / "carreaux" / "carreaux_avec_adresses.csv")
        lycees   = pd.read_csv(DATA_PROC / "ecoles" / "lycees_avignon.csv")
        return carreaux, lycees
    except FileNotFoundError as e:
        print(f"Fichier non trouvé : {e}")
        sys.exit(1)


def optimiser_affectations(beta, dist_matrix, carreaux, lycees):
    print(f"\nOptimisation pour beta = {beta}...")
    n_carreaux = len(carreaux)
    n_lycees   = len(lycees)
    affectations = np.argmin(dist_matrix, axis=1)

    if beta == 0:
        return affectations

    for iteration in range(50):
        pauvrete_lycees = {}
        effectifs = {}
        for lycee_id in range(n_lycees):
            c_lycee = carreaux[affectations == lycee_id]
            effectifs[lycee_id] = len(c_lycee)
            pauvrete_lycees[lycee_id] = c_lycee['taux_pauvrete'].mean() if len(c_lycee) > 0 else 0

        pauvrete_globale = carreaux['taux_pauvrete'].mean()
        changed = False

        for i in range(n_carreaux):
            current_lycee  = affectations[i]
            pauv_carreau   = carreaux.iloc[i]['taux_pauvrete']
            best_cost      = float('inf')
            best_lycee     = current_lycee

            for j in range(n_lycees):
                transport_cost = dist_matrix[i, j]
                new_p = dict(pauvrete_lycees)
                new_e = dict(effectifs)

                if current_lycee != j:
                    if effectifs[current_lycee] > 1:
                        new_p[current_lycee] = (pauvrete_lycees[current_lycee] * effectifs[current_lycee] - pauv_carreau) \
                                               / (effectifs[current_lycee] - 1)
                        new_e[current_lycee] -= 1
                    else:
                        new_p[current_lycee] = 0; new_e[current_lycee] = 0

                if effectifs[j] > 0:
                    new_p[j] = (pauvrete_lycees[j] * effectifs[j] + pauv_carreau) / (effectifs[j] + 1)
                    new_e[j] += 1
                else:
                    new_p[j] = pauv_carreau; new_e[j] = 1

                seg_cost = sum((new_p[k] - pauvrete_globale) ** 2
                               for k in range(n_lycees) if new_e[k] > 0)
                total_cost = transport_cost + beta * seg_cost

                if total_cost < best_cost:
                    best_cost  = total_cost
                    best_lycee = j

            if best_lycee != current_lycee:
                affectations[i] = best_lycee
                changed = True

        if not changed:
            print(f"  Convergence après {iteration + 1} itérations")
            break

    return affectations


def calculer_cout_segregation(affectations, carreaux, lycees):
    pauvrete_lycees = {}
    segregation = {}
    pauvrete_globale = carreaux['taux_pauvrete'].mean()

    for lycee_id in range(len(lycees)):
        lycee_name = lycees.iloc[lycee_id]['nom']
        c_lycee = carreaux[affectations == lycee_id]
        if len(c_lycee) > 0:
            pm = c_lycee['taux_pauvrete'].mean()
            pauvrete_lycees[lycee_name] = pm
            segregation[lycee_name] = (pm - pauvrete_globale) ** 2

    return sum(segregation.values()), pauvrete_lycees, segregation


def main():
    print("\n" + "=" * 70)
    print("OPTIMISATION D'AFFECTATIONS SCOLAIRES".center(70))
    print("=" * 70)

    beta_values          = saisir_beta_values()
    carreaux, lycees     = charger_donnees()
    dist_matrix          = cdist(carreaux[['lat', 'lon']].values,
                                  lycees[['lat', 'lon']].values, 'euclidean')
    resultats = []

    for beta in beta_values:
        affectations = optimiser_affectations(beta, dist_matrix, carreaux, lycees)
        cout_transport = sum(dist_matrix[i, affectations[i]] for i in range(len(carreaux)))
        cout_seg, pauvrete_lycees, segregation = calculer_cout_segregation(affectations, carreaux, lycees)

        df_aff = pd.DataFrame({
            'Idcar_200m': carreaux['Idcar_200m'],
            'lycee':      [lycees.iloc[l]['nom'] for l in affectations],
            'pauvrete_moyenne': [pauvrete_lycees.get(lycees.iloc[l]['nom'], 0) for l in affectations],
            'segregation':      [segregation.get(lycees.iloc[l]['nom'], 0) for l in affectations],
        })
        df_aff.to_csv(OUTPUTS_AFF / f"affectations_beta_{beta}.csv", index=False)
        print(f"  Beta={beta} | Transport: {cout_transport:.2f} | Ségrégation: {cout_seg:.4f}")
        resultats.append({'beta': beta, 'transport_cost': cout_transport,
                          'segregation_cost': cout_seg,
                          'total_objective': cout_transport + beta * cout_seg})

    pd.DataFrame(resultats).to_csv(OUTPUTS_AFF / "variation_beta_results.csv", index=False)
    print("\nTraitement terminé.")


if __name__ == "__main__":
    main()
