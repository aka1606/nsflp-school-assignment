"""
Comparaison avancée : affectation réelle vs affectation optimisée (beta=0).
Produit :
  - carte Folium interactive
  - graphiques matplotlib
  - rapport Markdown
"""
import pandas as pd
import numpy as np
from scipy.spatial.distance import cdist
import folium
from folium.plugins import MarkerCluster
import matplotlib.pyplot as plt
import json
from datetime import datetime
from pathlib import Path

ROOT       = Path(__file__).resolve().parents[2]
DATA_REF   = ROOT / "data" / "reference"
DATA_PROC  = ROOT / "data" / "processed"
OUTPUTS_AFF = ROOT / "outputs" / "affectations" / "lycees"
OUTPUTS_CARTES = ROOT / "outputs" / "cartes" / "comparaison"
OUTPUTS_FIG    = ROOT / "outputs" / "figures"
OUTPUTS_RAP    = ROOT / "outputs" / "rapports"


def comparer_affectations():
    try:
        df_reel     = pd.read_csv(DATA_REF  / "adresses_dans_avignon_10km.csv")
        df_optimise = pd.read_csv(OUTPUTS_AFF / "affectations_beta_0.csv")
        df_carreaux = pd.read_csv(DATA_PROC / "carreaux" / "carreaux_avec_adresses.csv")
        print("Fichiers chargés avec succès")
    except FileNotFoundError as e:
        print(f"Fichier manquant: {e}")
        return None

    lycees_config = {
        "Lycée René Char":          {"coord": (43.946173, 4.854034), "abbrev": "R. CHAR",     "color": "#E74C3C", "capacite_theorique": 400},
        "Lycée Frédéric Mistral":   {"coord": (43.946092, 4.800366), "abbrev": "F. MISTRAL",  "color": "#3498DB", "capacite_theorique": 500},
        "Lycée Théodore Aubanel":   {"coord": (43.952151, 4.812892), "abbrev": "T. AUBANEL",  "color": "#2ECC71", "capacite_theorique": 350},
        "Lycée Philippe-de-Girard": {"coord": (43.925168, 4.806755), "abbrev": "P. DE GIRARD","color": "#F39C12", "capacite_theorique": 450},
    }

    df_reel_clean = df_reel.dropna(subset=['Latitude', 'Longitude']).copy()

    coords_adresses = df_reel_clean[['Latitude', 'Longitude']].values
    coords_lycees   = np.array([c["coord"] for c in lycees_config.values()])
    noms_lycees     = list(lycees_config.keys())

    distances_lycees = cdist(coords_adresses, coords_lycees, 'euclidean')
    df_reel_clean['lycee_reel']           = [noms_lycees[i] for i in np.argmin(distances_lycees, axis=1)]
    df_reel_clean['distance_lycee_reel']  = np.min(distances_lycees, axis=1)

    coords_carreaux  = df_carreaux[['lat', 'lon']].values
    distances_carreaux = cdist(coords_adresses, coords_carreaux, 'euclidean')
    df_reel_clean['carreau_id']       = df_carreaux.iloc[np.argmin(distances_carreaux, axis=1)]['Idcar_200m'].values
    df_reel_clean['distance_carreau'] = np.min(distances_carreaux, axis=1)

    df_comp = pd.merge(df_reel_clean, df_optimise, left_on='carreau_id', right_on='Idcar_200m', how='inner')

    abbrev_to_nom = {c["abbrev"]: nom for nom, c in lycees_config.items()}
    df_comp['lycee_optimise'] = df_comp['lycee'].map(abbrev_to_nom)
    df_comp = df_comp.dropna(subset=['lycee_optimise'])

    df_comp['distance_lycee_optimise'] = [
        np.sqrt((r['Latitude'] - lycees_config[r['lycee_optimise']]["coord"][0])**2 +
                (r['Longitude'] - lycees_config[r['lycee_optimise']]["coord"][1])**2)
        for _, r in df_comp.iterrows()
    ]

    resultats = analyser(df_comp, lycees_config)
    creer_carte(df_comp, lycees_config)
    creer_graphiques(df_comp, lycees_config)
    generer_rapport(df_comp, lycees_config, resultats)
    return df_comp, resultats


