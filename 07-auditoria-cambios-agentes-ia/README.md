# 🤖 Auditoría Continua de Cambios con Agentes de IA

🚧 **Estado:** En diseño · próximamente. Este documento describe lo que se va a construir; todavía no hay código ni resultados.

> **Continuación de los Proyectos 3 y 6.** El P3 audita *accesos*, el P6 va a auditar un *modelo* y el P7 va a auditar *cambios a producción* con ayuda de agentes de IA, midiendo también cuánto se equivocan esos agentes.

Antes de llegar a producción, un cambio de software debería tener revisión y pruebas. Es un control habitual en auditoría de sistemas (ISO/IEC 27001:2022, A.8.32, gestión de cambios) que suele probarse sobre una muestra.

La idea es revisar **todos** los cambios de un período: el código verifica lo objetivo, los agentes de IA opinan donde hace falta criterio y una persona decide los casos importantes.

**Datos previstos:** pull requests públicos de proyectos de código abierto en GitHub. Se van a informar resultados agregados del proceso, sin señalar personas.

## Cómo va a funcionar

El flujo se va a orquestar con **n8n**, con tres agentes, cinco controles en código y una aprobación humana.

**Agentes**

| Agente | Qué va a hacer |
|---|---|
| Analista | Evaluar si la descripción coincide con los archivos cambiados y si el cambio es riesgoso |
| Verificador | Revisar ese dictamen con otro modelo, usando solo la evidencia guardada |
| Centinela de seguridad | Buscar instrucciones escondidas en los textos que leen los agentes (*prompt injection*) |

**Controles en código**

1. Que haya aprobado alguien distinto del autor.
2. Que las pruebas automáticas hayan pasado.
3. Que la respuesta de cada agente tenga el formato correcto.
4. Que las discrepancias entre analista y verificador lleguen a una persona.
5. Que cada paso quede en una bitácora encadenada con hashes.

**Aprobación humana:** una persona aprueba los hallazgos de riesgo alto antes del informe.

### Etapas

- [x] Definir el alcance, los roles y los controles
- [ ] Versión mínima: un repositorio, un mes de cambios, analista y verificador, 20 casos etiquetados y 10 errores plantados
- [ ] Segunda versión: centinela de seguridad y aprobación humana
- [ ] Informe con resultados y tasa de error de cada agente

## Controles de calidad

**Quién evalúa a los agentes**

Cada agente, incluido el verificador, se va a medir con casos etiquetados por una persona: errores plantados a propósito mezclados con casos correctos. Se va a informar:

- cuántos errores detecta;
- cuántas falsas alarmas da.

Los permisos se van a limitar por configuración y no solo por instrucciones: por ejemplo, el verificador no va a tener herramientas de escritura ni acceso a internet. Solo se va a sumar otro agente si la medición muestra un hueco que el código no puede cubrir.

## Límites

- Es un proyecto personal y educativo; no reemplaza una auditoría ni certifica cumplimiento.
- Un pull request público muestra solo una parte del proceso de cambios de una organización.
- El diseño puede cambiar a partir de lo que muestren las mediciones.

## Herramientas previstas

`Python` · `n8n` · `Docker` · `API de GitHub` · `Pydantic` · `LLM` · *(marco: ISO/IEC 27001:2022, A.8.32)*
