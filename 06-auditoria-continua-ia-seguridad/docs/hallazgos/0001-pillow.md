# Hallazgo 0001 — El P5 instalaba una versión de `pillow` con 43 fallas conocidas

**Fecha:** 26/12/2026 · **Riesgo:** R4 · **Estado:** 42 fallas con corrección aplicada en el archivo de bibliotecas, 1 con excepción temporal

| | |
|---|---|
| **Condición** | `pip-audit` encontró 43 fallas conocidas en `pillow` 12.3.0, que llega al P5 a través de `streamlit` y `reportlab` |
| **Criterio** | Regla 3 de la [decisión 0002](../decisiones/0002-que-avisos-frenan.md), relacionada con el control A.8.8 de la ISO/IEC 27001:2022 |
| **Causa** | Ningún control revisaba las bibliotecas. Además, `streamlit` 1.64.0 no aceptaba `pillow` 13 |
| **Consecuencia posible** | Una imagen preparada a propósito podría hacer fallar el programa o algo peor. No hay indicios de que haya pasado |
| **Recomendación** | Actualizar las dos bibliotecas, repetir las pruebas y seguir la falla que no tiene arreglo |

## Qué se hizo

- `streamlit` pasó de 1.64.0 a 1.69.0, y `pillow` quedó fijada en 13.0.0. Actualizar solo `streamlit` no alcanzaba: en una computadora con la versión anterior, `pillow` no cambiaba.
- El cambio está en el archivo. Cada computadora ya instalada se actualiza al abrir el tablero con `abrir_tablero.bat` o al reinstalar las bibliotecas; la corrida automática sola no lo hace.
- `pip-audit` pasó de 43 fallas a 1.

## La que queda: CVE-2026-137940

- **Motivo de la excepción:** al 26/12/2026 no hay una versión corregida publicada. También alcanza al P1 y al P4.
- **Exposición:** baja, de forma provisional. La función afectada, `ImageMath`, no aparece en el código de este repositorio. En las pruebas del P5 no se abrió ni se creó ninguna imagen con las operaciones de `pillow` que se midieron.
- **Lo que no se comprobó:** el uso que puedan hacer otras bibliotecas en el P1 y el P4, ni los casos que las pruebas no cubren.
- **Responsable:** el de desarrollo, que en este portfolio es Eduardo Govea.
- **Vence:** el 25/01/2027. Desde ese día vuelve a frenar.
- **Se cierra** cuando haya una versión corregida y la revisión dé limpia sin la excepción.