def analyser(df_comp, lycees_config):
    total          = len(df_comp)
    concordances   = df_comp['lycee_reel'] == df_comp['lycee_optimise']
    taux           = concordances.mean() * 100
    repartition_r  = df_comp['lycee_reel'].value_counts().to_dict()
    repartition_o  = df_comp['lycee_optimise'].value_counts().to_dict()

    taux_occupation = {}
    for lycee, cfg in lycees_config.items():
        cap = cfg["capacite_theorique"]
        taux_occupation[lycee] = {
            "effectif_reel":    repartition_r.get(lycee, 0),
            "effectif_optimise":repartition_o.get(lycee, 0),
            "capacite": cap,
            "taux_reel":    (repartition_r.get(lycee, 0) / cap) * 100,
            "taux_optimise":(repartition_o.get(lycee, 0) / cap) * 100,
        }

    flux_migration = df_comp[df_comp['lycee_reel'] != df_comp['lycee_optimise']]
    flux_groupes   = flux_migration.groupby(['lycee_reel', 'lycee_optimise']).size() \
                                   .reset_index(name='count').sort_values('count', ascending=False)

    return {
        "total_adresses":         total,
        "taux_concordance":       taux,
        "repartition_reelle":     repartition_r,
        "repartition_optimisee":  repartition_o,
        "taux_occupation":        taux_occupation,
        "distance_moy_reelle":    df_comp['distance_lycee_reel'].mean(),
        "distance_moy_optimisee": df_comp['distance_lycee_optimise'].mean(),
        "flux_migration":         flux_groupes,
        "equilibre_reel":    np.std(list(repartition_r.values())) / np.mean(list(repartition_r.values())),
        "equilibre_optimise":np.std(list(repartition_o.values())) / np.mean(list(repartition_o.values())),
        "nb_migrations":     len(flux_migration),
    }


def creer_carte(df_comp, lycees_config):
    m = folium.Map(location=[43.9493, 4.8055], zoom_start=12,
                   tiles='OpenStreetMap', control_scale=True)

    for nom, cfg in lycees_config.items():
        eff_r = (df_comp['lycee_reel'] == nom).sum()
        eff_o = (df_comp['lycee_optimise'] == nom).sum()
        popup_html = f"""<div style="min-width:300px;font-family:Arial,sans-serif;">
            <h3 style="color:#2c3e50;margin-bottom:15px;">{nom}</h3>
            <p><b>Capacité théorique:</b> {cfg['capacite_theorique']}</p>
            <p><b>Affectation réelle:</b> {eff_r} ({eff_r/cfg['capacite_theorique']*100:.1f}%)</p>
            <p><b>Affectation optimisée:</b> {eff_o} ({eff_o/cfg['capacite_theorique']*100:.1f}%)</p>
            <p><b>Différence:</b> {eff_o-eff_r:+d}</p></div>"""
        folium.Marker(location=cfg["coord"], popup=popup_html,
                      icon=folium.Icon(color='darkblue', icon='graduation-cap', prefix='fa')).add_to(m)

    concordant_cluster = MarkerCluster(name="Affectations concordantes").add_to(m)
    different_cluster  = MarkerCluster(name="Affectations différentes").add_to(m)

    for _, row in df_comp.iterrows():
        same    = row['lycee_reel'] == row['lycee_optimise']
        color   = '#2ECC71' if same else '#E74C3C'
        status  = "Concordant" if same else "Différent"
        cluster = concordant_cluster if same else different_cluster

        popup_text = f"""<div style="min-width:350px;font-family:Arial,sans-serif;">
            <h4>{status}</h4>
            <p><b>Affectation réelle:</b> {row['lycee_reel']}</p>
            <p><b>Distance:</b> {row['distance_lycee_reel']:.4f}</p>
            <p><b>Affectation optimisée:</b> {row['lycee_optimise']}</p>
            <p><b>Distance:</b> {row['distance_lycee_optimise']:.4f}</p></div>"""

        folium.CircleMarker(
            location=[row['Latitude'], row['Longitude']],
            radius=4, color=color, fill=True, fill_opacity=0.8, popup=popup_text
        ).add_to(cluster)

    folium.LayerControl().add_to(m)
    out_path = OUTPUTS_CARTES / "carte_comparaison.html"
    m.save(str(out_path))
    print(f"Carte sauvegardée : {out_path}")


