# ============================================================
# Generador - Orquestador (python -m generador)
# ------------------------------------------------------------
# Reconstruye el dataset completo de forma reproducible:
#   1) limpia las tablas        4) inyecta A1..A4 con ruido
#   2) genera usuarios          5) inserta todo en PostgreSQL
#   3) genera trafico normal    6) carga expected_findings (ground truth)
#   (4 incluye A5/A6: intentos rechazados)
# Uso:
#   python -m generador            -> genera e inserta en la base (.env)
#   python -m generador --resumen  -> ademas imprime el desglose por anomalia
# ============================================================
import itertools
import random
import sys

from faker import Faker

from . import config, db, usuarios as mod_users, eventos as mod_eventos, anomalias


def generar_usuarios(semilla=config.SEED):
    """Genera los usuarios en memoria (sin tocar la base).

    Devuelve (rng, usuarios). Los user_id aun NO estan asignados: los pone la
    base al insertar, y generar_eventos() los necesita. `rng` sigue la misma
    secuencia aleatoria en los eventos.
    """
    rng = random.Random(semilla)
    fake = Faker("es_ES")
    Faker.seed(semilla)
    return rng, mod_users.generar_usuarios(rng, fake)


def generar_eventos(rng, usuarios):
    """Eventos normales + las 6 anomalias con ruido. tx_seq compartido."""
    tx_seq = itertools.count(1)
    eventos = []
    eventos += mod_eventos.generar_eventos_normales(rng, usuarios, tx_seq)
    eventos += anomalias.inyectar_a1(rng, usuarios)
    eventos += anomalias.inyectar_a2(rng, usuarios)
    eventos += anomalias.inyectar_a3(rng, usuarios)
    eventos += anomalias.inyectar_a4(rng, usuarios, tx_seq)
    # A5 y A6 van al final: asi no alteran la secuencia aleatoria de A1-A4
    # y los hallazgos anteriores salen identicos.
    eventos += anomalias.inyectar_a5(rng, usuarios)
    eventos += anomalias.inyectar_a6(rng, usuarios)
    eventos.sort(key=lambda e: e["event_ts"])  # orden cronologico realista
    mod_eventos.poner_rol_vigente(usuarios, eventos)
    return eventos


def cargar_dataset(cur, semilla=config.SEED):
    """Vacia las tablas y carga el dataset de esa semilla, sin confirmar.

    Quien llama decide si confirma (main) o deshace (los tests).
    Devuelve (usuarios, eventos, cantidad de hallazgos esperados).
    """
    rng, usuarios = generar_usuarios(semilla)
    db.limpiar_tablas(cur)
    db.insertar_usuarios(cur, usuarios)        # asigna user_id
    eventos = generar_eventos(rng, usuarios)   # usa esos user_id
    db.insertar_eventos(cur, eventos)          # asigna event_id
    return usuarios, eventos, db.insertar_expected_findings(cur, eventos)


def main():
    resumen = "--resumen" in sys.argv

    conn = db.get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                usuarios, eventos, n_expected = cargar_dataset(cur)
        # commit automatico al salir del 'with conn'
    finally:
        conn.close()

    n_casos = sum(1 for e in eventos if e.get("anomaly_code"))
    n_intentos = sum(1 for e in eventos if e.get("anomaly_code") in ("A5", "A6"))
    print("Dataset generado e insertado correctamente.")
    print(f"  usuarios           : {len(usuarios)}")
    print(f"  eventos de acceso  : {len(eventos)}")
    print(f"  casos inyectados   : {n_casos}  ({n_casos - n_intentos} incumplimientos y "
          f"{n_intentos} intentos rechazados; expected_findings: {n_expected})")

    if resumen:
        print("\nDesglose de casos por regla (ground truth):")
        for code in config.REGLAS_DETECCION:
            n = sum(1 for e in eventos if e.get("anomaly_code") == code)
            regla = config.REGLAS_DETECCION[code]
            print(f"  {code} [{regla['control_iso']} / {regla['severidad']}]: {n}")


if __name__ == "__main__":
    main()
