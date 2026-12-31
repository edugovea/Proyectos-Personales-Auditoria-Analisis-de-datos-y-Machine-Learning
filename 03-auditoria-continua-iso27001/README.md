# 🔐 Auditoría Continua ISO 27001 — Motor de Detección sobre Logs de Acceso

✅ **Estado:** completado (MVP).

Sistema de auditoría continua sobre logs de acceso sintéticos, orientado a detectar posibles no conformidades vinculadas a controles de ISO/IEC 27001:2022.

El proyecto combina generación de eventos, análisis en PostgreSQL, motor de detección SQL, registro de hallazgos con trazabilidad y validación automatizada con `pytest`.

![Dashboard ejecutivo](docs/img/dashboard_ejecutivo.png)

## Resultados

El motor detecta los 22 casos inyectados (16 incumplimientos y 6 intentos) y no marca ninguno de los casos legítimos. Se comprobó con los datos del proyecto y con otras 20 semillas aleatorias.

### Qué detecta

El motor distingue dos tipos de hallazgo: el **incumplimiento consumado**, cuando la acción indebida ocurrió, y el **intento rechazado**, cuando el sistema la frenó.

**Incumplimientos consumados** (A1 a A4)

| Código | Anomalía                              | Descripción                                                 | Control ISO 27001:2022 | Severidad |
| ------ | ------------------------------------- | ----------------------------------------------------------- | ---------------------- | --------- |
| A1     | Acceso post-baja                      | Usuario dado de baja que ingresa, crea, aprueba o cambia de rol | A.5.18                 | Alta      |
| A2     | Horario anómalo                       | Accesos fuera de horarios esperados                         | A.8.16                 | Media     |
| A3     | Escalamiento de privilegios           | Cambio a rol administrador sin ticket de aprobación         | A.8.2                  | Crítica   |
| A4     | Violación de segregación de funciones | Usuario concentra acciones incompatibles dentro del proceso | A.5.3                  | Alta      |

**Intentos rechazados** (A5 y A6)

| Código | Anomalía                                 | Descripción                                                          | Control ISO 27001:2022 | Severidad |
| ------ | ---------------------------------------- | -------------------------------------------------------------------- | ---------------------- | --------- |
| A5     | Intento de escalamiento                  | Alguien intentó pasar a administrador sin ticket y el sistema lo rechazó | A.8.2              | Alta      |
| A6     | Intento de acceso de un usuario dado de baja | Alguien intentó ingresar u operar con la cuenta de una persona que ya no trabaja | A.5.18          | Alta      |

Por qué se separan: si un intento rechazado se registrara como A3, la evidencia diría que el cambio a administrador ocurrió, y no es cierto. En el intento, el control funcionó, pero alguien intentó algo que no le corresponde y hay que investigar quién y por qué.

No todo evento fallido es un intento indebido. Un empleado activo que escribe mal su clave no genera hallazgo, porque es un error común. Tampoco lo genera un intento de cambio de rol que tenía ticket (falla técnica), ni un proceso de servicio que usa una credencial vieja (mismo criterio que A1). En el escalamiento, un ticket sin ninguna letra ni número (vacío, espacios, un guion) cuenta como ausente ([por qué](docs/decisiones/0002-ticket-con-letra-o-numero.md)).

A una persona dada de baja no se le acepta ninguna acción, ni siquiera con ticket. Hay dos excepciones: el ingreso desde la red de procesos automáticos, que corresponde a un servicio, y el cierre de sesión, que puede ser automático.

El objetivo no es detectar “eventos raros” sin contexto, sino transformar eventos técnicos en hallazgos con sentido de auditoría y cumplimiento.

### Dashboards en Power BI

Power BI funciona como capa de presentación sobre el motor, conectándose por **Import** a dos vistas SQL: `vw_resumen_ejecutivo` (agregada) y `vw_detalle_hallazgos` (fila por hallazgo). La detección vive en la base; el dashboard solo lee. Esa separación es deliberada: la verdad está en PostgreSQL, no en el tablero.

