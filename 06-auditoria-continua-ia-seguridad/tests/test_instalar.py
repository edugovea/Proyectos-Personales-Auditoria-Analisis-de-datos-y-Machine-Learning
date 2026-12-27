# ============================================================
# instalar.py: que instale bien, que se niegue cuando corresponde y que, si algo falla, no
# deje nada cargado. Usa la misma base descartable que test_bitacora.py, y una copia del
# programa, los SQL y el generador en una carpeta temporal.
# ============================================================
import os
import shutil
import subprocess
import sys

import test_bitacora as comun

P3 = "03-auditoria-continua-iso27001"
SANA = "22 filas y 22 hallazgos revisados"
TABLAS = ("users", "access_events", "expected_findings", "findings", "bitacora_hallazgos")


class ElInstalador(comun.ConAnotar):
    def setUp(self):
        super().setUp()
        sin_cache = shutil.ignore_patterns("__pycache__")
        for parte in ("db", "generador"):
            shutil.copytree(comun.P6.parent / P3 / parte, self.pc / P3 / parte, ignore=sin_cache)
        shutil.copytree(comun.P6 / "db", self.carpeta / "db")
        shutil.copy(comun.P6 / "instalar.py", self.carpeta)

    def preparar(self):
        """La base, sin nada."""
        self.assertEqual(self.uno("SELECT current_database()"), comun.BASE,
                         "esta prueba borra todo: solo corre en su propia base")
        self.cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
                         "GRANT USAGE ON SCHEMA public TO PUBLIC")

    # --- ayudas --------------------------------------------------------------
    def lanzar(self, *argumentos, url=comun.URL, **variables):
        if url:
            (self.carpeta / ".env").write_text(f"DATABASE_URL='{url}'\n", encoding="utf-8")
        # La direccion tambien esta en las variables: si las usara, instalaria y se notaria.
        return subprocess.Popen([sys.executable, "-B", "-X", "utf8", "instalar.py", *argumentos],
                                cwd=self.carpeta, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                env={**os.environ, "DATABASE_URL": comun.URL, **variables})

    def instala(self):
        proceso = self.lanzar()
        salida = proceso.communicate(timeout=60)[0]
        self.assertEqual(proceso.returncode, 0, salida)
        self.assertIn(f"4127 accesos, {SANA}, 0 problemas", salida)

    def se_niega(self, motivo, *argumentos, tablas=0, **opciones):
        proceso = self.lanzar(*argumentos, **opciones)
        salida = proceso.communicate(timeout=60)[0]
        self.assertEqual(proceso.returncode, 2, salida)
        self.assertIn(motivo, salida)
        self.assertEqual(self.uno("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"),
                         tablas)

    # "nosec B608" le dice a bandit que ese aviso ya se reviso. Las tres veces, lo que se
    # pega en la consulta son los nombres de TABLAS, escritos aca arriba: nada viene de afuera.
    def contenido(self):
        return [self.uno(f"SELECT md5(string_agg(t::text, '|' ORDER BY t::text)) FROM {t} t")  # nosec B608
                for t in (*TABLAS, "findings_historial")]

    # --- pruebas -------------------------------------------------------------
    def test_instala_y_se_puede_anotar(self):
        self.instala()
        self.assertEqual(self.verificar(), (set(), SANA))
        self.anotar("anotado", "--cadena-nueva", "Primera")
        self.assertEqual(self.anotadas(), [22])

    def test_todo_pasa_en_una_sola_transaccion(self):
        """PostgreSQL guarda en cada fila que transaccion la escribio."""
        self.instala()
        partes = [f"SELECT xmin::text FROM {t}" for t in TABLAS]  # nosec B608
        partes.append("SELECT xmin::text FROM pg_class WHERE relkind = 'r' "
                      "AND relnamespace = 'public'::regnamespace")
        self.assertEqual(self.uno(f"SELECT count(DISTINCT xmin) FROM ({' UNION ALL '.join(partes)}) x"), 1)  # nosec B608

    def test_no_instala_dos_veces(self):
        self.instala()
        self.cur.execute(comun.estado(3, "en_revision"))
        antes = self.contenido()
        self.se_niega("ya tiene tablas", tablas=6)
        self.assertEqual(self.contenido(), antes)

    def test_no_instala_con_una_tabla_ajena(self):
        self.cur.execute("CREATE TABLE ajena (n INT)")
        self.se_niega("ya tiene tablas (1)", tablas=1)

    def test_no_se_deja_enganiar_por_el_texto_de_la_direccion(self):
        """El programa original, que solo acepta iso27001_p6, con una direccion que termina asi."""
        self.programa.write_text(self.original, encoding="utf-8")
        union = "&" if "?" in comun.URL else "?"
        self.se_niega(f"llego a la base {comun.BASE}",
                      url=f"{comun.URL}{union}application_name=demo/iso27001_p6")

    def test_las_variables_de_postgresql_no_lo_desvian(self):
        d = comun.psycopg2.extensions.parse_dsn(comun.URL)
        self.se_niega("la base no contesta", PGHOSTADDR="127.0.0.1", PGPASSWORD=d.get("password", ""),
                      url=f"postgresql://{d['user']}@servidor.invalid:{d['port']}/{comun.BASE}")

    def test_sin_el_env_no_usa_otra_direccion(self):
        (self.pc / P3 / ".env").write_text(f"DATABASE_URL='{comun.URL}'\n", encoding="utf-8")
        self.se_niega("archivo .env le falta", url=None)

    def test_si_algo_falla_no_queda_nada(self):
        """Tres momentos: un SQL, el generador ya habiendo cargado, y la verificacion final."""
        generador = self.pc / P3 / "generador" / "db.py"
        for nombre, archivo, agregado, motivo in (
                ("sql", self.carpeta / "db" / "09_roto.sql", "SELECT no_existe();",
                 "la base dio un error"),
                ("generador", generador, "\n\ndef insertar_expected_findings(cur, eventos):\n"
                 "    raise RuntimeError('clave')\n", "(RuntimeError)"),
                ("verificacion", self.carpeta / "db" / "09_roto.sql",
                 "DROP TRIGGER bitacora_alta ON findings; CREATE TRIGGER bitacora_alta AFTER INSERT "
                 "ON findings FOR EACH ROW WHEN (NEW.finding_id > 1) "
                 "EXECUTE FUNCTION trg_anotar_en_bitacora();", "la bitacora no quedo bien")):
            with self.subTest(nombre):
                previo = archivo.read_text(encoding="utf-8") if archivo.exists() else ""
                archivo.write_text(previo + agregado, encoding="utf-8")
                self.se_niega(motivo)
                archivo.write_text(previo, encoding="utf-8") if previo else archivo.unlink()
        self.instala()                          # arreglado el motivo, se puede repetir

    def test_no_le_cree_a_una_verificacion_que_no_cierra(self):
        """La base dice "problemas: 0", pero lo que cuenta no coincide con lo cargado."""
        sin_anotar = "DROP TRIGGER bitacora_alta ON findings;"
        # Otra cuenta para las huellas: la base queda de acuerdo consigo misma, Python no.
        otra_huella = ("ALTER FUNCTION huella_de_fila(bitacora_hallazgos) RENAME TO la_real;"
                       "CREATE FUNCTION huella_de_fila(b bitacora_hallazgos) RETURNS TEXT AS "
                       "$$ SELECT encode(sha256(la_real(b)::bytea), 'hex') $$ LANGUAGE sql;")
        for nombre, sql, dice in (("sin hallazgos", "", "22 filas y 0 hallazgos revisados"),
                                  ("sin filas", "", "0 filas y 0 hallazgos revisados"),
                                  ("vacia", sin_anotar, "0 filas y 0 hallazgos revisados"),
                                  ("otra huella", otra_huella, SANA)):
            with self.subTest(nombre):
                self.preparar()
                (self.carpeta / "db" / "09_miente.sql").write_text(
                    f"{sql} CREATE OR REPLACE FUNCTION verificar_bitacora() RETURNS TABLE(control "
                    f"TEXT, donde TEXT, problema TEXT) AS $$ SELECT 'Resumen', '{dice}', "
                    "'problemas: 0' $$ LANGUAGE sql", encoding="utf-8")
                self.se_niega("la bitacora no quedo bien")

    def test_con_argumentos_solo_muestra_la_ayuda(self):
        self.se_niega("python instalar.py", "--help")

    def test_dos_a_la_vez(self):
        procesos = [self.lanzar(), self.lanzar()]
        salidas = [p.communicate(timeout=60)[0] for p in procesos]
        self.assertEqual(sorted(p.returncode for p in procesos), [0, 2], salidas)
        self.assertRegex("".join(salidas), "otra instalacion en curso|ya tiene tablas")
        self.assertEqual(self.verificar(), (set(), SANA))

    def test_espera_su_turno(self):
        """Lo mismo, sin depender de la suerte: la otra instalacion esta siempre en curso."""
        otra = comun.conectar(False)
        self.addCleanup(otra.close)
        otra.cursor().execute("SELECT pg_advisory_xact_lock(270016)")
        self.se_niega("otra instalacion en curso")
