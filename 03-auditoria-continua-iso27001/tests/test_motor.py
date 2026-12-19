# ============================================================
# tests/test_motor.py  -  Tests del motor de deteccion (ISO-29)
# ------------------------------------------------------------
# Validan las dos promesas del proyecto:
#   1) el motor detecta TODAS las violaciones reales (sin falsos negativos),
#   2) y NO marca el ruido legitimo (sin falsos positivos).
# Ademas: conteos por anomalia, idempotencia, inmutabilidad de findings,
# bitacora de cambios de estado, carga de hallazgos a mano, permisos del
# operador, eventos fallidos (A3/A4) e intentos rechazados (A5/A6).
#
# Como correrlos (desde la carpeta del proyecto, con el venv activo):
#       .venv\Scripts\python.exe -m pytest -v
# Usan su propia base (la de DATABASE_URL con el sufijo _test): nunca tocan
# los datos que lee Power BI.
# ============================================================
import os
import subprocess
import sys
from pathlib import Path

import pytest
from psycopg2.extensions import parse_dsn

from generador.__main__ import cargar_dataset
from motor_auditoria import MotorAuditoria, url_base_de_tests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MOTOR_SQL = PROJECT_ROOT / "db" / "motor"
INIT_SQL = PROJECT_ROOT / "db" / "init"
ESPERADO_POR_CODIGO = {"A1": 4, "A2": 5, "A3": 3, "A4": 4, "A5": 3, "A6": 3}


@pytest.fixture(scope="session")
def motor():
    """Prepara un escenario limpio una sola vez para todos los tests:
    1) actualiza el esquema (scripts idempotentes de db/init),
    2) regenera los datos sinteticos (el generador deja findings vacia),
    3) asegura las funciones del motor cargadas,
    4) corre la auditoria completa una vez.
    """
    url = url_base_de_tests()
    m = MotorAuditoria(url)

    # 1) esquema al dia: una base creada con una version anterior recibe
    #    los cambios (por ejemplo, los codigos A5/A6) antes de generar datos
    for archivo in ("01_schema", "02_findings", "03_findings_historial"):
        m.cargar_sql(INIT_SQL / f"{archivo}.sql")

    # 2) datos frescos y reproducibles (semilla fija dentro del generador)
    subprocess.run([sys.executable, "-m", "generador"], cwd=PROJECT_ROOT, check=True,
                   env={**os.environ, "DATABASE_URL": url})

    # 3) las 6 funciones de deteccion, la orquestadora, las vistas y los permisos
    for archivo in ("10_fn_detectar_a1", "11_fn_detectar_a2",
                    "12_fn_detectar_a3", "13_fn_detectar_a4",
                    "14_fn_detectar_a5", "15_fn_detectar_a6",
                    "20_sp_ejecutar_auditoria", "30_vistas_powerbi",
                    "40_rol_operador"):
        m.cargar_sql(MOTOR_SQL / f"{archivo}.sql")

    # 4) correr el motor
    m.ejecutar()

    yield m
    m.cerrar()


def test_los_tests_no_usan_la_base_de_power_bi(motor):
    principal = parse_dsn(os.environ["DATABASE_URL"])["dbname"]
    with motor.transaccion_descartable() as tx:
        assert tx.scalar("SELECT current_database();") == principal + "_test"


@pytest.mark.parametrize("semilla", range(20))
def test_el_motor_acierta_con_cualquier_semilla(motor, semilla):
    # Otro dataset, en una transaccion que se deshace: el de la semilla 42
    # queda intacto para el resto de los tests.
    with motor.transaccion_descartable() as tx:
        cargar_dataset(tx.cur, semilla)
        tx.cur.execute("SELECT * FROM ejecutar_auditoria();")
        tx.cur.execute("SELECT event_id, anomaly_code FROM expected_findings;")
        esperados = set(tx.cur.fetchall())
        tx.cur.execute("SELECT event_id, anomaly_code FROM findings;")
        assert set(tx.cur.fetchall()) == esperados
        assert len(esperados) == sum(ESPERADO_POR_CODIGO.values())


def test_motor_sin_falsos_negativos(motor):
    # No se le escapa ninguna violacion real
    assert motor.falsos_negativos() == 0


def test_motor_sin_falsos_positivos(motor):
    # No marca ninguno de los casos de ruido legitimo
    assert motor.falsos_positivos() == 0


def test_conteo_por_anomalia(motor):
    assert motor.findings_por_codigo() == ESPERADO_POR_CODIGO


def test_total_coincide_con_ground_truth(motor):
    assert motor.total_findings() == 22
    assert motor.total_expected() == 22


def test_motor_es_idempotente(motor):
    # Correr la auditoria de nuevo no debe sumar hallazgos
    nuevos = motor.ejecutar()
    assert nuevos == {codigo: 0 for codigo in ESPERADO_POR_CODIGO}


def test_finding_no_se_puede_borrar(motor):
    # El trigger de inmutabilidad debe impedir el DELETE
    assert motor.borrar_bloqueado(motor.un_finding_id()) is True


