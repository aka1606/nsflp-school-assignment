"""
Génère une carte interactive Folium par valeur de beta et une page index HTML
permettant de naviguer entre les cartes depuis un navigateur.
"""
import pandas as pd
import folium
from folium.plugins import MarkerCluster
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS_AFF    = ROOT / "outputs" / "affectations" / "lycees"
OUTPUTS_CARTES = ROOT / "outputs" / "cartes" / "lycees_beta"

# ── Constantes ────────────────────────────────────────────────────────────────
LYCEES_COORD = {
    "Lycée René Char":          (43.946173, 4.854034),
    "Lycée Frédéric Mistral":   (43.946092, 4.800366),
    "Lycée Théodore Aubanel":   (43.952151, 4.812892),
    "Lycée Philippe-de-Girard": (43.925168, 4.806755),
}

LYCEE_COLORS = {
    "Lycée René Char":          "#FF0008",
    "Lycée Frédéric Mistral":   "#000000",
    "Lycée Théodore Aubanel":   "#00933D",
    "Lycée Philippe-de-Girard": "#46065F",
}

LYCEE_NOM_COMPLET = {
    "F. MISTRAL":   "Lycée Frédéric Mistral",
    "R. CHAR":      "Lycée René Char",
    "T. AUBANEL":   "Lycée Théodore Aubanel",
    "P. DE GIRARD": "Lycée Philippe-de-Girard",
}

BETAS = [0, 10, 50, 100, 500, 1000]


def generer_carte(beta, df_carreaux, df_resultats, with_metrics):
    m = folium.Map(location=[43.9493, 4.8055], zoom_start=13,
                   tiles="CartoDB positron", control_scale=True)

    for lycee, coord in LYCEES_COORD.items():
        folium.Marker(
            location=coord,
            popup=f'<div style="font-family:sans-serif;padding:5px;"><h4>{lycee}</h4></div>',
            icon=folium.Icon(icon="graduation-cap", prefix="fa", color="blue")
        ).add_to(m)

    filename = OUTPUTS_AFF / f"affectations_beta_{beta}.csv"
    try:
        df = pd.read_csv(filename)
    except FileNotFoundError:
        print(f"  Fichier affectations_beta_{beta}.csv introuvable, carte ignorée.")
        return

    if "lat" not in df.columns or "lon" not in df.columns:
        df = pd.merge(
            df, df_carreaux[["Idcar_200m", "lat", "lon", "adresse_approx"]],
            on="Idcar_200m", how="inner"
        )

    if "lycee" in df.columns:
        df["lycee"] = df["lycee"].replace(LYCEE_NOM_COMPLET)

    subtitle = ""
    if with_metrics and beta in df_resultats.index:
        transport   = df_resultats.loc[beta, "transport_cost"]
        segregation = df_resultats.loc[beta, "segregation_cost"]
        subtitle    = f"Transport: {transport:.0f} | Ségrégation: {segregation:.4f}"

    title_html = f"""
    <div style="position:fixed;top:10px;left:50%;transform:translateX(-50%);
                background:white;box-shadow:0 2px 10px rgba(0,0,0,.1);
                border-radius:8px;z-index:9999;padding:15px;text-align:center;
                font-family:'Segoe UI',sans-serif;max-width:80%;">
        <div style="font-size:18px;font-weight:600;color:#333;margin-bottom:5px;">
            Affectation scolaire | Beta = {beta}</div>
        <div style="font-size:14px;color:#666;">{subtitle}</div>
    </div>"""
    m.get_root().html.add_child(folium.Element(title_html))

    marker_cluster = MarkerCluster().add_to(m)
    print(f"  Ajout de {len(df)} carreaux")

    for _, row in df.iterrows():
        affectation   = row["lycee"]
        carreau_coord = (row["lat"], row["lon"])
        lycee_coord   = LYCEES_COORD.get(affectation)
        if not lycee_coord:
            continue

        color = LYCEE_COLORS.get(affectation, "#333333")

        folium.PolyLine(
            locations=[carreau_coord, lycee_coord],
            color=color, weight=1.2, opacity=0.4, dash_array="5,8"
        ).add_to(m)

        popup_text = f"""
        <div style="font-family:sans-serif;min-width:220px;padding:5px;">
            <h4 style="margin:5px 0;color:#333;border-bottom:1px solid #eee;padding-bottom:8px;">
                {affectation}</h4>
            <div style="margin:8px 0;">
                <strong>Adresse:</strong> {row.get("adresse_approx", "N/A")}</div>
            <div style="margin:8px 0;">
                <strong>Carreau:</strong>
                <span style="font-family:monospace;">{row["Idcar_200m"]}</span></div>
        </div>"""

        folium.CircleMarker(
            location=carreau_coord, radius=3.5,
            color=color, fill=True, fill_color=color, fill_opacity=0.8,
            popup=popup_text,
            tooltip=f"Affecté à: {affectation}"
        ).add_to(marker_cluster)

    legend_html = (
        '<div style="position:fixed;bottom:30px;left:20px;background:white;'
        'box-shadow:0 2px 10px rgba(0,0,0,.1);border-radius:8px;z-index:9999;'
        'padding:15px;font-family:sans-serif;">'
        '<div style="font-weight:600;font-size:14px;color:#333;margin-bottom:10px;'
        'border-bottom:1px solid #eee;padding-bottom:5px;">Lycées d\'Avignon</div>'
    )
    for lycee, color in LYCEE_COLORS.items():
        legend_html += (
            f'<div style="display:flex;align-items:center;margin-bottom:8px;">'
            f'<div style="background:{color};width:12px;height:12px;border-radius:50%;'
            f'margin-right:10px;"></div>'
            f'<div style="font-size:13px;color:#555;">{lycee}</div></div>'
        )
    legend_html += "</div>"
    m.get_root().html.add_child(folium.Element(legend_html))

    folium.plugins.Geocoder(collapsed=False, position="topleft", add_marker=True).add_to(m)

    carte_path = OUTPUTS_CARTES / "cartes_beta" / f"carte_beta_{beta}.html"
    m.save(str(carte_path))
    print(f"  Carte pour beta={beta} générée.")


