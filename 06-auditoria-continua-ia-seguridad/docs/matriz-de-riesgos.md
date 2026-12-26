# Matriz de riesgos del P6

**Estado:** cerrada para la v1 el 25/12/2026. Los riesgos nuevos van a la v2.0. Están construidos los controles de la etapa 2 (R4). El de R1 tiene un [avance parcial](#avance-parcial-de-r1) y los demás siguen pendientes.

## Riesgos

| N.º | Causa | Evento | Consecuencia |
|---|---|---|---|
| R1 · Bitácora | El dueño de la base puede desactivar los triggers que protegen la bitácora | Alguien con ese usuario borra registros para ocultar lo que hizo | No se puede saber quién fue, y la auditoría se apoya en evidencia incompleta |
| R2 · Feriados | La regla A2 no conoce los feriados | Alguien ingresa un feriado, cambia datos y el sistema no avisa | La empresa trabaja con datos falsificados y se entera tarde, o nunca |
| R3 · Modelo de IA | El modelo aprendió la rutina anterior y no se actualiza cuando la empresa cambia | Deja pasar un acceso malo como si fuera normal | Nadie lo investiga, y esa persona sigue accediendo a información que no le corresponde |
| R4 · Código y dependencias | El proyecto usa bibliotecas hechas por otros, y ningún control automático revisa si ellas o el código propio tienen fallas de seguridad conocidas | Un atacante aprovecha una de esas fallas para ejecutar código en el sistema | Puede leer la clave de la base y modificar los datos y los hallazgos |
| R5 · Conductas sin regla | Las reglas solo encuentran las conductas que alguien ya definió | Alguien hace algo indebido que ninguna regla contempla, como usar la misma cuenta desde varias IP | La auditoría informa que está todo bien cuando no es así |
| R6 · Datos de entrenamiento | Los accesos con los que aprende el modelo se pueden modificar y nadie lo comprueba: el P3 no protege `access_events` | Alguien carga accesos indebidos en el historial, y el modelo los aprende como normales | Cuando esa persona ingresa indebidamente, el modelo no avisa |

## Dueños

El dueño responde por el riesgo: decide qué se hace con él y si lo que queda se puede aceptar. Los cargos son de una empresa inventada; en este portfolio todos los cumple una sola persona.

| Riesgo | Dueño | Motivo |
|---|---|---|
| R1 · Bitácora | Responsable de seguridad de la información | No puede ser quien administra la base: es quien podría desactivar los triggers |
| R2 · Feriados | Responsable de sistemas | Define quiénes trabajan esos días |
| R3 · Modelo de IA | Responsable del modelo | Decide cuándo se vuelve a entrenar |
| R4 · Código y dependencias | Responsable de desarrollo | Elige las bibliotecas y las actualiza |
| R5 · Conductas sin regla | Responsable de seguridad de la información | Decide qué conductas se vigilan |
| R6 · Datos de entrenamiento | Responsable del modelo | Responde por los datos con los que se entrena |

## Puntaje

Probabilidad × impacto, cada uno del 1 al 3. Es un criterio propio, no una medición.

- **Probabilidad:** 1 = raro, 2 = puede pasar, 3 = frecuente.
- **Impacto:** 1 = molesta, 2 = daña, 3 = es grave.

| Riesgo | Probabilidad | Impacto | Puntaje | Por qué |
|---|---|---|---|---|
| R1 · Bitácora | 2 | 3 | **6** | Hace falta un usuario con mucho permiso, pero si pasa se pierde la evidencia de todo lo demás |
| R3 · Modelo de IA | 3 | 2 | **6** | Las empresas cambian seguido y el modelo no se entera solo; las reglas fijas siguen cubriendo las conductas conocidas |
| R2 · Feriados | 2 | 2 | **4** | Son pocos días al año, y el ingreso queda registrado aunque nadie avise |
| R5 · Conductas sin regla | 2 | 2 | **4** | Nadie sabe que falta una regla hasta que pasa algo, pero el ingreso queda registrado y se puede investigar después |
| R4 · Código y dependencias | 1 | 3 | **3** | El proyecto no está publicado en internet, así que es difícil llegar a él; pero una biblioteca corre con los mismos permisos que el programa |
| R6 · Datos de entrenamiento | 1 | 3 | **3** | Hace falta permiso para escribir en la base, pero el modelo quedaría ciego justo para quien lo engañó |

## Controles

La columna **Evidencia** lleva el archivo que demuestra el control. Queda en "—" hasta que exista, y mientras tanto el control sigue pendiente.

| Riesgo | Control | Tipo | Norma | Etapa | Estado | Evidencia |
|---|---|---|---|---|---|---|
| R1 | Bitácora encadenada con hashes | Detectivo | ISO/IEC 27001:2022, A.8.15 | 3 | Pendiente | — ([avance parcial](#avance-parcial-de-r1)) |
| R2 | Regla que marca los ingresos en feriados sin autorización ([decisión](decisiones/0001-feriados-se-marcan.md)) | Detectivo | ISO/IEC 27001:2022, A.8.16 | 4 | Pendiente | — |
| R3 | Medir si el modelo deja de acertar (deriva) | Detectivo | ISO/IEC 42001:2023, A.6.2.6 | 6 | Pendiente | — |
| R3 | Volver a entrenarlo cuando se comprueba que dejó de acertar | Correctivo | ISO/IEC 42001:2023, A.6.2.6 | 6 | Pendiente | — |
| R3 | Compuerta: una versión no se publica si no llega al mínimo definido o nadie la aprobó | Preventivo | ISO/IEC 42001:2023, A.6.2.5 | 6 | Pendiente | — |
| R4 | Revisar las bibliotecas con pip-audit | Detectivo | ISO/IEC 27001:2022, A.8.8 | 2 | Implementado | [seguridad.yml](../../.github/workflows/seguridad.yml) |
| R4 | Actualizar la biblioteca con la falla y volver a correr las pruebas | Correctivo | ISO/IEC 27001:2022, A.8.8 | 2 | Implementado | Primer caso: [hallazgo 0001](hallazgos/0001-pillow.md) |
| R4 | Revisar el código propio con bandit | Detectivo | ISO/IEC 27001:2022, A.8.28 | 2 | Implementado | [seguridad.yml](../../.github/workflows/seguridad.yml) |
| R5 | Modelo que marca los accesos raros (Isolation Forest) | Detectivo | ISO/IEC 27001:2022, A.8.16 | 5 | Pendiente | — |
| R6 | Guardar la huella (hash) de los datos y compararla antes de entrenar | Detectivo | ISO/IEC 42001:2023, A.7.5 | 5 | Pendiente | — |
| R6 | No entrenar si hay datos vacíos, repetidos o fechas imposibles | Preventivo | ISO/IEC 42001:2023, A.7.4 | 5 | Pendiente | — |

### Avance parcial de R1

El control sigue pendiente hasta completar todo el alcance.

Construido y [probado](pruebas-de-la-bitacora.md), para los hallazgos y sus cambios de estado:

- la [bitácora encadenada](../db/02_regla_bitacora.sql);
- la [comparación](../db/03_verificar_bitacora.sql) con los hallazgos y con el historial del P3;
- la [verificación desde afuera de la base](../anotar.py);
- la [primera anotación real](../anotaciones/anotaciones.csv), que vale desde que está en `main`.

Falta la bitácora de los accesos.

La etapa 2 se hace primero aunque R4 tenga uno de los puntajes más bajos: es corta, y así todo el código que se escriba después ya queda revisado.

## A quién puede perjudicar el modelo

La ISO/IEC 42001:2023 pide mirar también el efecto sobre las personas (6.1.4).

- **Uso previsto:** ordenar qué accesos conviene revisar primero.
- **Daño posible:** que una persona que no hizo nada quede bajo sospecha.
- **Mal uso previsible:** usar el puntaje para evaluar el desempeño de un empleado. No está permitido.
- **Medida:** una marca del modelo es un aviso para revisar, no una prueba. Decide una persona.

## Qué no cubre

- pip-audit solo conoce las fallas ya publicadas: una que nadie descubrió todavía no la ve.
- bandit revisa los archivos `.py`, no los notebooks, y marca formas de escribir código que suelen traer problemas: que no avise no prueba que el código sea seguro.
- Falta definir hasta qué puntaje se acepta un riesgo y cuánto riesgo queda después de cada control.
- No es una declaración de aplicabilidad: se eligieron algunos controles, no se compararon todos los del Anexo A.
- La bitácora de los hallazgos avisa, no impide, y tiene [límites conocidos](pruebas-de-la-bitacora.md#límites-conocidos).
- La huella de los datos detecta los cambios posteriores a guardarla. Si ya estaban alterados, no lo nota.
- Antivirus, redes, copias de seguridad y respuesta a incidentes quedan afuera: el P6 es una simulación con datos inventados y no tiene esa infraestructura.
