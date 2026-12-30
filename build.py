#!/usr/bin/env python3
"""Generador de la web javivalls.com.

Lee config.yml, contenido/ y obras/, y escribe una web estática en site/.

Uso:
    py build.py            genera la web en la carpeta site/
    py build.py --servir   genera la web y la muestra en http://localhost:8000

Ver README.md para la estructura de carpetas y cómo añadir una obra.
"""
import argparse
import datetime
import functools
import http.server
import io
import hashlib
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
import re
import shutil
import socketserver
import sys
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from PIL import Image, ImageOps, features

RAIZ = Path(__file__).parent.resolve()
CONFIG = RAIZ / "config.yml"
OBRAS = RAIZ / "obras"
CONTENIDO = RAIZ / "contenido"
PLANTILLAS = RAIZ / "plantillas"
ESTATICO = RAIZ / "estatico"
DESTINO_FINAL = RAIZ / "site"        # carpeta que se publica
SALIDA = RAIZ / ".site-nuevo"          # carpeta de trabajo; solo sustituye a "site" si todo va bien

ANCHOS = [240, 360, 480, 600, 720, 960, 1200, 1600]  # anchos (px) de las copias de cada imagen
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".webp"}
SLUG_VALIDO = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CAMPOS_OBRA = ["titulo", "tecnica", "medidas"]
CODIGO_IDIOMA = re.compile(r"^[a-z]{2,3}$")
IDIOMAS_DEFECTO = [
    {"codigo": "es", "nombre": "Español"},
    {"codigo": "ca", "nombre": "Valencià"},
    {"codigo": "en", "nombre": "English"},
    {"codigo": "de", "nombre": "Deutsch"},
]


class ErrorContenido(Exception):
    """Error en los archivos de contenido, con un mensaje pensado para leerse."""


def rel(ruta: Path) -> str:
    try:
        return str(ruta.relative_to(RAIZ))
    except ValueError:
        return str(ruta)


# --------------------------------------------------------------------------
# Lectura de archivos de texto
# --------------------------------------------------------------------------
def leer_texto(ruta: Path) -> str:
    try:
        return ruta.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ErrorContenido(
            f"{rel(ruta)}: el archivo no está guardado como UTF-8. Ábrelo y "
            "guárdalo de nuevo con codificación UTF-8 (en el Bloc de notas: "
            "Archivo > Guardar como > Codificación: UTF-8)."
        )


def leer_markdown(ruta: Path):
    """Devuelve (cabecera como dict, cuerpo como HTML)."""
    texto = leer_texto(ruta).lstrip()
    meta, cuerpo = {}, texto
    if texto.startswith("---"):
        partes = texto.split("---", 2)
        if len(partes) < 3:
            raise ErrorContenido(
                f"{rel(ruta)}: la cabecera empieza con --- pero no se cierra con otro ---."
            )
        try:
            meta = yaml.safe_load(partes[1]) or {}
        except yaml.YAMLError as error:
            raise ErrorContenido(
                f"{rel(ruta)}: error en la cabecera ({error}). Si un valor lleva "
                "dos puntos, escríbelo entre comillas."
            )
        if not isinstance(meta, dict):
            raise ErrorContenido(f"{rel(ruta)}: la cabecera debe ser una lista de campos 'nombre: valor'.")
        cuerpo = partes[2]
    html = Markup(markdown.markdown(cuerpo.strip(), extensions=["sane_lists"]))
    return meta, html


def cargar_textos(base: Path, idiomas: list):
    """Lee <base>.md (idioma principal) y <base>.<codigo>.md (traducciones, opcionales).

    Devuelve (cabecera del archivo principal, lista de bloques con codigo, nombre y html).
    Los idiomas que no tienen archivo se omiten sin más: traducir es siempre opcional.
    """
    meta, bloques = {}, []
    for posicion, idioma in enumerate(idiomas):
        sufijo = ".md" if posicion == 0 else f".{idioma['codigo']}.md"
        archivo = base.with_name(base.name + sufijo)
        if not archivo.exists():
            continue
        cabecera, html = leer_markdown(archivo)
        if posicion == 0:
            meta = cabecera
        bloques.append({"codigo": idioma["codigo"], "nombre": idioma["nombre"], "html": html})
    return meta, bloques


