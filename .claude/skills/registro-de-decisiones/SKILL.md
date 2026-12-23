---
name: registro-de-decisiones
description: Registra una decisión de Edu sobre un proyecto del portfolio (una regla, un criterio de auditoría, un alcance, una herramienta) en un archivo corto y fechado. Usar cuando se tomó una decisión y alguien podría preguntar "¿por qué se hizo así?". No usar para cambios menores ni para decidir en su lugar.
---

# Registro de decisiones

Un archivo por decisión, para que quede escrito qué se decidió, por qué y qué se descartó.

Se guarda en `docs/decisiones/NNNN-titulo-corto.md`, dentro del proyecto. Cada proyecto lleva su propia numeración, desde 0001, y los números no se reutilizan.

## Pasos

1. Reunir lo que ya está escrito: código, pull request, README y lo que dijo Edu.
2. Completar el formato de abajo. Tiene que entrar en una pantalla.
3. Mostrarle el borrador a Edu y esperar su visto bueno antes de guardarlo.
4. Enlazar la decisión desde el README del proyecto, donde se habla del tema.
5. Pasar la checklist `antes-de-subir`.

## Formato

```markdown
# NNNN — La decisión, dicha en una frase

**Fecha:** DD/MM/AAAA · **Estado:** propuesta, aceptada o reemplazada por NNNN

## Contexto
Qué problema había.

## Opciones
- **Una opción:** qué se gana y qué se pierde.
- **Otra opción:** qué se gana y qué se pierde.

## Decisión
Qué se eligió y por qué.

## Consecuencias
Qué puede salir mal o qué queda sin cubrir.
```

## Reglas

- **No inventar.** Solo van las opciones que se evaluaron de verdad. Si no se evaluó otra, se dice. Si no se sabe la fecha, también.
- **Una decisión aceptada no se edita.** Si cambia el criterio, se escribe otra. En la vieja solo cambia el estado, a "reemplazada por NNNN".
- Las consecuencias incluyen al menos una desventaja.
- Sin nombres de otras personas ni datos del trabajo.
