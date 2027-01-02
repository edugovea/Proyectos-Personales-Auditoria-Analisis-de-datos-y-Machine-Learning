# Informe de resultados — Clasificador de sentimiento (Olist)

**Proyecto 4** · Continuación del Proyecto 2 sobre el dataset Olist
**Modelo base:** TF-IDF (unigramas y bigramas, `min_df=5`) + Regresión logística (`class_weight='balanced'`)
**Modelo de comparación:** BERTimbau base (`neuralmind/bert-base-portuguese-cased`) con fine-tuning de 2 épocas
**Fecha:** julio 2026 (BERTimbau re-ejecutado en diciembre 2026)

---

## 1. Contexto y objetivo

Clasificar las reseñas de clientes de Olist, en portugués brasileño, en
**positivas (4-5★)** y **negativas (1-2★)**, usando el puntaje de estrellas como etiqueta.
De las 99.224 reseñas del dataset, 40.977 tienen texto; al descartar las neutrales (3★)
quedan **37.420**, que son las que usa el modelo.

El objetivo de negocio no es maximizar el accuracy sino **detectar tempranamente los
comentarios críticos**: se prioriza el recall de la clase negativa.

## 2. Resultados del modelo base

| Métrica | Valor |
|---|---|
| Accuracy del baseline (siempre "positivo") | 0.709 |
| Accuracy del modelo | **0.93** |
| Recall clase negativa | **0.94** |
| Precision clase negativa | 0.83 |
| F1 clase negativa | 0.88 |
| Recall clase positiva | 0.92 |
| Precision clase positiva | 0.98 |

Matriz de confusión (test, n=7.484):

|  | Pred. negativo | Pred. positivo |
|---|---|---|
| **Real negativo** (2.178) | 2.058 | 120 |
| **Real positivo** (5.306) | 436 | 4.870 |

**Lectura:** el modelo supera al baseline por 22 puntos y captura el 94% de las reseñas
negativas — solo 120 quejas de 2.178 pasan desapercibidas. El costo es un 17% de "falsas
alarmas" en la clase negativa (436 reseñas positivas marcadas como negativas), un
trade-off aceptable cuando revisar una falsa alarma es más barato que perder un reclamo.

### 2.1 Control de textos repetidos (*leakage*)

Muchas reseñas son textos cortos que se repiten ("Ótimo", "Bom"): el 16,8% de los textos
del test también aparece en entrenamiento, sin distinguir mayúsculas. Si eso inflara el resultado, el modelo estaría
"recordando" textos en lugar de generalizar. Para descartarlo se repitió el entrenamiento
con una **partición agrupada por texto** (ningún comentario, en minúsculas, queda a la vez
en entrenamiento y en prueba): con 10 semillas, el accuracy va de 0,921 a 0,935 (media
0,927; en la partición original, 0,926) y el recall de la clase negativa, de 0,928 a 0,949
(media 0,940; en la original, 0,945). Los textos repetidos no inflan el resultado del modelo
lineal. En BERTimbau no se midió.

## 3. Análisis de errores

Total de errores en test: **556** (7,4% del conjunto).

- **Falsas alarmas** (real positivo / predicho negativo): 436 — **78%**
- **Quejas no detectadas** (real negativo / predicho positivo): 120 — **22%**

Se categorizó una muestra aleatoria de 30 errores (`random_state=42`), con ayuda de
una IA para la lectura en portugués (ver limitaciones en la sección 5). Las citas de este informe
son fragmentos copiados tal cual, no siempre la reseña entera; `[…]` marca un corte en el medio:

