"""
Verifica la bitacora de hallazgos desde afuera de la base y anota su ultima huella.

    python anotar.py                           verifica y, si corresponde, anota
    python anotar.py --cadena-nueva "motivo"   empieza una cadena: la primera, o despues
                                               de cerrar otra o de regenerar los datos

Las reglas estan en docs/decisiones/, 0004 y 0006. Escribe dos archivos:
    anotaciones/anotaciones.csv   la referencia. Vale desde que esta en main.
    anotaciones/corridas.csv      un renglon por corrida, haya anotado o no. No se sube.

Salida: 0 si la bitacora esta bien, 1 si encontro un problema, 2 si no pudo verificar.
"""
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from dotenv import dotenv_values
from psycopg2.extensions import parse_dsn

CARPETA = Path(__file__).resolve().parent
ANOTACIONES = CARPETA / "anotaciones" / "anotaciones.csv"
CORRIDAS = CARPETA / "anotaciones" / "corridas.csv"
BASE = "iso27001_p6"                 # la unica que se verifica y se anota
MAIN = "refs/remotes/origin/main"
CAMPOS = ["fecha", "cadena", "fila", "huella", "motivo"]
CAMPOS_CORRIDA = ["momento", "resultado", "filas", "huella", "detalle"]
# El mismo orden que huella_de_fila() en db/02_regla_bitacora.sql.
CONSULTA = """
    SELECT huella_anterior, fila, tipo, finding_id, event_id, anomaly_code, control_iso,
           severidad, evidencia, detected_at, estado_anterior, estado_nuevo, usuario, momento,
           huella
    FROM bitacora_hallazgos ORDER BY fila"""


class NoVerificado(Exception):
    """No se pudo mirar. No quiere decir que este bien ni que este mal."""


# ----------------------------------------------------------------------
# LAS ANOTACIONES
# ----------------------------------------------------------------------

def _leer(contenido):
    try:
        lector = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig")), strict=True)
        filas = list(lector)
    except (UnicodeDecodeError, csv.Error) as e:
        raise NoVerificado("el archivo de anotaciones no se puede leer") from e
    # Un archivo vacio tampoco vale: si existe, tiene que tener al menos el encabezado.
    if lector.fieldnames != CAMPOS or any(None in f or None in f.values() for f in filas):
        raise NoVerificado("el archivo de anotaciones esta mal armado")
    return filas


def controlar_renglones(filas):
    """Por que no se pueden usar estas anotaciones, o nada si estan bien."""
    previas = {}                        # {cadena: su ultima fila anotada}
    for f in filas:
        try:
            datetime.fromisoformat(f["fecha"])
            valida = int(f["cadena"]) > 0 and int(f["fila"]) > 0
        except ValueError:
            valida = False
        if not valida:
            return "en las anotaciones hay una fecha, una cadena o una fila que no es valida"
        cadena, fila = int(f["cadena"]), int(f["fila"])
        if cadena not in previas and not f["motivo"].strip():
            return f"la cadena {cadena} empieza sin un motivo"
        if cadena < max(previas, default=0) or fila <= previas.get(cadena, 0):
            return f"la anotacion de la cadena {cadena}, fila {fila}, esta repetida o fuera de orden"
        previas[cadena] = fila
    return ""


