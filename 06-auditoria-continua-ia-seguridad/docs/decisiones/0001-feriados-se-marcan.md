# 0001 — En feriados, el P6 marca los ingresos sin autorización; el bloqueo queda para la v2.0

**Fecha:** 24/12/2026 · **Estado:** aceptada

## Contexto

En feriados hay menos personas controlando. La regla A2 del P3 no los conoce: si caen en día hábil y en horario laboral, un ingreso no genera ningún aviso.

## Opciones

- **Marcar:** deja evidencia y no frena a nadie por error, pero avisa después.
- **Bloquear:** evita el daño, pero puede dejar afuera a quien atiende una urgencia. Además, hay que construir una puerta de ingreso simulada, porque el P6 lee ingresos que ya ocurrieron.
- **Las dos juntas:** es lo más completo, pero alarga la etapa 4.

## Decisión

En feriados no se ingresa, salvo personal autorizado. En la v1, el P6 marca los ingresos que no cumplen y recomienda bloquearlos. El bloqueo es el control preferido y queda para la v2.0, para no frenar las demás etapas.

## Consecuencias

- En la v1, el ingreso indebido ocurre y se detecta después.
- Hay que corregir los datos de prueba: de los 110 ingresos en feriados fuera de IT, 109 están cargados como normales y darían falsas alarmas.
- Falta definir quiénes están autorizados y cómo se demuestra.
