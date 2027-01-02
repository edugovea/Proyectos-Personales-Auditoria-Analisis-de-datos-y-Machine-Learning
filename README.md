<h1 align="center">Auditoría, Análisis de Datos y Machine Learning</h1>

<p align="center"><b>Audito datos y procesos con Python y SQL</b><br>Proyectos sobre ISO/IEC 27001 · Próximo objetivo: ISO/IEC 42001 (gestión de IA)</p>

<p align="center">
  <a href="#-proyectos">Proyectos</a> · <a href="#-uso-de-ia">Uso de IA</a> · <a href="https://www.linkedin.com/in/eduardo-luis-govea">LinkedIn</a> · <a href="https://public.tableau.com/app/profile/eduardo.govea">Tableau Public</a>
</p>

<p align="center">
  <a href="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/tests.yml"><img src="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/seguridad.yml"><img src="https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/actions/workflows/seguridad.yml/badge.svg" alt="Seguridad"></a>
</p>

**Auditor de sistemas que aplica análisis de datos y machine learning, con el objetivo de especializarse en AI Assurance** (auditoría de sistemas de IA). Combino experiencia en control interno y calidad de datos con Python, SQL y herramientas de business intelligence.

El hilo conductor es mi perfil de auditor. Antes de modelar o visualizar, audito la integridad de los datos y documento qué se excluye, cuánto y por qué. **Estado declarado y evidencia no siempre coinciden — y eso se verifica, no se asume.**

**El trabajo de auditoría no termina con el informe.** El seguimiento permite comprobar si las acciones correctivas se implementaron y si resultaron eficaces. Aplico ese mismo criterio a este portfolio, cuyas mejoras y decisiones quedan documentadas en los [*pull requests*](https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/pulls?q=is%3Apr+is%3Amerged).

> **In English:** portfolio of an IT auditor moving into data analytics and AI assurance. Five working projects, one in development and one in design. In Project 6, still in development, the hash-chained log of audit findings already works; there is no AI model yet. Start with [Project 3](03-auditoria-continua-iso27001/README.md), a continuous audit engine in PostgreSQL that maps access logs to ISO 27001 controls. Documentation is in Spanish.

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
| 5 | Monitor Normativo BOCBA | Automatización + procesamiento documental | Consumo de API pública, extracción de texto de PDFs, matriz de riesgo por materia, tablero Streamlit | ✅ Completado |
| 6 | Auditoría Continua de IA + Seguridad | AI Assurance + seguridad | DevSecOps (SAST, escaneo de dependencias, log con hash-chaining) y mapeo a ISO/IEC 42001 · *(previsto: auditoría de un modelo ML con SHAP, drift, model card y fairness, y NIST AI RMF)* | 🚧 En desarrollo |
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

> 🔗 **Evolución prevista (versión 2.0):** predecir qué clientes van a dejar de comprar, con los mismos datos. La versión actual muestra quiénes ya se están enfriando; la 2.0 avisaría antes.

📖 **Para más información:** cómo se limpiaron los datos y cómo se armaron los grupos está en el [README del proyecto](01-ecommerce-customer-analytics/README.md).

`Python` · `Pandas` · `SQL (SQLite)` · `Scikit-Learn` · `Matplotlib/Seaborn`

### 2 · [Dashboard Logístico — Tableau](02-dashboard-logistica-tableau/README.md) ✅ Completado

<p align="center">
  <a href="02-dashboard-logistica-tableau/README.md"><img src="02-dashboard-logistica-tableau/img/dashboard.png" width="560" alt="Dashboard de entregas: indicadores, mapa de demoras por estado y evolución mensual"></a>
</p>

Dashboard interactivo en Tableau Public para analizar la cadena de entrega de Olist (~100.000 pedidos, 9 tablas). El proyecto utiliza un pipeline reproducible en Python/Pandas (`data_preparation.py`) que consolida los datos logísticos y genera la tabla final utilizada por Tableau.

**Insight destacado:** velocidad y confiabilidad logística no son lo mismo. Amazonas (145 pedidos) tarda 26 días en promedio y cumple el 97% de las fechas prometidas; Río de Janeiro tarda 15 y cumple el 88%.

