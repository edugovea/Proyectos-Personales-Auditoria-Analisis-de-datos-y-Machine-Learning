"""
Pruebas del medidor de la API: no culpar a la API de lo que no se pudo medir, y no dar
por buena una respuesta que no sirve. No consultan internet ni crean la tarea de Windows.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import medir_api as med  # noqa: E402

AHORA = datetime(2026, 12, 28, 6, 30)
BOLETIN = {"boletin": {"numero": 7521, "fecha_publicacion": "28/12/2026"},
           "normas": {"normas": {"Poder Ejecutivo": [{"id_norma": 900001}, {"id_norma": 900002}]}}}
# Lo que contesto la API el 26/12/2026 para todas las fechas.
SIN_NORMAS = dict(BOLETIN, normas={"errores": ["No se encontro resultados. "
                                               "Archivo fuente XML no encontrado."]})


class Internet:
    """Una sesion falsa: que contesta la API y que contesta el resto de internet."""

    def __init__(self, api, control=204):
        self.api, self.control = api, control

    def get(self, url, **_):
        dice = self.api if url.startswith(med.mon.API) else self.control
        if isinstance(dice, Exception):
            raise dice
        r = requests.Response()
        r.status_code, r.url = (dice, url) if isinstance(dice, int) else (200, url)
        if not isinstance(dice, int):
            r.json = lambda: dice
        return r


def fila(horas, resultado="funciona", boletin=7521, red="casa", segundos="1.0", detalle=None):
    contesto = resultado in ("funciona", "sin normas")
    if detalle is None:
        detalle = "300 normas" if resultado == "funciona" else ""
    return {"momento": AHORA + timedelta(hours=horas), "resultado": resultado,
            "segundos": segundos, "boletin": str(boletin) if contesto else "",
            "fecha_boletin": "", "red": red, "detalle": detalle}


class MedirTest(unittest.TestCase):
    def medir(self, api, control=204):
        with (mock.patch.object(med, "red_actual", return_value="casa"),
              mock.patch.object(med.mon.time, "sleep")):
            return med.medir(Internet(api, control), AHORA)

    def test_una_respuesta_con_boletin_funciona(self):
        f = self.medir(BOLETIN)
        self.assertEqual((f["resultado"], f["boletin"], f["fecha_boletin"], f["detalle"]),
                         ("funciona", 7521, "2026-12-28", "2 normas"))

    # Contesta, pero no entrega lo que se necesita. Anota el motivo que da la API.
    def test_un_boletin_sin_normas_no_cuenta_como_que_funciona(self):
        f = self.medir(SIN_NORMAS)
        self.assertEqual((f["resultado"], f["boletin"]), ("sin normas", 7521))
        self.assertIn("XML no encontrado", f["detalle"])
        for normas in (None, [], {}, "texto"):
            with self.subTest(normas):
                f = self.medir(dict(BOLETIN, normas=normas))
                self.assertEqual(f["resultado"], "sin normas")
                self.assertTrue(f["detalle"])

    def test_hace_una_sola_consulta(self):
        api = Internet(BOLETIN)
        with (mock.patch.object(med, "red_actual", return_value="casa"),
              mock.patch.object(api, "get", side_effect=api.get) as pedidos):
            med.medir(api, AHORA)
        self.assertEqual(pedidos.call_count, 1)

    # Contestar 200 no alcanza: tiene que traer un boletin.
    def test_una_respuesta_que_no_sirve_es_una_falla(self):
        for nombre, api in (("error del servidor", 503), ("vacia", {}), ("otra cosa", ["x"]),
                            ("no es JSON", "<html>mantenimiento</html>"),
                            ("sin boletin", {"normas": BOLETIN["normas"]}),
                            ("sin numero", {"boletin": {"fecha_publicacion": "28/12/2026"}}),
                            ("sin fecha", {"boletin": {"numero": 7521}}),
                            ("no contesta", requests.ConnectTimeout("tarda"))):
            with self.subTest(nombre):
                f = self.medir(api)
                self.assertEqual(f["resultado"], "falla")
                self.assertTrue(f["detalle"])
                self.assertEqual(f["boletin"], "")

    # Sin internet, o con un antivirus que corta todo, la API no tiene la culpa.
    def test_si_no_hay_internet_no_es_una_falla_de_la_api(self):
        for error in (requests.ConnectionError("sin red"), requests.exceptions.SSLError("cert")):
            with self.subTest(type(error).__name__):
                self.assertEqual(self.medir(error, control=error)["resultado"], "sin medir")

    def test_un_certificado_rechazado_solo_en_la_api_si_es_una_falla(self):
        self.assertEqual(self.medir(requests.exceptions.SSLError("cert"))["resultado"], "falla")


class GuardarTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.archivo = Path(tmp.name) / "reportes_bocba" / "medicion_api.csv"

    def test_agrega_renglones_y_los_lee_igual(self):
        for h in (1, 0):
            f = fila(h, "falla", detalle='503, "mantenimiento" según el servidor')
            f["momento"] = f["momento"].isoformat()
            self.assertTrue(med.guardar(f, self.archivo))
        leidas = med.leer(self.archivo)
        self.assertEqual([f["momento"] for f in leidas], [AHORA, AHORA + timedelta(hours=1)])
        self.assertEqual(leidas[0]["detalle"], '503, "mantenimiento" según el servidor')

    # Con el archivo abierto en Excel, Windows no deja escribir.
    def test_si_el_archivo_esta_abierto_espera(self):
        real, veces = Path.open, []

        def abierto(ruta, *a, **k):
            veces.append(1)
            if len(veces) < 3:
                raise PermissionError("abierto en Excel")
            return real(ruta, *a, **k)
        f = dict(fila(0), momento=AHORA.isoformat())
        with mock.patch.object(Path, "open", abierto):
            self.assertTrue(med.guardar(f, self.archivo, espera=0))
            veces[:] = []
            self.assertFalse(med.guardar(f, self.archivo, intentos=2, espera=0))
        self.assertEqual(len(med.leer(self.archivo)), 1)


class ResumenTest(unittest.TestCase):
    def resumen(self, *filas):
        return "\n".join(med.resumir(list(filas)))

    def test_sin_mediciones_lo_dice(self):
        self.assertIn("Todavía no hay mediciones", self.resumen())

    def test_cuenta_solo_lo_medido(self):
        texto = self.resumen(fila(0), fila(1), fila(2, "falla", detalle="503"),
                             fila(3, "sin medir"), fila(9))
        self.assertIn("Horas medidas: 4 de 10", texto)
        self.assertIn("contestó en 3 de 4 mediciones (75,0%)", texto)
        self.assertIn("Entregó las normas en 3 de 4 (75,0%)", texto)
        self.assertIn("cortó la conexión: 1", texto)

    # Hay redes con internet que no llegan a la API: esas fallas no son de la API.
    def test_una_red_donde_nunca_funciono_no_cuenta(self):
        texto = self.resumen(fila(0), fila(1, "falla", red="otra"), fila(2, "falla", red="otra"))
        self.assertIn("contestó en 1 de 1 mediciones (100,0%)", texto)
        self.assertIn("la API nunca funcionó: 2", texto)
        self.assertNotIn("Cuándo falló", texto)

    def test_si_no_funciono_nunca_no_saca_conclusiones(self):
        texto = self.resumen(fila(0, "falla"), fila(1, "falla"))
        self.assertIn("Ninguna medición sirve todavía", texto)
        self.assertNotIn("%", texto)

    def test_contestar_y_entregar_las_normas_se_cuentan_por_separado(self):
        texto = self.resumen(fila(0), fila(1, "sin normas", detalle="XML"),
                             fila(2, "sin normas", detalle="XML"), fila(3, "falla", detalle="503"))
        self.assertIn("contestó en 3 de 4 mediciones (75,0%)", texto)
        self.assertIn("Entregó las normas en 1 de 4 (25,0%)", texto)
        self.assertIn("28/12 07:30 a 28/12 08:30 (2 seguidas), sin normas: XML", texto)
        self.assertIn("28/12 09:30, falla: 503", texto)

    # Antes no se miraban las normas: esas filas no se cambian ni entran en esa cuenta.
    def test_lo_medido_antes_solo_dice_si_contesto(self):
        texto = self.resumen(fila(0, detalle=""), fila(1, "falla"), fila(2, detalle=""),
                             fila(3), fila(4, "sin normas", detalle="XML"))
        self.assertIn("contestó en 4 de 5 mediciones (80,0%)", texto)
        self.assertIn("Entregó las normas en 1 de 2 (50,0%), desde el 28/12 09:30", texto)
        self.assertIn("Las 3 anteriores", texto)
        texto = self.resumen(fila(0, detalle=""), fila(1, detalle=""))
        self.assertNotIn("Entregó", texto)
        self.assertIn("Las 2 anteriores", texto)

    def test_una_red_que_solo_trajo_boletines_sin_normas_llega_a_la_api(self):
        texto = self.resumen(fila(0, "sin normas", red="otra"), fila(1, "falla", red="otra"))
        self.assertIn("contestó en 1 de 2 mediciones (50,0%)", texto)

    def test_junta_las_fallas_seguidas(self):
        texto = self.resumen(fila(0), fila(1, "falla"), fila(2, "falla"), fila(3),
                             fila(4, "falla", detalle="503"))
        self.assertIn("28/12 07:30 a 28/12 08:30 (2 seguidas), falla", texto)
        self.assertIn("28/12 10:30, falla: 503", texto)

    def test_dice_entre_que_horas_aparecio_un_boletin(self):
        texto = self.resumen(fila(0, boletin=7520), fila(1, "falla"), fila(2), fila(3))
        self.assertIn("7521: entre 28/12 06:30 y 28/12 08:30", texto)
        self.assertNotIn("7520: entre", texto)


class TareaTest(unittest.TestCase):
    def test_la_orden_mide_cada_hora_durante_30_dias_sin_ventana(self):
        orden = med.orden_activar(datetime(2026, 12, 24, 17, 45, 10))
        for parte in ("2026-12-24T18:30:00", "-Hours 1)", "-Days 30)", "pythonw.exe",
                      "-AllowStartIfOnBatteries", "MonitorBOCBA_MedirAPI"):
            self.assertIn(parte, orden)
        self.assertIn("T17:30:00", med.orden_activar(datetime(2026, 12, 24, 17, 5)))

    # La medicion no se puede confundir con la busqueda diaria ni pisarla.
    def test_no_toca_la_busqueda_diaria(self):
        self.assertNotIn("MonitorBOCBA_Diario", med.orden_activar(AHORA))


if __name__ == "__main__":
    unittest.main()
