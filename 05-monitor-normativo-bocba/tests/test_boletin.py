"""
Pruebas de que se lee de un dia: las Leyes entran siempre y, si hubo dos
boletines, se leen los dos. Sin internet.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor_bocba_v2 as m

AUDITORIA = [("auditoria", "auditoria", False)]


def boletin(numero, otro, **normas):
    return {"boletin": {"numero": numero, "numero2": otro,
                        "fecha_publicacion": "02/07/2026"},
            "normas": [{"id_norma": int(i[1:]), "nombre": cita, "sumario": "Prueba",
                        "url_norma": f"https://x/{i[1:]}", "anexos": []}
                       for i, cita in normas.items()]}


class BoletinTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.api = {}

    def procesar(self, textos, **kw):
        def api_get(_s, path):
            clave = path.split("/")[2]
            if path.startswith("/obtenerSecciones"):
                return {}
            if isinstance(self.api[clave], Exception):
                raise self.api[clave]
            return self.api[clave]

        def http(_s, url, **_):
            texto = textos[url.rsplit("/", 1)[1]]
            if texto is None:
                raise IOError("timeout")
            with pymupdf.open() as doc:
                doc.new_page().insert_text((72, 72), texto)
                return mock.Mock(content=doc.tobytes())

        with mock.patch.multiple(m, CARPETA=self.dir, CACHE_PDF=self.dir / "cache",
                                 NORMATIVAS=self.dir / "normativas",
                                 NIVELES_A_GUARDAR=(), api_get=api_get, _http_get=http), \
                contextlib.redirect_stdout(io.StringIO()):
            return m.procesar_dia(None, "02-07-2026", AUDITORIA, **kw)

    def citas(self, dia):
        return {h["cita"]: h["relevancia"] for h in dia["hallazgos"]}

    # --- Leyes ------------------------------------------------------------
    def test_una_ley_sin_terminos_vigilados_aparece_como_alta(self):
        self.api["02-07-2026"] = boletin(7400, None, d900001="Ley N° 6945",
                                         d900002="Resolución N° 1/X/26")
        dia = self.procesar({"900001": "Mes de la Fertilidad", "900002": "Otra cosa"})
        self.assertEqual(self.citas(dia), {"Ley N° 6945": "ALTA"})
        # Los tres PDF tienen que poder mostrar una norma sin terminos.
        informe = m.armar_informe([dia])
        with contextlib.redirect_stdout(io.StringIO()):
            for generar in (m.generar_pdf, m.generar_pdf_gacetilla,
                            m.generar_pdf_gacetilla_reducida):
                with self.subTest(generar.__name__):
                    ruta = self.dir / "s.pdf"
                    generar(informe, ruta)
                    with pymupdf.open(ruta) as doc:
                        self.assertIn("6945", "".join(p.get_text() for p in doc))

    def test_una_ley_que_no_se_pudo_leer_aparece_y_se_avisa(self):
        self.api["02-07-2026"] = boletin(7400, None, d900001="Ley N° 6945")
        dia = self.procesar({"900001": None})
        self.assertEqual(self.citas(dia), {"Ley N° 6945": "ALTA"})
        self.assertIn("1 de 1 documentos", " ".join(m.avisos_cobertura({"dias": [dia]})))

    def test_un_manual_sin_terminos_vigilados_aparece_como_alta(self):
        crudo = boletin(7400, None, d900001="Resolución N° 6/IGE/26")
        crudo["normas"][0]["sumario"] = "Aprueba el Manual de Procedimientos"
        self.api["02-07-2026"] = crudo
        textos = {"900001": "Otra cosa"}
        self.assertEqual(self.citas(self.procesar(textos)),
                         {"Resolución N° 6/IGE/26": "ALTA"})
        self.assertEqual(self.procesar(textos, incluir_siempre=False)["hallazgos"], [])

    def test_al_buscar_una_palabra_no_se_agregan_leyes(self):
        self.api["02-07-2026"] = boletin(7400, None, d900001="Ley N° 6945")
        dia = self.procesar({"900001": "Mes de la Fertilidad"}, incluir_siempre=False)
        self.assertEqual(dia["hallazgos"], [])

    # --- dos boletines el mismo dia ----------------------------------------
    TEXTOS = dict.fromkeys(("900001", "900002", "900003"), "auditoria interna")

    def test_un_dia_con_dos_boletines_se_lee_entero(self):
        self.api["02-07-2026"] = boletin(7400, 7401, d900001="R 1", d900002="R 2")
        self.api["7401"] = boletin(7401, 7400, d900002="R 2", d900003="R 3")
        dia = self.procesar(self.TEXTOS)
        self.assertEqual((dia["nro_boletin"], dia["docs_detectados"]), ("7400 y 7401", 3))
        self.assertEqual({h["cita"]: h["boletin"] for h in dia["hallazgos"]},
                         {"R 1": "7400", "R 2": "7400 y 7401", "R 3": "7401"})

    def test_si_falta_uno_de_los_dos_el_dia_no_figura_completo(self):
        self.api["02-07-2026"] = boletin(7400, 7401, d900001="R 1")
        for caso in (IOError("timeout"), boletin(7520, None)):
            with self.subTest(type(caso).__name__):
                self.api["7401"] = caso
                dia = self.procesar(self.TEXTOS)
                self.assertIn("7401", dia["error"])
                self.assertIn("NO SE PUDO CONSULTAR",
                              " ".join(m.avisos_cobertura({"dias": [dia]})))


    def test_una_edicion_vacia_o_de_otra_fecha_no_se_da_por_leida(self):
        llena, vacia = {"d900001": "R 1"}, {}
        otra_fecha = boletin(7401, 7400, d900002="R 2")
        otra_fecha["boletin"]["fecha_publicacion"] = "03/07/2026"
        for caso, primera, segunda in (
                ("primera vacia", vacia, boletin(7401, 7400, d900002="R 2")),
                ("segunda vacia", llena, boletin(7401, 7400)),
                ("segunda de otra fecha", llena, otra_fecha)):
            with self.subTest(caso):
                self.api = {"02-07-2026": boletin(7400, 7401, **primera), "7401": segunda}
                # Sin numero, como en la tarea diaria.
                self.assertIn("7401", self.procesar(self.TEXTOS).get("error", ""))


if __name__ == "__main__":
    unittest.main()