def _git(*orden):
    try:
        return subprocess.run(["git", *orden], cwd=CARPETA, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise NoVerificado(f"no se pudo usar git ({type(e).__name__})") from e


def publicadas():
    """Las de main en GitHub, recien bajadas: la copia de esta PC pudo cambiar."""
    # Con el destino escrito: si git sigue otra rama, "fetch origin main" no actualiza MAIN.
    if _git("fetch", "--quiet", "origin", f"+refs/heads/main:{MAIN}").returncode:
        raise NoVerificado("no se pudo consultar GitHub, y la copia valida es la de main")
    ruta = "./" + ANOTACIONES.relative_to(CARPETA).as_posix()
    lista = _git("ls-tree", "--name-only", MAIN, ruta)
    if lista.returncode:
        raise NoVerificado("no se pudo leer main")
    if not lista.stdout.strip():
        return []                       # main todavia no tiene el archivo
    contenido = _git("show", f"{MAIN}:{ruta}")
    if contenido.returncode:
        raise NoVerificado("no se pudieron leer las anotaciones de main")
    return _leer(contenido.stdout)


def locales():
    return _leer(ANOTACIONES.read_bytes()) if ANOTACIONES.exists() else []


# ----------------------------------------------------------------------
# LA BITACORA
# ----------------------------------------------------------------------

def _dato(valor):
    """Como lo escribe PostgreSQL en JSON: las fechas, sin ceros al final."""
    if not isinstance(valor, datetime):
        return valor
    texto = valor.isoformat()
    return texto.rstrip("0") if "." in texto else texto


def direccion():
    """La del .env del P6, completa. Nada sale de las variables de Windows: pueden ser de otra base."""
    url = dotenv_values(CARPETA / ".env", interpolate=False,
                        encoding="utf-8-sig").get("DATABASE_URL")
    try:
        datos = parse_dsn(url or "")
    except psycopg2.ProgrammingError as e:
        raise NoVerificado("la DATABASE_URL del archivo .env esta mal escrita") from e
    faltan = [d for d in ("host", "port", "user", "dbname") if not datos.get(d)]
    if faltan:
        raise NoVerificado(f"a la DATABASE_URL del archivo .env le falta: {', '.join(faltan)}")
    # PostgreSQL tambien lee variables propias, y PGHOSTADDR le gana al servidor de la direccion.
    for variable in [v for v in os.environ if v.upper().startswith("PG")]:
        del os.environ[variable]
    return url


def leer_bitacora():
    """La base, sus filas y su verificacion, sobre la misma vista y solo lo confirmado."""
    url = direccion()
    conexion = None
    try:
        conexion = psycopg2.connect(url, connect_timeout=10)
        conexion.set_session(isolation_level="REPEATABLE READ", readonly=True)
        with conexion.cursor() as cur:
            cur.execute("SELECT current_database()")
            base = cur.fetchone()[0]
            if base != BASE:
                raise NoVerificado(f"la conexion llego a la base {base} y no a {BASE}")
            cur.execute(CONSULTA)
            filas = cur.fetchall()
            cur.execute("SELECT control, donde, problema FROM verificar_bitacora()")
            return base, filas, cur.fetchall()
    except psycopg2.OperationalError as e:
        raise NoVerificado("la base no contesta") from e
    except psycopg2.Error as e:
        raise NoVerificado(f"la base dio un error ({e.pgcode or type(e).__name__})") from e
    finally:
        if conexion:
            conexion.close()


def controlar_resumen(filas, de_la_base):
    """La respuesta de la base tiene que cerrar: si se contradice, no se le puede creer."""
    *detalle, (control, revisado, problema) = de_la_base or [("", "", "")]
    revisado, problema = revisado or "", problema or ""
    vacia = not filas and problema == "no habia nada para revisar"
    altas = sum(f[2] == "alta" for f in filas)      # sin problemas, hay un hallazgo por alta
    if (control != "Resumen" or not revisado.startswith(f"{len(filas)} filas y ")
            or not (detalle or revisado == f"{len(filas)} filas y {altas} hallazgos revisados")
            or not (vacia or problema == f"problemas: {len(detalle)}")):
        return [f"su resumen no cierra: {revisado}, {problema}, y {len(detalle)} en el detalle"]
    return []


def recalcular(filas):
    """Rehace la cadena sin usar la funcion de la base. Devuelve {fila: huella} y los problemas."""
    huellas, problemas, anterior = {}, [], "inicio"
    for esperada, (*datos, guardada) in enumerate(filas, 1):
        texto = json.dumps([_dato(d) for d in datos], ensure_ascii=False)
        if datos[1] != esperada:
            problemas.append(f"fila {datos[1]}: deberia ser la {esperada}")
            break
        if datos[0] != anterior:
            problemas.append(f"fila {esperada}: no sigue a la anterior")
        if hashlib.sha256(texto.encode("utf-8")).hexdigest() != guardada:
            problemas.append(f"fila {esperada}: los datos no coinciden con la huella")
        huellas[esperada] = anterior = guardada
    return huellas, problemas


# ----------------------------------------------------------------------
# VERIFICAR Y ANOTAR
# ----------------------------------------------------------------------

def _renglon(archivo, campos, fila):
    archivo.parent.mkdir(exist_ok=True)
    previo = archivo.read_bytes() if archivo.exists() else b""
    with archivo.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, campos, lineterminator="\n")
        if not previo:
            w.writeheader()
        elif not previo.endswith(b"\n"):
            f.write("\n")               # lo editaron a mano: si no, quedarian dos en un renglon
        w.writerow(fila)


