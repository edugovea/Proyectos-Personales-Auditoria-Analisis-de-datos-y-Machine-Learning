"""
Mide si la API del Boletin funciona. Cada corrida hace una consulta, la misma con la
que empieza el monitor, y agrega un renglon a reportes_bocba/medicion_api.csv.

    py -X utf8 medir_api.py               mide una vez
    py -X utf8 medir_api.py --resumen     muestra lo medido hasta ahora
    py -X utf8 medir_api.py --activar     mide cada hora durante 30 dias (Windows)
    py -X utf8 medir_api.py --desactivar  deja de medir; lo medido se conserva

Cuatro resultados posibles:
    funciona    contesto un boletin con numero, fecha y normas. Un codigo 200 no alcanza.
                Las primeras mediciones no miraban las normas: tienen el detalle vacio
                y solo dicen que contesto.
    sin normas  contesto el boletin, pero sin ninguna norma. No es un dia sin boletin: en
                esos la API da el ultimo publicado, con sus normas.
    falla       no contesto, o contesto algo que no sirve, y habia internet.
    sin medir   tampoco habia internet, o un antivirus corta las conexiones: no se
                sabe nada de la API.
"""
import csv
import hashlib
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

import monitor_bocba_v2 as mon

ARCHIVO = mon.CARPETA / "medicion_api.csv"
CAMPOS = ["momento", "resultado", "segundos", "boletin", "fecha_boletin", "red", "detalle"]
TAREA = "MonitorBOCBA_MedirAPI"
DIAS = 30
CONTESTO = ("funciona", "sin normas")
# Si la API no contesta, se prueba con estos. Por https a proposito: si el problema es
# el certificado de un antivirus, tambien fallan.
CONTROL = ("https://www.google.com/generate_204", "https://github.com/robots.txt")


# ----------------------------------------------------------------------
# MEDIR
# ----------------------------------------------------------------------

def hay_internet(session):
    for url in CONTROL:
        try:
            if session.get(url, timeout=15).status_code < 400:
                return True
        except requests.RequestException:
            pass
    return False


def _powershell(orden):
    # Sin CREATE_NO_WINDOW se veria una ventana negra en cada medicion.
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", orden],
                          capture_output=True, text=True, errors="replace", timeout=60,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def red_actual():
    """
    Una marca de la red en uso, sin guardar su nombre. Hace falta porque hay redes con
    internet que no llegan a la API: ahi la falla es de la red.
    """
    if not shutil.which("powershell"):
        return ""
    try:
        nombre = _powershell("(Get-NetConnectionProfile | Where-Object IPv4Connectivity "
                             "-eq 'Internet').Name").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    return hashlib.sha256(nombre.encode("utf-8")).hexdigest()[:6] if nombre else ""


def _motivo(respuesta):
    """Por que no hay normas, si la API lo dice."""
    normas = respuesta.get("normas")
    errores = normas.get("errores") if isinstance(normas, dict) else None
    return str(errores[0])[:200] if errores and isinstance(errores, list) else "no dice por qué"


def medir(session, ahora):
    fila = dict.fromkeys(CAMPOS, "")
    fila["momento"] = ahora.isoformat(timespec="seconds")
    inicio = time.monotonic()
    try:
        respuesta = mon.pedir_boletin(session, ahora.date())
        numero, publicado = mon.leer_boletin(respuesta)
        if not numero:
            raise mon.ErrorConsulta("la respuesta no trae el numero de boletin")
        normas = len(mon.extraer_ids(respuesta))
        fila.update(resultado="funciona" if normas else "sin normas", boletin=numero,
                    fecha_boletin=publicado.isoformat(),
                    detalle=f"{normas} normas" if normas else _motivo(respuesta))
    except mon.ErrorConsulta as e:
        causa = e.__cause__ or e
        fila["detalle"] = f"{type(causa).__name__}: {causa}"[:200]
    fila["segundos"] = f"{time.monotonic() - inicio:.1f}"
    if not fila["resultado"]:
        fila["resultado"] = "falla" if hay_internet(session) else "sin medir"
    fila["red"] = red_actual()
    return fila


