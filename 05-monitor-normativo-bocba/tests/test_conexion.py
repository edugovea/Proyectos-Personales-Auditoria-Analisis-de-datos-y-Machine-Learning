"""
Pruebas de la conexion: usa los certificados del sistema operativo, y sigue
verificando que el servidor sea quien dice ser.
"""
import contextlib
import io
import ssl
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import truststore
from urllib3.util.ssl_ import create_urllib3_context

import buscar_bocba
import buscar_palabra
import monitor_bocba_v2 as m  # al importarlo se aplica el ajuste


class ConexionTest(unittest.TestCase):

    def test_usa_los_certificados_del_sistema(self):
        self.assertIsInstance(create_urllib3_context(), truststore.SSLContext)

    def test_la_verificacion_sigue_activa(self):
        contexto = create_urllib3_context()
        self.assertEqual(contexto.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(contexto.check_hostname)


class BuscarPorNumeroTest(unittest.TestCase):
    """"No pude consultar" y "ese numero no existe" son respuestas distintas."""

    BOLETIN = {"boletin": {"numero": 7519, "fecha_publicacion": "22/12/2026"}}

    def test_si_no_hay_respuesta_util_no_dice_que_no_existe(self):
        for caso, api in (
                ("caida", {"side_effect": IOError("timeout")}),
                ("pagina de mantenimiento", {"return_value": "<html>"}),
                ("sin fecha", {"return_value": {"boletin": {"numero": 7519}}})):
            with self.subTest(caso), mock.patch.object(m, "api_get", **api):
                with self.assertRaises(m.ErrorConsulta):
                    m.resolver_fecha_boletin(None, 7519)

    def test_si_responde_encuentra_el_numero_o_dice_que_no_esta(self):
        with mock.patch.object(m, "api_get", return_value=self.BOLETIN):
            self.assertEqual(m.resolver_fecha_boletin(None, 7519).isoformat(), "2026-12-22")
            self.assertIsNone(m.resolver_fecha_boletin(None, 99999))

    def test_pregunta_por_el_numero_y_no_adivina_la_fecha(self):
        with mock.patch.object(m, "api_get", return_value=self.BOLETIN) as api:
            m.resolver_fecha_boletin(None, 7519)
        api.assert_called_once_with(None, "/obtenerBoletin/7519/true")

    def test_la_consola_avisa_y_termina_con_error(self):
        salida = io.StringIO()
        with mock.patch.object(sys, "argv", ["buscar_bocba", "7519"]), \
                mock.patch.object(m, "api_get", side_effect=IOError("timeout")), \
                contextlib.redirect_stdout(salida):
            self.assertEqual(buscar_bocba.main(), 1)
        self.assertIn("No significa que el Boletin N 7519 no exista", salida.getvalue())


class CodigoDeSalidaTest(unittest.TestCase):
    """Los buscadores terminan con 1 si algo quedo sin leer o sin guardar."""

    def correr(self, programa, *args, pdf=None, **dia):
        res = {"fecha": "22/12/2026", "nro_boletin": 7519, "docs_detectados": 2,
               "docs_analizados": 2, "hallazgos": [], **dia}
        with mock.patch.object(sys, "argv", ["buscar", *args]), \
                mock.patch.object(m, "resolver_fecha_boletin", return_value=date(2026, 12, 22)), \
                mock.patch.object(m, "procesar_dia", return_value=res), \
                mock.patch.object(m, "guardar_reporte", return_value="x"), \
                mock.patch.object(m, "generar_pdf_gacetilla", return_value=None, side_effect=pdf), \
                contextlib.redirect_stdout(io.StringIO()):
            return programa.main()

    def test_los_dos_buscadores_avisan_si_algo_fallo(self):
        norma = {"doc_id": 1, "cita": "R 1", "relevancia": "ALTA", "url": "", "keywords": {}}
        falla = [{"doc_id": 2, "cita": "R 2", "fuentes": ["Norma"]}]
        for caso, codigo, dia in (
                ("todo bien", 0, {}),
                ("todo bien y hubo resultados", 0, {"hallazgos": [norma]}),
                ("fallo una descarga", 1, {"docs_fallidos": falla}),
                ("fallo una descarga y hubo resultados", 1,
                 {"docs_fallidos": falla, "hallazgos": [norma]}),
                ("no se guardo una ALTA", 1,
                 {"docs_sin_guardar": falla, "hallazgos": [norma]})):
            for programa, args in ((buscar_bocba, ["7519"]),
                                   (buscar_palabra, ["obra", "22-12-2026"])):
                with self.subTest(caso, programa=programa.__name__):
                    self.assertEqual(self.correr(programa, *args, **dia), codigo)

    def test_un_pdf_abierto_termina_con_error(self):
        norma = {"doc_id": 1, "cita": "R 1", "relevancia": "ALTA", "url": "", "keywords": {}}
        self.assertEqual(self.correr(buscar_bocba, "7519", pdf=PermissionError,
                                     hallazgos=[norma]), 1)

    def test_si_la_api_devuelve_otro_boletin_no_pisa_el_crudo_y_termina_con_error(self):
        # La primera consulta encuentra el 7519; la segunda trae otra cosa.
        for caso, numero, otro, fecha in (
                ("otra fecha", 7520, None, "23/12/2026"),
                ("otro numero, misma fecha", 7518, None, "22/12/2026"),
                ("dos boletines, ninguno es el pedido", 7517, 7518, "22/12/2026")):
            api = {"boletin": {"numero": numero, "numero2": otro, "fecha_publicacion": fecha},
                   "normas": [{"id_norma": 900001, "nombre": "R 1"}]}
            with self.subTest(caso), tempfile.TemporaryDirectory() as tmp, \
                    mock.patch.object(sys, "argv", ["buscar", "7519"]), \
                    mock.patch.multiple(
                        m, CARPETA=Path(tmp), CACHE_PDF=Path(tmp) / "cache",
                        NORMATIVAS=Path(tmp) / "normativas",
                        resolver_fecha_boletin=lambda *a: date(2026, 12, 22),
                        api_get=lambda *a: api,
                        _http_get=mock.Mock(side_effect=IOError("no deberia descargar"))), \
                    contextlib.redirect_stdout(io.StringIO()):
                crudo = Path(tmp) / "raw_boletin_22-12-2026.json"
                crudo.write_text("el bueno", encoding="utf-8")
                self.assertEqual(buscar_bocba.main(), 1)
                self.assertEqual(crudo.read_text(encoding="utf-8"), "el bueno")
                m._http_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
