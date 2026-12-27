# 🔎 05 - Monitor Normativo BOCBA

✅ **Estado:** completado — motor de vigilancia, buscador por número de boletín y tablero web operativos.

Herramienta de **vigilancia y búsqueda de normativa** publicada en el Boletín Oficial de la Ciudad de Buenos Aires (BOCBA), pensada desde la lógica del auditor: convierte publicaciones normativas dispersas en información consultable, filtrable y documentada, con un **criterio de relevancia explicable** orientado a auditoría, tecnología, datos y control interno.

El usuario de referencia es un **equipo legal / de control** que necesita una gacetilla diaria o semanal de novedades normativas: los criterios apuntan a leyes, designaciones de alto rango, cambios de estructura, informes finales de gestión y materias sensibles.

![Tablero del Monitor Normativo BOCBA: resultados con semáforo de relevancia, etiquetas y filtros](docs/app_resultados.png)

**¿Querés probarlo?** En Windows se abre con doble clic, sin escribir comandos: [cómo hacerlo](#probarlo).

**¿Qué cambió en la última versión?** Está en el [historial de cambios](#historial-de-cambios).

## Resultados

**Alcance:** **19 boletines** de 18 fechas, procesados en diciembre de 2026 con la configuración actual: 17 del 08/06 al 06/07/2026 (sin los del 18 al 23/06; el 02/07 salieron dos) y uno de 2024 y otro de 2025, que sirvieron para probar la búsqueda por número. La API informó 8.035 documentos para esas fechas y se leyeron todos. Hay 5.599 detecciones, que corresponden a **4.767 normas distintas**: algunas se publican en varios boletines (una, en 15), y el monitor las cuenta en cada uno. Las salidas tienen errores conocidos, detallados en [Límites](#límites).

### Salidas en PDF

Tres productos por corrida del motor — la **edición reducida** (las normas ALTA, o las que se elijan desde el tablero; requiere revisión antes de circular), la **gacetilla completa** agrupada por organismo, y el **informe ejecutivo** con tablas por nivel:

<p align="center">
  <img src="docs/gacetilla_reducida.png" width="32%" alt="Edición reducida (solo ALTA)">
  <img src="docs/gacetilla_completa.png" width="32%" alt="Gacetilla completa agrupada por organismo">
  <img src="docs/informe_ejecutivo.png" width="32%" alt="Informe ejecutivo por nivel de relevancia">
</p>

## Cómo funciona

En lugar de depender de buscadores con retraso de indexación, consulta la **API REST oficial del Boletín**, enumera los documentos que esa API informa para cada día, descarga los PDFs, extrae su texto y busca directamente sobre ese contenido.

### Componentes

| Archivo | Qué hace |
|---|---|
| `monitor_bocba_v2.py` | **El motor.** Consulta la API por fecha o rango, descarga los PDFs en paralelo (con caché y reintentos), extrae texto con PyMuPDF, busca keywords/siglas/sinónimos y clasifica cada norma con la matriz de riesgo. Genera reporte JSON, informe ejecutivo PDF y gacetilla PDF. Omite automáticamente los días sin boletín propio (fines de semana/feriados). |
| `informes_pdf.py` | **Los PDF.** Arma el informe ejecutivo, la gacetilla y la edición reducida a partir de un informe ya hecho. No consulta la API ni decide la relevancia. |
| `comun.py` | Las pocas funciones que comparten el monitor y los PDF, como los avisos de lo que no se pudo leer. |
| `medir_api.py` | Mide cada hora, durante 30 días, si la API contesta y si entrega las normas ([por qué se miden por separado](docs/decisiones/0001-que-cuenta-como-funciona.md)). Hay que activarlo; `medir_api.bat` muestra lo medido. |
| `app.py` | **El tablero (Streamlit).** Pantalla de bienvenida, filtros por fecha (Hoy / Esta semana / Rango con calendario), relevancia, temas, palabra clave (filtra los resultados ya detectados; no busca en el texto completo del boletín) y N° de boletín; tabla tipo Excel (AgGrid) con badges, filtros por columna insensibles a tildes y selección de filas; KPIs, gráfico por día, detalle de menciones con página y contexto; descarga de CSV y de la gacetilla filtrada en PDF; y activación de la **automatización diaria** desde la propia interfaz (solo en Windows, con su Programador de tareas; el resto del tablero también funciona en Linux). Si una fecha está en varios reportes, muestra la corrida más nueva, salvo que haya leído menos que una anterior: en ese caso muestra la anterior y avisa. |
| `buscar_bocba.py` | **Búsqueda por número de boletín.** Le pregunta a la API la fecha del número pedido y trae lo publicado ese día. La consulta se probó con números de 1996 a 2026. Analiza el boletín completo con el criterio del monitor o busca una palabra puntual; genera gacetilla PDF y, si se analiza el boletín completo, deja el reporte disponible para la app. |
| `abrir_tablero.bat` | Abre el tablero en Windows con doble clic. La primera vez instala las dependencias. |
| `robot.py` | El robot animado que acompaña la búsqueda de un boletín en el tablero: revuelve papeles mientras descarga, festeja si sale bien y se enoja si falla. Es un dibujo SVG, sin JavaScript. |
| `buscar_palabra.py` | Búsqueda rápida de una palabra o frase libre en el boletín de hoy (o una fecha dada), reutilizando caché y motor. |

### El criterio de relevancia: matriz de riesgo por materia

La decisión de diseño central del proyecto. La pregunta no es cuántas veces aparece un tema, sino si la norma trata **sobre** él o solo lo **menciona**. Eso lo dice el sumario, la frase con la que el Boletín resume cada norma:

| Nivel | Cuándo | Ejemplo real |
| --- | --- | --- |
| **ALTA** | El sumario nombra un tema sensible, o es una Ley, o aprueba o cambia un manual o procedimiento administrativo, o designa, ratifica o acepta la renuncia de un Director General "para arriba" o del titular de un organismo | "Modifica la estructura organizativa del Ministerio de Educación" |
| **MEDIA** | El sumario nombra un tema intermedio, o el texto repite un tema sensible o intermedio (2 menciones o más, contando los anexos) y no es una compra. Los cambios de estructura cuentan solo si están en el sumario | Reclamos por acceso a la información |
| **BAJA** | El resto: una mención suelta, o compras y designaciones comunes | "Aprueba contrato de locación de servicios artísticos" |

* **Temas sensibles e intermedios** (editables en `PISOS`): datos personales, ciberseguridad, control interno, auditoría, transparencia o cambios de estructura son sensibles; IA, sistemas o digitalización son intermedios.
* **Inteligencia artificial:** es ALTA si el sumario la nombra, salvo en compras y designaciones. En los boletines revisados, 11 de cada 13 sumarios que la nombran son compras, muchas de una misma licitación.
* **Procedimientos:** cuentan los "manuales de procedimientos" y los "procedimientos administrativos". La palabra "procedimiento" sola no alcanza, porque también aparece en compras y en protocolos médicos.
* **Una compra común es BAJA**, aunque sus pliegos repitan temas como auditoría o datos personales, que suelen venir en las cláusulas. Una compra *de* ciberseguridad es ALTA, porque el sumario nombra el tema.
* **Cargos altos:** la regla mira el **cargo** y no el organismo: designar a una psicóloga *en* una Subsecretaría no es designar a un Subsecretario.
* **El score** (tema sensible, mención en el cuerpo, cantidad, ubicación y más de un tema) solo ordena dentro de cada nivel. Hasta diciembre de 2026 también podía subir de nivel, y una sola cláusula estándar de contrato alcanzaba para llegar a ALTA.

Ese cambio llevó las ALTA de 1.363 a **42** sobre las mismas 5.595 detecciones: de unas 76 por fecha a unas 2. Con las 4 leyes que antes no se detectaban, hoy son 46.

El resultado es un criterio **explicable**: cada nivel se puede reconstruir a partir del sumario, el tema y las reglas. Que marque menos no prueba que acierte más: todavía falta compararlo contra un conjunto de normas etiquetadas a mano.

## Controles de calidad

"No pude revisar" y "revisé y no hay novedades" son resultados distintos, y el monitor los informa por separado. Cada corrida registra cuántos documentos detectó, cuántos analizó y cuáles no pudo leer. Si la API no responde o falla la descarga de algún documento, el programa termina con código de error. Si no responde, además, los PDF dicen que no se pudo consultar y no se pisa un reporte anterior que sí había funcionado. Si una corrida nueva lee menos que la anterior (porque fallaron descargas o porque la API listó menos documentos), se guarda en un archivo aparte, con la hora en el nombre, y el tablero sigue mostrando la mejor de cada fecha.

Las pruebas simulan esas fallas sin usar internet. También comprueban que el fragmento mostrado contenga el término detectado, que la regla de cargos altos acierte sobre 17 sumarios reales, que el tablero llegue al mismo nivel que el motor, que los PDF se generen con cualquier texto del Boletín y que el tablero abra sin el Programador de tareas:

```powershell
py -m unittest discover tests -v
```

## Límites

Lo observado corresponde a los 19 boletines procesados. Las cantidades cuentan las 5.599 detecciones, incluidas las normas que se repiten de un boletín a otro.

**Qué puede faltar**

* **Normas sin términos vigilados:** salvo las Leyes, que entran siempre, una norma que no contenga ninguno de los términos no aparece en los reportes. En las fechas procesadas quedaron afuera algunos decretos, como el que fija las tarifas de estacionamiento.
* **Períodos largos:** la primera descarga es lenta. Un boletín de 454 documentos tardó 100 segundos y ocupó 8 MB, así que un mes llevaría más de media hora (estimado). Una vez descargado, el tablero filtra en cerca de un segundo con 18 boletines; con varios meses cargados no se probó.
* **Documentos que no se pudieron leer:** si falla la descarga de una norma o de un anexo, o el archivo llega dañado, el monitor analiza lo que sí pudo leer y avisa qué falta en la consola, en los PDF y en el tablero. El faltante sigue sin revisarse hasta que se vuelva a procesar esa fecha, y la tarea diaria solo pide el boletín del día.
* **Anexos escaneados:** el monitor no lee texto dentro de imágenes. Avisa qué anexos no tienen texto legible, enteros o en parte, pero hay que mirarlos a mano: en 21 boletines (los 19 de esta sección más los del 22 y 23/12/2026) son 400 de 2.927 enteros y otros 136 en parte. El aviso nombra los primeros cinco de cada boletín, empezando por los de las normas ALTA; la lista completa queda en el reporte. No distingue una hoja escaneada de una en blanco, y los reportes guardados con una versión anterior no lo muestran hasta volver a procesar esa fecha.

**Qué puede estar mal clasificado**

* **Depende del sumario:** si es muy escueto o no nombra el tema, una norma importante puede quedar en MEDIA o en BAJA. De las 1.363 que antes eran ALTA, 102 pasaron a MEDIA y 1.222 a BAJA, y no se revisaron una por una. Las 42 ALTA son las 39 que quedaron más 3 que subieron. Se nota más en las compras: "Aprueba pliegos y llama a Licitación Pública N° …" no dice qué se compra, y la adquisición de licencias de un software de respaldo queda en BAJA porque el sumario no nombra ningún tema vigilado.
* **Nombrar el tema no siempre es tratar sobre él:** cuatro de las 42 ALTA son renuncias o designaciones de rango menor cuyo sumario nombra el tema solo porque es el área donde trabaja la persona.
* **Leyes:** toda Ley es ALTA, también las que no tienen relación con auditoría, como la que crea el Mes de la Fertilidad: por eso se pueden quitar de la edición reducida. Una Ley de Aprobación Inicial todavía no es ley (falta una segunda votación) y se trata como cualquier otra norma.
* **Cargos altos:** la regla depende de cómo está redactado el sumario (por ejemplo, "como Director General" o "titular de la Dirección General"). En las 5.599 detecciones se activa 5 veces y las 5 son correctas, pero una redacción distinta podría no detectarse.
* **Falsos positivos en "Renuncia / Cese":** la búsqueda ignora tildes y admite sufijos, así que el término "cesar" también detecta el nombre "César".

## Cómo reproducirlo

### Probarlo

En Windows, con [Python 3.11 o posterior](https://www.python.org/downloads/) instalado (probado con 3.14):

1. En la página principal del repositorio, tocar **Code → Download ZIP** y descomprimir el archivo.
2. Entrar en `05-monitor-normativo-bocba` y abrir **`abrir_tablero.bat`** con doble clic. La primera vez instala lo necesario, en una carpeta aparte (`%LOCALAPPDATA%\MonitorBOCBA`). Windows puede pedir confirmación por ser un archivo descargado.
3. En el navegador, tocar **Traer el último boletín**. Suele tardar entre uno y dos minutos.

No necesita usuario ni contraseña, y los boletines quedan solo en esa computadora. Para desinstalarlo alcanza con borrar las dos carpetas.

### Con comandos

```powershell
py -m pip install -r requirements.txt
```

```powershell
# El tablero web
py -m streamlit run app.py

# Vigilancia por fecha
py -X utf8 monitor_bocba_v2.py                          # boletín de hoy
py -X utf8 monitor_bocba_v2.py 24-06-2026               # fecha puntual
py -X utf8 monitor_bocba_v2.py 24-06-2026 01-07-2026    # rango (inclusive)

# Búsqueda por número de boletín
py -X utf8 buscar_bocba.py 7394                    # boletín completo
py -X utf8 buscar_bocba.py 6850 "obra publica"     # una palabra/frase en ese boletín

# Búsqueda de una palabra en el boletín de hoy
py -X utf8 buscar_palabra.py "datos personales"
```

Cada corrida deja en `reportes_bocba/` (carpeta local, excluida del repo): el reporte JSON que alimenta la app, los PDFs de salida y el caché de texto, que hace casi instantáneas las búsquedas repetidas. De cada norma se guarda el enlace oficial; de las ALTA se guarda también el PDF completo con todos sus anexos, en `reportes_bocba/normativas/`.

La app arranca con una pantalla de bienvenida y el usuario decide qué buscar:

![Pantalla de bienvenida de la app](docs/app_bienvenida.png)

## Herramientas y estructura

* **Python** — requests, PyMuPDF (`fitz`), ReportLab, pandas
* **Streamlit** + **streamlit-aggrid** para el tablero (estilo visual basado en Obelisco V2, el sistema de diseño público del GCBA)
* Persistencia en **JSON + caché de texto** (decisión deliberada: simple, portable y auditable a esta escala; migrar a PostgreSQL es evolución posible, no necesidad actual)
* Automatización con el **Programador de tareas de Windows**

La función de cada archivo está en [Componentes](#componentes).

## Historial de cambios

### Diciembre de 2026

Julio dejó la herramienta funcionando; diciembre se dedicó a que se pueda confiar en lo que informa. Última actualización: 26/12/2026.

**Qué normas destaca**

* **Criterio de relevancia nuevo:** el nivel depende de si la norma trata **sobre** un tema, no de cuántas veces lo menciona. Las ALTA bajaron de 1.363 a 42 sobre las mismas detecciones ([detalle](#el-criterio-de-relevancia-matriz-de-riesgo-por-materia)).
* **Las Leyes aparecen siempre, como ALTA**, aunque no tengan ningún término vigilado. Antes se escapaban 4 de las 6 publicadas en los boletines procesados.
* **Más normas de organización como ALTA:** las que regulan el uso de inteligencia artificial, los manuales y procedimientos administrativos, y los cambios de titulares de organismos.
* **Cargos altos mejor detectados:** la regla mira el cargo y no el organismo donde trabaja la persona. Sobre 3.717 normas pasó de 15 activaciones (2 correctas) a 3, todas correctas. Se ajustó con esas mismas normas; al sumar 1.878 más se activó una sola vez, también bien.
* **Motor y tablero con el mismo criterio:** los dos calculan la relevancia con la misma regla y los mismos datos.

**Qué informa y qué avisa**

* **Control de cobertura:** cada corrida registra cuántos documentos detectó, cuántos analizó y cuáles no pudo leer. "No se pudo leer" ya no se confunde con "sin novedades": el aviso aparece en la consola, en los PDF y en el tablero.
* **Un anexo ya no tapa a su norma:** si la norma no se puede leer, no cuenta como analizada aunque su anexo sí se lea, y el aviso dice cuál es para mirarla a mano. Para decidirlo no se cuentan el encabezado ni el pie que el Boletín imprime en cada página, porque un escaneo también los trae. Medido sobre 7.196 normas de 21 boletines, ninguna quedó sin texto.
* **Los anexos se miden hoja por hoja:** el sello del expediente y la hoja de firmas hacían pasar por leído un anexo escaneado. Sobre 2.927 anexos de esos 21 boletines, el aviso pasó de 21 a 400 sin texto, más 136 en parte. Es un aviso y no una falla, porque volver a correr el monitor no lo resuelve.
* **Los PDF aclaran si se usaron filtros:** la gacetilla y la edición reducida dicen cuántas normas quedaron afuera y cuántas son ALTA. Antes, al filtrar por MEDIA, podían decir que no hubo normas de relevancia alta aunque las hubiera.
* **Protección de los resultados:** una corrida que leyó menos documentos no reemplaza a una mejor de la misma fecha. Se guarda aparte y el tablero avisa.
* **Los archivos dañados se avisan:** si un reporte guardado no se puede leer o le falta su contenido, el tablero y sus PDF lo dicen y nombran el archivo. Antes, esa fecha desaparecía sin ningún aviso o el tablero no abría.
* **Evidencia visible:** cada fragmento mostrado contiene el término detectado. Antes, más de la mitad no lo incluía.
* **Anexos de las ALTA:** se guarda el PDF de cada norma ALTA con todos sus anexos, y el monitor avisa si alguno está escaneado y no se puede leer.
* **Avisos solo de lo que se busca:** el tablero ya no muestra los faltantes de otros boletines.
* **La búsqueda diaria avisa si falla:** el tablero decía "Activada" aunque la última corrida hubiera fallado; ahora lo muestra apenas se abre. Tampoco cuenta como buena una corrida que no pudo descargar todos los documentos o guardar el PDF de una ALTA. Además, si el programa se había instalado con doble clic, la búsqueda usaba otro Python, que podía no tener los componentes necesarios. Lo encontró una revisión interna: las pruebas no lo detectaban porque usaban un monitor simulado.
* **Falla de consulta y número inexistente, por separado:** al buscar por número, si la API no responde ya no dice que el boletín no existe.
* **No anuncia un boletín que no leyó:** si la API devuelve otro boletín al buscar por número, el tablero avisa que no lo pudo consultar y no guarda nada. Antes decía que lo había incorporado. Si un día tuvo dos boletines y uno viene vacío o con otra fecha, el día figura como no consultado.
* **Las búsquedas por consola avisan si algo falló:** terminan con código de error si no se pudo descargar una norma o un anexo, o guardar el PDF de una norma ALTA. Los anexos escaneados siguen siendo un aviso.

**Cómo se usa**

* **Edición reducida a elección:** viene con las normas ALTA marcadas, y desde el tablero se puede quitar o agregar cualquiera. Si se cambia, el PDF lo aclara al pie.
* **Cualquier boletín se encuentra por su número:** se le pregunta directamente a la API, en lugar de deducir la fecha. Si un día tuvo dos boletines, se leen los dos.
* **Más fácil de probar:** se abre con doble clic en Windows y un botón trae el último boletín publicado.
* **Funciona con antivirus que revisan las conexiones**, como Avast: antes fallaba con un error de certificado. La verificación de seguridad sigue activa.
* **Más portable:** el tablero también abre fuera de Windows (la automatización diaria sigue siendo solo para Windows) y los PDF se generan aunque el sumario traiga caracteres especiales.

**Controles automáticos:** 167 pruebas verifican que el monitor responda bien ante fallas, como una API caída o una corrida incompleta. Se repiten después de cada cambio.

Los boletines ya cargados se volvieron a procesar con la versión de diciembre: se leyeron todos los documentos que informó la API y no se perdió ninguna norma ya detectada.

### Julio de 2026

* **Matriz de riesgo por materia**, con una regla que buscaba separar las normas *sobre* datos personales de las cláusulas estándar de contrato. Esa regla no alcanzaba y se reemplazó en diciembre.
* **Búsqueda en vivo por número de boletín** desde la app: si no está en la biblioteca local, lo trae del BOCBA al momento (probado con boletines puntuales de 2024 y 2025).
* **Automatización diaria** con el Programador de tareas de Windows, que omite fines de semana y feriados sin boletín propio.
* **Tres salidas PDF por corrida:** informe ejecutivo, gacetilla completa por organismo y edición reducida.
* **Tablero:** pantalla de bienvenida, filtros neutros que decide el usuario y tabla tipo Excel con badges y selección de filas.

## Roadmap

* **Medición del criterio:** etiquetar a mano un conjunto de normas y medir aciertos y errores del criterio, empezando por las que bajaron de ALTA.
* **Feedback del auditor:** botón en la app para marcar alertas como útiles/no útiles — construye el dataset etiquetado.
* **Clasificador ML** (TF-IDF + scikit-learn, o embeddings) entrenado con ese feedback, como módulo opcional con *fallback* a la matriz de reglas — la relevancia nunca deja de ser explicable.
* Búsqueda en vivo por palabra desde el tablero (por número de boletín ya está disponible).
* Ajuste continuo de la matriz de materias y del diccionario de organismos según el uso real.

## Transparencia: rol de la IA en este proyecto

Este proyecto fue desarrollado **con asistencia de IA** (Claude, de Anthropic), y no solo en la interfaz. El front-end, el CSS y el JavaScript de la tabla fueron escritos por IA, ya que no es mi especialidad. También escribió la mayor parte del motor, de las pruebas automáticas, de las correcciones y de la documentación: los commits hechos con su ayuda lo indican en la firma. Las decisiones que definen la herramienta son propias: el enfoque de auditoría, la matriz de riesgo por materia, los criterios de relevancia, la selección de qué vigilar y la revisión de resultados sobre boletines reales. Lo documento porque la transparencia metodológica es parte del oficio de auditar.

## Aviso

Proyecto **personal, educativo y demostrativo**. No es una herramienta oficial del Gobierno de la Ciudad de Buenos Aires ni contiene información interna, reservada o confidencial. Toda la información proviene de fuentes públicas (la API pública del Boletín Oficial). La relevancia y el tipo de acto son inferidos automáticamente y requieren validación profesional.
