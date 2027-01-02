"""
Recalcula las principales cifras de los datos y del modelo lineal del P4, y las compara
con los valores publicados, que están escritos en este archivo: si cambia el informe,
hay que actualizarlos acá.

Uso, desde la carpeta del proyecto:
    python scripts/verificar_cifras.py

Cada cifra se imprime como OK o DIFIERE. Si alguna difiere, el script termina
con error (código 1). Tarda menos de un minuto: entrena el modelo 32 veces (la
partición original, la misma sin pesos de clase, 10 particiones agrupadas por texto,
otras 10 al azar y esas 10 sin reseñas repetidas ni vacías).

No cubre las cifras de BERTimbau: salen de notebooks/02_bertimbau.ipynb, que necesita GPU.
Tampoco la clasificación de los 30 errores por patrón: se hizo leyéndolos, con ayuda de una IA.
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


def normalizar(textos):
    """Minúsculas y sin espacios en los bordes: para el modelo, "Bom" y "bom " son iguales."""
    return textos.str.lower().str.strip()


def rango(valores, decimales):
    """Mínimo, máximo y media, redondeados como se publican."""
    return tuple(round(float(v), decimales) for v in (min(valores), max(valores), sum(valores) / len(valores)))


def recall_a_precision(modelo, X, y, minima):
    """Cuántas quejas detecta el modelo si se le exige esa precisión."""
    precision, recall, _ = precision_recall_curve(y == 0, modelo.predict_proba(X)[:, 0])
    return recall[precision >= minima].max()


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
    controlar("Recall de la clase negativa con precision 0,91",
              round(float(recall_a_precision(base, X_test, y_test, 0.91)), 2), 0.78)

    # Sin pesos de clase, para comparar con BERTimbau en igualdad de condiciones
    y_sin = nuevo_modelo(pesos=None).fit(X_train, y_train).predict(X_test)
    controlar("Sin pesos: recall, precision (clase negativa) y errores",
              (round(recall_score(y_test, y_sin, pos_label=0), 2),
               round(precision_score(y_test, y_sin, pos_label=0), 2),
               int((y_test != y_sin).sum())),
              (0.87, 0.88, 542))

    # Las palabras que cita el informe: están o no en el vocabulario del modelo
    vocabulario = base.named_steps["tfidf"].vocabulary_
    controlar("En el vocabulario: recebir, pididos, ñ",
              tuple(palabra in vocabulario for palabra in ("recebir", "pididos", "ñ")), (True, False, False))

    # 2) Ruido de etiqueta verificable: el mismo texto con estrellas opuestas.
    #    Las reseñas en blanco no cuentan: no tienen texto que comparar.
    grupos = normalizar(X)
    vacias = grupos == ""
    por_texto = y[~vacias].groupby(grupos[~vacias]).agg(["nunique", "size", "sum"])
    contradictorios = por_texto[por_texto["nunique"] > 1]
    positivas = contradictorios["sum"]
    negativas = contradictorios["size"] - contradictorios["sum"]
    controlar("Textos repetidos con estrellas opuestas", len(contradictorios), 67)
    controlar("Reseñas con esos textos", int(contradictorios["size"].sum()), 2523)
    # En un empate no hay mayoría que contradecir: se cuenta aparte.
    menos_frecuentes = pd.concat([positivas, negativas], axis=1).min(axis=1)
    empatados = positivas == negativas
    controlar("Reseñas que contradicen a la mayoría de su mismo texto",
              int(menos_frecuentes[~empatados].sum()), 85)
    controlar("Textos empatados y sus reseñas",
              (int(empatados.sum()), int(contradictorios.loc[empatados, "size"].sum())), (14, 30))
    controlar("Errores mínimos con una sola respuesta por texto", int(menos_frecuentes.sum()), 100)
    exacto = y[~vacias].groupby(X[~vacias]).agg(["size", "sum"])
    controlar("Lo mismo, distinguiendo mayúsculas y espacios",
              int(exacto["sum"].combine(exacto["size"] - exacto["sum"], min).sum()), 82)
    controlar("\"Bom\": reseñas positivas y negativas",
              (int(positivas["bom"]), int(negativas["bom"])), (264, 15))
    errores = normalizar(X_test[(y_test != y_pred).values])
    controlar("Errores sobre esos textos", int(errores.isin(contradictorios.index).sum()), 18)

    # 3) Leakage: textos del test que también están (en minúsculas) en entrenamiento
    repetidos = grupos[X_test.index].isin(set(grupos[X_train.index])) & ~vacias[X_test.index]
    controlar("Test repetido en entrenamiento (%)", round(float(repetidos.mean()) * 100, 1), 16.8)

    # Partición agrupada: ningún texto (en minúsculas) queda a la vez en train y test
    accs, recalls = [], []
    for semilla in range(10):
        idx_train, idx_test = next(
            GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=semilla).split(X, y, grupos)
        )
        pred = nuevo_modelo().fit(X.iloc[idx_train], y.iloc[idx_train]).predict(X.iloc[idx_test])
        accs.append(accuracy_score(y.iloc[idx_test], pred))
        recalls.append(recall_score(y.iloc[idx_test], pred, pos_label=0))
    controlar("Partición agrupada, 10 semillas: accuracy mínimo, máximo y media",
              rango(accs, 3), (0.921, 0.935, 0.927))
    controlar("Partición agrupada, 10 semillas: recall mínimo, máximo y media",
              rango(recalls, 3), (0.928, 0.949, 0.94))
    controlar("Los textos repetidos no inflan el accuracy (diferencia < 0,01)",
              abs(sum(accs) / len(accs) - acc_base) < 0.01, True)
    controlar("Los textos repetidos no inflan el recall (diferencia < 0,01)",
              abs(sum(recalls) / len(recalls) - recall_score(y_test, y_pred, pos_label=0)) < 0.01, True)

    # 4) Otras 10 particiones al azar: cuánto depende el resultado de la partición
    ids = txt["review_id"]
    controlar("Reseñas que repiten el identificador de otra", int(ids.duplicated().sum()), 281)
    copias = txt[ids.duplicated(keep=False)].groupby("review_id")
    controlar("Son la misma reseña (texto y puntaje) en pedidos distintos",
              bool((copias["review_comment_message"].nunique() <= 1).all()
                   and (copias["review_score"].nunique() == 1).all()
                   and (copias["order_id"].nunique() == copias.size()).all()), True)
    controlar("Reseñas de prueba que también están en entrenamiento",
              int(ids[X_test.index].isin(set(ids[X_train.index])).sum()), 93)
    controlar("Reseñas en blanco: total, en la prueba y que además están repetidas",
              (int(vacias.sum()), int(vacias[X_test.index].sum()),
               int((vacias & ids.duplicated(keep=False)).sum())), (26, 2, 0))

    limpias = txt[~ids.duplicated() & ~vacias]
    exigidos, con, sin = [], [], []
    for semilla in range(10):
        for datos, destino in ((txt, con), (limpias, sin)):
            a, b, ya, yb = train_test_split(datos["review_comment_message"], datos["sentimiento"],
                                            test_size=0.2, random_state=semilla, stratify=datos["sentimiento"])
            modelo = nuevo_modelo().fit(a, ya)
            destino.append(recall_score(yb, modelo.predict(b), pos_label=0))
            if destino is con:
                exigidos.append(recall_a_precision(modelo, b, yb, 0.91))
    controlar("Con precision 0,91 en otras 10 particiones: recall mínimo, máximo y media",
              rango(exigidos, 2), (0.79, 0.85, 0.82))
    controlar("Recall medio de 10 particiones, con y sin reseñas repetidas o vacías",
              (rango(con, 3)[2], rango(sin, 3)[2]), (0.941, 0.944))

    # 5) Intervalo de confianza de la muestra manual: 9 de 30 errores con posibles límites del dato
    k, n, z = 9, 30, 1.96
    p = k / n
    centro = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    margen = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    controlar("IC 95% de 9/30 (Wilson, %)", (round((centro - margen) * 100), round((centro + margen) * 100)), (17, 48))

    print()
    if fallas:
        print(f"{len(fallas)} cifra(s) no coinciden: {', '.join(fallas)}")
        sys.exit(1)
    print("Todas las cifras recalculadas coinciden con las publicadas.")


if __name__ == "__main__":
    main()
