"""Verifica el directorio generado sin consultar servicios externos.

Uso local: py verificar_seo.py
En publicación: python verificar_seo.py --publicar
"""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import xml.etree.ElementTree as ET

import yaml
from PIL import Image

RAIZ = Path(__file__).resolve().parent
SITIO = RAIZ / "site"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "i": "http://www.google.com/schemas/sitemap-image/1.1"}


class Pagina(HTMLParser):
    def __init__(self, archivo):
        super().__init__()
        self.etiquetas = []
        self.esquemas = []
        self.titulo = ""
        self.captura = None
        self.feed(archivo.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.etiquetas.append((tag, a))
        if tag == "title":
            self.captura = "titulo"
        if tag == "script" and a.get("type") == "application/ld+json":
            self.captura = "json"
            self.esquemas.append("")

    def handle_data(self, datos):
        if self.captura == "titulo":
            self.titulo += datos
        if self.captura == "json":
            self.esquemas[-1] += datos

    def handle_endtag(self, tag):
        if tag in ("title", "script"):
            self.captura = None

    def etiquetas_de(self, tag):
        return [a for k, a in self.etiquetas if tag == k]

    def meta(self, nombre):
        return [a.get("content", "") for a in self.etiquetas_de("meta")
                if nombre in (a.get("name"), a.get("property"), a.get("http-equiv"))]


def verificar(publicar=False):
    cfg = yaml.safe_load((RAIZ / "config.yml").read_text(encoding="utf-8-sig"))
    base = cfg["sitio"]["url_base"].rstrip("/")
    borrador = cfg["sitio"]["borrador"]
    errores = []
    avisos = []
    mapa = {}
    paginas = {}
    indices = set()
    referencias = {}
    titulos, descripciones = set(), set()
    recursos = set()
    robots = (SITIO / "robots.txt").read_text(encoding="utf-8")
    xml = SITIO / "sitemap.xml"
    if publicar and borrador:
        errores.append("El sitio está en borrador. Revisa config.yml antes de publicar.")
    if borrador:
        if xml.exists() or "Disallow: /" not in robots:
            errores.append("Las reglas de borrador no coinciden con la configuración.")
    else:
        if f"Sitemap: {base}/sitemap.xml" not in robots or "Disallow: /" in robots:
            errores.append("Revisa robots.txt y la URL del sitemap.")
        for nodo in ET.parse(xml).findall("s:url", NS):
            url = nodo.findtext("s:loc", default="", namespaces=NS)
            fotos = [n.text for n in nodo.findall("i:image/i:loc", NS)]
            if (not url.startswith(base + "/") or url in mapa or len(set(fotos)) != len(fotos)
                    or any(not f or not f.startswith(base + "/img/") for f in fotos)):
                errores.append(f"Entrada de sitemap inválida o repetida en {url}.")
            mapa[url] = fotos
        if base + "/" not in mapa:
            errores.append("La portada falta en el sitemap.")
    for archivo in sorted(SITIO.rglob("*.html")):
        ruta = "/" + archivo.relative_to(SITIO).as_posix().removesuffix("index.html")
        paginas[ruta] = Pagina(archivo)
    if "/404.html" not in paginas or "/" not in paginas:
        errores.append("Falta la portada o 404.html.")
    for ruta, pag in paginas.items():
        url = base + ruta
        enlaces = referencias[ruta] = set()
        robots_meta = ", ".join(pag.meta("robots")).lower()
        can = [a.get("href") for a in pag.etiquetas_de("link") if a.get("rel") == "canonical"]
        if len(can) != 1 or len(pag.etiquetas_de("h1")) != 1 or len(pag.etiquetas_de("title")) != 1:
            errores.append(f"{ruta} debe tener una canónica, un h1 y un title.")
        if pag.meta("refresh"):
            destino = pag.meta("refresh")[0].partition("url=")[2]
            if not destino or can != [urljoin(url, destino).split("#")[0]] or url in mapa:
                errores.append(f"Traslado incoherente en {ruta}.")
        elif "noindex" not in robots_meta:
            indices.add(url)
            if ruta == "/404.html" or borrador or can != [url]:
                errores.append(f"Indexación o canónica inesperada en {ruta}.")
            descripcion = pag.meta("description")
            if not pag.titulo.strip() or len(descripcion) != 1 or not descripcion[0].strip():
                errores.append(f"Falta título o descripción en {ruta}.")
            if pag.titulo in titulos or tuple(descripcion) in descripciones:
                avisos.append(f"Título o descripción repetidos en {ruta}.")
            titulos.add(pag.titulo)
            descripciones.add(tuple(descripcion))
            if pag.meta("og:url") != [url] or pag.meta("og:title") != [pag.titulo]:
                errores.append(f"Open Graph incoherente en {ruta}.")
        if pag.meta("og:image"):
            foto = urlsplit(pag.meta("og:image")[0])
            if foto.netloc != urlsplit(base).netloc or foto.scheme != "https":
                errores.append(f"Revisa la dirección de la imagen social en {ruta}.")
            else:
                with Image.open(SITIO / unquote(foto.path).lstrip("/")) as imagen:
                    if (pag.meta("og:image:width") != [str(imagen.width)] or
                            pag.meta("og:image:height") != [str(imagen.height)] or
                            not any(pag.meta("og:image:alt"))):
                        errores.append(f"Revisa las dimensiones o el alt de Open Graph en {ruta}.")
        obras = []
        for texto in pag.esquemas:
            grafo = json.loads(texto)
            for nodo in grafo.get("@graph", [grafo]):
                if nodo.get("@type") == "VisualArtwork" and url in mapa:
                    obras.append(nodo)
                    if nodo["url"] != url or nodo["image"] != mapa[url] or not mapa[url]:
                        errores.append(f"Las fotos del marcado y el sitemap difieren en {ruta}.")
        if mapa.get(url) and len(obras) != 1:
            errores.append(f"Falta una ficha VisualArtwork única en {ruta}.")
        if url in mapa and any("obra-imagen-principal" in a.get("class", "").split()
                               for _, a in pag.etiquetas) and not mapa[url]:
            errores.append(f"La obra de {ruta} debe tener imágenes en el mapa.")
        ids = [a["id"] for _, a in pag.etiquetas if "id" in a]
        if len(ids) != len(set(ids)):
            errores.append(f"Identificadores HTML repetidos en {ruta}.")
        refs = mapa.get(url, []) + pag.meta("og:image") + pag.meta("twitter:image")
        for tag, a in pag.etiquetas:
            if tag == "img" and not all(a.get(k, "").strip() for k in ("src", "alt", "width", "height")):
                errores.append(f"Imagen sin origen, tamaño o texto alternativo en {ruta}.")
            for atributo in ("src", "href"):
                if a.get(atributo):
                    refs.append(a[atributo])
            if "srcset" in a:
                for candidato in a["srcset"].split(","):
                    refs.append(candidato.split()[0])
            if tag == "a" and a.get("href"):
                link = urlsplit(urljoin(url, a["href"]))
                if link.netloc == urlsplit(base).netloc and link.path in paginas:
                    enlaces.add(link.path)
        for ref in set(refs):
            destino = urlsplit(urljoin(url, ref))
            if destino.netloc != urlsplit(base).netloc:
                continue
            r = unquote(destino.path)
            if r in paginas:
                if destino.fragment and not any(a.get("id") == unquote(destino.fragment)
                                                  for _, a in paginas[r].etiquetas):
                    errores.append(f"Ancla sin destino en {ruta} hacia {ref}.")
            else:
                archivo = SITIO / r.lstrip("/")
                if not archivo.is_file():
                    errores.append(f"Enlace interno roto en {ruta} hacia {ref}.")
                elif archivo not in recursos:
                    recursos.add(archivo)
                    if archivo.suffix in (".jpg", ".webp"):
                        with Image.open(archivo) as imagen:
                            imagen.verify()
    if indices != set(mapa):
        errores.append(f"El sitemap y las canónicas indexables difieren en {sorted(indices ^ set(mapa))}.")
    vistos = set()
    cola = ["/"]
    while cola:
        r = cola.pop()
        if r not in vistos:
            vistos.add(r)
            cola.extend(referencias.get(r, ()))
    for huerfana in sorted(indices - {base + r for r in vistos}):
        errores.append(f"Sin camino de enlaces desde la portada hasta {huerfana}.")
    for aviso in avisos:
        print(f"AVISO: {aviso}")
    if errores:
        raise ValueError("\n".join(errores))
    print(f"OK: {len(paginas)} HTML, {len(indices)} URL canónicas indexables, "
          f"{sum(map(len, mapa.values()))} imágenes en el mapa y {len(recursos)} recursos locales.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publicar", action="store_true", help="detener la publicación de borradores")
    args = parser.parse_args()
    try:
        verificar(args.publicar)
    except (ValueError, KeyError, OSError, ET.ParseError, yaml.YAMLError) as exc:
        raise SystemExit(f"ERROR: {exc}")
