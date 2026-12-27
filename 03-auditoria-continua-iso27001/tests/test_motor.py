# ============================================================
# tests/test_motor.py  -  Tests del motor de deteccion (ISO-29)
# ------------------------------------------------------------
# Validan las dos promesas del proyecto:
#   1) el motor detecta TODOS los casos inyectados (sin falsos negativos),
#   2) y NO marca el ruido legitimo (sin falsos positivos).
# Ademas: conteos por anomalia, idempotencia, inmutabilidad de findings,
# bitacora de cambios de estado, carga de hallazgos a mano, permisos del
# operador, zona horaria, actividad de ex empleados (A1/A6), eventos fallidos
# (A2/A3/A4), intentos rechazados (A5/A6), y control ISO y severidad de cada regla.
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
from generador.config import REGLAS_DETECCION
from motor_auditoria import MotorAuditoria, url_base_de_tests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MOTOR_SQL = PROJECT_ROOT / "db" / "motor"
INIT_SQL = PROJECT_ROOT / "db" / "init"
ESPERADO_POR_CODIGO = {"A1": 4, "A2": 5, "A3": 3, "A4": 4, "A5": 3, "A6": 3}

# El control ISO y la severidad que se decidieron para cada regla (tabla del README).
# Se escriben de nuevo aca, sin leerlos del motor: si se copiaran de ahi, un cambio
# por error se compararia contra si mismo y el test pasaria igual.
CRITERIO_POR_CODIGO = {
    "A1": ("A.5.18", "Alta"),
    "A2": ("A.8.16", "Media"),
    "A3": ("A.8.2", "Critica"),
    "A4": ("A.5.3", "Alta"),
    "A5": ("A.8.2", "Alta"),
    "A6": ("A.5.18", "Alta"),
}

# "nosec B608" le dice a bandit que ese aviso ya se reviso: el texto que se pega
# en la consulta es fijo y esta en este archivo. Los datos van aparte, con %s.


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
    # No se le escapa ningun caso inyectado
    assert motor.falsos_negativos() == 0


def test_motor_sin_falsos_positivos(motor):
    # No marca ninguno de los casos de ruido legitimo
    assert motor.falsos_positivos() == 0


def test_conteo_por_anomalia(motor):
    assert motor.findings_por_codigo() == ESPERADO_POR_CODIGO


def test_total_coincide_con_ground_truth(motor):
    assert motor.total_findings() == 22
    assert motor.total_expected() == 22


def test_cada_hallazgo_lleva_el_control_y_la_severidad_de_su_regla(motor):
    # Se miran todos los hallazgos: uno solo distinto suma una fila y falla.
    with motor.transaccion_descartable() as tx:
        tx.cur.execute("SELECT DISTINCT anomaly_code, control_iso, severidad FROM findings;")
        encontrado = set(tx.cur.fetchall())
    assert encontrado == {(codigo, *criterio) for codigo, criterio in CRITERIO_POR_CODIGO.items()}


def test_el_criterio_es_el_mismo_en_todo_el_proyecto(motor):
    # El control se repite en el reporte de la corrida, y los dos datos, en el contrato
    # de las reglas (generador/config.py). Si se cambia uno solo, se contradicen.
    with motor.transaccion_descartable() as tx:
        tx.cur.execute("SELECT anomalia, control_iso FROM ejecutar_auditoria();")
        reporte = dict(tx.cur.fetchall())
    assert reporte == {codigo: control for codigo, (control, _) in CRITERIO_POR_CODIGO.items()}
    assert CRITERIO_POR_CODIGO == {codigo: (regla["control_iso"], regla["severidad"])
                                   for codigo, regla in REGLAS_DETECCION.items()}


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


@pytest.mark.parametrize("operacion", [
    "UPDATE findings SET severidad='Baja' WHERE anomaly_code='A3'",
    "UPDATE findings SET control_iso='A.5.1'",
    "UPDATE findings SET detected_at='2020-01-01'",
    "TRUNCATE findings CASCADE",
])
def test_los_triggers_frenan_tambien_al_duenio(motor, operacion):
    # El duenio tiene permiso para todo esto: lo que lo frena es el trigger.
    with motor.transaccion_descartable() as tx:
        assert tx.bloqueada(operacion)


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