def generer_index(df_resultats, with_metrics):
    index_html = """<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Simulation d'affectation scolaire à Avignon</title>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap">
    <style>
        :root {
            --primary: #3f51b5; --primary-light: #757de8;
            --text-primary: #212121; --text-secondary: #757575;
            --bg-light: #f5f5f5; --card-bg: #ffffff;
            --border: #e0e0e0; --shadow: 0 4px 6px rgba(0,0,0,.1);
        }
        * { margin:0; padding:0; box-sizing:border-box; }
        body { font-family:'Inter',sans-serif; background:var(--bg-light); color:var(--text-primary); }
        .container { max-width:1400px; margin:0 auto; padding:20px; }
        header { background:var(--primary); color:white; padding:20px 0; box-shadow:var(--shadow); }
        .header-content { display:flex; flex-direction:column; align-items:center;
                          max-width:1200px; margin:0 auto; padding:0 20px; }
        h1 { font-weight:600; font-size:2rem; margin-bottom:10px; text-align:center; }
        .subtitle { color:rgba(255,255,255,.85); text-align:center; max-width:800px; margin-bottom:30px; }
        .beta-nav { display:flex; justify-content:center; flex-wrap:wrap; gap:12px; margin-bottom:20px;
                    padding:20px; background:var(--card-bg); border-radius:8px; box-shadow:var(--shadow); }
        .beta-label { font-weight:500; margin-bottom:12px; width:100%; text-align:center; }
        .beta-button { padding:10px 20px; background:var(--card-bg); color:var(--text-primary);
                       border:1px solid var(--border); border-radius:50px; font-size:15px;
                       font-weight:500; cursor:pointer; transition:all .3s ease; }
        .beta-button:hover { background:var(--primary-light); color:white; transform:translateY(-2px); }
        .beta-button.active { background:var(--primary); color:white; border-color:var(--primary); }
        .map-container { width:100%; height:700px; border-radius:8px; overflow:hidden;
                         box-shadow:var(--shadow); margin-bottom:30px; border:1px solid var(--border); }
        .map-frame { width:100%; height:100%; border:none; }
        .metrics-section { background:var(--card-bg); border-radius:8px; padding:25px;
                           box-shadow:var(--shadow); margin-bottom:30px; }
        .section-title { font-size:1.4rem; font-weight:600; margin-bottom:20px;
                         display:flex; align-items:center; }
        .section-title::before { content:""; display:inline-block; width:4px; height:20px;
                                  background:var(--primary); margin-right:12px; border-radius:4px; }
        .metrics-table { width:100%; border-collapse:collapse; border-radius:4px; overflow:hidden; }
        .metrics-table th { background:var(--primary); color:white; padding:12px 15px; text-align:left; }
        .metrics-table td { padding:12px 15px; border-bottom:1px solid var(--border); }
        .metrics-table tr:nth-child(even) { background:rgba(0,0,0,.02); }
        .highlight { color:var(--primary); font-weight:500; }
        footer { background:white; padding:20px; text-align:center;
                 color:var(--text-secondary); font-size:.9rem; border-top:1px solid var(--border); }
    </style>
</head>
<body>
    <header>
        <div class="header-content">
            <h1>Simulation d'affectation scolaire à Avignon</h1>
            <p class="subtitle">
                Visualisation interactive de l'affectation des élèves aux lycées selon différentes
                valeurs du paramètre Beta (compromis entre distance et ségrégation sociale).
            </p>
        </div>
    </header>
    <div class="container">
        <div class="beta-nav">
            <div class="beta-label">Sélectionnez une valeur pour le paramètre Beta :</div>
"""
    for beta in BETAS:
        active = "active" if beta == BETAS[0] else ""
        index_html += f'            <button class="beta-button {active}" onclick="changeBeta({beta})">Beta = {beta}</button>\n'

    index_html += """        </div>
        <div class="map-container">
            <iframe id="map-frame" class="map-frame" src="cartes_beta/carte_beta_0.html"></iframe>
        </div>
"""
    if with_metrics:
        index_html += """        <div class="metrics-section">
            <h2 class="section-title">Résumé des résultats</h2>
            <table class="metrics-table">
                <thead>
                    <tr><th>Beta</th><th>Coût de Transport</th>
                        <th>Coût de Ségrégation</th><th>Objectif Total</th></tr>
                </thead>
                <tbody>
"""
        for beta in BETAS:
            if beta in df_resultats.index:
                transport   = df_resultats.loc[beta, "transport_cost"]
                segregation = df_resultats.loc[beta, "segregation_cost"]
                total       = df_resultats.loc[beta, "total_objective"] \
                              if "total_objective" in df_resultats.columns else "N/A"
                total_str   = f"{total:.2f}" if total != "N/A" else "N/A"
                index_html += (
                    f'                    <tr id="row-beta-{beta}">'
                    f'<td><span class="highlight">β = {beta}</span></td>'
                    f'<td>{transport:.2f}</td><td>{segregation:.4f}</td>'
                    f'<td>{total_str}</td></tr>\n'
                )
        index_html += "                </tbody>\n            </table>\n        </div>\n"

    index_html += """        <footer>
            Simulation basée sur l'optimisation du compromis entre distance et ségrégation
        </footer>
    </div>
    <script>
        function changeBeta(beta) {
            document.getElementById('map-frame').src = `cartes_beta/carte_beta_${beta}.html`;
            document.querySelectorAll('.beta-button').forEach(b => b.classList.remove('active'));
            document.querySelector(`.beta-button[onclick="changeBeta(${beta})"]`).classList.add('active');
            document.querySelectorAll('.metrics-table tbody tr').forEach(r => r.style.backgroundColor = '');
            const row = document.getElementById(`row-beta-${beta}`);
            if (row) row.style.backgroundColor = 'rgba(63,81,181,.08)';
            const frame = document.getElementById('map-frame');
            frame.style.opacity = '0.3';
            setTimeout(() => { frame.style.opacity = '1'; }, 300);
        }
        document.getElementById('map-frame').style.transition = 'opacity .3s ease';
    </script>
</body>
</html>
"""
    with open(OUTPUTS_CARTES / "index_cartes_beta.html", "w", encoding="utf-8") as f:
        f.write(index_html)
    print("\nPage index générée : outputs/cartes/lycees_beta/index_cartes_beta.html")


def main():
    OUTPUTS_CARTES.mkdir(parents=True, exist_ok=True)
    (OUTPUTS_CARTES / "cartes_beta").mkdir(exist_ok=True)

    df_carreaux = pd.read_csv(DATA_PROCESSED / "carreaux" / "carreaux_avec_adresses.csv")

    try:
        df_resultats = pd.read_csv(OUTPUTS_AFF / "variation_beta_results.csv")
        df_resultats.set_index("beta", inplace=True)
        with_metrics = True
    except FileNotFoundError:
        print("variation_beta_results.csv non trouvé — métriques désactivées.")
        df_resultats = None
        with_metrics = False

    for beta in BETAS:
        print(f"\n=== Génération de la carte pour beta = {beta} ===")
        try:
            generer_carte(beta, df_carreaux, df_resultats, with_metrics)
        except Exception as e:
            import traceback
            print(f"Erreur pour beta={beta}: {e}")
            traceback.print_exc()

    generer_index(df_resultats, with_metrics)


if __name__ == "__main__":
    main()
