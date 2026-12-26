# 0003 — En la huella de la bitácora entran todos los datos del hallazgo

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

El P3 impide modificar los hallazgos con reglas de la base, pero el dueño de la base puede desactivarlas. El P6 suma una bitácora encadenada: cada fila lleva una huella calculada con sus datos y la huella anterior. Había que definir qué datos entran.

## Opciones

- **Todos los datos:** cualquier cambio en los datos de una fila altera su huella, pero si el P3 suma una columna, hay que agregarla también acá.
- **Dejar alguno afuera:** es más corto, pero ese dato se puede cambiar sin que se note. Se probó sin la severidad: pasar de "Crítica" a "Baja" dio la misma huella.

## Decisión

La primera. En todas las filas entra la huella anterior, y además:

- **Al crearse un hallazgo:** número, evento de origen, regla, control ISO, severidad, evidencia, estado, fecha y usuario de la base que lo cargó.
- **Al cambiar de estado:** número de hallazgo, estado anterior, estado nuevo, quién y cuándo.

Se empieza por los hallazgos. Los accesos van después, con el mismo mecanismo.

## Consecuencias

- Detecta un cambio, no lo impide.
- No dice si el dato era verdadero cuando se registró.
- El usuario de la base no siempre identifica a una persona: si alguien entra con el usuario que usa el motor, no se distinguen.
- La cadena sola no detecta que borren las últimas filas ni que recalculen todo. Hace falta una referencia fuera de la base: la define la [decisión 0004](0004-anotacion-en-github.md).
- Hasta que se sumen los accesos, alguien puede alterar uno antes de que corra el motor, y el hallazgo no aparece.
