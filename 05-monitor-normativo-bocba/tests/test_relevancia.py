"""
Pruebas de la relevancia: la regla de cargos altos mira el cargo y no el
organismo, y el monitor y el tablero llegan al mismo nivel.

Los sumarios son de normas reales del Boletin Oficial; los nombres de las
personas se reemplazaron por N. N.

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

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor_bocba_v2 as m

SON_CARGO_ALTO = [
    ("Resolución 408/EATC/25",
     "Designa como Director General Técnico, Administrativo y Legal a N. N."),
    ("Decreto 156",
     "Acepta la renuncia como Director General de la Dirección General Eficiencia "
     "Administrativa presentada por N. N. y designa en su reemplazo a N. N."),
    ("Decreto 236",
     "Acepta la renuncia presentada por N. N. como titular de la Dirección General "
     "Desarrollo Sostenible y Economía Circular y designa en su lugar a N. N."),
]

# Nombran una Subsecretaria, Secretaria u organismo fuera de nivel, pero como
# lugar de trabajo. Antes pasaban todas a ALTA.
NO_SON_CARGO_ALTO = [
    ("Resolución 143/MJGC/26",
     "Acepta la renuncia presentada por N. N. como personal de Planta de Gabinete de la "
     "Subsecretaría Registro y Métodos Alternativos de Resolución de Conflictos"),
    ("Resolución 2598/MSGC/26",
     "Designa a la Lic. N. N., como Psicóloga de Planta Asistente, en la Subsecretaría "
     "de Atención Primaria, Ambulatoria y Comunitaria"),
    ("Resolución 2609/MSGC/26",
     "Designa a la Lic. N. N., como Terapista Ocupacional de Planta de Hospital "
     "Principal, para desempeñarse en la Subsecretaria de Atención Primaria"),
    ("Resolución 2635/MSGC/26",
     "Designa a la Lic. N. N., como Kinesióloga de Planta Asistente Adjunto, para "
     "desempeñarse en la Subsecretaria de Atención Primaria"),
    ("Resolución 2651/MSGC/26",
     "Designa a la Lic. N. N., como Psicóloga de Planta Asistente, en la Subsecretaría "
     "de Atención Primaria"),
    ("Resolución 2657/MSGC/26",
     "Designa al Dr. N. N., como Médico de Planta Asistente (Medicina General y/o "
     "Familiar), para desempeñarse en el ámbito, de la Subsecretaria de Atención Primaria"),
    ("Resolución 2537/MHFGC/26",
     "Designa a la agente N. N. como Subgerenta Operativa de la Subgerencia Operativa "
     "Soporte de Auditoría I de la Unidad de Auditoría Interna de la Secretaría Legal "
     "y Técnica"),
    ("Resolución 102/ASINF/26",
     "Acepta la renuncia presentada por el Sr. N. N., al cargo de Subgerente Operativo de "
     "Integraciones dependiente de la Dirección General de Integración de Sistemas del "
     "Organismo Fuera de Nivel Agencia de Sistemas de Información"),
    ("Resolución 103/ASINF/26",
     "Acepta la renuncia presentada por el Sr. N. N., al cargo de Gerente Operativo de la "
     "Gerencia Operativa Mantenimiento de la Dirección General de Integración de Sistemas "
     "del Organismo Fuera de Nivel Agencia de Sistemas de Información"),
    ("Resolución 2534/MHFGC/26",
     "Designa a la agente N. N., como Subgerente Operativa de la Subgerencia Operativa "
     "Odontológica de la Unidad Red de Odontología de la Subsecretaría de Atención Primaria"),
    ("Resolución 2482/MSGC/26",
     "Designa en la Planta Permanente a la Sra. N. N., como Licenciada en Enfermería, para "
     "desempeñarse en el dispositivo dependiente de la Subsecretaria Atención Hospitalaria"),
    ("Resolución 2781/MHFGC/26",
     "Acepta la renuncia presentada por el agente N. N. como Gerente Operativo, con "
     "carácter titular, de la Gerencia Operativa Desarrollo y Configuración de Sistemas, "
     "de la Subsecretaría de Gestión de Recursos Humanos"),
    ("Resolución 2856/MHFGC/26",
     "Acepta la renuncia presentada por la señora N. N. como personal de Planta de Gabinete "
     "de la Subsecretaría de Finanzas"),
    # "titular" es el caracter del cargo medico, no quien dirige el organismo
    ("Resolución 2459/MSGC/26",
     "Acepta la renuncia presentada por la Dra. N. N., como Profesional de Guardia Médica "
     "Asistente, en carácter titular, de la Dirección General Sistema de Atención Médica "
     "de Emergencia"),
]

# Una materia de rutina, sin agravantes: si da ALTA es solo por el cargo.
RUTINA = {"Designacion de personal": {
    "cuerpo": [{"pagina": 9, "ctx": "", "fuente": ""}], "anexo": []}}


class CargosTest(unittest.TestCase):
    def test_un_cargo_alto_es_siempre_alta(self):
        for cita, sumario in SON_CARGO_ALTO:
            with self.subTest(cita):
                self.assertEqual(
                    m.clasificar_relevancia(RUTINA, sumario, cita)[0], "ALTA")

    def test_trabajar_en_un_organismo_no_es_un_cargo_alto(self):
        for cita, sumario in NO_SON_CARGO_ALTO:
            with self.subTest(cita):
                self.assertEqual(
                    m.clasificar_relevancia(RUTINA, sumario, cita)[0], "BAJA")


class MonitorYTableroTest(unittest.TestCase):
    """El tablero recalcula con el reporte guardado: tiene que dar igual."""

    def procesar(self, cita, sumario, texto):
        with fitz.open() as doc:
            for pagina in texto:
                doc.new_page().insert_text((72, 72), pagina)
            contenido = doc.tobytes()
        crudo = {"boletin": {"numero": 1, "fecha_publicacion": "06/07/2026"},
                 "normas": [{"id_norma": 900001, "nombre": cita, "sumario": sumario,
                             "url_norma": "https://x/1", "anexos": []}]}
        respuesta = mock.Mock(content=contenido)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.multiple(
                    m, CARPETA=Path(tmp), CACHE_PDF=Path(tmp),
                    NORMATIVAS=Path(tmp), GUARDAR_NORMATIVAS=False,
                    _http_get=lambda *a, **k: respuesta,
                    api_get=lambda *a: crudo), \
                contextlib.redirect_stdout(io.StringIO()):
            dia = m.procesar_dia(None, "06-07-2026",
                                 [("mesa de entradas", "mesa de entradas", False)])
        return dia["hallazgos"][0]

    def comparar(self, hallazgo):
        self.assertEqual(
            m.clasificar_relevancia(hallazgo["keywords"], hallazgo["descripcion"],
                                    hallazgo["cita"]),
            (hallazgo["relevancia"], hallazgo["score"]))

    def test_el_monitor_aplica_las_reglas_por_tipo_de_norma(self):
        for cita, sumario in (("Ley N° 1", "Prueba"),
                              ("Decreto N° 1", SON_CARGO_ALTO[0][1])):
            with self.subTest(cita):
                h = self.procesar(cita, sumario, ["mesa de entradas"])
                self.assertEqual(h["relevancia"], "ALTA")
                self.comparar(h)

    def test_con_muchas_menciones_tambien_coinciden(self):
        h = self.procesar("Disposición N° 1", "Prueba", ["mesa de entradas"] * 8)
        self.assertEqual(len(h["keywords"]["mesa de entradas"]["cuerpo"]),
                         m.MAX_MENCIONES)
        self.assertEqual(h["score"], 5)   # cuerpo 2 + cinco menciones 2 + pagina 1
        self.comparar(h)


if __name__ == "__main__":
    unittest.main()
