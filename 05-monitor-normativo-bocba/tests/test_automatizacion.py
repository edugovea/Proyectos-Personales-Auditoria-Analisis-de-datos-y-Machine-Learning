"""
Pruebas de los .bat: tienen que funcionar en cualquier PC y carpeta, incluso con
tildes en la ruta y sin que exista todavia reportes_bocba/.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
BATS = {"automatizar_bocba.bat": "log_automatizacion.txt",
        "ejecutar_monitor.bat": "log_ejecuciones.txt"}


class BatTest(unittest.TestCase):
    def sin_ruta_fija(self, bat):
        self.assertNotRegex((PROYECTO / bat).read_text("ascii"), r"(?i)[a-z]:\\")

    def test_no_tienen_rutas_de_una_pc(self):
        for bat in BATS:
            with self.subTest(bat):
                self.sin_ruta_fija(bat)

    @unittest.skipUnless(sys.platform == "win32" and shutil.which("py"),
                         "los .bat son de Windows")
    def test_corren_el_monitor_de_su_propia_carpeta(self):
        for bat, log in BATS.items():
            with self.subTest(bat), tempfile.TemporaryDirectory() as tmp:
                # Antes de ejecutarlo: con una ruta fija correria el monitor real.
                self.sin_ruta_fija(bat)
                carpeta = Path(tmp) / "Auditoría ñandú"
                carpeta.mkdir()
                shutil.copy(PROYECTO / bat, carpeta)
                (carpeta / "monitor_bocba_v2.py").write_text(
                    "from pathlib import Path\n"
                    "Path('corrio.txt').write_text('si')\nprint('monitor de prueba')\n",
                    encoding="utf-8")
                # Desde otra carpeta, como lo llama el Programador de tareas.
                subprocess.run(["cmd", "/c", str(carpeta / bat)], cwd=tmp, timeout=60,
                               stdin=subprocess.DEVNULL, capture_output=True)
                self.assertTrue((carpeta / "corrio.txt").exists())
                self.assertTrue((carpeta / "reportes_bocba" / log).exists())


if __name__ == "__main__":
    unittest.main()
