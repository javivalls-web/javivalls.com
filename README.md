# javivalls.com: generador de la web

Esta carpeta contiene un generador sencillo en Python. Tú editas textos y fotos; el script
`build.py` crea la web completa (HTML y CSS planos) en la carpeta `site/`.

**Estado:** portfolio publicado mediante GitHub Pages. Los cambios se editan en los archivos fuente y se publican al subirlos a la rama `main`.

## Qué necesitas (Windows)

1. **Python 3.10 o superior**, desde python.org. Durante la instalación, marca la casilla
   "Add python.exe to PATH".
2. Abre una terminal dentro de esta carpeta (en el Explorador de archivos, escribe `cmd` en la
   barra de direcciones y pulsa Intro).
3. Instala las dependencias, una sola vez:

       py -m pip install -r requirements.txt

## Uso diario

    py build.py --servir

Genera la web y la muestra en http://localhost:8000. Para pararla, pulsa Ctrl+C.
Si cambias algo, para el servidor y vuelve a ejecutar el comando.
(`py build.py` a secas solo genera la carpeta `site/`.)

Si hay un error en algún archivo, el script lo explica y **no toca** la versión anterior de `site/`.

## Añadir una obra

Crea una carpeta nueva dentro de `obras/<sección>/`. El nombre de la carpeta forma parte de la
dirección web: solo minúsculas, números y guiones (ej.: `sin-titulo-3`). Dentro, pon las fotos
y un archivo `obra.md`:

    obras/diario/tornado/
      obra.md
      01.jpg        ← la primera (por orden alfabético) es la imagen principal
      02.jpg        ← opcional: detalles u otras vistas

Contenido de `obra.md` (copia el de `tornado` y cámbialo):

    ---
    titulo: Tornado
    anio: 2023-2026
    tecnica: Óleo sobre tablero de contrachapado
    medidas: 73 × 92 cm
    orden: 1
    alt: Descripción breve de la imagen, para personas que no pueden verla.
    ---
    Aquí va el texto de la obra, en párrafos separados por una línea en blanco.

- Obligatorios: `titulo`, `anio`, `tecnica`, `medidas`.
- Opcionales: `orden` (número; las obras salen de menor a mayor), `alt`, `visible: false`
  (para tener una obra preparada sin publicarla).
- Si un valor lleva dos puntos, escríbelo entre comillas.
- Guarda siempre los archivos como **UTF-8** (Bloc de notas: Guardar como > Codificación: UTF-8).

El script crea tres tamaños de cada foto, las convierte a JPEG y **elimina los metadatos**
(por ejemplo, la ubicación GPS). Usa fotos de la mejor calidad posible, al menos 1600 px de ancho.

## Textos en varios idiomas

Cada texto (statement, bio y la historia de cada obra) puede tener traducciones. Cuando hay más de un idioma, aparecen mediante **pestañas accesibles**: solo se muestra un idioma cada vez. Se puede cambiar con ratón, teclado o pantalla táctil.

El archivo principal es el español; las traducciones llevan el código del idioma antes de `.md`:

    contenido/diario/statement.md       ← español
    contenido/diario/statement.ca.md    ← valenciano
    contenido/diario/statement.en.md    ← inglés
    contenido/diario/statement.de.md    ← alemán

En las obras, igual: `obra.md` (con la cabecera y el texto en español) y `obra.ca.md`, `obra.en.md`,
`obra.de.md` (solo el texto, sin cabecera).

**Traducir es siempre opcional.** Si un archivo de traducción no existe, ese idioma simplemente no
aparece. Si un texto solo está en español, se muestra sin etiquetas ni índice.

Qué NO se traduce: el menú, los títulos de las secciones, la ficha técnica de cada obra (año, técnica,
medidas) y la descripción de la imagen (`alt`). Los idiomas y su orden se cambian en `config.yml`.

## Otros textos

- Statement de cada sección: `contenido/<sección>/statement.md`
- Bio y contacto: `contenido/paginas/bio.md` y `contenido/paginas/contacto.md`
- Nombres de las secciones, menú y obra de portada: `config.yml`

Contacto sigue diciendo "Texto pendiente".

## Fotografías de BIO

Las fotografías personales se guardan en `contenido/paginas/bio-fotos/`. La lista, el texto alternativo y el pie de foto opcional se editan en `contenido/paginas/bio-fotos.yml`. Para añadir una foto, copia el archivo a esa carpeta y añade una entrada al YAML con `archivo` y `alt`; `pie` es opcional.

En cada visita a BIO se elige una fotografía al azar, evitando repetir la última imagen mostrada en la misma pestaña del navegador. La imagen no cambia mientras se lee la página. El generador crea tamaños optimizados y elimina metadatos de las copias publicadas.

## Antes de publicar

- En `config.yml`, cambia `borrador: true` a `false`. Con `true`, la web muestra un aviso y pide
  a los buscadores que no la indexen.
- Antes de publicar: elegir y configurar el alojamiento, conectar el dominio (DNS), revisar
  accesibilidad y rendimiento con la web real. Las fuentes Instrument Serif e Instrument Sans
  se cargan desde Google Fonts; si se prefiere no depender de ese servicio, habrá que alojarlas localmente.
- Se han probado el generador y las páginas en Linux con un navegador automático. **No se ha
  probado en Windows**: si algo falla, copia el mensaje de error tal cual.


## SEO y publicación

El generador crea automáticamente títulos y descripciones por página, URL canónica, etiquetas Open Graph y Twitter Cards, datos estructurados para la persona y las obras, `robots.txt` y `sitemap.xml`. Las páginas sin contenido publicado (por ejemplo, secciones sin obras y Contacto mientras conserve el texto provisional) llevan `noindex` y no se incluyen en el sitemap.

Las traducciones se presentan como pestañas dentro de la misma URL; por eso no se generan etiquetas `hreflang` ni páginas indexables independientes por idioma. Para posicionar cada idioma como una página separada habría que cambiar la arquitectura de URLs.

Después de modificar el proyecto, ejecuta `py build.py` para regenerar `site/`. GitHub Actions vuelve a generar esa carpeta al publicar en `main`.
