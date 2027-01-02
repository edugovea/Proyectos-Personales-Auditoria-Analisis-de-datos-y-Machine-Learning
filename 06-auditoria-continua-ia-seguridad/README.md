# 🛡️ Auditoría Continua de IA + Seguridad

🚧 **Estado:** En desarrollo. Están hechas la [matriz de riesgos](docs/matriz-de-riesgos.md) y la revisión automática del código y las bibliotecas (etapas 1 y 2 de 7), y la primera parte de la etapa 3: la [bitácora de los hallazgos](#la-bitácora-de-hallazgos). Todavía no hay modelo ni resultados.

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
- [ ] 3 · Bitácora encadenada con hashes. Hecha la de los hallazgos; falta la de los accesos. Decisiones: [qué entra en la huella](docs/decisiones/0003-que-entra-en-la-huella.md), [cómo se anota fuera de la base](docs/decisiones/0004-anotacion-en-github.md), [qué diferencia de hora se acepta](docs/decisiones/0005-margen-de-un-segundo.md) y [cómo se cambia de cadena](docs/decisiones/0006-cambio-de-cadena.md)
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

Como marco complementario se va a usar el **NIST AI RMF**. Todavía no está relacionado con las etapas.

## La bitácora de hallazgos

Cada hallazgo nuevo y cada cambio de estado se anotan en una fila, con la huella (SHA-256) de sus datos y la de la fila anterior. Si alguien cambia una fila vieja, su huella deja de coincidir.

| Paso | Archivo |
|---|---|
| **Anotar:** si la bitácora no puede guardar el cambio, el cambio se cancela | [tabla](db/01_bitacora_hallazgos.sql) y [regla](db/02_regla_bitacora.sql) |
| **Verificar dentro de la base:** huellas, cadena y comparación con los hallazgos y con el historial del P3 | [verificación](db/03_verificar_bitacora.sql) |
| **Verificar desde afuera:** otro programa rehace las huellas y las compara con las anotaciones de la cadena vigente | [anotar.py](anotar.py) |

El tercer paso existe porque quien administra la base podría cambiar también la verificación. Tiene un alcance: Python rehace las huellas por su cuenta, pero la comparación con los hallazgos y con el historial la sigue haciendo la función de la base. Las anotaciones se publican en GitHub, fuera del alcance de quien administra la base, siempre que no controle también el repositorio. Si hay que empezar otra cadena, la nueva reemplaza a la publicada [recién cuando entra en `main`](docs/decisiones/0006-cambio-de-cadena.md).

**Qué no detecta:**

- Un cambio de estado y su vuelta atrás, hechos con todas las reglas apagadas.
- Lo que se altere después de la última anotación publicada, si también se acomodan la cadena, los hallazgos y el historial. Para el usuario y la hora de un alta alcanza con rehacer la cadena, porque no figuran en ningún otro registro.
- Un hallazgo cambiado sin tocar la bitácora, si además se altera la función que los compara.
- Un dato que ya era falso cuando se anotó. Los accesos de donde salen los hallazgos todavía no están protegidos: es la segunda parte de la etapa.

No impide que quien administra la base la altere: avisa cuando alguien corre la verificación. Lo que sí frena es un cambio que no se pueda anotar. [Cómo se probó](docs/pruebas-de-la-bitacora.md).

## Cómo correr la verificación

En PowerShell, desde la carpeta del P6:

```powershell
..\03-auditoria-continua-iso27001\.venv\Scripts\python.exe anotar.py
```

**Qué tiene que estar listo:**

- PostgreSQL prendido, con la base `iso27001_p6` [ya instalada](#cómo-instalar-una-base-nueva).
- El entorno de Python del P3, que ya tiene las bibliotecas que hacen falta (pasos 1 a 5 de [su README](../03-auditoria-continua-iso27001/README.md#cómo-reproducirlo)).
- Un archivo `.env` en la carpeta del P6, hecho a partir de [.env.example](.env.example), con la clave real.
- Conexión a internet: compara con lo publicado en GitHub.

Se corre todos los días en que la base esté encendida ([decisión 0004](docs/decisiones/0004-anotacion-en-github.md)). Lo importante es cómo termina:

| Resultado | Qué significa | Qué hacer |
|---|---|---|
| `SIN FILAS NUEVAS` | Todo coincide y no hay nada para anotar | Nada |
| `ANOTADO` | Todo coincide y se agregó un renglón a `anotaciones.csv` | Subirlo con un PR: vale desde que entra en `main` |
| `PENDIENTE` | Ya estaba anotado, pero no está en `main` | Subirlo con un PR |
| `PROBLEMA` | Algo no coincide. No se anota | Documentarlo como indica la regla 5 de la decisión 0004 |
| `NO SE PUDO VERIFICAR` | El control no se completó. No quiere decir que la bitácora esté bien | Resolver el motivo que muestra y repetir |

Además puede aparecer `NO SE PUDO GUARDAR`: falló el registro de esa corrida en `corridas.csv`, por ejemplo porque está abierto en Excel. El resultado de la tabla sigue valiendo, y si dice `ANOTADO`, la anotación quedó hecha. Hay que cerrar el archivo y repetir.

Para usarlo desde otro programa, el código de salida es 0 si todo coincide, 1 si hay un problema y 2 si no se pudo verificar o no se pudo guardar la corrida.

## Cómo instalar una base nueva

Solo hace falta la primera vez. Antes van los pasos 1 a 7 de la [instalación del P3](../03-auditoria-continua-iso27001/README.md#cómo-reproducirlo), que crean el entorno de Python y los usuarios de la base.

**1. Crear la base vacía**, desde pgAdmin o con `psql`:

```sql
CREATE DATABASE iso27001_p6 OWNER auditor;
```

**2. Crear el `.env`** a partir de [.env.example](.env.example), con la clave del usuario `auditor`.

**3. Instalar y hacer la primera anotación**, desde la carpeta del P6:

```powershell
$py = "..\03-auditoria-continua-iso27001\.venv\Scripts\python.exe"
& $py instalar.py
if ($LASTEXITCODE -eq 0) { & $py anotar.py --cadena-nueva "Primera instalación" }
```

El `if` hace que la anotación se declare solo si la instalación terminó bien. Sin él, repetir el paso sobre una base sana abriría otra cadena.

[instalar.py](instalar.py) carga las tablas, las reglas y los datos inventados, busca los hallazgos y verifica la bitácora. Termina en `INSTALADA` o en `NO SE INSTALO`, con el motivo.

**Qué controla:**

- **Dónde escribe:** se conecta y le pregunta a la base cuál es. El generador del P3 vacía las tablas, así que un error de dirección borraría otra base.
- **Que esté vacía:** si ya tiene tablas, se niega. Regenerar los datos sobre una base cargada deja la bitácora con filas de hallazgos que ya no existen, y empezar otra cadena no lo arregla.
- **Todo o nada:** usa una sola conexión y una sola transacción. Si algo falla, o si la verificación final encuentra un problema, no queda nada cargado.

**Qué queda afuera de esa transacción:** crear la base, los usuarios y el `.env`, que se hacen antes, y la primera anotación, que se hace después.

**En una copia de este repositorio**, las anotaciones publicadas son de otra base. Sin el `--cadena-nueva`, `anotar.py` da `PROBLEMA`. Con él anota, y las corridas siguientes dan `NO SE PUDO VERIFICAR` hasta que la cadena nueva entre en el `main` de esa copia ([decisión 0006](docs/decisiones/0006-cambio-de-cadena.md)).

## Controles de calidad

Un control no se da por hecho porque esté escrito. Se aplican tres pruebas; la primera ya funciona y las otras llegan con sus etapas:

1. **[Control con evidencia](tests/test_controles.py):** una tabla indica el motivo, el estado y el archivo que respalda cada control. Una prueba automática falla si un control figura como implementado y ese archivo no existe.
2. **Diseño y funcionamiento:** para cada control clave se revisa si está bien pensado y si detecta una falla plantada a propósito.
3. **Compuerta antes de publicar:** la descripta en la capa 3.

La primera solo comprueba que la evidencia exista, no que el control sirva; por eso hace falta la segunda.

## Límites

- Proyecto en desarrollo; el plan puede cambiar según lo que muestren las pruebas.
- Es una **autoevaluación**: quien construye el sistema es quien lo revisa. No equivale a una auditoría independiente ni certifica cumplimiento.
- El encadenamiento de hashes permite **detectar** una modificación, no impedirla. Quien controle toda la base podría recalcular la cadena; por eso la última huella se anota en GitHub. En este portfolio la misma persona controla las dos cosas, así que esa separación se muestra, pero no es real.
- Trabaja sobre **datos sintéticos**, no logs reales de una organización.
- No es una plataforma de AI governance productiva ni un SIEM.
- Cobertura **parcial** de los marcos (ISO 27001 e ISO 42001; el NIST AI RMF está previsto): se auditan riesgos seleccionados, no una conformidad completa.

## Herramientas

**En uso:** `Python` · `PostgreSQL` · `unittest` · `bandit` · `pip-audit`

**Previstas:** `Scikit-Learn` · `SHAP` · `Power BI`

**Marcos de referencia:** ISO/IEC 27001:2022 · ISO/IEC 42001:2023 · *(previsto: NIST AI RMF)*
