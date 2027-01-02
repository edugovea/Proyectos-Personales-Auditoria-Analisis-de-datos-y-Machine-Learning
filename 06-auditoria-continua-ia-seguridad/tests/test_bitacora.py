# ============================================================
# Bitacora encadenada de hallazgos: la regla, la verificacion y anotar.py, probados con
# sabotajes. Usa los SQL del P3 y del P6 tal como estan en el repositorio.
#
# Necesita una base PostgreSQL propia, que se VACIA en cada prueba, llamada
# iso27001_p6_test. La direccion va en P6_TEST_DATABASE_URL. Sin ella, en una PC estas
# pruebas se saltean y lo dicen; en GitHub fallan.
# Uso, desde la carpeta del P6:  py -m unittest discover tests
# ============================================================
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

URL = os.getenv("P6_TEST_DATABASE_URL")
EN_GITHUB = os.getenv("CI") == "true"
try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    psycopg2 = None
if EN_GITHUB and not (URL and psycopg2):
    raise RuntimeError("En GitHub las pruebas de la bitacora no se pueden saltear: falta "
                       "P6_TEST_DATABASE_URL o psycopg2")
SIN_BASE = "sin P6_TEST_DATABASE_URL o sin psycopg2: la bitacora NO se probo"

P6 = Path(__file__).resolve().parent.parent
P3 = P6.parent / "03-auditoria-continua-iso27001" / "db"
BASE = "iso27001_p6_test"
HALLAZGOS = 5
ULTIMA = 8           # 5 altas y los 3 cambios de estado de preparar()


def conectar(autocommit=True):
    conexion = psycopg2.connect(URL)
    conexion.autocommit = autocommit
    return conexion


# "nosec B608" le dice a bandit que ese aviso ya se reviso: el texto que se pega
# lo escribe esta prueba, no viene de afuera.
def estado(hallazgo, nuevo):
    return f"UPDATE findings SET estado = '{nuevo}' WHERE finding_id = {hallazgo};"  # nosec B608


def apagado(sql, tabla="findings", regla="USER"):
    """El sql, con una regla de la tabla apagada (o todas): lo que puede hacer el duenio."""
    return (f"ALTER TABLE {tabla} DISABLE TRIGGER {regla}; {sql} ;"
            f"ALTER TABLE {tabla} ENABLE TRIGGER {regla};")


