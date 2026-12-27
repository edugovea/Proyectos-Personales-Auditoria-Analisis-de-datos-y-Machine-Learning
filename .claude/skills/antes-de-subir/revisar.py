"""
Revision automatica antes de subir: archivos que no van, posibles claves o datos
privados, enlaces internos rotos, agentes con permisos de mas y bloqueos que se
sacaron. No modifica nada.

Mira lo que cambio respecto de origin/main, incluidos los archivos sin commit.
Sale con 1 si encuentra algo, con 0 si no.

Uso (desde la raiz; tambien funciona desde una subcarpeta):
  py -X utf8 .claude/skills/antes-de-subir/revisar.py
"""
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

MAX_MB = 5
NO_VAN = re.compile(r"(^|/)(\.env|\.venv|__pycache__|reportes_bocba)(/|$)|\.(db|sqlite|pem|key)$")
PRIVADO = {
    "posible clave": re.compile(
        r"ghp_\w{20}|github_pat_\w{20}|sk-ant-[\w-]{10}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY"
        r"|(?:password|passwd|clave|token|api_key)\s*[=:]\s*['\"][^'\"\s]{6,}['\"]", re.I),
    "clave en una conexion": re.compile(r"\w+://[^\s:/@]+:(?!\*|\$|<|cambia|clave)[^\s@]+@", re.I),
    "mail": re.compile(r"\b[\w.+-]+@(?!example\.|users\.noreply)[\w-]+\.[a-z]{2,}\b", re.I),
    "carpeta personal": re.compile(r"[A-Z]:[\\/]+Users[\\/]+\w+", re.I),
}
SOLO_LECTURA = {"Read", "Grep", "Glob"}
CAMPO = re.compile(r"(name|description|tools): ([^'\"\s].*)")
CONFIGURACION = ".claude/settings.json"
PRUEBAS = {
    ".claude/skills/antes-de-subir/": "Checklist: py .claude/skills/antes-de-subir/test_revisar.py",
    "03-": "P3: .venv\\Scripts\\python.exe -m pytest -q",
    "05-": "P5: py -m unittest discover tests",
    "06-": "P6: ..\\03-auditoria-continua-iso27001\\.venv\\Scripts\\python.exe -m unittest discover tests"
           " (con PostgreSQL y P6_TEST_DATABASE_URL; si dice skipped, no se probo todo)",
}


def git(*args):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"NO EJECUTADO: git {args[0]} fallo: {r.stderr.strip()}")
    return r.stdout


def cambios():
    """(archivos que cambiaron, lineas agregadas como (archivo, texto))."""
    base = git("merge-base", "origin/main", "HEAD").strip()
    nuevos = git("ls-files", "--others", "--exclude-standard").splitlines()
    archivos = git("diff", "--name-only", "--diff-filter=d", base).splitlines() + nuevos
    lineas, actual = [], ""
    for linea in git("diff", "--unified=0", "--no-ext-diff", base).splitlines():
        if linea.startswith("+++ "):
            actual = linea[6:]
        elif linea.startswith("+"):
            lineas.append((actual, linea[1:]))
    for nombre in nuevos:
        try:
            lineas += [(nombre, x) for x in Path(nombre).read_text(encoding="utf-8").splitlines()]
        except UnicodeDecodeError:
            pass    # binario: solo se miran su nombre y su tamanio
    return archivos, lineas


def ancla(titulo):
    """El enlace que GitHub le pone a un titulo."""
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", titulo)
    t = re.sub(r"[*`]", "", t).strip().lower()
    return "".join(c for c in t if c in " -_" or unicodedata.category(c)[0] in "LN").replace(" ", "-")


def sin_codigo(archivo):
    return re.sub(r"```.*?```", "", archivo.read_text(encoding="utf-8"), flags=re.S)


def enlaces_rotos():
    rotos = []
    for nombre in git("ls-files", "--cached", "--others", "--exclude-standard", "*.md").splitlines():
        archivo = Path(nombre)
        if not archivo.exists():
            continue
        texto = sin_codigo(archivo)
        for url in re.findall(r"\]\(([^)\s]+)\)|(?:href|src)=\"([^\"]+)\"", texto):
            url = url[0] or url[1]
            if re.match(r"[a-z]+:", url):
                continue
            ruta, _, seccion = url.partition("#")
            destino = archivo.parent / ruta if ruta else archivo
            ok = destino.exists()
            if ok and seccion and destino.suffix == ".md":
                titulos = re.findall(r"^#+ (.*)$", sin_codigo(destino), re.M)
                ok = seccion.replace("\ufe0f", "") in {ancla(t) for t in titulos}
            if not ok:
                rotos.append(f"{nombre}: {url}")
    return rotos


def agentes_con_permisos():
    """
    Todo agente declara sus herramientas y solo puede leer. Sin 'tools' las hereda todas.

    El encabezado tiene una sola forma valida: tres renglones, uno por campo y sin
    comillas. Cualquier otra es FALLA: un texto entre comillas puede seguir en el renglon
    de abajo y hacer pasar por permiso lo que es parte de la descripcion.
    """
    malos = []
    for archivo in sorted(Path(".claude/agents").rglob("*.md")):
        # split y no splitlines: ese corta tambien en caracteres que no son un renglon nuevo.
        renglones = archivo.read_text(encoding="utf-8-sig").split("\n")
        campos = dict(m.groups() for m in map(CAMPO.fullmatch, renglones[1:4]) if m)
        bien_escrito = renglones[0] == "---" and renglones[4:5] == ["---"] and len(campos) == 3
        tiene = {x.strip() for x in campos.get("tools", "").split(",")}
        if not bien_escrito or not tiene <= SOLO_LECTURA:
            malos.append(archivo.as_posix())
    return malos


def bloqueos_que_faltan():
    """Los agentes bloqueados en main tienen que seguir bloqueados."""
    def bloqueados(texto):
        return set(json.loads(texto)["permissions"]["deny"])
    antes = bloqueados(git("show", f"origin/main:{CONFIGURACION}"))
    try:
        ahora = bloqueados(Path(CONFIGURACION).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        return [f"no se pudo leer {CONFIGURACION}"]
    return sorted(antes - ahora)


def main():
    os.chdir(git("rev-parse", "--show-toplevel").strip())    # desde una subcarpeta veria solo una parte
    archivos, lineas = cambios()
    print(f"Archivos cambiados respecto de origin/main: {len(archivos)}")
    problemas = {
        "Archivos que no van": [a for a in archivos if NO_VAN.search(a)],
        f"Archivos de mas de {MAX_MB} MB": [
            a for a in archivos if Path(a).stat().st_size > MAX_MB * 1024 ** 2],
        # Se dice donde esta, sin mostrar el dato.
        "Posibles datos privados": sorted({
            f"{a}: {que}" for a, texto in lineas for que, patron in PRIVADO.items()
            if patron.search(texto)}),
        "Enlaces internos rotos": enlaces_rotos(),
        "Agentes que pueden hacer algo mas que leer": agentes_con_permisos(),
        "Bloqueos de agentes que se sacaron": bloqueos_que_faltan(),
    }
    for titulo, lista in problemas.items():
        print(f"[{'FALLA' if lista else 'PASA'}] {titulo}")
        for x in lista:
            print(f"        {x}")
    tocan = [p for carpeta, p in PRUEBAS.items() if any(a.startswith(carpeta) for a in archivos)]
    print("Pruebas que corresponden:", "; ".join(tocan) or "ninguna automatica")
    return 1 if any(problemas.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