def guardar(fila, archivo, intentos=10, espera=30):
    """Agrega el renglon. Si el archivo esta abierto en Excel, espera a que se cierre."""
    archivo.parent.mkdir(parents=True, exist_ok=True)
    for intento in range(intentos):
        try:
            nuevo = not archivo.exists()
            # utf-8-sig solo al crearlo: es la marca con la que Excel lee bien las tildes.
            with archivo.open("a", newline="", encoding="utf-8-sig" if nuevo else "utf-8") as f:
                w = csv.DictWriter(f, CAMPOS)
                if nuevo:
                    w.writeheader()
                w.writerow(fila)
            return True
        except PermissionError:
            if intento + 1 < intentos:
                time.sleep(espera)
    return False


# ----------------------------------------------------------------------
# RESUMEN
# ----------------------------------------------------------------------

def leer(archivo):
    if not archivo.exists():
        return []
    with archivo.open(newline="", encoding="utf-8-sig") as f:
        filas = [dict(r, momento=datetime.fromisoformat(r["momento"])) for r in csv.DictReader(f)]
    return sorted(filas, key=lambda r: r["momento"])


def _porcentaje(parte, total):
    return f"{100 * len(parte) / len(total):.1f}%".replace(".", ",")


def _cuando(momento):
    return momento.strftime("%d/%m %H:%M")


def resumir(filas):
    """Los renglones del resumen, como una lista de textos."""
    if not filas:
        return ["Todavía no hay mediciones."]
    # Una red desde la que nunca contesto no dice nada de la API.
    con_acceso = {f["red"] for f in filas if f["resultado"] in CONTESTO} | {""}
    validas = [f for f in filas if f["resultado"] in CONTESTO
               or (f["resultado"] == "falla" and f["red"] in con_acceso)]
    otra_red = sum(f["resultado"] == "falla" and f["red"] not in con_acceso for f in filas)
    sin_medir = sum(f["resultado"] == "sin medir" for f in filas)
    primera, ultima = filas[0]["momento"], filas[-1]["momento"]
    horas = int((ultima - primera) / timedelta(hours=1)) + 1
    cubiertas = min(horas, len({f["momento"].strftime("%Y%m%d%H") for f in validas}))

    salida = [f"Período: {_cuando(primera)} a {_cuando(ultima)}",
              f"Horas medidas: {cubiertas} de {horas}. En las demás no se sabe qué pasó."]
    if sin_medir:
        salida.append(f"  Sin internet o con un antivirus que cortó la conexión: {sin_medir}")
    if otra_red:
        salida.append(f"  Desde una red en la que la API nunca funcionó: {otra_red}")
    if not validas:
        return salida + ["Ninguna medición sirve todavía para saber si la API funciona."]

    contesto = [f for f in validas if f["resultado"] in CONTESTO]
    salida.append(f"\nLa API contestó en {len(contesto)} de {len(validas)} mediciones "
                  f"({_porcentaje(contesto, validas)}).")
    # Las normas se empezaron a mirar despues: antes no se sabe si las entregaba.
    desde = next((i for i, f in enumerate(validas)
                  if f["resultado"] in CONTESTO and f["detalle"]), len(validas))
    miradas = validas[desde:]
    if miradas:
        con_normas = [f for f in miradas if f["resultado"] == "funciona"]
        salida.append(f"Entregó las normas en {len(con_normas)} de {len(miradas)} "
                      f"({_porcentaje(con_normas, miradas)}), "
                      f"desde el {_cuando(miradas[0]['momento'])}.")
    if desde:
        salida.append(f"  Las {desde} anteriores a ese control solo dicen si contestó.")
    completas = [f for f in contesto if f["resultado"] == "funciona"]
    if completas:
        mediana = statistics.median(float(f["segundos"]) for f in completas)
        salida.append(f"Tiempo de respuesta habitual: {mediana:.1f} segundos.".replace(".", ",", 1))

    # Fallas seguidas = una misma caida. Entre dos mediciones no se sabe que paso.
    caidas = []
    anterior = ""
    for f in validas:
        if f["resultado"] != "funciona":
            if anterior == f["resultado"]:
                caidas[-1].append(f)
            else:
                caidas.append([f])
        anterior = f["resultado"]
    if caidas:
        salida.append("\nCuándo falló:")
        for c in caidas:
            desde, hasta = _cuando(c[0]["momento"]), _cuando(c[-1]["momento"])
            tramo = desde if len(c) == 1 else f"{desde} a {hasta}"
            seguidas = f" ({len(c)} seguidas)" if len(c) > 1 else ""
            salida.append(f"  {tramo}{seguidas}, {c[0]['resultado']}: {c[0]['detalle'][:90]}")

    nuevos = [(a, b) for a, b in zip(contesto, contesto[1:]) if int(b["boletin"]) > int(a["boletin"])]
    if nuevos:
        salida.append("\nCuándo apareció cada boletín nuevo:")
        for a, b in nuevos:
            salida.append(f"  {b['boletin']}: entre {_cuando(a['momento'])} y {_cuando(b['momento'])}")
    return salida


