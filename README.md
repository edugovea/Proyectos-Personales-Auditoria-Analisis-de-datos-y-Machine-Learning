<h1 align="center">Auditoría, Análisis de Datos y Machine Learning</h1>

<p align="center"><b>Audito datos y procesos con Python y SQL</b><br>Proyectos sobre ISO/IEC 27001 · Próximo objetivo: ISO/IEC 42001 (gestión de IA)</p>

<p align="center">
  <a href="#-proyectos">Proyectos</a> · <a href="#-uso-de-ia">Uso de IA</a> · <a href="https://www.linkedin.com/in/eduardo-luis-govea">LinkedIn</a> · <a href="https://public.tableau.com/app/profile/eduardo.govea">Tableau Public</a>
</p>

<p align="center">
  <a href="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/tests.yml"><img src="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
</p>

**Auditor de sistemas que aplica análisis de datos y machine learning, con el objetivo de especializarse en AI Assurance** (auditoría de sistemas de IA). Combino experiencia en control interno y calidad de datos con Python, SQL y herramientas de business intelligence.

Portfolio de proyectos de datos construido como una progresión deliberada: cada proyecto suma una capa de dificultad técnica sobre el anterior, partiendo del análisis descriptivo y avanzando hacia lo predictivo y la automatización.

El hilo conductor es mi perfil de auditor: en todos los proyectos, antes de modelar o visualizar, audito la integridad de los datos y documento qué se excluye, cuánto y por qué. **Estado declarado y evidencia no siempre coinciden — y eso se verifica, no se asume.**

> **In English:** portfolio of an IT auditor moving into data analytics and AI assurance. Five working projects and two in design. Start with [Project 3](03-auditoria-continua-iso27001/README.md), a continuous audit engine in PostgreSQL that maps access logs to ISO 27001 controls. Documentation is in Spanish.

## 🚀 Para empezar

<table>
<tr>
<td width="33%" valign="top">
<a href="03-auditoria-continua-iso27001/README.md"><img src="img/portada_p3.png" alt="Hallazgos por control ISO y por severidad"></a>
<h4><a href="03-auditoria-continua-iso27001/README.md">Auditoría continua ISO 27001</a></h4>
Un motor en PostgreSQL revisa registros de acceso simulados y guarda cada hallazgo con su evidencia y su control ISO.
</td>
<td width="33%" valign="top">
<a href="05-monitor-normativo-bocba/README.md"><img src="img/portada_p5.png" alt="Tablero del monitor con las normas detectadas"></a>
<h4><a href="05-monitor-normativo-bocba/README.md">Monitor del Boletín Oficial</a></h4>
Lee las normas que publica la Ciudad de Buenos Aires y explica por qué cada una puede importar.
</td>
<td width="33%" valign="top">
<a href="04-clasificador-sentimiento-nlp/README.md"><img src="img/portada_p4.png" alt="Comparación entre el modelo lineal y BERTimbau"></a>
<h4><a href="04-clasificador-sentimiento-nlp/README.md">Clasificador de reseñas</a></h4>
Compara dos modelos sobre 37.420 reseñas y analiza en qué se equivocan.
</td>
</tr>
</table>

