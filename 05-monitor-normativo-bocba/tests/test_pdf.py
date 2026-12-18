"""
Pruebas de los PDF: se generan con cualquier texto que venga del Boletin, lo
muestran tal cual, y el informe ejecutivo explica el criterio vigente.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import sys
import tempfile
import unittest
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor_bocba_v2 as m

GENERADORES = (m.generar_pdf, m.generar_pdf_gacetilla, m.generar_pdf_gacetilla_reducida)
URL = "https://x/norma?id=1&copy=2"
BLANCO = 0xFFFFFF


def informe(cita="Resolución 1/SGCBA/26", descripcion="Prueba", termino="auditoria",
            relevancia="ALTA"):
    return {"etiquetas": [termino], "siglas": [], "dias": [{
        "fecha": "06/07/2026", "nro_boletin": "7403", "hallazgos": [{
            "doc_id": 1, "cita": cita, "descripcion": descripcion,
            "relevancia": relevancia, "score": 6, "url": URL, "archivos": [],
            "keywords": {termino: {"cuerpo": [], "anexo": []}}}]}]}


class PdfTest(unittest.TestCase):
    def generar(self, generador, datos):
        """Devuelve (texto, enlaces, trozos de texto con su color)."""
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "salida.pdf"
            generador(datos, ruta)
            with fitz.open(ruta) as doc:
                texto = " ".join(" ".join(p.get_text() for p in doc).split())
                enlaces = [e["uri"] for p in doc for e in p.get_links()]
                trozos = [(s["text"], s["color"]) for p in doc
                          for b in p.get_text("dict")["blocks"]
                          for linea in b.get("lines", []) for s in linea["spans"]]
        return texto, enlaces, trozos

    def test_el_texto_del_boletin_no_se_interpreta_como_formato(self):
        for raro in ("<b sin cerrar", "cierra </b> solo", "A & B", "menos de <5 dias",
                     "<para>", "dice &lt; literal", 'comillas " dobles'):
            for generador in GENERADORES:
                with self.subTest(texto=raro, pdf=generador.__name__):
                    texto, _, _ = self.generar(generador, informe(
                        cita=f"Cita {raro}", descripcion=f"Sumario {raro}"))
                    self.assertIn(f"Cita {raro}", texto)
                    if generador is not m.generar_pdf:   # el ejecutivo no lo muestra
                        self.assertIn(f"Sumario {raro}", texto)

    def test_el_termino_buscado_tampoco(self):
        texto, _, _ = self.generar(m.generar_pdf, informe(termino="a</b> & <b"))
        self.assertEqual(texto.count("a</b> & <b"), 2)   # encabezado y tabla

    def test_el_enlace_llega_intacto(self):
        for generador in (m.generar_pdf_gacetilla, m.generar_pdf_gacetilla_reducida):
            with self.subTest(generador.__name__):
                self.assertIn(URL, self.generar(generador, informe())[1])

    def test_encabezado_de_las_tablas_en_blanco(self):
        for nivel in ("ALTA", "MEDIA", "BAJA"):
            with self.subTest(nivel):
                trozos = self.generar(m.generar_pdf, informe(relevancia=nivel))[2]
                colores = {t.strip(): c for t, c in trozos}
                for titulo in ("Normativa", "Etiquetas detectadas", "Score"):
                    self.assertEqual(colores[titulo], BLANCO, titulo)

    def test_la_nota_explica_la_matriz_por_materia(self):
        texto, _, _ = self.generar(m.generar_pdf, informe())
        self.assertIn("matriz de riesgo por materia", texto)
        self.assertNotIn("matriz de scoring", texto)


if __name__ == "__main__":
    unittest.main()
