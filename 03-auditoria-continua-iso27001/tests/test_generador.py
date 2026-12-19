# ============================================================
# tests/test_generador.py  -  Tests del generador de datos (sin base)
# ------------------------------------------------------------
# Con cualquier semilla, el ruido legitimo tiene que ser legitimo de verdad.
# Se prueban 100 semillas en memoria: no hace falta PostgreSQL.
# ============================================================
import pytest

from generador import config
from generador.__main__ import generar_eventos, generar_usuarios

SEMILLAS = range(100)


@pytest.fixture(scope="module")
def datasets():
    """{semilla: (usuarios por id, eventos)}"""
    resultado = {}
    for semilla in SEMILLAS:
        rng, usuarios = generar_usuarios(semilla)
        for i, u in enumerate(usuarios, 1):
            u["user_id"] = i       # en la corrida real lo asigna la base
        resultado[semilla] = ({u["user_id"]: u for u in usuarios},
                              generar_eventos(rng, usuarios))
    return resultado


def test_ningun_ingreso_legitimo_cae_en_fin_de_semana(datasets):
    # El ultimo dia de una baja podia ser domingo: ese ingreso disparaba A2.
    malos = [(semilla, e["event_ts"]) for semilla, (usuarios, eventos) in datasets.items()
             for e in eventos
             if e["event_type"] == "login" and e["anomaly_code"] is None
             and e["event_ts"].weekday() >= 5
             and usuarios[e["user_id"]]["department"] not in config.DEPARTAMENTOS_24X7]
    assert malos == []


def _pares(eventos):
    """(creacion, aprobacion) de cada transaccion."""
    creadas = {e["transaction_id"]: e for e in eventos if e["event_type"] == "create_record"}
    return [(creadas[e["transaction_id"]], e) for e in eventos
            if e["event_type"] == "approve_record"]


def test_toda_aprobacion_es_posterior_a_la_creacion(datasets):
    for semilla, (_, eventos) in datasets.items():
        pares = _pares(eventos)
        assert pares
        iguales = [c["event_ts"] for c, a in pares
                   if a["event_ts"] <= c["event_ts"] or a["event_ts"].date() != c["event_ts"].date()]
        assert iguales == [], f"semilla {semilla}"


def test_toda_sesion_termina_despues_de_empezar(datasets):
    for semilla, (_, eventos) in datasets.items():
        inicio = {}
        for e in eventos:
            clave = (e["user_id"], e["event_ts"].date(), e["source_ip"])
            if e["event_type"] == "login" and e["success"]:
                inicio[clave] = e["event_ts"]
        cortas = [e["event_ts"] for e in eventos if e["event_type"] == "logout"
                  and e["event_ts"] <= inicio[(e["user_id"], e["event_ts"].date(), e["source_ip"])]]
        assert cortas == [], f"semilla {semilla}"


def test_los_nombres_de_usuario_no_se_repiten_ni_se_pasan_de_largo(monkeypatch):
    # Dos nombres larguisimos que solo se distinguen al final.
    nombres = iter(["a" * 60 + str(i) for i in range(config.N_USUARIOS)])
    monkeypatch.setattr("faker.Faker.name", lambda self: next(nombres), raising=False)
    _, usuarios = generar_usuarios(config.SEED)
    vistos = [u["username"] for u in usuarios]
    assert len(set(vistos)) == len(vistos)
    assert max(map(len, vistos)) <= 50