| Patrón | Casos | % | Descripción |
|---|---|---|---|
| Reseña mixta / concesiva | 10 | 33% | Elogio + queja unidos por "mas", "porém", "apesar de", "só não dei nota máxima". El modelo lineal suma pesos de palabras positivas y negativas sin entender que la conjunción invierte o matiza lo que sigue. |
| Etiqueta ruidosa | 6 | 20% | El texto contradice al puntaje: "O produto ainda não chegou" con 4★, "O anel ficou apertado […] Como faço para trocar" con 4★. El cliente puntúa su satisfacción global o al vendedor, no lo que escribió. |
| Queja logística separada del producto | 5 | 17% | El cliente distingue entre la tienda y el correo ("Mais uma vez a empresa falida 'correios' falhou na entrega, prejudicando assim a loja e o cliente" — con 5★). El modelo no puede separar a quién va dirigida la queja. |
| Negatividad implícita | 4 | 13% | Quejas sin vocabulario negativo fuerte ("Toalhas super finas", "não sei se voltarei a usar esse site") o con palabras fuera del vocabulario TF-IDF ("Descosturou logo que abri o pacote"). |
| Neutral / sin opinión todavía | 2 | 7% | "Acabei de receber os dois cartuchos […], porém ainda nao testei". No hay sentimiento que clasificar. |
| Portugués coloquial / typos | 1 | 3% | "Olá BOM DIA Ñ recebir meus pididos" — "pididos" no está en el vocabulario del modelo y "Ñ" (por "não") se descarta por tener una sola letra. "recebir", en cambio, sí está. |
| Texto basura | 1 | 3% | "FBFHJJKLI\ZXDAd" — inclasificable para cualquier modelo. |
| Error genuino sin patrón | 1 | 3% | Reseña claramente positiva mal clasificada, probablemente por negaciones ("não fica com gosto"). |

### 3.1 Hallazgo principal: posibles límites del dato y de la etiqueta

Sumando etiquetas ruidosas, neutrales y texto basura, **en 9 de los 30 casos (30%) hay
posibles límites del dato, y no solo del modelo**: la etiqueta (estrellas) mide la
satisfacción global de la transacción, mientras el texto puede referirse solo a un aspecto
(el envío, el vendedor, una parte faltante). Es una estimación gruesa: con una muestra de 30,
el intervalo de confianza del 95% va de 17% a 48% (Wilson). Ese margen cubre el azar de la
muestra, no los errores al clasificar cada caso, que se hizo con ayuda de una IA y falta
que confirme una persona que lea portugués.

Hay además ruido de etiqueta que se puede verificar sin muestrear: **67 textos
aparecen con estrellas opuestas**, sin distinguir mayúsculas ni espacios en los bordes (por ejemplo, "Bom": 264 reseñas
positivas y 15 negativas). Suman 2.523 reseñas, de las cuales 85 (0,23% del total) contradicen
a la mayoría de su mismo texto. Otros 14 textos (30 reseñas) están empatados: no tienen mayoría.
Un modelo que dé siempre la misma respuesta al mismo texto se equivoca, como mínimo, en 100 de
esas 2.523 reseñas. Si además distingue mayúsculas y espacios en los bordes, el mínimo es 82. En el test,
18 de los 556 errores caen sobre esos textos: ninguna respuesta única acierta en todas sus reseñas.

Implicancia de auditoría: cualquier métrica reportada sobre este dataset tiene un piso
de error irreducible por ruido de etiquetado. Un accuracy de 100% no solo es imposible:
sería sospechoso.

### 3.2 Límite estructural del modelo lineal

El patrón dominante (reseñas mixtas, 33%) es exactamente el caso donde un modelo de
bolsa de palabras no puede mejorar: entender que "Chegou no prazo estipulado. **Porém**
veio faltando umas peças pequenas" es negativo requiere procesar el orden y la estructura de la frase,
no solo qué palabras contiene. Este es el argumento empírico para comparar contra un
transformer (BERTimbau), que sí modela contexto.

## 4. Comparación contra un transformer: BERTimbau

Para cuantificar el límite estructural del modelo lineal (sección 3.2), se realizó
fine-tuning de **BERTimbau** — un BERT pre-entrenado en portugués brasileño — sobre el
mismo split de entrenamiento (mismo `random_state`, comparación directa sobre el mismo
conjunto de test). El código y sus salidas están en
[`notebooks/02_bertimbau.ipynb`](../notebooks/02_bertimbau.ipynb).

El entrenamiento en GPU no es 100% determinista: la primera ejecución (julio 2026) dio
366 errores y la que está en el notebook (diciembre 2026), 365. Las cifras de esta sección
son las del notebook; los porcentajes y las métricas coinciden en las dos ejecuciones.