@unittest.skipUnless(URL and psycopg2, SIN_BASE)
class ConBase(unittest.TestCase):
    def setUp(self):
        self.conexion = conectar()
        self.addCleanup(self.conexion.close)
        self.cur = self.conexion.cursor()
        self.preparar()

    # --- armado --------------------------------------------------------------
    def vaciar(self):
        """Deja la base con las tablas y el motor del P3, y accesos que dan 5 hallazgos."""
        self.assertEqual(self.uno("SELECT current_database()"), BASE,
                         "esta prueba borra todo: solo corre en su propia base")
        self.cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
                         "GRANT USAGE ON SCHEMA public TO PUBLIC")
        for archivo in sorted(P3.glob("init/*.sql")) + sorted(P3.glob("motor/*.sql")):
            self.correr(archivo)
        self.cur.execute("INSERT INTO users (username, full_name, department, role, hire_date) "
                         "VALUES ('ana', 'Ana', 'Ventas', 'empleado', '2025-01-01')")
        # Cada uno es un pase a admin sin ticket, un lunes a las 10: regla A3.
        self.cur.execute("INSERT INTO access_events (user_id, event_ts, event_type, resource, "
                         "role_at_event, source_ip, success) "
                         "SELECT 1, timestamp '2026-03-02 10:00' + n * interval '1 minute', "
                         "'role_change', 'erp', 'admin', '192.168.10.50', true "
                         "FROM generate_series(1, %s) n", (HALLAZGOS,))

    def instalar(self):
        for archivo in sorted((P6 / "db").glob("*.sql")):
            self.correr(archivo)

    def preparar(self):
        self.vaciar()
        self.instalar()
        self.cur.execute("SELECT * FROM ejecutar_auditoria()")
        self.cur.execute(estado(1, "en_revision") + estado(1, "falso_positivo")
                         + estado(2, "en_revision"))

    # --- ayudas --------------------------------------------------------------
    def correr(self, archivo):
        self.cur.execute(archivo.read_text(encoding="utf-8"))

    def uno(self, sql, datos=None):
        self.cur.execute(sql, datos)
        return self.cur.fetchone()[0]

    def filas(self):
        return self.uno("SELECT count(*) FROM bitacora_hallazgos")

    def verificar(self):
        """Los numeros de los controles que encontraron algo, y el resumen."""
        self.cur.execute("SELECT * FROM verificar_bitacora()")
        *problemas, resumen = self.cur.fetchall()
        self.assertEqual(resumen[0], "Resumen")
        self.assertEqual(resumen[2], f"problemas: {len(problemas)}")
        return {p[0][0] for p in problemas}, resumen[1]

    def sana(self, filas):
        self.assertEqual(self.verificar(),
                         (set(), f"{filas} filas y {HALLAZGOS} hallazgos revisados"))

    def rehacer(self, desde):
        """Rehace las huellas hasta el final, como haria quien quiere tapar un cambio."""
        self.cur.execute("ALTER TABLE bitacora_hallazgos "
                         "DROP CONSTRAINT IF EXISTS bitacora_hallazgos_huella_anterior_key, "
                         "DROP CONSTRAINT IF EXISTS bitacora_hallazgos_huella_key")
        self.cur.execute("SELECT fila FROM bitacora_hallazgos WHERE fila >= %s ORDER BY fila",
                         (desde,))
        for (fila,) in self.cur.fetchall():
            self.cur.execute("UPDATE bitacora_hallazgos SET huella_anterior = coalesce((SELECT "
                             "huella FROM bitacora_hallazgos WHERE fila = %s), 'inicio') "
                             "WHERE fila = %s", (fila - 1, fila))
            self.cur.execute("UPDATE bitacora_hallazgos b SET huella = huella_de_fila(b) "
                             "WHERE fila = %s", (fila,))

    def inventar(self, hallazgo, anterior, nuevo):
        """Agrega al final un cambio que no ocurrio, bien encadenado."""
        self.cur.execute(
            "INSERT INTO bitacora_hallazgos (fila, tipo, finding_id, estado_anterior, "
            "estado_nuevo, usuario, momento, huella_anterior, huella) "
            "SELECT fila + 1, 'cambio', %s, %s, %s, 'otro', momento, huella, repeat('0', 64) "
            "FROM bitacora_hallazgos ORDER BY fila DESC LIMIT 1", (hallazgo, anterior, nuevo))
        self.cur.execute("UPDATE bitacora_hallazgos b SET huella = huella_de_fila(b) "
                         "WHERE huella = repeat('0', 64)")


class LaRegla(ConBase):
    def test_anota_cada_hallazgo_y_cada_cambio(self):
        self.sana(ULTIMA)
        self.assertEqual(HALLAZGOS, self.uno(
            "SELECT count(*) FROM findings f JOIN bitacora_hallazgos b USING (finding_id, event_id, "
            "anomaly_code, control_iso, severidad, evidencia, detected_at) WHERE b.tipo = 'alta'"))

    def test_no_anota_si_no_cambio_nada(self):
        self.cur.execute("SELECT * FROM ejecutar_auditoria()")
        self.cur.execute(estado(2, "en_revision"))
        self.sana(ULTIMA)

    def test_si_no_puede_anotar_se_cancela_el_cambio(self):
        self.cur.execute("ALTER TABLE bitacora_hallazgos RENAME TO escondida")
        with self.assertRaises(psycopg2.errors.UndefinedTable):
            self.cur.execute(estado(3, "cerrado"))
        self.assertEqual(self.uno("SELECT estado FROM findings WHERE finding_id = 3"), "abierto")

    def test_cada_dato_cambia_la_huella(self):
        cambios = {"huella_anterior": "x", "fila": 99, "tipo": "x", "finding_id": 99,
                   "event_id": 99, "anomaly_code": "A9", "control_iso": "x", "severidad": "x",
                   "evidencia": "x", "detected_at": "2020-01-01T00:00:00", "estado_anterior": "x",
                   "estado_nuevo": "x", "usuario": "x", "momento": "2020-01-01T00:00:00"}
        columnas = self.uno("SELECT array_agg(attname::text) FROM pg_attribute WHERE attrelid = "
                            "'bitacora_hallazgos'::regclass AND attnum > 0 AND NOT attisdropped")
        self.assertEqual(set(columnas) - {"huella"}, set(cambios), "hay una columna sin probar")
        igual = ("SELECT count(*) FROM bitacora_hallazgos b WHERE huella = huella_de_fila("
                 "jsonb_populate_record(b, %s::jsonb))")
        self.assertEqual(self.uno(igual, ("{}",)), ULTIMA)      # sin alterar, coincide
        for columna, valor in cambios.items():
            with self.subTest(columna):
                self.assertEqual(self.uno(igual, (psycopg2.extras.Json({columna: valor}),)), 0)

    def test_la_huella_no_depende_de_la_sesion(self):
        self.cur.execute("SET timezone = 'Asia/Tokyo'; SET datestyle = 'SQL, MDY'")
        self.sana(ULTIMA)

    def test_no_se_instala_con_hallazgos_sin_anotar(self):
        self.vaciar()
        self.cur.execute("SELECT * FROM ejecutar_auditoria()")
        with self.assertRaisesRegex(psycopg2.errors.RaiseException, "sin anotar"):
            self.instalar()

    def test_se_puede_reinstalar(self):
        self.instalar()
        self.cur.execute(estado(3, "en_revision"))
        self.sana(ULTIMA + 1)

    def test_el_operador_cambia_estados_y_no_toca_la_bitacora(self):
        self.cur.execute("GRANT SELECT ON bitacora_hallazgos TO operador_auditoria;"
                         "SET ROLE operador_auditoria")
        self.cur.execute(estado(3, "en_revision"))
        for sql in ("DELETE FROM bitacora_hallazgos",
                    "BEGIN; LOCK TABLE bitacora_hallazgos IN SHARE ROW EXCLUSIVE MODE"):
            with self.subTest(sql), self.assertRaises(psycopg2.errors.InsufficientPrivilege):
                self.cur.execute(sql)
        self.cur.execute("ROLLBACK; RESET ROLE")
        self.sana(ULTIMA + 1)


