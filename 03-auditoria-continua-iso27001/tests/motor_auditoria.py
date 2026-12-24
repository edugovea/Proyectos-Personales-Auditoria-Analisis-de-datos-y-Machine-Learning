# ============================================================
# tests/motor_auditoria.py  -  Operaciones del motor usadas por los tests
# ------------------------------------------------------------
# Agrupa en una clase la conexion a la base y las operaciones que validan
# los tests: correr el motor, comparar contra la verdad conocida
# (expected_findings), probar la inmutabilidad de los hallazgos y de la
# bitacora de cambios de estado, y probar reglas en transacciones que se
# deshacen al terminar (no dejan rastro en la base).
# ============================================================
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2
from psycopg2 import errors, sql
from psycopg2.extensions import make_dsn, parse_dsn
from dotenv import load_dotenv

# Carga DATABASE_URL desde el .env del proyecto (la misma que usa el generador)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def url_base_de_tests():
    """Cadena de conexion a la base de los tests, que se vacia en cada corrida.

    Nunca es la de DATABASE_URL, que alimenta Power BI: es otra base del mismo
    servidor, con el sufijo _test. Si no existe, la crea.
    """
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("Falta DATABASE_URL (.env).")
    datos = parse_dsn(url)
    nombre = datos["dbname"] + "_test"
    conn = psycopg2.connect(url)
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (nombre,))
            if cur.fetchone() is None:
                cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nombre)))
    except errors.InsufficientPrivilege as e:
        raise RuntimeError(
            f"El usuario {datos.get('user')} no puede crear la base de los tests. Crearla una "
            f'vez con: psql -U postgres -c "CREATE DATABASE {nombre} '
            f"OWNER {datos.get('user')};\"") from e
    finally:
        conn.close()
    return make_dsn(url, dbname=nombre)


