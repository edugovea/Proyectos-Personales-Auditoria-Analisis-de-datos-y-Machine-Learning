# Cómo se probó la bitácora

**Fecha:** 26/12/2026 · **Riesgo:** R1 · **Pruebas:** [test_bitacora.py](../tests/test_bitacora.py)

Tres preguntas, de menor a mayor exigencia:

| Pregunta | Cómo se prueba |
|---|---|
| ¿Funciona? | Se carga un hallazgo o se cambia su estado, y tiene que quedar anotado |
| ¿Detecta una alteración? | Se altera la base a propósito, y la verificación tiene que avisar |
| ¿Se nota si el control deja de servir? | Se rompe el código a propósito, y las pruebas tienen que fallar |

## Alteraciones a propósito

De 24, la verificación de la base detecta 21:

| Dónde | Qué se alteró | Casos |
|---|---|---|
| Bitácora | Quién hizo un cambio: sin rehacer las huellas, rehaciendo solo la última y rehaciendo hasta el final | 3 |
| Bitácora | La hora de un cambio, corrida 5 segundos y con la huella rehecha | 1 |
| Bitácora | Filas borradas: un alta, un cambio, la primera, la última y todas | 5 |
| Bitácora | La última fila borrada, acomodando también el hallazgo | 1 |
| Bitácora | Dos filas cambiadas de lugar | 1 |
| Bitácora | Cambios inventados: de un hallazgo que no existe, y dos que se anulan entre sí | 2 |
| Hallazgos | Cambiar el estado, cambiar la severidad, borrar uno y cargar uno, sin que se anote | 4 |
| Hallazgos | Un cambio sin anotar seguido de otro anotado | 1 |
| Hallazgos | Cambiar un estado y volverlo atrás, con la regla del P6 apagada | 1 |
| Hallazgos | Uno que nace ya descartado | 1 |
| Historial del P3 | Vaciado | 1 |

Las otras tres son límites conocidos:

| Alteración | ¿Se detecta? |
|---|---|
| Borrar la última fila y acomodar el hallazgo y el historial del P3 | Solo si esa fila ya estaba anotada en GitHub |
| Rehacer toda la cadena y acomodar el hallazgo | Solo si esa parte ya estaba anotada en GitHub |
| Con todas las reglas apagadas, cambiar un estado y volverlo atrás | No |

Las tres están entre las pruebas automáticas: si algún día cambia el resultado, la prueba avisa.

## El margen de un segundo

Se prueba la diferencia final entre la hora de la bitácora y la del historial, que es lo que mira la [decisión 0005](decisiones/0005-margen-de-un-segundo.md):

| Diferencia | ¿Avisa? |
|---|---|
| 0,99 y 1,00 segundos | No |
| 1,01 y 1,50 segundos | Sí |
| −1,50 segundos | Sí |

## El cambio de cadena

Los nueve casos de la [decisión 0006](decisiones/0006-cambio-de-cadena.md) son pruebas automáticas:

| Caso | Resultado |
|---|---|
| Primera instalación | Anota |
| Misma cadena, con una fila nueva | Anota |
| Varias anotaciones pendientes | Anota todas |
| Datos regenerados | Anota la declaración y espera a `main` |
| Cadena comprometida | Anota la declaración y espera a `main` |
| Renglón agregado a mano, con la base alterada | No verifica ni anota |
| Declaración repetida | No verifica ni anota |
| Alteración durante la espera | Avisa el problema |
| Pedir otra cadena cuando hay un problema | Avisa el problema |

## Límites conocidos

Además de las tres alteraciones de arriba, una segunda revisión encontró estos. Se comprobaron y se aceptan:

- **El usuario y la hora de un alta** no figuran en ningún otro registro. Si se cambian y se rehace la cadena, solo los descubre una anotación ya publicada.
- **La fecha de detección** puede ser falsa desde el origen, si se apaga la regla del P3 que la pone.
- **El orden general del historial del P3** no se compara, solo el de los cambios de cada hallazgo.
- **La comparación con los hallazgos** depende de una función de la base. Si se altera esa función, `anotar.py` no nota un cambio hecho solo en los hallazgos.
- **Declarar otra cadena con la publicada sana** no se frena. Queda pendiente, no reemplaza nada hasta entrar en `main` y se descarta borrando su renglón.
- **Borrar el archivo local de anotaciones** se informa como una copia atrasada. La comparación se hace igual, contra `main`.