def cargar_config() -> dict:
    if not CONFIG.exists():
        raise ErrorContenido("No encuentro config.yml junto a build.py.")
    try:
        config = yaml.safe_load(leer_texto(CONFIG)) or {}
    except yaml.YAMLError as error:
        raise ErrorContenido(f"config.yml: error de formato ({error}).")
    for clave in ("sitio", "secciones", "paginas"):
        if clave not in config:
            raise ErrorContenido(f"config.yml: falta el apartado '{clave}'.")
    sitio = config["sitio"]
    url = urlsplit(str(sitio.get("url_base", "")))
    if url.scheme != "https" or not url.hostname or url.path.rstrip("/") or url.query or url.fragment:
        raise ErrorContenido("config.yml: url_base debe ser un dominio HTTPS sin subcarpetas.")
    if not isinstance(sitio.get("borrador"), bool):
        raise ErrorContenido("config.yml: indica borrador: true o false.")
    usados = {"css", "js", "img"}
    for elemento in config["secciones"] + config["paginas"]:
        if not all(isinstance(elemento.get(k, True), bool) for k in ("visible", "mantener_rutas")):
            raise ErrorContenido("config.yml: usa true o false sin comillas para visible y mantener_rutas.")
        if elemento.get("slug") in usados:
            raise ErrorContenido(f"Slug repetido o reservado: {elemento['slug']}.")
        usados.add(elemento.get("slug"))
        slug = str(elemento.get("slug", ""))
        if not SLUG_VALIDO.match(slug):
            raise ErrorContenido(
                f"config.yml: el slug '{slug}' no es válido. Usa solo minúsculas, "
                "números y guiones (ej.: forma-en-disputa)."
            )
    idiomas = config.get("idiomas") or IDIOMAS_DEFECTO
    for idioma in idiomas:
        if not CODIGO_IDIOMA.match(str(idioma.get("codigo", ""))) or not idioma.get("nombre"):
            raise ErrorContenido(
                "config.yml: cada idioma necesita 'codigo' (2 o 3 letras minúsculas, ej.: es) y 'nombre'."
            )
    if len({i["codigo"] for i in idiomas}) != len(idiomas):
        raise ErrorContenido("config.yml: hay códigos de idioma repetidos.")
    config["idiomas"] = idiomas
    return config


