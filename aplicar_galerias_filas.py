"""Aplica la galería de filas centradas al proyecto de Javi Valls. Ejecutar junto a build.py."""
from pathlib import Path
from datetime import datetime
import sys
import zipfile

RAIZ = Path(__file__).resolve().parent
RUTAS = (
    "plantillas/seccion.html",
    "plantillas/base.html",
    "estatico/css/estilo.css",
    "estatico/js/interacciones.js",
)

GALERIA = """{% set galeria = namespace(maximo=0) %}
{% for obra in obras %}
  {% set proporcion = obra.principal.ancho / obra.principal.alto %}
  {% if proporcion > galeria.maximo %}{% set galeria.maximo = proporcion %}{% endif %}
{% endfor %}
<ul class="galeria" data-galeria-aleatoria style="--factor-galeria: {{ 1 / galeria.maximo }}">"""

TAMANOS = """{% set proporcion = obra.principal.ancho / obra.principal.alto %}
  {% set tam = "min(%.2frem, max(%.2frem, %.2fvw), %.2fvw)"|format(19 * proporcion, 9 * proporcion, 24 * proporcion, 100 * proporcion / galeria.maximo) %}
  {% if not loop.first %}{% set tam = "auto, " ~ tam %}{% endif %}"""

CSS = """
/* Galería centrada de altura común */
.galeria[data-galeria-aleatoria] {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  justify-content: center;
  align-items: flex-start;
  width: 100%;
  gap: clamp(1.25rem, 3vw, 2.75rem) clamp(.75rem, 1.5vw, 1.5rem);
  container-type: inline-size;
}
.galeria[data-galeria-aleatoria] li {
  flex: 0 0 auto;
  width: auto;
  max-width: 100%;
}
.galeria[data-galeria-aleatoria] a,
.galeria[data-galeria-aleatoria] .marco {
  display: block;
  width: fit-content;
  max-width: 100%;
  height: auto;
}
.galeria[data-galeria-aleatoria] .marco img {
  width: auto;
  height: min(19rem, max(9rem, 24vw), calc((100vw - 2 * var(--margen)) * var(--factor-galeria)));
  height: min(19rem, max(9rem, 24vw), calc(100cqw * var(--factor-galeria)));
  max-width: none;
  object-fit: contain;
}
"""

JS = """
/* Orden aleatorio de las obras en las páginas de sección */
(() => {
  "use strict";
  function mezclar(galeria) {
    const obras = Array.from(galeria.children);
    if (obras.length < 2) return;
    const clave = "orden-galeria:" + location.pathname;
    let anterior = "";
    try { anterior = sessionStorage.getItem(clave) || ""; } catch (_) {}
    for (let i = obras.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [obras[i], obras[j]] = [obras[j], obras[i]];
    }
    const firma = () => obras.map(obra => obra.querySelector("a").getAttribute("href")).join("|");
    if (firma() === anterior) [obras[0], obras[1]] = [obras[1], obras[0]];
    const orden = firma();
    obras.forEach(obra => galeria.appendChild(obra));
    try { sessionStorage.setItem(clave, orden); } catch (_) {}
  }
  function iniciar() {
    document.querySelectorAll("[data-galeria-aleatoria]").forEach(mezclar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar, {once: true});
  else iniciar();
  window.addEventListener("pageshow", evento => { if (evento.persisted) iniciar(); });
})();
"""


def reemplazar(texto, antes, despues):
    if texto.count(antes) != 1:
        raise ValueError("No se encontró una única coincidencia para " + repr(antes[:75]))
    return texto.replace(antes, despues, 1)


