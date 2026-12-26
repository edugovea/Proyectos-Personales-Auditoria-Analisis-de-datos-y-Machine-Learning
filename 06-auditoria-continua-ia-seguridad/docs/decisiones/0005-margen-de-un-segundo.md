# 0005 — Se acepta hasta un segundo de diferencia entre la bitácora y el historial del P3

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

La verificación compara la hora de cada cambio de estado en los dos registros. Cada uno la toma por separado, así que pueden coincidir o diferir. Había que definir qué diferencia es normal.

## Opciones

- **Que sean iguales:** daría falsas alarmas, porque los cambios legítimos también suelen diferir, en milésimas.
- **Hasta un minuto:** casi no daría falsas alarmas, pero permite correr una hora hasta 59 segundos sin que se note.
- **Hasta un segundo:** detecta esos corrimientos, con algo más de riesgo de una falsa alarma.

## Decisión

Hasta un segundo. La mayor diferencia medida fue de 0,17 segundos, en 12.881 cambios desde 16 conexiones y con el procesador saturado.

## Consecuencias

- El límite se aplica a la diferencia final entre las dos horas, en valor absoluto, y no a cuánto se corrió una. Como ya podían diferir, un corrimiento de casi un segundo puede detectarse y uno de poco más de un segundo puede pasar.
- Si la computadora se congela justo entre las dos anotaciones, puede dar una falsa alarma que no se corrige sola. Se trata según la [decisión 0004](0004-anotacion-en-github.md).
- Se midió en una sola computadora, con un programa que no está en el repositorio. Muestra lo que pasó en esa medición, no un máximo garantizado: si cambia el equipo, conviene medir de nuevo.
