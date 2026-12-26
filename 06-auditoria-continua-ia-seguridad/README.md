# 🛡️ Auditoría Continua de IA + Seguridad

🚧 **Estado:** En desarrollo. Están hechas la [matriz de riesgos](docs/matriz-de-riesgos.md) y la revisión automática del código y las bibliotecas (etapas 1 y 2 de 7). Todavía no hay modelo ni resultados.

> **Continuación y evolución del Proyecto 3.** Toma el motor de auditoría continua del P3 —sobre la misma base de datos inventada (logs sintéticos con *ground truth*)— y lo lleva a **AI Assurance + seguridad**: el sistema deja de auditar solo controles y pasa a auditar también un **modelo de machine learning**, dentro de una envoltura de controles de ciberseguridad.

Demostrar, de forma acotada y reproducible, cómo se aplican controles de **Technology Risk & AI Assurance** sobre un sistema que incluye un componente de IA: auditar no solo los datos y los controles, sino también el propio modelo (su explicabilidad, su deriva, su sesgo) y la cadena de seguridad que lo rodea.

## Cómo va a funcionar

El proyecto se construye por capas, cada una funcional y defendible por separado.

### Capa 1 — Seguridad (DevSecOps)
- **SAST en CI** (bandit) y **escaneo de dependencias** (pip-audit).
- **Bitácora con evidencia de manipulación:** cada registro guarda el hash del anterior, así que un cambio posterior rompe la cadena y se detecta. Apunta a un hueco conocido del P3: allí, el dueño de la base puede desactivar los triggers que protegen los hallazgos.
- **Control de feriados:** esos días no debería haber ingresos, salvo los de administradores y mantenimiento. La excepción también queda registrada. El sistema marca los que no cumplen; no los bloquea ([por qué](docs/decisiones/0001-feriados-se-marcan.md)).

### Capa 2 — Machine Learning
- **Detección de anomalías** sobre los logs de acceso sintéticos (Isolation Forest) como analítica de seguridad.
- Las reglas del P3 ya detectan las conductas conocidas. El modelo se va a evaluar con **conductas que no tienen regla** y con casos reservados, que no se usan para entrenarlo ni ajustarlo.

### Capa 3 — AI Assurance
- Auditoría del propio modelo: **explicabilidad (SHAP)**, linaje de datos, **monitoreo de drift**, chequeo de **sesgo/fairness** y **model card**.
- **Compuerta antes de publicar:** una versión del modelo no avanza si le falta documentación, no llega al mínimo definido o nadie la aprobó.

### Base

Se construye sobre el **Proyecto 3** (motor de detección, esquema de base y datos sintéticos), no desde cero. El P3 aporta la infraestructura de auditoría continua; el P6 le agrega el componente ML y la capa de assurance + seguridad.

### Etapas

- [x] Definir el alcance, el orden de trabajo y las pruebas
- [x] 1 · [Matriz de riesgos y tabla de controles](docs/matriz-de-riesgos.md)
- [x] 2 · [bandit y pip-audit](../.github/workflows/seguridad.yml) en las pruebas automáticas: [qué frena un cambio](docs/decisiones/0002-que-avisos-frenan.md) y [primer hallazgo](docs/hallazgos/0001-pillow.md)
- [ ] 3 · Bitácora encadenada con hashes
- [ ] 4 · Feriados y excepciones registradas
- [ ] 5 · Modelo de detección de anomalías
- [ ] 6 · Auditoría del modelo y compuerta antes de publicar
- [ ] 7 · Tablero e informe

**Para la v2.0:** bloquear los ingresos en feriados de quien no esté autorizado, con una puerta de ingreso simulada.

### Normas de referencia

Cada etapa parte de un riesgo y se relaciona con los controles que lo tratan ([matriz de riesgos](docs/matriz-de-riesgos.md)). Las dos normas repiten números para temas distintos, por eso se citan por separado.

| Etapa | ISO/IEC 27001:2022 | ISO/IEC 42001:2023 |
|---|---|---|
| 1 · Matriz de riesgos | 6.1.2, 6.1.3 | 6.1.2, 6.1.3, 6.1.4 |
| 2 · Código y dependencias | A.8.8, A.8.28 | A.10.3 |
| 3 · Bitácora encadenada | A.5.28, A.5.33, A.8.15, A.8.24 | A.6.2.8 |
| 4 · Feriados | A.8.2, A.8.16 | — |
| 5 · Detección de anomalías | A.8.16 | A.6.2.2, A.6.2.3, A.6.2.4, A.7.4, A.7.5 |
| 6 · Auditoría del modelo | A.8.32 | A.5.4, A.6.2.4, A.6.2.5, A.6.2.6, A.6.2.7, A.9.3 |
| 7 · Tablero e informe | 7.5, 9.1 | A.8.2, A.9.4 |

Como marco complementario se usa el **NIST AI RMF**.

## Controles de calidad

Un control no se da por hecho porque esté escrito. Se aplican tres pruebas; la primera ya funciona y las otras llegan con sus etapas:

1. **[Control con evidencia](tests/test_controles.py):** una tabla indica el motivo, el estado y el archivo que respalda cada control. Una prueba automática falla si un control figura como implementado y ese archivo no existe.
2. **Diseño y funcionamiento:** para cada control clave se revisa si está bien pensado y si detecta una falla plantada a propósito.
3. **Compuerta antes de publicar:** la descripta en la capa 3.

La primera solo comprueba que la evidencia exista, no que el control sirva; por eso hace falta la segunda.

## Límites

- Proyecto en desarrollo; el plan puede cambiar según lo que muestren las pruebas.
- Es una **autoevaluación**: quien construye el sistema es quien lo revisa. No equivale a una auditoría independiente ni certifica cumplimiento.
- El encadenamiento de hashes permite **detectar** una modificación, no impedirla. Quien controle toda la base podría recalcular la cadena, así que hará falta guardar una referencia fuera de ella.
- Trabaja sobre **datos sintéticos**, no logs reales de una organización.
- No es una plataforma de AI governance productiva ni un SIEM.
- Cobertura **parcial** de los marcos (ISO 27001, ISO 42001 y NIST AI RMF): se auditan riesgos seleccionados, no una conformidad completa.

## Herramientas previstas

`Python` · `PostgreSQL` · `pytest` · `bandit` · `pip-audit` · `Scikit-Learn` · `SHAP` · `Power BI` · *(marcos: ISO/IEC 27001:2022 · ISO/IEC 42001:2023 · NIST AI RMF)*