| Métrica | Lineal (TF-IDF + RL) | BERTimbau | Diferencia |
|---|---|---|---|
| Accuracy | 0.93 | **0.95** | +2 pts |
| F1 macro | 0.91 | **0.94** | +3 pts |
| Precision negativo | 0.83 | **0.91** | +8 pts |
| **Recall negativo** | **0.94** | 0.92 | **-2 pts** |
| Errores totales en test | 556 | 365 | -34% |

La comparación tiene una asimetría: el modelo lineal se entrenó con
`class_weight='balanced'`, que le da más peso a la clase negativa (minoritaria), y
BERTimbau se entrenó sin pesos. Cuánto influye en el recall está medido en la sección 4.2.

### 4.1 Qué resuelve el contexto (y qué no)

Sobre los 556 errores del modelo lineal:

- **BERTimbau resuelve 303 (54%).** La hipótesis es que el contexto ayuda sobre todo
  con las reseñas mixtas/concesivas, donde entender que "porém" invierte lo que sigue
  requiere procesar la estructura de la frase. **No se midió** qué tipo de reseñas
  resuelve: es una hipótesis, no un resultado.
- **253 errores (46%) persisten en ambos modelos.** Entre los 20 que muestra el notebook
  (sección 8; no es una muestra aleatoria) hay de todo: quejas con puntaje alto
  ("Recebi a máscara com trincas no acrílico frontal, como faço para reclamar?"), texto no informativo
  ("Sem comentários" etiquetado positivo) o basura, pero también reseñas mixtas que
  ninguno de los dos modelos resuelve ("Chegou no prazo estipulado. Porém veio
  faltando umas peças pequenas", etiquetada negativa). Cuando el texto y la etiqueta se
  contradicen, un modelo que lee el texto no puede acertar la etiqueta; pero no todo lo
  que persiste es ruido. Por eso estos casos (~3,4% del test) son un **techo
  aproximado** del ruido de etiquetado, observado con dos modelos, no una medición.
- **BERTimbau comete además 112 errores nuevos**, en reseñas que el modelo lineal
  acertaba. Por eso su total es 365 (253 que persisten + 112 nuevos) y no 253: mejorar
  en un tipo de reseña no garantiza no empeorar en otro.

### 4.2 A igual precisión, BERTimbau detecta más quejas

En la métrica que este proyecto prioriza, el **recall de la clase negativa** (no perderse
quejas), el modelo lineal parece levemente superior (0.94 vs 0.92). Pero los dos modelos no
están en el mismo punto: el lineal marca más reseñas como negativas, y por eso encuentra más
quejas y también da más falsas alarmas (precision 0.83 vs 0.91).

Para compararlos en igualdad de condiciones se movió el punto de corte del modelo lineal
hasta llegar a la precisión de BERTimbau:

| Modelo, con precision negativa de 0.91 | Recall negativo |
|---|---|
| Lineal con pesos, corte ajustado | 0.78 |
| BERTimbau | **0.92** |

Con la misma proporción de falsas alarmas, BERTimbau detecta 14 puntos más de quejas. El
corte se buscó sobre el mismo test, así que la cifra del lineal es la mejor posible para esa
precisión **en esta partición**.

Es una sola partición, y el resultado depende de cuál toca. En otras 10 al azar, el lineal
detectó entre el 79% y el 85% de las quejas con esa misma precisión (promedio 82%). BERTimbau no
se midió en esas otras, porque hay que volver a entrenarlo en GPU cada vez. La ventaja de 14
puntos es la de la partición publicada, que para el lineal fue peor que las otras 10. La ventaja
promedio no se conoce: puede ser menor, igual o mayor. También en esas 10 el corte se buscó sobre
el mismo test, lo que favorece al lineal.

La ventaja aparente del lineal **viene de la ponderación de clases, no del tipo de modelo**.
Se midió entrenando el mismo modelo lineal sin pesos:

| Modelo | Recall negativo | Precision negativo | Errores en test |
|---|---|---|---|
| Lineal con pesos (modelo base) | 0.94 | 0.83 | 556 |
| Lineal sin pesos | 0.87 | 0.88 | 542 |
| BERTimbau sin pesos | 0.92 | 0.91 | 365 |

Sin pesos en ninguno de los dos, BERTimbau supera al lineal también en recall. La
ponderación cambia falsas alarmas por quejas detectadas, que es lo que este proyecto
busca. **No se midió** BERTimbau con pesos ni con otro punto de corte: es posible que así
también supere al modelo base en recall.

Lo que puede inclinar la decisión hacia el lineal es el costo operativo: la regresión logística entrena en segundos en CPU;
BERTimbau requirió unos 5 minutos de entrenamiento en GPU (T4) y su inferencia es órdenes de magnitud más
lenta. Si hay GPU disponible, conviene BERTimbau. Si no la hay, o el volumen es muy alto, el
modelo lineal es defendible, sabiendo que su 0.94 de recall se paga con más falsas alarmas.

## 5. Limitaciones y sesgos

- **Etiquetado por estrellas:** proxy imperfecto del sentimiento del texto (ver 3.1).
- **Reseñas repetidas y vacías:** 281 de las 37.420 repiten la misma reseña en otro pedido, y 93
  de las 7.484 de prueba (1,2%) también están en entrenamiento. Otras 26 están en blanco
  (solo espacios o saltos de línea), 2 de ellas en la prueba. No se sacaron. Sin todas ellas, el recall medio del modelo lineal en 10
  particiones es 0,944, contra 0,941 con ellas. En BERTimbau no se midió.
- **Descarte de 3★:** simplifica el problema binario pero elimina justo los casos
  ambiguos; el modelo no está preparado para reseñas tibias.
- **Solo reseñas con texto:** la mayoría de las reseñas de Olist no tienen comentario;
  los resultados no generalizan al total de órdenes.
- **Dominio temporal y de plataforma:** e-commerce brasileño 2016-2018; el vocabulario
  y los patrones de queja pueden no transferirse a otros dominios.
- **Longitud truncada:** los comentarios están limitados a ~208 caracteres por la
  plataforma, lo que favorece reseñas telegráficas y ambiguas.
- **Análisis cualitativo hecho por un hablante no nativo:** el autor es hispanohablante
  sin dominio del portugués; la lectura y la categorización de los 30 errores se
  hicieron con ayuda de una IA. La muestra es chica (30 de 556), así que los
  porcentajes por patrón son indicativos, no estimaciones precisas. El accuracy y
  el recall no dependen de esto, porque las etiquetas provienen del puntaje del cliente;
  las proporciones por patrón y la lectura de los errores que persisten, sí.
  Validarlo en producción requeriría que un hablante nativo revise una muestra.

## 6. Conclusiones

1. El modelo base supera ampliamente al baseline (0.93 vs 0.71) y cumple el objetivo
   de negocio: detecta el 94% de las reseñas negativas.
2. En **9 de los 30 errores revisados hay posibles límites del dato o de la etiqueta**
   (30%, con un intervalo de confianza del 95% de 17% a 48%). En 6 el texto contradice a las
   estrellas, que miden satisfacción global cuando el texto puede referirse a un solo aspecto.
   Los otros 3 son reseñas sin opinión o texto sin sentido.
3. La comparación con BERTimbau es consistente con ambas hipótesis, aunque no las
   prueba: el contexto resuelve el 54% de los errores y el 46% restante persiste en los
   dos modelos probados. Entre los que persisten hay etiquetas ruidosas, pero también
   reseñas mixtas que ninguno resuelve.
4. **BERTimbau es el mejor modelo:** con la misma precisión (0.91) detecta el 92% de las
   quejas, contra el 78% del lineal. Es el resultado de una partición: en otras la ventaja puede
   ser distinta (ver 4.2). La razón para elegir el lineal es el costo (entrena
   en segundos y no necesita GPU), no la calidad de detección.

**Extensión posible:** re-etiquetar a mano una muestra para medir la concordancia
texto-estrellas y estimar con precisión la tasa de ruido de etiquetado.
