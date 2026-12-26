"""
Monitor BOCBA v2 - Vigilancia del Boletin Oficial de la CABA (enfoque PDF directo)
==================================================================================
A diferencia de la v1, NO usa el buscador normativo (/normativaba), que tiene
retraso de indexacion y a veces tira 500. En cambio:

  1. Pide el boletin del dia via API REST oficial (api-restboletinoficial)
  2. Enumera TODOS los documentos publicados ese dia
  3. Descarga cada documento (/download/{id}) y extrae su texto con fitz
  4. Busca las keywords en el texto (deterministico, con contexto y nro de pagina)
  5. Genera reporte JSON + resumen en consola + PDF ejecutivo + Gacetilla

Esto detecta lo que realmente salio en el boletin, sin depender de ningun indice.

Requisitos:
  py -m pip install requests pymupdf reportlab

Uso:
  py monitor_bocba_v2.py                          # boletin de hoy
  py monitor_bocba_v2.py 16-06-2026               # fecha puntual (dd-mm-yyyy)
  py monitor_bocba_v2.py 08-06-2026 12-06-2026    # rango de fechas (inclusive)
"""

import sys
import re
import json
import time
import unicodedata
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

# Certificados de Windows en lugar de los que trae Python. Un antivirus que
# revisa las conexiones (Avast) las firma con un certificado propio, que Windows
# reconoce y Python no. La verificacion sigue activa.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass   # sin truststore funciona igual, salvo con ese tipo de antivirus

import requests

# Consola en UTF-8: que las tildes y enies se vean bien en Windows.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    import fitz  # PyMuPDF
except ImportError:
    print("Falta PyMuPDF. Instalalo con:  py -m pip install pymupdf")
    sys.exit(1)

# reportlab es opcional: si no esta, el script funciona igual pero sin PDF.
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                    Table, TableStyle)
    REPORTLAB_OK = True
except ImportError:
    REPORTLAB_OK = False

# ----------------------------------------------------------------------
# CONFIGURACION
# ----------------------------------------------------------------------

KEYWORDS = [
    "Analisis y Datos",
    "digitalizacion",
    "datos personales",
    "ciberseguridad",
    "inteligencia artificial",
    "sistema informatico",
    "seguridad informatica",
    "Sindicatura General",
    "auditoria",
    # Control interno y transparencia
    "control interno",
    "acceso a la informacion",
    "transparencia activa",
    "mesa de entradas",
]

# Siglas: coincidencia EXACTA, sin sufijos.
SIGLAS = [
    "DGAYD",
    "SGCBA",
    "OFIP",
    "DGAIGA",
]

# Sinonimos / terminos relacionados. Cada CONCEPTO (la clave, que es como se
# muestra en los reportes) agrupa todas sus variantes. Al buscar cualquiera de
# las variantes, el hallazgo se reporta bajo el nombre del concepto.
# Editable: agrega o saca conceptos y variantes segun lo que necesites vigilar.
# Nota: la busqueda ignora acentos y, salvo siglas, admite sufijos (designa ->
# designar, designacion, designase...). Por eso conviene usar la raiz corta.
SINONIMOS = {
    "Designacion de personal": [
        "designa", "design", "nombramiento", "nombrar",
        "asignar funciones", "cubrir el cargo", "cubrir cargo",
    ],
    "Renuncia / Cese": [
        "acepta la renuncia", "renuncia", "cesar", "cese",
        "limitar los servicios", "dejar sin efecto la designacion",
    ],
    "Contratacion": [
        "contratacion", "licitacion", "adjudica", "locacion de servicios",
        "compra directa", "orden de compra",
    ],
    # Organizacion del Estado y cierre de gestion
    "Cambio de estructura": [
        "estructura organizativa", "estructura organica",
        "misiones y funciones", "modifica la estructura",
    ],
    "Informe Final de Gestion": [
        "informe final de gestion",
    ],
    "Ley de Modernizacion": [
        "ley 3.304", "ley n 3.304", "ley de modernizacion",
    ],
}

# ----------------------------------------------------------------------
# MATRIZ DE RIESGO POR MATERIA (criterio de auditoria)
# ----------------------------------------------------------------------
# Nivel que alcanza una norma cuando su SUMARIO nombra el tema. Si el tema solo
# aparece en el texto, llega como mucho a MEDIA (ver clasificar_relevancia).
# Editable: mover materias entre pisos.
PISOS = {
    "ALTA": [
        # Riesgo legal / control interno
        "datos personales", "ciberseguridad", "seguridad informatica",
        "Sindicatura General", "SGCBA", "auditoria", "DGAYD",
        "control interno", "OFIP", "acceso a la informacion",
        "transparencia activa", "DGAIGA",
        # Cambios en la organizacion y cierres de gestion
        "Informe Final de Gestion", "Cambio de estructura",
    ],
    "MEDIA": [
        "inteligencia artificial", "sistema informatico", "digitalizacion",
        "Analisis y Datos", "mesa de entradas", "Ley de Modernizacion",
    ],
    "BAJA": [
        # Rutina administrativa: solo sube por un cargo alto o por otro tema
        "Designacion de personal", "Renuncia / Cese", "Contratacion",
    ],
}

API = "https://api-restboletinoficial.buenosaires.gob.ar"

HEADERS = {
    # Se identifica como lo que es, en vez de simular un navegador.
    "User-Agent": "MonitorNormativoBOCBA/2.0 (proyecto educativo no oficial)",
    "Accept": "application/json, text/plain, */*",
}

# Al lado de este archivo, se corra desde donde se corra.
CARPETA = Path(__file__).resolve().parent / "reportes_bocba"
CACHE_PDF = CARPETA / "cache_pdf"
NORMATIVAS = CARPETA / "normativas"   # PDFs de las normas que matchean
TIMEOUT = 60
CONTEXTO_CHARS = 120
INCLUIR_ANEXOS = True
INCLUIR_VARIANTES = True
MAX_WORKERS = 8       # descargas en paralelo (subir/bajar segun tu conexion)
REINTENTOS = 2        # reintentos ante errores 5xx / red intermitente
# Niveles cuyos PDF (la norma y TODOS sus anexos) se archivan en normativas/.
# Solo las ALTA: guardar todo ocupaba unos 93 MB por boletin. Para analizar no
# hace falta, porque el texto queda en cache_pdf/.
NIVELES_A_GUARDAR = ("ALTA",)
# Con menos caracteres propios que esto, se consideran sin texto legible: muchos
# escaneos solo traen escrito el titulo o la firma. La norma mas corta de las 7.196
# medidas tiene 192.
MIN_TEXTO_NORMA = 100
# Los anexos se miden hoja por hoja: sumado, el sello de un escaneo largo pasaba por
# texto. Hay anexos legibles muy cortos (una tabla de un renglon tiene unos 90).
MIN_TEXTO_HOJA = 50
# Lo que el Boletin imprime en cada pagina (encabezado, lema del anio, puntos y pie).
# Un escaneo tambien lo trae: si se contara, pareceria leido.
PLANTILLA = [re.compile(p) for p in (
    r"Gobierno\s+de\s+la\s+Ciudad\s+Autónoma\s+de\s+Buenos\s+Aires",
    r"[“\"]\s*20\d\d\s*[-–][^”\"]{5,220}[”\"]",
    r"[….]{4,}",
    r"Boletín\s+Oficial\s+de\s+la\s+Ciudad\s+Autónoma\s+de\s+Buenos\s+Aires"
    r"\s*-\s*Nro\s*\d+\s*-\s*\d\d/\d\d/\d{4}",
    # El sello del expediente, en cada hoja de los anexos.
    r"[A-Z]{2,8}-20\d\d-\s*\d+\s*-\s*GCABA-?\s*[A-Z0-9_#-]*",
    r"[Pp][áa]gina\s+\d+\s+de\s+\d+",
    r"Este\s+documento\s+fue\s+Aprobado\s+y\s+Firmado\s+Electrónicamente",
    r"Documento\s+firmado\s+con\s+firma\s+digital\s+remota[^.]*\.506\)[^.]*\.")]
# La agrega el sistema al final de los anexos: dice quien firmo, no que se aprobo.
HOJA_DE_FIRMAS = re.compile(r"Hoja\s+Adicional\s+de\s+Firmas", re.I)


# ----------------------------------------------------------------------
# UTILIDADES
# ----------------------------------------------------------------------

def norm(s: str) -> str:
    """Sin acentos, minusculas."""
    return (unicodedata.normalize("NFKD", s)
            .encode("ascii", "ignore").decode().lower())


@lru_cache(maxsize=None)
def _largo_norm(c: str) -> int:
    return len(norm(c))


def posiciones_originales(s: str) -> list:
    """
    Para cada caracter de norm(s), su posicion en s. Hace falta porque norm()
    cambia el largo: "…" pasa a ser "...", y "°" o las comillas se pierden.
    """
    return [i for i, c in enumerate(s) for _ in range(_largo_norm(c))]


# Materia (normalizada) -> piso. Se arma aca porque necesita norm().
PISO_MATERIA = {norm(m): nivel for nivel, ms in PISOS.items() for m in ms}

# Reglas especiales por tipo de norma (se evaluan sobre el sumario/cita):
#  - Designaciones y renuncias importan de Director General "para arriba"
#    (DG, subsecretarios, secretarios, ministros, autoridades fuera de nivel).
#  - Importa el CARGO, no el organismo: "designa como psicologa en la
#    Subsecretaria de..." no es un cargo alto. Por eso el cargo tiene que venir
#    justo despues de "como", "cargo de" o "designa", o ser "titular de" un
#    organismo de ese rango.
RE_ACTO_PERSONAL = re.compile(r"\b(design|ratific|renunci|cesa|cese)")
RE_CARGO_ALTO = re.compile(
    r"\b(?:como|cargo de|design\w*)\s+(?:"
    r"(?:director\w* general\w*|subsecretari[oa]s?|secretari[oa]s?|ministr[oa]s?)\b"
    r"|titular(?:es)? de(?:l| la)? (?:direccion general|subsecretaria|secretaria"
    r"|ministerio|organismo fuera de nivel|oficina de integridad publica"
    r"|agencia|ente|instituto)\b"
    # "Designa autoridades en la Secretaria...": el sumario no dice que cargos
    # son. Las autoridades de mesa son de una eleccion, no del organismo.
    r"|(?:nuevas )?autoridades\b(?! de (?:mesa|comicio))"
    r")")

# Temas intermedios que suben a ALTA cuando el sumario los nombra, salvo que sea
# una compra o un acto de personal: importa la norma que regula el uso de IA, no
# cada licitacion de un curso o una consultoria.
ALTA_SALVO_RUTINA = {"inteligencia artificial"}

# Como tiene que trabajar un organismo. Pide "administrativo" o "manual" porque
# "procedimiento" solo trae compras y protocolos medicos o tecnicos.
RE_PROCEDIMIENTO = re.compile(
    r"\b(?:aprueba|modifica|sustituye|actualiza|deroga)\W+(?:\w+\W+){0,4}"
    r"(?:manual(?:es)? de procedimientos?|procedimientos? administrativos?)\b")

