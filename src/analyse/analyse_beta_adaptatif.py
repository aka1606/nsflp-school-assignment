"""
Analyse adaptative des valeurs beta.
Détecte le point de rupture où le compromis transport/ségrégation se dégrade,
identifie le beta optimal et génère un rapport.
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.preprocessing import MinMaxScaler
import warnings
from pathlib import Path

warnings.filterwarnings('ignore')

ROOT        = Path(__file__).resolve().parents[2]
OUTPUTS_AFF = ROOT / "outputs" / "affectations" / "lycees"
OUTPUTS_FIG = ROOT / "outputs" / "figures"
OUTPUTS_RAP = ROOT / "outputs" / "rapports"


class AnalyseurBetaAdaptatif:

    def __init__(self):
        self.df_results        = None
        self.seuil_degradation = 0.05
        self.beta_optimal      = None
        self.point_rupture     = None

    def charger_donnees(self):
        try:
            self.df_results = pd.read_csv(OUTPUTS_AFF / "variation_beta_results.csv")
            print(f"{len(self.df_results)} valeurs β chargées")
            return True
        except FileNotFoundError:
            print("Fichier variation_beta_results.csv manquant")
            return False

    def calculer_metriques_evolutives(self):
        df     = self.df_results.copy().sort_values('beta')
        scaler = MinMaxScaler()
        df['transport_norm']   = scaler.fit_transform(df[['transport_cost']])
        df['segregation_norm'] = scaler.fit_transform(df[['segregation_cost']])
        df['compromis']        = df['transport_norm'] * 0.3 + df['segregation_norm'] * 0.7
        df['efficacite_marginale']  = np.nan
        df['degradation_compromis'] = np.nan
        df['ratio_cout_benefice']   = np.nan

        for i in range(1, len(df)):
            delta_beta       = df.iloc[i]['beta'] - df.iloc[i-1]['beta']
            delta_segregation = df.iloc[i-1]['segregation_cost'] - df.iloc[i]['segregation_cost']
            delta_transport   = df.iloc[i]['transport_cost']     - df.iloc[i-1]['transport_cost']

            if delta_beta > 0:
                df.iloc[i, df.columns.get_loc('efficacite_marginale')] = delta_segregation / delta_beta

            cp = df.iloc[i-1]['compromis']
            ca = df.iloc[i]['compromis']
            if cp != 0:
                df.iloc[i, df.columns.get_loc('degradation_compromis')] = (ca - cp) / cp

            if delta_segregation > 0:
                df.iloc[i, df.columns.get_loc('ratio_cout_benefice')] = delta_transport / delta_segregation
            elif delta_transport > 0:
                df.iloc[i, df.columns.get_loc('ratio_cout_benefice')] = float('inf')
            else:
                df.iloc[i, df.columns.get_loc('ratio_cout_benefice')] = 0

        df['acceleration_degradation'] = df['degradation_compromis'].diff()
        self.df_results = df

    def detecter_point_rupture(self):
        df = self.df_results
        criteres = {'efficacite_marginale': [], 'degradation_compromis': [],
                    'ratio_cout_benefice': [], 'acceleration': []}

        print("DÉTECTION DU POINT DE RUPTURE")
        print("=" * 40)

        for i, row in df.iterrows():
            beta = row['beta']
            if not pd.isna(row['efficacite_marginale']) and row['efficacite_marginale'] < 0.001:
                criteres['efficacite_marginale'].append(beta)
                print(f"  β={beta}: Efficacité marginale faible ({row['efficacite_marginale']:.4f})")
            if not pd.isna(row['degradation_compromis']) and row['degradation_compromis'] > self.seuil_degradation:
                criteres['degradation_compromis'].append(beta)
                print(f"  β={beta}: Dégradation compromis ({row['degradation_compromis']:.3f})")
            if not pd.isna(row['ratio_cout_benefice']) and row['ratio_cout_benefice'] > 10000:
                criteres['ratio_cout_benefice'].append(beta)
                print(f"  β={beta}: Ratio coût/bénéfice explosé ({row['ratio_cout_benefice']:.0f})")
            if not pd.isna(row['acceleration_degradation']) and row['acceleration_degradation'] > 0.1:
                criteres['acceleration'].append(beta)
                print(f"  β={beta}: Accélération dégradation ({row['acceleration_degradation']:.3f})")

        tous = [b for pts in criteres.values() for b in pts]
        if tous:
            self.point_rupture = min(tous)
            print(f"\nPOINT DE RUPTURE DÉTECTÉ: β = {self.point_rupture}")
        else:
            print("\nAucun point de rupture détecté dans la plage testée")
        return criteres

    def identifier_beta_optimal(self):
        df = self.df_results
        candidates = df[df['beta'] < self.point_rupture] if self.point_rupture else df
        if len(candidates) == 0:
            self.beta_optimal = df.iloc[0]['beta']
            return
        self.beta_optimal = candidates.loc[candidates['compromis'].idxmin(), 'beta']
        row = df[df['beta'] == self.beta_optimal].iloc[0]
        print(f"\nβ OPTIMAL: {self.beta_optimal}")
        print(f"  Transport: {row['transport_cost']:.2f}")
        print(f"  Ségrégation: {row['segregation_cost']:.4f}")
        print(f"  Compromis: {row['compromis']:.3f}")

    def recommander_plage_beta(self):
        if self.beta_optimal is None:
            return None
        marge    = max(10, self.beta_optimal * 0.2)
        beta_min = max(0, self.beta_optimal - marge)
        beta_max = self.beta_optimal + marge
        if self.point_rupture:
            beta_max = min(beta_max, self.point_rupture - 10)
        print(f"\nPLAGE RECOMMANDÉE: β ∈ [{beta_min:.0f}, {beta_max:.0f}]")
        return beta_min, beta_max

    def creer_visualisations(self):
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle('Analyse Adaptative - Détection du Point de Rupture', fontsize=16, fontweight='bold')
        df = self.df_results

        ax1 = axes[0, 0]
        ax1.plot(df['beta'], df['compromis'], 'b-o', linewidth=2, markersize=8)
        if self.beta_optimal is not None:
            ax1.axvline(x=self.beta_optimal, color='green', linestyle='--', linewidth=2,
                        label=f'β optimal = {self.beta_optimal}')
        if self.point_rupture:
            ax1.axvline(x=self.point_rupture, color='red', linestyle='--', linewidth=2,
                        label=f'Rupture = {self.point_rupture}')
            ax1.axvspan(self.point_rupture, df['beta'].max(), alpha=0.3, color='red', label='Zone dégradée')
        ax1.set_title('Évolution du Compromis'); ax1.legend(); ax1.grid(True, alpha=0.3)

        ax2 = axes[0, 1]
        mask = ~pd.isna(df['efficacite_marginale'])
        if mask.any():
            ax2.plot(df.loc[mask, 'beta'], df.loc[mask, 'efficacite_marginale'], 'r-s', linewidth=2)
            ax2.axhline(y=0.001, color='orange', linestyle='--', alpha=0.7, label='Seuil critique')
        ax2.set_title('Efficacité Marginale'); ax2.legend(); ax2.grid(True, alpha=0.3)

        ax3 = axes[1, 0]
        mask = ~pd.isna(df['degradation_compromis'])
        if mask.any():
            ax3.plot(df.loc[mask, 'beta'], df.loc[mask, 'degradation_compromis'], 'g-^', linewidth=2)
            ax3.axhline(y=self.seuil_degradation, color='red', linestyle='--',
                        label=f'Seuil = {self.seuil_degradation}')
        ax3.set_title('Dégradation du Compromis'); ax3.legend(); ax3.grid(True, alpha=0.3)

        ax4 = axes[1, 1]
        mask = (~pd.isna(df['ratio_cout_benefice'])) & \
               (df['ratio_cout_benefice'] != float('inf')) & \
               (df['ratio_cout_benefice'] < 100000)
        if mask.any():
            ax4.plot(df.loc[mask, 'beta'], df.loc[mask, 'ratio_cout_benefice'], 'purple', marker='D', linewidth=2)
            ax4.axhline(y=10000, color='red', linestyle='--', label='Seuil critique')
            ax4.set_yscale('log')
        ax4.set_title('Ratio Coût/Bénéfice (log)'); ax4.legend(); ax4.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(str(OUTPUTS_FIG / 'analyse_beta_adaptative.png'), dpi=300, bbox_inches='tight')
        plt.close()
        print("Visualisations sauvegardées.")

    def generer_rapport(self):
        plage = self.recommander_plage_beta()
        row_opt  = self.df_results[self.df_results['beta'] == self.beta_optimal].iloc[0]
        row_base = self.df_results.iloc[0]
        eff_text = f"{row_opt['efficacite_marginale']:.4f}" \
                   if not pd.isna(row_opt['efficacite_marginale']) else "N/A"

        rapport = f"""# ANALYSE ADAPTATIVE DES VALEURS β

