# javivalls.com — pintura y arquitectura

La web se genera desde archivos fuente mediante Python. Los textos se editan en `contenido/` y los datos de las obras en `obras/`; `build.py` crea el sitio estático dentro de `site/`.

## Requisitos y ejecución

Necesitas Python 3.10 o superior. Instala las dependencias con:

```bash
py -m pip install -r requirements.txt
```

Para generar el sitio:

```bash
py build.py
```

Para generar y abrir una vista local en `http://localhost:8000`:

```bash
py build.py --servir
```

Detén el servidor con `Ctrl+C`. Los cambios se editan en los archivos fuente, no directamente en `site/`, porque esa carpeta se regenera.

## Antes de publicar

1. En `config.yml`, revisa `sitio.email_contacto` y `sitio.instagram_url`. El correo configurado actualmente es una dirección personal de Gmail; puedes sustituirlo por una dirección del dominio cuando la tengas.
2. Comprueba los textos, traducciones, fotografías y fichas de obra.
3. Ejecuta `py build.py --servir` y revisa la web en ordenador y móvil.
4. Ejecuta `py build.py` y comprueba los cambios en `site/`.
5. Publica los archivos fuente en la rama `main`. GitHub Actions volverá a generar y publicar `site/`.

No sustituyas ni elimines la carpeta oculta `.git` al copiar estos archivos sobre tu repositorio existente.

En las obras de «La forma en disputa» se puede omitir el texto descriptivo con `mostrar_texto: false`; la ficha conserva título, año, técnica y medidas.

## Añadir una obra

Crea una carpeta dentro de `obras/<sección>/`, con un nombre en minúsculas, números y guiones. Añade `obra.md` y al menos una imagen:

```text
obras/forma-en-disputa/nueva-obra/
  obra.md
  01.jpg
  02.jpg  (opcional: detalle u otra vista)
```

Ejemplo de `obra.md`:

```yaml
---
titulo: "Título de la obra"
anio: "2027"
tecnica: "Óleo sobre tablero de contrachapado"
medidas: "27,5 × 40,5 cm"
orden: 4
alt: "Descripción visual breve y precisa de la imagen."
---
Texto de la obra, en párrafos separados por una línea en blanco.
```

Son obligatorios `titulo`, `tecnica` y `medidas`; `anio` es opcional. `orden` determina el orden de aparición. `visible: false` permite preparar una obra sin publicarla. Las imágenes se convierten a JPEG optimizado en varios tamaños y se eliminan sus metadatos.

## Textos y traducciones

Los textos principales están en español. Las traducciones opcionales se nombran con el código del idioma:

- `archivo.md`: español.
- `archivo.ca.md`: valenciano.
- `archivo.en.md`: inglés.
- `archivo.de.md`: alemán.

Las traducciones se muestran como pestañas dentro de la misma URL. Por tanto, el buscador indexa una URL canónica en español; no son páginas independientes por idioma y no se generan `hreflang`.

## Secciones

Las secciones se configuran en `config.yml`. Una sección con `visible: false` no aparece en la navegación y sus páginas no se incluyen en el índice del buscador. Se ha dejado Laboratorio en ese estado hasta que tenga obra suficiente para formar una sección con contenido.

El texto de cada proyecto se guarda en `contenido/<sección>/statement.md` y aparece integrado al final de su página de colección. Las antiguas direcciones `/statement/` se conservan para no romper enlaces, pero se marcan `noindex` y usan como canónica la página de colección.

## Fotografías de BIO

Las imágenes originales y sus descripciones están en `contenido/paginas/bio-fotos/` y `contenido/paginas/bio-fotos.yml`. Cada visita elige una fotografía distinta de la última mostrada en la misma pestaña; no cambia mientras se lee la página. Comprueba siempre que los textos `alt` describen la foto correcta.

## SEO y límites

El generador incorpora títulos y descripciones por página, URL canónica, etiquetas Open Graph y Twitter, datos estructurados de persona, colección y obra, sitemap, `robots.txt`, imágenes adaptables y carga prioritaria de la imagen principal.

Esto mejora la comprensión y rastreabilidad del sitio, pero no garantiza posiciones concretas en Google. El posicionamiento también depende de la calidad y singularidad del contenido, la reputación externa, enlaces relevantes, la demanda y la competencia. Para medir resultados, conecta el dominio a Google Search Console y revisa la indexación y las consultas reales después de publicar.

No se han añadido analítica, píxeles publicitarios ni cookies de seguimiento.


## Obras preparadas de «Diario de viaje»

Se han creado las fichas de «El cuervo» (2023) y «El gorrión» (2025), con textos en español, valenciano, inglés y alemán. Permanecen con `visible: false` hasta que se añadan sus fotografías. Consulta `INSTRUCCIONES-FOTOGRAFIAS-DIARIO.txt` para conocer las carpetas, los nombres de archivo y los pasos para activar y publicar las fichas. El cuervo admite una fotografía principal y dos detalles; el gorrión, una fotografía o escaneo completo.
