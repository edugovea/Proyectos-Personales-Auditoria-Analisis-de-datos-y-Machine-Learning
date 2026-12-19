# 🔎 05 - Monitor Normativo BOCBA

✅ **Estado:** funcional — motor de vigilancia, buscador por número de boletín y tablero web operativos, en evolución continua.

## Qué es

Herramienta de **vigilancia y búsqueda de normativa** publicada en el Boletín Oficial de la Ciudad de Buenos Aires (BOCBA), pensada desde la lógica del auditor: convierte publicaciones normativas dispersas en información consultable, filtrable y documentada, con un **criterio de relevancia explicable** orientado a auditoría, tecnología, datos y control interno.

En lugar de depender de buscadores con retraso de indexación, consulta la **API REST oficial del Boletín**, enumera los documentos que esa API informa para cada día, descarga los PDFs, extrae su texto y busca directamente sobre ese contenido.

El usuario de referencia es un **equipo legal / de control** que necesita una gacetilla diaria o semanal de novedades normativas: los criterios apuntan a leyes, designaciones de alto rango, cambios de estructura, informes finales de gestión y materias sensibles.

**Alcance:** **18 boletines** procesados en diciembre de 2026 con la configuración actual: 16 del 08/06 al 06/07/2026 (sin los del 18 al 23/06) y uno de 2024 y otro de 2025, que sirvieron para probar la búsqueda por número. La API informó 8.033 documentos para esas fechas y se leyeron todos. Hay 5.595 detecciones, que corresponden a **4.763 normas distintas**: algunas se publican en varios boletines (una, en 15), y el monitor las cuenta en cada uno. Las salidas tienen errores conocidos, detallados en [Limitaciones conocidas](#limitaciones-conocidas).

![Tablero del Monitor Normativo BOCBA: resultados con semáforo de relevancia, etiquetas y filtros](docs/app_resultados.png)

## Componentes

| Archivo | Qué hace |
|---|---|
| `monitor_bocba_v2.py` | **El motor.** Consulta la API por fecha o rango, descarga los PDFs en paralelo (con caché y reintentos), extrae texto con PyMuPDF, busca keywords/siglas/sinónimos y clasifica cada norma con la matriz de riesgo. Genera reporte JSON, informe ejecutivo PDF y gacetilla PDF, y archiva los PDFs de las normas detectadas. Omite automáticamente los días sin boletín propio (fines de semana/feriados). |
| `app.py` | **El tablero (Streamlit).** Pantalla de bienvenida, filtros por fecha (Hoy / Esta semana / Rango con calendario), relevancia, temas, palabra clave (filtra los resultados ya detectados; no busca en el texto completo del boletín) y N° de boletín; tabla tipo Excel (AgGrid) con badges, filtros por columna insensibles a tildes y selección de filas; KPIs, gráfico por día, detalle de menciones con página y contexto; descarga de CSV y de la gacetilla filtrada en PDF; y activación de la **automatización diaria** desde la propia interfaz (solo en Windows, con su Programador de tareas; el resto del tablero también funciona en Linux). Si una fecha está en varios reportes, muestra la corrida más nueva, salvo que haya leído menos que una anterior: en ese caso muestra la anterior y avisa. |
| `buscar_bocba.py` | **Búsqueda por número de boletín.** Deduce a qué fecha corresponde el número pedido y trae el boletín de ese día. Probado con boletines puntuales de 2024 y 2025; no siempre encuentra el número (ver [Limitaciones conocidas](#limitaciones-conocidas)). Analiza el boletín completo con el criterio del monitor o busca una palabra puntual; genera gacetilla PDF y, si se analiza el boletín completo, deja el reporte disponible para la app. |
| `robot.py` | El robot animado que acompaña la búsqueda de un boletín en el tablero: revuelve papeles mientras descarga, festeja si sale bien y se enoja si falla. Es un dibujo SVG, sin JavaScript. |
| `buscar_palabra.py` | Búsqueda rápida de una palabra o frase libre en el boletín de hoy (o una fecha dada), reutilizando caché y motor. |

## El criterio de relevancia: matriz de riesgo por materia

La decisión de diseño central del proyecto. En vez de depender solo del volumen de menciones (que convierte cualquier tanda de designaciones en falsa alarma), la clasificación parte del **piso de riesgo de la materia** — el tema define de dónde nace cada norma — y se ajusta con reglas y agravantes:

1. **Piso por materia** (editable en `PISOS`): datos personales, ciberseguridad, control interno, auditoría o transparencia *nacen* en ALTA; contrataciones, IA o sistemas en MEDIA; designaciones y ceses de rutina en BAJA.
2. **Reglas por tipo de norma:** si la norma fue detectada por algún término, las Leyes y las designaciones o renuncias de Director General "para arriba" pasan a ALTA. La regla mira el **cargo** y no el organismo: designar a una psicóloga *en* una Subsecretaría no es designar a un Subsecretario.
3. **Anti-boilerplate:** una materia de piso ALTA solo lo activa con mención *sustantiva* (el tema está en el sumario o se repite en el cuerpo) — una mención suelta suele ser cláusula estándar de contrato, no una norma *sobre* el tema. Hoy la regla no logra su objetivo, porque el puntaje suele devolver esas normas a ALTA.
4. **Agravantes acotados:** el score (materia sensible, mención en el cuerpo, cantidad, ubicación y más de un tema) puede subir la norma **un solo nivel**: de BAJA a MEDIA, y también de MEDIA a ALTA. Por eso hay normas que llegan a ALTA por puntaje y no por materia (ver [Limitaciones conocidas](#limitaciones-conocidas)). El score además ordena los resultados dentro de cada nivel.

El resultado es un criterio **explicable**: cada nivel se puede reconstruir a partir de la materia, las reglas y el puntaje. Todavía no está medido cuánto acierta: falta compararlo contra un conjunto de normas etiquetadas a mano.

## Stack técnico

* **Python** — requests, PyMuPDF (`fitz`), ReportLab, pandas
* **Streamlit** + **streamlit-aggrid** para el tablero (estilo visual basado en Obelisco V2, el sistema de diseño público del GCBA)
* Persistencia en **JSON + caché de texto** (decisión deliberada: simple, portable y auditable a esta escala; migrar a PostgreSQL es evolución posible, no necesidad actual)
* Automatización con el **Programador de tareas de Windows**

```powershell
py -m pip install -r requirements.txt
```

## Cómo se usa

```powershell
# El tablero web
py -m streamlit run app.py

# Vigilancia por fecha
py -X utf8 monitor_bocba_v2.py                          # boletín de hoy
py -X utf8 monitor_bocba_v2.py 24-06-2026               # fecha puntual
py -X utf8 monitor_bocba_v2.py 24-06-2026 01-07-2026    # rango (inclusive)

# Búsqueda por número de boletín
py -X utf8 buscar_bocba.py 7394                    # boletín completo
py -X utf8 buscar_bocba.py 6850 "obra publica"     # una palabra/frase en ese boletín

# Búsqueda de una palabra en el boletín de hoy
py -X utf8 buscar_palabra.py "datos personales"
```

Cada corrida deja en `reportes_bocba/` (carpeta local, excluida del repo): el reporte JSON que alimenta la app, los PDFs de salida, el caché de texto (que hace casi instantáneas las búsquedas repetidas) y copia de las normas detectadas.

La app arranca con una pantalla de bienvenida y el usuario decide qué buscar:

![Pantalla de bienvenida de la app](docs/app_bienvenida.png)

## Control de cobertura

"No pude revisar" y "revisé y no hay novedades" son resultados distintos, y el monitor los informa por separado. Cada corrida registra cuántos documentos detectó, cuántos analizó y cuáles no pudo leer. Si la API no responde, los PDF dicen que no se pudo consultar, el programa termina con código de error y no se pisa un reporte anterior que sí había funcionado. Si una corrida nueva lee menos que la anterior (porque fallaron descargas o porque la API listó menos documentos), se guarda en un archivo aparte, con la hora en el nombre, y el tablero sigue mostrando la mejor de cada fecha.

Las pruebas simulan esas fallas sin usar internet. También comprueban que el fragmento mostrado contenga el término detectado, que la regla de cargos altos acierte sobre 17 sumarios reales, que el tablero llegue al mismo nivel que el motor, que los PDF se generen con cualquier texto del Boletín y que el tablero abra sin el Programador de tareas:

```powershell
py -m unittest discover tests -v
```

## Salidas en PDF

Tres productos por corrida del motor — la **edición reducida** (solo relevancia ALTA, filtrada automáticamente; requiere revisión antes de circular), la **gacetilla completa** agrupada por organismo, y el **informe ejecutivo** con tablas por nivel:

<p align="center">
  <img src="docs/gacetilla_reducida.png" width="32%" alt="Edición reducida (solo ALTA)">
  <img src="docs/gacetilla_completa.png" width="32%" alt="Gacetilla completa agrupada por organismo">
  <img src="docs/informe_ejecutivo.png" width="32%" alt="Informe ejecutivo por nivel de relevancia">
</p>

## Limitaciones conocidas

Lo observado corresponde a los 18 boletines procesados. Las cantidades cuentan las 5.595 detecciones, incluidas las normas que se repiten de un boletín a otro.

**Qué puede faltar**

* **Normas sin términos vigilados:** la clasificación solo se aplica a lo que detecta la búsqueda. Una Ley que no contenga ninguno de los términos no aparece en los reportes.
* **Días con dos boletines:** a veces se publica una segunda edición el mismo día. El 02/07/2026 salieron el N° 7400 y el 7401, pero la consulta por fecha solo trae el primero: quedaron sin revisar los 2 decretos que están solo en el 7401. Es la única fecha con segunda edición entre las 18 procesadas.
* **Búsqueda por número:** como deduce la fecha, puede no encontrar un boletín que existe. Pasó con el 7401 y con el 7101.
* **Períodos largos:** se guardan los PDF de las normas detectadas, unos 93 MB por boletín en promedio. Un mes ocupa cerca de 2 GB y bajarlo por primera vez lleva más de una hora (estimado a partir de un boletín que tardó 4 minutos y medio). Una vez descargado, el tablero filtra en cerca de un segundo.
* **Documentos que no se pudieron leer:** si falla la descarga de una norma o de un anexo, o el archivo llega dañado, el monitor analiza lo que sí pudo leer y avisa qué falta en la consola, en los PDF y en el tablero. El faltante sigue sin revisarse hasta que se vuelva a procesar esa fecha, y la tarea diaria solo pide el boletín del día.
* **Anexos escaneados:** el monitor no lee texto dentro de imágenes. Avisa cuando un documento entero no tiene texto, pero no cuando la norma se lee bien y el escaneado es solo un anexo.

**Qué puede estar mal clasificado**

* **La regla anti-boilerplate no alcanza:** baja el piso de la norma, pero el puntaje suma por la misma materia y la vuelve a subir. Las 366 normas con una única mención de "datos personales" en el cuerpo quedaron en ALTA, casi siempre por una cláusula de contrato.
* **Exceso de ALTA por puntaje:** una norma de materia MEDIA sube a ALTA cuando llega a 6 puntos, aunque el tema sea de rutina. Por esta vía llegan 1.190 de las 1.363 ALTA (87%).
* **Cargos altos:** la regla depende de cómo está redactado el sumario (por ejemplo, "como Director General" o "titular de la Dirección General"). En las 5.595 detecciones se activa 4 veces y las 4 son correctas, pero una redacción distinta podría no detectarse.
* **Falsos positivos en "Renuncia / Cese":** la búsqueda ignora tildes y admite sufijos, así que el término "cesar" también detecta el nombre "César".

## Roadmap

* **Medición del criterio:** etiquetar a mano un conjunto de normas y medir aciertos y errores antes de ajustar la matriz.
* **Feedback del auditor:** botón en la app para marcar alertas como útiles/no útiles — construye el dataset etiquetado.
* **Clasificador ML** (TF-IDF + scikit-learn, o embeddings) entrenado con ese feedback, como módulo opcional con *fallback* a la matriz de reglas — la relevancia nunca deja de ser explicable.
* Búsqueda en vivo por palabra desde el tablero (por número de boletín ya está disponible).
* Ajuste continuo de la matriz de materias y del diccionario de organismos según el uso real.

## Transparencia: rol de la IA en este proyecto

Este proyecto fue desarrollado **con asistencia de IA** (Claude, de Anthropic), y no solo en la interfaz. El front-end, el CSS y el JavaScript de la tabla fueron escritos por IA, ya que no es mi especialidad. También participó en el motor, las pruebas automáticas, las correcciones y la documentación: los commits hechos con su ayuda lo indican en la firma. Las decisiones que definen la herramienta son propias: el enfoque de auditoría, la matriz de riesgo por materia, los criterios de relevancia, la selección de qué vigilar y la revisión de resultados sobre boletines reales. Lo documento porque la transparencia metodológica es parte del oficio de auditar.

## Aviso

Proyecto **personal, educativo y demostrativo**. No es una herramienta oficial del Gobierno de la Ciudad de Buenos Aires ni contiene información interna, reservada o confidencial. Toda la información proviene de fuentes públicas (la API pública del Boletín Oficial). La relevancia y el tipo de acto son inferidos automáticamente y requieren validación profesional.