# Una compra comun (sumario o tipo de norma). "contratacion" va en singular: el
# plural suele ser el nombre de un area (Direccion General Compras y
# Contrataciones), no una compra.
RE_COMPRA = re.compile(
    r"\b(?:licitaci|licitatori|contratacion\b|pliegos?\b|(?:pre)?adjudica"
    r"|(?:orden|ordenes|procesos?) de compra)")

# Menciones que se guardan por termino y seccion. Son 5 porque el puntaje suma
# a partir de 5: asi el tablero llega al mismo resultado que el monitor.
MAX_MENCIONES = 5


def log(msg: str):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def leer_fecha(texto):
    """
    Convierte una fecha a date, venga como dd/mm/aaaa, dd-mm-aaaa o ISO
    (aaaa-mm-dd, con o sin hora). None si no se entiende.
    """
    texto = str(texto or "").strip()
    for formato, parte in (("%d/%m/%Y", texto), ("%d-%m-%Y", texto),
                           ("%Y-%m-%d", texto[:10])):
        try:
            return datetime.strptime(parte, formato).date()
        except ValueError:
            pass
    return None


def fecha_escrita(texto):
    """
    La fecha que se escribio en la consola, o corta el programa si no existe.
    Sin este control, una fecha mal escrita llegaba a la API y al nombre del
    reporte.
    """
    fecha = leer_fecha(texto)
    if fecha is None:
        sys.exit(f"Fecha inválida: '{texto}'. Escribila como dd-mm-aaaa, "
                 "por ejemplo 06-07-2026.")
    return fecha


def rango_fechas() -> list:
    """Las fechas a procesar (dd-mm-aaaa), segun los argumentos de la consola."""
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        sys.exit(0)
    if len(args) > 2:
        sys.exit("Se esperaba una fecha, o dos para un rango (dd-mm-aaaa).")
    if not args:
        return [date.today().strftime("%d-%m-%Y")]
    desde, hasta = fecha_escrita(args[0]), fecha_escrita(args[-1])
    if hasta < desde:
        desde, hasta = hasta, desde
    fechas = []
    actual = desde
    while actual <= hasta:
        fechas.append(actual.strftime("%d-%m-%Y"))
        actual = date.fromordinal(actual.toordinal() + 1)
    return fechas


# ----------------------------------------------------------------------
# API REST
# ----------------------------------------------------------------------

# Una Session por hilo: requests.Session no es 100% thread-safe para compartir.
_thread_local = threading.local()


def _session_hilo():
    s = getattr(_thread_local, "session", None)
    if s is None:
        s = requests.Session()
        _thread_local.session = s
    return s