# El ataque: cada sesion elige su zona horaria. Con +167 horas, la base anotaba
# el hallazgo y el cambio de estado con una fecha de la semana siguiente.
@pytest.mark.parametrize("zona", ["+167", "-167", "UTC"])
def test_la_zona_horaria_de_la_sesion_no_cambia_las_fechas(motor, zona):
    # Entre el comienzo de la transaccion y este momento, en hora argentina.
    fecha_correcta = ("BETWEEN (now() AT TIME ZONE 'America/Argentina/Buenos_Aires') "
                      "AND (clock_timestamp() AT TIME ZONE 'America/Argentina/Buenos_Aires')")
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        tx.como_operador()
        tx.cur.execute("SET LOCAL TIME ZONE %s;", (zona,))
        tx.cur.execute("SELECT * FROM ejecutar_auditoria();")
        fid = tx.scalar("SELECT finding_id FROM findings WHERE event_id=%s;", (evento,))
        assert tx.scalar(f"SELECT detected_at {fecha_correcta} FROM findings "  # nosec B608
                         "WHERE finding_id=%s;", (fid,))
        tx.cambiar_estado(fid, "en_revision")
        assert tx.scalar(f"SELECT cambiado_en {fecha_correcta} FROM findings_historial "  # nosec B608
                         "WHERE finding_id=%s;", (fid,))


def test_un_hallazgo_a_mano_no_puede_usar_la_hora_de_otra_zona(motor):
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        tx.cur.execute("SET LOCAL TIME ZONE '+167';")
        assert tx.bloqueada(
            "INSERT INTO findings "
            "(event_id, anomaly_code, control_iso, severidad, evidencia, detected_at) "
            "VALUES (%s, 'A3', 'A.8.2', 'Critica', 'x', now());", (evento,))


# El ataque: now() es la hora en que empezo la transaccion. Quien la abria a las
# 14 y cerraba el hallazgo a las 15 quedaba registrado a las 14. La espera va en
# el mismo envio que la operacion: asi tampoco alcanza con statement_timestamp().
ESPERA = "SELECT pg_sleep(0.5); "
PASO_LA_ESPERA = (">= now() AT TIME ZONE 'America/Argentina/Buenos_Aires' "
                  "+ interval '0.5 seconds'")


def test_la_bitacora_guarda_la_hora_real_del_cambio(motor):
    fid = motor.un_finding_id()
    with motor.transaccion_descartable() as tx:
        tx.como_operador()
        tx.cur.execute(ESPERA + "UPDATE findings SET estado='cerrado' "  # nosec B608
                       "WHERE finding_id=%s;", (fid,))
        assert tx.scalar(f"SELECT cambiado_en {PASO_LA_ESPERA} FROM findings_historial "  # nosec B608
                         "WHERE finding_id=%s;", (fid,))


def test_el_hallazgo_guarda_la_hora_real_de_la_deteccion(motor):
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        tx.como_operador()
        tx.cur.execute(ESPERA + "SELECT * FROM ejecutar_auditoria();")  # nosec B608
        assert tx.scalar(f"SELECT detected_at {PASO_LA_ESPERA} FROM findings "  # nosec B608
                         "WHERE event_id=%s;", (evento,))


def test_la_fecha_de_un_hallazgo_no_se_puede_elegir(motor):
    # Ni siquiera la del comienzo de la transaccion, que antes se aceptaba.
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        assert tx.bloqueada(
            "INSERT INTO findings "
            "(event_id, anomaly_code, control_iso, severidad, evidencia, detected_at) "
            "VALUES (%s, 'A3', 'A.8.2', 'Critica', 'x', "
            "now() AT TIME ZONE 'America/Argentina/Buenos_Aires');", (evento,))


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