> 🔗 **Evolución:** el mismo dataset Olist se retoma en el **Proyecto 4**, dando el salto de la visualización descriptiva (BI) al modelado predictivo (NLP).

🔗 **[Ver dashboard en Tableau Public](https://public.tableau.com/app/profile/eduardo.govea/viz/DashboardLogsticoOlist/DashboardLogsticoOlistEntregasenBrasil2017-2018)**

📖 **Para más información:** cómo se prepararon los datos y se calculó cada indicador está en el [README del proyecto](02-dashboard-logistica-tableau/README.md).

`Python` · `Pandas` · `Tableau Public`

### 3 · [Auditoría Continua ISO 27001](03-auditoria-continua-iso27001/README.md) ✅ Completado

<p align="center">
  <a href="03-auditoria-continua-iso27001/README.md"><img src="03-auditoria-continua-iso27001/docs/img/dashboard_ejecutivo.png" width="560" alt="Dashboard ejecutivo: 22 hallazgos por control ISO, severidad y estado"></a>
</p>

Motor de auditoría continua en PostgreSQL que revisa registros de acceso sintéticos y detecta posibles incumplimientos de ISO 27001:2022, como el ingreso de una persona dada de baja o un cambio a administrador sin aprobación. Cada hallazgo queda guardado con su evidencia, su severidad y su control ISO, y está protegido contra borrados y cambios: solo se actualiza su estado, y cada actualización queda registrada.

**Insight destacado:** un intento que el sistema frenó no es lo mismo que un incumplimiento consumado, y el motor los registra por separado. Detectó los 22 casos plantados (16 incumplimientos y 6 intentos) sin marcar ninguno de los legítimos. Son datos sintéticos: muestra que las reglas hacen lo que se diseñó, no cómo rendirían con registros reales.

> 🔗 **Evolución:** este motor es la base del **Proyecto 6** (AI Assurance + seguridad).

📖 **Para más información:** qué detecta cada regla, cómo se protegen los hallazgos, los límites y cómo reproducirlo está en el [README del proyecto](03-auditoria-continua-iso27001/README.md).

`Python` · `PostgreSQL` · `pytest` · `Power BI` · `Jira`

### 4 · [Clasificador de Sentimiento — PNL](04-clasificador-sentimiento-nlp/README.md) ✅ Completado

<p align="center">
  <a href="04-clasificador-sentimiento-nlp/README.md"><img src="04-clasificador-sentimiento-nlp/reports/comparacion_modelos.png" width="560" alt="Comparación en una partición de los datos: con la misma precisión, BERTimbau detecta el 92% de las quejas y el modelo lineal el 78%"></a>
</p>

Clasifica como positivas o negativas 37.420 reseñas reales de Olist, escritas en portugués, usando el puntaje de estrellas como etiqueta (aprendizaje supervisado). Son las que tienen texto, sin las de 3 estrellas, de un total de ~100k. Compara un modelo lineal con BERTimbau, un modelo de lenguaje preentrenado en portugués.

**Insight destacado:** el valor no está en la métrica de accuracy (0.93 vs baseline 0.71), sino en el **análisis de errores**: la categorización de una muestra de 30 fallas del modelo (hecha con ayuda de una IA) sugiere que una parte de los errores es *ruido de etiquetado* (el texto contradice a las estrellas), no errores de modelado. La comparación contra BERTimbau es consistente con esa lectura: el transformer resuelve el 54% de los errores del modelo lineal (y comete 112 nuevos), pero el 46% persiste en los dos modelos probados, y entre esos casos aparecen etiquetas que contradicen al texto.

> 🔗 **Evolución:** continúa el **Proyecto 2** sobre el mismo dataset. El P2 describe la operación con BI; este da el salto al modelado predictivo.

📖 **Para más información:** cómo se entrenaron los dos modelos y el análisis completo de errores está en el [README del proyecto](04-clasificador-sentimiento-nlp/README.md).

`Python` · `Scikit-Learn` · `TF-IDF` · `Regresión Logística` · `Hugging Face` · `BERTimbau` · `Google Colab`

### 5 · [Monitor Normativo BOCBA](05-monitor-normativo-bocba/README.md) ✅ Completado

<p align="center">
  <a href="05-monitor-normativo-bocba/README.md"><img src="05-monitor-normativo-bocba/docs/app_resultados.png" width="560" alt="Tablero del monitor: normas con relevancia, organismo y etiquetas"></a>
</p>

Consulta el Boletín Oficial de la Ciudad de Buenos Aires desde su API pública, lee el texto de cada norma y clasifica las que tocan temas vigilados como ALTA, MEDIA o BAJA, con una **matriz de riesgo por materia** pensada para auditoría. Los resultados se consultan en un tablero web y se descargan como gacetilla en PDF. Hasta ahora procesó 19 boletines: 8.035 documentos leídos y 4.767 normas distintas detectadas. Es un proyecto personal sobre información pública, no una herramienta oficial del Gobierno de la Ciudad.

**Insight destacado:** que una norma nombre un tema no significa que trate sobre él. Al mirar el sumario en lugar de contar menciones, las normas de relevancia ALTA bajaron de 1.363 a 42 sobre las mismas detecciones. Queda pendiente evaluar, con una muestra revisada a mano, si ese cambio mejoró la precisión sin perder normas relevantes.

> 🔗 **Evolución prevista:** que el auditor marque qué alertas le sirvieron y, con esas marcas, entrenar un clasificador que complemente las reglas.

🔗 **[Cómo probarlo en Windows](05-monitor-normativo-bocba/README.md#probarlo)**

📖 **Para más información:** cómo clasifica cada norma, los límites y el [historial de cambios](05-monitor-normativo-bocba/README.md#historial-de-cambios) está en el [README del proyecto](05-monitor-normativo-bocba/README.md).

`Python` · `Requests` · `PyMuPDF` · `ReportLab` · `Streamlit` · `AgGrid`

### 6 · [Auditoría Continua de IA + Seguridad](06-auditoria-continua-ia-seguridad/README.md) 🚧 En desarrollo

**Continuación y evolución del Proyecto 3.** Toma el motor de auditoría continua del P3 —sobre la misma base de datos inventada (logs sintéticos con *ground truth*)— y lo lleva a **AI Assurance + seguridad**: el sistema deja de auditar solo controles y pasa a auditar también un **modelo de machine learning**, dentro de una envoltura de controles de ciberseguridad.

<details>
<summary>Las tres capas</summary>

Tres capas incrementales, cada una construible y defendible por separado:

- **Seguridad (DevSecOps):** SAST en CI (bandit), escaneo de dependencias (pip-audit) y bitácora encadenada con hashes, para detectar si alguien modificó un registro. Mapea a ISO 27001 A.8.8 / A.8.15 / A.8.16 / A.8.28, entre otros.
- **ML:** detección de anomalías sobre los logs de acceso sintéticos (Isolation Forest) — analítica de seguridad.
- **AI Assurance:** auditoría del propio modelo — explicabilidad (SHAP), linaje de datos, monitoreo de drift, chequeo de sesgo y *model card*. Mapeo a ISO/IEC 42001 y, previsto, al NIST AI RMF.

</details>

> 🔗 **Base:** se construye sobre el Proyecto 3 (motor, esquema y datos sintéticos), no desde cero.

*Estado: en desarrollo. De las 7 etapas están hechas las dos primeras y una parte de la tercera: la [matriz de riesgos](06-auditoria-continua-ia-seguridad/docs/matriz-de-riesgos.md), la revisión automática del código y las bibliotecas de todos los proyectos, con bandit y pip-audit, y la [bitácora encadenada de los hallazgos](06-auditoria-continua-ia-seguridad/README.md#la-bitácora-de-hallazgos). Lo próximo es la bitácora de los accesos. Todavía no hay un modelo de IA. Detalle en el [README del proyecto](06-auditoria-continua-ia-seguridad/README.md).*

**En uso:** `Python` · `PostgreSQL` · `unittest` · `bandit` · `pip-audit`

**Previstas:** `Scikit-Learn` · `SHAP` · `Power BI`

**Marcos de referencia:** ISO/IEC 27001:2022 · ISO/IEC 42001:2023 · *(previsto: NIST AI RMF)*

### 7 · [Auditoría Continua de Cambios con Agentes de IA](07-auditoria-cambios-agentes-ia/README.md) 🚧 En diseño · próximamente

**Continuación de los Proyectos 3 y 6.** Va a revisar todos los cambios de software de un período, en lugar de una muestra, sobre *pull requests* públicos de GitHub: si los aprobó alguien distinto del autor, si pasaron las pruebas y si la descripción coincide con lo que se cambió.

- **El código verifica lo objetivo** (cinco controles) y los **agentes de IA** intervienen donde hace falta criterio: analista, verificador y centinela de seguridad.
- **Una persona aprueba** los hallazgos de riesgo alto.
- **Los agentes también se auditan:** cada uno se va a medir con errores plantados, para saber cuántos detecta y cuántas falsas alarmas da.

*Estado: en diseño. Todavía no hay código ni resultados. Detalle en el [README del proyecto](07-auditoria-cambios-agentes-ia/README.md).*

`Python` · `n8n` · `Docker` · `API de GitHub` · `LLM` · *(marco: ISO/IEC 27001:2022, A.8.32)*

## 🤖 Uso de IA

Trabajo con **Claude (Anthropic)** como asistente de desarrollo. En los Proyectos 5 y 6 escribió la mayor parte del código, de las pruebas y de la documentación. En los demás, una parte. Desde julio de 2026, los commits hechos con su ayuda lo indican en la firma. Desde fines de septiembre, los cambios entran por *pull request*.

**Qué hago yo:** defino los objetivos, los criterios de auditoría, los riesgos y los controles. Decido el alcance y qué se afirma, y reviso los resultados antes de aceptar un cambio. En el Proyecto 6, esas decisiones quedan [escritas](06-auditoria-continua-ia-seguridad/docs/decisiones), con las opciones que se descartaron.

**Cómo se controla:** antes de subir un cambio, Claude sigue una [checklist](.claude/skills/antes-de-subir/SKILL.md) de pruebas, cifras y datos privados, y tiene que informar lo que no pudo comprobar. También uso **ChatGPT (OpenAI)** y **Gemini (Google)** para revisiones cruzadas. Las tres IA encontraron errores distintos, y también señalaron algunos que no existían. Por eso, cada observación se comprueba contra el código o los datos antes de corregir.

Las decisiones finales son mi responsabilidad. Cada proyecto documenta sus límites, incluidos los errores que todavía tiene.

## 🛠️ Stack general

- **Lenguajes y datos:** Python, SQL (SQLite / PostgreSQL)
- **Análisis y ML:** Pandas, NumPy, Scikit-Learn, Hugging Face Transformers · *(próximamente: LLM / embeddings)*
- **Visualización / BI:** Tableau, Power BI, Matplotlib, Seaborn, Streamlit
- **Ingeniería:** pytest, unittest, GitHub Actions (tests del P3, del P5, del P6 y de la checklist en cada cambio), bandit y pip-audit · *(previsto: n8n y Docker en el P7)*
- **Gestión:** Git, GitHub, Jira

## 📄 Licencia

El código se publica con [licencia MIT](LICENSE). Los datos no están incluidos en el repositorio y conservan la licencia de su fuente:

- **Online Retail II** (P1): [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii), CC BY 4.0.
- **Brazilian E-Commerce Public Dataset by Olist** (P2 y P4): [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0, que no permite el uso comercial.
- **Boletín Oficial de la Ciudad de Buenos Aires** (P5): información pública.

## 👤 Autor

Eduardo Govea — Auditoría · Análisis de Datos · Machine Learning

🔗 [LinkedIn](https://www.linkedin.com/in/eduardo-luis-govea) · [Tableau Public](https://public.tableau.com/app/profile/eduardo.govea)
