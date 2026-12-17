"""
Pruebas del fragmento de contexto: el texto que se muestra tiene que contener
el termino detectado.

Uso (parado en 05-monitor-normativo-bocba):
  py -m unittest discover tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor_bocba_v2 as m


def fragmento(texto, termino):
    hits = m.buscar_keywords({"Norma": [texto]}, [(termino, m.norm(termino), False)])
    return hits[termino]["cuerpo"][0]["ctx"]


class ContextoTest(unittest.TestCase):
    RELLENO = "palabra " * 60

    def test_contiene_el_termino_aunque_cambie_el_largo(self):
        # Cada caso cambia de largo al quitar tildes: "…" pasa a ser tres
        # puntos, "ﬁ" dos letras, y "°" o las comillas tipograficas desaparecen.
        for nombre, prefijo in (("puntos suspensivos", "…" * 85),
                                ("ligaduras", "ﬁ" * 200),
                                ("simbolos que se pierden", "N° “x” – " * 60),
                                ("tildes separadas", "a\u0301" * 200),
                                ("sin cambios", "a" * 200)):
            with self.subTest(nombre):
                texto = prefijo + " " + self.RELLENO + "AUDITORÍA interna " + self.RELLENO
                self.assertIn("AUDITORÍA interna", fragmento(texto, "auditoria"))

    def test_recorta_alrededor_del_termino(self):
        ctx = fragmento("…" * 85 + "x" * 500 + " auditoría " + "y" * 500, "auditoria")
        cuerpo = ctx.split("...", 1)[1].rsplit("...", 1)[0]
        izquierda, derecha = cuerpo.split("auditoría")
        self.assertEqual((len(izquierda), len(derecha)),
                         (m.CONTEXTO_CHARS, m.CONTEXTO_CHARS))

    def test_termino_al_principio_y_al_final(self):
        self.assertIn("auditoría", fragmento("auditoría " + self.RELLENO, "auditoria"))
        self.assertIn("auditoría", fragmento("… " + self.RELLENO + "auditoría", "auditoria"))


if __name__ == "__main__":
    unittest.main()
