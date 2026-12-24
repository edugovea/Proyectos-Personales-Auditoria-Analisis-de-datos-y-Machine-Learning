"""
Pruebas de los .bat: tienen que funcionar en cualquier PC y carpeta, incluso con
tildes en la ruta y sin que exista todavia reportes_bocba/. Tambien si el programa se
instalo con doble clic, que deja las dependencias en una carpeta aparte.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
BATS = {"automatizar_bocba.bat": "log_automatizacion.txt",
        "ejecutar_monitor.bat": "log_ejecuciones.txt"}
CORRIO = "open('corrio.txt', 'w').close()\nprint('monitor de prueba')\n"


EN_WINDOWS = unittest.skipUnless(sys.platform == "win32" and shutil.which("py"),
                                 "los .bat son de Windows")


class BatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        # La carpeta donde instala abrir_tablero.bat: nunca la de esta PC.
        self.entorno = self.dir / "AppData ñandú (1)" / "MonitorBOCBA"

    def correr(self, bat, monitor, **entorno):
        """Corre el .bat en una carpeta con tildes, con `monitor` como si fuera el
        monitor real. Devuelve la carpeta y el codigo con que termino."""
        # Antes de ejecutarlo: con una ruta fija correria el monitor real.
        self.sin_ruta_fija(bat)
        carpeta = Path(tempfile.mkdtemp(dir=self.dir)) / "Auditoría ñandú"
        carpeta.mkdir()
        shutil.copy(PROYECTO / bat, carpeta)
        (carpeta / "monitor_bocba_v2.py").write_text(monitor, encoding="utf-8")
        # Desde otra carpeta, como lo llama el Programador de tareas.
        r = subprocess.run(["cmd", "/c", str(carpeta / bat)], cwd=self.dir, timeout=60,
                           stdin=subprocess.DEVNULL, capture_output=True,
                           env={**os.environ, "LOCALAPPDATA": str(self.entorno.parent), **entorno})
        return carpeta, r.returncode

    def instalar_entorno(self, completo=True):
        """Lo que deja abrir_tablero.bat, con un modulo que solo existe ahi."""
        venv.create(self.entorno, with_pip=False)
        (self.entorno / "Lib" / "site-packages" / "solo_en_el_entorno.py").touch()
        if completo:
            shutil.copy(PROYECTO / "requirements.txt", self.entorno / "instalado.txt")

    def sin_ruta_fija(self, bat):
        self.assertNotRegex((PROYECTO / bat).read_text("ascii"), r"(?i)[a-z]:\\")

    def test_no_tienen_rutas_de_una_pc(self):
        for bat in BATS:
            with self.subTest(bat):
                self.sin_ruta_fija(bat)

    @EN_WINDOWS
    def test_corren_el_monitor_de_su_propia_carpeta(self):
        for bat, log in BATS.items():
            with self.subTest(bat):
                carpeta, _ = self.correr(bat, CORRIO)
                self.assertTrue((carpeta / "corrio.txt").exists())
                self.assertTrue((carpeta / "reportes_bocba" / log).exists())

    # Con doble clic, las dependencias quedan solo en esa carpeta. La tarea usaba el
    # Python general, que no las tiene: fallaba todos los dias y nadie se enteraba.
    @EN_WINDOWS
    def test_usan_el_python_donde_se_instalo_el_programa(self):
        self.instalar_entorno()
        for bat in BATS:
            with self.subTest(bat):
                carpeta, _ = self.correr(bat, "import solo_en_el_entorno\n" + CORRIO)
                self.assertTrue((carpeta / "corrio.txt").exists())

    @EN_WINDOWS
    def test_una_instalacion_a_medias_no_se_usa(self):
        self.instalar_entorno(completo=False)
        for bat in BATS:
            with self.subTest(bat):
                carpeta, _ = self.correr(
                    bat, "import sys\nassert 'MonitorBOCBA' not in sys.prefix\n" + CORRIO)
                self.assertTrue((carpeta / "corrio.txt").exists())

    @EN_WINDOWS
    def test_una_instalacion_danada_no_se_usa(self):
        self.instalar_entorno()
        (self.entorno / "Scripts" / "python.exe").unlink()
        for bat in BATS:
            with self.subTest(bat):
                carpeta, _ = self.correr(bat, CORRIO)
                self.assertTrue((carpeta / "corrio.txt").exists())

    @EN_WINDOWS
    def test_sin_el_lanzador_py_usan_python(self):
        ruta = os.pathsep.join([sys.base_prefix, str(Path(os.environ["SystemRoot"], "System32"))])
        self.assertIsNone(shutil.which("py", path=ruta))
        carpeta, codigo = self.correr("automatizar_bocba.bat", CORRIO, PATH=ruta)
        self.assertTrue((carpeta / "corrio.txt").exists())
        self.assertEqual(codigo, 0)

    # El tablero se entera de una falla por este codigo.
    @EN_WINDOWS
    def test_la_tarea_diaria_termina_con_el_codigo_del_monitor(self):
        for codigo in (0, 1):
            with self.subTest(codigo):
                self.assertEqual(self.correr("automatizar_bocba.bat",
                                             f"raise SystemExit({codigo})")[1], codigo)


if __name__ == "__main__":
    unittest.main()