def test_evidencia_es_inmutable(motor):
    # El trigger debe impedir alterar la evidencia
    assert motor.modificar_evidencia_bloqueado(motor.un_finding_id()) is True


# --- bitacora de cambios de estado ------------------------------------------
# Se prueban en transacciones que se deshacen: no alteran los demas tests.
def test_cambio_de_estado_queda_registrado(motor):
    # Quien cambio el estado, cuando, y de que estado a cual
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        usuario = tx.scalar("SELECT current_user;")
        tx.cambiar_estado(fid, "en_revision")
        tx.cambiar_estado(fid, "falso_positivo")
        historial = tx.historial(fid)
    assert [(h[0], h[1]) for h in historial] == [
        ("abierto", "en_revision"), ("en_revision", "falso_positivo")]
    assert all(h[2] == usuario and h[3] is not None for h in historial)


def test_mismo_estado_no_genera_registro(motor):
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        tx.cambiar_estado(fid, "abierto")   # ya estaba abierto
        assert tx.historial(fid) == []


def test_bitacora_no_se_puede_borrar_ni_editar(motor):
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        tx.cambiar_estado(fid, "cerrado")
        assert len(tx.historial(fid)) == 1
        assert tx.bloqueada("DELETE FROM findings_historial WHERE finding_id=%s", (fid,))
        assert tx.bloqueada("UPDATE findings_historial SET cambiado_por='otro' "
                            "WHERE finding_id=%s", (fid,))
        assert tx.bloqueada("TRUNCATE findings_historial;")
        assert len(tx.historial(fid)) == 1   # el registro sigue intacto


def test_bitacora_no_acepta_registros_a_mano(motor):
    # Un registro falso (otro usuario, otra fecha) ensuciaria la evidencia:
    # las filas solo pueden venir de un cambio de estado real.
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        assert tx.bloqueada(
            "INSERT INTO findings_historial "
            "(finding_id, estado_anterior, estado_nuevo, cambiado_por, cambiado_en) "
            "VALUES (%s, 'abierto', 'cerrado', 'otra_persona', '2020-01-01');", (fid,))
        assert tx.historial(fid) == []
        tx.cambiar_estado(fid, "cerrado")    # el cambio real si se registra
        assert len(tx.historial(fid)) == 1


# --- hallazgos cargados a mano ----------------------------------------------
# El ataque: cargar un hallazgo falso ANTES de que corra el motor. Como un evento
# no se marca dos veces con el mismo codigo, el falso tapaba al verdadero.
HALLAZGO_A_MANO = ("INSERT INTO findings "
                   "(event_id, anomaly_code, control_iso, severidad, evidencia, estado) "
                   "VALUES (%s, 'A3', 'A.8.2', 'Baja', 'Cambio autorizado', %s);")


@pytest.mark.parametrize("estado", ["en_revision", "cerrado", "falso_positivo"])
def test_un_hallazgo_solo_puede_nacer_abierto(motor, estado):
    # Vale tambien para el duenio de la tabla: nacer cerrado no deja rastro en
    # la bitacora, que solo registra cambios.
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        assert tx.bloqueada(HALLAZGO_A_MANO, (evento, estado))


def test_un_hallazgo_no_puede_nacer_con_otra_fecha(motor):
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        assert tx.bloqueada(
            "INSERT INTO findings "
            "(event_id, anomaly_code, control_iso, severidad, evidencia, detected_at) "
            "VALUES (%s, 'A3', 'A.8.2', 'Critica', 'x', '2020-01-01');", (evento,))


def test_el_operador_no_puede_tapar_un_incumplimiento(motor):
    # El ataque completo, con los permisos de quien opera el motor.
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        tx.como_operador()
        assert tx.sin_permiso(HALLAZGO_A_MANO, (evento, "abierto"))
        tx.cur.execute("SELECT * FROM ejecutar_auditoria();")
        tx.cur.execute("SELECT anomaly_code, severidad, estado FROM findings "
                       "WHERE event_id=%s;", (evento,))
        assert tx.cur.fetchall() == [("A3", "Critica", "abierto")]


def test_el_operador_puede_hacer_su_trabajo(motor):
    # Control positivo: los permisos no le impiden ver ni tratar los hallazgos.
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        tx.como_operador()
        assert tx.scalar("SELECT count(*) FROM vw_detalle_hallazgos;") == 22
        assert tx.scalar("SELECT sum(total_hallazgos) FROM vw_resumen_ejecutivo;") == 22
        tx.cambiar_estado(fid, "en_revision")
        assert [h[:2] for h in tx.historial(fid)] == [("abierto", "en_revision")]