def _http_get(session, url, **kwargs):
    """GET con reintentos ante 5xx / errores de red intermitentes."""
    ultimo = None
    for intento in range(REINTENTOS + 1):
        try:
            r = session.get(url, headers=HEADERS, timeout=TIMEOUT, **kwargs)
            if r.status_code >= 500:
                ultimo = requests.HTTPError(f"{r.status_code} Server Error: {url}")
                time.sleep(0.5 * (intento + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            ultimo = e
            time.sleep(0.5 * (intento + 1))
    raise ultimo


def api_get(session, path):
    r = _http_get(session, API + path)
    try:
        return r.json()
    except ValueError:
        return r.text


class ErrorConsulta(Exception):
    """No hubo respuesta util de la API: no dice nada sobre si el boletin existe."""


def consultar_boletin(session, clave):
    """
    (numero, fecha) del boletin que da la API para una fecha o un numero. Si no
    existe, la API contesta igual, con el ultimo publicado: hay que comparar.
    """
    if isinstance(clave, date):
        clave = clave.strftime("%d-%m-%Y")
    try:
        data = api_get(session, f"/obtenerBoletin/{clave}/true")
    except Exception as e:
        raise ErrorConsulta(str(e)) from e
    if not isinstance(data, dict):
        raise ErrorConsulta("la respuesta no es un boletin")
    b = data.get("boletin") if isinstance(data.get("boletin"), dict) else data
    try:
        numero = int(b.get("numero") or 0)
    except (TypeError, ValueError):
        raise ErrorConsulta("el numero de boletin no es legible") from None
    publicado = leer_fecha(b.get("fecha_publicacion"))
    if publicado is None:
        raise ErrorConsulta("la fecha del boletin no es legible")
    return numero, publicado


def resolver_fecha_boletin(session, numero):
    """
    Fecha de publicacion del boletin N `numero`, o None si ese numero no existe.
    Si no se pudo consultar levanta ErrorConsulta.
    """
    encontrado, publicado = consultar_boletin(session, int(numero))
    return publicado if encontrado == int(numero) else None


def extraer_ids(obj, encontrados=None):
    if encontrados is None:
        encontrados = {}
    if isinstance(obj, dict):
        id_val = None
        for k in ("id_norma", "id_documento", "iddocumento", "id", "documento_id"):
            if k in obj and isinstance(obj[k], (int, str)) and str(obj[k]).isdigit():
                id_val = int(obj[k])
                break
        if id_val and id_val > 10000:
            anexos_urls = []
            for ax in (obj.get("anexos") or []):
                if isinstance(ax, dict):
                    u = ax.get("filenet_firmado") or ax.get("url") or ""
                    if u:
                        anexos_urls.append(u)
            encontrados[id_val] = {
                "cita": str(obj.get("nombre") or "").strip(),
                "desc": str(obj.get("sumario") or obj.get("descripcion") or "").strip(),
                "url_norma": str(obj.get("url_norma") or "").strip(),
                "anexos": anexos_urls,
            }
        for v in obj.values():
            extraer_ids(v, encontrados)
    elif isinstance(obj, list):
        for item in obj:
            extraer_ids(item, encontrados)
    return encontrados


def _bajar_pdf_paginas(session, url):
    if not url:
        return []
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    r = _http_get(session, url)
    contenido = r.content
    # La API publica siempre PDF. Otra cosa (ej. una pagina de mantenimiento con
    # codigo 200) no es la norma: es una falla, no un documento sin coincidencias.
    if contenido[:4] != b"%PDF":
        raise ValueError("la respuesta no es un PDF")
    with fitz.open(stream=contenido, filetype="pdf") as doc:
        paginas = [p.get_text() for p in doc]
    if not paginas:
        raise ValueError("el PDF no tiene paginas")
    return paginas


def _slug(texto: str, max_len: int = 80) -> str:
    """Convierte una cita en un nombre de archivo seguro."""
    base = norm(texto).strip()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return (base[:max_len] or "doc").rstrip("_")


def guardar_normativa(session, doc_id, info, relevancia, carpeta_dia):
    """
    Descarga y guarda en disco el PDF de la norma (y sus anexos) que matcheo,
    organizado por nivel de relevancia. Devuelve (archivos guardados, fuentes
    que no se pudieron guardar).
    """
    destino = carpeta_dia / relevancia
    destino.mkdir(parents=True, exist_ok=True)
    base = f"{_slug(info.get('cita', '') or f'doc_{doc_id}')}__{doc_id}"

    objetivos = [("Norma", "", info.get("url_norma", ""))]
    if INCLUIR_ANEXOS:
        for n, u in enumerate(info.get("anexos", []), 1):
            objetivos.append((f"Anexo {n}", f"_anexo{n}", u))

    creados, faltan = [], []
    for nombre, sufijo, url in objetivos:
        if not url:
            continue
        ruta = destino / f"{base}{sufijo}.pdf"
        if ruta.exists():
            creados.append(ruta)
            continue
        if url.startswith("http://"):
            url = "https://" + url[len("http://"):]
        try:
            r = _http_get(session, url)
            if r.content[:4] != b"%PDF":
                raise ValueError("la respuesta no es un PDF")
            ruta.write_bytes(r.content)
            creados.append(ruta)
        except Exception as e:
            log(f"    (no se pudo guardar {nombre} de {doc_id}: {e})")
            faltan.append(nombre)
    return creados, faltan


def _legible(paginas, minimo):
    texto = " ".join(paginas)
    for parte in PLANTILLA:
        texto = parte.sub(" ", texto)
    return len("".join(texto.split())) >= minimo


def hojas_sin_texto(paginas):
    """(hojas de un anexo sin texto legible, total de hojas), sin la de firmas."""
    hojas = [p for p in paginas if not HOJA_DE_FIRMAS.search(p)]
    return sum(not _legible([p], MIN_TEXTO_HOJA) for p in hojas), len(hojas)


def descargar_texto(session, doc_id, info):
    """
    Texto por pagina de la norma y sus anexos.
    Devuelve (fuentes, fallos): `fallos` nombra lo que no se pudo leer, para
    que quien llama analice lo que si hay y avise lo que falta.
    """
    urls = {"Norma": info.get("url_norma", "")}
    if INCLUIR_ANEXOS:
        for n, url_ax in enumerate(info.get("anexos", []), 1):
            urls[f"Anexo {n}"] = url_ax

    cache_file = CACHE_PDF / f"{doc_id}_pag.json"
    fuentes = {}
    if cache_file.exists():
        try:
            fuentes = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    # Una fuente vacia en el cache es una descarga que fallo en una version
    # anterior: se vuelve a pedir solo esa.
    pendientes = [n for n, url in urls.items() if url and not fuentes.get(n)]
    if fuentes and not pendientes:
        return fuentes, []

    fallos = []
    for nombre in pendientes:
        try:
            fuentes[nombre] = _bajar_pdf_paginas(session, urls[nombre])
        except Exception as e:
            log(f"    ({nombre} de {doc_id} no se pudo leer: {str(e)[:120]})")
            fuentes[nombre] = []
            fallos.append(nombre)
    # Si algo fallo NO se cachea: un cache vacio taparia el documento como
    # "leido sin coincidencias" (falso negativo) en todas las corridas futuras.
    if not fallos:
        cache_file.write_text(json.dumps(fuentes, ensure_ascii=False), encoding="utf-8")
    return fuentes, fallos


# ----------------------------------------------------------------------
# COBERTURA: que se pudo leer y que no
# ----------------------------------------------------------------------
# "No pude revisar" y "revise y no hay nada" son resultados distintos. Estas
# funciones hacen que la diferencia llegue a la consola, los PDF y el tablero.

def _citas(docs):
    citas = [d.get("cita") or f"Doc {d.get('doc_id')}" for d in docs]
    return "; ".join(citas[:5]) + ("; ..." if len(citas) > 5 else "")


def avisos_cobertura(informe):
    """Lista de avisos sobre lo que NO se pudo revisar (vacia si todo se leyo)."""
    avisos = list(informe.get("avisos", []))
    for dia in informe.get("dias", []):
        fecha = dia.get("fecha", "")
        if dia.get("error"):
            avisos.append(f"NO SE PUDO CONSULTAR el boletín del {fecha}. No significa "
                          "que no haya novedades: hay que volver a procesar esa fecha.")
            continue
        if dia.get("ultima_fallida"):
            avisos.append(f"NO SE PUDO CONSULTAR el boletín del {fecha} en la última "
                          "corrida; se muestra una anterior.")
        if dia.get("ultima_incompleta"):
            avisos.append(f"Boletín del {fecha}: la última corrida leyó menos "
                          "documentos; se muestra una anterior, que leyó más.")
        total = dia.get("docs_detectados", 0)
        fallidos = dia.get("docs_fallidos", [])
        if fallidos:
            avisos.append(f"Boletín del {fecha}: {len(fallidos)} de {total} documentos "
                          f"no se pudieron leer completos ({_citas(fallidos)}).")
        if dia.get("docs_sin_texto"):
            # Los reportes viejos guardaban la cantidad, sin decir cuales.
            cuales = _citas(dia.get("normas_sin_texto") or [])
            avisos.append(f"Boletín del {fecha}: {dia['docs_sin_texto']} de {total} "
                          "normas no tienen texto legible (posible PDF escaneado): hay "
                          "que mirarlas a mano" + (f" ({cuales})." if cuales else "."))
        for clave, problema in (
                ("anexos_sin_texto", "tienen anexos sin texto legible, "
                                     "enteros o en parte (posible escaneo u hoja en "
                                     "blanco): hay que mirarlos a mano"),
                ("docs_sin_guardar", "de relevancia ALTA quedaron con PDF sin guardar")):
            docs = dia.get(clave) or []
            if docs:
                lista = "; ".join(("(ALTA) " if d.get("relevancia") == "ALTA" else "")
                                  + f"{d.get('cita') or d.get('doc_id')}: "
                                  f"{', '.join(d['fuentes'])}" for d in docs[:5])
                avisos.append(f"Boletín del {fecha}: {len(docs)} documentos {problema} "
                              f"({lista}{'; ...' if len(docs) > 5 else ''}).")
    return avisos


def frase_sin_resultados(informe, normal, que="Ninguna coincidencia"):
    """
    Que decir cuando no hay hallazgos: `normal` solo vale si se leyo todo. `que`
    nombra lo que no hubo cuando falto leer algo.
    """
    dias = informe.get("dias", [])
    if dias and all(d.get("error") for d in dias):
        return "No hay resultados porque la consulta no se pudo completar."
    if avisos_cobertura(informe):
        return f"{que} en los documentos que se pudieron leer."
    if dias and all(d.get("sin_boletin") for d in dias):
        return ("La API no informa un boletín propio para esta fecha (fin de "
                "semana, feriado o todavía no publicado).")
    return normal


def _parrafos_avisos(informe, estilo):
    """Los avisos de cobertura como parrafos de PDF (ninguno si se leyo todo)."""
    avisos = avisos_cobertura(informe)
    if not avisos:
        return []
    st = ParagraphStyle("aviso", parent=estilo, textColor=colors.HexColor("#C62828"))
    return ([Paragraph(f"<b>ATENCIÓN:</b> {escape(a)}", st) for a in avisos]
            + [Spacer(1, 0.4 * cm)])


def _parrafo_filtros(informe, estilo):
    """Si el tablero armo el PDF con filtros, cuantas normas quedaron afuera."""
    total, altas = informe.get("ocultas") or (0, 0)
    if not total:
        return []
    cuantas = ("quedó afuera 1 norma detectada" if total == 1
               else f"quedaron afuera {total} normas detectadas")
    return [Paragraph(f"<b>Armada con filtros:</b> {cuantas} en las fechas o el boletín elegidos, "
                      f"{altas or 'ninguna'} de relevancia ALTA.", estilo),
            Spacer(1, 0.4 * cm)]


def _leer_reporte(ruta):
    """El reporte guardado, o None si esta dañado o no tiene la forma de un reporte."""
    try:
        informe = json.loads(ruta.read_text(encoding="utf-8"))
        # Sin "hallazgos" no se sabe que encontro: no es lo mismo que una lista vacia.
        bien = (informe["dias"] and isinstance(informe.get("ejecucion") or "", str)
                and all(isinstance(dia["fecha"], str) and isinstance(dia["hallazgos"], list)
                        and all(isinstance(h, dict) for h in dia["hallazgos"])
                        for dia in informe["dias"]))
        # Las cuentas que se hacen despues con cada dia: si aca fallan, no sirve.
        for dia in informe["dias"]:
            _calidad(dia)
        avisos_cobertura(informe)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    return informe if bien else None


def avisos_ilegibles(carpeta):
    """
    Aviso (lista vacia si no hace falta) con los archivos guardados que no se
    pueden leer. leer_reportes() los saltea: sin esto, faltarian sin decirlo.
    """
    ilegibles = [ruta.name for ruta in sorted(carpeta.glob("reporte_*.json"))
                 if _leer_reporte(ruta) is None]
    # A las respuestas de la API no se les pide una forma: pueden venir vacias.
    for ruta in sorted(carpeta.glob("raw_*.json")):
        try:
            json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ilegibles.append(ruta.name)
    if not ilegibles:
        return []
    cuantos = ("NO SE PUDO LEER 1 archivo guardado" if len(ilegibles) == 1
               else f"NO SE PUDIERON LEER {len(ilegibles)} archivos guardados")
    return [f"{cuantos} ({'; '.join(ilegibles[:5])}{'; ...' if len(ilegibles) > 5 else ''}). "
            "Puede faltar información de esas fechas: hay que volver a procesarlas."]


def leer_reportes(carpeta):
    """Los reportes guardados, de la corrida mas vieja a la mas nueva."""
    informes = [informe for ruta in sorted(carpeta.glob("reporte_*.json"))
                if (informe := _leer_reporte(ruta)) is not None]
    # ISO 8601 ordena bien como texto.
    return sorted(informes, key=lambda i: i.get("ejecucion") or "")


def _calidad(dia):
    """
    Para comparar corridas de una fecha: con error < sin boletin < con boletin,
    y ahi gana la que leyo mas documentos. Se cuenta sobre los que listo la API:
    si un dia lista de menos, leerlos todos no es haber leido el boletin entero.
    Los reportes viejos guardaban ese total en docs_analizados. Los documentos
    sin texto no restan: un PDF escaneado da lo mismo en todas las corridas.
    """
    if dia.get("error"):
        return 0, 0
    if dia.get("sin_boletin"):
        return 1, 0
    listados = dia.get("docs_detectados", dia.get("docs_analizados", 0))
    return 2, listados - len(dia.get("docs_fallidos") or [])


def dias_vigentes(informes):
    """
    {fecha: dia} con la corrida mas nueva de cada fecha, salvo que haya leido
    menos que una anterior: de eso avisa cobertura_por_fecha().
    """
    vigentes = {}
    for informe in informes:
        for dia in informe.get("dias", []):
            fecha = dia.get("fecha", "")
            if fecha not in vigentes or _calidad(dia) >= _calidad(vigentes[fecha]):
                vigentes[fecha] = dia
    return vigentes


def cobertura_por_fecha(carpeta):
    """
    {fecha: datos de cobertura} de la corrida que se muestra. Si la mas nueva
    leyo menos o no pudo consultar, lo indica sin perder lo que le falta a la
    que se muestra.
    """
    informes = leer_reportes(carpeta)
    vigentes = dias_vigentes(informes)
    cobertura = {}
    for informe in informes:
        for dia in informe.get("dias", []):
            fecha = dia.get("fecha", "")
            try:
                datetime.strptime(fecha, "%d/%m/%Y")
            except (TypeError, ValueError):
                continue
            mostrada = vigentes[fecha]
            otra, fallo = mostrada is not dia, bool(dia.get("error"))
            cobertura[fecha] = {k: v for k, v in mostrada.items() if k != "hallazgos"}
            cobertura[fecha]["ultima_fallida"] = otra and fallo
            cobertura[fecha]["ultima_incompleta"] = otra and not fallo
    return cobertura


def dia_incompleto(dia):
    """True si algo no se pudo descargar o guardar."""
    return bool(dia.get("docs_fallidos") or dia.get("docs_sin_guardar"))


def armar_informe(dias):
    """El informe de una corrida, con los terminos que se usaron para buscar."""
    return {
        "ejecucion": datetime.now().isoformat(),
        "etiquetas": KEYWORDS,
        "siglas": SIGLAS,
        "sinonimos": SINONIMOS,
        "dias": dias,
    }


def guardar_reporte(informe, tag):
    """
    Guarda reporte_{tag}.json y devuelve el tag usado. Si el que ya existe leyo
    mejor alguna fecha no lo pisa: guarda aparte, con la hora en el nombre, y
    dias_vigentes() elige la mejor corrida de cada fecha. Si la corrida nueva
    fallo entera no hay nada que guardar, y devuelve None.
    """
    salida = CARPETA / f"reporte_{tag}.json"
    # Si el que ya existe esta dañado no hay nada que cuidar: se reemplaza.
    previos = {d["fecha"]: d for d in (_leer_reporte(salida) or {}).get("dias", [])}
    if any(d.get("fecha") in previos and _calidad(d) < _calidad(previos[d.get("fecha")])
           for d in informe["dias"]):
        if all(d.get("error") for d in informe["dias"]):
            return None
        tag = f"{tag}_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        salida = CARPETA / f"reporte_{tag}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    return tag


def patron_termino(termino_n, exacta):
    """Expresion regular de un termino normalizado. Salvo las siglas, admite
    sufijos en cada palabra (estructura -> estructuras)."""
    cierre = r"\b" if (exacta or not INCLUIR_VARIANTES) else r"\w*"
    return r"\s+".join(r"\b" + re.escape(p) + cierre for p in termino_n.split())


def buscar_keywords(fuentes, keywords_norm):
    hits = {}
    for fuente, paginas in fuentes.items():
        if not paginas:
            continue
        bucket = "cuerpo" if fuente == "Norma" else "anexo"
        for n_pag, texto in enumerate(paginas, 1):
            if not texto:
                continue
            texto_n = norm(texto)
            posiciones = None   # se calcula solo si hay coincidencias
            vistos = {}         # concepto -> tramos de la pagina ya contados
            for kw_orig, kw_n, exacta in keywords_norm:
                for m in re.finditer(patron_termino(kw_n, exacta), texto_n):
                    # "modifica la estructura organizativa" coincide con dos
                    # variantes del mismo concepto: es una sola mencion.
                    tramos = vistos.setdefault(kw_orig, [])
                    if any(m.start() < fin and ini < m.end() for ini, fin in tramos):
                        continue
                    tramos.append(m.span())
                    if posiciones is None:
                        posiciones = posiciones_originales(texto)
                    ini = max(0, posiciones[m.start()] - CONTEXTO_CHARS)
                    fin = posiciones[m.end() - 1] + 1 + CONTEXTO_CHARS
                    contexto = texto[ini:fin].replace("\n", " ").strip()
                    hits.setdefault(kw_orig, {"cuerpo": [], "anexo": []})
                    hits[kw_orig][bucket].append({
                        "fuente": fuente,
                        "pagina": n_pag,
                        "ctx": f"[{fuente}, p.{n_pag}] ...{contexto}...",
                    })
    return hits


# ----------------------------------------------------------------------
# SCORING DE RELEVANCIA
# ----------------------------------------------------------------------

# Redacciones que solo valen en el sumario. En el texto son una cita de rutina:
# buscarlas ahi duplicaba las MEDIA (permisos de uso de veredas, por ejemplo).
SOLO_EN_SUMARIO = {"Cambio de estructura": ["estructura organico"]}   # organico funcional


# Temas que en el texto no cuentan aunque se repitan: casi toda designacion cita
# el decreto que aprobo la estructura del organismo, y eso no cambia ninguna.
CUENTA_SOLO_EN_SUMARIO = {"Cambio de estructura"}


def en_sumario(tema, sumario_n):
    """True si el sumario (ya normalizado) nombra el tema o una de sus variantes."""
    variantes = SINONIMOS.get(tema, [tema]) + SOLO_EN_SUMARIO.get(tema, [])
    return any(re.search(patron_termino(norm(v), tema in SIGLAS), sumario_n)
               for v in variantes)


# "Ley N° 7044". No son leyes "Ley 6009 - ... N° 27008846/DGLYTAGC/26" (actas de
# secuestro) ni "Ley de Aprobacion Inicial" (falta la segunda votacion).
RE_LEY = re.compile(r"ley n? ?[\d.]+")


def es_ley(cita):
    return bool(RE_LEY.fullmatch(" ".join(norm(cita or "").split())))


def es_procedimiento(descripcion, cita=""):
    d = norm(descripcion or "")
    return bool(RE_PROCEDIMIENTO.search(d)) and not es_compra(d, cita)


def es_compra(sumario_n, cita=""):
    return bool(RE_COMPRA.search(sumario_n) or RE_COMPRA.search(norm(cita or "")))


def se_informa_siempre(cita, descripcion):
    """Normas que importan aunque no contengan ningun termino vigilado."""
    return es_ley(cita) or es_procedimiento(descripcion, cita)


def clasificar_relevancia(hits, descripcion="", cita=""):
    """
    La pregunta es si la norma trata SOBRE un tema o solo lo menciona:
      ALTA:  el sumario nombra un tema de piso ALTA, o es una Ley, o aprueba
             o cambia un manual o procedimiento administrativo, o es una
             designacion/renuncia de Director General "para arriba". Tambien
             los temas de ALTA_SALVO_RUTINA, si no es compra ni personal.
      MEDIA: el sumario nombra un tema de piso MEDIA, o el texto repite un
             tema de piso ALTA o MEDIA (2 menciones o mas, contando anexos).
             En una compra esa repeticion no cuenta: los pliegos traen
             clausulas estandar de auditoria y datos personales. Tampoco en
             los temas de CUENTA_SOLO_EN_SUMARIO.
      BAJA:  todo lo demas: una mencion suelta, compras y designaciones comunes.
    El score NO cambia el nivel: solo ordena las normas dentro de cada uno.
    """
    score = 0
    total_menciones = 0
    hay_cuerpo = False
    pagina_temprana = False
    for kw, b in hits.items():
        menciones = len(b["cuerpo"]) + len(b["anexo"])
        total_menciones += menciones
        if PISO_MATERIA.get(norm(kw)) == "ALTA":
            score += 2
        if b["cuerpo"]:
            hay_cuerpo = True
        for h in b["cuerpo"] + b["anexo"]:
            if h.get("pagina", 99) <= 3:
                pagina_temprana = True
    if hay_cuerpo:
        score += 2
    if total_menciones >= 5:
        score += 2
    if pagina_temprana:
        score += 1
    if len(hits) >= 2:
        score += 1

    orden = ["BAJA", "MEDIA", "ALTA"]
    d = norm(descripcion or "")
    if se_informa_siempre(cita, descripcion):
        return "ALTA", score
    personal = bool(RE_ACTO_PERSONAL.search(d))
    if personal and RE_CARGO_ALTO.search(d):
        return "ALTA", score

    compra = es_compra(d, cita)
    nivel = 0
    for kw, b in hits.items():
        piso = PISO_MATERIA.get(norm(kw))
        if piso is None:
            nivel = max(nivel, 1)   # busqueda libre (buscar_palabra.py): MEDIA
        elif piso == "BAJA":
            continue
        elif en_sumario(kw, d):
            if kw in ALTA_SALVO_RUTINA and not (compra or personal):
                piso = "ALTA"
            nivel = max(nivel, orden.index(piso))
        elif (not compra and kw not in CUENTA_SOLO_EN_SUMARIO
              and len(b["cuerpo"]) + len(b["anexo"]) >= 2):
            nivel = max(nivel, 1)
    return orden[nivel], score


def generar_pdf(informe, ruta_pdf):
    """PDF ejecutivo: tablas por nivel de relevancia (ALTA/MEDIA/BAJA)."""
    if not REPORTLAB_OK:
        log("  (reportlab no instalado)")
        return None

    styles = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle("tit", parent=styles["Title"], fontSize=16)
    estilo_sub = ParagraphStyle("sub", parent=styles["Heading2"], fontSize=12)
    estilo_normal = ParagraphStyle("nor", parent=styles["Normal"], fontSize=9, leading=12)
    estilo_celda = ParagraphStyle("cel", parent=styles["Normal"], fontSize=8, leading=10)
    # El color va en el parrafo: el TEXTCOLOR de la tabla no lo alcanza.
    estilo_cab = ParagraphStyle("cab", parent=estilo_celda, textColor=colors.white)

    story = []
    dias = informe.get("dias", [])
    if len(dias) == 1:
        periodo = dias[0]["fecha"]
        nro = dias[0].get("nro_boletin", "")
        sub = f"Boletin N {nro} - {periodo}" if nro else periodo
    else:
        periodo = f"{dias[0]['fecha']} al {dias[-1]['fecha']}" if dias else "-"
        sub = f"Periodo: {periodo}"

    story.append(Paragraph("Monitoreo Normativo BOCBA", estilo_titulo))
    story.append(Paragraph(sub, estilo_sub))
    story.append(Paragraph(
        f"Proyecto personal, no oficial - "
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')} - "
        f"Etiquetas: {escape(', '.join(informe.get('etiquetas', []) + informe.get('siglas', [])))}",
        estilo_normal))
    story.append(Spacer(1, 0.4 * cm))

    todos = []
    for dia in dias:
        for h in dia.get("hallazgos", []):
            h = dict(h)
            h["_fecha"] = dia["fecha"]
            todos.append(h)

    story += _parrafos_avisos(informe, estilo_normal)

    if not todos:
        story.append(Paragraph(frase_sin_resultados(
            informe, "Sin coincidencias en el periodo analizado."), estilo_normal))
        SimpleDocTemplate(str(ruta_pdf), pagesize=A4).build(story)
        return ruta_pdf

    conteo = {"ALTA": 0, "MEDIA": 0, "BAJA": 0}
    for h in todos:
        conteo[h.get("relevancia", "BAJA")] = conteo.get(h.get("relevancia", "BAJA"), 0) + 1

    resumen = (f"Se detectaron <b>{len(todos)}</b> documentos con coincidencias: "
               f"<b>{conteo['ALTA']}</b> de relevancia ALTA, "
               f"<b>{conteo['MEDIA']}</b> MEDIA y <b>{conteo['BAJA']}</b> BAJA. "
               f"Se recomienda priorizar la revision de los documentos de relevancia ALTA.")
    story.append(Paragraph("Resumen ejecutivo", estilo_sub))
    story.append(Paragraph(resumen, estilo_normal))
    story.append(Spacer(1, 0.4 * cm))

    # Mismo semaforo que la app y la gacetilla (COLOR_RELEVANCIA).
    colores_nivel = {n: colors.HexColor(c) for n, c in COLOR_RELEVANCIA.items()}

    for nivel in ["ALTA", "MEDIA", "BAJA"]:
        docs = [h for h in todos if h.get("relevancia", "BAJA") == nivel]
        if not docs:
            continue
        docs.sort(key=lambda d: -d.get("score", 0))
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph(f"Relevancia {nivel} ({len(docs)})", estilo_sub))
        data = [[Paragraph("<b>Normativa</b>", estilo_cab),
                 Paragraph("<b>Etiquetas detectadas</b>", estilo_cab),
                 Paragraph("<b>Score</b>", estilo_cab)]]
        for d in docs:
            cita = d.get("cita") or f"Doc {d['doc_id']}"
            fecha_doc = d.get("_fecha", "")
            cita_full = f"{escape(cita)}<br/><font size=7 color='#666666'>{fecha_doc}</font>"
            etqs = []
            for k, b in d["keywords"].items():
                nc, na = len(b["cuerpo"]), len(b["anexo"])
                detalle = f"{nc}c" + (f"+{na}a" if na else "")
                etqs.append(f"{k} ({detalle})")
            data.append([
                Paragraph(cita_full, estilo_celda),
                Paragraph(escape(", ".join(etqs) or "Sin términos vigilados"),
                          estilo_celda),
                Paragraph(str(d.get("score", "")), estilo_celda),
            ])
        tabla = Table(data, colWidths=[5.5 * cm, 9 * cm, 1.5 * cm], repeatRows=1)
        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colores_nivel[nivel]),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(tabla)

    story.append(Spacer(1, 0.5 * cm))
    nota = ("Nota metodológica: la relevancia sale de una matriz de riesgo por materia, que "
            "distingue si la norma trata sobre un tema o solo lo menciona. Es ALTA si el "
            "sumario nombra un tema sensible, o si es una ley o una designación o "
            "renuncia de Director General para arriba. Es "
            "MEDIA si el sumario nombra un tema intermedio, o si el texto repite un tema "
            "sensible o intermedio y no es una compra. El resto es BAJA, incluidas las "
            "compras y designaciones comunes. El score solo ordena dentro de cada nivel. "
            "'Nc' = menciones en cuerpo, 'Na' = en anexos. La clasificación es "
            "automática y requiere validación profesional. Proyecto personal: no es una "
            "herramienta oficial del Gobierno de la Ciudad.")
    story.append(Paragraph(nota, ParagraphStyle(
        "nota", parent=estilo_normal, fontSize=7, textColor=colors.HexColor("#888888"))))

    SimpleDocTemplate(str(ruta_pdf), pagesize=A4,
                      topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                      leftMargin=1.5 * cm, rightMargin=1.5 * cm).build(story)
    return ruta_pdf