def creer_graphiques(df_comp, lycees_config):
    try:
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('Analyse Comparative des Affectations Scolaires', fontsize=16, fontweight='bold')
        lycees = list(lycees_config.keys())

        ax1 = axes[0, 0]
        eff_r = [df_comp[df_comp['lycee_reel'] == l].shape[0] for l in lycees]
        eff_o = [df_comp[df_comp['lycee_optimise'] == l].shape[0] for l in lycees]
        x, w = np.arange(len(lycees)), 0.35
        ax1.bar(x - w/2, eff_r, w, label='Réelle', alpha=0.8)
        ax1.bar(x + w/2, eff_o, w, label='Optimisée', alpha=0.8)
        ax1.set_title('Répartition des Effectifs')
        ax1.set_xticks(x); ax1.set_xticklabels([l.split(' ')[-1] for l in lycees], rotation=45)
        ax1.legend(); ax1.grid(True, alpha=0.3)

        ax2 = axes[0, 1]
        ax2.hist(df_comp['distance_lycee_reel'], bins=30, alpha=0.7, label='Réelle', color='blue')
        ax2.hist(df_comp['distance_lycee_optimise'], bins=30, alpha=0.7, label='Optimisée', color='red')
        ax2.set_title('Distribution des Distances')
        ax2.legend(); ax2.grid(True, alpha=0.3)

        ax3 = axes[1, 0]
        taux_r = [(df_comp[df_comp['lycee_reel'] == l].shape[0] / lycees_config[l]['capacite_theorique']) * 100 for l in lycees]
        taux_o = [(df_comp[df_comp['lycee_optimise'] == l].shape[0] / lycees_config[l]['capacite_theorique']) * 100 for l in lycees]
        ax3.bar(x - w/2, taux_r, w, label='Réel', alpha=0.8)
        ax3.bar(x + w/2, taux_o, w, label='Optimisé', alpha=0.8)
        ax3.axhline(y=100, color='red', linestyle='--', alpha=0.7, label='Capacité max')
        ax3.set_title("Taux d'Occupation"); ax3.set_xticks(x)
        ax3.set_xticklabels([l.split(' ')[-1] for l in lycees], rotation=45)
        ax3.legend(); ax3.grid(True, alpha=0.3)

        ax4 = axes[1, 1]
        flux = df_comp[df_comp['lycee_reel'] != df_comp['lycee_optimise']]
        flux_g = flux.groupby(['lycee_reel', 'lycee_optimise']).size().reset_index(name='count') \
                     .sort_values('count', ascending=False).head(8)
        labels = [f"{r['lycee_reel'].split(' ')[-1]}\n->\n{r['lycee_optimise'].split(' ')[-1]}"
                  for _, r in flux_g.iterrows()]
        ax4.bar(range(len(labels)), flux_g['count'], alpha=0.8)
        ax4.set_title('Principaux Flux de Migration')
        ax4.set_xticks(range(len(labels))); ax4.set_xticklabels(labels, rotation=45, ha='right')
        ax4.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(str(OUTPUTS_FIG / 'analyse_affectations.png'), dpi=300, bbox_inches='tight')
        plt.close()
        print("Graphiques sauvegardés.")
    except Exception as e:
        print(f"Erreur graphiques: {e}")


def generer_rapport(df_comp, lycees_config, resultats):
    taux  = resultats["taux_concordance"]
    total = resultats["total_adresses"]
    nb_m  = resultats["nb_migrations"]
    date  = datetime.now().strftime("%d/%m/%Y à %H:%M")

    rapport = f"""# RAPPORT D'ANALYSE COMPARATIVE
## Système d'Affectation Scolaire - Avignon
**Date :** {date}

---

## RÉSUMÉ EXÉCUTIF

- **Total d'adresses analysées :** {total:,}
- **Taux de concordance :** {taux:.1f}%
- **Nombre de réaffectations :** {nb_m:,} ({nb_m/total*100:.1f}%)
- **Impact sur les distances :** {((resultats['distance_moy_optimisee'] - resultats['distance_moy_reelle'])/resultats['distance_moy_reelle']*100):+.1f}%

---

## RÉPARTITION DES EFFECTIFS

| Lycée | Réelle | Optimisée | Différence | Capacité | Taux |
|-------|--------|-----------|------------|----------|------|"""

    for lycee, cfg in lycees_config.items():
        eff_r = resultats["repartition_reelle"].get(lycee, 0)
        eff_o = resultats["repartition_optimisee"].get(lycee, 0)
        taux_o = (eff_o / cfg["capacite_theorique"]) * 100
        rapport += f"\n| {lycee} | {eff_r} | {eff_o} | {eff_o-eff_r:+d} | {cfg['capacite_theorique']} | {taux_o:.1f}% |"

    rapport += f"""

---

## DISTANCES

- Distance moyenne réelle    : {resultats['distance_moy_reelle']:.4f}
- Distance moyenne optimisée : {resultats['distance_moy_optimisee']:.4f}
- Différence relative        : {((resultats['distance_moy_optimisee'] - resultats['distance_moy_reelle'])/resultats['distance_moy_reelle']*100):+.1f}%

---

*Rapport généré automatiquement*
"""

    with open(OUTPUTS_RAP / "rapport_analyse_comparative.md", "w", encoding="utf-8") as f:
        f.write(rapport)
    print("Rapport sauvegardé.")


def main():
    print("Analyse comparative des affectations scolaires")
    print("=" * 60)
    result = comparer_affectations()
    if result:
        df_comp, resultats = result
        print(f"\nANALYSE TERMINÉE")
        print(f"  {len(df_comp)} adresses analysées")
        print(f"  {resultats['taux_concordance']:.1f}% de concordance")


if __name__ == "__main__":
    main()
