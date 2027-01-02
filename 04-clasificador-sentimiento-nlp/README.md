# 💬 Clasificador de Sentimiento con NLP

✅ **Estado:** Completado

> **Continuación del Proyecto 2.** Sobre el mismo dataset **Olist**, este proyecto da el salto de la visualización descriptiva (BI) al modelado predictivo: del *qué pasó* al *qué dice el cliente*.

Construir un modelo de clasificación de sentimiento sobre las **reseñas de clientes de Olist** (37.420 reseñas en portugués: las que tienen texto, sin las de 3 estrellas, de un total de 99.224), clasificándolas en positivas y negativas mediante técnicas de procesamiento de lenguaje natural y machine learning supervisado.

El puntaje de estrellas de cada reseña provee la etiqueta (aprendizaje supervisado). El proyecto busca analizar texto no estructurado para identificar tempranamente fricciones en la experiencia del usuario, clasificar opiniones, detectar patrones de disconformidad y automatizar la categorización inicial de comentarios.

![Comparación en una partición de los datos: con la misma precisión, BERTimbau detecta el 92% de las quejas y el modelo lineal el 78%](reports/comparacion_modelos.png)

*Resultado de una sola partición, es decir, de una forma de separar los datos en entrenamiento y prueba (ver [Límites](#límites)).*

## Resultados

* **Modelo base (TF-IDF + regresión logística):** accuracy 0.93 (baseline: 0.71), con recall de 0.94 en la clase negativa — detecta el 94% de las quejas.
* **Comparación con BERTimbau (fine-tuning):** el transformer resuelve el 54% de los errores del modelo lineal y llega a accuracy 0.95, pero comete 112 errores nuevos y el 46% de los errores del lineal persiste en ambos modelos. Entre los que persisten hay etiquetas que contradicen al texto, pero también reseñas mixtas que ninguno resuelve: qué tipo de reseñas resuelve el contexto queda como hipótesis, no como medición. **BERTimbau es el mejor modelo:** con la misma precisión (0.91), detecta el 92% de las quejas y el lineal, el 78%. Esa ventaja se midió en una sola partición: en otras puede ser distinta (ver [Límites](#límites)). El recall de 0.94 del modelo base se logra marcando más reseñas como negativas, a cambio de más falsas alarmas (precisión 0.83). Lo que justifica elegir el lineal es el costo: entrena en segundos y no necesita GPU.
* **Análisis de errores (556 casos, muestra aleatoria de 30 categorizada con ayuda de una IA):** el patrón dominante son las reseñas mixtas (33%), seguidas por etiquetas ruidosas donde el texto contradice al puntaje (20%). Hallazgo central: en 9 de los 30 casos hay posibles límites del dato o de la etiqueta: 6 textos que contradicen a las estrellas, 2 reseñas sin opinión y 1 texto sin sentido. Es el 30% de la muestra; por ser tan chica, en el total de errores podría ir del 17% al 48% (intervalo de confianza del 95%). Falta que una persona que lea portugués confirme esa clasificación.

El detalle completo está en [`reports/informe_resultados.md`](reports/informe_resultados.md).

## Cómo funciona

El proyecto busca demostrar cómo las técnicas de NLP pueden transformar texto libre en información estructurada para apoyar decisiones de negocio, priorización de reclamos, monitoreo de satisfacción y detección temprana de riesgos operativos o reputacionales.

Desde un enfoque de auditor, el foco no está solo en entrenar un modelo ni en maximizar el accuracy, sino en el **análisis de errores**: agrupar las fallas del modelo por patrón (reseñas mixtas, etiquetas ruidosas, quejas sobre el envío) y documentar *dónde y por qué* un modelo lineal no las captura. También se documentan criterios de clasificación, calidad del dataset, limitaciones y sesgos.

### Etapas

1. **Selección de datos:** se usan solo las reseñas con texto y se descartan las de 3 estrellas, que no son claramente positivas ni negativas.
2. **Etiquetas:** 4 y 5 estrellas = positiva; 1 y 2 = negativa.
3. **Separación de los datos:** 80% para entrenar y 20% (7.484 reseñas) para evaluar, con la misma proporción de positivas y negativas en ambas partes.
4. **Modelo base:** TF-IDF convierte cada texto en números según sus palabras y pares de palabras, y una regresión logística aprende a clasificarlos. TF-IDF se ajusta solo con los datos de entrenamiento, para no filtrar información de la evaluación.
5. **Punto de comparación:** un modelo que siempre responde "positiva" acierta el 71%. Es el mínimo a superar.
6. **Análisis de errores:** se revisó una muestra aleatoria de 30 de los 556 errores y se agrupó por patrón.
7. **Comparación con BERTimbau:** un modelo de lenguaje preentrenado en portugués de Brasil, ajustado con los mismos datos de entrenamiento.

### Cómo se evaluó

Se midieron accuracy, precision, recall, F1-score y matriz de confusión. La métrica prioritaria es el **recall de la clase negativa**: de todas las quejas reales, cuántas detecta el modelo. Para este uso, perder un reclamo cuesta más que revisar una falsa alarma.

## Controles de calidad

* **Control de *leakage*** (que el modelo ya haya visto en el entrenamiento lo que después se le toma en la prueba): el 16,8% de los textos del test también aparece en entrenamiento, sin distinguir mayúsculas. Se repitió la medición 10 veces sin que ningún texto quedara en los dos lados: el accuracy queda entre 0,921 y 0,935 y el recall de las quejas entre 0,928 y 0,949. Los promedios (0,927 y 0,940) son casi iguales a los de la partición original (0,926 y 0,945): los textos repetidos no inflan el resultado del modelo lineal. En BERTimbau no se midió.
* **Cifras verificables:** `scripts/verificar_cifras.py` recalcula las principales cifras de los datos y del modelo lineal, y las compara con los valores publicados, que están anotados en el mismo script. Quedan afuera las de BERTimbau, que salen del notebook 02, y la clasificación de los 30 errores por patrón, que se hizo leyéndolos con ayuda de una IA.

## Límites

* **La etiqueta es aproximada:** las estrellas miden la satisfacción general, no siempre lo que dice el texto.
* **Sin reseñas de 3 estrellas:** el modelo no está preparado para opiniones tibias.
* **Análisis de errores indicativo:** el autor no habla portugués y la muestra es de 30 casos sobre 556, así que los porcentajes por patrón son orientativos.
* **La ventaja de BERTimbau sale de una sola partición:** en otras 10, y con la misma precisión, el lineal detectó entre el 79% y el 85% de las quejas (promedio 82%), contra el 78% de la publicada. BERTimbau no se midió en esas, así que no se sabe cuál es la diferencia promedio. En todas, el punto de corte del lineal se eligió mirando la prueba, lo que lo favorece.
* **Reseñas repetidas y vacías:** 281 de las 37.420 repiten la misma reseña en otro pedido, y 93 de las 7.484 de prueba también están en entrenamiento. Otras 26 están en blanco (solo espacios o saltos de línea). Sacándolas, el recall del modelo lineal casi no cambia: 0,944 contra 0,941 con ellas, promedio de 10 particiones. En BERTimbau no se midió.
* **No se midió** BERTimbau con ponderación de clases ni con otro punto de corte.
* **Extensión posible:** re-etiquetar a mano una muestra para estimar con precisión la tasa de ruido de etiquetado.

El detalle está en la sección 5 del [informe](reports/informe_resultados.md).

## Cómo reproducirlo

El notebook [`01_eda_modelo_base.ipynb`](notebooks/01_eda_modelo_base.ipynb) reproduce el modelo base y la muestra de errores. Usa una semilla fija (`random_state=42`) para que la separación de los datos y la muestra sean siempre las mismas.

**En Google Colab:** [abrir el notebook](https://colab.research.google.com/github/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/blob/main/04-clasificador-sentimiento-nlp/notebooks/01_eda_modelo_base.ipynb) y ejecutar todas las celdas. El dataset se descarga desde Kaggle.

**En la computadora,** desde la carpeta del proyecto:

1. Instalar las dependencias: `pip install -r requirements.txt`
2. Descargar el [dataset de Olist en Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) y guardar `olist_order_reviews_dataset.csv` en `data/raw/`. Los datos no se versionan en el repositorio.
3. Abrir el notebook: `jupyter notebook notebooks/01_eda_modelo_base.ipynb`
4. Verificar las principales cifras de los datos y del modelo lineal: `python scripts/verificar_cifras.py`. Las recalcula (matriz de confusión, textos con estrellas opuestas, control de *leakage*, intervalo de confianza de la muestra) y las compara con las publicadas. Si alguna no coincide, termina con error. Para regenerar el gráfico: `python scripts/grafico_comparacion.py`.

**Comparación con BERTimbau:** el notebook [`02_bertimbau.ipynb`](notebooks/02_bertimbau.ipynb) necesita GPU, así que conviene correrlo en Colab ([abrir en Colab](https://colab.research.google.com/github/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/blob/main/04-clasificador-sentimiento-nlp/notebooks/02_bertimbau.ipynb)) con *Entorno de ejecución → Cambiar tipo de entorno de ejecución → T4 GPU*. Antes de entrenar, el notebook controla que la partición sea la misma que la del notebook 01 (37.420 reseñas, 7.484 de prueba y 556 errores del modelo lineal). El entrenamiento tarda unos 5 minutos. El entrenamiento en GPU no es 100% determinista, así que una nueva ejecución puede diferir en unos pocos casos. El notebook instala la última versión de `transformers`; la ejecución publicada usó torch 2.14.1 y transformers 5.27.1.

## Herramientas y estructura

* Python, Pandas, NumPy
* Scikit-learn (TF-IDF y regresión logística)
* Matplotlib / Seaborn
* Jupyter Notebook / Google Colab
* Hugging Face Transformers (BERTimbau)

```text
04-clasificador-sentimiento-nlp/
├── notebooks/
│   ├── 01_eda_modelo_base.ipynb   # datos, modelo base y errores
│   └── 02_bertimbau.ipynb         # comparación con BERTimbau (requiere GPU)
├── reports/
│   ├── comparacion_modelos.png    # gráfico del comienzo
│   └── informe_resultados.md      # resultados, análisis y limitaciones
├── scripts/
│   ├── grafico_comparacion.py     # genera el gráfico
│   └── verificar_cifras.py        # recalcula las cifras del modelo lineal
├── README.md
└── requirements.txt
```
