"""
ACP + K-means (2 clusters) sur les IRIS d'Avignon.
Classe chaque quartier en profil "Riche" ou "Pauvre" selon la médiane des revenus,
génère un graphique de dispersion et sauvegarde le DataFrame enrichi.
"""
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

ROOT           = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS_FIG    = ROOT / "outputs" / "figures"


def main():
    OUTPUTS_FIG.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PROCESSED / "iris" / "iris_avignon_quartiers_nettoye.csv")

    df.replace(",", ".", regex=True, inplace=True)
    df.replace(["ns", "so", "nd"], np.nan, inplace=True)

    cols_numeriques = df.columns.difference(["IRIS", "nom_quartier"])
    df[cols_numeriques] = df[cols_numeriques].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(thresh=len(cols_numeriques) * 0.9)
    df.fillna(df.mean(numeric_only=True), inplace=True)

    X_scaled = StandardScaler().fit_transform(df[cols_numeriques])

    X_pca = PCA(n_components=2).fit_transform(X_scaled)

    kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
    df["Cluster"] = kmeans.fit_predict(X_pca)

    moyennes = df.groupby("Cluster")["DISP_MED21"].mean()
    df["Profil"] = df["Cluster"].map(
        {moyennes.idxmax(): "Riche", moyennes.idxmin(): "Pauvre"}
    )

    plt.figure(figsize=(10, 7))
    sns.scatterplot(x=X_pca[:, 0], y=X_pca[:, 1], hue=df["Profil"], palette="coolwarm")
    plt.xlabel("Composante Principale 1")
    plt.ylabel("Composante Principale 2")
    plt.title("ACP + K-means (2 groupes)")
    plt.legend(title="Profil")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUTPUTS_FIG / "acp_kmeans.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("Graphique sauvegardé dans outputs/figures/acp_kmeans.png")

    df.to_csv(DATA_PROCESSED / "iris" / "donnees_avec_profil.csv", index=False)
    print("Fichier donnees_avec_profil.csv sauvegardé.")


if __name__ == "__main__":
    main()
