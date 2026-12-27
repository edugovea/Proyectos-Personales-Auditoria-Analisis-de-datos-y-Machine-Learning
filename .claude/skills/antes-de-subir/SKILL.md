---
name: antes-de-subir
description: Checklist para revisar los cambios de este portfolio antes de un commit o un pull request (pruebas, archivos que no van, datos privados, enlaces y cifras). Usar siempre antes de subir algo. No sirve para decidir si la idea o la regla está bien, eso lo decide Edu.
---

# Antes de subir

Revisar en orden. Cada paso termina con un resultado y su evidencia:

- **PASA** o **FALLA**: se ejecutó y se vio el resultado.
- **NO APLICA**: el cambio no toca eso. Decir por qué.
- **NO EJECUTADO**: no se pudo correr. Nunca contarlo como PASA.

Con un FALLA no se sube: se avisa, se corrige y se vuelve a empezar.

## 1. Revisión automática

Desde la raíz del repositorio:

    py -X utf8 .claude/skills/antes-de-subir/revisar.py

Busca archivos que no van, posibles claves o datos privados, enlaces internos rotos, agentes que puedan hacer algo más que leer y bloqueos de agentes que se hayan sacado. Al final dice qué pruebas corresponden. Un aviso puede ser una falsa alarma: mirarlo y explicarlo, no saltearlo.

## 2. Pruebas del proyecto que cambió

| Proyecto | Desde su carpeta | Necesita |
|---|---|---|
| P3 | `.venv\Scripts\python.exe -m pytest -q` | PostgreSQL prendido. Usa la base `iso27001_test` |
| P5 | `py -m unittest discover tests` | Las versiones de su `requirements.txt`. Con otro `streamlit` fallan pruebas del tablero aunque el código esté bien |
| P6 | `..\03-auditoria-continua-iso27001\.venv\Scripts\python.exe -m unittest discover tests` | PostgreSQL prendido, la base descartable `iso27001_p6_test` (se vacía en cada prueba) y su dirección en `P6_TEST_DATABASE_URL`. Si termina en `OK (skipped=…)`, la bitácora y el instalador no se probaron: es NO EJECUTADO |
| Esta checklist | `py test_revisar.py` | Nada. GitHub Actions corre estas pruebas, pero no `revisar.py` |
| P1, P2, P4 | No tienen pruebas | Anotar NO APLICA y decir qué se comprobó a mano |

Si se corrigió un error, tiene que haber una prueba que falle con la versión anterior.

## 3. Cifras y afirmaciones

- Cada número nuevo o cambiado en un README sale de una corrida, una consulta o una prueba **de hoy**. Anotar de cuál.
- Si el mismo número está en otro README o en la portada, tiene que coincidir.
- No afirmar más de lo que se midió. Lo que no se probó se dice.

## 4. Lectura final

- Leer los cambios completos (`git diff`), no solo el resumen.
- No hay nada privado: nombres de personas, datos del trabajo ni textos con derechos de autor, como las normas ISO.
- Los README mantienen el formato común del portfolio.

## 5. Informe

Mostrar una tabla corta: paso, resultado y evidencia. Después, en una frase, qué no se pudo comprobar.

El commit, el pull request y la fusión los decide Edu.