def test_el_operador_no_puede_cargar_un_hallazgo_eligiendo_su_numero(motor):
    # Sin el numero, al operador lo frena el contador que lo asigna, que tampoco puede
    # usar: el test anterior pasaria aunque alguien le diera permiso para cargar
    # hallazgos. Con el numero escrito a mano, lo unico que lo frena es ese permiso.
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        numero = tx.scalar("SELECT max(finding_id) + 1000 FROM findings;")
        tx.como_operador()
        assert tx.sin_permiso(
            "INSERT INTO findings "
            "(finding_id, event_id, anomaly_code, control_iso, severidad, evidencia) "
            "VALUES (%s, %s, 'A3', 'A.8.2', 'Baja', 'Cambio autorizado');", (numero, evento))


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


def test_el_operador_solo_puede_ejecutar_el_motor_completo(motor):
    # Las reglas sueltas fallarian igual, por falta de permiso sobre las tablas,
    # pero no tiene por que poder llamarlas. Se buscan por nombre: una regla
    # nueva que quede abierta hace fallar este test.
    with motor.transaccion_descartable() as tx:
        tx.cur.execute(
            "SELECT proname, has_function_privilege('operador_auditoria', oid, 'EXECUTE') "
            "FROM pg_proc WHERE pronamespace='public'::regnamespace "
            "AND (proname LIKE 'detectar%' OR proname='ejecutar_auditoria');")
        permisos = dict(tx.cur.fetchall())
    assert len(permisos) == 7
    assert [f for f, puede in permisos.items() if puede] == ["ejecutar_auditoria"]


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
])
def test_a3_eventos_fallidos(motor, descripcion, eventos, esperado):
    assert motor.detectar_con_eventos("detectar_a3", eventos) == esperado, descripcion


# Un ticket sin ninguna letra ni numero no identifica nada. Un tabulador o un guion
# alcanzaban para que el cambio pareciera aprobado.
@pytest.mark.parametrize("ticket, sin_ticket", [
    (None, 1), ("", 1), ("   ", 1), ("\t", 1), ("\n", 1), ("\u00a0", 1), ("-", 1), ("...", 1),
    ("TCK-1234", 0), (" TCK-1234 ", 0), ("7", 0),
])
def test_a3_y_a5_un_ticket_tiene_que_decir_algo(motor, ticket, sin_ticket):
    cambio = {"event_type": "role_change", "role_at_event": "admin", "approval_ticket_id": ticket}
    assert motor.detectar_con_eventos("detectar_a3", [{**cambio, "success": True}]) == sin_ticket
    assert motor.detectar_con_eventos("detectar_a5", [{**cambio, "success": False}]) == sin_ticket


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


# --- actividad de un ex empleado: no solo los ingresos ----------------------
# Una persona dada de baja no deberia poder hacer nada. Cada accion se prueba
# exitosa (A1) y rechazada (A6).
IP_BATCH = "10.10.0.77"


@pytest.mark.parametrize("descripcion, evento, es_hallazgo", [
    ("ingresa (control positivo)", {"event_type": "login"}, 1),
    ("aprueba una operacion", {"event_type": "approve_record"}, 1),
    ("crea una operacion", {"event_type": "create_record"}, 1),
    ("pasa a admin, aunque informe un ticket",
     {**INTENTO_ADMIN, "approval_ticket_id": "TCK-1234"}, 1),
    ("aprueba desde la red de procesos", {"event_type": "approve_record", "source_ip": IP_BATCH}, 1),
    ("ingresa desde la red de procesos: es un servicio", {"event_type": "login", "source_ip": IP_BATCH}, 0),
    ("lo mismo, con la IP escrita con su mascara",
     {"event_type": "login", "source_ip": IP_BATCH + "/24"}, 0),
    ("lo mismo, con una mascara mas ancha que la red",
     {"event_type": "login", "source_ip": IP_BATCH + "/16"}, 0),
    ("se cierra su sesion: no es una accion de la persona", {"event_type": "logout"}, 0),
])
def test_a1_y_a6_toda_accion_de_un_ex_empleado(motor, descripcion, evento, es_hallazgo):
    exitoso, rechazado = {**evento, "success": True}, {**evento, "success": False}
    assert motor.detectar_con_eventos("detectar_a1", [exitoso], "baja") == es_hallazgo, descripcion
    assert motor.detectar_con_eventos("detectar_a6", [rechazado], "baja") == es_hallazgo, descripcion
    # Cada hallazgo en una sola regla, y nunca para un empleado activo
    assert motor.detectar_con_eventos("detectar_a1", [rechazado], "baja") == 0, descripcion
    assert motor.detectar_con_eventos("detectar_a6", [exitoso], "baja") == 0, descripcion
    assert motor.detectar_con_eventos("detectar_a1", [exitoso], "activo") == 0, descripcion
    assert motor.detectar_con_eventos("detectar_a6", [rechazado], "activo") == 0, descripcion