## Roturas a propósito del código

Es una versión manual y chica de lo que se llama pruebas de mutación (*mutation testing*). Se rompió una cosa por vez, en una copia, y las pruebas fallaron las veintiocho veces:

| Qué se rompió |
|---|
| La huella sin la severidad |
| La regla sin el turno que ordena los cambios simultáneos |
| La verificación, con un margen de 10, de 2 y de 0,1 segundos en vez de 1 (tres roturas) |
| `anotar.py` sin controlar el resumen de la base |
| `anotar.py` sin controlar, en ese resumen, la cantidad de filas |
| `anotar.py` sin controlar, en ese resumen, la cantidad de hallazgos |
| `anotar.py` sin agregar el salto de línea que falta |
| `anotar.py` aceptando un archivo de anotaciones vacío |
| `anotar.py` sin comparar el archivo local con el de `main` |
| `anotar.py` tomando una copia atrasada como un problema |
| `anotar.py` aceptando una cadena sin motivo |
| `anotar.py` aceptando una anotación repetida |
| `anotar.py` usando la dirección de Windows cuando falta la del `.env` |
| `anotar.py` completando el `.env` con valores de Windows |
| `anotar.py` aceptando una dirección incompleta, que PostgreSQL completa por su cuenta |
| `anotar.py` dejando que las variables de PostgreSQL desvíen la conexión |
| `anotar.py` aceptando comillas sin cerrar en el archivo de anotaciones |
| `anotar.py` aceptando una fecha inválida |
| `anotar.py` aceptando la cadena cero |
| `anotar.py` aceptando cualquier base |
| `anotar.py` sin asegurarse de leer el `main` recién bajado |
| `anotar.py` dejando que un renglón agregado a mano reemplace la cadena publicada |
| `anotar.py` abriendo otra cadena al repetir la declaración |
| `anotar.py` dejando que un cambio de cadena pendiente tape una alteración |
| `anotar.py` dejando que pedir otra cadena tape un problema |
| `anotar.py` terminando como si estuviera bien después de un error inesperado |

**Lo que esto no prueba:** que las pruebas noten cualquier otra rotura. Fueron veintiocho, elegidas a mano, y no se repiten solas en cada cambio.

## El instalador

[instalar.py](../instalar.py) tiene sus propias pruebas, en [test_instalar.py](../tests/test_instalar.py):

| Caso | Resultado |
|---|---|
| Base vacía | Instala: 22 hallazgos, 22 filas y 0 problemas. Después se puede anotar |
| Segunda vez, o una tabla ajena | Se niega y no cambia nada |
| Dirección que termina en `iso27001_p6`, pero lleva a otra base | Se niega |
| Variables de PostgreSQL que desvían la conexión, o falta el `.env` | Se niega |
| Falla un SQL, el generador o la verificación final | No queda ninguna tabla |
| La base responde "problemas: 0", pero la cuenta o las huellas no cierran | No queda ninguna tabla |
| Dos instalaciones a la vez | Una termina y la otra se niega |

PostgreSQL guarda qué transacción escribió cada fila. Otra prueba usa ese dato para comprobar que las tablas, los datos, los hallazgos y la bitácora salieron todos de la misma.

También se rompió a propósito, de catorce formas, y las pruebas fallaron las catorce veces:

| Qué se rompió en `instalar.py` |
|---|
| Sin preguntarle a la base cuál es |
| Mirando solo el texto de la dirección |
| Sin controlar que esté vacía |
| Sin el turno que evita dos instalaciones a la vez |
| Confirmando antes de cargar los datos |
| Confirmando antes de verificar |
| Sin mirar los problemas que informa la verificación final |
| Sin controlar que el resumen de la verificación cierre |
| Sin rehacer las huellas fuera de la base |
| Aceptando una bitácora vacía |
| Usando la dirección de Windows |
| Dejando que las variables de PostgreSQL desvíen la conexión |
| Terminando como si estuviera bien después de una falla |
| Instalando aunque se pida la ayuda |

**Qué no cubre:** otro programa que escriba en la misma base durante la instalación, sin pedir el turno.