# --------------------------------------------------------------------------
# Imágenes
# --------------------------------------------------------------------------
def procesar_imagen(origen: Path, carpeta_destino: Path, url_destino: str,
                    nombre_web: str = "", conservar_jpg: bool = True) -> dict:
    """Genera JPEG y, si ahorra peso, una serie WebP. Respeta las direcciones históricas."""
    try:
        imagen = Image.open(origen)
        imagen.load()
        perfil = imagen.info.get("icc_profile")
        imagen = ImageOps.exif_transpose(imagen)
    except Exception as error:  # noqa: BLE001 - se explica al usuario
        raise ErrorContenido(f"{rel(origen)}: no se puede abrir la imagen ({error}).")

    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGB", imagen.size, (255, 255, 255))
        fondo.paste(imagen, mask=imagen.split()[3])
        imagen = fondo
    else:
        imagen = imagen.convert("RGB")

    if perfil:  # convertir a sRGB para que los colores no cambien en el navegador
        try:
            from PIL import ImageCms

            origen_perfil = ImageCms.ImageCmsProfile(io.BytesIO(perfil))
            imagen = ImageCms.profileToProfile(
                imagen, origen_perfil, ImageCms.createProfile("sRGB"), outputMode="RGB"
            )
        except Exception as error:
            print(f"Aviso: no se pudo convertir el perfil de {rel(origen)} a sRGB: {error}")

    ancho, alto = imagen.size
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    raiz = nombre_web or origen.stem
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", raiz):
        raise ErrorContenido(f"{rel(origen)}: revisa el nombre público de la imagen.")
    # Se mantienen las direcciones históricas sin ampliar los originales pequeños.
    historicos = {min(a, ancho) for a in (480, 960, 1600)}
    jpg, webp = [], []
    for w in sorted({min(a, ancho) for a in ANCHOS}):
        h = max(1, round(alto * w / ancho))
        copia = imagen if w == ancho else imagen.resize((w, h), Image.Resampling.LANCZOS)
        prefijo = origen.stem if conservar_jpg and w in historicos else raiz
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", prefijo):
            raise ErrorContenido(f"{rel(origen)}: usa un nombre sin espacios para un JPEG histórico.")
        ruta = carpeta_destino / f"{prefijo}-{w}.jpg"
        if ruta.exists():
            raise ErrorContenido(f"Dos imágenes producen el mismo archivo: {rel(ruta)}")
        copia.save(ruta, "JPEG", quality=85, optimize=True, progressive=True)
        jpg.append((w, ruta))
        if features.check("webp"):
            buf = io.BytesIO()
            copia.save(buf, "WEBP", quality=87, method=4)
            webp.append((w, buf.getvalue()))
    # Un formato por conjunto. Ningún candidato WebP puede pesar más que el JPEG.
    alternas = []
    if (webp and all(len(b) < r.stat().st_size for (_, b), (_, r) in zip(webp, jpg))
            and sum(len(b) for _, b in webp) <= .92 * sum(r.stat().st_size for _, r in jpg)):
        for w, contenido in webp:
            ruta = carpeta_destino / f"{raiz}-{w}.webp"
            ruta.write_bytes(contenido)
            alternas.append((w, ruta))

    def srcset(lista):
        return ", ".join(f"{url_destino}/{ruta.name} {w}w" for w, ruta in lista)

    ancho_src, archivo_src = max((v for v in jpg if v[0] <= 960), key=lambda v: v[0])
    proporcion = ancho / alto
    return {
        "src": f"{url_destino}/{archivo_src.name}",
        "srcset": srcset(jpg),
        "webp": srcset(alternas),
        "ancho": ancho_src, "alto": max(1, round(alto * ancho_src / ancho)),
        "grande": f"{url_destino}/{jpg[-1][1].name}",
        "ancho_grande": jpg[-1][0], "alto_grande": max(1, round(alto * jpg[-1][0] / ancho)),
        # Estas fórmulas corresponden a .marco, .portada y .obra-imagen-principal.
        "tam_galeria": (
            "(max-width: 38rem) calc(45vw - 0.45rem), "
            f"min(90vw, clamp({15*proporcion:.3f}rem, {21*proporcion:.3f}vw, {19*proporcion:.3f}rem))"
        ),
        "tam_portada": (
            "(max-width: 60rem) 90vw, "
            f"min(51.24vw, 46.5rem, {78*proporcion:.3f}vh, {60*proporcion:.3f}rem)"
        ),
        "tam_obra": (
            "(max-width: 60rem) 90vw, "
            f"min(90vw, 56rem, calc({100*proporcion:.3f}vh - {7*proporcion:.3f}rem))"
        )
    }


# --------------------------------------------------------------------------
# Fotografías personales de BIO
# --------------------------------------------------------------------------
def cargar_fotos_bio() -> list:
    """Procesa las fotografías personales descritas en bio-fotos.yml."""
    manifiesto = CONTENIDO / "paginas" / "bio-fotos.yml"
    carpeta = CONTENIDO / "paginas" / "bio-fotos"
    if not manifiesto.exists():
        return []
    try:
        elementos = yaml.safe_load(leer_texto(manifiesto)) or []
    except yaml.YAMLError as error:
        raise ErrorContenido(f"{rel(manifiesto)}: error de formato ({error}).")
    if not isinstance(elementos, list):
        raise ErrorContenido(f"{rel(manifiesto)}: debe contener una lista de fotografías.")
    fotos = []
    for indice, elemento in enumerate(elementos, 1):
        if not isinstance(elemento, dict) or not elemento.get("archivo") or not elemento.get("alt"):
            raise ErrorContenido(f"{rel(manifiesto)}: cada fotografía necesita 'archivo' y 'alt'.")
        nombre = Path(str(elemento["archivo"]).strip()).name
        origen = carpeta / nombre
        if not origen.is_file() or origen.parent != carpeta:
            raise ErrorContenido(f"{rel(manifiesto)}: no encuentro la fotografía '{nombre}' en {rel(carpeta)}.")
        datos = procesar_imagen(origen, SALIDA / "img" / "bio", "/img/bio")
        fotos.append({
            **datos,
            "alt": str(elemento["alt"]),
            "pie": str(elemento.get("pie") or ""),
            "portada": bool(elemento.get("portada", False)),
            "id": indice,
        })
    return fotos