**Dashboard ejecutivo** (la imagen del comienzo)

Responde *cuánto y de qué tipo*: KPIs de hallazgos por estado (total, abiertos, en revisión, cerrados, falsos positivos) y gráficos por control ISO, por severidad y por estado. El color codifica gravedad (no decora).

**Dashboard operativo**

Permite trabajar el hallazgo caso por caso: tabla de detalle con la evidencia de cada hallazgo, filtros por control ISO, severidad, estado y tipo de anomalía, una tarjeta de conteo que reacciona a los filtros y resaltado de severidad por color para triage rápido.

![Dashboard operativo](docs/img/dashboard_operativo.png)

La columna de evidencia, al final de la tabla, dice qué pasó en cada caso con un dato concreto. Ahí se ve la diferencia entre un incumplimiento consumado ("cambio a rol admin SIN ticket") y un intento que el sistema frenó ("INTENTO pasar a rol admin SIN ticket…; el sistema lo rechazo").

![Dashboard operativo: columna de evidencia](docs/img/dashboard_operativo_evidencia.png)

> El archivo `.pbix` se incluye en `powerbi/`. Como se conecta a la base local por las dos vistas, es reproducible: basta reconstruir la base (ver [Cómo reproducirlo](#cómo-reproducirlo)) y refrescar la conexión con el rol `auditor`.

## Cómo funciona

Este proyecto simula un escenario de auditoría continua sobre eventos de acceso. A partir de logs sintéticos generados con ruido operativo y casos ambiguos, el sistema detecta patrones compatibles con posibles incumplimientos de controles de seguridad de la información.

La solución separa claramente tres capas: **Python genera los datos**, **PostgreSQL ejecuta el motor de detección** y **Power BI funciona como capa de presentación ejecutiva/operativa**.

El MVP trabaja sobre PostgreSQL nativo, priorizando simplicidad, trazabilidad y foco en el motor de detección.

El foco del proyecto no está en construir una infraestructura compleja, sino en demostrar criterio de auditoría aplicado a datos:

* detección de anomalías relevantes;
* trazabilidad entre evento, hallazgo y control ISO;
* protección de los hallazgos registrados;
* validación automatizada del motor de detección.

```text
Generador Python
        ↓
Logs sintéticos con ruido operativo y casos ambiguos
        ↓
Carga en PostgreSQL
        ↓
Motor SQL de detección
        ↓
Tabla findings
        ↓
Severidad + evidencia + control ISO
        ↓
Validación con pytest
        ↓
Dashboard Power BI
```

### 1. Fuente de datos

A diferencia de los proyectos basados en datasets públicos, este proyecto utiliza datos sintéticos generados específicamente para simular eventos de acceso.

El generador produce:

* eventos normales;
* ruido operativo;
* casos ambiguos;
* casos de incumplimiento controlados;
* verdad conocida o `ground truth` para validar el motor.

Esto permite probar el sistema con escenarios conocidos y verificar si las reglas de detección funcionan correctamente.

### 2. Generación y carga de datos

La capa de generación produce logs de acceso sintéticos con casos realistas y no solamente anomalías limpias.

El objetivo es que el motor tenga que distinguir entre:

* eventos normales;
* eventos atípicos pero no necesariamente incumplimientos;
* eventos que sí deben convertirse en hallazgos;
* casos ambiguos que requieren criterio de control.

Los datos generados se cargan en PostgreSQL, donde son analizados por el motor SQL.

### 3. Motor de detección en PostgreSQL

El motor de detección analiza los eventos de acceso mediante funciones SQL y registra los resultados en una tabla de hallazgos.

Cada hallazgo conserva:

* identificador del hallazgo;
* tipo de anomalía;
* usuario o entidad involucrada;
* control ISO asociado;
* severidad;
* evidencia;
* estado;
* fecha de detección.

La tabla `findings` cuenta con triggers de inmutabilidad: un hallazgo registrado no puede eliminarse y su evidencia, severidad y control ISO no pueden editarse. Lo único que cambia es el `estado` de tratamiento (abierto, en revisión, cerrado o falso positivo), y cada cambio queda registrado en la tabla `findings_historial`: quién lo hizo (usuario de la base), cuándo, el estado anterior y el nuevo. Así, marcar un hallazgo como falso positivo no lo esconde sin dejar rastro. Esa bitácora tampoco se puede borrar, editar ni vaciar, y no acepta registros agregados a mano: cada fila viene de un cambio de estado real.

Tampoco se puede esconder un incumplimiento cargando antes un hallazgo falso. Como un evento no se marca dos veces con el mismo código, el falso taparía al verdadero. Lo impiden dos controles:

* **Todo hallazgo nace abierto y con la fecha actual.** La base rechaza los que se quieran cargar ya cerrados, como falso positivo o con otra fecha, porque no dejarían rastro en la bitácora. La fecha la pone la base, en hora argentina y con el momento exacto: no depende de la zona horaria que cada usuario elige para su sesión ni de cuándo empezó la operación. La bitácora usa el mismo criterio.
* **Quien opera no puede fabricar resultados.** El rol `operador_auditoria` corre el motor, ve los hallazgos y les cambia el estado, pero no puede cargarlos a mano, editarlos ni tocar los eventos de origen. Es segregación de funciones, el mismo principio que controla la regla A4.

El alcance real de esta protección está en la sección [Límites](#límites).

## Controles de calidad

Con mirada de auditoría, el proyecto no se limita a detectar eventos aislados. Busca preservar trazabilidad entre dato, regla de detección, hallazgo y control asociado.

| Control aplicado                 | Propósito                                               |
| -------------------------------- | ------------------------------------------------------- |
| Generación de `ground truth`     | Permite validar si el motor detecta los casos esperados |
| Ruido operativo y casos ambiguos | Evita probar el motor solo contra anomalías limpias     |
| Mapeo anomalía → control ISO     | Da sentido de cumplimiento a la detección               |
| Tabla `findings`                 | Centraliza los hallazgos detectados                     |
| Triggers de inmutabilidad        | Impiden borrar hallazgos o editar su evidencia          |
| Rol operador                     | Quien opera el motor no puede cargar hallazgos a mano   |
| Bitácora de cambios de estado    | Registra quién cambió cada estado, cuándo y de qué a qué |
| Tests automatizados              | Verifican detección y ausencia de falsos positivos      |

Lección general: en auditoría de datos, detectar una anomalía no alcanza. Es necesario documentar evidencia, criterio, severidad, control afectado y trazabilidad del hallazgo.

### Qué verifican los tests

| Los tests verifican | Los tests todavía no verifican |
| --- | --- |
| Que el motor detecte los 22 casos inyectados (16 incumplimientos y 6 intentos) | Que el control ISO y la severidad elegidos para cada regla sean los adecuados: es criterio de auditoría |
| Que cada hallazgo lleve el control ISO y la severidad definidos para su regla | Que el ticket de aprobación informado exista |
| Que no marque los casos de ruido legítimo, también con otras 20 semillas aleatorias además de la que usa el proyecto | Que la fecha de origen de los eventos sea verdadera |
| Que volver a ejecutarlo no duplique hallazgos | Los feriados y la actividad fuera de horario que no es un ingreso: A2 no los mira |
| Que un hallazgo no se pueda borrar ni vaciar, ni se alteren su evidencia, severidad, control ISO o fecha | Que el dueño de las tablas no cargue un hallazgo falso: puede hacerlo (ver [Límites](#límites)) |
| Que toda acción de una persona dada de baja sea un hallazgo, y que no se pueda cargar una operación sin número de transacción ni un evento sin decir si salió bien | Los cambios de rol repetidos: con algunas semillas, alguien que ya es administrador vuelve a pasar a administrador |
| Que cada cambio de estado quede en la bitácora (quién, cuándo, de qué a qué) y que la bitácora no se pueda borrar, editar, vaciar ni completar a mano | Que el rol informado en un evento real sea el verdadero: el motor confía en el dato |
| Que un hallazgo no pueda nacer cerrado ni con otra fecha, aunque la sesión use otra zona horaria o la operación haya empezado antes, y que el operador no pueda cargarlo a mano ni salirse de sus permisos | |
| Que un evento fallido no cuente como incumplimiento consumado, pero que el intento indebido sí quede como A5 o A6, y que una clave mal escrita no genere hallazgo, tampoco fuera de horario | |
| Los bordes del horario (08:00 y 18:15, al segundo), y que la evidencia diga el motivo correcto y escriba la fecha siempre igual | |
| Que en los datos generados cada evento lleve el rol que la persona tenía en ese momento, con 100 semillas | |

## Límites

* Los datos son sintéticos y no representan logs reales de una organización.
* El proyecto no reemplaza una auditoría formal ni una herramienta SIEM.
* La detección se basa en reglas definidas para el MVP.
* **Validación circular:** el generador, las reglas y los tests salen del mismo diseño. Que todo pase demuestra que el motor hace lo que se diseñó, no que detectaría incumplimientos en logs reales.
* **Inmutabilidad parcial:** los triggers protegen la tabla `findings`, pero no los eventos de origen (`access_events`), que se pueden modificar.
* **Reglas simples de evadir:**
  * El escalamiento se detecta cuando falta el ticket de aprobación, pero no se comprueba que el ticket informado exista.
  * Pasar a `supervisor` sin ticket no es hallazgo: A3 y A5 solo miran el paso a administrador. Es una decisión de alcance, aunque un supervisor también aprueba operaciones.
  * El horario (A2) se controla solo en los ingresos, no conoce los feriados y excluye a todo el departamento de IT.
  * Un ingreso fuera de horario tampoco se marca si viene de la red de procesos automáticos (`10.10.0.0/24`): se supone que ninguna persona se conecta desde ahí, pero el proyecto no lo comprueba. Si falta la IP, sí se marca ([por qué](docs/decisiones/0001-ingreso-sin-ip-se-marca.md)).
  * Lo que una persona hace el mismo día de su baja no se marca, aunque ya se haya ido: A1 y A6 comparan fechas, no horas.
  * El ingreso de una persona dada de baja no se marca si viene de la red de procesos automáticos (`10.10.0.0/24`).
  * Si alguien usa una cuenta antes de la fecha de alta de la persona, eso solo no genera un hallazgo: ninguna regla compara los accesos con esa fecha. En los datos generados no hay casos porque el generador pone todas las altas antes del período simulado, no porque el riesgo sea improbable.
* **El dueño de la base conserva todos los permisos:** el rol `auditor` es dueño de las tablas, así que puede desactivar los triggers (el propio generador lo hace al reiniciar los datos), cargar un hallazgo abierto con evidencia falsa o sumar filas falsas a la bitácora desde un trigger propio. La separación solo protege si el trabajo diario se hace con usuarios del rol `operador_auditoria`, uno por persona. Si todos entran como `auditor`, la bitácora muestra cuándo y qué cambió, pero no quién fue.
* **La hora es la del cambio, no la de su confirmación:** si alguien cambia un estado y confirma la operación más tarde, la bitácora muestra la hora del cambio, pero los demás recién lo ven cuando se confirma.
* **Cambios de estado sin motivo:** un hallazgo se puede cerrar, marcar como falso positivo o reabrir sin explicar por qué. La bitácora registra el cambio, pero no la justificación.
* Las conclusiones deben interpretarse dentro del alcance del dataset sintético y las reglas implementadas.

## Cómo reproducirlo

Para reproducir el proyecto desde cero:

```bash
# 1. Clonar el repositorio
git clone https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning.git

# 2. Ingresar al proyecto
cd Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/03-auditoria-continua-iso27001

# 3. Crear entorno virtual
python -m venv .venv

# 4. Activar entorno virtual
# Windows
.venv\Scripts\activate

# Linux / Mac
source .venv/bin/activate

# 5. Instalar dependencias
pip install -r requirements.txt

# 6. Crear archivo .env a partir de .env.example
#    (completar DATABASE_URL con la conexión a PostgreSQL local)

# 7. Preparar la base de datos
#    Se crea el rol y la base, y se cargan los scripts CONECTADO COMO 'auditor'
#    para que los objetos queden a su nombre (evita problemas de permisos).
#    Usar la misma clave que figura en DATABASE_URL del .env:
psql -U postgres -c "CREATE ROLE auditor LOGIN PASSWORD 'cambia_esta_clave';"
psql -U postgres -c "CREATE DATABASE iso27001 OWNER auditor;"
psql -U postgres -c "CREATE ROLE operador_auditoria ROLE auditor;"

# ON_ERROR_STOP=1: si un script falla, psql avisa con error. Sin eso, termina como si estuviera todo bien.

# esquema base (db/init)
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/init/01_schema.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/init/02_findings.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/init/03_findings_historial.sql

# motor de detección y vistas (db/motor)
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/10_fn_detectar_a1.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/11_fn_detectar_a2.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/12_fn_detectar_a3.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/13_fn_detectar_a4.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/14_fn_detectar_a5.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/15_fn_detectar_a6.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/20_sp_ejecutar_auditoria.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/30_vistas_powerbi.sql
psql -v ON_ERROR_STOP=1 -U auditor -d iso27001 -f db/motor/40_rol_operador.sql

# 8. Generar los datos y correr el motor (es lo que lee Power BI)
#    ATENCION: vacia y regenera las tablas de la base indicada en DATABASE_URL,
#    incluidos los hallazgos y sus estados.
python -m generador --resumen
psql -U auditor -d iso27001 -c "SELECT * FROM ejecutar_auditoria();"

# 9. Ejecutar los tests
#    Usan una base aparte, iso27001_test: no tocan la que lee Power BI.
psql -U postgres -c "CREATE DATABASE iso27001_test OWNER auditor;"   # solo la primera vez
pytest
```

Resultado esperado:

```text
127 passed, 1 skipped
```

El test omitido comprueba que la bitácora registre a la persona que entró a la base. Necesita un usuario administrador, y con los pasos de arriba `auditor` no lo es. En GitHub Actions sí corre: 128 passed.

Para actualizar una base creada con una versión anterior, sin perder datos: crear el rol `operador_auditoria` (paso 7) y volver a cargar, en el orden del paso 7, todos los scripts de `db/init` y `db/motor`. Los eventos ya cargados conservan el rol con el que se generaron: para corregirlo hay que regenerar los datos (paso 8), y eso vacía los hallazgos y sus estados.

## Herramientas y estructura

* **Python** — generación de logs sintéticos y soporte de pruebas.
* **PostgreSQL** — almacenamiento, análisis y motor de detección.
* **SQL / PLpgSQL** — funciones de detección, orquestación y controles.
* **pytest** — validación automatizada del motor.
* **Power BI** — visualización ejecutiva y operativa sobre vistas SQL.
* **Jira** — planificación y gestión del proyecto, con un tablero Kanban y un orden definido: arquitectura → backlog → diseño → implementación → validación.

```text
03-auditoria-continua-iso27001/
│
├── db/
│   ├── init/            # esquema base: tablas, findings inmutable y bitácora de estados
│   └── motor/           # funciones de detección (A1–A6), orquestadora, vistas Power BI y permisos del operador
│
├── generador/           # generación de logs sintéticos con ruido y ground truth
│
├── tests/               # pruebas automatizadas del motor (pytest)
│
├── docs/
│   ├── decisiones/      # qué se decidió, por qué y qué se descartó
│   └── img/             # capturas de los dashboards
│
├── powerbi/
│   └── dashboard_auditoria_iso27001.pbix
│
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

> El archivo `.env` no se versiona. Para configurar el entorno local, usar `.env.example` como plantilla.