@pytest.mark.parametrize("operacion", [
    "UPDATE findings SET severidad='Baja'",
    "UPDATE findings SET evidencia='otra'",
    "DELETE FROM findings",
    "TRUNCATE findings CASCADE",
    "ALTER TABLE findings DISABLE TRIGGER USER",
    "INSERT INTO findings_historial (finding_id, estado_anterior, estado_nuevo) "
    "SELECT finding_id, 'abierto', 'cerrado' FROM findings LIMIT 1",
    "UPDATE access_events SET approval_ticket_id='TCK-1'",
    "SELECT * FROM expected_findings",
    "SELECT detectar_a3()",
])
def test_el_operador_no_tiene_otros_permisos(motor, operacion):
    with motor.transaccion_descartable() as tx:
        tx.como_operador()
        assert tx.sin_permiso(operacion)


def test_la_bitacora_registra_a_la_persona_que_entro(motor):
    # El trigger escribe con los permisos del duenio: sin cuidado, todos los
    # cambios figurarian a nombre de 'auditor'.
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        if not tx.scalar("SELECT rolsuper FROM pg_roles WHERE rolname=current_user;"):
            pytest.skip("hace falta un administrador para entrar como otra persona")
        tx.cur.execute("CREATE ROLE persona_de_prueba LOGIN IN ROLE operador_auditoria;")
        tx.cur.execute("SET LOCAL SESSION AUTHORIZATION persona_de_prueba;")
        tx.cambiar_estado(fid, "cerrado")
        assert [h[2] for h in tx.historial(fid)] == ["persona_de_prueba"]


# --- eventos fallidos: un intento rechazado no es una violacion consumada ---
# Cada caso va con su control positivo (el mismo evento, exitoso) para probar
# que la regla distingue los dos casos y no "pasa" porque no detecta nada.
# Se corren en transacciones que se deshacen: no alteran la base.
@pytest.mark.parametrize("descripcion, eventos, esperado", [
    ("cambio a admin sin ticket, fallido",
     [{"event_type": "role_change", "role_at_event": "admin", "success": False}], 0),
    ("cambio a admin sin ticket, exitoso (control positivo)",
     [{"event_type": "role_change", "role_at_event": "admin", "success": True}], 1),
    ("cambio a admin con ticket en blanco: cuenta como sin ticket",
     [{"event_type": "role_change", "role_at_event": "admin",
       "approval_ticket_id": "   ", "success": True}], 1),
])
def test_a3_eventos_fallidos_y_ticket_en_blanco(motor, descripcion, eventos, esperado):
    assert motor.detectar_con_eventos("detectar_a3", eventos) == esperado, descripcion


@pytest.mark.parametrize("descripcion, eventos, esperado", [
    ("crea y aprueba su propia transaccion, la aprobacion falla",
     [{"event_type": "create_record", "success": True},
      {"event_type": "approve_record", "success": False}], 0),
    ("crea y aprueba su propia transaccion, la creacion falla",
     [{"event_type": "create_record", "success": False},
      {"event_type": "approve_record", "success": True}], 0),
    ("crea y aprueba su propia transaccion, ambas exitosas (control positivo)",
     [{"event_type": "create_record", "success": True},
      {"event_type": "approve_record", "success": True}], 1),
])
def test_a4_eventos_fallidos(motor, descripcion, eventos, esperado):
    assert motor.detectar_con_eventos("detectar_a4", eventos) == esperado, descripcion


# --- intentos rechazados: el control funciono, pero se registra el intento --
# Cada intento se prueba contra las dos reglas: no es un incumplimiento
# consumado (A3/A1) pero si un intento a investigar (A5/A6).
INTENTO_ADMIN = {"event_type": "role_change", "role_at_event": "admin"}


@pytest.mark.parametrize("descripcion, evento, a3, a5", [
    ("intento rechazado de pasar a admin sin ticket",
     {**INTENTO_ADMIN, "success": False}, 0, 1),
    ("intento rechazado con ticket en blanco",
     {**INTENTO_ADMIN, "approval_ticket_id": " ", "success": False}, 0, 1),
    ("intento rechazado CON ticket: falla tecnica, no intento indebido",
     {**INTENTO_ADMIN, "approval_ticket_id": "TCK-1234", "success": False}, 0, 0),
    ("cambio a admin sin ticket que SI ocurrio: es A3, no A5",
     {**INTENTO_ADMIN, "success": True}, 1, 0),
])
def test_a5_separa_intento_de_incumplimiento(motor, descripcion, evento, a3, a5):
    assert motor.detectar_con_eventos("detectar_a3", [evento]) == a3, descripcion
    assert motor.detectar_con_eventos("detectar_a5", [evento]) == a5, descripcion


@pytest.mark.parametrize("descripcion, usuario, success, esperado", [
    ("usuario dado de baja intenta ingresar y es rechazado", "baja", False, 1),
    ("empleado activo escribe mal la clave: no es hallazgo", "activo", False, 0),
    ("usuario dado de baja que SI ingreso: es A1, no A6", "baja", True, 0),
])
def test_a6_intento_de_usuario_dado_de_baja(motor, descripcion, usuario, success, esperado):
    login = [{"event_type": "login", "role_at_event": "empleado", "success": success}]
    assert motor.detectar_con_eventos("detectar_a6", login, usuario) == esperado, descripcion