**[Ver los siete proyectos →](#-proyectos)**

## 🧭 Ruta de aprendizaje y evolución técnica

| # | Proyecto | Foco | Salto técnico que incorpora | Estado |
|---|----------|------|------------------------------|--------|
| 1 | Ecommerce Customer Analytics | Análisis descriptivo + segmentación | SQL avanzado, RFM, K-Means no supervisado | ✅ Completado |
| 2 | Dashboard Logístico (Tableau) | Business Intelligence | Pipeline reproducible Python→Tableau, data storytelling | ✅ Completado |
| 3 | Auditoría Continua ISO 27001 | Ingeniería de datos + auditoría TI | PostgreSQL, SQL functions, trigger de inmutabilidad, pytest, Power BI | ✅ Completado |
| 4 | Clasificador de Sentimiento (PNL) | Machine Learning supervisado | TF-IDF, regresión logística, BERTimbau, análisis de errores | ✅ Completado |
| 5 | Monitor Normativo BOCBA | Automatización + procesamiento documental | Consumo de API pública, extracción de texto de PDFs (PyMuPDF), matriz de riesgo por materia, tablero Streamlit, automatización diaria, gacetillas PDF | ✅ Completado |
| 6 | Auditoría Continua de IA + Seguridad | AI Assurance + seguridad | AI assurance de un modelo ML (SHAP, drift, model card, fairness) + DevSecOps (SAST, escaneo de dependencias, log con hash-chaining); mapeo a ISO/IEC 42001 y NIST AI RMF | 🚧 En diseño · próximamente |
| 7 | Auditoría Continua de Cambios con Agentes de IA | Agentes de IA + gestión de cambios | Orquestación con n8n, agentes con roles y permisos separados, controles en código, aprobación humana y medición del error de cada agente | 🚧 En diseño · próximamente |

La ruta del portfolio avanza desde análisis descriptivo y visualización ejecutiva (P1-P2), hacia detección automatizada por reglas con trazabilidad de auditoría (P3), modelos predictivos/NLP (P4), automatización aplicada a una fuente pública real (P5) y, como próximos pasos, aseguramiento de modelos de IA con seguridad (P6) y auditoría de cambios con agentes de IA (P7).

**Linajes entre proyectos:**
- **P2 → P4** (dataset Olist): el P2 *describe* la operación con BI; el P4 da el salto al *modelado predictivo* (NLP) sobre el mismo dataset.
- **P3 → P6** (auditoría): el motor de auditoría continua sobre datos sintéticos del P3 evoluciona hacia AI Assurance + seguridad en el P6.
- **P6 → P7** (auditoría de IA): de auditar un modelo a usar agentes de IA como parte de la auditoría, midiendo también cuánto se equivocan.

## 📂 Proyectos

### 1 · [Ecommerce Customer Analytics](01-ecommerce-customer-analytics/README.md) ✅ Completado

<p align="center">
  <a href="01-ecommerce-customer-analytics/README.md"><img src="01-ecommerce-customer-analytics/reports/clusters_kmeans.png" width="560" alt="Cuatro grupos de clientes según días sin comprar y monto neto"></a>
</p>

Segmentación RFM y clustering K-Means sobre Online Retail II (1M+ líneas de factura, retail UK). Limpieza auditada en Python, persistencia en SQLite, métricas RFM con CTEs en SQL, análisis de cohortes y comparación del modelo no supervisado con las reglas de negocio.

**Insight destacado:** 619 de los 1.348 clientes "leales" se estaban enfriando: suman £1,14M en compras netas de anulaciones y llevaban en promedio unos 3,6 meses sin comprar. Los señaló el K-Means, pero el 95% ya tenía un puntaje de recencia más bajo en las reglas: la etiqueta "Leales" los ocultaba por juntar a clientes activos con otros que se estaban yendo.

`Python` · `Pandas` · `SQL (SQLite)` · `Scikit-Learn` · `Matplotlib/Seaborn`

### 2 · [Dashboard Logístico — Tableau](02-dashboard-logistica-tableau/README.md) ✅ Completado

<p align="center">
  <a href="02-dashboard-logistica-tableau/README.md"><img src="02-dashboard-logistica-tableau/img/dashboard.png" width="560" alt="Dashboard de entregas: indicadores, mapa de demoras por estado y evolución mensual"></a>
</p>

Dashboard interactivo en Tableau Public para analizar la cadena de entrega de Olist (~100.000 pedidos, 9 tablas). El proyecto utiliza un pipeline reproducible en Python/Pandas (`data_preparation.py`) que consolida los datos logísticos y genera la tabla final utilizada por Tableau.

<details>
<summary>Cómo está armado</summary>

Arquitectura de dos capas: **Python prepara los datos, Tableau los presenta**. El script de preparación, la documentación del pipeline y el dashboard quedan versionados juntos, asegurando trazabilidad entre transformación de datos e insights visuales.

</details>

**Insight destacado:** velocidad y confiabilidad logística no son lo mismo. Amazonas (145 pedidos) tarda 26 días en promedio y cumple el 97% de las fechas prometidas; Río de Janeiro tarda 15 y cumple el 88%.

🔗 **[Ver dashboard en Tableau Public](https://public.tableau.com/app/profile/eduardo.govea/viz/DashboardLogsticoOlist/DashboardLogsticoOlistEntregasenBrasil2017-2018)**

> 🔗 **Evolución:** el mismo dataset Olist se retoma en el **Proyecto 4**, dando el salto de la visualización descriptiva (BI) al modelado predictivo (NLP).

`Python` · `Pandas` · `Tableau Public`

### 3 · [Auditoría Continua ISO 27001](03-auditoria-continua-iso27001/README.md) ✅ Completado

<p align="center">
  <a href="03-auditoria-continua-iso27001/README.md"><img src="03-auditoria-continua-iso27001/docs/img/dashboard_ejecutivo.png" width="560" alt="Dashboard ejecutivo: 22 hallazgos por control ISO, severidad y estado"></a>
</p>

Sistema de auditoría continua sobre logs de acceso sintéticos, orientado a detectar posibles no conformidades vinculadas a controles de ISO 27001:2022. El proyecto combina generación de eventos, motor de detección en PostgreSQL, trazabilidad de hallazgos y validación automatizada con `pytest`.

<details>
<summary>Cómo funciona y qué criterio de auditoría aplica</summary>

El generador produce logs realistas con ruido operativo y casos ambiguos, no anomalías limpias. Sobre esos eventos se inyectan cuatro tipos de incumplimiento (acceso post-baja, horario anómalo, escalamiento de privilegios y violación de segregación de funciones) y dos tipos de intento rechazado (escalamiento y acceso de un usuario dado de baja). El motor los registra por separado: un intento que el sistema frenó no es un incumplimiento consumado, pero se investiga. Cada anomalía queda mapeada a un control del Anexo A de ISO 27001:2022 (A.5.18, A.8.16, A.8.2, A.5.3).

El núcleo del proyecto es el criterio de auditoría aplicado a datos:

- **Motor SQL en PostgreSQL:** funciones de detección y orquestación para registrar hallazgos.
- **Tabla `findings`:** registro de hallazgos con severidad, evidencia, estado y trazabilidad.
- **Triggers de inmutabilidad:** un hallazgo no puede borrarse ni editarse su evidencia; solo cambia su estado de tratamiento, y cada cambio queda en una bitácora que tampoco se puede alterar. El dueño de la base puede desactivar esta protección (ver limitaciones en el README del proyecto).
- **Segregación de funciones en la base:** quien opera el motor puede ver y tratar los hallazgos, pero no cargarlos a mano: así nadie tapa un incumplimiento con un hallazgo falso.
- **Mapeo anomalía → control ISO:** detección con sentido de cumplimiento, no solo análisis técnico de logs.
- **Tests automatizados:** verifican la detección, la ausencia de falsos positivos, los intentos rechazados y la bitácora sobre datos sintéticos; todavía no verifican el control ISO ni la severidad.
- **Dashboards Power BI:** vista ejecutiva (KPIs y agregados por control/severidad/estado) y vista operativa (detalle por hallazgo con filtros), conectadas por *Import* a dos vistas SQL.

El proyecto se gestiona con un tablero Kanban en Jira, siguiendo un proceso deliberado: arquitectura → backlog → diseño → implementación → validación.

</details>

> 🔗 **Evolución:** este motor de auditoría continua es la base del **Proyecto 6** (AI Assurance + seguridad).

*Estado: completo (MVP). Motor SQL, generador, trigger de inmutabilidad, tests y dashboards Power BI finalizados y documentados.*

`Python` · `PostgreSQL` · `pytest` · `Power BI` · `Jira`

### 4 · [Clasificador de Sentimiento — PNL](04-clasificador-sentimiento-nlp/README.md) ✅ Completado

<p align="center">
  <a href="04-clasificador-sentimiento-nlp/README.md"><img src="04-clasificador-sentimiento-nlp/reports/comparacion_modelos.png" width="560" alt="Con la misma precisión, BERTimbau detecta el 92% de las quejas y el modelo lineal el 78%"></a>
</p>

**Evolución del Proyecto 2 sobre el mismo dataset Olist.** Si el P2 *describe* la operación logística con BI, el P4 da el salto al *modelado predictivo*: clasifica 37.420 reseñas reales de Olist (portugués; las que tienen texto, sin las de 3 estrellas, de un total de ~100k) en positivas/negativas, usando el puntaje de estrellas como etiqueta (aprendizaje supervisado).

El valor del proyecto no está en la métrica de accuracy (0.93 vs baseline 0.71), sino en el **análisis de errores**: la categorización de una muestra de 30 fallas del modelo (hecha con ayuda de una IA) sugiere que una parte de los errores es *ruido de etiquetado* (el texto contradice a las estrellas), no errores de modelado. La comparación contra BERTimbau es consistente con esa lectura: el transformer resuelve el 54% de los errores del modelo lineal (y comete 112 nuevos), pero el 46% persiste en los dos modelos probados, y entre esos casos aparecen etiquetas que contradicen al texto.

`Python` · `Scikit-Learn` · `TF-IDF` · `Regresión Logística` · `Hugging Face` · `BERTimbau` · `Google Colab`

### 5 · [Monitor Normativo BOCBA](05-monitor-normativo-bocba/README.md) ✅ Completado

<p align="center">
  <a href="05-monitor-normativo-bocba/README.md"><img src="05-monitor-normativo-bocba/docs/app_resultados.png" width="560" alt="Tablero del monitor: normas con relevancia, organismo y etiquetas"></a>
</p>

Proyecto original de vigilancia y búsqueda de normativa del Boletín Oficial de la Ciudad de Buenos Aires sobre **fuentes públicas** (API REST oficial), con criterio de relevancia explicable orientado a auditoría. Es la carta de automatización del portfolio.

- **Motor de vigilancia**: consume la API del Boletín, descarga los PDFs en paralelo (caché + reintentos), extrae texto con PyMuPDF y clasifica con una **matriz de riesgo por materia** con foco en auditoría y control interno.
- **Tablero Streamlit**: filtros por fecha, tema y palabra sobre los resultados detectados, y búsqueda por número de boletín (con descarga en vivo de boletines anteriores), tabla tipo Excel, y **automatización diaria** vía Programador de tareas desde la propia interfaz.
- **Salidas**: reporte JSON, informe ejecutivo PDF, gacetilla completa y edición reducida (las normas ALTA, o las que se elijan desde el tablero; requiere revisión).
- *Alcance:* 19 boletines procesados (17 de junio y julio de 2026, uno de 2024 y otro de 2025), con 8.035 documentos leídos y 4.767 normas distintas detectadas; detalle y limitaciones en el [README del proyecto](05-monitor-normativo-bocba/README.md#límites).
- *Evolución prevista:* botón de feedback del auditor → dataset etiquetado → clasificador ML con fallback a reglas.

**Últimos cambios (23/12/2026):** criterio de relevancia nuevo con muchas menos falsas alarmas, todas las leyes incluidas, edición reducida a elección, anexos de las normas ALTA guardados, avisos más claros cuando la API falla y funcionamiento con antivirus que revisan las conexiones. Además, ahora [cualquiera puede probarlo en Windows](05-monitor-normativo-bocba/README.md#probarlo) con doble clic.

<details>
<summary>Mejoras de diciembre de 2026</summary>

Julio dejó la herramienta funcionando; diciembre se dedicó a que se pueda confiar en lo que informa.

- **Control de cobertura**: cada corrida registra cuántos documentos detectó, cuántos analizó y cuáles no pudo leer. "No se pudo leer" ya no se confunde con "sin novedades": el aviso aparece en la consola, en los PDF y en el tablero.
- **Protección de los resultados**: una corrida que leyó menos documentos no reemplaza a una mejor de la misma fecha. Se guarda aparte y el tablero avisa.
- **Cargos altos mejor detectados**: la regla ahora mira el cargo y no el organismo donde trabaja la persona. Sobre 3.717 normas pasó de 15 activaciones (2 correctas) a 3, todas correctas. Se ajustó con esas mismas normas; al sumar 1.878 más se activó una sola vez, también bien.
- **Evidencia visible**: cada fragmento mostrado contiene el término detectado. Antes, más de la mitad no lo incluía.
- **Menos falsas alarmas**: una norma es de relevancia ALTA si su sumario trata sobre un tema sensible, no si el texto apenas lo menciona. Las ALTA bajaron de 1.363 a 37 sobre las mismas detecciones.
- **Las leyes no se escapan**: aparecen siempre, aunque no tengan ningún término vigilado. Antes faltaban 4 de las 6 publicadas en los boletines procesados.
- **Cualquier boletín por su número**: la búsqueda le pregunta directamente a la API, y si un día tuvo dos boletines se leen los dos.
- **Edición reducida a elección**: viene con las normas ALTA marcadas y se puede quitar o agregar cualquiera.
- **Anexos de las normas ALTA**: se guardan todos junto con la norma, y se avisa si alguno está escaneado y no se puede leer.
- **Fallas mejor explicadas**: al buscar por número, "la API no respondió" ya no se confunde con "ese boletín no existe". Los avisos muestran solo lo que se está buscando.
- **Motor y tablero con el mismo criterio**: los dos calculan la relevancia con la misma regla y los mismos datos.
- **Más portable**: se abre con doble clic en Windows y funciona con antivirus que revisan las conexiones, como Avast. El tablero también abre fuera de Windows (la automatización diaria sigue siendo solo para Windows) y los PDF se generan aunque el sumario traiga caracteres especiales.
- **Controles automáticos**: 109 pruebas verifican que el monitor responda bien ante fallas, como una API caída o una corrida incompleta. Se repiten después de cada cambio.

Los 18 boletines se volvieron a procesar con esta versión: se leyeron todos los documentos que informó la API y no se perdió ninguna norma ya detectada.

</details>

<details>
<summary>Base construida en julio de 2026</summary>

- **Matriz de riesgo por materia** con una regla *anti-boilerplate* que busca separar las normas *sobre* datos personales de las cláusulas estándar de contrato. Esa regla no alcanzaba y se reemplazó en diciembre.
- **Búsqueda en vivo por número de boletín** desde la app: si no está en la biblioteca local, lo trae del BOCBA al momento (probado con boletines puntuales de 2024 y 2025).
- **Automatización diaria** con el Programador de tareas de Windows, que omite fines de semana y feriados sin boletín propio.
- **Tres salidas PDF por corrida**: informe ejecutivo, gacetilla completa por organismo y edición reducida (solo relevancia ALTA).
- **UX de buscador**: pantalla de bienvenida, filtros neutros que decide el usuario, tabla tipo Excel con badges y selección de filas, y capturas reales en el README del proyecto.

</details>

> Proyecto personal y educativo, basado en información pública. No es una herramienta oficial del Gobierno de la Ciudad. Desarrollado con asistencia de IA (detalle en [Uso de IA](#-uso-de-ia)).

`Python` · `Requests` · `PyMuPDF` · `ReportLab` · `Streamlit` · `AgGrid` · `Git/GitHub` · *(evolución: `scikit-learn` · `embeddings`)*

### 6 · [Auditoría Continua de IA + Seguridad](06-auditoria-continua-ia-seguridad/README.md) 🚧 En diseño · próximamente

**Continuación y evolución del Proyecto 3.** Toma el motor de auditoría continua del P3 —sobre la misma base de datos inventada (logs sintéticos con *ground truth*)— y lo lleva a **AI Assurance + seguridad**: el sistema deja de auditar solo controles y pasa a auditar también un **modelo de machine learning**, dentro de una envoltura de controles de ciberseguridad.

<details>
<summary>Las tres capas</summary>

Tres capas incrementales, cada una construible y defendible por separado:

- **Seguridad (DevSecOps):** SAST en CI (bandit), escaneo de dependencias (pip-audit) y bitácora encadenada con hashes, para detectar si alguien modificó un registro. Mapea a ISO 27001 A.8.8 / A.8.15 / A.8.16 / A.8.28, entre otros.
- **ML:** detección de anomalías sobre los logs de acceso sintéticos (Isolation Forest) — analítica de seguridad.
- **AI Assurance:** auditoría del propio modelo — explicabilidad (SHAP), linaje de datos, monitoreo de drift, chequeo de sesgo y *model card*. Mapeo a ISO/IEC 42001 y NIST AI RMF.

</details>

> 🔗 **Base:** se construye sobre el Proyecto 3 (motor, esquema y datos sintéticos), no desde cero.

*Estado: en diseño. El plan de siete etapas, una primera selección de controles y las pruebas están definidos; lo próximo es la matriz de riesgos. Detalle en el [README del proyecto](06-auditoria-continua-ia-seguridad/README.md).*

`Python` · `PostgreSQL` · `pytest` · `bandit` · `Scikit-Learn` · `SHAP` · `Power BI` · *(marcos: ISO/IEC 42001 · NIST AI RMF)*

### 7 · [Auditoría Continua de Cambios con Agentes de IA](07-auditoria-cambios-agentes-ia/README.md) 🚧 En diseño · próximamente

**Continuación de los Proyectos 3 y 6.** Va a revisar todos los cambios de software de un período, en lugar de una muestra, sobre *pull requests* públicos de GitHub: si los aprobó alguien distinto del autor, si pasaron las pruebas y si la descripción coincide con lo que se cambió.

- **El código verifica lo objetivo** (cinco controles) y los **agentes de IA** intervienen donde hace falta criterio: analista, verificador y centinela de seguridad.
- **Una persona aprueba** los hallazgos de riesgo alto.
- **Los agentes también se auditan:** cada uno se va a medir con errores plantados, para saber cuántos detecta y cuántas falsas alarmas da.

*Estado: en diseño. Todavía no hay código ni resultados. Detalle en el [README del proyecto](07-auditoria-cambios-agentes-ia/README.md).*

`Python` · `n8n` · `Docker` · `API de GitHub` · `LLM` · *(marco: ISO/IEC 27001:2022, A.8.32)*

## 🤖 Uso de IA

Trabajo con **Claude (Anthropic)** como asistente. Escribió parte del código, de las pruebas y de la documentación de estos proyectos, y casi toda la interfaz del Proyecto 5. Desde julio de 2026, los commits hechos con su ayuda lo indican en la firma, y los cambios entran por *pull request*.

Lo que no delego es el criterio: qué se audita, con qué reglas, qué se afirma y qué se integra. Cada proyecto documenta sus límites, incluidos los errores que todavía tiene.

## 🛠️ Stack general

- **Lenguajes y datos:** Python, SQL (SQLite / PostgreSQL)
- **Análisis y ML:** Pandas, NumPy, Scikit-Learn, Hugging Face Transformers · *(próximamente: LLM / embeddings)*
- **Visualización / BI:** Tableau, Power BI, Matplotlib, Seaborn, Streamlit
- **Ingeniería:** pytest, unittest, GitHub Actions (tests del P3 y del P5 en cada cambio), Docker (opcional, en el P3) · *(previsto: n8n en el P7)*
- **Gestión:** Git, GitHub, Jira

## 📄 Licencia

El código se publica con [licencia MIT](LICENSE). Los datos no están incluidos en el repositorio y conservan la licencia de su fuente:

- **Online Retail II** (P1): [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii), CC BY 4.0.
- **Brazilian E-Commerce Public Dataset by Olist** (P2 y P4): [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0, que no permite el uso comercial.
- **Boletín Oficial de la Ciudad de Buenos Aires** (P5): información pública.

## 👤 Autor

Eduardo Govea — Auditoría · Análisis de Datos · Machine Learning

🔗 [LinkedIn](https://www.linkedin.com/in/eduardo-luis-govea) · [Tableau Public](https://public.tableau.com/app/profile/eduardo.govea)
