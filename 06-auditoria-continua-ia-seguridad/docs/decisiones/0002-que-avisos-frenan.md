# 0002 — Los avisos de seguridad graves frenan un cambio; los leves se informan

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

La primera revisión dio 103 avisos de `bandit` en el código y 43 fallas conocidas en una biblioteca del P5. Había que definir cuáles frenan un cambio.

## Opciones

- **Frenar con cualquier aviso:** no se escapa nada, pero hoy frenarían 97 avisos leves, y 73 son los `assert` de las pruebas.
- **Frenar según la gravedad, con excepciones escritas:** frena lo importante, pero un aviso leve puede pasar sin que nadie lo mire.

## Decisión

La segunda:

1. Frena todo aviso medio o alto de `bandit`.
2. Frena todo aviso de clave escrita que detecte `bandit` (B105, B106 y B107), aunque sea leve.
3. Frena toda falla conocida en una biblioteca, salvo una excepción con motivo, responsable y vencimiento.
4. Los demás avisos leves se informan, pero no frenan.
5. Frena si la herramienta no pudo terminar la revisión: "no encontré nada" no es lo mismo que "no pude mirar".

**Excepción vigente:** CVE-2026-137940, de `pillow`, solo en el P1, el P4 y el P5. El motivo y la evidencia están en la [ficha del hallazgo](../hallazgos/0001-pillow.md). Responde el responsable de desarrollo y vence el 25/01/2027: desde ese día vuelve a frenar.

## Consecuencias

- Un aviso leve que importe puede pasar.
- Un problema de conexión también frena. Se resuelve volviendo a correr la revisión.
- `pip-audit` revisa una instalación nueva, no lo que cada computadora ya tiene instalado.
- `bandit` reconoce las claves por el nombre en inglés: detecta `password = "..."`, pero no `clave = "..."` ni una clave dentro de la dirección de una base. La checklist local busca más casos, pero no corre en GitHub.
- Los notebooks quedan afuera de las dos herramientas, incluidas las bibliotecas que instalan ellos mismos, como `transformers` en el P4.
