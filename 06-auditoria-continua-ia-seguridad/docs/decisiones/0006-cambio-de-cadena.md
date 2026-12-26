# 0006 — Una cadena nueva reemplaza a la publicada recién cuando entra en `main`

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

La [decisión 0004](0004-anotacion-en-github.md) dice que una cadena nueva la declara una persona y que cada anotación vale desde que entra en `main`. No decía qué pasa mientras tanto. El programa tomaba la cadena más nueva aunque estuviera solo en la PC: con agregar un renglón al archivo local, dejaba de comparar con la publicada.

## Opciones

- **Que la nueva espere:** nada local desplaza lo publicado, pero no se anota hasta fusionar el PR.
- **Avisar y seguir:** no frena nada, pero puede anotar sobre una base alterada y es fácil acostumbrarse al aviso.
- **Dos PR, uno para autorizar y otro para anotar:** separa mejor la autorización, pero acá los dos dependen de la misma persona.

## Decisión

La primera. Mientras el cambio de cadena está pendiente:

1. La declaración queda en el archivo, con su motivo y su huella. Los renglones anteriores no se tocan.
2. Cada corrida posterior da "no verificado" (código 2) y no anota. Si encuentra un problema, manda el problema (código 1).
3. Todas las corridas se registran.
4. No se puede declarar otra cadena hasta publicar la pendiente o descartarla.

No cambia lo demás: en la primera instalación no hay nada publicado que reemplazar, y dentro de una misma cadena puede haber varias anotaciones pendientes.

## Consecuencias

- Las filas que se agreguen durante la espera quedan sin cobertura externa hasta que una anotación posterior que las incluya se incorpore a `main`.
- No evita que se fusione en `main` un cambio indebido: depende de quien revisa el PR, que acá es la misma persona.
- En la primera instalación, hasta publicarla, la referencia local se puede cambiar sin que se note.
- Las cadenas reemplazadas quedan como historial, pero ya no se comparan con la base.
- El registro de corridas queda en la PC y no se publica.
