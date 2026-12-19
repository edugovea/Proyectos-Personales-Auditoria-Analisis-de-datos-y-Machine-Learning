"""
Recalcula las cifras publicadas en el informe del P4 y las compara con lo publicado.

Uso, desde la carpeta del proyecto:
    python scripts/verificar_cifras.py

Cada cifra se imprime como OK o DIFIERE. Si alguna difiere, el script termina
con error (código 1). Tarda unos segundos (unos 10 en una notebook común):
entrena el modelo 12 veces (la partición original, la misma sin pesos de clase y
10 particiones agrupadas por texto).

No cubre las cifras de BERTimbau: salen de notebooks/02_bertimbau.ipynb, que necesita GPU.
"""
import math
import os
import sys

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, precision_recall_curve,
                             precision_score, recall_score)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline

CARPETA = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(CARPETA, "..", "data", "raw", "olist_order_reviews_dataset.csv")

fallas = []


def controlar(nombre, obtenido, publicado):
    """Compara una cifra recalculada con la publicada y registra si difiere."""
    ok = obtenido == publicado
    print(f"[{'OK' if ok else 'DIFIERE'}] {nombre}: {obtenido} (publicado: {publicado})")
    if not ok:
        fallas.append(nombre)


def nuevo_modelo(pesos="balanced"):
    """El mismo pipeline del notebook (celda del modelo base).

    pesos=None lo entrena sin ponderar las clases, como se entrenó BERTimbau.
    """
    return Pipeline([
        ("tfidf", TfidfVectorizer(min_df=5, ngram_range=(1, 2))),
        ("clf", LogisticRegression(max_iter=1000, class_weight=pesos)),
    ])


def cargar_resenas():
    """Mismo filtrado que el notebook: con texto, sin 3 estrellas, etiqueta binaria."""
    ruta = RAW
    if not os.path.exists(ruta):
        import kagglehub
        ruta = os.path.join(kagglehub.dataset_download("olistbr/brazilian-ecommerce"),
                            "olist_order_reviews_dataset.csv")
    df = pd.read_csv(ruta)
    txt = df[df["review_comment_message"].notna()].copy()
    txt = txt[txt["review_score"] != 3].copy()
    txt["sentimiento"] = (txt["review_score"] >= 4).astype(int)
    return txt


def main():
    txt = cargar_resenas()
    X, y = txt["review_comment_message"], txt["sentimiento"]
    controlar("Reseñas utilizables", len(txt), 37420)

    # 1) Modelo base: misma partición que el notebook
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    base = nuevo_modelo().fit(X_train, y_train)
    y_pred = base.predict(X_test)
    acc_base = accuracy_score(y_test, y_pred)
    controlar("Matriz de confusión", confusion_matrix(y_test, y_pred).tolist(),
              [[2058, 120], [436, 4870]])
    controlar("Errores en test", int((y_test != y_pred).sum()), 556)

    # A igual precisión que BERTimbau (0,91), cuántas quejas detecta el modelo lineal
    precision, recall, _ = precision_recall_curve(y_test == 0, base.predict_proba(X_test)[:, 0])
    controlar("Recall de la clase negativa con precision 0,91",
              round(recall[precision >= 0.91].max(), 2), 0.78)

    # Sin pesos de clase, para comparar con BERTimbau en igualdad de condiciones
    y_sin = nuevo_modelo(pesos=None).fit(X_train, y_train).predict(X_test)
    controlar("Sin pesos: recall, precision (clase negativa) y errores",
              (round(recall_score(y_test, y_sin, pos_label=0), 2),
               round(precision_score(y_test, y_sin, pos_label=0), 2),
               int((y_test != y_sin).sum())),
              (0.87, 0.88, 542))

    # 2) Ruido de etiqueta verificable: el mismo texto exacto con estrellas opuestas
    por_texto = txt.groupby("review_comment_message")["sentimiento"].agg(["nunique", "size", "sum"])
    contradictorios = por_texto[por_texto["nunique"] > 1]
    positivas = contradictorios["sum"]
    negativas = contradictorios["size"] - contradictorios["sum"]
    controlar("Textos idénticos con estrellas opuestas", len(contradictorios), 63)
    controlar("Reseñas con esos textos", int(contradictorios["size"].sum()), 1284)
    controlar("Reseñas en minoría dentro de su texto", int(pd.concat([positivas, negativas], axis=1).min(axis=1).sum()), 83)
    errores = X_test[(y_test != y_pred).values]
    controlar("Errores sobre esos textos", int(errores.isin(contradictorios.index).sum()), 14)

    # 3) Leakage: textos del test que también están, idénticos, en entrenamiento
    controlar("Test repetido en entrenamiento (%)", round(X_test.isin(set(X_train)).mean() * 100, 1), 13.8)

    # Partición agrupada: ningún texto (en minúsculas) queda a la vez en train y test
    grupos = X.str.lower().str.strip()
    accs = []
    for semilla in range(10):
        idx_train, idx_test = next(
            GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=semilla).split(X, y, grupos)
        )
        modelo = nuevo_modelo().fit(X.iloc[idx_train], y.iloc[idx_train])
        accs.append(accuracy_score(y.iloc[idx_test], modelo.predict(X.iloc[idx_test])))
    media = sum(accs) / len(accs)
    print(f"      Partición agrupada, 10 semillas: accuracy {min(accs):.3f} a {max(accs):.3f} "
          f"(media {media:.3f}; partición original {acc_base:.3f})")
    controlar("Los textos repetidos no inflan el accuracy (diferencia < 0,01)",
              abs(media - acc_base) < 0.01, True)

    # 4) Intervalo de confianza de la muestra manual: 9 de 30 errores son límites del dato
    k, n, z = 9, 30, 1.96
    p = k / n
    centro = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    margen = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    controlar("IC 95% de 9/30 (Wilson, %)", (round((centro - margen) * 100), round((centro + margen) * 100)), (17, 48))

    print()
    if fallas:
        print(f"{len(fallas)} cifra(s) no coinciden: {', '.join(fallas)}")
        sys.exit(1)
    print("Todas las cifras del informe coinciden con el recálculo.")


if __name__ == "__main__":
    main()
