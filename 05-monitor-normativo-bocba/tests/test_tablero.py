"""
Pruebas del tablero: corre app.py entero, sin navegador, sobre una copia en una
carpeta temporal con reportes inventados. No toca reportes_bocba/ ni internet.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import streamlit as st
from streamlit.testing.v1 import AppTest

PROYECTO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROYECTO))


def hallazgo(doc_id, cita):
    return {"doc_id": doc_id, "cita": cita, "descripcion": "Prueba", "url": "",
            "archivos": [], "keywords": {"contratacion": {
                "cuerpo": [{"pagina": 1, "ctx": "", "fuente": "Norma"}], "anexo": []}}}


class TableroTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "reportes_bocba").mkdir()
        shutil.copy(PROYECTO / "app.py", self.dir)
        st.cache_data.clear()
        # Ninguna prueba consulta ni cambia las tareas programadas de la PC.
        self.run_mock = mock.Mock(return_value=mock.Mock(
            returncode=1, stdout="", stderr=""))
        self.schtasks = "schtasks.exe"
        for p in (mock.patch.object(subprocess, "run", self.run_mock),
                  mock.patch.object(shutil, "which", lambda *a, **k: self.schtasks)):
            p.start()
            self.addCleanup(p.stop)

    def reporte(self, nombre, ejecucion, hallazgos=(), etiquetas=("auditoria",), **dia):
        (self.dir / "reportes_bocba" / f"reporte_{nombre}.json").write_text(
            json.dumps({"ejecucion": ejecucion, "etiquetas": list(etiquetas), "siglas": [],
                        "dias": [{"fecha": "06/07/2026", "nro_boletin": "7403",
                                  "hallazgos": list(hallazgos), **dia}]}),
            encoding="utf-8")

    def abrir(self, buscar=True, boletin=None):
        at = AppTest.from_file(str(self.dir / "app.py"), default_timeout=60).run()
        if boletin is not None:
            next(t for t in at.text_input if t.label == "N° de Boletín").input(boletin)
            at.run()
        elif buscar:
            next(b for b in at.button if b.label == "Buscar").click()
            at.run()
        self.assertEqual([e.value for e in at.exception], [])
        return at

    def normas(self, at):
        """Las normas que ofrece el desplegable de detalle."""
        return [o.split(" · ")[0] for s in at.selectbox if s.label == "Norma"
                for o in s.options]

    # --- sin Programador de tareas (Linux, una demo publicada) ----------
    def test_abre_sin_el_programador_de_tareas(self):
        self.schtasks = None
        self.run_mock.side_effect = FileNotFoundError("schtasks")
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        at = self.abrir()
        self.assertEqual(self.normas(at), ["Resolución 1"])
        self.assertTrue(any("solo está disponible en Windows" in i.value for i in at.info))
        self.assertNotIn("Activar automatización", [b.label for b in at.button])

    def test_en_windows_ofrece_automatizar(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        self.assertIn("Activar automatización", [b.label for b in self.abrir().button])

    def tarea(self, habilitada, proxima):
        """Simula la tarea diaria ya creada en Windows."""
        xml = ("<Task><Settings><Enabled>" + str(habilitada).lower()
               + "</Enabled></Settings></Task>")
        csv = f'"\\MonitorBOCBA_Diario","{proxima}","Estado en cualquier idioma"'
        self.run_mock.side_effect = lambda args, **_: mock.Mock(
            returncode=0, stdout=xml if "/XML" in args else csv, stderr="")
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        return self.abrir()

    def test_una_tarea_deshabilitada_no_figura_como_activada(self):
        at = self.tarea(False, "N/A")
        self.assertFalse(any("Activada" in x.value for x in at.success))
        self.assertTrue(any("deshabilitada" in w.value for w in at.warning))
        self.assertIn("Activar automatización", [b.label for b in at.button])

    def test_una_tarea_habilitada_figura_activada_con_su_horario(self):
        at = self.tarea(True, "19/12/2026 07:00:00")
        self.assertTrue(any("Activada" in x.value and "19/12/2026 07:00:00" in x.value
                            for x in at.success))
        self.assertFalse(any("deshabilitada" in w.value for w in at.warning))

    # --- una fecha en varios reportes ------------------------------------
    def test_gana_la_corrida_mas_nueva_y_no_el_primer_nombre(self):
        self.reporte("a", "2026-07-06T10:00:00",
                     [hallazgo(1, "Versión vieja"), hallazgo(2, "Ya no se detecta")])
        self.reporte("b", "2026-12-18T10:00:00", [hallazgo(1, "Versión nueva")])
        self.assertEqual(self.normas(self.abrir()), ["Versión nueva"])

    def test_el_orden_de_los_nombres_no_importa(self):
        self.reporte("a", "2026-12-18T10:00:00", [hallazgo(1, "Versión nueva")])
        self.reporte("b", "2026-07-06T10:00:00", [hallazgo(1, "Versión vieja")])
        self.assertEqual(self.normas(self.abrir()), ["Versión nueva"])

    def test_una_consulta_fallida_no_tapa_los_datos_buenos(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        self.reporte("b", "2026-12-18T10:00:00", error="API caida")
        at = self.abrir()
        self.assertEqual(self.normas(at), ["Resolución 1"])
        self.assertTrue(any("NO SE PUDO CONSULTAR" in w.value for w in at.warning))

    COMPLETA = [hallazgo(1, "R 1"), hallazgo(2, "R 2"), hallazgo(3, "R 3")]

    def fallidos(self, n):
        return {"docs_detectados": 9, "docs_fallidos": [
            {"doc_id": 90 + i, "cita": f"Fallida {i}"} for i in range(n)]}

    def test_una_corrida_peor_no_tapa_a_una_completa(self):
        for nombre, hallazgos, dia in (
                ("incompleta", self.COMPLETA[:1], self.fallidos(2)),
                ("sin boletin", [], {"sin_boletin": True})):
            # Los reportes viejos no registran fallos: tampoco se tapan.
            for control in ({"docs_fallidos": []}, {}):
                with self.subTest(nombre, control=control):
                    st.cache_data.clear()
                    self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA, **control)
                    self.reporte("b", "2026-12-18T10:00:00", hallazgos, **dia)
                    at = self.abrir()
                    self.assertEqual(self.normas(at), ["R 1", "R 2", "R 3"])
                    avisos = " ".join(w.value for w in at.warning)
                    self.assertIn("se muestra una anterior", avisos)
                    # Lo que fallo en la otra corrida no falta en lo que se ve.
                    self.assertNotIn("Fallida", avisos)

    def test_entre_incompletas_gana_la_que_leyo_mas(self):
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA, **self.fallidos(1))
        self.reporte("b", "2026-12-18T10:00:00", self.COMPLETA[:1], **self.fallidos(5))
        at = self.abrir()
        self.assertEqual(self.normas(at), ["R 1", "R 2", "R 3"])
        self.assertTrue(any("1 de 9 documentos" in w.value for w in at.warning))

    def test_una_corrida_completa_reemplaza_a_una_incompleta(self):
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA[:1], **self.fallidos(2))
        self.reporte("b", "2026-12-18T10:00:00", self.COMPLETA, docs_fallidos=[])
        at = self.abrir()
        self.assertEqual(self.normas(at), ["R 1", "R 2", "R 3"])
        self.assertEqual([w.value for w in at.warning], [])

    def test_los_terminos_salen_de_la_corrida_mas_nueva(self):
        import monitor_bocba_v2 as mon
        self.reporte("a", "2026-12-18T10:00:00", [hallazgo(1, "R 1")], ["nuevos"])
        self.reporte("b", "2026-07-06T10:00:00", [hallazgo(1, "R 1")], ["viejos"])
        with mock.patch.object(mon, "generar_pdf_gacetilla",
                               side_effect=lambda inf, ruta: ruta.write_bytes(b"x")) as g:
            self.abrir()
        self.assertEqual(g.call_args.args[0]["etiquetas"], ["nuevos"])

    # --- filtro por numero de boletin --------------------------------------
    def test_el_numero_de_boletin_se_busca_literal(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        for texto, esperado in (("(", []), ("7.03", []), ("740", ["Resolución 1"]),
                                ("7403", ["Resolución 1"])):
            with self.subTest(texto):
                self.assertEqual(self.normas(self.abrir(boletin=texto)), esperado)


if __name__ == "__main__":
    unittest.main()
