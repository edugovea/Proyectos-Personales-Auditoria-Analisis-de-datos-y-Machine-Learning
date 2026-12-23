"""
Pruebas de la conexion: usa los certificados del sistema operativo, y sigue
verificando que el servidor sea quien dice ser.
"""
import contextlib
import io
import ssl
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import truststore
from urllib3.util.ssl_ import create_urllib3_context

import buscar_bocba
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


if __name__ == "__main__":
    unittest.main()