# --------------------------------------------------------------------------
# Obras
# --------------------------------------------------------------------------
def cargar_obras(seccion: dict, idiomas: list) -> list:
    carpeta_seccion = OBRAS / seccion["slug"]
    obras = []
    if not carpeta_seccion.is_dir():
        return obras
    for carpeta in sorted(p for p in carpeta_seccion.iterdir() if p.is_dir()):
        archivo = carpeta / "obra.md"
        if not archivo.exists():
            print(f"  Aviso: {rel(carpeta)} no tiene obra.md; se ignora.")
            continue
        if not SLUG_VALIDO.match(carpeta.name):
            raise ErrorContenido(
                f"{rel(carpeta)}: el nombre de la carpeta debe tener solo minúsculas, "
                "números y guiones (ej.: tornado, sin-titulo-3)."
            )
        meta, textos = cargar_textos(carpeta / "obra", idiomas)
        if carpeta.name == "statement":
            raise ErrorContenido(f"{rel(archivo)}: la ruta statement está reservada.")
        for flag in ("visible", "mostrar_texto", "conservar_jpg"):
            if flag in meta and not isinstance(meta[flag], bool):
                raise ErrorContenido(f"{rel(archivo)}: usa true o false sin comillas para {flag}.")
        faltan = [c for c in CAMPOS_OBRA if meta.get(c) in (None, "")]
        if faltan:
            raise ErrorContenido(f"{rel(archivo)}: faltan campos obligatorios: {', '.join(faltan)}.")
        if meta.get("visible", True) is False:
            print(f"  Obra oculta (visible: false): {rel(carpeta)}")
            continue
        manifiesto_imagenes = meta.get("imagenes")
        fotos_con_alt = []
        if manifiesto_imagenes is not None:
            if not isinstance(manifiesto_imagenes, list) or not manifiesto_imagenes:
                raise ErrorContenido(f"{rel(archivo)}: 'imagenes' debe ser una lista no vacía de archivos y textos alt.")
            for elemento in manifiesto_imagenes:
                if not isinstance(elemento, dict) or not elemento.get("archivo"):
                    raise ErrorContenido(f"{rel(archivo)}: cada elemento de 'imagenes' necesita 'archivo' y, preferiblemente, 'alt'.")
                nombre_foto = Path(str(elemento["archivo"]).strip()).name
                foto = carpeta / nombre_foto
                if not foto.is_file() or foto.parent != carpeta or foto.suffix.lower() not in EXTENSIONES_IMAGEN:
                    raise ErrorContenido(f"{rel(archivo)}: no encuentro la imagen '{nombre_foto}' declarada en 'imagenes'.")
                detalle = len(fotos_con_alt)
                alternativa = (f"Detalle {detalle} de {meta['titulo']}" if detalle
                               else meta.get("alt") or meta["titulo"])
                fotos_con_alt.append((foto, str(elemento.get("alt") or alternativa)))
        else:
            fotos = sorted(p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES_IMAGEN)
            if not fotos:
                raise ErrorContenido(f"{rel(carpeta)}: no hay ninguna imagen (.jpg, .png o .webp).")
            titulo_provisional = str(meta["titulo"])
            anio_provisional = str(meta.get("anio") or "").strip()
            alt_provisional = str(meta.get("alt") or (f"{titulo_provisional}, {anio_provisional}" if anio_provisional else titulo_provisional))
            fotos_con_alt = [(foto, alt_provisional if indice == 0 else f"Detalle de {titulo_provisional}") for indice, foto in enumerate(fotos)]
        titulo = str(meta["titulo"])
        anio = str(meta.get("anio") or "").strip()
        url = f"/{seccion['slug']}/{carpeta.name}/"
        raiz = str(meta.get("nombre_imagen") or carpeta.name)
        if not SLUG_VALIDO.fullmatch(raiz):
            raise ErrorContenido(f"{rel(archivo)}: nombre_imagen debe usar minúsculas, números y guiones.")
        tipo = str(meta.get("disciplina") or "Obra")
        medio, _, soporte = str(meta["tecnica"]).partition(" sobre ")
        imagenes = []
        for indice, (foto, alt_foto) in enumerate(fotos_con_alt):
            sufijo = f"-detalle-{indice:02d}" if indice else ""
            datos = procesar_imagen(
                foto, SALIDA / "img" / seccion["slug"] / carpeta.name,
                f"/img/{seccion['slug']}/{carpeta.name}", raiz + sufijo, meta.get("conservar_jpg", False)
            )
            datos["alt"] = alt_foto
            imagenes.append(datos)

        # Conserva las URL JPEG antiguas de las obras renombradas.
        if meta.get("alias_imagenes"):
            alias = str(meta["alias_imagenes"])
            if not SLUG_VALIDO.fullmatch(alias) or alias == carpeta.name:
                raise ErrorContenido(f"{rel(archivo)}: alias_imagenes no válido.")
            origen_alias = SALIDA / "img" / seccion["slug"] / carpeta.name
            destino_alias = SALIDA / "img" / seccion["slug"] / alias
            if destino_alias.exists():
                raise ErrorContenido(f"Alias de imágenes duplicado: {alias}.")
            destino_alias.mkdir(parents=True)
            for jpeg in origen_alias.glob("*.jpg"):
                shutil.copy2(jpeg, destino_alias / jpeg.name)
        obras.append(
            {
                "seccion": seccion["slug"],
                "slug": carpeta.name,
                "url": url,
                "titulo": titulo,
                "disciplina": tipo,
                "medio": meta.get("medio") or medio,
                "soporte": meta.get("soporte") or soporte,
                "titulo_seo": meta.get("titulo_seo"),
                "descripcion_seo": meta.get("descripcion_seo"),
                "anio": anio,
                "tecnica": str(meta["tecnica"]),
                "medidas": str(meta["medidas"]),
                "orden": meta.get("orden", 999),
                "textos": textos,
                "mostrar_texto": meta.get("mostrar_texto", True),
                "imagenes": imagenes,
                "principal": imagenes[0],
            }
        )
    obras.sort(key=lambda o: (o["orden"], o["titulo"].lower()))
    return obras