## RÉSULTATS

**β Optimal : {self.beta_optimal}**
{f"**Point de Rupture : β = {self.point_rupture}**" if self.point_rupture else "**Aucun point de rupture détecté**"}

## PERFORMANCE DU β OPTIMAL

- Coût Transport : {row_opt['transport_cost']:.2f} (+{((row_opt['transport_cost']-row_base['transport_cost'])/row_base['transport_cost']*100):.1f}%)
- Coût Ségrégation : {row_opt['segregation_cost']:.4f} ({((row_base['segregation_cost']-row_opt['segregation_cost'])/row_base['segregation_cost']*100):.1f}% réduction)
- Score Compromis : {row_opt['compromis']:.3f}
- Efficacité Marginale : {eff_text}
"""
        if plage:
            rapport += f"\n## PLAGE RECOMMANDÉE\n**β ∈ [{plage[0]:.0f}, {plage[1]:.0f}]**\n"

        if self.point_rupture:
            rapport += f"""
## POINT DE RUPTURE

À partir de β = {self.point_rupture}, les performances se dégradent :
- Efficacité marginale < 0.001
- Dégradation du compromis > {self.seuil_degradation}
- Ratio coût/bénéfice explosé

**Recommandation : utiliser β = {self.beta_optimal}**
"""

        with open(OUTPUTS_RAP / "rapport_beta_adaptatif.md", "w", encoding="utf-8") as f:
            f.write(rapport)
        print("Rapport adaptatif sauvegardé.")

    def analyser(self):
        if not self.charger_donnees():
            return None
        self.calculer_metriques_evolutives()
        criteres = self.detecter_point_rupture()
        self.identifier_beta_optimal()
        self.recommander_plage_beta()
        self.creer_visualisations()
        self.generer_rapport()
        print(f"\nβ OPTIMAL: {self.beta_optimal}")
        if self.point_rupture:
            print(f"POINT DE RUPTURE: β = {self.point_rupture}")
        return {"beta_optimal": self.beta_optimal, "point_rupture": self.point_rupture}


def main():
    analyseur = AnalyseurBetaAdaptatif()
    choix = input("Seuil de dégradation (défaut 0.05 = 5%) : ")
    if choix and choix.replace('.', '').isdigit():
        analyseur.seuil_degradation = float(choix)
    analyseur.analyser()


if __name__ == "__main__":
    main()
