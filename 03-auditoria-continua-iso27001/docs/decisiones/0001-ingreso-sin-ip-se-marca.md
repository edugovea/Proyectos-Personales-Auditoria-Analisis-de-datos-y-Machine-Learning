# 0001 — Un ingreso fuera de horario sin IP se marca igual

**Fecha:** 23/12/2026 · **Estado:** aceptada

## Contexto

La regla A2 marca los ingresos fuera de horario. Deja afuera la red de procesos automáticos (`10.10.0.0/24`), porque de noche ingresan tareas programadas. Para saber si un ingreso viene de esa red hace falta la IP, y puede faltar.

## Opciones

- **Ignorarlo:** menos falsas alarmas, pero un ingreso real podría pasar sin que nadie lo vea.
- **Marcarlo:** alguien lo revisa, aunque a veces sea una tarea automática.

## Decisión

Se marca. Sin la IP no se puede descartar que haya sido una persona.

## Consecuencias

- Puede haber alguna falsa alarma más.
- La regla sabe *desde dónde* se ingresó, no *quién* lo hizo: si una persona usa la red automática, no la detecta.

La regla está en [`11_fn_detectar_a2.sql`](../../db/motor/11_fn_detectar_a2.sql).