CSS_ANTERIOR = '\n/* Galería centrada de altura común */\n.galeria[data-galeria-aleatoria] {\n  display: flex;\n  flex-direction: column;\n  align-items: center;\n  width: 100%;\n  gap: clamp(2rem, 4vw, 3.5rem);\n  container-type: inline-size;\n}\n.galeria[data-galeria-aleatoria] li {\n  flex: none;\n  width: auto;\n  max-width: 100%;\n}\n.galeria[data-galeria-aleatoria] a,\n.galeria[data-galeria-aleatoria] .marco {\n  display: block;\n  width: fit-content;\n  max-width: 100%;\n  height: auto;\n}\n.galeria[data-galeria-aleatoria] .marco img {\n  width: auto;\n  height: min(24rem, calc(100vw * var(--factor-galeria) - 2 * var(--margen) * var(--factor-galeria)));\n  height: min(24rem, calc(100cqw * var(--factor-galeria)));\n  max-width: none;\n  object-fit: contain;\n}\n'
TAM_ANTERIOR = 'min(%.2frem, %.2fvw)'
TAM_NUEVO = 'min(%.2frem, max(%.2frem, %.2fvw), %.2fvw)'

def main():
    if not (RAIZ / "build.py").is_file():
        raise ValueError("Coloca este archivo en la misma carpeta que build.py.")
    originales = {}
    textos = {}
    for ruta in RUTAS:
        bruto = (RAIZ / ruta).read_bytes()
        originales[ruta] = bruto
        textos[ruta] = bruto.decode("utf-8-sig").replace("\r\n", "\n")
    seccion, base, css, js = (textos[ruta] for ruta in RUTAS)
    anterior = "data-galeria-aleatoria" in seccion
    if anterior:
        if CSS_ANTERIOR not in css or TAM_ANTERIOR not in seccion:
            raise ValueError("La galería ya se modificó o tiene una versión distinta. No se ha modificado nada.")
        seccion = reemplazar(seccion, TAM_ANTERIOR, TAM_NUEVO)
        seccion = reemplazar(seccion,
            "24 * proporcion, 100 * proporcion / galeria.maximo",
            "19 * proporcion, 9 * proporcion, 24 * proporcion, 100 * proporcion / galeria.maximo")
        css = reemplazar(css, CSS_ANTERIOR, CSS)
        guardar(RAIZ, originales, dict(zip(RUTAS, (seccion, base, css, js))))
        return
    if "Galería centrada de altura común" in css:
        raise ValueError("El CSS tiene cambios previos. No se ha modificado nada.")
    seccion = reemplazar(seccion, '<ul class="galeria">', GALERIA)
    seccion = reemplazar(seccion, "{% for obra in obras %}\n  <li>", "{% for obra in obras %}\n  " + TAMANOS + "\n  <li>")
    seccion = reemplazar(seccion,
        'imagen(obra.principal, obra.principal.tam_galeria, "eager" if loop.index <= 3 else "lazy", loop.first)',
        'imagen(obra.principal, tam, "eager" if loop.first else "lazy", loop.first)')
    if "{% if textos_statement or textos or (obra and obra.mostrar_texto) %}" in base:
        base = reemplazar(base, "{% if textos_statement or textos or (obra and obra.mostrar_texto) %}",
                          "{% if textos_statement or textos or obras or (obra and obra.mostrar_texto) %}")
    else:
        raise ValueError("La plantilla base es distinta de la esperada. No se ha modificado nada.")
    nuevos = dict(zip(RUTAS, (seccion, base, css + CSS, js + JS)))
    guardar(RAIZ, originales, nuevos)


def guardar(raiz, originales, nuevos):
    marca = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    copia = raiz.parent / ("backup-galerias-" + marca + ".zip")
    with zipfile.ZipFile(copia, "x", zipfile.ZIP_DEFLATED) as archivo:
        for ruta, datos in originales.items():
            archivo.writestr(ruta, datos)
    try:
        for ruta, contenido in nuevos.items():
            original = originales[ruta]
            salto = "\r\n" if b"\r\n" in original else "\n"
            bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
            (raiz / ruta).write_bytes(bom + contenido.replace("\n", salto).encode("utf-8"))
    except OSError:
        for ruta, datos in originales.items():
            (raiz / ruta).write_bytes(datos)
        raise
    print("OK. Filas centradas y orden aleatorio aplicados.")
    print("Copia de seguridad:", copia)
    print("Genera la web con: py build.py --servir")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, UnicodeError) as error:
        print("ERROR:", error, file=sys.stderr)
        sys.exit(1)
