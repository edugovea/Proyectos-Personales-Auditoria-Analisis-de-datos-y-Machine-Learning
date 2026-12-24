# 0002 — Un ticket cuenta solo si tiene al menos una letra o un número

**Fecha:** 24/12/2026 · **Estado:** aceptada

## Contexto

Las reglas A3 y A5 marcan a quien pasa a administrador, o lo intenta, sin ticket de aprobación. Un ticket vacío o con espacios ya contaba como ausente, pero un tabulador o un guion pasaban como si fueran una aprobación.

## Opciones

- **Dejarlo como estaba:** no hay que cambiar nada, pero un guion alcanza para esconder el cambio.
- **Pedir al menos una letra o un número:** frena los tickets sin contenido, pero no dice si el ticket es verdadero.
- **Comprobar que exista y que corresponda a esa persona:** es el control completo, pero necesita una lista de tickets aprobados que el proyecto no tiene.

## Decisión

Se pide al menos una letra o un número. Es lo que se puede comprobar con los datos que hay. La comprobación completa se propone para el P6, que va a tener su propia base.

## Consecuencias

- Un ticket inventado, como "7", sigue pasando.
- Un ticket verdadero de otra persona también.

La regla está en [`12_fn_detectar_a3.sql`](../../db/motor/12_fn_detectar_a3.sql) y [`14_fn_detectar_a5.sql`](../../db/motor/14_fn_detectar_a5.sql).
