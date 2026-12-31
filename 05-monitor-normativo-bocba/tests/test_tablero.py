"""
Pruebas del tablero: corre app.py entero, sin navegador, sobre una copia en una
carpeta temporal con reportes inventados. No toca reportes_bocba/ ni internet.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import contextlib
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import pymupdf
import streamlit as st
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

PROYECTO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROYECTO))
import buscar_bocba
import monitor_bocba_v2 as mon
import robot


def hallazgo(doc_id, cita):
    return {"doc_id": doc_id, "cita": cita, "descripcion": "Prueba", "url": "",
            "archivos": [], "keywords": {"contratacion": {
                "cuerpo": [{"pagina": 1, "ctx": "", "fuente": "Norma"}], "anexo": []}}}


class TableroTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.reportes = self.dir / "reportes_bocba"
        self.reportes.mkdir()
        shutil.copy(PROYECTO / "app.py", self.dir)
        st.cache_data.clear()
        # Ninguna prueba consulta ni cambia las tareas programadas de la PC.
        self.run_mock = mock.Mock(return_value=mock.Mock(
            returncode=1, stdout="", stderr=""))
        self.schtasks = "schtasks.exe"
        for p in (mock.patch.object(subprocess, "run", self.run_mock),
                  mock.patch.object(shutil, "which", lambda *a, **k: self.schtasks),
                  # Sin crear el cache: es el estado de una instalacion nueva.
                  mock.patch.multiple(mon, CARPETA=self.reportes,
                                      CACHE_PDF=self.reportes / "cache_pdf",
                                      NORMATIVAS=self.reportes / "normativas",
                                      NIVELES_A_GUARDAR=())):
            p.start()
            self.addCleanup(p.stop)

    def reporte(self, nombre, ejecucion, hallazgos=(), etiquetas=("auditoria",), **dia):
        """Como los reportes viejos: docs_analizados es todo lo que listo la API."""
        (self.reportes / f"reporte_{nombre}.json").write_text(
            json.dumps({"ejecucion": ejecucion, "etiquetas": list(etiquetas), "siglas": [],
                        "dias": [{"fecha": "06/07/2026", "nro_boletin": "7403",
                                  "docs_analizados": 9,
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

    def tocar(self, at, etiqueta):
        next(b for b in at.button if b.label == etiqueta).click()
        with contextlib.redirect_stdout(io.StringIO()):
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

    def tarea(self, habilitada, proxima, ultima="18/12/2026 07:00:00", resultado="0"):
        """Simula la tarea diaria ya creada en Windows. `resultado` es el codigo con
        que termino la ultima corrida, como lo muestra schtasks."""
        xml = ("<Task><Settings><Enabled>" + str(habilitada).lower()
               + "</Enabled></Settings></Task>")
        csv = (f'"PC","\\MonitorBOCBA_Diario","{proxima}","Estado en cualquier idioma",'
               f'"Solo interactivo","{ultima}","{resultado}","PC\\ana",""C:\\a.bat" "')
        self.run_mock.side_effect = lambda args, **_: mock.Mock(
            returncode=0, stdout=xml if "/XML" in args else csv, stderr="")
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        return self.abrir()

    def test_una_tarea_deshabilitada_no_figura_como_activada(self):
        at = self.tarea(False, "N/A")
        self.assertFalse(any("Activada" in x.value for x in at.success))
        self.assertTrue(any("deshabilitada" in w.value for w in at.warning))
        # Fuera del panel, que arranca cerrado: adentro no se veia.
        self.assertFalse([w for s in self.solapas(at) for w in s.warning])
        self.assertIn("Activar automatización", [b.label for b in at.button])

    def test_una_tarea_habilitada_figura_activada_con_su_horario(self):
        at = self.tarea(True, "19/12/2026 07:00:00")
        self.assertTrue(any("Activada" in x.value and "19/12/2026 07:00:00" in x.value
                            for x in at.success))
        self.assertTrue(any("terminó bien" in c.value and "18/12/2026 07:00:00" in c.value
                            for c in at.caption))
        self.assertFalse(any("deshabilitada" in w.value for w in at.warning))

    # "Activada" no quiere decir que funcione: la tarea puede existir y fallar todos
    # los dias. El codigo negativo es de Windows: no llego a iniciarla.
    def test_si_la_ultima_corrida_fallo_no_muestra_todo_en_orden(self):
        for codigo in ("1", "9009", "-2147020576"):
            with self.subTest(codigo):
                at = self.tarea(True, "19/12/2026 07:00:00", resultado=codigo)
                self.assertFalse(any("Activada" in x.value for x in at.success))
                self.assertTrue(any("no terminó bien" in e.value
                                    and "18/12/2026 07:00:00" in e.value
                                    and "log_automatizacion.txt" in e.value
                                    for e in at.error))
                # A la vista: no adentro de un panel, que arranca cerrado.
                self.assertFalse([e for p in self.solapas(at) for e in p.error])
                self.assertTrue([w for p in self.solapas(at) for w in p.warning
                                 if "falló" in w.value])
                self.assertIn("Desactivar automatización", [b.label for b in at.button])

    def test_una_tarea_recien_activada_o_en_curso_no_es_una_falla(self):
        for codigo, texto in (("267011", "Todavía no corrió"), ("267009", "corriendo"),
                              ("267045", "por empezar"), ("267008", "Lista")):
            with self.subTest(codigo):
                at = self.tarea(True, "19/12/2026 07:00:00", "30/11/1999 0:00:00", codigo)
                self.assertTrue(any("Activada" in x.value for x in at.success))
                self.assertTrue(any(texto in c.value for c in at.caption))
                self.assertFalse(any("1999" in x.value for x in [*at.caption, *at.error]))

    # El registro lo escribe el monitor: si Windows no llego a iniciarlo, no dice nada.
    def test_si_windows_no_la_pudo_iniciar_muestra_el_codigo(self):
        for codigo, se_ve in (("-2147020576", True), ("1", False)):
            with self.subTest(codigo):
                at = self.tarea(True, "19/12/2026 07:00:00", resultado=codigo)
                self.assertEqual(any(codigo in e.value and "iniciarla" in e.value
                                     for e in at.error), se_ve)

    def test_si_windows_no_contesta_no_dice_que_esta_activada(self):
        self.run_mock.side_effect = lambda args, **_: mock.Mock(
            returncode=0 if "/XML" in args else 1, stderr="",
            stdout="<Enabled>true</Enabled>" if "/XML" in args else "")
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        at = self.abrir()
        self.assertFalse(any("Activada" in x.value for x in at.success))
        self.assertTrue(any("no se pudo consultar" in w.value for w in at.warning))
        # Fuera del panel, que arranca cerrado: adentro no se veia.
        self.assertFalse(any("no se pudo consultar" in w.value
                             for s in self.solapas(at) for w in s.warning))
        self.assertIn("Desactivar automatización", [b.label for b in at.button])

    def test_si_windows_no_informa_el_resultado_lo_dice(self):
        at = self.tarea(True, "19/12/2026 07:00:00", resultado="")
        self.assertFalse(any("Activada" in x.value for x in at.success))
        self.assertFalse(any("terminó bien" in c.value for c in at.caption))
        panel = [w.value for s in self.solapas(at) for w in s.warning]
        self.assertTrue(any("no se pudo saber" in w for w in panel))
        # Tambien a la vista: el panel arranca cerrado.
        self.assertTrue(any("no informa cómo terminó" in w.value and w.value not in panel
                            for w in at.warning))
        self.assertIn("Desactivar automatización", [b.label for b in at.button])

    # --- reportes sin ninguna norma ----------------------------------------
    def test_si_la_consulta_fallo_lo_dice_en_vez_de_negar_el_reporte(self):
        self.reporte("a", "2026-07-06T10:00:00", error="API caida")
        avisos = " ".join(w.value for w in self.abrir(buscar=False).warning)
        self.assertIn("NO SE PUDO CONSULTAR", avisos)
        self.assertNotIn("Todavía no hay boletines", avisos)

    def test_un_boletin_leido_sin_normas_no_es_falta_de_reportes(self):
        self.reporte("a", "2026-07-06T10:00:00", docs_detectados=9, docs_fallidos=[])
        at = self.abrir(buscar=False)
        self.assertEqual([w.value for w in at.warning], [])
        self.assertTrue(any("no tienen normas detectadas" in i.value for i in at.info))

    def test_en_una_instalacion_nueva_se_trae_el_ultimo_boletin_con_un_boton(self):
        at = self.abrir(buscar=False)
        self.assertTrue(any("Todavía no hay boletines" in i.value for i in at.info))
        with self.simular_boletin():
            self.tocar(at, "Traer el último boletín")
        # Se ven los resultados, sin tener que tocar nada mas.
        self.assertEqual(sorted(self.normas(at)), ["R 900001", "R 900002"])

    def test_si_falla_traer_el_ultimo_lo_dice(self):
        at = self.abrir(buscar=False)
        with mock.patch.object(mon, "api_get", side_effect=IOError("API caida")):
            self.tocar(at, "Traer el último boletín")
        self.assertIn("No significa que no haya novedades",
                      " ".join(m.value for m in at.markdown))

    def test_sin_normas_igual_se_puede_traer_un_boletin(self):
        with self.simular_boletin():
            self.tocar(self.abrir(boletin="7500"), "Buscar en el BOCBA")
        self.assertEqual(len(self.guardado()["dias"][0]["hallazgos"]), 2)

    def test_una_fecha_ilegible_no_rompe_el_tablero(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")], fecha="--help")
        self.abrir(buscar=False)

    # --- archivos guardados que no se pueden leer ------------------------
    def danar(self, nombre, contenido='{"ejecucion": "2026-07-0'):
        """Sin contenido, como queda un archivo si la escritura se corta a la mitad."""
        (self.reportes / nombre).write_text(contenido, encoding="utf-8")

    def test_un_reporte_danado_se_avisa_en_el_tablero_y_en_el_pdf(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        self.danar("reporte_07-07-2026.json")
        at = self.abrir()
        self.assertEqual(self.normas(at), ["Resolución 1"])
        self.assertIn("NO SE PUDO LEER 1 archivo guardado (reporte_07-07-2026.json)",
                      " ".join(w.value for w in at.warning))
        self.assertIn("reporte_07-07-2026.json",
                      " ".join(mon.avisos_cobertura(self.informe_del_pdf())))

    def test_un_reporte_sin_la_forma_esperada_tambien_esta_danado(self):
        # Son JSON validos: se pueden leer, pero no son un reporte.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        for contenido in ("null", "[]", "{}", '{"dias": null}', '{"dias": []}',
                          '{"dias": [null]}', '{"dias": [{}]}',
                          '{"dias": [{"fecha": "07/07/2026", "hallazgos": null}]}',
                          '{"dias": [{"fecha": "07/07/2026", "hallazgos": [null]}]}'):
            with self.subTest(contenido):
                self.danar("reporte_07-07-2026.json", contenido)
                self.assertEqual([d for d in mon.dias_vigentes(
                    mon.leer_reportes(self.reportes))], ["06/07/2026"])
                self.assertIn("reporte_07-07-2026.json",
                              " ".join(mon.avisos_ilegibles(self.reportes)))
        at = self.abrir()       # con el ultimo todavia en la carpeta
        self.assertEqual(self.normas(at), ["Resolución 1"])

    def test_un_reporte_con_un_campo_danado_no_tapa_al_bueno_y_se_repara(self):
        # Misma fecha y mas nuevo que el bueno: si se aceptara, lo reemplazaria.
        dia = {"fecha": "06/07/2026", "docs_detectados": 9, "hallazgos": []}
        sin_hallazgos = {k: v for k, v in dia.items() if k != "hallazgos"}
        nueva = "2026-07-07T10:00:00"
        for ejecucion, malo in ((nueva, sin_hallazgos), (123, dia),
                                (nueva, {**dia, "docs_detectados": None}),
                                (nueva, {**dia, "docs_fallidos": [None]})):
            with self.subTest(ejecucion=ejecucion, malo=malo):
                self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
                self.danar("reporte_06-07-2026.json",
                           json.dumps({"ejecucion": ejecucion, "dias": [malo]}))
                vigente = mon.dias_vigentes(mon.leer_reportes(self.reportes))["06/07/2026"]
                self.assertEqual(len(vigente["hallazgos"]), 1)
                self.assertIn("reporte_06-07-2026.json",
                              " ".join(mon.avisos_ilegibles(self.reportes)))
                mon.guardar_reporte(mon.armar_informe([dia]), "06-07-2026")
                self.assertEqual(mon.avisos_ilegibles(self.reportes), [])

    def test_una_respuesta_vacia_de_la_api_no_esta_danada(self):
        # El indice de secciones puede venir vacio, y el monitor lo guarda igual.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        self.danar("raw_secciones_06-07-2026.json", "[]")
        self.assertEqual(mon.avisos_ilegibles(self.reportes), [])

    def test_si_el_unico_reporte_esta_danado_dice_eso_y_no_otra_cosa(self):
        self.danar("reporte_07-07-2026.json")
        at = self.abrir(buscar=False)
        avisos = " ".join(w.value for w in at.warning)
        self.assertIn("reporte_07-07-2026.json", avisos)
        self.assertNotIn("no tienen una fecha válida", avisos)
        self.assertFalse(any("Todavía no hay boletines" in i.value for i in at.info))

    def test_una_respuesta_guardada_danada_tambien_se_avisa(self):
        # De ahi salen el numero de boletin y los anexos de los reportes viejos.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        for nombre in ("raw_boletin_06-07-2026.json", "raw_secciones_06-07-2026.json"):
            self.danar(nombre)
        avisos = " ".join(w.value for w in self.abrir().warning)
        self.assertIn("raw_boletin_06-07-2026.json", avisos)
        self.assertIn("raw_secciones_06-07-2026.json", avisos)

    def test_volver_a_traer_el_boletin_repara_el_reporte_danado(self):
        self.danar("reporte_10-12-2026.json")
        with self.simular_boletin():
            at = self.tocar(self.abrir(boletin="7500"), "Buscar en el BOCBA")
        self.assertEqual(len(self.guardado()["dias"][0]["hallazgos"]), 2)
        self.assertNotIn("reporte_10-12-2026.json", " ".join(w.value for w in at.warning))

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

    def test_una_consulta_fallida_no_oculta_lo_que_falta_leer(self):
        # Se muestra la corrida anterior, y a esa le faltan 2 documentos.
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA, **self.fallidos(2))
        self.reporte("b", "2026-12-18T10:00:00", error="API caida")
        avisos = " ".join(w.value for w in self.abrir().warning)
        self.assertIn("NO SE PUDO CONSULTAR", avisos)
        self.assertIn("2 de 9 documentos", avisos)

    def test_al_buscar_un_boletin_no_avisa_lo_de_otros_dias(self):
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA, **self.fallidos(2))
        self.reporte("b", "2026-07-07T10:00:00", [hallazgo(7, "R 7")],
                     fecha="07/07/2026", nro_boletin="7404", docs_detectados=8,
                     docs_fallidos=[{"doc_id": 95, "cita": "Otra"}])
        self.reporte("c", "2026-07-08T10:00:00", fecha="08/07/2026",
                     nro_boletin="", error="API caida")
        def avisos(**kw):
            return " ".join(w.value for w in self.abrir(**kw).warning)
        uno = avisos(boletin="7403")
        self.assertIn("2 de 9 documentos", uno)
        self.assertNotIn("1 de 8 documentos", uno)
        self.assertNotIn("NO SE PUDO CONSULTAR", uno)
        # Sin filtros se ve todo, y entonces se avisa todo.
        todos = avisos()
        for esperado in ("2 de 9 documentos", "1 de 8 documentos", "NO SE PUDO CONSULTAR"):
            self.assertIn(esperado, todos)

    COMPLETA = [hallazgo(1, "R 1"), hallazgo(2, "R 2"), hallazgo(3, "R 3")]

    def fallidos(self, n):
        return {"docs_detectados": 9, "docs_fallidos": [
            {"doc_id": 90 + i, "cita": f"Fallida {i}"} for i in range(n)]}

    def test_una_corrida_peor_no_tapa_a_una_completa(self):
        for nombre, hallazgos, dia in (
                ("incompleta", self.COMPLETA[:1], self.fallidos(2)),
                # La API listo menos documentos, y esos se leyeron todos.
                ("recortada", self.COMPLETA[:1],
                 {"docs_detectados": 4, "docs_analizados": 4, "docs_fallidos": []}),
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

    def test_una_recortada_no_tapa_a_una_con_un_solo_fallo(self):
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA, **self.fallidos(1))
        self.reporte("b", "2026-12-18T10:00:00", self.COMPLETA[:1],
                     docs_detectados=4, docs_fallidos=[])
        self.assertEqual(self.normas(self.abrir()), ["R 1", "R 2", "R 3"])

    def test_los_documentos_sin_texto_no_restan(self):
        # Los reportes viejos no los informan: si restaran, una corrida nueva
        # igual de buena perderia solo por decirlo.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Versión vieja")])
        self.reporte("b", "2026-12-18T10:00:00", [hallazgo(1, "Versión nueva")],
                     docs_detectados=9, docs_analizados=6, docs_sin_texto=3, docs_fallidos=[])
        self.assertEqual(self.normas(self.abrir()), ["Versión nueva"])

    def test_una_corrida_completa_reemplaza_a_una_incompleta(self):
        self.reporte("a", "2026-07-06T10:00:00", self.COMPLETA[:1], **self.fallidos(2))
        self.reporte("b", "2026-12-18T10:00:00", self.COMPLETA, docs_fallidos=[])
        at = self.abrir()
        self.assertEqual(self.normas(at), ["R 1", "R 2", "R 3"])
        self.assertEqual([w.value for w in at.warning], [])

    def informe_del_pdf(self):
        """Lo que recibe la gacetilla al descargarla. Antes de eso no se arma nada:
        con un mes de boletines, los dos PDF tardan mas de 10 segundos."""
        botones = {}
        with mock.patch.object(DeltaGenerator, "download_button",
                               lambda _, etiqueta, **kw: botones.update({etiqueta: kw["data"]})), \
                mock.patch.object(mon, "generar_pdf_gacetilla_reducida") as reducida, \
                mock.patch.object(mon, "generar_pdf_gacetilla",
                                  side_effect=lambda inf, ruta: ruta.write_bytes(b"x")) as g:
            self.abrir()
            g.assert_not_called()
            reducida.assert_not_called()
            self.assertEqual(botones["Gacetilla completa"](), b"x")
        return g.call_args.args[0]

    def test_los_terminos_salen_de_la_corrida_mas_nueva(self):
        self.reporte("a", "2026-12-18T10:00:00", [hallazgo(1, "R 1")], ["nuevos"])
        self.reporte("b", "2026-07-06T10:00:00", [hallazgo(1, "R 1")], ["viejos"])
        self.assertEqual(self.informe_del_pdf()["etiquetas"], ["nuevos"])

    def test_las_fechas_del_pdf_van_en_orden(self):
        # La Ley (ALTA) encabeza la tabla, pero no tiene que encabezar el periodo.
        for nombre, fecha, cita in (("a", "03/07/2026", "Ley 1"), ("b", "01/07/2026", "R 1"),
                                    ("c", "30/06/2026", "R 2"), ("d", "06/07/2026", "R 3")):
            self.reporte(nombre, "2026-07-06T10:00:00", [hallazgo(1, cita)], fecha=fecha)
        self.assertEqual([d["fecha"] for d in self.informe_del_pdf()["dias"]],
                         ["30/06/2026", "01/07/2026", "03/07/2026", "06/07/2026"])

    # --- traer un boletin por numero ----------------------------------------
    def simular_boletin(self, falla=()):
        """La API devuelve el N° 7500, con dos normas."""
        with pymupdf.open() as doc:
            doc.new_page().insert_text(
                (72, 72), ["se aprueba el plan de ciberseguridad del organismo"] * 3)
            contenido = doc.tobytes()
        crudo = {"boletin": {"numero": 7500, "fecha_publicacion": "10/12/2026"},
                 "normas": [{"id_norma": i, "nombre": f"R {i}", "sumario": "Prueba",
                             "url_norma": f"https://x/{i}", "anexos": []}
                            for i in (900001, 900002)]}

        def http(_session, url, **_):
            if any(url.endswith(str(i)) for i in falla):
                raise IOError("timeout")
            return mock.Mock(content=contenido)
        return mock.patch.multiple(
            mon, resolver_fecha_boletin=lambda *a, **k: date(2026, 12, 10),
            api_get=lambda *a: crudo, _http_get=http)

    def guardado(self):
        ruta = self.reportes / "reporte_10-12-2026.json"
        return json.loads(ruta.read_text(encoding="utf-8"))

    def traer_desde_el_tablero(self):
        self.tocar(self.abrir(boletin="7500"), "Buscar")

    def traer_desde_la_consola(self):
        with mock.patch.object(sys, "argv", ["buscar_bocba", "7500"]), \
                mock.patch.object(os, "startfile", create=True), \
                contextlib.redirect_stdout(io.StringIO()):
            buscar_bocba.main()

    def test_traer_un_boletin_en_una_instalacion_nueva(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        for traer in (self.traer_desde_el_tablero, self.traer_desde_la_consola):
            with self.subTest(traer.__name__), self.simular_boletin():
                traer()
                self.assertEqual(len(self.guardado()["dias"][0]["hallazgos"]), 2)
                self.assertEqual(self.guardado()["sinonimos"], mon.SINONIMOS)
                (self.reportes / "reporte_10-12-2026.json").unlink()
                shutil.rmtree(self.reportes / "cache_pdf")

    def test_traer_un_boletin_a_medias_no_pisa_el_completo(self):
        completa = [hallazgo(1, "R 1"), hallazgo(2, "R 2"), hallazgo(3, "R 3")]
        casos = (("falla una descarga", 2, [900002]),
                 ("la API lista una norma menos", 3, []))
        for traer, (caso, listados, falla) in itertools.product(
                (self.traer_desde_la_consola, self.traer_desde_el_tablero), casos):
            with self.subTest(traer.__name__, caso=caso):
                st.cache_data.clear()
                shutil.rmtree(self.reportes)
                self.reportes.mkdir()
                # En el reporte viejo el N° figura vacio: por eso se lo pide.
                self.reporte("10-12-2026", "2026-12-10T10:00:00", completa,
                             fecha="10/12/2026", nro_boletin="", docs_analizados=listados)
                with self.simular_boletin(falla=falla):
                    traer()
                self.assertEqual(len(self.guardado()["dias"][0]["hallazgos"]), 3)

    def test_no_anuncia_un_boletin_que_no_leyo(self):
        # La primera consulta encuentra el 7500; la segunda trae otra cosa.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        for caso, numero, fecha in (("otra fecha", 7501, "11/12/2026"),
                                    ("otro numero, misma fecha", 7499, "10/12/2026")):
            otro = {"boletin": {"numero": numero, "fecha_publicacion": fecha},
                    "normas": [{"id_norma": 900001, "nombre": "R 900001", "sumario": "Prueba",
                                "url_norma": "https://x/900001", "anexos": []}]}
            with self.subTest(caso), self.simular_boletin(), \
                    mock.patch.object(mon, "api_get", lambda *a: otro):
                at = self.abrir(boletin="7500")
                self.tocar(at, "Buscar")
                textos = " ".join(m.value for m in at.markdown)
                self.assertNotIn("¡Lo encontré!", textos)
                self.assertIn("No se pudo consultar el Boletín N° 7500", textos)
                self.assertFalse((self.reportes / "reporte_10-12-2026.json").exists())

    def test_con_dos_boletines_el_total_es_del_dia(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        with self.simular_boletin():
            crudo = mon.api_get()
        dia = {numero: {"boletin": {"numero": numero, "numero2": otro,
                                    "fecha_publicacion": "10/12/2026"}, "normas": [norma]}
               for numero, otro, norma in zip((7499, 7500), (7500, 7499), crudo["normas"])}
        with self.simular_boletin(), mock.patch.object(
                mon, "api_get", lambda _s, path: dia[7500 if "/7500/" in path else 7499]):
            at = self.abrir(boletin="7500")
            self.tocar(at, "Buscar")
        self.assertIn("Boletines N° 7499 y 7500 (mismo día): 2 normas detectadas",
                      " ".join(m.value for m in at.markdown))

    def test_una_ley_que_no_se_pudo_descargar_aparece_como_alta_e_incompleta(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        with self.simular_boletin(falla=[900001]):
            ley = mon.api_get()
            ley["normas"] = [{**ley["normas"][0], "nombre": "Ley N° 7001"}]
            with mock.patch.object(mon, "api_get", lambda *a: ley):
                at = self.abrir(boletin="7500")
                self.tocar(at, "Buscar")
        [norma] = self.guardado()["dias"][0]["hallazgos"]
        self.assertEqual((norma["cita"], norma["relevancia"], norma["incompleto"]),
                         ("Ley N° 7001", "ALTA", ["Norma"]))
        textos = " ".join(m.value for m in at.markdown)
        self.assertNotIn("¡Lo encontré!", textos)
        self.assertIn("lectura incompleta", textos)

    def test_el_boletin_se_descarga_recien_al_tocar_buscar(self):
        # Escribir el numero y salir del campo no alcanza: tarda minutos.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        with self.simular_boletin():
            at = self.abrir(boletin="7500")
            self.assertFalse((self.reportes / "reporte_10-12-2026.json").exists())
            self.assertIn("Tocá <b>Buscar</b>", " ".join(m.value for m in at.markdown))
            self.tocar(at, "Buscar")
        self.assertEqual(sorted(self.normas(at)), ["R 900001", "R 900002"])

    def test_no_vuelve_a_bajar_un_boletin_ya_procesado(self):
        # Sin filas en la tabla, pero por el filtro o porque no tuvo normas.
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        self.reporte("b", "2026-07-06T10:00:00", fecha="03/07/2026", nro_boletin="7402")
        for numero in ("7403", "7402"):
            with self.subTest(numero), mock.patch.object(mon, "resolver_fecha_boletin") as api:
                at = self.abrir(boletin=numero)
                next(p for p in at.button_group if p.label == "Relevancia").set_value(["ALTA"])
                self.tocar(at.run(), "Buscar")
                self.assertEqual(self.normas(at), [])
                api.assert_not_called()
                self.assertIn("ya está en tu biblioteca",
                              " ".join(m.value for m in at.markdown))

    def test_un_dia_con_dos_boletines_se_encuentra_por_los_dos_numeros(self):
        normas = [{**hallazgo(1, "R 1"), "boletin": "7400"},
                  {**hallazgo(2, "R 2"), "boletin": "7400 y 7401"},
                  {**hallazgo(3, "R 3"), "boletin": "7401"}]
        self.reporte("a", "2026-07-06T10:00:00", normas, nro_boletin="7400 y 7401")
        self.assertEqual(self.normas(self.abrir(boletin="7400")), ["R 1", "R 2"])
        self.assertEqual(self.normas(self.abrir(boletin="7401")), ["R 2", "R 3"])

    # --- edicion reducida elegida a mano -----------------------------------
    def reducida(self, at):
        """Texto del PDF que bajaria el boton, con la seleccion actual."""
        with mock.patch.object(st, "download_button"), \
                mock.patch("streamlit.delta_generator.DeltaGenerator.download_button",
                           autospec=True) as boton:
            at.run()
        datos = next(c.kwargs["data"] for c in boton.call_args_list
                     if c.args[1] == "Edición reducida")()
        with pymupdf.open(stream=datos, filetype="pdf") as doc:
            return " ".join("".join(p.get_text() for p in doc).split())

    def test_se_puede_quitar_y_agregar_normas_a_la_edicion_reducida(self):
        self.reporte("a", "2026-07-06T10:00:00", [
            hallazgo(1, "Ley N° 7001"), hallazgo(2, "Ley N° 7002"),
            hallazgo(3, "Resolución N° 3/X/26")])
        at = self.abrir()
        selector = next(s for s in at.multiselect
                        if s.label == "Normas de la edición reducida")
        self.assertEqual(len(selector.value), 2)   # arranca con las ALTA
        texto = self.reducida(at)
        self.assertIn("Ley N° 7001", texto)
        self.assertNotIn("Resolución N° 3/X/26", texto)
        self.assertNotIn("ajustada a mano", texto)

        selector = next(s for s in at.multiselect
                        if s.label == "Normas de la edición reducida")
        selector.set_value([1, 2])   # filas del reporte: fuera la 7001, entra la 3
        texto = self.reducida(at.run())
        self.assertNotIn("Ley N° 7001", texto)
        self.assertIn("Ley N° 7002", texto)
        self.assertIn("Resolución N° 3/X/26", texto)
        self.assertIn("1 quitadas y 1 agregadas", texto)

    def test_sin_filtros_la_reducida_no_habla_de_filtros(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(3, "Resolución N° 3/X/26")])
        texto = self.reducida(self.abrir())
        self.assertNotIn("filtros", texto)
        self.assertIn("Sin normas de relevancia alta en el período analizado", texto)

    def test_los_pdf_dicen_cuantas_normas_oculta_un_filtro(self):
        self.reporte("a", "2026-07-06T10:00:00", [
            hallazgo(1, "Ley N° 7001"), hallazgo(2, "Ley N° 7002"),
            hallazgo(3, "Resolución N° 3/X/26")])
        self.reporte("b", "2026-07-06T10:00:00", [hallazgo(4, "Ley N° 7003")],
                     fecha="07/07/2026", nro_boletin="7404")
        def pdf_con(etiqueta, valor):
            at = self.abrir(boletin="7403")
            campo = next(p for p in at.button_group if p.label == etiqueta)
            campo.set_value(valor)
            at.run()
            return self.reducida(at)
        # Elegir un boletin no es esconder normas: la Ley 7003 es de otro.
        self.assertNotIn("Armada con filtros", self.reducida(self.abrir(boletin="7403")))
        self.assertIn("quedaron afuera 2 normas detectadas en las fechas o el boletín "
                      "elegidos, 2 de relevancia ALTA", pdf_con("Relevancia", ["BAJA"]))
        self.assertIn("quedó afuera 1 norma detectada en las fechas o el boletín "
                      "elegidos, ninguna de relevancia ALTA", pdf_con("Relevancia", ["ALTA"]))

    # --- panel de filtros ---------------------------------------------------
    def solapas(self, at):
        return at.sidebar.expander

    def abiertas(self, at):
        return [n for n in ("Automatizar", "Cuándo", "Qué", "Cómo")
                if at.session_state[f"solapa_{n}_{at.session_state['filtros_gen']}"]]

    def test_una_sola_solapa_abierta_a_la_vez(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        at = self.abrir()
        self.assertEqual(self.abiertas(at), ["Cuándo"])
        for nombre in ("Qué", "Automatizar", "Cómo"):
            # AppTest no sabe abrir solapas: se le manda lo mismo que el navegador.
            estados = at._tree.get_widget_states()
            estados.widgets.add(
                id=next(s.proto.id for s in self.solapas(at) if s.label == nombre),
                bool_value=True)
            at._run(estados)
            self.assertEqual([e.value for e in at.exception], [])
            self.assertEqual(self.abiertas(at), [nombre])
        self.assertEqual(self.abiertas(self.tocar(at, "Reiniciar búsqueda")), ["Cuándo"])

    def test_buscar_actualizar_y_reiniciar_estan_fuera_de_las_solapas(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        at = self.abrir()
        dentro = {b.label for s in self.solapas(at) for b in s.button}
        self.assertEqual({b.label for b in at.sidebar.button} - dentro,
                         {"Buscar", "Actualizar datos", "Reiniciar búsqueda"})

    # --- el robot del buscador ----------------------------------------------
    def traer_con_robot(self, **simulado):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "R 1")])
        with self.simular_boletin(), mock.patch.multiple(mon, **simulado):
            return self.tocar(self.abrir(boletin="7500"), "Buscar")

    def robot(self, at):
        textos = " ".join(m.value for m in at.markdown)
        return [estado for estado, alt in robot.ALT.items() if f'alt="{alt}"' in textos]

    def test_el_robot_festeja_una_sola_vez_si_sale_bien(self):
        at = self.traer_con_robot(CARPETA=self.reportes)
        self.assertEqual(self.robot(at), ["contento"])
        self.assertIn("7500", " ".join(m.value for m in at.markdown))
        self.assertEqual(self.robot(at.run()), [])

    def test_un_anexo_escaneado_se_avisa_sin_enojar_al_robot(self):
        original = mon.procesar_dia
        def con_escaneado(*a, **k):
            return {**original(*a, **k), "anexos_sin_texto": [
                {"doc_id": 1, "cita": "R 1", "fuentes": ["Anexo 1"]}]}
        at = self.traer_con_robot(procesar_dia=con_escaneado)
        self.assertEqual(self.robot(at), ["contento"])
        self.assertIn("anexos escaneados", " ".join(m.value for m in at.markdown))
        self.assertTrue(any("sin texto legible" in w.value for w in at.warning))

    def test_el_robot_se_enoja_y_el_error_se_sigue_leyendo(self):
        casos = (({"api_get": mock.Mock(side_effect=IOError("API caida"))}, "No se pudo consultar"),
                 ({"resolver_fecha_boletin": mock.Mock(side_effect=mon.ErrorConsulta("caida"))},
                  "No me pude comunicar"),
                 ({"resolver_fecha_boletin": lambda *a, **k: None}, "No pude encontrar"))
        for simulado, mensaje in casos:
            with self.subTest(mensaje):
                at = self.traer_con_robot(**simulado)
                self.assertEqual(self.robot(at), ["enojado"])
                self.assertIn(mensaje, " ".join(m.value for m in at.markdown))

    def test_el_robot_no_festeja_si_faltaron_documentos(self):
        with self.simular_boletin(falla=[900002]):
            http = mon._http_get
        at = self.traer_con_robot(_http_get=http)
        self.assertEqual(self.robot(at), ["enojado"])
        self.assertTrue(any("no se pudieron leer" in w.value for w in at.warning))

    # --- filtro por numero de boletin --------------------------------------
    def test_el_numero_de_boletin_se_busca_literal(self):
        self.reporte("a", "2026-07-06T10:00:00", [hallazgo(1, "Resolución 1")])
        for texto, esperado in (("(", []), ("7.03", []), ("740", ["Resolución 1"]),
                                ("7403", ["Resolución 1"])):
            with self.subTest(texto):
                self.assertEqual(self.normas(self.abrir(boletin=texto)), esperado)


if __name__ == "__main__":
    unittest.main()