class MotorAuditoria:
    """Envuelve la conexion y las operaciones del motor de deteccion."""

    def __init__(self, url):
        self.url = url
        self.conn = psycopg2.connect(url)
        self.conn.autocommit = True

    # --- acciones del motor -------------------------------------------------
    def cargar_sql(self, ruta):
        """Ejecuta el contenido de un archivo .sql (idempotente: CREATE OR REPLACE)."""
        with open(ruta, encoding="utf-8") as fh, self.conn.cursor() as cur:
            cur.execute(fh.read())

    def ejecutar(self):
        """Corre la orquestadora y devuelve {anomalia: hallazgos_nuevos}."""
        with self.conn.cursor() as cur:
            cur.execute("SELECT anomalia, hallazgos_nuevos FROM ejecutar_auditoria();")
            return {fila[0]: fila[1] for fila in cur.fetchall()}

    # --- lecturas de control ------------------------------------------------
    def findings_por_codigo(self):
        with self.conn.cursor() as cur:
            cur.execute("SELECT anomaly_code, count(*) FROM findings GROUP BY anomaly_code;")
            return {fila[0].strip(): fila[1] for fila in cur.fetchall()}

    def total_findings(self):
        return self._scalar("SELECT count(*) FROM findings;")

    def total_expected(self):
        return self._scalar("SELECT count(*) FROM expected_findings;")

    def falsos_positivos(self):
        """Hallazgos que el motor marco pero NO estan en la verdad conocida."""
        return self._scalar(
            "SELECT count(*) FROM findings f "
            "WHERE NOT EXISTS (SELECT 1 FROM expected_findings e "
            "                  WHERE e.event_id=f.event_id AND e.anomaly_code=f.anomaly_code);"
        )

    def falsos_negativos(self):
        """Casos inyectados que el motor NO detecto."""
        return self._scalar(
            "SELECT count(*) FROM expected_findings e "
            "WHERE NOT EXISTS (SELECT 1 FROM findings f "
            "                  WHERE f.event_id=e.event_id AND f.anomaly_code=e.anomaly_code);"
        )

    # --- inmutabilidad de los hallazgos -------------------------------------
    def un_finding_id(self):
        return self._scalar("SELECT finding_id FROM findings ORDER BY finding_id LIMIT 1;")

    def borrar_bloqueado(self, finding_id):
        """True si el trigger IMPIDIO el DELETE (lo esperado)."""
        return self._operacion_bloqueada(
            "DELETE FROM findings WHERE finding_id=%s", (finding_id,))

    def modificar_evidencia_bloqueado(self, finding_id):
        """True si el trigger IMPIDIO alterar la evidencia (lo esperado)."""
        return self._operacion_bloqueada(
            "UPDATE findings SET evidencia='ALTERADA' WHERE finding_id=%s", (finding_id,))

    # --- pruebas en una transaccion que se deshace -------------------------
    @contextmanager
    def transaccion_descartable(self):
        """Abre una conexion aparte y entrega una Transaccion. Al salir se hace
        ROLLBACK: lo que la prueba haya cambiado (estados, bitacora, eventos de
        prueba, hallazgos) desaparece y los datos quedan como estaban. Lo unico que
        no vuelve atras son los contadores de los id: el proximo puede saltear
        numeros. Asi cada test parte de los mismos datos."""
        conn = psycopg2.connect(self.url)
        try:
            with conn.cursor() as cur:
                yield Transaccion(cur)
        finally:
            conn.rollback()
            conn.close()

    def detectar_con_eventos(self, funcion, eventos, usuario="activo"):
        """Inserta `eventos` (dicts) de un mismo usuario y transaccion, corre la
        funcion detectora y devuelve cuantos hallazgos sumo (sin dejar rastro).

        usuario="activo": un empleado en funciones; los eventos van a una fecha fija.
        usuario="baja": un usuario dado de baja; los eventos van al dia siguiente
        de su baja (despues de que dejo de trabajar).
        La IP es de oficina, salvo que el evento traiga otra en "source_ip"."""
        assert funcion in ("detectar_a1", "detectar_a3", "detectar_a4", "detectar_a5",
                           "detectar_a6")
        assert usuario in ("activo", "baja")
        with self.transaccion_descartable() as tx:
            tx.cur.execute(
                "SELECT user_id, coalesce(termination_date + 1, '2026-01-15')::timestamp "
                "       + interval '10 hours' "
                "FROM users WHERE status=%s ORDER BY user_id LIMIT 1;", (usuario,))
            user_id, ts = tx.cur.fetchone()
            tx_id = tx.scalar("SELECT coalesce(max(transaction_id), 0) + 1000 FROM access_events;")
            for e in eventos:
                tx.cur.execute(
                    "INSERT INTO access_events (user_id, event_ts, event_type, resource, "
                    "transaction_id, role_at_event, approval_ticket_id, source_ip, success) "
                    "VALUES (%s, %s, %s, 'erp_finanzas', %s, %s, %s, %s, %s);",
                    (user_id, ts, e["event_type"], tx_id, e.get("role_at_event", "supervisor"),
                     e.get("approval_ticket_id"), e.get("source_ip", "192.168.10.50"),
                     e["success"]))
            return tx.scalar(f"SELECT {funcion}();")

    def cerrar(self):
        self.conn.close()

    # --- ayudantes internos ---------------------------------------------------
    def _scalar(self, sql, params=None):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()[0]

    def _operacion_bloqueada(self, sql, params):
        """True solo si un trigger rechazo la operacion (RAISE EXCEPTION, SQLSTATE P0001).

        Cualquier otro error (conexion caida, tabla inexistente, sintaxis) NO
        se toma como "bloqueado": se propaga y el test falla, en vez de dar un
        verde falso.
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(sql, params)
            return False   # paso -> NO esta bloqueado
        except errors.RaiseException:
            return True    # el trigger lanzo su excepcion -> bloqueado


class Transaccion:
    """Operaciones dentro de una transaccion descartable (ver
    MotorAuditoria.transaccion_descartable)."""

    def __init__(self, cur):
        self.cur = cur

    def scalar(self, sql, params=None):
        self.cur.execute(sql, params)
        return self.cur.fetchone()[0]

    def cambiar_estado(self, finding_id, estado):
        self.cur.execute("UPDATE findings SET estado=%s WHERE finding_id=%s", (estado, finding_id))

    def historial(self, finding_id):
        """Filas de la bitacora de un hallazgo, en orden de registro."""
        self.cur.execute(
            "SELECT estado_anterior, estado_nuevo, cambiado_por, cambiado_en "
            "FROM findings_historial WHERE finding_id=%s ORDER BY historial_id;",
            (finding_id,))
        return self.cur.fetchall()

    def como_operador(self):
        """De aca en adelante, la transaccion tiene solo los permisos del operador."""
        self.cur.execute("SET LOCAL ROLE operador_auditoria;")

    def cambio_a_admin_sin_ticket(self):
        """Agrega un incumplimiento A3 que el motor todavia no vio. Devuelve su event_id."""
        return self.scalar(
            "INSERT INTO access_events "
            "(user_id, event_ts, event_type, resource, role_at_event, success) "
            "SELECT user_id, '2026-01-15 10:00', 'role_change', 'erp_finanzas', 'admin', true "
            "FROM users WHERE status='activo' ORDER BY user_id LIMIT 1 RETURNING event_id;")

    def bloqueada(self, sql, params=None):
        """True solo si un trigger rechazo la operacion (RAISE EXCEPTION)."""
        return self._rechazada(errors.RaiseException, sql, params)

    def viola_restriccion(self, sql, params=None):
        """True solo si un CHECK de la tabla rechazo la fila."""
        return self._rechazada(errors.CheckViolation, sql, params)

    def falta_un_dato(self, sql, params=None):
        """True solo si la base rechazo la fila porque falta un dato obligatorio."""
        return self._rechazada(errors.NotNullViolation, sql, params)

    def sin_permiso(self, sql, params=None):
        """True solo si la base rechazo la operacion por falta de permisos."""
        return self._rechazada(errors.InsufficientPrivilege, sql, params)

    def _rechazada(self, motivo, sql, params):
        """True solo si la operacion fallo por ese motivo.

        Usa un SAVEPOINT: si se rechaza, se vuelve a ese punto y la
        transaccion sigue usable para la siguiente comprobacion. Cualquier
        otro error se propaga (el test falla, no da un verde falso).
        """
        self.cur.execute("SAVEPOINT intento;")
        try:
            self.cur.execute(sql, params)
        except motivo:
            self.cur.execute("ROLLBACK TO SAVEPOINT intento;")
            return True
        self.cur.execute("RELEASE SAVEPOINT intento;")
        return False
