"""
Los PDF del monitor: informe ejecutivo, gacetilla y edicion reducida.

Reciben un informe ya armado y lo escriben en un archivo. No consultan la API ni
deciden la relevancia: eso lo hace monitor_bocba_v2.py, que importa este archivo
(y nunca al reves).
"""
import re
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from comun import avisos_cobertura, frase_sin_resultados, log, norm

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
