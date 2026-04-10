"""
Génère une carte Folium de la sectorisation officielle d'Avignon :
chaque adresse est reliée à son lycée par une ligne colorée.
"""
import pandas as pd
import folium
from folium.plugins import MarkerCluster
from pathlib import Path

ROOT     = Path(__file__).resolve().parents[2]
DATA_REF = ROOT / "data" / "reference"
OUTPUTS  = ROOT / "outputs" / "cartes" / "sectorisation_reelle"

LYCEES_COORD = {
    "F. MISTRAL":   (43.946092, 4.800366),
    "R. CHAR":      (43.946173, 4.854034),
    "T. AUBANEL":   (43.952151, 4.812892),
    "P. DE GIRARD": (43.925168, 4.806755),
}

LYCEE_COLORS = {
    "F. MISTRAL":   "#377eb8",
    "R. CHAR":      "#e41a1c",
    "T. AUBANEL":   "#4daf4a",
    "P. DE GIRARD": "#984ea3",
}


def extraire_zone(adresse):
    if pd.isna(adresse):
        return None
    for zone in LYCEES_COORD:
        if zone in str(adresse):
            return zone
    return None


def main():
    OUTPUTS.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_REF / "adresses_dans_avignon_10km.csv")
    df["ZoneLycée"] = df["AdressePostale"].apply(extraire_zone)

    m = folium.Map(location=[43.9493, 4.8055], zoom_start=13, tiles="CartoDB positron")

    for lycee, coord in LYCEES_COORD.items():
        folium.Marker(
            location=coord,
            popup=f"<b>{lycee}</b>",
            icon=folium.Icon(color="blue", icon="graduation-cap", prefix="fa")
        ).add_to(m)

    marker_cluster = MarkerCluster().add_to(m)

    for _, row in df.iterrows():
        lat  = row["Latitude"]
        lon  = row["Longitude"]
        zone = row["ZoneLycée"]

        if pd.isna(lat) or pd.isna(lon) or zone not in LYCEES_COORD:
            continue

        color       = LYCEE_COLORS.get(zone, "black")
        lycee_coord = LYCEES_COORD[zone]

        folium.PolyLine(
            locations=[(lat, lon), lycee_coord],
            color=color, weight=2, opacity=0.7
        ).add_to(m)

        folium.CircleMarker(
            location=(lat, lon), radius=3,
            color=color, fill=True, fill_color=color, fill_opacity=0.8,
            popup=f"<b>Adresse :</b> {row['AdressePostale']}<br><b>Lycée :</b> {zone}"
        ).add_to(marker_cluster)

    legend_html = (
        "<div style='position:fixed;bottom:50px;left:50px;width:300px;"
        "background-color:white;border:2px solid grey;z-index:9999;"
        "font-size:12px;padding:10px;'><b>Légende</b><br>"
    )
    for lycee, color in LYCEE_COLORS.items():
        legend_html += (
            f'<i style="background:{color};width:10px;height:10px;'
            f'display:inline-block;margin-right:4px;"></i> {lycee}<br>'
        )
    legend_html += "</div>"
    m.get_root().html.add_child(folium.Element(legend_html))

    out_path = OUTPUTS / "carte_affectation_auto.html"
    m.save(str(out_path))
    print(f"Carte générée : {out_path}")


if __name__ == "__main__":
    main()