def test_la_evidencia_dice_que_hizo_el_ex_empleado(motor):
    with motor.transaccion_descartable() as tx:
        evento = tx.scalar(
            "INSERT INTO access_events (user_id, event_ts, event_type, resource, "
            "transaction_id, role_at_event, success) "
            "SELECT user_id, termination_date + 1, 'approve_record', 'erp_finanzas', 4321, role, true "
            "FROM users WHERE status='baja' ORDER BY user_id LIMIT 1 RETURNING event_id;")
        tx.cur.execute("SELECT detectar_a1();")
        evidencia = tx.scalar("SELECT evidencia FROM findings WHERE event_id=%s;", (evento,))
    assert "aprobo la transaccion 4321" in evidencia
    assert evidencia.endswith("desde IP no registrada")


# --- ingresos fuera de horario: personas y procesos automaticos -------------
def evidencia_a2(tx, momento, ip, success=True):
    """Carga un ingreso de alguien que no es de IT. Devuelve la evidencia, o None."""
    evento = tx.scalar(
        "INSERT INTO access_events (user_id, event_ts, event_type, resource, "
        "role_at_event, source_ip, success) "
        "SELECT user_id, %s, 'login', 'erp_finanzas', role, %s, %s "
        "FROM users WHERE status='activo' AND department <> 'IT' "
        "ORDER BY user_id LIMIT 1 RETURNING event_id;", (momento, ip, success))
    tx.cur.execute("SELECT detectar_a2();")
    return tx.scalar("SELECT max(evidencia) FROM findings "
                     "WHERE event_id=%s AND anomaly_code='A2';", (evento,))


# Ingresos iguales, un martes a las 03:00. Solo cambia la IP.
@pytest.mark.parametrize("descripcion, ip, esperado", [
    ("desde la oficina: es hallazgo", "192.168.10.50", True),
    ("desde la red de procesos automaticos: no es hallazgo", IP_BATCH, False),
    ("lo mismo, con la IP escrita con su mascara", IP_BATCH + "/24", False),
    ("lo mismo, con una mascara mas ancha que la red", IP_BATCH + "/16", False),
    ("otra red, con una mascara que abarca a las dos: es hallazgo", "10.10.1.77/16", True),
    ("sin IP registrada: es hallazgo, pudo ser una persona", None, True),
])
def test_a2_ingreso_de_madrugada_segun_la_ip(motor, descripcion, ip, esperado):
    with motor.transaccion_descartable() as tx:
        evidencia = evidencia_a2(tx, "2026-01-13 03:00", ip)
    assert (evidencia is not None) == esperado, descripcion


