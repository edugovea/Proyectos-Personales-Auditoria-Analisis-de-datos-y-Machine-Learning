# 0001 — Un boletín que llega sin normas no cuenta como "funciona"

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

El medidor anotaba "funciona" si la API devolvía el número y la fecha del boletín. El 26/12/2026 empezó a devolverlos sin ninguna norma, y se seguía anotando "funciona".

## Opciones

- **Dejarlo como estaba:** es simple, pero muestra como disponible un servicio que no entrega lo que el monitor necesita.
- **Anotarlo como "falla":** no lo esconde, pero mezcla dos problemas distintos: no contestar y contestar vacío.
- **Agregar "sin normas":** los distingue, a cambio de tener dos porcentajes para leer.

## Decisión

La tercera. Se informa por separado cuántas veces contestó y cuántas entregó las normas.

## Consecuencias

- Las mediciones anteriores no se corrigen, porque no registraron si había normas. Solo dicen si la API contestó.
- No se detecta un boletín que llegue incompleto: con una sola norma ya cuenta como "funciona".