class VariosALaVez(ConBase):
    def en_paralelo(self, nivel):
        """Laura cambia un hallazgo y no confirma; Pedro cambia otro y espera su turno."""
        laura, pedro, salida = conectar(False), conectar(False), []
        self.addCleanup(laura.close)
        self.addCleanup(pedro.close)
        pedro.set_session(isolation_level=nivel)
        cur = pedro.cursor()
        cur.execute("SET statement_timeout = '20s'; SELECT count(*) FROM findings")

        def cambiar():
            try:
                cur.execute(estado(4, "en_revision"))
                pedro.commit()
                salida.append("guardado")
            except psycopg2.Error as e:
                pedro.rollback()
                salida.append(e.pgcode)

        laura.cursor().execute(estado(3, "en_revision"))
        hilo = threading.Thread(target=cambiar)
        hilo.start()
        limite = time.monotonic() + 15
        while not self.uno("SELECT count(*) FROM pg_stat_activity WHERE pid = %s "
                           "AND wait_event_type = 'Lock'", (pedro.info.backend_pid,)):
            self.assertLess(time.monotonic(), limite, "Pedro no espero")
            time.sleep(0.05)
        self.sana(ULTIMA)                       # se puede verificar mientras otro escribe
        laura.commit()
        hilo.join(30)
        return salida

    def test_el_segundo_espera_y_se_guardan_los_dos(self):
        self.assertEqual(self.en_paralelo("READ COMMITTED"), ["guardado"])
        self.sana(ULTIMA + 2)

    def test_con_una_vista_vieja_se_cancela_sin_romper_la_cadena(self):
        self.assertEqual(self.en_paralelo("REPEATABLE READ"), ["23505"])
        self.sana(ULTIMA + 1)

    def test_muchos_cambios_desde_cinco_conexiones(self):
        def cambiar(hallazgo):
            conexion = conectar()
            for n in range(10):
                conexion.cursor().execute(estado(hallazgo, "cerrado" if n % 2 else "abierto")
                                          if hallazgo > 2 else
                                          estado(hallazgo, "abierto" if n % 2 else "cerrado"))
            conexion.close()

        hilos = [threading.Thread(target=cambiar, args=(h,)) for h in range(1, 6)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(60)
        # Los hallazgos 3 a 5 ya estaban abiertos: su primer cambio no cambia nada.
        self.sana(ULTIMA + 47)


class LosSabotajes(ConBase):
    QUIEN = "UPDATE bitacora_hallazgos SET usuario = 'otro' WHERE fila = "
    BORRAR = "DELETE FROM bitacora_hallazgos WHERE fila = "
    HISTORIAL = "findings_historial"

    # nombre: (sql, desde que fila rehace las huellas, controles que lo detectan)
    CASOS = {
        "cambiar quien": (QUIEN + "6", None, "13"),
        "cambiar quien en la ultima y rehacer su huella": (QUIEN + "8", 8, "3"),
        "cambiar quien y rehacer hasta el final": (QUIEN + "6", 6, "3"),
        "correr la hora 5 segundos y rehacer":
            ("UPDATE bitacora_hallazgos SET momento = momento - interval '5 s' WHERE fila = 8",
             8, "3"),
        "borrar un alta del medio": (BORRAR + "3", None, "23"),
        "borrar un cambio del medio": (BORRAR + "6", None, "23"),
        "borrar la primera": (BORRAR + "1", None, "23"),
        "borrar la ultima": (BORRAR + "8", None, "3"),
        "vaciar la bitacora": ("TRUNCATE bitacora_hallazgos", None, "3"),
        "intercambiar dos filas":
            ("UPDATE bitacora_hallazgos SET fila = 99 WHERE fila = 3;"
             "UPDATE bitacora_hallazgos SET fila = 3 WHERE fila = 4;"
             "UPDATE bitacora_hallazgos SET fila = 4 WHERE fila = 99", None, "12"),
        "cambiar un estado": (apagado(estado(4, "cerrado")), None, "3"),
        "cambiar una severidad":
            (apagado("UPDATE findings SET severidad = 'Baja' WHERE finding_id = 1"), None, "3"),
        "borrar un hallazgo":
            (apagado("DELETE FROM findings WHERE finding_id = 5"), None, "3"),
        "cargar un hallazgo sin anotarlo":
            (apagado("INSERT INTO findings (event_id, anomaly_code, control_iso, severidad, "
                     "evidencia, detected_at) VALUES (1, 'A2', 'A.8.16', 'Media', 'x', now())"),
             None, "3"),
        "un cambio sin anotar y otro anotado":
            (apagado(estado(4, "falso_positivo")) + estado(4, "cerrado"), None, "3"),
        "ida y vuelta con la regla del P6 apagada":
            (apagado(estado(4, "cerrado") + estado(4, "abierto"), regla="bitacora_cambio"),
             None, "3"),
        "un hallazgo que nace descartado":
            (apagado("INSERT INTO findings (event_id, anomaly_code, control_iso, severidad, "
                     "evidencia, estado, detected_at) VALUES (1, 'A2', 'A.8.16', 'Media', 'x', "
                     "'falso_positivo', now())", regla="findings_nace_abierto"), None, "3"),
        "vaciar el historial del P3":
            (apagado("DELETE FROM findings_historial", HISTORIAL), None, "3"),
        "borrar la ultima y acomodar el hallazgo":
            (BORRAR + "8;" + apagado(estado(2, "abierto")), None, "3"),
        # Los limites conocidos: ninguno de los tres controles los ve. Los dos primeros los
        # descubre la anotacion en GitHub (LaAnotacion); el tercero, nada.
        "LIMITE: borrar la ultima y acomodar el hallazgo y el historial":
            (BORRAR + "8;" + apagado(estado(2, "abierto"))
             + apagado("DELETE FROM findings_historial WHERE finding_id = 2", HISTORIAL), None, ""),
        "LIMITE: rehacer toda la cadena y acomodar el hallazgo":
            ("UPDATE bitacora_hallazgos SET severidad = 'Baja' WHERE fila = 1;"  # nosec B608
             + apagado("UPDATE findings SET severidad = 'Baja' WHERE finding_id = 1"), 1, ""),
        "LIMITE: ida y vuelta con todas las reglas apagadas":
            (apagado(estado(4, "cerrado") + estado(4, "abierto")), None, ""),
    }

    def test_sabotajes(self):
        for nombre, (sql, desde, controles) in self.CASOS.items():
            with self.subTest(nombre):
                self.preparar()
                self.cur.execute(sql)
                if desde:
                    self.rehacer(desde)
                self.assertEqual(self.verificar()[0], set(controles))

    def test_el_margen_es_de_un_segundo(self):
        """Decision 0005. La hora se pone a partir de la del historial: la diferencia es exacta."""
        for segundos, controles in (("0.99", set()), ("1.00", set()), ("1.01", {"3"}),
                                    ("1.50", {"3"}), ("-1.50", {"3"})):
            with self.subTest(segundos):
                self.cur.execute("UPDATE bitacora_hallazgos SET momento = h.cambiado_en "
                                 "+ %s::interval FROM findings_historial h "
                                 "WHERE fila = 8 AND h.finding_id = 2", (segundos + " s",))
                self.rehacer(8)
                self.assertEqual(self.verificar()[0], controles)

    def test_cambios_inventados(self):
        for nombre, cambios in {"de un hallazgo que no existe": [(999, "abierto", "cerrado")],
                                "que se anulan": [(4, "abierto", "cerrado"),
                                                  (4, "cerrado", "abierto")]}.items():
            with self.subTest(nombre):
                self.preparar()
                for cambio in cambios:
                    self.inventar(*cambio)
                self.assertEqual(self.verificar()[0], {"3"})

    def test_sin_nada_para_revisar_lo_dice(self):
        self.vaciar()
        self.instalar()
        self.assertEqual(self.uno("SELECT problema FROM verificar_bitacora()"),
                         "no habia nada para revisar")


class ConAnotar(ConBase):
    """Corre una copia de anotar.py en un repositorio temporal: no toca los archivos reales."""

    def setUp(self):
        super().setUp()
        temporal = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporal.cleanup)
        self.github, self.pc = Path(temporal.name) / "github.git", Path(temporal.name) / "pc"
        self.git("init", "-q", "--bare", "-b", "main", self.github, en=temporal.name)
        self.git("clone", "-q", self.github, self.pc, en=temporal.name)
        self.git("checkout", "-q", "-b", "main")
        self.carpeta = self.pc / "p6"
        self.carpeta.mkdir()
        # La copia es igual al original, salvo la unica base que acepta: la de estas pruebas.
        self.original = (P6 / "anotar.py").read_text(encoding="utf-8")
        self.assertEqual(self.original.count('BASE = "iso27001_p6"'), 1)
        self.programa = self.carpeta / "anotar.py"
        self.programa.write_text(self.original.replace('BASE = "iso27001_p6"', f'BASE = "{BASE}"'),
                                 encoding="utf-8")
        (self.pc / ".gitignore").write_text("corridas.csv\n.env\n", encoding="utf-8")
        self.subir()
        self.anotaciones = self.carpeta / "anotaciones" / "anotaciones.csv"
        self.corridas = self.carpeta / "anotaciones" / "corridas.csv"

    def git(self, *orden, en=None):
        subprocess.run(["git", "-c", "user.name=prueba", "-c", "user.email=prueba@example.invalid",
                        *map(str, orden)], cwd=en or self.pc, check=True, capture_output=True)

    def subir(self):
        """Lo que en la realidad es un PR fusionado."""
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.git("push", "-q", "origin", "main")

    def anotar(self, esperado, *argumentos, env=None):
        """Con la direccion en el .env, como en la realidad."""
        texto = f"DATABASE_URL='{URL}'\n" if env is None else env
        (self.carpeta / ".env").write_text(texto, encoding="utf-8")
        return self.correr_anotar(esperado, *argumentos)

    def correr_anotar(self, esperado, *argumentos, **variables):
        """Las variables de Windows tambien sirven: si las usara, anotaria y se notaria."""
        d = psycopg2.extensions.parse_dsn(URL)
        variables = {"DATABASE_URL": URL, "PGHOST": d["host"], "PGPORT": d["port"],
                     "PGUSER": d["user"], "PGDATABASE": BASE, **variables}
        r = subprocess.run([sys.executable, "-X", "utf8", "anotar.py", *argumentos],
                           cwd=self.carpeta, capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, **variables})
        resultado = self.corridas.read_text(encoding="utf-8").splitlines()[-1].split(",")[1]
        self.assertEqual(resultado, esperado, r.stdout + r.stderr)
        self.assertEqual(r.returncode, {"problema": 1, "no verificado": 2, "error": 2}.get(esperado, 0))
        return r.stdout

    def anotadas(self):
        texto = self.anotaciones.read_text(encoding="utf-8")
        return [int(renglon.split(",")[2]) for renglon in texto.splitlines()[1:]]

    def primera(self):
        self.anotar("anotado", "--cadena-nueva", 'Primera, con "comillas" y coma')
        self.subir()

    def alterar_y_rehacer(self):
        """Lo que la base sola no ve: cambiar la fila 1 y su hallazgo, y rehacer la cadena."""
        self.cur.execute("UPDATE bitacora_hallazgos SET severidad = 'Baja' WHERE fila = 1")
        self.cur.execute(apagado("UPDATE findings SET severidad = 'Baja' WHERE finding_id = 1"))
        self.rehacer(1)
        self.assertEqual(self.verificar()[0], set())