# Los bordes de la regla, y que la evidencia no llame "nocturno" a un ingreso de las 07:59.
@pytest.mark.parametrize("momento, motivo", [
    ("2026-01-13 05:59:59", "horario nocturno"),
    ("2026-01-13 06:00:00", "antes de las 08:00"),
    ("2026-01-13 07:59:59", "antes de las 08:00"),
    ("2026-01-13 08:00:00", None),
    ("2026-01-13 18:14:59", None),
    ("2026-01-13 18:15:00", "desde las 18:15"),
    ("2026-01-13 19:59:59", "desde las 18:15"),
    ("2026-01-13 20:00:00", "horario nocturno"),
    ("2026-01-17 10:00:00", "fin de semana"),
])
def test_a2_bordes_del_horario_y_motivo(motor, momento, motivo):
    with motor.transaccion_descartable() as tx:
        evidencia = evidencia_a2(tx, momento, "192.168.10.50")
    assert evidencia is None if motivo is None else (evidencia or "").endswith(f"({motivo})")


# Quien se equivoca de clave a la madrugada no entro. Cada caso va con su control
# positivo: el mismo ingreso, exitoso, si es hallazgo.
@pytest.mark.parametrize("momento", ["2026-01-13 03:00", "2026-01-13 18:15", "2026-01-17 10:00"])
@pytest.mark.parametrize("success", [False, True])
def test_a2_un_ingreso_fallido_no_es_un_ingreso(motor, momento, success):
    with motor.transaccion_descartable() as tx:
        evidencia = evidencia_a2(tx, momento, "192.168.10.50", success)
    assert (evidencia is not None) == success


# --- operaciones sin numero de transaccion ----------------------------------
# A4 compara creador y aprobador por transaccion: sin el numero, no veia nada.
@pytest.mark.parametrize("tipo", ["create_record", "approve_record"])
def test_una_operacion_no_se_carga_sin_numero_de_transaccion(motor, tipo):
    alta = ("INSERT INTO access_events (user_id, event_ts, event_type, resource, "
            "transaction_id, role_at_event, success) "
            "SELECT min(user_id), '2026-01-15', %s, 'erp_finanzas', %s, 'supervisor', true FROM users;")
    with motor.transaccion_descartable() as tx:
        assert tx.viola_restriccion(alta, (tipo, None))
        assert not tx.viola_restriccion(alta, (tipo, 4321))   # control positivo


# --- datos que no se pueden suponer -----------------------------------------
def test_un_evento_no_se_carga_sin_decir_si_salio_bien(motor):
    # La base completaba "exitoso": un intento rechazado pasaba por incumplimiento.
    alta = ("INSERT INTO access_events (user_id, event_ts, event_type, resource, "
            "role_at_event{}) SELECT min(user_id), '2026-01-15', 'login', 'erp_finanzas', "
            "'empleado'{} FROM users;")
    with motor.transaccion_descartable() as tx:
        assert tx.falta_un_dato(alta.format("", ""))
        assert not tx.falta_un_dato(alta.format(", success", ", false"))   # control positivo


# Con el motor completo o con una regla suelta, que el duenio de la base puede correr.
@pytest.mark.parametrize("corrida", ["SELECT * FROM ejecutar_auditoria();", "SELECT detectar_a3();"])
def test_la_evidencia_escribe_la_fecha_siempre_igual(motor, corrida):
    # Cada sesion elige como ve las fechas: 15/01 y 01/15 quedaban en la evidencia,
    # que despues no se puede corregir.
    with motor.transaccion_descartable() as tx:
        evento = tx.cambio_a_admin_sin_ticket()
        tx.cur.execute("SET LOCAL datestyle = 'SQL, DMY';")
        tx.cur.execute(corrida)
        evidencia = tx.scalar("SELECT evidencia FROM findings WHERE event_id=%s;", (evento,))
    assert evidencia.endswith("2026-01-15 10:00:00")


def test_todas_las_reglas_fijan_el_formato_de_la_fecha(motor):
    # Se buscan por nombre: una regla nueva sin fijarlo hace fallar este test.
    with motor.transaccion_descartable() as tx:
        tx.cur.execute("SELECT proname, proconfig FROM pg_proc "
                       "WHERE proname LIKE 'detectar_a%' OR proname = 'ejecutar_auditoria';")
        reglas = dict(tx.cur.fetchall())
    assert len(reglas) == 7
    assert [r for r, ajustes in reglas.items() if "DateStyle=iso, dmy" not in (ajustes or [])] == []
