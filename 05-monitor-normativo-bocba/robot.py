"""
El robot del tablero: busca papeles mientras la app trabaja, festeja si sale
bien y se enoja si sale mal.

Es un dibujo SVG animado con CSS, sin archivos ni JavaScript. Va como imagen
(data URI), asi sus estilos no se mezclan con los de la app y la animacion
sigue aunque el servidor este ocupado descargando. Si el sistema tiene
desactivadas las animaciones, se queda quieto.
"""
import base64
from html import escape

ALT = {
    "buscando": "Robot corriendo entre pilas de papeles",
    "contento": "Robot festejando con un papel en la mano",
    "enojado": "Robot enojado, echando humo, con papeles tirados en el piso",
}

_CSS = """
.g{transform-box:view-box}
@keyframes ir{0%,4%{transform:translateX(88px) scaleX(1)}46%{transform:translateX(232px) scaleX(1)}
 50%,54%{transform:translateX(232px) scaleX(-1)}96%{transform:translateX(88px) scaleX(-1)}
 100%{transform:translateX(88px) scaleX(1)}}
@keyframes rebote{from{transform:translateY(0)}to{transform:translateY(-5px)}}
@keyframes paso{from{transform:rotate(38deg)}to{transform:rotate(-38deg)}}
@keyframes mirar{0%,40%{transform:translateX(-2px)}50%,90%{transform:translateX(3px)}}
@keyframes cajon{0%,40%,100%{transform:translateX(0)}50%,85%{transform:translateX(-13px)}}
@keyframes volar{0%{transform:translate(40px,96px) rotate(0);opacity:0}10%{opacity:1}
 50%{transform:translate(160px,8px) rotate(200deg);opacity:1}90%{opacity:1}
 100%{transform:translate(282px,80px) rotate(380deg);opacity:0}}
@keyframes salto{0%,100%{transform:translateY(0)}45%{transform:translateY(-20px)}}
@keyframes saludo{from{transform:rotate(150deg)}to{transform:rotate(195deg)}}
@keyframes saludo2{from{transform:rotate(-150deg)}to{transform:rotate(-195deg)}}
@keyframes caer{0%{transform:translateY(-20px) rotate(0);opacity:1}100%{transform:translateY(135px) rotate(420deg);opacity:.2}}
@keyframes temblar{0%,100%{transform:translateX(-1.5px)}50%{transform:translateX(1.5px)}}
@keyframes humo{0%{transform:translate(0,0) scale(.4);opacity:.9}100%{transform:translate(var(--x),-26px) scale(1.5);opacity:0}}
@keyframes pisar{0%,55%,100%{transform:translateY(0)}75%{transform:translateY(-9px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def _hoja(x=0, y=0, giro=0):
    return (f'<g transform="translate({x} {y}) rotate({giro})"><rect x="-8" y="-10" width="16" '
            'height="20" rx="1.5" fill="#fff" stroke="#69788A" stroke-width="1.2"/>'
            '<path d="M-4-5h8M-4-1h8M-4 3h5" stroke="#9EAAB8" stroke-width="1.4"/></g>')


def _miembro(x, y, largo, animacion, pie=False):
    """Un brazo o una pierna que gira desde (x, y)."""
    punta = (f'<rect x="-5" y="{largo - 3}" width="14" height="6" rx="3" fill="#101E37"/>' if pie
             else f'<circle cy="{largo}" r="4.5" fill="#336ACC"/>')
    return (f'<g transform="translate({x} {y})"><g style="{animacion}">'
            f'<rect x="-3.5" width="7" height="{largo}" rx="3.5" fill="#69788A"/>{punta}</g></g>')


def _robot(estado):
    """El robot, parado sobre el punto (0, 0)."""
    cuerpo, cara = "#336ACC", "#CCE0FF"
    if estado == "enojado":
        cuerpo = "#C62828"
        ojos = ('<path d="M-12-69l9 4M12-69l-9 4" stroke="#FFB3B3" stroke-width="2.6" stroke-linecap="round"/>'
                '<circle cx="-6" cy="-62" r="2.6" fill="#FFB3B3"/><circle cx="6" cy="-62" r="2.6" fill="#FFB3B3"/>'
                '<path d="M-6-56l3-2 3 2 3-2 3 2" fill="none" stroke="#FFB3B3" stroke-width="1.8"/>')
        brazos = _miembro(-19, -42, 17, "transform:rotate(42deg)") + _miembro(19, -42, 17, "transform:rotate(-42deg)")
        piernas = (_miembro(-9, -19, 16, "", True)
                   + _miembro(9, -19, 16, "animation:pisar .55s infinite", True))
    elif estado == "contento":
        ojos = ('<path d="M-11-63q4-6 8 0M3-63q4-6 8 0" fill="none" stroke="#7CF5C4" stroke-width="2.4" stroke-linecap="round"/>'
                '<path d="M-6-60q6 6 12 0z" fill="#7CF5C4"/>')
        brazos = (_miembro(-19, -42, 18, "animation:saludo .45s infinite alternate")
                  + '<g transform="translate(19 -42)"><g style="animation:saludo2 .45s infinite alternate">'
                  '<rect x="-3.5" width="7" height="18" rx="3.5" fill="#69788A"/>' + _hoja(0, 27, 180) + "</g></g>")
        piernas = _miembro(-9, -19, 16, "", True) + _miembro(9, -19, 16, "", True)
    else:
        ojos = ('<g style="animation:mirar 1.6s infinite"><circle cx="-5" cy="-64" r="3.2" fill="#7CF5C4"/>'
                '<circle cx="7" cy="-64" r="3.2" fill="#7CF5C4"/></g>'
                '<path d="M-3-57h8" stroke="#7CF5C4" stroke-width="1.8" stroke-linecap="round"/>')
        brazos = _miembro(0, -42, 17, "transform:rotate(-62deg)") + _hoja(19, -37, 8) + _hoja(21, -41, -6)
        piernas = (_miembro(-5, -19, 16, "animation:paso .28s infinite alternate", True)
                   + _miembro(5, -19, 16, "animation:paso .28s infinite alternate-reverse", True))
    return (f'{piernas}<path d="M0-76v-9" stroke="#69788A" stroke-width="2.5"/>'
            f'<circle cy="-88" r="4" fill="{"#FF9500" if estado != "enojado" else "#FFD54F"}"/>'
            f'<rect x="-17" y="-47" width="34" height="29" rx="7" fill="{cara}" stroke="{cuerpo}" stroke-width="2.5"/>'
            f'<circle cx="-6" cy="-32" r="3" fill="#FF9500"/><circle cx="4" cy="-32" r="3" fill="#0086AD"/>'
            f'<rect x="-20" y="-77" width="40" height="28" rx="9" fill="{cuerpo}"/>'
            f'<rect x="-15" y="-72" width="30" height="19" rx="6" fill="#002733"/>{ojos}{brazos}')


def _escena(estado):
    robot = _robot(estado)
    if estado == "buscando":
        pila = "".join(_hoja(32 + dx, 112 - i * 7, 90 + g)
                       for i, (dx, g) in enumerate(((0, 2), (3, -4), (-2, 5), (2, -2), (0, 4))))
        archivero = ('<rect x="268" y="58" width="40" height="64" rx="3" fill="#69788A"/>'
                     + "".join(f'<g style="animation:cajon 3.6s infinite {d}s"><rect x="265" y="{y}" width="40" '
                               f'height="17" rx="2" fill="#9EAAB8" stroke="#69788A"/><path d="M279 {y + 8}h12" '
                               'stroke="#101E37" stroke-width="2"/></g>'
                               for y, d in ((62, -1), (82, 0), (102, -2))))
        volando = "".join(f'<g style="animation:volar 2.6s linear infinite {-d}s">{_hoja()}</g>'
                          for d in (0, .9, 1.8))
        return (f'{archivero}{pila}<g style="animation:ir 3.6s linear infinite">'
                f'<g transform="translate(0 122)"><g style="animation:rebote .28s infinite alternate">'
                f'{robot}</g></g></g>{volando}')
    if estado == "contento":
        papelitos = "".join(
            f'<rect x="{20 + i * 20}" width="6" height="9" rx="1" fill="{c}" style="transform-origin:{23 + i * 20}px 4px;'
            f'transform-box:view-box;animation:caer {1.6 + i % 4 * .3}s linear infinite {-(i * .37) % 2 - 2:.2f}s"/>'
            for i, c in enumerate(["#FF9500", "#336ACC", "#2E9E5B", "#C62828", "#0086AD"] * 3))
        return (f'{papelitos}<g transform="translate(160 122)"><g style="animation:salto .7s infinite">'
                f'{robot}</g></g>')
    humo = "".join(f'<circle cx="{x}" cy="44" r="6" fill="#9EAAB8" style="--x:{dx}px;transform-origin:{x}px 44px;'
                   f'transform-box:view-box;animation:humo 1.1s infinite {-d}s"/>'
                   for x, dx, d in ((136, -14, 0), (136, -20, .55), (184, 14, .3), (184, 20, .85)))
    tirados = _hoja(70, 114, 78) + _hoja(100, 117, 100) + _hoja(222, 115, 70) + _hoja(250, 118, 96)
    return (f'{tirados}{humo}<g transform="translate(160 122)">'
            f'<g style="animation:temblar .09s infinite">{robot}</g></g>')


def _uri(contenido, caja):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{caja}"><style>{_CSS}</style>'
           f"{contenido}</svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def tarjeta(estado, titulo, detalle=""):
    """HTML con la escena animada y un texto al lado."""
    borde = {"buscando": "#336ACC", "contento": "#2E9E5B", "enojado": "#C62828"}[estado]
    imagen = _uri(_escena(estado), "0 0 320 130")
    return (f'<div style="background:#F3F6F9;border-left:4px solid {borde};border-radius:0.6rem;'
            'padding:0.8rem 1.1rem;margin-bottom:0.8rem;display:flex;flex-wrap:wrap;align-items:center;'
            'gap:0.6rem 1.4rem;color:#101E37;font-family:\'Open Sans\',sans-serif;">'
            f'<img src="{imagen}" alt="{ALT[estado]}" style="width:320px;max-width:100%;">'
            f'<div style="flex:1 1 220px;"><div style="font-family:\'Archivo\',sans-serif;font-weight:700;'
            f'font-size:19px;">{escape(titulo)}</div><div style="font-size:14px;margin-top:0.3rem;">'
            f"{escape(detalle)}</div></div></div>")


def css_icono_de_actividad():
    """Cambia los deportistas de Streamlit (arriba a la derecha) por el robot."""
    robot = f'<g style="animation:rebote .28s infinite alternate">{_robot("buscando")}</g>'
    return ('<style>[data-testid="stStatusWidgetRunningIcon"]>*{display:none!important}'
            '[data-testid="stStatusWidgetRunningIcon"]{width:2.4rem!important;height:2.4rem!important;'
            f'background:url("{_uri(robot, "-38 -98 76 102")}") center/contain no-repeat}}</style>')
