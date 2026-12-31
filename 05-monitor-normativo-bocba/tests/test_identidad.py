"""
El monitor es un proyecto personal: cada PDF lo aclara en su primera pagina, y las
consultas a la API no simulan ser un navegador.

    py -m unittest discover tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor_bocba_v2 as mon  # noqa: E402

INFORME = {
    "etiquetas": ["auditoria"], "siglas": [],
    "dias": [{
        "fecha": "01/07/2026", "nro_boletin": "1", "docs_detectados": 1,
        "docs_analizados": 1, "docs_sin_texto": 0, "docs_fallidos": [],
        "hallazgos": [{
            "doc_id": "1", "cita": "Resolución N° 1/SGCBA/26",
            "descripcion": "Aprueba el plan de auditoria", "relevancia": "ALTA",
            "score": 6, "url": "", "archivos": [],
            "keywords": {"auditoria": {"cuerpo": [], "anexo": []}},
        }],
    }],
}


class IdentidadTest(unittest.TestCase):
    def test_los_tres_pdf_aclaran_que_no_son_oficiales(self):
        for generar in (mon.generar_pdf, mon.generar_pdf_gacetilla,
                        mon.generar_pdf_gacetilla_reducida):
            with self.subTest(generar.__name__), \
                    tempfile.TemporaryDirectory() as tmp:
                ruta = Path(tmp) / "salida.pdf"
                generar(INFORME, ruta)
                with pymupdf.open(ruta) as doc:
                    texto = " ".join(doc[0].get_text().split())
                self.assertIn("Proyecto personal, no oficial", texto)
                self.assertNotIn("gobierno de la ciudad autonoma", mon.norm(texto))

    def test_no_simula_ser_un_navegador(self):
        agente = mon.HEADERS["User-Agent"]
        self.assertIn("MonitorNormativoBOCBA", agente)
        self.assertNotIn("Mozilla", agente)


if __name__ == "__main__":
    unittest.main()
