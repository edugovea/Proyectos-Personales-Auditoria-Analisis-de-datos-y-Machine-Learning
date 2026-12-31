"""
Pruebas de cobertura del monitor: que "no pude leer" nunca se informe como
"no hubo novedades".

No usan internet ni tocan reportes_bocba/: las descargas se simulan y los
archivos van a una carpeta temporal.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import contextlib
import io
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import buscar_palabra
import monitor_bocba_v2 as m

FECHA = "06-07-2026"
GUARDA_PDF = m.NIVELES_A_GUARDAR   # el valor real: setUp lo cambia
KEYWORDS = [("ciberseguridad", "ciberseguridad", False)]


# Lo que el Boletin imprime en todas las paginas: no es texto de la norma.
PLANTILLA = ("Gobierno de la Ciudad Autónoma de Buenos Aires\n“2026 - Año del 30° "
             "Aniversario de la sanción de la Constitución de la Ciudad Autónoma de "
             "Buenos Aires”\n" + "…" * 171 + "\nBoletín Oficial de la Ciudad Autónoma "
             "de Buenos Aires - Nro 7520 - 23/12/2026")
# Mas corta que cualquier norma de las guardadas (192 caracteres propios).
NORMA_CORTA = ("RESOLUCIÓN N.° 1/LCABA/26 Artículo 1º.- Se acepta el veto a los artículos "
               "4°, 5° y 7° del Proyecto de Ley 1, en los términos del Decreto 1/2025. "
               "Art. 2º.- Comuníquese, etc.")


class Respuesta:
    def __init__(self, contenido):
        self.content = contenido


def pdf(texto):
    """Un PDF valido de una pagina con ese texto."""
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), textwrap.wrap(texto, 80))
        return doc.tobytes()


def texto_pdf(ruta):
    with pymupdf.open(ruta) as doc:
        return " ".join(" ".join(p.get_text() for p in doc).split())


def boletin(*normas):
    return {"boletin": {"numero": 7403, "fecha_publicacion": "06/07/2026"},
            "normas": list(normas)}


def norma(id_, anexos=()):
    return {"id_norma": id_, "nombre": f"Resolución N° {id_}", "sumario": "Prueba",
            "url_norma": f"https://x/norma/{id_}",
            "anexos": [{"filenet_firmado": u} for u in anexos]}


class CoberturaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "cache").mkdir()
        self.carpeta_real = m.CARPETA
        self.web = {}      # url -> bytes, o una excepcion
        self.api = boletin()
        self.secciones = []

        def http(_session, url, **_):
            r = self.web[url]
            if isinstance(r, Exception):
                raise r
            return Respuesta(r)

        def api(_session, path):
            if "Secciones" in path:
                return self.secciones
            if isinstance(self.api, Exception):
                raise self.api
            return self.api

        for nombre, valor in (("CARPETA", self.dir),
                              ("CACHE_PDF", self.dir / "cache"),
                              ("NORMATIVAS", self.dir / "normativas"),
                              ("NIVELES_A_GUARDAR", ()),
                              ("_http_get", http), ("api_get", api)):
            p = mock.patch.object(m, nombre, valor)
            p.start()
            self.addCleanup(p.stop)

    def dia(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return m.procesar_dia(None, FECHA, KEYWORDS)

    def correr(self, *args):
        """Corre main() y devuelve (codigo de salida, lo que imprimio)."""
        salida = io.StringIO()
        with mock.patch.object(sys, "argv", ["monitor", *args]), \
                contextlib.redirect_stdout(salida):
            codigo = m.main()
        return codigo, salida.getvalue()

    def en_cache(self, id_):
        return (self.dir / "cache" / f"{id_}_pag.json").exists()

    # --- descargas -----------------------------------------------------
    def test_norma_legible_no_se_pierde_si_falla_un_anexo(self):
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        self.web = {"https://x/norma/900001": pdf("plan de ciberseguridad"),
                    "https://x/anexo": IOError("404")}
        r = self.dia()
        self.assertEqual(len(r["hallazgos"]), 1)
        self.assertEqual(r["hallazgos"][0]["incompleto"], ["Anexo 1"])
        self.assertEqual(len(r["docs_fallidos"]), 1)
        self.assertFalse(self.en_cache(900001))

    def test_norma_caida_se_informa_y_no_se_cachea(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": IOError("timeout")}
        r = self.dia()
        self.assertEqual((r["docs_detectados"], r["docs_analizados"]), (1, 0))
        self.assertEqual(r["docs_fallidos"][0]["doc_id"], 900001)
        self.assertFalse(self.en_cache(900001))

    def test_pdf_danado_y_pagina_de_error_no_cuentan_como_leidos(self):
        for contenido in (b"%PDF-roto", b"<html>Sitio en mantenimiento</html>", b""):
            with self.subTest(contenido=contenido):
                self.api = boletin(norma(900001))
                self.web = {"https://x/norma/900001": contenido}
                r = self.dia()
                self.assertEqual(r["docs_analizados"], 0)
                self.assertEqual(len(r["docs_fallidos"]), 1)
                self.assertFalse(self.en_cache(900001))

    def test_cache_vacia_se_vuelve_a_descargar(self):
        (self.dir / "cache" / "900001_pag.json").write_text(
            json.dumps({"Norma": []}), encoding="utf-8")
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("ciberseguridad")}
        self.assertEqual(len(self.dia()["hallazgos"]), 1)

    def test_pdf_sin_texto_se_cuenta_aparte(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("")}
        r = self.dia()
        self.assertEqual((r["docs_analizados"], r["docs_sin_texto"]), (0, 1))

    def test_dia_completo_no_genera_avisos(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf(NORMA_CORTA)}
        self.assertEqual(m.avisos_cobertura({"dias": [self.dia()]}), [])

    # --- API caida -----------------------------------------------------
    def test_api_caida_no_se_informa_como_sin_novedades(self):
        self.api = IOError("API caida")
        codigo, consola = self.correr(FECHA)
        self.assertEqual(codigo, 1)
        self.assertIn("NO SE PUDO CONSULTAR", consola)
        self.assertNotIn("Sin coincidencias", consola)
        pdfs = list(self.dir.glob("*.pdf"))
        self.assertEqual(len(pdfs), 3)
        for p in pdfs:
            with self.subTest(pdf=p.name):
                t = texto_pdf(p)
                self.assertIn("NO SE PUDO CONSULTAR", t)
                for frase in ("Sin novedades", "Sin coincidencias", "Sin normas"):
                    self.assertNotIn(frase, t)

    def test_respuesta_sin_documentos_es_un_error(self):
        self.api = "<html>mantenimiento</html>"
        self.assertTrue(self.dia().get("error"))

    def test_api_caida_no_pisa_un_reporte_bueno(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("ciberseguridad")}
        codigo, _ = self.correr(FECHA)
        self.assertFalse(codigo)
        antes = {p.name: p.read_bytes() for p in self.dir.glob("*_06-07-2026.*")
                 if not p.name.startswith("raw_")}
        self.assertEqual(len(antes), 4)
        self.api = IOError("API caida")
        codigo, _ = self.correr(FECHA)
        self.assertEqual(codigo, 1)
        for nombre, contenido in antes.items():
            self.assertEqual((self.dir / nombre).read_bytes(), contenido, nombre)

    def test_cobertura_usa_la_corrida_mas_reciente(self):
        def guardar(nombre, ejecucion, dia):
            (self.dir / nombre).write_text(json.dumps(
                {"ejecucion": ejecucion, "dias": [dia]}), encoding="utf-8")
        guardar("reporte_a.json", "2026-07-06T07:00:00",
                {"fecha": "06/07/2026", "error": "API caida", "hallazgos": []})
        guardar("reporte_b.json", "2026-07-06T12:00:00",
                {"fecha": "06/07/2026", "docs_detectados": 1, "hallazgos": []})
        dia = m.cobertura_por_fecha(self.dir)["06/07/2026"]
        self.assertNotIn("error", dia)

    # --- una corrida peor no pisa en disco a una mejor --------------------
    def correr_dias(self, args, *dias):
        """Corre main() con dias ya procesados, uno por fecha pedida."""
        with mock.patch.object(m, "procesar_dia", side_effect=list(dias)):
            return self.correr(*args)

    def vigentes(self):
        return m.dias_vigentes(m.leer_reportes(self.dir))

    def test_una_corrida_incompleta_se_guarda_aparte(self):
        self.api = boletin(norma(900001), norma(900002))
        self.web = {f"https://x/norma/{i}": pdf("ciberseguridad") for i in (900001, 900002)}
        self.correr(FECHA)
        antes = {p.name: p.read_bytes() for p in self.dir.glob("*_06-07-2026.*")
                 if not p.name.startswith("raw_")}
        self.assertEqual(len(antes), 4)   # el reporte y los tres PDF
        for p in (self.dir / "cache").iterdir():
            p.unlink()
        self.web["https://x/norma/900002"] = IOError("timeout")
        _, consola = self.correr(FECHA)
        for nombre, contenido in antes.items():
            self.assertEqual((self.dir / nombre).read_bytes(), contenido, nombre)
        self.assertEqual(len(list(self.dir.glob("reporte_*.json"))), 2)
        self.assertEqual(len(list(self.dir.glob("*.pdf"))), 6)
        self.assertIn("se guarda aparte", consola)
        self.assertEqual(len(self.vigentes()["06/07/2026"]["hallazgos"]), 2)

    def test_una_corrida_igual_o_mejor_actualiza_el_mismo_archivo(self):
        fallido = [{"doc_id": 1, "cita": "R 1"}]
        for anterior in ({"docs_fallidos": fallido}, {"docs_fallidos": []},
                         {"sin_boletin": True}, {"error": "caida"}):
            with self.subTest(anterior):
                for p in self.dir.glob("reporte_*.json"):   # cada caso, de cero
                    p.unlink()
                self.correr_dias([FECHA], {"fecha": "06/07/2026", "hallazgos": [], **anterior})
                self.correr_dias([FECHA], {"fecha": "06/07/2026", "hallazgos": [],
                                           "docs_fallidos": [], "nro_boletin": 7403})
                self.assertEqual(len(list(self.dir.glob("reporte_*.json"))), 1)
                self.assertEqual(self.vigentes()["06/07/2026"]["nro_boletin"], 7403)

    def test_en_un_rango_no_se_pierde_ningun_dia(self):
        rango = [FECHA, "07-07-2026"]
        def dia(fecha, error=False):
            return {"fecha": fecha, "hallazgos": [], **({"error": "caida"} if error else {})}
        self.correr_dias(rango, dia("06/07/2026"), dia("07/07/2026", error=True))
        self.correr_dias(rango, dia("06/07/2026", error=True), dia("07/07/2026"))
        self.assertEqual([d.get("error") for d in self.vigentes().values()], [None, None])

    # --- carpetas ------------------------------------------------------------
    def test_la_carpeta_no_depende_de_donde_se_corre(self):
        proyecto = Path(m.__file__).resolve().parent
        self.assertEqual(self.carpeta_real, proyecto / "reportes_bocba")

    def test_crea_las_carpetas_que_falten(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("ciberseguridad")}
        nueva = self.dir / "nueva"
        with mock.patch.multiple(m, CARPETA=nueva, CACHE_PDF=nueva / "cache"):
            self.assertEqual(len(self.dia()["hallazgos"]), 1)

    def test_una_norma_baja_se_descarga_una_sola_vez_y_no_se_archiva(self):
        # Archivar los PDF ocupaba unos 93 MB por boletin y los bajaba de nuevo.
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        self.web = {"https://x/norma/900001": pdf("ciberseguridad"),
                    "https://x/anexo": pdf("ciberseguridad")}
        with mock.patch.object(m, "NIVELES_A_GUARDAR", GUARDA_PDF), \
                mock.patch.object(m, "_http_get", side_effect=m._http_get) as http:
            hallazgo = self.dia()["hallazgos"][0]
        self.assertEqual(sorted(c.args[1] for c in http.call_args_list), sorted(self.web))
        self.assertFalse((self.dir / "normativas").exists())
        self.assertEqual(hallazgo["url"], "https://x/norma/900001")
        self.assertEqual(hallazgo["anexos_urls"], ["https://x/anexo"])

    def test_el_reporte_no_guarda_la_ruta_de_la_pc(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("ciberseguridad")}
        with mock.patch.object(m, "NIVELES_A_GUARDAR", ("BAJA",)):
            archivos = self.dia()["hallazgos"][0]["archivos"]
        self.assertEqual(len(archivos), 1)
        self.assertFalse(Path(archivos[0]).is_absolute(), archivos)

    # --- anexos ----------------------------------------------------------
    def norma_alta(self):
        """Una norma ALTA (el sumario nombra el tema) con dos anexos."""
        n = norma(900001, ["https://x/anexo1", "https://x/anexo2"])
        n["sumario"] = "Aprueba la política de ciberseguridad"
        self.api = boletin(n)
        self.web = {"https://x/norma/900001": pdf("ciberseguridad: " + NORMA_CORTA),
                    "https://x/anexo1": pdf("uno " * 70), "https://x/anexo2": pdf("dos " * 70)}

    def test_una_norma_alta_se_guarda_con_todos_sus_anexos(self):
        self.norma_alta()
        with mock.patch.object(m, "NIVELES_A_GUARDAR", GUARDA_PDF):
            dia = self.dia()
        self.assertEqual(len(dia["hallazgos"][0]["archivos"]), 3)
        guardados = sorted((self.dir / "normativas").rglob("*.pdf"))
        self.assertEqual([texto_pdf(g).split()[0] for g in guardados],
                         ["ciberseguridad:", "uno", "dos"])
        self.assertEqual(m.avisos_cobertura({"dias": [dia]}), [])

    def test_avisa_si_no_pudo_guardar_un_anexo_de_una_alta(self):
        self.norma_alta()
        self.dia()                                  # deja el texto en el cache
        self.web["https://x/anexo2"] = b"<html>mantenimiento</html>"
        with mock.patch.object(m, "NIVELES_A_GUARDAR", GUARDA_PDF):
            avisos = " ".join(m.avisos_cobertura({"dias": [self.dia()]}))
        self.assertIn("sin guardar", avisos)
        self.assertIn("Anexo 2", avisos)

    def test_avisa_si_un_anexo_esta_escaneado(self):
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        self.web = {"https://x/norma/900001": pdf("sin coincidencias"),
                    "https://x/anexo": pdf("")}
        for texto in ("", "ANEXO I"):              # a veces solo se lee el titulo
            with self.subTest(texto):
                self.web["https://x/anexo"] = pdf(texto)
                for viejo in (self.dir / "cache").glob("*.json"):
                    viejo.unlink()
                avisos = " ".join(m.avisos_cobertura({"dias": [self.dia()]}))
                self.assertIn("Resolución N° 900001: Anexo 1", avisos)

    # Un escaneo real trae la plantilla del Boletin: contarla lo hacia pasar por leido.
    def test_la_plantilla_del_boletin_no_cuenta_como_texto(self):
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        self.web = {"https://x/norma/900001": b"", "https://x/anexo": b""}
        anexo = "plan de ciberseguridad del organismo. " * 8
        firma = "Este documento fue Aprobado y Firmado Electrónicamente"
        titulo = "RESOLUCIÓN N° 1234/GCABA/MHFGC/2026"
        for paginas, texto_anexo, analizados, con_aviso in (
                ([PLANTILLA], anexo, 0, "a mano (Resolución N° 900001)"),
                ([titulo + PLANTILLA, PLANTILLA], anexo, 0, "a mano (Resolución N° 900001)"),
                ([NORMA_CORTA + PLANTILLA], anexo, 1, None),
                ([NORMA_CORTA + PLANTILLA], firma, 1, "Resolución N° 900001: Anexo 1")):
            with self.subTest(norma=paginas[0][:20], anexo=texto_anexo[:20]):
                (self.dir / "cache" / "900001_pag.json").write_text(json.dumps(
                    {"Norma": paginas, "Anexo 1": [texto_anexo]}), encoding="utf-8")
                r = self.dia()
                self.assertEqual(r["docs_analizados"], analizados)
                avisos = " ".join(m.avisos_cobertura({"dias": [r]}))
                self.assertIn(con_aviso, avisos) if con_aviso else self.assertEqual(avisos, "")

    # El sello del expediente y la hoja de firmas estan en todos los anexos, tambien en
    # los escaneados: sumados pasaban los 200 caracteres y el anexo figuraba leido.
    def test_un_anexo_se_mide_hoja_por_hoja(self):
        sello = PLANTILLA + "\nIF-2026-12345678-GCABA-DGTAL\nPágina 1 de 9\n"
        firmas = ("G O B I E R N O DE LA C I U D A D DE B U E N O S A I R E S\nHoja "
                  "Adicional de Firmas\nInforme gráfico\nNúmero:\nReferencia: "
                  + "Anexo de la contratación " * 12 + "\nEl documento fue importado por "
                  "el sistema GEDO con un total de 9 pagina/s.")
        texto = sello + "plan de obras del organismo. " * 10
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        for hojas, aviso in (([sello] * 9 + [firmas], "Resolución N° 900001: Anexo 1)"),
                             ([firmas], "Resolución N° 900001: Anexo 1)"),
                             (["Documento firmado con firma digital remota de la "
                               "Secretaría de Modernización (Ley 25.506) La Fecha, Hora y la "
                               "Firma Digital se encuentran embebidas en el documento. "
                               "ANEXO"], "Resolución N° 900001: Anexo 1)"),
                             ([texto, sello, sello, firmas], "Anexo 1 (2 de 3 hojas)"),
                             # Una tabla de un renglon es corta, pero se lee entera.
                             (["Renglón Firma adjudicataria Cantidad Precio Unitario "
                               "Precio Total 1 EMPRESA SRL 1 $ 534.100 $ 534.100"], None),
                             ([texto, texto, firmas], None)):
            with self.subTest(aviso=aviso, hojas=len(hojas)):
                (self.dir / "cache" / "900001_pag.json").write_text(json.dumps(
                    {"Norma": [NORMA_CORTA], "Anexo 1": hojas}), encoding="utf-8")
                r = self.dia()
                avisos = " ".join(m.avisos_cobertura({"dias": [r]}))
                self.assertIn(aviso, avisos) if aviso else self.assertEqual(avisos, "")
                # Volver a correr no lo arregla: se avisa, pero no es una falla.
                self.assertEqual((r["docs_analizados"], r["docs_fallidos"]), (1, []))
                self.assertEqual(self.correr(FECHA)[0], 0)

    def test_los_anexos_sin_leer_de_las_alta_se_nombran_primero(self):
        # El aviso nombra cinco: sin orden, una ALTA podia quedar en los "...".
        normas = [norma(900001 + i, [f"https://x/anexo{i}"]) for i in range(7)]
        normas[6]["sumario"] = "Aprueba la política de ciberseguridad"
        self.api = boletin(*normas)
        legible = "plan de obras del organismo. " * 10
        for n in normas:
            # La primera se leyo en parte: va despues de las que no se leyeron nada.
            hojas = [legible, ""] if n is normas[0] else [""]
            (self.dir / "cache" / f"{n['id_norma']}_pag.json").write_text(json.dumps(
                {"Norma": [NORMA_CORTA + " ciberseguridad"], "Anexo 1": hojas}),
                encoding="utf-8")
        aviso, = m.avisos_cobertura({"dias": [self.dia()]})
        self.assertIn("(ALTA) Resolución N° 900007: Anexo 1; Resolución N° 900002", aviso)

    # --- lo que no se pudo hacer no termina bien ------------------------------
    def test_un_error_sin_mensaje_no_parece_sin_novedades(self):
        self.api = TimeoutError()                   # str() da ""
        codigo, consola = self.correr(FECHA)
        self.assertEqual(codigo, 1)
        self.assertIn("NO SE PUDO CONSULTAR", consola)
        self.assertNotIn("Sin coincidencias", consola)

    def test_si_no_se_guarda_un_pdf_la_corrida_no_termina_bien(self):
        self.norma_alta()
        self.dia()                                  # deja el texto en el cache
        self.web["https://x/anexo2"] = b"<html>mantenimiento</html>"
        with mock.patch.object(m, "NIVELES_A_GUARDAR", GUARDA_PDF):
            codigo, consola = self.correr(FECHA)
            self.assertEqual(codigo, 1)
            self.assertIn("sin guardar", consola)
            self.web["https://x/anexo2"] = pdf("dos " * 70)
            self.assertEqual(self.correr(FECHA)[0], 0)

    # Con el PDF abierto en el visor, Windows no deja reemplazarlo: queda el viejo.
    def test_si_un_pdf_esta_abierto_la_corrida_no_termina_bien(self):
        self.api = boletin(norma(900001))
        self.web = {"https://x/norma/900001": pdf("plan de auditoria " * 20)}
        self.assertEqual(self.correr(FECHA)[0], 0)      # sin nada abierto, termina bien
        with mock.patch.object(m, "generar_pdf", side_effect=PermissionError):
            codigo, consola = self.correr(FECHA)
        self.assertEqual(codigo, 1)
        self.assertIn("ABIERTO en el visor", consola)
        self.assertIn("Gacetilla PDF:", consola)        # los demas se generan igual

    # La tarea diaria se entera por este codigo: con 0, el tablero dice "terminó bien".
    def test_si_falla_una_descarga_la_corrida_no_termina_bien(self):
        self.api = boletin(norma(900001), norma(900002))
        self.web = {"https://x/norma/900001": pdf(NORMA_CORTA),
                    "https://x/norma/900002": IOError("timeout")}
        codigo, consola = self.correr(FECHA)
        self.assertEqual(codigo, 1)
        self.assertIn("Resolución N° 900002", consola)
        self.web["https://x/norma/900002"] = pdf(NORMA_CORTA)
        self.assertEqual(self.correr(FECHA)[0], 0)

    # El anexo solo no alcanza: sin la norma no se sabe que se aprobo.
    def test_un_anexo_legible_no_tapa_que_la_norma_no_se_pudo_leer(self):
        self.api = boletin(norma(900001, ["https://x/anexo"]))
        anexo = pdf("plan de ciberseguridad del organismo. " * 8)
        for contenido, campo in ((pdf(""), "docs_sin_texto"),
                                 (pdf("LEY 1"), "docs_sin_texto"),   # solo el titulo
                                 (IOError("timeout"), "docs_fallidos")):
            with self.subTest(contenido=str(contenido)[:20], campo=campo):
                self.web = {"https://x/norma/900001": contenido, "https://x/anexo": anexo}
                for viejo in (self.dir / "cache").glob("*.json"):
                    viejo.unlink()
                r = self.dia()
                self.assertEqual(r["docs_analizados"], 0)
                self.assertTrue(r[campo])
                self.assertEqual(r["anexos_sin_texto"], [])   # el anexo si se leyo
                self.assertIn("Resolución N° 900001",
                              " ".join(m.avisos_cobertura({"dias": [r]})))
                # Lo encontrado en el anexo no se pierde.
                self.assertEqual(len(r["hallazgos"]), 1)

    # --- indice de secciones ---------------------------------------------
    def test_secciones_vacias_no_pisan_las_buenas(self):
        # El indice real no trae documentos: no sirve exigirle que los tenga.
        indice = [{"superseccion_id": 1, "nombre": "Normas"}]
        ruta = self.dir / f"raw_secciones_{FECHA}.json"
        for respuesta in (indice, [], {}, "", "<html>mantenimiento</html>"):
            with self.subTest(respuesta=respuesta):
                self.secciones = respuesta
                self.dia()
                self.assertEqual(json.loads(ruta.read_text(encoding="utf-8")), indice)

    def test_secciones_nuevas_si_actualizan(self):
        ruta = self.dir / f"raw_secciones_{FECHA}.json"
        for nombre in ("Normas", "Licitaciones"):
            self.secciones = [{"superseccion_id": 1, "nombre": nombre}]
            self.dia()
            self.assertEqual(json.loads(ruta.read_text(encoding="utf-8")), self.secciones)

    # --- fecha de publicacion --------------------------------------------
    def con_fecha(self, publicacion, pedida=FECHA):
        self.api = boletin(norma(900001))
        self.api["boletin"]["fecha_publicacion"] = publicacion
        self.web = {"https://x/norma/900001": pdf("ciberseguridad")}
        with contextlib.redirect_stdout(io.StringIO()):
            return m.procesar_dia(None, pedida, KEYWORDS)

    def test_la_misma_fecha_en_otro_formato_es_el_mismo_dia(self):
        for publicacion in ("06/07/2026", "6/7/2026", "06-07-2026", "2026-07-06",
                            "2026-07-06T00:00:00", "2026-07-06T03:00:00.000Z"):
            with self.subTest(publicacion):
                r = self.con_fecha(publicacion)
                self.assertNotIn("sin_boletin", r)
                self.assertEqual(len(r["hallazgos"]), 1)

    def test_otra_fecha_en_cualquier_formato_es_sin_boletin(self):
        for publicacion in ("03/07/2026", "2026-07-03"):
            with self.subTest(publicacion):
                self.assertTrue(self.con_fecha(publicacion).get("sin_boletin"))

    def test_fecha_que_no_se_entiende_se_avisa(self):
        r = self.con_fecha("lunes 6")
        self.assertNotIn("sin_boletin", r)
        self.assertIn("lunes 6", r.get("error", ""))

    def test_la_fecha_pedida_se_guarda_siempre_igual(self):
        r = self.con_fecha("06/07/2026", pedida="6-7-2026")
        self.assertEqual((r["fecha"], len(r["hallazgos"])), ("06/07/2026", 1))

    # --- fechas escritas en la consola ---------------------------------------
    def test_una_fecha_mal_escrita_no_consulta_ni_guarda(self):
        for args in (["manana"], ["31-02-2026"], [FECHA, "07-13-2026"],
                     [FECHA, FECHA, FECHA]):
            with self.subTest(args), mock.patch.object(m, "procesar_dia") as consulta:
                with self.assertRaises(SystemExit) as fin:
                    self.correr(*args)
                self.assertNotIn(fin.exception.code, (0, None))
                consulta.assert_not_called()
        self.assertEqual(list(self.dir.glob("reporte_*")), [])

    def test_la_ayuda_no_consulta(self):
        with mock.patch.object(m, "procesar_dia") as consulta, \
                self.assertRaises(SystemExit) as fin:
            self.correr("--help")
        self.assertEqual(fin.exception.code, 0)
        consulta.assert_not_called()

    def test_la_misma_fecha_se_guarda_en_el_mismo_archivo(self):
        for escrita in ("06-07-2026", "6-7-2026", "06/07/2026", "2026-07-06"):
            self.correr_dias([escrita], {"fecha": "06/07/2026", "hallazgos": []})
        self.assertEqual([p.name for p in self.dir.glob("reporte_*")],
                         ["reporte_06-07-2026.json"])

    def test_un_rango_al_reves_se_ordena(self):
        with mock.patch.object(sys, "argv", ["monitor", "02-07-2026", "30-06-2026"]):
            self.assertEqual(m.rango_fechas(), ["30-06-2026", "01-07-2026", "02-07-2026"])

    def test_buscar_palabra_tampoco_acepta_una_fecha_mal_escrita(self):
        with mock.patch.object(sys, "argv", ["buscar", "obra", "31-02-2026"]), \
                mock.patch.object(m, "procesar_dia") as consulta, \
                contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit):
            buscar_palabra.main()
        consulta.assert_not_called()

    def test_dia_sin_boletin_propio_no_es_error(self):
        self.api = boletin(norma(900001))
        codigo, _ = self.correr("05-07-2026")
        self.assertFalse(codigo)


if __name__ == "__main__":
    unittest.main()
