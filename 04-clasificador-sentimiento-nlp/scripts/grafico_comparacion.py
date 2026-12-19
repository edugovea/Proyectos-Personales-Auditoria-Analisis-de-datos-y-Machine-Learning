"""
Genera reports/comparacion_modelos.png: el modelo lineal en todos sus puntos de corte
contra BERTimbau. Muestra que, con la misma precisión, BERTimbau detecta más quejas.

Uso, desde la carpeta del proyecto:
    python scripts/grafico_comparacion.py

El punto de BERTimbau sale de notebooks/02_bertimbau.ipynb, que necesita GPU.
"""
import os

import matplotlib
matplotlib.use("Agg")  # solo guarda la imagen: no abre ventanas
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import train_test_split

from verificar_cifras import CARPETA, cargar_resenas, nuevo_modelo

BERT_PRECISION, BERT_RECALL = 0.91, 0.92
AZUL, NARANJA, TINTA, GRIS, GRILLA = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"


def main():
    txt = cargar_resenas()
    X_train, X_test, y_train, y_test = train_test_split(
        txt["review_comment_message"], txt["sentimiento"],
        test_size=0.2, random_state=42, stratify=txt["sentimiento"])
    modelo = nuevo_modelo().fit(X_train, y_train)
    prob_queja = modelo.predict_proba(X_test)[:, 0]
    precision, recall, _ = precision_recall_curve(y_test == 0, prob_queja)

    quejas = y_test == 0
    avisos = modelo.predict(X_test) == 0
    usado = (100 * (avisos & quejas).sum() / quejas.sum(), 100 * (avisos & quejas).sum() / avisos.sum())
    igual = (100 * recall[precision >= BERT_PRECISION].max(), 100 * BERT_PRECISION)
    bert = (100 * BERT_RECALL, 100 * BERT_PRECISION)

    fig, ax = plt.subplots(figsize=(9, 5.4))
    ax.plot(100 * recall, 100 * precision, color=AZUL, linewidth=2, label="Modelo lineal, según el punto de corte")
    ax.plot([igual[0], bert[0]], [igual[1], bert[1]], color=GRIS, linewidth=1)
    estilo = dict(linestyle="none", marker="o", markersize=11, markeredgecolor="white", markeredgewidth=2, zorder=3)
    ax.plot(*zip(igual, usado), color=AZUL, **estilo)
    ax.plot(*bert, color=NARANJA, label="BERTimbau", **estilo)

    ax.annotate(f"Lineal con esa precisión:\ndetecta el {igual[0]:.0f}%", igual, (-12, -10),
                textcoords="offset points", ha="right", va="top", color=TINTA)
    ax.annotate(f"BERTimbau:\ndetecta el {bert[0]:.0f}%", bert, (10, 8),
                textcoords="offset points", color=TINTA)
    ax.annotate(f"Modelo base publicado:\ndetecta el {usado[0]:.0f}%, con más\nfalsas alarmas", usado, (-12, -10),
                textcoords="offset points", ha="right", va="top", color=TINTA)

    ax.set_xlim(60, 100)
    ax.set_ylim(70, 100)
    ax.xaxis.set_major_formatter("{x:.0f}%")
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.set_xlabel("Quejas detectadas (recall de la clase negativa)", color=GRIS)
    ax.set_ylabel("Avisos que eran quejas (precisión)", color=GRIS)
    ax.set_title("Con la misma precisión, BERTimbau detecta más quejas", loc="left", color=TINTA, fontsize=13, pad=12)
    ax.grid(color=GRILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=GRIS, length=0, pad=8)
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.legend(loc="lower left", frameon=False, labelcolor=GRIS)
    fig.savefig(os.path.join(CARPETA, "..", "reports", "comparacion_modelos.png"), dpi=150,
                bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main()