# ----------------------------------------------------------------------
# GACETILLA - PDF con estilo visual basado en Obelisco V2 (GCBA)
# ----------------------------------------------------------------------
# Paleta y tipografia tomadas del sistema de diseno oficial Obelisco V2
# (https://gcba.github.io/Obelisco-V2).
OBELISCO = {
    "primary":   "#336ACC",
    "secondary": "#101E37",
    "tertiary":  "#005E7A",
    "dark":      "#002733",
    "body":      "#101E37",
    "body_sec":  "#38485C",
    "light":     "#F3F6F9",
    "neutral":   "#E6EBF0",
    "muted":     "#69788A",
    "success":   "#26874A",
    "warning":   "#FF9500",
    "error":     "#C62828",
    "info":      "#0086AD",
    "badge_bg":  "#ECF0F9",
}

# Semaforo de relevancia UNIFICADO: la app (KPIs, tabla, grafico), la gacetilla
# y el informe ejecutivo leen de aca. ALTA = alerta (rojo), no exito.
COLOR_RELEVANCIA = {
    "ALTA":  OBELISCO["error"],
    "MEDIA": OBELISCO["warning"],
    "BAJA":  OBELISCO["info"],
}

# Mapa sigla -> organismo emisor. Ampliable a medida que aparezcan nuevas siglas.
ORGANISMOS = {
    "MJGGC": "Jefatura de Gabinete de Ministros",
    "MHFGC": "Ministerio de Hacienda y Finanzas",
    "MEDGC": "Ministerio de Educación",
    "MCGC": "Ministerio de Cultura",
    "MEPHUGC": "Ministerio de Espacio Público e Higiene Urbana",
    "MSGC": "Ministerio de Salud",
    "MDHHGC": "Ministerio de Desarrollo Humano y Hábitat",
    "MJYSGC": "Ministerio de Justicia y Seguridad",
    "MDEPGC": "Ministerio de Desarrollo Económico y Producción",
    "MGEYA": "Mesa General de Entradas, Salidas y Archivo",
    "SECITD": "Secretaría de Innovación y Transformación Digital",
    "SECLYT": "Secretaría Legal y Técnica",
    "SSTEDU": "Subsecretaría (Educación)",
    "DGINFRAES": "Dirección General de Infraestructura Escolar",
    "DGIUR": "Dirección General de Interpretación Urbanística",
    "DGCYC": "Dirección General de Compras y Contrataciones",
    "DGEVA": "Dirección General de Evaluación",
    "DGPARE": "Dirección General de Proyectos de Arquitectura",
    "DGAYD": "Dirección General de Análisis y Datos",
    "DGAIGA": "Dirección General de Acceso a la Información y Gobierno Abierto",
    "ISSP": "Instituto Superior de Seguridad Pública",
    "EATC": "Ente Autárquico Teatro Colón",
    "FGAG": "Fiscalía General Adjunta de Gestión",
    "LOTBA": "Lotería de la Ciudad de Buenos Aires",
    "SGCBA": "Sindicatura General de la Ciudad",
    "OFIP": "Oficina de Integridad Pública",
    "APRA": "Agencia de Protección Ambiental",
    "AGC": "Agencia Gubernamental de Control",
    "ASINF": "Agencia de Sistemas de Información",
    "DGADCYP": "Dirección General Administrativa, Contable y Presupuesto",
    "DGEGP": "Dirección General de Educación de Gestión Privada",
    "DGCEME": "Dirección General de Cementerios",
    "DGGAYE": "Dirección General Guardia de Auxilio y Emergencias",
    "IRPS": "Instituto de Rehabilitación Psicofísica",
    "EAIT": "Ente Autárquico Instituto de Trasplante",
    "AGCBA": "Auditoría General de la Ciudad de Buenos Aires",
    "AGT": "Asesoría General Tutelar (Ministerio Público Tutelar)",
    "AGIP": "Administración Gubernamental de Ingresos Públicos",
    "CEO": "Comisión de Evaluación de Ofertas",
}