# --------------------------------------------------------------------------
# Generación de páginas
# --------------------------------------------------------------------------
class Generador:
    def __init__(self, config: dict):
        self.config = config
        self.entorno = Environment(
            loader=FileSystemLoader(str(PLANTILLAS)),
            autoescape=select_autoescape(["html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.urls = {}
        self.entorno.globals["version"] = {
            k: hashlib.sha256((ESTATICO / f).read_bytes()).hexdigest()[:10]
            for k, f in {"css": "css/estilo.css", "js": "js/interacciones.js"}.items()
        }

    def escribir(self, url: str, plantilla: str, *, indexable: bool = True, **contexto):
        sitio = self.config["sitio"]
        base = str(sitio.get("url_base", "")).rstrip("/")
        contexto.setdefault("sitio", sitio)
        contexto.setdefault("secciones", self.config["secciones"])
        contexto.setdefault("paginas", self.config["paginas"])
        contexto.setdefault("anio_actual", datetime.date.today().year)
        contexto.setdefault("canonical_url", f"{base}{url}")
        contexto.setdefault("meta_robots", "index, follow" if indexable and not sitio.get("borrador", True) else "noindex, follow")
        if contexto.get("foto_social"):
            foto = contexto["foto_social"]
            contexto["og_image"] = f"{base}{foto['grande']}"
            contexto["og_image_alt"] = foto["alt"]
        html = self.entorno.get_template(plantilla).render(**contexto)
        destino = SALIDA / url.strip("/") / "index.html" if url != "/" else SALIDA / "index.html"
        if destino.exists():
            raise ErrorContenido(f"Se ha generado dos veces la ruta {url}.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")
        if indexable and not sitio.get("borrador", True):
            self.urls[url] = [im["grande"] for im in contexto.get("obra", {}).get("imagenes", [])]


def construir() -> None:
    """Genera la web en una carpeta temporal y, si no hay errores, sustituye a site/."""
    try:
        _construir()
    except BaseException:
        shutil.rmtree(SALIDA, ignore_errors=True)  # se conserva la versión anterior de site/
        raise
    try:
        if DESTINO_FINAL.exists():
            shutil.rmtree(DESTINO_FINAL)
        SALIDA.rename(DESTINO_FINAL)
    except OSError as error:
        raise ErrorContenido(
            f"No puedo sustituir la carpeta site/ ({error}). Para el servidor con Ctrl+C y cierra "
            "cualquier ventana que tenga abierta esa carpeta; luego vuelve a ejecutar."
        )
    print(f"Resultado en {rel(DESTINO_FINAL)}/")


def _construir() -> None:
    config = cargar_config()
    sitio = config["sitio"]
    email_contacto = str(sitio.get("email_contacto") or "").strip()
    if email_contacto and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email_contacto):
        raise ErrorContenido("config.yml: 'email_contacto' no parece una dirección de correo válida.")

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir()
    shutil.copytree(ESTATICO, SALIDA, dirs_exist_ok=True)

    secciones_conocidas = {s["slug"] for s in config["secciones"]}
    if OBRAS.is_dir():
        for carpeta in OBRAS.iterdir():
            if carpeta.is_dir() and carpeta.name not in secciones_conocidas:
                print(f"  Aviso: obras/{carpeta.name} no corresponde a ninguna sección de config.yml; se ignora.")

    # Una sección desactivada nunca puede alimentar la portada ni publicar fotos.
    ocultas = [s for s in config["secciones"] if not s.get("visible", True)]
    config["secciones"] = [s for s in config["secciones"] if s.get("visible", True)]
    config["paginas"] = [p for p in config["paginas"] if p.get("visible", True)]
    gen = Generador(config)
    obras_por_seccion = {
        seccion["slug"]: cargar_obras(seccion, config["idiomas"])
        for seccion in config["secciones"]
    }

    base = str(sitio.get("url_base", "")).rstrip("/")
    nombre = sitio["nombre"]
    persona_id = f"{base}/#persona"

    # La portada y las fichas comparten el mismo identificador de autor.
    todas = [o for lista in obras_por_seccion.values() for o in lista]
    clave = str(config.get("portada") or "")
    portada = next((o for o in todas if f"{o['seccion']}/{o['slug']}" == clave), None)
    if clave and portada is None:
        print(f"  Aviso: la portada '{clave}' no existe; se usa la primera obra disponible.")
    if portada is None and todas:
        portada = todas[0]

    persona_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": persona_id,
                "name": nombre,
                "url": f"{base}/",
                "description": sitio.get("descripcion", ""),
                "jobTitle": sitio.get("profesion", "Pintor y arquitecto"),
                "sameAs": [sitio["instagram_url"]] if sitio.get("instagram_url") else [],
                "knowsAbout": ["Pintura", "Dibujo", "Técnicas mixtas", "Procesos pictóricos", "Trabajo sobre madera y papel"],
                "homeLocation": {
                    "@type": "Place",
                    "name": "Oliva, Valencia, España"
                }
            },
            {
                "@type": "WebSite",
                "@id": f"{base}/#website",
                "url": f"{base}/",
                "name": nombre,
                "description": sitio.get("descripcion", ""),
                "publisher": {"@id": persona_id},
                "inLanguage": "es-ES"
            }
        ]
    }
    gen.escribir(
        "/", "inicio.html",
        titulo_pagina=sitio.get("titulo_seo") or nombre,
        descripcion=sitio.get("descripcion", ""),
        actual="", portada=portada, foto_social=portada["principal"] if portada else None,
        datos_estructurados=persona_jsonld
    )

    # Secciones, statement integrado en la página de colección y obras individuales.
    for seccion in config["secciones"]:
        slug_seccion = seccion["slug"]
        obras = obras_por_seccion[slug_seccion]
        titulo_seccion = seccion.get("titulo_seo") or f"{seccion['titulo']} | {nombre}"
        descripcion_seccion = seccion.get("descripcion") or f"Obras de {nombre} en {seccion['titulo']}."
        _, textos_statement = cargar_textos(CONTENIDO / slug_seccion / "statement", config["idiomas"])
        if not textos_statement:
            textos_statement = []

        lista_json = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": seccion["titulo"],
            "description": descripcion_seccion,
            "url": f"{base}/{slug_seccion}/",
            "inLanguage": "es-ES",
            "mainEntity": {
                "@type": "ItemList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i,
                        "item": {
                            "@type": "VisualArtwork",
                            "@id": f"{base}{o['url']}#obra",
                            "name": o["titulo"],
                            "url": f"{base}{o['url']}",
                            "image": f"{base}{o['principal']['grande']}"
                        }
                    }
                    for i, o in enumerate(obras, 1)
                ]
            }
        }
        gen.escribir(
            f"/{slug_seccion}/", "seccion.html",
            titulo_pagina=titulo_seccion,
            descripcion=descripcion_seccion,
            actual=slug_seccion, seccion=seccion, obras=obras,
            textos_statement=textos_statement,
            foto_social=obras[0]["principal"] if obras else None,
            datos_estructurados=lista_json if obras else None,
            indexable=bool(obras)
        )

        if textos_statement:
            gen.escribir(
                f"/{slug_seccion}/statement/", "traslado.html", indexable=False,
                titulo_pagina=titulo_seccion, descripcion=descripcion_seccion, actual=slug_seccion,
                destino=f"/{slug_seccion}/#texto-serie", encabezado=seccion["titulo"],
                canonical_url=f"{base}/{slug_seccion}/",
                meta_robots="noindex, follow" if sitio["borrador"] or not obras else "index, follow"
            )

        for posicion, obra in enumerate(obras):
            anterior = obras[posicion - 1] if posicion > 0 else None
            siguiente = obras[posicion + 1] if posicion < len(obras) - 1 else None
            url_absoluta = f"{base}{obra['url']}"
            referencia_anio = f", {obra['anio']}" if obra["anio"] else ""
            descripcion_obra = obra["descripcion_seo"] or (
                f"{obra['titulo']}{referencia_anio}. {obra['tecnica']}, {obra['medidas']}. "
                f"{nombre} · {seccion['titulo']}."
            )
            obra_jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "VisualArtwork",
                        "@id": f"{url_absoluta}#obra",
                        "name": obra["titulo"],
                        "creator": {"@type": "Person", "@id": persona_id, "name": nombre, "url": f"{base}/"},
                        "artform": obra["disciplina"],
                        "artMedium": obra["medio"],
                        "image": [f"{base}{foto['grande']}" for foto in obra["imagenes"]],
                        "url": url_absoluta,
                        "description": descripcion_obra,
                        "inLanguage": "es-ES",
                        "isPartOf": {
                            "@type": "CreativeWorkSeries",
                            "name": seccion["titulo"],
                            "url": f"{base}/{slug_seccion}/"
                        }
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": f"{base}/"},
                            {"@type": "ListItem", "position": 2, "name": seccion["titulo"], "item": f"{base}/{slug_seccion}/"},
                            {"@type": "ListItem", "position": 3, "name": obra["titulo"], "item": url_absoluta}
                        ]
                    }
                ]
            }
            if obra["soporte"]:
                obra_jsonld["@graph"][0]["artworkSurface"] = obra["soporte"]
            if re.fullmatch(r"\d{4}", obra["anio"]):
                obra_jsonld["@graph"][0]["dateCreated"] = obra["anio"]
            gen.escribir(
                obra["url"], "obra.html",
                titulo_pagina=obra["titulo_seo"] or f"{obra['titulo']} — {obra['tecnica']} | {nombre}",
                descripcion=descripcion_obra,
                actual=slug_seccion, seccion=seccion, obra=obra,
                anterior=anterior, siguiente=siguiente,
                foto_social=obra["principal"], datos_estructurados=obra_jsonld,
                indexable=True
            )


    # Direcciones antiguas de obras renombradas.
    import json
    mapa_redirecciones = RAIZ / "redirecciones-obras.json"
    if mapa_redirecciones.exists():
        redirecciones = json.loads(mapa_redirecciones.read_text(encoding="utf-8"))
        for anterior, nueva in redirecciones.items():
            destinos = {o["url"]: o for o in todas}
            if anterior in destinos or nueva not in destinos:
                raise ErrorContenido(f"Redirección de obra inválida: {anterior} -> {nueva}.")
            titulo = destinos[nueva]["titulo"]
            gen.escribir(anterior, "redireccion-obra.html", indexable=False,
                        titulo_pagina=f"{titulo} | {nombre}", descripcion=titulo,
                        encabezado=titulo, destino=nueva, canonical_url=base + nueva)

    # Bio y contacto.
    fotos_bio = cargar_fotos_bio() if any(p["slug"] == "bio" for p in config["paginas"]) else []
    for pagina in config["paginas"]:
        slug_pagina = pagina["slug"]
        _, textos = cargar_textos(CONTENIDO / "paginas" / slug_pagina, config["idiomas"])
        if not textos:
            principal = config["idiomas"][0]
            textos = [{
                "codigo": principal["codigo"],
                "nombre": principal["nombre"],
                "html": Markup("<p>Texto pendiente.</p>")
            }]
        plantilla = "bio.html" if slug_pagina == "bio" else ("contacto.html" if slug_pagina == "contacto" else "texto.html")
        contenido_pendiente = any("Texto pendiente" in str(bloque["html"]) for bloque in textos)
        contexto = {
            "titulo_pagina": pagina.get("titulo_seo") or f"{pagina['titulo']} | {nombre}",
            "descripcion": pagina.get("descripcion") or f"{pagina['titulo']} de {nombre}.",
            "actual": slug_pagina,
            "encabezado": pagina["titulo"],
            "migas": None,
            "textos": textos,
            "email_contacto": email_contacto
        }
        if slug_pagina in ("bio", "contacto"):
            autor = {"@type": "Person", "@id": persona_id, "name": nombre, "url": f"{base}/"}
            if sitio.get("instagram_url"):
                autor["sameAs"] = [sitio["instagram_url"]]
            contexto["datos_estructurados"] = {
                "@context": "https://schema.org",
                "@type": "ProfilePage" if slug_pagina == "bio" else "ContactPage",
                "name": contexto["titulo_pagina"], "url": f"{base}/{slug_pagina}/",
                "inLanguage": "es-ES", "mainEntity": autor, "isPartOf": {"@id": f"{base}/#website"}
            }
        if slug_pagina == "bio":
            contexto["fotos"] = fotos_bio
            if fotos_bio:
                retrato = next((f for f in fotos_bio if f.get("portada")), fotos_bio[0])
                contexto["foto_social"] = retrato
                autor["image"] = f"{base}{retrato['grande']}"
        indexable = not contenido_pendiente
        if slug_pagina == "contacto" and not email_contacto:
            indexable = False
        gen.escribir(f"/{slug_pagina}/", plantilla, indexable=indexable, **contexto)

    # Las antiguas direcciones de Laboratorio conservan una salida útil sin revelar borradores.
    for s in ocultas:
        if s.get("mantener_rutas"):
            for sufijo in ("", "statement/"):
                gen.escribir(f"/{s['slug']}/{sufijo}", "pausa.html", indexable=False,
                             titulo_pagina=f"{s['titulo']} | {nombre}", encabezado=s["titulo"],
                             descripcion=f"Proyectos de {nombre}.", actual="")

    # Página 404, reglas de rastreo y sitemap.
    html_404 = gen.entorno.get_template("404.html").render(
        sitio=sitio,
        secciones=config["secciones"],
        paginas=config["paginas"],
        anio_actual=datetime.date.today().year,
        titulo_pagina="Página no encontrada — Javi Valls",
        descripcion="La página que buscas no está disponible. Vuelve al portfolio de Javi Valls.",
        actual="",
        canonical_url=f"{base}/404.html",
        meta_robots="noindex, follow"
    )
    (SALIDA / "404.html").write_text(html_404, encoding="utf-8")

    if sitio.get("borrador", True):
        (SALIDA / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        (SALIDA / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
            encoding="utf-8"
        )
        ns = "http://www.google.com/schemas/sitemap-image/1.1"
        ET.register_namespace("image", ns)
        raiz = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for ruta, fotos in gen.urls.items():
            nodo = ET.SubElement(raiz, "url")
            ET.SubElement(nodo, "loc").text = base + ruta
            for foto in fotos:
                imagen = ET.SubElement(nodo, f"{{{ns}}}image")
                ET.SubElement(imagen, f"{{{ns}}}loc").text = base + foto
        ET.indent(raiz)
        ET.ElementTree(raiz).write(SALIDA / "sitemap.xml", encoding="utf-8", xml_declaration=True)

    total_imagenes = sum(len(o["imagenes"]) for o in todas)
    print(
        f"Listo: {len(config['secciones'])} secciones, {len(todas)} obras, "
        f"{total_imagenes} imágenes."
    )


def servir(puerto: int = 8000) -> None:
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DESTINO_FINAL))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", puerto), manejador) as servidor:
        print(f"Web disponible en http://localhost:{puerto}  (Ctrl+C para parar)")
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor detenido.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera la web javivalls.com")
    parser.add_argument("--servir", action="store_true", help="tras generar, mostrar la web en localhost:8000")
    argumentos = parser.parse_args()
    try:
        construir()
    except ErrorContenido as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        return 1
    if argumentos.servir:
        servir()
    return 0


if __name__ == "__main__":
    sys.exit(main())