# ----------------------------------------------------------------------
# TAREA DE WINDOWS
# ----------------------------------------------------------------------

def orden_activar(ahora):
    """Aparte de activar(), para poder controlarla sin crear la tarea."""
    # A la media hora: no se cruza con la busqueda diaria, que arranca en punto.
    inicio = ahora.replace(minute=30, second=0, microsecond=0)
    if inicio <= ahora:
        inicio += timedelta(hours=1)
    # pythonw no abre ventana.
    programa = Path(sys.executable).with_name("pythonw.exe")
    carpeta = Path(__file__).resolve().parent

    def texto(x):       # una comilla simple en la ruta cortaria la orden
        return "'" + str(x).replace("'", "''") + "'"

    return "; ".join((
        "$ErrorActionPreference = 'Stop'",
        f"$a = New-ScheduledTaskAction -Execute {texto(programa)} "
        f"-Argument '-X utf8 medir_api.py' -WorkingDirectory {texto(carpeta)}",
        f"$t = New-ScheduledTaskTrigger -Once -At '{inicio:%Y-%m-%dT%H:%M:%S}' "
        f"-RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Days {DIAS})",
        # Con bateria tambien mide. No despierta la PC: esas horas quedan sin medir.
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15)",
        f"Register-ScheduledTask -TaskName '{TAREA}' -Action $a -Trigger $t -Settings $s "
        "-Description 'Mide cada hora si la API del Boletin responde' -Force | Out-Null"))


def activar(ahora):
    r = _powershell(orden_activar(ahora))
    if r.returncode:
        print(f"No se pudo activar: {r.stderr.strip()[:300]}")
        return 1
    print(f"Activada: mide cada hora, a la media, durante {DIAS} días.")
    return 0


def desactivar():
    r = _powershell(f"Unregister-ScheduledTask -TaskName '{TAREA}' -Confirm:$false -ErrorAction Stop")
    print("Desactivada. Lo medido se conserva." if not r.returncode
          else "No se pudo desactivar, o no estaba activada.")
    return 1 if r.returncode else 0


def main(args):
    if args == ["--resumen"]:
        print("\n".join(resumir(leer(ARCHIVO))))
        return 0
    if args in (["--activar"], ["--desactivar"]):
        if not shutil.which("powershell"):
            print("La medición automática solo está disponible en Windows.")
            return 1
        return activar(datetime.now()) if args == ["--activar"] else desactivar()
    if args:
        print(__doc__)
        return 2
    fila = medir(requests.Session(), datetime.now())
    guardado = guardar(fila, ARCHIVO)
    print(f"{fila['momento']}: {fila['resultado']} {fila['detalle']}".strip())
    return 0 if guardado else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
