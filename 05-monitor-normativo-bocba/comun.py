"""
Lo que comparten el monitor y los PDF: normalizar textos, escribir en la consola
y explicar que se pudo leer y que no. No importa ningun archivo del proyecto, asi
los otros dos pueden usarlo sin depender uno del otro.
"""
import unicodedata
from datetime import datetime


def norm(s: str) -> str:
    """Sin acentos, minusculas."""
    return (unicodedata.normalize("NFKD", s)
            .encode("ascii", "ignore").decode().lower())


def log(msg: str):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


# ----------------------------------------------------------------------
# COBERTURA: que se pudo leer y que no
# ----------------------------------------------------------------------
# "No pude revisar" y "revise y no hay nada" son resultados distintos. Estas
# funciones hacen que la diferencia llegue a la consola, los PDF y el tablero.

def _citas(docs):
    citas = [d.get("cita") or f"Doc {d.get('doc_id')}" for d in docs]
    return "; ".join(citas[:5]) + ("; ..." if len(citas) > 5 else "")


def avisos_cobertura(informe):
    """Lista de avisos sobre lo que NO se pudo revisar (vacia si todo se leyo)."""
    avisos = list(informe.get("avisos", []))
    for dia in informe.get("dias", []):
        fecha = dia.get("fecha", "")
        if dia.get("error"):
            avisos.append(f"NO SE PUDO CONSULTAR el boletín del {fecha}. No significa "
                          "que no haya novedades: hay que volver a procesar esa fecha.")
            continue
        if dia.get("ultima_fallida"):
            avisos.append(f"NO SE PUDO CONSULTAR el boletín del {fecha} en la última "
                          "corrida; se muestra una anterior.")
        if dia.get("ultima_incompleta"):
            avisos.append(f"Boletín del {fecha}: la última corrida leyó menos "
                          "documentos; se muestra una anterior, que leyó más.")
        total = dia.get("docs_detectados", 0)
        fallidos = dia.get("docs_fallidos", [])
        if fallidos:
            avisos.append(f"Boletín del {fecha}: {len(fallidos)} de {total} documentos "
                          f"no se pudieron leer completos ({_citas(fallidos)}).")
        if dia.get("docs_sin_texto"):
            # Los reportes viejos guardaban la cantidad, sin decir cuales.
            cuales = _citas(dia.get("normas_sin_texto") or [])
            avisos.append(f"Boletín del {fecha}: {dia['docs_sin_texto']} de {total} "
                          "normas no tienen texto legible (posible PDF escaneado): hay "
                          "que mirarlas a mano" + (f" ({cuales})." if cuales else "."))
        for clave, problema in (
                ("anexos_sin_texto", "tienen anexos sin texto legible, "
                                     "enteros o en parte (posible escaneo u hoja en "
                                     "blanco): hay que mirarlos a mano"),
                ("docs_sin_guardar", "de relevancia ALTA quedaron con PDF sin guardar")):
            docs = dia.get(clave) or []
            if docs:
                lista = "; ".join(("(ALTA) " if d.get("relevancia") == "ALTA" else "")
                                  + f"{d.get('cita') or d.get('doc_id')}: "
                                  f"{', '.join(d['fuentes'])}" for d in docs[:5])
                avisos.append(f"Boletín del {fecha}: {len(docs)} documentos {problema} "
                              f"({lista}{'; ...' if len(docs) > 5 else ''}).")
    return avisos


def frase_sin_resultados(informe, normal, que="Ninguna coincidencia"):
    """
    Que decir cuando no hay hallazgos: `normal` solo vale si se leyo todo. `que`
    nombra lo que no hubo cuando falto leer algo.
    """
    dias = informe.get("dias", [])
    if dias and all(d.get("error") for d in dias):
        return "No hay resultados porque la consulta no se pudo completar."
    if avisos_cobertura(informe):
        return f"{que} en los documentos que se pudieron leer."
    if dias and all(d.get("sin_boletin") for d in dias):
        return ("La API no informa un boletín propio para esta fecha (fin de "
                "semana, feriado o todavía no publicado).")
    return normal
