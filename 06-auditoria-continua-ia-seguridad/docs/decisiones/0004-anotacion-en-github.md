# 0004 — La última huella se anota en GitHub, después de verificar

**Fecha:** 26/12/2026 · **Estado:** aceptada

## Contexto

La verificación no detecta que alguien rehaga las huellas hasta el final y acomode los demás registros. Hace falta una referencia fuera de la base.

## Opciones

- **Archivo en la misma PC:** es simple, pero lo puede alterar quien altera la base.
- **GitHub:** guarda fecha e historial, pero acá la base y el repositorio son de la misma persona.
- **Otra persona o un servicio externo:** es más independiente, pero suma una dependencia.

## Decisión

GitHub, con estas reglas:

1. **Se verifica** todo día en que la base esté encendida, haya cambios o no.
2. **Se anota** solo si hay filas nuevas, la bitácora da 0 problemas y coinciden todas las anotaciones anteriores de esa cadena.
3. **Qué se anota:** fecha, cadena, última fila y su huella completa. Se agrega un renglón; los anteriores no se tocan.
4. **Cómo:** un programa fuera de la base recalcula las huellas. Verifica y lee la última fila sobre la misma vista, solo con datos confirmados.
5. **Si hay un problema**, no se anota. Se documenta qué se encontró, la causa, la evidencia, la acción y quién autorizó a seguir. La cadena continúa solo si una nueva verificación da bien; si no, se cierra y empieza otra.
6. **Una cadena nueva** la declara una persona, con el motivo. El programa nunca lo supone, tampoco si se regeneran los datos.

## Consecuencias

- Muestra el mecanismo, pero no da independencia real.
- Cada anotación vale desde que entra en `main`, por un PR. Hasta entonces, esas filas no están cubiertas, y pueden pasar más de 24 horas.
- La primera anotación no prueba nada sobre lo anterior.
- El cruce con los hallazgos sigue dependiendo de una función de la base.
- No detecta lo que nunca se anotó, como un cambio de ida y vuelta con todas las reglas apagadas.