class LaAnotacion(ConAnotar):
    def test_camino_normal(self):
        self.anotar("no verificado")            # la primera hay que declararla
        self.anotar("anotado", "--cadena-nueva", "Primera")
        self.anotar("pendiente")
        self.cur.execute(estado(3, "en_revision"))
        self.assertIn("fila 8 (pendiente)", self.anotar("anotado"))
        self.subir()
        self.assertIn("fila 9 (main)", self.anotar("sin filas nuevas"))
        self.assertEqual(self.anotadas(), [8, 9])

    def test_descubre_lo_que_la_base_no_ve(self):
        self.primera()
        for nombre in [n for n in LosSabotajes.CASOS if n.startswith("LIMITE")][:2]:
            sql, desde, _ = LosSabotajes.CASOS[nombre]
            with self.subTest(nombre):
                if desde:
                    self.preparar()
                    self.anotaciones.unlink()
                    self.git("commit", "-q", "-a", "-m", "x")
                    self.git("push", "-q", "origin", "main")
                    self.primera()
                self.cur.execute(sql)
                if desde:
                    self.rehacer(desde)
                self.assertEqual(self.verificar()[0], set())
                self.assertIn("Revisar las filas 1 a 8", self.anotar("problema"))

    def test_no_le_cree_a_la_funcion_de_la_base(self):
        self.primera()
        self.cur.execute("UPDATE bitacora_hallazgos SET evidencia = 'otra' WHERE fila = 3")
        self.responder("8 filas y 5 hallazgos revisados", "problemas: 0")
        self.assertIn("fila 3: los datos no coinciden", self.anotar("problema"))

    def responder(self, donde, problema):
        self.reemplazar(f"SELECT 'Resumen', '{donde}', '{problema}'")

    def reemplazar(self, consulta):
        """Cambia la verificacion de la base por otra que responde lo que uno quiera."""
        self.cur.execute("CREATE OR REPLACE FUNCTION verificar_bitacora() RETURNS TABLE(control "
                         f"TEXT, donde TEXT, problema TEXT) AS $$ {consulta} $$ LANGUAGE sql")

    def test_no_anota_si_el_resumen_se_contradice(self):
        for respuesta in (("8 filas y 5 hallazgos revisados", "problemas: 1"),
                          ("7 filas y 5 hallazgos revisados", "problemas: 0"),
                          ("8 filas y 0 hallazgos revisados", "problemas: 0")):
            with self.subTest(respuesta):
                self.responder(*respuesta)
                self.assertIn("no cierra", self.anotar("problema", "--cadena-nueva", "x"))
                self.assertFalse(self.anotaciones.exists())

    def test_no_anota_si_el_resumen_falta_o_esta_incompleto(self):
        for consulta in ("SELECT 'a', 'b', 'c' WHERE false", "SELECT '3. Hallazgos', 'x', 'y'",
                         "SELECT 'Resumen', NULL, NULL"):
            with self.subTest(consulta):
                self.reemplazar(consulta)
                self.assertIn("no cierra", self.anotar("problema", "--cadena-nueva", "x"))
                self.assertFalse(self.anotaciones.exists())

    def test_falta_en_la_pc_algo_publicado(self):
        self.primera()
        self.cur.execute(estado(3, "en_revision"))
        self.anotar("anotado")
        self.subir()
        completo = self.anotaciones.read_text(encoding="utf-8").splitlines(keepends=True)
        self.anotaciones.write_text("".join(completo[:2]), encoding="utf-8")
        self.assertIn("fila 9 (main)", self.anotar("no verificado"))     # le falta un git pull
        self.anotaciones.unlink()
        self.anotar("no verificado", "--cadena-nueva", "x")
        self.assertFalse(self.anotaciones.exists())
        self.anotaciones.write_text("".join(completo).replace(",1,9,", ",1,7,"), encoding="utf-8")
        self.anotar("problema")                 # cambio algo publicado: no es un atraso
        self.anotaciones.unlink()
        self.cur.execute("DELETE FROM bitacora_hallazgos WHERE fila = 9")
        self.anotar("problema")                 # atrasado y alterado: manda el problema

    def test_archivo_vacio_o_editado_a_mano(self):
        self.anotaciones.parent.mkdir()
        self.anotaciones.write_text("", encoding="utf-8")
        self.anotar("no verificado", "--cadena-nueva", "x")
        self.anotaciones.unlink()
        self.anotar("anotado", "--cadena-nueva", "x")
        sin_salto = self.anotaciones.read_text(encoding="utf-8").rstrip("\n")
        self.anotaciones.write_text(sin_salto, encoding="utf-8")
        self.cur.execute(estado(3, "en_revision"))
        self.anotar("anotado")
        self.assertEqual(self.anotadas(), [8, 9])

    def test_renglon_mal_escrito(self):
        self.anotar("anotado", "--cadena-nueva", "Primera")
        bueno = self.anotaciones.read_text(encoding="utf-8")
        fecha = bueno.splitlines()[1].split(",")[0]
        self.cur.execute(estado(3, "en_revision"))      # hay algo para anotar, y no se anota
        for nombre, viejo, nuevo in (("fila que no es un numero", ",1,8,", ",1,ocho,"),
                                     ("cadena que no es un numero", ",1,8,", ",uno,8,"),
                                     ("cadena cero", ",1,8,", ",0,8,"),
                                     ("fecha que no es una fecha", fecha, "ayer"),
                                     ("comillas sin cerrar", ",Primera", ',"Primera'),
                                     ("cadena sin motivo", ",Primera", ",")):
            with self.subTest(nombre):
                self.assertIn(viejo, bueno)
                malo = bueno.replace(viejo, nuevo)
                self.anotaciones.write_text(malo, encoding="utf-8")
                self.anotar("no verificado")
                self.assertEqual(self.anotaciones.read_text(encoding="utf-8"), malo)
        with self.subTest("repetido"):
            self.anotaciones.write_text(bueno + bueno.splitlines()[1] + "\n", encoding="utf-8")
            self.assertIn("repetida", self.anotar("no verificado"))
        with self.subTest("guardado con otra codificacion, como puede hacer Excel"):
            self.anotaciones.write_text(bueno.replace("Primera", "Instalación"), encoding="cp1252")
            self.anotar("no verificado")

    def test_un_error_inesperado_queda_registrado(self):
        (self.carpeta / ".env").write_bytes(b"DATABASE_URL=\xff\xfe")
        self.assertIn("error inesperado", self.correr_anotar("error", "--cadena-nueva", "x"))
        self.assertFalse(self.anotaciones.exists())

    def test_no_anota_lo_que_no_esta_confirmado(self):
        otra = conectar(False)
        self.addCleanup(otra.close)
        otra.cursor().execute(estado(3, "en_revision"))
        self.anotar("anotado", "--cadena-nueva", "x")
        otra.rollback()
        self.assertEqual(self.anotadas(), [8])
        self.anotar("pendiente")

    def test_no_poder_mirar_no_es_estar_bien(self):
        self.primera()
        self.anotar("no verificado", env=f"DATABASE_URL='postgresql://auditor@127.0.0.1:1/{BASE}'\n")
        self.git("remote", "set-url", "origin", self.github.with_name("no_existe"))
        self.anotar("no verificado")

    def test_la_direccion_sale_solo_del_env_del_proyecto(self):
        with self.subTest("sin .env"):
            self.assertIn("archivo .env", self.correr_anotar("no verificado", "--cadena-nueva", "x"))
        for env in ("OTRA=1\n", "DATABASE_URL=\n", "DATABASE_URL=${DATABASE_URL}\n",
                    'DATABASE_URL="   "\n', f"DATABASE_URL=postgresql:///{BASE}\n",
                    f"DATABASE_URL=postgresql://127.0.0.1/{BASE}\n",
                    "DATABASE_URL=postgresql://auditor@127.0.0.1\n"):
            with self.subTest(env):
                self.anotaciones.unlink(missing_ok=True)
                self.assertIn("archivo .env",
                              self.anotar("no verificado", "--cadena-nueva", "x", env=env))
                self.assertFalse(self.anotaciones.exists())

    def test_las_variables_de_postgresql_no_cambian_el_destino(self):
        (self.carpeta / ".env").write_text(f"DATABASE_URL='{URL}'\n", encoding="utf-8")
        # PGHOSTADDR le gana al servidor de la direccion. En 127.0.0.2 no hay ninguno.
        self.correr_anotar("anotado", "--cadena-nueva", "x", PGHOSTADDR="127.0.0.2")

    def test_solo_acepta_su_base(self):
        self.programa.write_text(self.original, encoding="utf-8")
        self.assertIn(f"llego a la base {BASE} y no a iso27001_p6",
                      self.anotar("no verificado", "--cadena-nueva", "x"))
        self.assertFalse(self.anotaciones.exists())

    def test_lee_main_aunque_git_siga_otra_rama(self):
        self.anotar("anotado", "--cadena-nueva", "x")
        viejo = subprocess.run(["git", "rev-parse", "origin/main"], cwd=self.pc, check=True,
                               capture_output=True, text=True).stdout.strip()
        self.subir()
        self.git("update-ref", "refs/remotes/origin/main", viejo)
        self.git("config", "remote.origin.fetch", "+refs/heads/otra:refs/remotes/origin/otra")
        self.assertIn("fila 8 (main)", self.anotar("sin filas nuevas"))