# Tipo de organismo inferido por el prefijo de la sigla, para las que todavia
# no estan mapeadas arriba (mejor "DGXXX - Direccion General" que la sigla
# sola). Orden = prioridad (prefijos mas especificos primero).
TIPOS_SIGLA = [
    ("DG", "Dirección General"),
    ("SSC", "Subsecretaría"),
    ("SS", "Subsecretaría"),
    ("SEC", "Secretaría"),
    ("UPE", "Unidad de Proyectos Especiales"),
    ("HG", "Hospital General"),
]


def titulo_organismo(cita: str) -> str:
    """Encabezado para la gacetilla: nombre real + sigla. Si la sigla no esta
    mapeada, al menos el tipo inferido por prefijo."""
    sig = sigla_de_cita(cita)
    if not sig:
        return "Otros organismos"
    nombre = ORGANISMOS.get(sig)
    if nombre:
        return f"{nombre} ({sig})"
    for pref, tipo in TIPOS_SIGLA:
        if sig.startswith(pref):
            return f"{sig} — {tipo}"
    return sig

# Patrones para inferir el TIPO DE ACTO desde el sumario. Orden = prioridad.
TIPOS_ACTO = [
    ("Designacion",          [r"design[a]", r"design[ae]se"]),
    ("Renuncia / Cese",      [r"acepta(?:r|se)?\s+la\s+renuncia", r"\brenuncia\b",
                              r"\bcesa(?:r|se)?\b", r"limita\s+los?\s+servicios"]),
    ("Cambio de estructura", [r"estructura\s+org", r"misiones?\s+y\s+funciones",
                              r"crea(?:r|se)?\s+la\s+(?:direccion|gerencia|unidad)",
                              r"modific[a]\s+la\s+estructura"]),
    ("Informe de gestion",   [r"informe\s+final\s+de\s+gestion"]),
    ("Contratacion",         [r"locacion\s+de\s+servicios", r"licitacion",
                              r"contratacion", r"adjudic", r"contrato"]),
    ("Ley / Normativa",      [r"\bley\b\s+n", r"aprueba\s+el\s+(?:plan|reglamento|"
                              r"protocolo|procedimiento|manual)"]),
]


def sigla_de_cita(cita: str) -> str:
    if not cita:
        return ""
    m = re.findall(r"/([A-Z]{2,})/", cita)
    if m:
        return m[0]
    m = re.findall(r"-([A-Z]{2,})/", cita)
    return m[0] if m else ""


def nombre_organismo(cita: str) -> str:
    sig = sigla_de_cita(cita)
    if not sig:
        return "Otros organismos"
    return ORGANISMOS.get(sig, sig)


def clasificar_acto(descripcion: str) -> str:
    txt = norm(descripcion or "")
    for etiqueta, patrones in TIPOS_ACTO:
        for p in patrones:
            if re.search(p, txt):
                return etiqueta
    return "Otro"


