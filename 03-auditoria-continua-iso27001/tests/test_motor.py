# ============================================================
# tests/test_motor.py  -  Tests del motor de deteccion (ISO-29)
# ------------------------------------------------------------
# Validan las dos promesas del proyecto:
#   1) el motor detecta TODAS las violaciones reales (sin falsos negativos),
#   2) y NO marca el ruido legitimo (sin falsos positivos).
# Ademas: conteos por anomalia, idempotencia, inmutabilidad de findings,
# bitacora de cambios de estado y tratamiento de eventos fallidos (A3/A4).
#
# Como correrlos (desde la carpeta del proyecto, con el venv activo):
#       .venv\Scripts\python.exe -m pytest -v
# ============================================================
import subprocess
import sys
from pathlib import Path

import pytest

from motor_auditoria import MotorAuditoria

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MOTOR_SQL = PROJECT_ROOT / "db" / "motor"
INIT_SQL = PROJECT_ROOT / "db" / "init"
ESPERADO_POR_CODIGO = {"A1": 4, "A2": 5, "A3": 3, "A4": 4}


@pytest.fixture(scope="session")
def motor():
    """Prepara un escenario limpio una sola vez para todos los tests:
    1) regenera los datos sinteticos (el generador deja findings vacia),
    2) asegura las funciones del motor cargadas,
    3) corre la auditoria completa una vez.
    """
    # 1) datos frescos y reproducibles (semilla fija dentro del generador)
    subprocess.run([sys.executable, "-m", "generador"], cwd=PROJECT_ROOT, check=True)

    m = MotorAuditoria()

    # 2) bitacora de estados (idempotente) + las 4 funciones + la orquestadora
    m.cargar_sql(INIT_SQL / "03_findings_historial.sql")
    for archivo in ("10_fn_detectar_a1", "11_fn_detectar_a2",
                    "12_fn_detectar_a3", "13_fn_detectar_a4",
                    "20_sp_ejecutar_auditoria"):
        m.cargar_sql(MOTOR_SQL / f"{archivo}.sql")

    # 3) correr el motor
    m.ejecutar()

    yield m
    m.cerrar()


def test_motor_sin_falsos_negativos(motor):
    # No se le escapa ninguna violacion real
    assert motor.falsos_negativos() == 0


def test_motor_sin_falsos_positivos(motor):
    # No marca ninguno de los casos de ruido legitimo
    assert motor.falsos_positivos() == 0


def test_conteo_por_anomalia(motor):
    assert motor.findings_por_codigo() == ESPERADO_POR_CODIGO


def test_total_coincide_con_ground_truth(motor):
    assert motor.total_findings() == 16
    assert motor.total_expected() == 16


def test_motor_es_idempotente(motor):
    # Correr la auditoria de nuevo no debe sumar hallazgos
    nuevos = motor.ejecutar()
    assert nuevos == {"A1": 0, "A2": 0, "A3": 0, "A4": 0}


def test_finding_no_se_puede_borrar(motor):
    # El trigger de inmutabilidad debe impedir el DELETE
    assert motor.borrar_bloqueado(motor.un_finding_id()) is True


def test_evidencia_es_inmutable(motor):
    # El trigger debe impedir alterar la evidencia
    assert motor.modificar_evidencia_bloqueado(motor.un_finding_id()) is True


# --- bitacora de cambios de estado ------------------------------------------
# Se prueban en transacciones que se deshacen: no alteran los estados que
# muestra Power BI.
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
