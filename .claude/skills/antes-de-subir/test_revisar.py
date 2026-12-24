"""
Pruebas de la checklist: que un agente con permisos de mas no pase, aunque su encabezado
este armado para enganiarla. Usan carpetas temporales: no tocan los agentes reales.

Uso, desde esta carpeta:
  py test_revisar.py
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import revisar

BIEN = "name: x\ndescription: Revisa el codigo\ntools: Read, Grep, Glob\n"


class EnCarpetaTemporal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        Path(".claude/agents").mkdir(parents=True)


class AgentesTest(EnCarpetaTemporal):
    def pasa(self, encabezado, antes="---\n"):
        Path(".claude/agents/x.md").write_text(f"{antes}{encabezado}---\n\nSoy un agente.\n",
                                               encoding="utf-8")
        return revisar.agentes_con_permisos() == []

    def test_un_agente_de_solo_lectura_pasa(self):
        for nombre, encabezado in (
                ("las tres herramientas", BIEN),
                ("una sola", BIEN.replace("Read, Grep, Glob", "Read")),
                ("guiones en la descripcion", BIEN.replace("Revisa", "Revisa --- solo lee ---"))):
            with self.subTest(nombre):
                self.assertTrue(self.pasa(encabezado))

    def test_un_agente_con_permisos_de_mas_no_pasa(self):
        for nombre, encabezado in (
                ("ejecuta comandos", BIEN.replace("Glob", "Bash")),
                ("escribe", BIEN.replace("Glob", "Write")),
                ("sin tools: las hereda todas", "name: x\ndescription: d\n"),
                ("tools vacio", BIEN.replace(" Read, Grep, Glob", "")),
                ("un campo de mas", BIEN + "hooks: algo\n"),
                ("tools repetido", BIEN + "tools: Bash\n"),
                ("tools en lista", "name: x\ndescription: d\ntools:\n  - Bash\n")):
            with self.subTest(nombre):
                self.assertFalse(self.pasa(encabezado))

    # La version anterior buscaba "---" y "tools:" en cualquier parte del texto.
    def test_un_encabezado_armado_para_enganiar_no_pasa(self):
        for nombre, encabezado in (
                ("tools adentro de la descripcion",
                 'name: x\ndescription: "Revisa\ntools: Read\n---"\ntools: Bash, Write, Edit\n'),
                ("lo mismo, y hereda todas",
                 'name: x\ndescription: "Revisa\ntools: Read\n---"\n'),
                ("un campo entre comillas", BIEN + '"hooks": algo\n'),
                ("tools repetido entre comillas", BIEN + '"tools": Bash\n'),
                ("comillas sin cerrar", 'name: x\ndescription: "Revisa\ntools: Read\n'),
                ("un renglon que no es un renglon",
                 "name: x\ndescription: Revisa\u2028tools: Read\n")):
            with self.subTest(nombre):
                self.assertFalse(self.pasa(encabezado))

    def test_un_archivo_sin_encabezado_no_pasa(self):
        self.assertFalse(self.pasa(BIEN, antes=""))


class BloqueosTest(EnCarpetaTemporal):
    def faltan(self, en_main, ahora):
        """`ahora`: la lista de bloqueos, o el texto crudo del archivo."""
        def configuracion(lista):
            return json.dumps({"permissions": {"deny": lista}})
        texto = ahora if isinstance(ahora, str) else configuracion(ahora)
        Path(revisar.CONFIGURACION).write_text(texto, encoding="utf-8")
        with mock.patch.object(revisar, "git", return_value=configuracion(en_main)):
            return revisar.bloqueos_que_faltan()

    def test_avisa_que_bloqueo_se_saco(self):
        self.assertEqual(self.faltan(["Agent(claude)", "Agent(Plan)"], ["Agent(Plan)"]),
                         ["Agent(claude)"])

    def test_sumar_un_bloqueo_esta_bien(self):
        self.assertEqual(self.faltan(["Agent(Plan)"], ["Agent(Plan)", "Agent(otro)"]), [])

    def test_sin_configuracion_no_pasa(self):
        for nombre, ahora in (("vacia", ""), ("no se entiende", "{"), ("sin bloqueos", "{}")):
            with self.subTest(nombre):
                self.assertEqual(self.faltan(["Agent(Plan)"], ahora),
                                 ["no se pudo leer .claude/settings.json"])


if __name__ == "__main__":
    unittest.main()