def _registrar_fuentes():
    """
    Registra Nunito (titulos) y Open Sans (cuerpo) si los TTF estan disponibles.
    Busca primero en la carpeta local 'fonts/' del proyecto (dejar ahi las fuentes
    oficiales del GCBA); si no estan, intenta Poppins del sistema; si no, Helvetica.
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    base = Path(__file__).parent / "fonts"
    candidatos = [Path("/usr/share/fonts/truetype/google-fonts"),
                  Path("/usr/share/fonts/truetype")]

    def _try(nombre, *rutas):
        for r in rutas:
            if r and Path(r).exists():
                try:
                    pdfmetrics.registerFont(TTFont(nombre, str(r)))
                    return True
                except Exception:
                    pass
        return False

    f = {"titulo": "Helvetica", "titulo_bold": "Helvetica-Bold",
         "cuerpo": "Helvetica", "cuerpo_bold": "Helvetica-Bold"}

    ok_t = _try("Nunito", base / "Nunito-Regular.ttf")
    ok_tb = _try("Nunito-Bold", base / "Nunito-Bold.ttf", base / "Nunito-SemiBold.ttf")
    ok_c = _try("OpenSans", base / "OpenSans-Regular.ttf")
    ok_cb = _try("OpenSans-Bold", base / "OpenSans-SemiBold.ttf", base / "OpenSans-Bold.ttf")

    if not ok_t:
        for d in candidatos:
            if _try("Nunito", d / "Poppins-Regular.ttf"):
                ok_t = True
                break
    if not ok_tb:
        for d in candidatos:
            if _try("Nunito-Bold", d / "Poppins-Bold.ttf", d / "Poppins-Medium.ttf"):
                ok_tb = True
                break

    if ok_t:
        f["titulo"] = "Nunito"
    if ok_tb:
        f["titulo_bold"] = "Nunito-Bold"
    if ok_c:
        f["cuerpo"] = "OpenSans"
    if ok_cb:
        f["cuerpo_bold"] = "OpenSans-Bold"
    return f


def generar_pdf_gacetilla(informe, ruta_pdf):
    """
    GACETILLA NORMATIVA en PDF con identidad visual Obelisco V2.
    Vista de lectura: agrupa por organismo emisor; de cada norma muestra tipo de
    acto, descripcion (sumario), semaforo de relevancia y enlace VER BOCBA.
    """
    if not REPORTLAB_OK:
        log("  (reportlab no instalado)")
        return None

    from reportlab.platypus import HRFlowable

    F = _registrar_fuentes()
    C = {k: colors.HexColor(v) for k, v in OBELISCO.items()}

    st_masthead = ParagraphStyle("mh", fontName=F["titulo_bold"], fontSize=26,
                                 textColor=colors.white, leading=30)
    st_masthead_sub = ParagraphStyle("mhs", fontName=F["cuerpo"], fontSize=10,
                                     textColor=colors.HexColor("#CCE0FF"), leading=14)
    st_meta = ParagraphStyle("meta", fontName=F["cuerpo"], fontSize=9,
                             textColor=C["muted"], leading=13)
    st_intro = ParagraphStyle("intro", fontName=F["cuerpo"], fontSize=10.5,
                              textColor=C["body_sec"], leading=16)
    st_org = ParagraphStyle("org", fontName=F["titulo_bold"], fontSize=14,
                            textColor=C["secondary"], leading=18)
    st_cita = ParagraphStyle("cita", fontName=F["titulo_bold"], fontSize=11,
                             textColor=C["body"], leading=15)
    st_acto = ParagraphStyle("acto", fontName=F["cuerpo_bold"], fontSize=8,
                             textColor=C["tertiary"], leading=11)
    st_desc = ParagraphStyle("desc", fontName=F["cuerpo"], fontSize=9.5,
                             textColor=C["body_sec"], leading=14)
    st_ver = ParagraphStyle("ver", fontName=F["cuerpo_bold"], fontSize=9,
                            textColor=C["primary"], leading=13)
    st_pie = ParagraphStyle("pie", fontName=F["cuerpo"], fontSize=7.5,
                            textColor=C["muted"], leading=11)

    def badge(nivel):
        col = COLOR_RELEVANCIA.get(nivel, OBELISCO["info"])
        txt = (f'<font name="{F["cuerpo_bold"]}" color="{col}" size="8">'
               f'[ {nivel} ]</font>')
        return Paragraph(txt, ParagraphStyle("bdg", fontName=F["cuerpo"],
                                             fontSize=8, leading=11, alignment=2))

    story = []
    dias = informe.get("dias", [])
    if dias and len(dias) == 1:
        periodo = dias[0]["fecha"]
        nro = dias[0].get("nro_boletin", "")
    elif dias:
        periodo = f'{dias[0]["fecha"]} al {dias[-1]["fecha"]}'
        nro = ""
    else:
        periodo, nro = "-", ""

    cab = Table(
        [[Paragraph("Gacetilla Normativa", st_masthead)],
         [Paragraph("Monitoreo del Boletin Oficial de la Ciudad de Buenos "
                    "Aires - Proyecto personal, no oficial", st_masthead_sub)]],
        colWidths=[18 * cm])
    cab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C["dark"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (0, 0), 16),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
        ("TOPPADDING", (0, 1), (-1, 1), 2),
    ]))
    story.append(cab)
    story.append(HRFlowable(width="100%", thickness=4, color=C["primary"],
                            spaceBefore=0, spaceAfter=10))

    sub = f"Boletin N {nro} - {periodo}" if nro else f"Periodo: {periodo}"
    story.append(Paragraph(
        f"{sub} - Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}", st_meta))
    story.append(Spacer(1, 0.3 * cm))

    todos = []
    for dia in dias:
        for h in dia.get("hallazgos", []):
            it = dict(h)
            it["_fecha"] = dia.get("fecha", "")
            it["_boletin"] = h.get("boletin") or dia.get("nro_boletin", "")
            todos.append(it)

    story += _parrafos_avisos(informe, st_intro)
    story += _parrafo_filtros(informe, st_intro)

    if not todos:
        story.append(Paragraph(frase_sin_resultados(
            informe, "Sin novedades en el periodo analizado."), st_intro))
        SimpleDocTemplate(str(ruta_pdf), pagesize=A4,
                          topMargin=1.2 * cm, bottomMargin=1.4 * cm,
                          leftMargin=1.5 * cm, rightMargin=1.5 * cm).build(story)
        return ruta_pdf

    conteo = {"ALTA": 0, "MEDIA": 0, "BAJA": 0}
    for h in todos:
        conteo[h.get("relevancia", "BAJA")] = conteo.get(h.get("relevancia", "BAJA"), 0) + 1

    intro = (f"Se detectaron <b>{len(todos)}</b> normas de interes segun los criterios "
             f"de auditoria, tecnologia, datos y control interno: "
             f"{conteo['ALTA']} de relevancia alta, {conteo['MEDIA']} media y "
             f"{conteo['BAJA']} baja. Las novedades se presentan agrupadas por "
             f"organismo emisor.")
    caja = Table([[Paragraph(intro, st_intro)]], colWidths=[18 * cm])
    caja.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C["light"]),
        ("LINEBEFORE", (0, 0), (0, -1), 3, C["primary"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(caja)
    story.append(Spacer(1, 0.5 * cm))

    orden_rel = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
    grupos = {}
    for h in todos:
        grupos.setdefault(titulo_organismo(h.get("cita", "")), []).append(h)

    def peso_org(items):
        return (min(orden_rel.get(i.get("relevancia", "BAJA"), 3) for i in items),)
    organismos_ordenados = sorted(grupos.items(), key=lambda kv: (peso_org(kv[1]), kv[0]))

    for org, items in organismos_ordenados:
        items.sort(key=lambda d: (orden_rel.get(d.get("relevancia", "BAJA"), 3),
                                  -d.get("score", 0)))
        head = Table([[Paragraph(escape(org.upper()), st_org)]], colWidths=[18 * cm])
        head.setStyle(TableStyle([
            ("LINEBEFORE", (0, 0), (0, -1), 4, C["tertiary"]),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(head)
        story.append(Spacer(1, 0.2 * cm))

        for d in items:
            cita = d.get("cita") or f"Documento {d.get('doc_id')}"
            desc = d.get("descripcion") or "Sin descripcion disponible."
            tipo = clasificar_acto(desc)
            url = d.get("url", "")
            meta = f"BOCBA {d.get('_boletin') or 's/n'} - {d.get('_fecha','')}"

            # Ancho total = ancho de la tarjeta (16.4) MENOS el padding
            # izquierdo+derecho (12pt + 12pt ~ 0.85 cm); si se pasa, el badge
            # de relevancia queda dibujado FUERA del recuadro.
            fila_top = Table(
                [[Paragraph(escape(cita), st_cita), badge(d.get("relevancia", "BAJA"))]],
                colWidths=[12.85 * cm, 2.7 * cm])
            fila_top.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))

            ver = (f'<a href={quoteattr(url)}><font color="#336ACC">VER BOCBA &gt;</font></a>'
                   if url else "")
            sep = "&nbsp;&nbsp;-&nbsp;&nbsp;" if ver else ""
            contenido = [
                [fila_top],
                [Paragraph(tipo.upper(), st_acto)],
                [Paragraph(escape(desc), st_desc)],
                [Paragraph(f'{ver}<font color="#69788A" size="7.5">{sep}{meta}</font>',
                           st_ver)],
            ]
            card = Table(contenido, colWidths=[16.4 * cm])
            card.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.6, C["neutral"]),
                ("LINEBEFORE", (0, 0), (0, -1), 3,
                 colors.HexColor(COLOR_RELEVANCIA.get(d.get("relevancia", "BAJA"),
                                                      OBELISCO["info"]))),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (0, 0), 9),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 9),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
            ]))
            story.append(card)
            story.append(Spacer(1, 0.25 * cm))

        story.append(Spacer(1, 0.3 * cm))

    story.append(HRFlowable(width="100%", thickness=0.6, color=C["neutral"],
                            spaceBefore=4, spaceAfter=6))
    story.append(Paragraph(
        "Gacetilla generada automaticamente a partir de fuentes publicas del Boletin "
        "Oficial de la Ciudad de Buenos Aires. El tipo de acto y la relevancia son "
        "inferidos por la herramienta y requieren validacion. Proyecto personal: no es "
        "una herramienta oficial del Gobierno de la Ciudad. Estilo visual basado en el "
        "sistema de diseno publico Obelisco V2 (GCBA).",
        st_pie))

    SimpleDocTemplate(str(ruta_pdf), pagesize=A4,
                      topMargin=1.2 * cm, bottomMargin=1.4 * cm,
                      leftMargin=1.5 * cm, rightMargin=1.5 * cm).build(story)
    return ruta_pdf


# ----------------------------------------------------------------------
# GACETILLA "EDICION REDUCIDA" - solo ALTA
# ----------------------------------------------------------------------
# Encabezado tipo tarjeta, fecha en espanol, bandas de color por seccion y
# cada norma con su numero linkeado + sumario.

_DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes",
            "sábado", "domingo"]
_MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
             "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _fecha_es(f):
    """date -> 'jueves 2 de julio de 2026'."""
    return f"{_DIAS_ES[f.weekday()]} {f.day} de {_MESES_ES[f.month - 1]} de {f.year}"


_SECCIONES_ORDEN = ["PODER LEGISLATIVO", "PODER EJECUTIVO",
                    "ÓRGANOS DE CONTROL", "PODER JUDICIAL Y MINISTERIO PÚBLICO"]


def _seccion_de_cita(cita):
    """Seccion institucional inferida desde la cita (aproximada por sigla)."""
    if norm(cita or "").lstrip().startswith("ley"):
        return "PODER LEGISLATIVO"
    sig = sigla_de_cita(cita)
    if sig in {"SGCBA", "AGCBA"}:
        return "ÓRGANOS DE CONTROL"
    if sig in {"AGT", "CMCABA", "TSJ", "FG", "FGAG", "MPF", "MPD"}:
        return "PODER JUDICIAL Y MINISTERIO PÚBLICO"
    return "PODER EJECUTIVO"


def generar_pdf_gacetilla_reducida(informe, ruta_pdf, cambios=None):
    """
    Edicion reducida: SOLO las normas de relevancia ALTA, agrupadas por
    seccion y organismo. Complementa a la gacetilla completa.
    cambios=(quitadas, agregadas): alguien eligio las normas a mano. Entran
    todas las del informe y el pie dice cuanto se aparto de la seleccion
    automatica.
    """
    if not REPORTLAB_OK:
        log("  (reportlab no instalado)")
        return None

    from reportlab.platypus import HRFlowable

    F = _registrar_fuentes()
    VERDE = colors.HexColor("#34D399")
    AZUL = colors.HexColor("#1D4E89")
    CUERPO = colors.HexColor("#101E37")
    GRIS = colors.HexColor("#69788A")

    st_titulo = ParagraphStyle("it", fontName=F["titulo_bold"], fontSize=22,
                               textColor=CUERPO, alignment=1, leading=26)
    st_fecha = ParagraphStyle("if", fontName=F["cuerpo_bold"], fontSize=12,
                              textColor=CUERPO, alignment=1, leading=16)
    st_intro = ParagraphStyle("ii", fontName=F["cuerpo"], fontSize=10.5,
                              textColor=CUERPO, alignment=1, leading=16)
    st_banda = ParagraphStyle("ib", fontName=F["cuerpo_bold"], fontSize=12,
                              textColor=CUERPO, alignment=1, leading=15)
    st_org = ParagraphStyle("io", fontName=F["titulo_bold"], fontSize=12.5,
                            textColor=CUERPO, leading=16, spaceBefore=10)
    st_norma = ParagraphStyle("in", fontName=F["cuerpo_bold"], fontSize=10.5,
                              textColor=AZUL, leading=14, spaceBefore=5)
    st_sumario = ParagraphStyle("is", fontName=F["cuerpo"], fontSize=10,
                                textColor=CUERPO, leading=14.5)
    st_pie = ParagraphStyle("ip", fontName=F["cuerpo"], fontSize=7.5,
                            textColor=GRIS, leading=11)

    # Fechas del periodo, en espanol
    fechas = []
    for d in informe.get("dias", []):
        try:
            fechas.append(datetime.strptime(d.get("fecha", ""),
                                            "%d/%m/%Y").date())
        except ValueError:
            pass
    if len(fechas) == 1:
        sub = f"Edición del {_fecha_es(fechas[0])}"
    elif fechas:
        sub = (f"Edición del {fechas[0].day} de "
               f"{_MESES_ES[fechas[0].month - 1]} al {fechas[-1].day} de "
               f"{_MESES_ES[fechas[-1].month - 1]} de {fechas[-1].year}")
    else:
        sub = "Edición"

    # Solo ALTA, salvo que la seleccion ya venga hecha a mano
    altas = []
    for dia in informe.get("dias", []):
        for h in dia.get("hallazgos", []):
            if cambios or h.get("relevancia") == "ALTA":
                it = dict(h)
                it["_fecha"] = dia.get("fecha", "")
                it["_boletin"] = h.get("boletin") or dia.get("nro_boletin", "")
                altas.append(it)

    story = []

    # Encabezado: tarjeta con borde redondeado
    cab = Table(
        [[Paragraph("GACETILLA NORMATIVA", st_titulo)],
         [Paragraph(sub, st_fecha)],
         [Paragraph("Selección de las novedades de mayor relevancia "
                    "publicadas en el Boletín Oficial de la Ciudad de "
                    "Buenos Aires, según los criterios de auditoría, "
                    "tecnología, datos y control interno. Proyecto "
                    "personal, no oficial.", st_intro)]],
        colWidths=[17 * cm])
    cab.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.6, AZUL),
        ("ROUNDEDCORNERS", [14, 14, 14, 14]),
        ("LEFTPADDING", (0, 0), (-1, -1), 22),
        ("RIGHTPADDING", (0, 0), (-1, -1), 22),
        ("TOPPADDING", (0, 0), (0, 0), 16),
        ("TOPPADDING", (0, 1), (-1, 1), 6),
        ("TOPPADDING", (0, 2), (-1, 2), 8),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 16),
    ]))
    story.append(cab)
    story.append(Spacer(1, 0.7 * cm))

    story += _parrafos_avisos(informe, st_sumario)
    story += _parrafo_filtros(informe, st_sumario)

    if not altas:
        if cambios:
            frase = "No se eligió ninguna norma para esta edición."
        elif (informe.get("ocultas") or (0, 0))[0]:
            frase = "Ninguna de las normas que pasaron los filtros es de relevancia alta."
        else:
            frase = frase_sin_resultados(
                informe, "Sin normas de relevancia alta en el período analizado.",
                "Ninguna norma de relevancia alta")
        story.append(Paragraph(frase, st_sumario))
    else:
        # Agrupar: seccion -> organismo -> normas (por score)
        grupos = {}
        for h in altas:
            sec = _seccion_de_cita(h.get("cita", ""))
            org = titulo_organismo(h.get("cita", ""))
            grupos.setdefault(sec, {}).setdefault(org, []).append(h)

        for sec in _SECCIONES_ORDEN:
            if sec not in grupos:
                continue
            banda = Table([[Paragraph(sec, st_banda)]], colWidths=[17 * cm])
            banda.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), VERDE),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            story.append(Spacer(1, 0.35 * cm))
            story.append(banda)
            story.append(Spacer(1, 0.15 * cm))

            for org in sorted(grupos[sec]):
                story.append(Paragraph(escape(org), st_org))
                items = sorted(grupos[sec][org],
                               key=lambda d: -d.get("score", 0))
                for d in items:
                    cita = escape(d.get("cita") or f"Documento {d.get('doc_id')}")
                    url = d.get("url", "")
                    if url:
                        texto_cita = (f'<a href={quoteattr(url)}><u>{cita}</u></a>'
                                      f'<font color="#69788A" size="8">'
                                      f'&nbsp;&nbsp;(BOCBA '
                                      f'{d.get("_boletin") or "s/n"} - '
                                      f'{d.get("_fecha", "")})</font>')
                    else:
                        texto_cita = cita
                    story.append(Paragraph(texto_cita, st_norma))
                    story.append(Paragraph(
                        escape(d.get("descripcion") or "Sin descripción disponible."),
                        st_sumario))

    story.append(Spacer(1, 0.7 * cm))
    story.append(HRFlowable(width="100%", thickness=0.6,
                            color=colors.HexColor("#E6EBF0")))
    seleccion = ("Incluye únicamente las normas clasificadas de relevancia ALTA "
                 "por la matriz de riesgo por materia; la selección es inferida y "
                 "requiere validación profesional.")
    if cambios:
        seleccion = ("Selección ajustada a mano sobre las normas de relevancia "
                     f"ALTA: {cambios[0]} quitadas y {cambios[1]} agregadas.")
    story.append(Paragraph(
        "Edición generada automáticamente a partir de fuentes públicas del "
        f"Boletín Oficial de la Ciudad de Buenos Aires. {seleccion} "
        "Herramienta no oficial.", st_pie))

    SimpleDocTemplate(str(ruta_pdf), pagesize=A4,
                      topMargin=1.4 * cm, bottomMargin=1.4 * cm,
                      leftMargin=2 * cm, rightMargin=2 * cm).build(story)
    return ruta_pdf


# ----------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------

def procesar_dia(session, fecha, keywords_norm, incluir_siempre=True, numero=None):
    """
    Lee todo lo publicado en una fecha, aunque ese dia haya dos boletines.
    incluir_siempre: las Leyes y los manuales o procedimientos administrativos
    se informan aunque no tengan ningun termino vigilado. Va en False al buscar
    una palabra puntual.
    """
    CARPETA.mkdir(parents=True, exist_ok=True)
    CACHE_PDF.mkdir(parents=True, exist_ok=True)
    pedida = leer_fecha(fecha)
    if pedida:
        # "6-7-2026" y "06-07-2026" son el mismo dia: se guardan igual.
        fecha = pedida.strftime("%d-%m-%Y")
    fecha_disp = fecha.replace("-", "/")
    log("-" * 60)
    log(f"DIA {fecha_disp}")

    try:
        boletin = api_get(session, f"/obtenerBoletin/{fecha}/true")
    except Exception as e:
        log(f"  ERROR consultando boletin: {e}")
        # Hay errores sin mensaje: vacio, el dia pasaba por uno sin novedades.
        return {"fecha": fecha_disp, "error": str(e) or repr(e), "hallazgos": []}

    nro = ""
    otro = None
    fecha_pub = ""
    if isinstance(boletin, dict):
        # El numero viene anidado: {"boletin": {"numero": 7388, ...}, ...}
        b = boletin.get("boletin") if isinstance(boletin.get("boletin"), dict) else boletin
        nro = (b.get("numero") or b.get("nro_boletin") or b.get("nroBoletin")
               or boletin.get("numero") or boletin.get("nro_boletin") or "")
        fecha_pub = str(b.get("fecha_publicacion") or "").strip()
        otro = b.get("numero2")   # segunda edicion del mismo dia
    log(f"  Boletin Nro: {nro or '(no detectado)'}")

    # La API devuelve el ULTIMO boletin publicado cuando la fecha pedida no
    # tiene boletin propio (fin de semana / feriado). Sin este control, el
    # mismo boletin se procesaria y contaria varias veces en un rango.
    # Se corta ANTES de escribir el raw: si no, queda en disco un JSON con
    # el boletin del viernes "disfrazado" de sabado/domingo.
    publicada = leer_fecha(fecha_pub)
    if numero and (publicada != pedida or str(numero) not in (str(nro), str(otro))):
        # Se pidio un boletin puntual y vino otro: se corta antes de guardar nada.
        log(f"  ERROR: se pidio el Boletin {numero} y la API devolvio el "
            f"{nro or '(sin numero)'} del {fecha_pub or '(sin fecha)'}")
        return {"fecha": fecha_disp, "nro_boletin": "", "hallazgos": [],
                "error": f"la API no devolvio el Boletin {numero}"}
    if fecha_pub and not publicada:
        # Sin entender la fecha no se sabe de que dia es el boletin: se avisa,
        # en vez de informarlo como un dia sin publicacion.
        log(f"  ERROR: no se entiende la fecha de publicacion '{fecha_pub}'")
        return {"fecha": fecha_disp, "nro_boletin": "", "hallazgos": [],
                "error": f"fecha de publicacion desconocida: {fecha_pub}"}
    if publicada and publicada != pedida:
        log(f"  Sin boletin propio este dia (la API devolvio el del "
            f"{fecha_pub}). Dia omitido.")
        return {"fecha": fecha_disp, "nro_boletin": "", "docs_analizados": 0,
                "hallazgos": [], "sin_boletin": True}

    # Una respuesta sin documentos no pisa el crudo bueno de una corrida previa.
    raw = CARPETA / f"raw_boletin_{fecha}.json"
    if extraer_ids(boletin) or not raw.exists():
        raw.write_text(json.dumps(boletin, ensure_ascii=False, indent=2),
                       encoding="utf-8")

    try:
        secciones = api_get(session, f"/obtenerSeccionesBoletin/{fecha}")
        # Igual que el boletin, una respuesta vacia o una pagina de error no pisa
        # la buena. Aca no se exigen documentos: es solo el indice de secciones.
        raw = CARPETA / f"raw_secciones_{fecha}.json"
        if (secciones and isinstance(secciones, (list, dict))) or not raw.exists():
            raw.write_text(json.dumps(secciones, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    except Exception as e:
        log(f"  (no se pudo obtener secciones: {e})")
        secciones = {}

    ids = extraer_ids(boletin)
    if otro:
        try:
            segundo = api_get(session, f"/obtenerBoletin/{otro}/true")
            if str(segundo["boletin"]["numero"]) != str(otro):
                raise ValueError("la API devolvio otro boletin")
            if leer_fecha(segundo["boletin"].get("fecha_publicacion")) != pedida:
                raise ValueError("la API lo devolvio con otra fecha")
            ids2 = extraer_ids(segundo)
            if not ids or not ids2:
                raise ValueError("una de las dos ediciones vino sin documentos")
        except Exception as e:
            # Con una sola edicion el dia pareceria completo.
            log(f"  ERROR consultando el Boletin {otro}, del mismo dia: {e}")
            return {"fecha": fecha_disp, "hallazgos": [],
                    "error": f"no se pudo consultar el Boletin {otro}: {e}"}
        (CARPETA / f"raw_boletin_{fecha}_2.json").write_text(
            json.dumps(segundo, ensure_ascii=False, indent=2), encoding="utf-8")
        ambos = " y ".join(sorted((str(nro), str(otro)), key=int))
        log(f"  Segunda edicion del dia: Boletin {otro}")
        for i in ids.keys() | ids2.keys():
            en = ambos if i in ids and i in ids2 else str(nro if i in ids else otro)
            ids.setdefault(i, ids2.get(i))["boletin"] = en
        nro = ambos
    for i, info in extraer_ids(secciones).items():
        ids.setdefault(i, info)
    log(f"  Documentos detectados: {len(ids)}")

    if not ids:
        log("  No se detectaron IDs. Revisar raw_*.json para ajustar extraer_ids().")
        return {"fecha": fecha_disp, "nro_boletin": nro,
                "error": "la API respondio sin documentos",
                "docs_analizados": 0, "hallazgos": []}

    res_dia = {"fecha": fecha_disp, "nro_boletin": nro,
               "docs_detectados": len(ids), "docs_analizados": 0,
               "docs_sin_texto": 0, "docs_fallidos": [], "normas_sin_texto": [],
               "anexos_sin_texto": [], "docs_sin_guardar": [], "hallazgos": []}
    total = len(ids)
    carpeta_dia = NORMATIVAS / fecha

    def procesar_doc(i, doc_id, info):
        """
        Descarga, busca y (si matchea) guarda el PDF.
        Devuelve (estado, hallazgo o None, fuentes que no se pudieron leer).
        """
        session_h = _session_hilo()
        cita = info.get("cita", "")
        desc = info.get("desc", "")
        try:
            texto, fallos = descargar_texto(session_h, doc_id, info)
        except Exception as e:
            log(f"    [{i}/{total}] ERROR doc {doc_id}: {e}")
            texto, fallos = {}, ["Norma"]

        siempre = incluir_siempre and se_informa_siempre(cita, desc)
        # Cuenta la norma: un anexo legible no alcanza para saber que se aprobo.
        estado = "analizado"
        if "Norma" in fallos:
            estado = "fallido"
        elif not _legible(texto.get("Norma", []), MIN_TEXTO_NORMA):
            estado = "sin_texto"
            res_dia["normas_sin_texto"].append({"doc_id": doc_id, "cita": cita})

        # Un anexo no tiene texto, se lea o no la norma: sin este aviso
        # parecia revisado.
        ilegibles = []
        for n, paginas in texto.items():
            if n == "Norma" or n in fallos:
                continue
            sin, hojas = hojas_sin_texto(paginas)
            if sin == hojas:
                ilegibles.append(n)
            elif sin:
                ilegibles.append(f"{n} ({sin} de {hojas} hojas)")
        aviso = {"doc_id": doc_id, "cita": cita, "fuentes": ilegibles,
                 "en_parte": all("(" in n for n in ilegibles)}
        if ilegibles:
            res_dia["anexos_sin_texto"].append(aviso)

        hits = buscar_keywords(texto, keywords_norm)
        if not hits and not siempre:
            return (estado, None, fallos)

        etiqueta_doc = cita if cita else (desc[:60] if desc else f"Doc {doc_id}")
        # Se puntua sobre lo mismo que se guarda: el tablero recalcula con el
        # reporte y tiene que dar igual.
        guardadas = {k: {"cuerpo": v["cuerpo"][:MAX_MENCIONES],
                         "anexo": v["anexo"][:MAX_MENCIONES]}
                     for k, v in hits.items()}
        relevancia, score = clasificar_relevancia(guardadas, desc, cita)
        aviso["relevancia"] = relevancia
        partes_log = []
        for k, b in hits.items():
            nc, na = len(b["cuerpo"]), len(b["anexo"])
            detalle = f"{nc}c" + (f"+{na}a" if na else "")
            partes_log.append(f"{k} ({detalle})")
        log(f"    [{i}/{total}] >> [{relevancia}] {etiqueta_doc}: "
            f"{', '.join(partes_log) or 'Sin términos vigilados'}")

        archivos = []
        if relevancia in NIVELES_A_GUARDAR:
            archivos, faltan = guardar_normativa(session_h, doc_id, info, relevancia,
                                                 carpeta_dia)
            if faltan:
                res_dia["docs_sin_guardar"].append(
                    {"doc_id": doc_id, "cita": cita, "fuentes": faltan})

        hallazgo = {
            "doc_id": doc_id,
            "cita": cita,
            "descripcion": desc,
            "relevancia": relevancia,
            "score": score,
            "url": info.get("url_norma") or f"{API}/getUrlDocument/{doc_id}/4",
            "anexos_urls": list(info.get("anexos", [])),
            # Relativas: el reporte no tiene por que saber en que PC se genero.
            "archivos": [str(a.relative_to(CARPETA.parent)) for a in archivos],
            "keywords": guardadas,
        }
        if info.get("boletin"):
            hallazgo["boletin"] = info["boletin"]
        if fallos:
            hallazgo["incompleto"] = fallos
        return (estado, hallazgo, fallos)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futuros = {ex.submit(procesar_doc, i, doc_id, info): doc_id
                   for i, (doc_id, info) in enumerate(ids.items(), 1)}
        for fut in as_completed(futuros):
            estado, hallazgo, fallos = fut.result()
            if estado == "analizado":
                res_dia["docs_analizados"] += 1
            elif estado == "sin_texto":
                res_dia["docs_sin_texto"] += 1
            if fallos:
                doc_id = futuros[fut]
                res_dia["docs_fallidos"].append({
                    "doc_id": doc_id, "cita": ids[doc_id].get("cita", ""),
                    "sin_leer": fallos})
            if hallazgo:
                res_dia["hallazgos"].append(hallazgo)

    res_dia["hallazgos"].sort(key=lambda d: -d.get("score", 0))
    for clave in ("docs_fallidos", "normas_sin_texto", "anexos_sin_texto",
                  "docs_sin_guardar"):
        res_dia[clave].sort(key=lambda d: d["doc_id"])
    # El aviso nombra solo los primeros: que sean los de las normas que mas importan.
    niveles = ("ALTA", "MEDIA", "BAJA")
    res_dia["anexos_sin_texto"].sort(key=lambda d: (
        niveles.index(d["relevancia"]) if d.get("relevancia") else 3, d["en_parte"]))
    guardados = sum(len(h["archivos"]) for h in res_dia["hallazgos"])
    if guardados:
        log(f"  {guardados} PDF (normas y anexos) guardados en: {carpeta_dia}")
    return res_dia


def imprimir_gacetilla_consola(informe):
    print("\n" + "=" * 60)
    print("GACETILLA NORMATIVA AUTOMATIZADA")
    print("=" * 60)

    dias = informe.get("dias", [])
    if not dias:
        print("Sin datos para informar.")
        return

    fecha = dias[0].get("fecha", "")
    print()
    print("Novedades detectadas en el Boletin Oficial de la Ciudad de Buenos Aires")
    print("segun los criterios definidos para auditoria, tecnologia, datos y control.")
    print()
    print(f"Comunicacion automatica. {fecha}")
    print()

    todos = []
    for dia in dias:
        for h in dia.get("hallazgos", []):
            item = dict(h)
            item["_fecha"] = dia.get("fecha", "")
            item["_boletin"] = h.get("boletin") or dia.get("nro_boletin", "")
            todos.append(item)

    orden = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
    todos = sorted(todos, key=lambda x: (orden.get(x.get("relevancia", "BAJA"), 3),
                                         -x.get("score", 0)))

    for nivel in ["ALTA", "MEDIA", "BAJA"]:
        docs = [d for d in todos if d.get("relevancia") == nivel]
        if not docs:
            continue
        print()
        print(f"RELEVANCIA {nivel}")
        print("-" * 60)
        for d in docs:
            cita = d.get("cita") or f"Documento {d.get('doc_id')}"
            descripcion = d.get("descripcion") or "Sin descripcion disponible."
            url = d.get("url", "")
            etiquetas = []
            for k, b in d.get("keywords", {}).items():
                nc = len(b.get("cuerpo", []))
                na = len(b.get("anexo", []))
                detalle = []
                if nc:
                    detalle.append(f"{nc} en cuerpo")
                if na:
                    detalle.append(f"{na} en anexo")
                if detalle:
                    etiquetas.append(f"{k} ({', '.join(detalle)})")
            print()
            print(cita)
            print(descripcion)
            print(f"Etiquetas detectadas: {', '.join(etiquetas)}")
            print(f"(BOCBA {d.get('_boletin') or 's/n'} - {d.get('_fecha')})")
            print(f"VER BOCBA: {url}")


def main():
    fechas = rango_fechas()
    session = requests.Session()
    keywords_norm = [(k, norm(k), False) for k in KEYWORDS]
    keywords_norm += [(s, norm(s), True) for s in SIGLAS]
    for concepto, variantes in SINONIMOS.items():
        for v in variantes:
            keywords_norm.append((concepto, norm(v), False))

    log("=" * 60)
    log("MONITOR BOCBA v2 - busqueda directa en PDFs del boletin")
    if len(fechas) == 1:
        log(f"Fecha: {fechas[0].replace('-', '/')}")
    else:
        log(f"Rango: {fechas[0].replace('-','/')} a {fechas[-1].replace('-','/')} "
            f"({len(fechas)} dias)")
    log(f"Terminos: {', '.join(KEYWORDS)}")
    log(f"Siglas (exactas): {', '.join(SIGLAS)}")
    log(f"Conceptos con sinonimos: {', '.join(SINONIMOS.keys())}")
    log(f"Descargas en paralelo: {MAX_WORKERS} | Guardar PDF de: {', '.join(NIVELES_A_GUARDAR) or 'ninguna'}")
    log("=" * 60)

    informe = armar_informe([procesar_dia(session, fecha, keywords_norm)
                             for fecha in fechas])
    n_error = sum(1 for d in informe["dias"] if d.get("error"))
    incompleto = any(dia_incompleto(d) for d in informe["dias"])

    # Los PDF llevan el mismo tag que el reporte: tampoco pisan a los buenos.
    pedido = (f"{fechas[0]}" if len(fechas) == 1 else f"{fechas[0]}_a_{fechas[-1]}")
    tag = guardar_reporte(informe, pedido)
    if tag is None:
        print()
        for aviso in avisos_cobertura(informe):
            print(f"ATENCIÓN: {aviso}")
        print(f"Se conserva el reporte anterior: {CARPETA / f'reporte_{pedido}.json'}")
        return 1
    if tag != pedido:
        print("\nATENCIÓN: esta corrida leyó menos que la anterior en alguna fecha: "
              "se guarda aparte y el tablero sigue mostrando la mejor de cada fecha.")
    salida = CARPETA / f"reporte_{tag}.json"

    print("\n" + "=" * 60)
    print("RESUMEN CONSOLIDADO")
    print("=" * 60)

    total_hits = 0
    por_etiqueta = {}
    orden_rel = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
    conteo_rel = {"ALTA": 0, "MEDIA": 0, "BAJA": 0}

    for dia in informe["dias"]:
        h = dia.get("hallazgos", [])
        if not h:
            continue
        h_ordenado = sorted(h, key=lambda d: (orden_rel.get(d.get("relevancia", "BAJA"), 3),
                                              -d.get("score", 0)))
        print(f"\n### {dia['fecha']} - Boletin {dia.get('nro_boletin','?')} "
              f"- {len(h)} documento(s) con coincidencias:")
        for d in h_ordenado:
            total_hits += 1
            rel = d.get("relevancia", "BAJA")
            conteo_rel[rel] = conteo_rel.get(rel, 0) + 1
            partes = []
            tiene_cuerpo = False
            for k, b in d["keywords"].items():
                nc, na = len(b["cuerpo"]), len(b["anexo"])
                if nc:
                    tiene_cuerpo = True
                detalle = f"{nc} cuerpo" + (f" + {na} anexo" if na else "")
                partes.append(f"{k} ({detalle})")
                pe = por_etiqueta.setdefault(k, [0, 0])
                pe[0] += nc
                pe[1] += na
            titulo = d.get("cita") or f"Doc {d['doc_id']}"
            marca = ("  [Sin términos vigilados]" if not d["keywords"]
                     else "" if tiene_cuerpo else "  [solo en anexos]")
            print(f"  [{rel}] {titulo}{marca}")
            print(f"      {', '.join(partes)}")
            print(f"      {d['url']}")
            for k, b in d["keywords"].items():
                ej = (b["cuerpo"] or b["anexo"])
                if ej:
                    print(f"      Ej: {ej[0]['ctx'][:160]}")
                    break

    print("\n" + "-" * 60)
    for aviso in avisos_cobertura(informe):
        print(f"ATENCIÓN: {aviso}")
    if total_hits == 0:
        print(frase_sin_resultados(informe, "Sin coincidencias en el periodo analizado."))
    else:
        print(f"Total documentos con coincidencias: {total_hits}")
        print(f"Relevancia: {conteo_rel['ALTA']} ALTA, "
              f"{conteo_rel['MEDIA']} MEDIA, {conteo_rel['BAJA']} BAJA")
        print("\nPor etiqueta (cuerpo normativo / anexos):")
        for k, (nc, na) in sorted(por_etiqueta.items(), key=lambda x: -(x[1][0]+x[1][1])):
            print(f"  - {k}: {nc} en cuerpo, {na} en anexos  (total {nc+na})")
    # Rutas ABSOLUTAS: la terminal de VS Code las convierte en links
    # (Ctrl+Click); las relativas no siempre las reconoce.
    print(f"\nReporte completo: {salida.resolve()}")
    print(f"PDFs cacheados en: {CACHE_PDF.resolve()}")
    if any(h.get("archivos") for d in informe["dias"] for h in d.get("hallazgos", [])):
        print(f"PDF de las normas {', '.join(NIVELES_A_GUARDAR)} y sus anexos: "
              f"{NORMATIVAS.resolve()}")

    # Si un PDF esta abierto en el visor, Windows lo bloquea y la escritura
    # falla: avisamos y seguimos con los demas. La corrida no se corta, pero tampoco
    # termina con 0: ese PDF quedo viejo, y volver a correr lo arregla.
    pdf_abierto = False
    for generador, ruta, etiqueta in (
            (generar_pdf, CARPETA / f"informe_{tag}.pdf",
             "Informe PDF ejecutivo"),
            (generar_pdf_gacetilla, CARPETA / f"gacetilla_{tag}.pdf",
             "Gacetilla PDF"),
            (generar_pdf_gacetilla_reducida,
             CARPETA / f"gacetilla_reducida_{tag}.pdf",
             "Gacetilla reducida (solo ALTA)")):
        try:
            if generador(informe, ruta):
                print(f"{etiqueta}: {ruta.resolve()}")
        except PermissionError:
            pdf_abierto = True
            print(f"AVISO: no se pudo escribir {ruta.name} porque esta "
                  f"ABIERTO en el visor de PDF. Cerralo y volve a correr "
                  f"el monitor (el resto se genero igual).")

    # Con 0, la tarea diaria figura como "terminó bien": no alcanza con que la API
    # haya respondido, tambien hay que haber leido todos los documentos y guardado
    # los PDF. Un anexo escaneado no cuenta: volver a correr no lo arregla.
    return 1 if n_error or incompleto or pdf_abierto else 0


if __name__ == "__main__":
    sys.exit(main())
