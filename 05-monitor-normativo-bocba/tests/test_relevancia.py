"""
Pruebas de la relevancia: importa si la norma trata sobre un tema o solo lo
menciona, la regla de cargos altos mira el cargo y no el organismo, y el
monitor y el tablero llegan al mismo nivel.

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

import pymupdf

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
    # Estos dos quedaban en BAJA: otro organismo, y un sumario sin el cargo.
    ("Decreto 210",
     "Acepta la renuncia como titular de la Oficina de Integridad Pública "
     "presentada por N. N."),
    ("Decreto 224",
     "Acepta renuncias, ratifica y designa autoridades en la Secretaría de Gobierno "
     "y Vínculo Ciudadano"),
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
    ("Resolución 107/MJGC/25",
     "Designa como titular de la Subgerencia Operativa Mesa de Ayuda a N. N."),
    # Inventado: son las de una eleccion.
    ("Resolución 1", "Designa autoridades de mesa para la elección"),
]

def menciones(**temas):
    """hits de prueba: menciones(tema=(veces en el cuerpo, veces en anexos))."""
    m1 = {"pagina": 1, "ctx": "", "fuente": ""}
    return {t.replace("_", " "): {"cuerpo": [m1] * c, "anexo": [m1] * a}
            for t, (c, a) in temas.items()}


# Una materia de rutina: si da ALTA es solo por el cargo.
RUTINA = menciones(Designacion_de_personal=(1, 0))


class SobreElTemaTest(unittest.TestCase):
    """El sumario dice de que trata la norma; el texto puede solo mencionarlo."""

    def nivel(self, sumario, hits):
        return m.clasificar_relevancia(hits, sumario, "Resolución N° 1")[0]

    def test_es_alta_si_el_sumario_nombra_un_tema_sensible(self):
        for sumario, hits in [
            ("Modifica la estructura organizativa del Ministerio de Educación",
             menciones(Cambio_de_estructura=(1, 0))),
            # Con "aprueba" quedaba en MEDIA: es el mismo tema con otro verbo.
            ("Aprueba la estructura organizativa del Ministerio de Educación",
             menciones(Cambio_de_estructura=(1, 0))),
            ("Aprueba las estructuras organizativas de dos Ministerios",
             menciones(Cambio_de_estructura=(1, 0))),
            # Resolucion 2917/EATC/26: quedaba en MEDIA por la redaccion.
            ("Aprueba la estructura orgánico funcional de Jefaturas y niveles inferiores",
             menciones(Cambio_de_estructura=(1, 0))),
            # Es una compra, pero de un tema sensible.
            ("Llama a Licitación Pública para la renovación de plataforma de ciberseguridad",
             menciones(Contratacion=(5, 0), ciberseguridad=(1, 0))),
        ]:
            with self.subTest(sumario):
                self.assertEqual(self.nivel(sumario, hits), "ALTA")

    def test_es_media_si_el_texto_repite_el_tema_pero_el_sumario_no(self):
        reclamo = "Rechaza el reclamo presentado contra la Dirección General Fiscalización"
        self.assertEqual(self.nivel(reclamo, menciones(acceso_a_la_informacion=(5, 0))), "MEDIA")
        self.assertEqual(self.nivel(reclamo, menciones(acceso_a_la_informacion=(0, 2))), "MEDIA")

    def test_es_media_si_el_sumario_nombra_un_tema_intermedio(self):
        self.assertEqual(self.nivel("Aprueba el plan de digitalización de legajos",
                                    menciones(digitalizacion=(1, 0))), "MEDIA")

    def test_regular_la_inteligencia_artificial_es_alta(self):
        hits = menciones(inteligencia_artificial=(5, 5), Contratacion=(1, 0),
                         Designacion_de_personal=(1, 0))
        # Resolucion 98/SECITD/26: quedaba en MEDIA.
        self.assertEqual(self.nivel(
            "Aprueba los “Lineamientos Operativos para la Gobernanza y Uso Responsable "
            "de Sistemas y Agentes de Inteligencia Artificial”", hits), "ALTA")
        # Resolucion 222/ISSP/26: es un acto de personal.
        self.assertEqual(self.nivel(
            "Designa a capacitadores para el dictado de la Diplomatura de "
            "Especialización en Inteligencia Artificial", hits), "MEDIA")
        # Si solo la menciona el texto, tampoco sube.
        self.assertEqual(self.nivel("Aprueba el calendario escolar", hits), "MEDIA")

    def test_un_procedimiento_administrativo_es_alta(self):
        for sumario, nivel in [
            ("Aprueba el Manual de Procedimientos Administrativos del Instituto de "
             "Gestión Electoral", "ALTA"),
            ("Aprueba el procedimiento administrativo que deberá observarse para la "
             "tramitación de comisiones de servicios", "ALTA"),
            ("Modifica el Manual de Procedimientos", "ALTA"),
            ("Aprueba el Procedimiento para el manejo de los carros de RCP", "BAJA"),
            ("Aprueba y adjudica el procedimiento de contratación que tramita como "
             "Licitación Pública N° 4/26", "BAJA"),
            ("Aprueba el Manual de Isologo", "BAJA"),
        ]:
            with self.subTest(sumario):
                self.assertEqual(self.nivel(sumario, RUTINA), nivel)

    def test_una_mencion_suelta_es_baja(self):
        # Clausula estandar de contrato: sumaba 6 puntos o mas y quedaba en ALTA.
        self.assertEqual(self.nivel(
            "Aprueba contrato de locación de servicios artísticos",
            menciones(datos_personales=(1, 0), sistema_informatico=(1, 0),
                      Contratacion=(5, 0))), "BAJA")

    def test_una_compra_comun_es_baja_aunque_se_repita(self):
        self.assertEqual(self.nivel("Aprueba pliegos y llama a Licitación Pública",
                                    menciones(Contratacion=(5, 5),
                                              Designacion_de_personal=(5, 5))), "BAJA")

    def test_en_una_compra_no_cuenta_que_el_texto_repita_un_tema(self):
        # Los pliegos repiten clausulas estandar: antes quedaban en MEDIA.
        hits = menciones(Contratacion=(5, 5), auditoria=(1, 5), datos_personales=(0, 5))
        for sumario in ["Aprueba y autoriza el llamado a la Licitación Pública Nº 35/25",
                        "Aprueba la documentación licitatoria para recuperar fachadas",
                        "Aprueba pliegos para el servicio de publicidad exterior",
                        "Aprueba y adjudica los renglones 1 a 5",
                        "Prorroga la Orden de Compra N° 8056-1841-OC23"]:
            with self.subTest(sumario):
                self.assertEqual(self.nivel(sumario, hits), "BAJA")

    def test_reconoce_la_compra_por_el_tipo_de_norma(self):
        # El sumario no dice que es una compra; la cita si.
        self.assertEqual(m.clasificar_relevancia(
            menciones(auditoria=(0, 5)), "Adquisición de un Tomógrafo Digital",
            "Licitación Pública / Circular con consulta N° 466/DGADCYP/26")[0], "BAJA")

    def test_una_compra_de_un_tema_intermedio_es_media(self):
        self.assertEqual(self.nivel(
            "Llama a Licitación Pública para el servicio de Consultoría en Inteligencia Artificial",
            menciones(Contratacion=(5, 0), inteligencia_artificial=(1, 0))), "MEDIA")

    def test_nombrar_el_area_de_compras_no_es_una_compra(self):
        self.assertEqual(self.nivel(
            "Rechaza el reclamo contra la Dirección General Compras y Contrataciones",
            menciones(acceso_a_la_informacion=(5, 0))), "MEDIA")

    def test_una_palabra_buscada_a_mano_es_media(self):
        self.assertEqual(self.nivel("Prueba", menciones(arbolado=(1, 0))), "MEDIA")

    def test_solo_una_ley_sancionada_es_alta_por_ser_ley(self):
        casos = (("Ley N° 7044", "ALTA"), ("Ley 6.960", "ALTA"),
                 ("Ley 6009 - Regulación identificación de aparatos usados "
                  "N° 27008846/DGLYTAGC/26", "BAJA"),
                 ("Ley N° 1356 de Calidad Atmosférica N° 3/DGCONTA/26", "BAJA"),
                 ("Ley de Aprobación Inicial N° 1075/LCABA/26", "BAJA"))
        for cita, nivel in casos:
            with self.subTest(cita):
                self.assertEqual(m.clasificar_relevancia(RUTINA, "", cita)[0], nivel)

    def test_ratificar_a_un_director_general_es_alta(self):
        # Decreto 154/25: dice "ratifica" en lugar de "designa".
        self.assertEqual(self.nivel(
            "Ratifica como Director General de la Dirección General Relación con "
            "Organismos Multilaterales a una persona", RUTINA), "ALTA")
        self.assertEqual(self.nivel(
            "Ratifica la designación transitoria como Gerente Operativo", RUTINA), "BAJA")

    def test_citar_la_estructura_en_el_texto_no_sube_el_nivel(self):
        # Resolucion 5609/MHFGC/26: el texto cita el decreto de estructura.
        self.assertEqual(self.nivel("Designa como Jefe de Sección Radiología A",
                                    menciones(Cambio_de_estructura=(3, 2))), "BAJA")
        # Los demas temas siguen contando si el texto los repite.
        self.assertEqual(self.nivel("Designa como Jefe de Sección Radiología A",
                                    menciones(Cambio_de_estructura=(3, 0),
                                              auditoria=(2, 0))), "MEDIA")

    def test_una_frase_con_dos_variantes_cuenta_una_vez(self):
        kws = [("Cambio de estructura", m.norm(v), False)
               for v in m.SINONIMOS["Cambio de estructura"]]
        hits = m.buscar_keywords({"Norma": [
            "Que el Decreto modifica la estructura organizativa del Ministerio"]}, kws)
        self.assertEqual(len(hits["Cambio de estructura"]["cuerpo"]), 1)

    def test_cada_tema_vigilado_tiene_un_piso(self):
        # Sin piso contaria como busqueda a mano y quedaria siempre en MEDIA.
        for tema in [*m.KEYWORDS, *m.SIGLAS, *m.SINONIMOS]:
            with self.subTest(tema):
                self.assertIn(m.norm(tema), m.PISO_MATERIA)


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
        with pymupdf.open() as doc:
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
                    NORMATIVAS=Path(tmp), NIVELES_A_GUARDAR=(),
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