def verificar(motivo, corrida):
    """Devuelve el resultado. Los problemas encontrados quedan en corrida['detalle']."""
    en_main, aca = publicadas(), locales()
    base, filas, de_la_base = leer_bitacora()
    huellas, problemas = recalcular(filas)
    ultima = max(huellas, default=0)
    corrida.update(filas=len(filas), huella=huellas.get(ultima, ""))

    def control(nombre, fallas, sin_fallas="bien"):
        print(f"  {nombre} {'.' * (44 - len(nombre))} {'PROBLEMA' if fallas else sin_fallas}")
        for falla in fallas[:10]:
            print(f"      {falla}")
        if len(fallas) > 10:
            print(f"      y {len(fallas) - 10} mas")

    print(f"Bitacora: {len(filas)} filas en la base {base}")
    control("Huellas recalculadas fuera de la base", problemas)
    sql = ([f"{donde}: {problema}" for _, donde, problema in de_la_base[:-1]]
           + controlar_resumen(filas, de_la_base))
    control("Verificacion de la base", sql)
    problemas += sql

    # main manda. Si aca solo faltan las ultimas publicadas, falta traerlas: no es un problema.
    igual = aca[:len(en_main)] == en_main
    atrasado = not igual and aca == en_main[:len(aca)]
    control("Archivo local contra main", [] if igual or atrasado else
            ["faltan o cambiaron anotaciones ya publicadas"], "atrasado" if atrasado else "bien")
    if not igual and not atrasado:
        problemas.append("el archivo local no tiene lo publicado en main")
    pendientes = aca[len(en_main):] if igual else []
    todas = en_main + pendientes
    if not todas and not motivo:
        raise NoVerificado("no hay anotaciones. Si es la primera vez, hay que declararlo: "
                           'anotar.py --cadena-nueva "motivo"')
    # Despues de comparar con main: un renglon publicado que cambio es un problema, no un error.
    mal = controlar_renglones(todas)
    if mal and not problemas:
        raise NoVerificado(mal)
    if mal:
        problemas.append(mal)
        todas = []

    publicada = max((int(r["cadena"]) for r in todas[:len(en_main)]), default=0)
    actual = max((int(r["cadena"]) for r in todas), default=0)
    # Decision 0006: una cadena nueva reemplaza a la publicada recien cuando entra en main. Si
    # no, alcanzaria con agregar un renglon a mano para que lo publicado deje de compararse.
    sin_publicar = actual > publicada
    # Si no se puede declarar otra, se compara la que hay: pedirla no puede tapar un problema.
    cadena = actual + (bool(motivo) and not atrasado and not sin_publicar)
    coincide = 0
    for r in (r for r in todas if int(r["cadena"]) == cadena):
        n, donde = int(r["fila"]), "main" if r in en_main else "pendiente"
        falla = []
        if huellas.get(n) != r["huella"]:
            falla = [f"la fila {n} {'tiene otra huella' if n in huellas else 'no existe'}. "
                     f"Revisar las filas {coincide + 1} a {n}"]
        else:
            coincide = n
        control(f"Anotacion {r['fecha'][:10]}, fila {n} ({donde})", falla)
        problemas += falla
        if falla:
            break                       # las siguientes arrastran la misma diferencia

    print()
    if problemas:
        corrida["detalle"] = "; ".join(problemas)[:500]
        print("PROBLEMA: no se anoto. Que hacer, en la decision 0004, regla 5.")
        return "problema"
    if atrasado:
        raise NoVerificado("a esta PC le faltan anotaciones ya publicadas. Traer main "
                           "(git pull) y repetir")
    # Despues de los problemas: un cambio de cadena pendiente no puede tapar una alteracion.
    if sin_publicar and (publicada or motivo):
        declarado = next(r["motivo"] for r in todas if int(r["cadena"]) == actual)
        raise NoVerificado(f"la cadena {actual} todavia no esta en main. Subirla o, si no "
                           f"corresponde, borrar su renglon. Motivo declarado: {declarado}")
    if not ultima:
        raise NoVerificado("la bitacora esta vacia: no hay nada para anotar")
    if ultima > coincide:
        nueva = dict(fecha=corrida["momento"], cadena=str(cadena), fila=str(ultima),
                     huella=huellas[ultima], motivo=motivo)
        _renglon(ANOTACIONES, CAMPOS, nueva)
        if locales() != todas + [nueva]:
            raise NoVerificado("la anotacion no quedo bien escrita. Revisar anotaciones.csv")
        print(f"ANOTADO: cadena {cadena}, fila {ultima}, {huellas[ultima][:6]}...")
        print("Falta subirlo: hasta que entre en main no cuenta.")
        return "anotado"
    if pendientes:
        print("PENDIENTE: ya estaba anotado. Falta subirlo: hasta que entre en main no cuenta.")
        return "pendiente"
    print("SIN FILAS NUEVAS: no hay nada que anotar.")
    return "sin filas nuevas"


def main(args):
    motivo = ""
    if len(args) == 2 and args[0] == "--cadena-nueva" and args[1].strip():
        motivo = args[1].strip()
    elif args:
        print(__doc__)
        return 2
    corrida = dict.fromkeys(CAMPOS_CORRIDA, "")
    corrida["momento"] = datetime.now().isoformat(timespec="seconds")
    corrida["resultado"] = "error"      # si algo inesperado lo corta, queda anotado asi
    guardada = False
    try:
        corrida["resultado"] = verificar(motivo, corrida)
    except NoVerificado as e:
        corrida.update(resultado="no verificado", detalle=str(e))
        print(f"NO SE PUDO VERIFICAR: {e}.")
        print("Esto no quiere decir que la bitacora este bien.")
    except Exception as e:              # solo el tipo: el mensaje puede traer la direccion
        corrida["detalle"] = type(e).__name__
        print(f"NO SE PUDO VERIFICAR: error inesperado ({type(e).__name__}).")
    finally:
        try:
            _renglon(CORRIDAS, CAMPOS_CORRIDA, corrida)
            guardada = True
        except OSError:
            print("NO SE PUDO GUARDAR esta corrida en corridas.csv. Puede estar abierto en Excel.")
    codigo = {"problema": 1, "no verificado": 2, "error": 2}.get(corrida["resultado"], 0)
    return codigo or (0 if guardada else 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