class ElCambioDeCadena(ConAnotar):
    """Los escenarios de la decision 0006."""

    def test_1_primera_instalacion(self):
        self.anotar("anotado", "--cadena-nueva", "Primera")
        self.anotar("pendiente")                # no hay nada publicado que reemplazar

    def test_2_misma_cadena_con_una_fila_nueva(self):
        self.primera()
        self.cur.execute(estado(3, "en_revision"))
        self.anotar("anotado")
        self.anotar("pendiente")

    def test_3_varias_anotaciones_pendientes(self):
        self.primera()
        for hallazgo in (3, 4, 5):
            self.cur.execute(estado(hallazgo, "en_revision"))
            self.anotar("anotado")
        self.assertEqual(self.anotadas(), [8, 9, 10, 11])
        self.subir()
        self.anotar("sin filas nuevas")

    def test_4_datos_regenerados(self):
        self.primera()
        publicado = self.anotaciones.read_text(encoding="utf-8")
        self.preparar()
        self.anotar("problema")                 # hay que declararlo
        self.anotar("anotado", "--cadena-nueva", "Datos regenerados")
        self.cur.execute(estado(3, "en_revision"))
        self.assertIn("Datos regenerados", self.anotar("no verificado"))
        self.anotar("no verificado", "--cadena-nueva", "Otra, sin publicar la anterior")
        self.assertEqual(self.anotadas(), [8, 8])
        self.assertTrue(self.anotaciones.read_text(encoding="utf-8").startswith(publicado))
        self.assertEqual(len(self.corridas.read_text(encoding="utf-8").splitlines()), 1 + 5)
        self.subir()
        self.anotar("anotado")                  # recien ahora, la fila que llego en la espera
        self.assertEqual(self.anotadas(), [8, 8, 9])

    def test_5_cadena_comprometida(self):
        self.primera()
        self.alterar_y_rehacer()
        self.anotar("problema")
        self.anotar("anotado", "--cadena-nueva", "Se cierra la 1: fila 1 alterada")
        self.anotar("no verificado")
        self.subir()
        self.anotar("sin filas nuevas")

    def test_6_un_renglon_a_mano_no_reemplaza_lo_publicado(self):
        self.primera()
        self.alterar_y_rehacer()
        huella = self.uno("SELECT huella FROM bitacora_hallazgos WHERE fila = 1")
        publicado = self.anotaciones.read_text(encoding="utf-8")
        for motivo in ("", "inventado"):
            with self.subTest(motivo):
                self.anotaciones.write_text(f"{publicado}2026-12-26T16:00:00,2,1,{huella},{motivo}\n",
                                            encoding="utf-8")
                self.anotar("no verificado")
                self.assertEqual(self.anotadas(), [8, 1])

    def test_7_repetir_la_declaracion_no_abre_otra_cadena(self):
        self.anotar("anotado", "--cadena-nueva", "Primera")
        self.anotar("no verificado", "--cadena-nueva", "Primera")
        self.assertEqual(self.anotadas(), [8])
        self.anotaciones.unlink()               # descartada, se puede declarar de nuevo
        self.anotar("anotado", "--cadena-nueva", "Primera")

    def test_8_una_alteracion_durante_la_espera_es_un_problema(self):
        self.primera()
        self.preparar()
        self.anotar("anotado", "--cadena-nueva", "Datos regenerados")
        self.cur.execute("UPDATE bitacora_hallazgos SET usuario = 'otro' WHERE fila = 3")
        self.assertIn("fila 3: los datos no coinciden", self.anotar("problema"))
        self.assertEqual(self.anotadas(), [8, 8])

    def test_9_declarar_otra_no_tapa_un_problema(self):
        self.primera()
        publicado = self.anotaciones.read_bytes()
        self.preparar()
        self.anotar("anotado", "--cadena-nueva", "Datos regenerados")
        pendiente = self.anotaciones.read_bytes()
        self.preparar()                         # la base ya no es la de la 1 ni la de la 2
        for nombre, archivo in (("con otra sin publicar", pendiente), ("con la copia atrasada", b"")):
            with self.subTest(nombre):
                self.anotaciones.write_bytes(archivo or publicado.splitlines(keepends=True)[0])
                antes = self.anotaciones.read_bytes()
                self.anotar("problema")
                self.anotar("problema", "--cadena-nueva", "Otra")
                self.assertEqual(self.anotaciones.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main()
