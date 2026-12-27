"""
Instala el P6 en una base iso27001_p6 nueva: tablas, reglas, datos inventados y hallazgos.

    python instalar.py

Usa la direccion del .env del P6, con los mismos controles que anotar.py. Solo escribe si
llego a iso27001_p6 y la encontro sin tablas. Todo pasa en una conexion y una transaccion:
si algo falla, no queda nada cargado. La base y los usuarios se crean antes, aparte.

Salida: 0 si la instalo, 2 si no.
"""
import sys

import psycopg2

from anotar import (BASE, CARPETA, CONSULTA, NoVerificado, controlar_resumen, direccion,
                    recalcular)

P3 = CARPETA.parent / "03-auditoria-continua-iso27001"
TURNO = 270016                       # un numero cualquiera, siempre el mismo


def controlar_destino(cur):
    """Le pregunta a la base cual es: el texto de la direccion puede enganiar."""
    cur.execute("SELECT current_database()")
    base = cur.fetchone()[0]
    if base != BASE:
        raise NoVerificado(f"la conexion llego a la base {base} y no a {BASE}")
    # Primero el turno y despues las tablas: si no, dos a la vez la verian vacia.
    cur.execute("SELECT pg_try_advisory_xact_lock(%s)", (TURNO,))
    if not cur.fetchone()[0]:
        raise NoVerificado("hay otra instalacion en curso")
    cur.execute("SELECT count(*) FROM pg_tables "
                "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")
    tablas = cur.fetchone()[0]
    if tablas:
        raise NoVerificado(f"{BASE} ya tiene tablas ({tablas}). Solo se instala en una base vacia")


def cargar(cur):
    # La bitacora va antes que los hallazgos: solo anota lo que pasa desde que esta.
    for carpeta in (P3 / "db" / "init", P3 / "db" / "motor", CARPETA / "db"):
        for archivo in sorted(carpeta.glob("*.sql")):
            cur.execute(archivo.read_text(encoding="utf-8"))
    # El generador del P3 vacia las tablas. Se usa la parte que recibe la conexion ya
    # controlada: corrido por separado, abriria otra con la direccion del P3.
    sys.path.insert(0, str(P3))
    from generador.__main__ import cargar_dataset
    _, accesos, _ = cargar_dataset(cur)
    cur.execute("SELECT * FROM ejecutar_auditoria()")
    return len(accesos)


def controlar_resultado(cur):
    """Con la misma exigencia que anotar.py: rehace las huellas y mira que el resumen cierre."""
    cur.execute(CONSULTA)
    filas = cur.fetchall()
    cur.execute("SELECT control, donde, problema FROM verificar_bitacora()")
    de_la_base = cur.fetchall()
    problemas = (recalcular(filas)[1]
                 + [f"{donde}: {problema}" for _, donde, problema in de_la_base[:-1]]
                 + controlar_resumen(filas, de_la_base))
    if not filas:
        problemas.append("quedo vacia")
    if problemas:
        raise NoVerificado(f"la bitacora no quedo bien ({len(problemas)} problemas). "
                           f"El primero: {problemas[0]}")
    return de_la_base[-1][1]


def main(args):
    if args:
        print(__doc__)
        return 2
    conexion = None
    try:
        conexion = psycopg2.connect(direccion(), connect_timeout=10)
        with conexion, conexion.cursor() as cur:      # confirma al final, o deshace todo
            controlar_destino(cur)
            accesos = cargar(cur)
            revisado = controlar_resultado(cur)
    except NoVerificado as e:
        motivo = str(e)
    except psycopg2.OperationalError:
        motivo = "la base no contesta o se corto la conexion"
    except psycopg2.Error as e:         # ya conectado: el mensaje es de los SQL
        motivo = f"la base dio un error: {(e.diag.message_primary or type(e).__name__).rstrip('.')}"
    except Exception as e:              # solo el tipo: el mensaje puede traer la direccion
        motivo = f"error inesperado ({type(e).__name__})"
    else:
        print(f"INSTALADA en {BASE}: {accesos} accesos, {revisado}, 0 problemas.")
        print('Falta la primera anotacion: anotar.py --cadena-nueva "motivo"')
        return 0
    finally:
        if conexion:
            conexion.close()
    print(f"NO SE INSTALO: {motivo}.")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
