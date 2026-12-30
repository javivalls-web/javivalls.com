# javivalls.com

Sitio estático de Javi Valls. Las fuentes se editan una vez y el generador vuelve a crear `site/` en cada publicación. La copia de `site/` incluida permite revisar esta entrega sin procesar de nuevo las fotografías.

## Primera revisión en Windows

Descomprime el paquete fuera de tu repositorio. Abre una terminal en la carpeta que contiene `build.py`. Para revisar la entrega ya generada, ejecuta `py -m http.server 8000 --bind 127.0.0.1 --directory site`. Abre [localhost](http://localhost:8000/) y detén el servidor con Ctrl+C. Las rutas parten de la raíz del dominio y requieren un servidor local.

## Regenerar y validar

Usa Python 3.10 o superior. En macOS o Linux, sustituye `py` por `python3` y usa un entorno virtual. Instala las dependencias la primera vez o si han cambiado.

```shell
py -m pip install -r requirements.txt
py build.py --servir
```

Revisa [localhost](http://localhost:8000/) y detén el servidor con Ctrl+C. Para comprobar los archivos recién creados ejecuta el siguiente comando.

```shell
py verificar_seo.py --publicar
```

También puedes generar sin abrir un servidor mediante `py build.py`. El verificador comprueba archivos locales y nunca consulta Google. Una línea que empiece por ERROR requiere una corrección. AVISO pide revisión y permite continuar. Repite la generación después de cada cambio. La primera generación puede tardar por la conversión de imágenes.

## Dónde se edita cada cosa

- `config.yml` contiene la dirección pública, el correo, Instagram, la portada, el menú y los textos SEO generales. `presentacion` es el lema visible. `profesion` es la denominación en los datos de autor.
- `contenido/<serie>/statement.md` contiene el texto de la serie. Las páginas de Bio y Contacto están en `contenido/paginas/`. Para las traducciones utiliza los sufijos `.ca.md`, `.en.md` y `.de.md`. El selector cambia el texto dentro de la misma página.
- `contenido/paginas/bio-fotos.yml` ordena las fotografías personales. Marca solo una con `portada: true` para compartir Bio. Sin JavaScript se ve la primera.
- `obras/<serie>/<obra>/obra.md` contiene la ficha y el relato. La carpeta de la obra fija la URL. Conserva los nombres de las carpetas y fotografías ya publicadas.
- `plantillas/` define el HTML y `estatico/` contiene CSS, JS y favicon. La versión de CSS y JS cambia con su contenido. Si modificas el tamaño de las imágenes en CSS, comprueba los atributos `sizes` del generador y las plantillas.

## Añadir una pieza

Crea una carpeta nueva, por ejemplo `obras/diario/nueva-obra/`. Usa minúsculas sin acentos y guiones. Los nombres de archivo, incluidas las mayúsculas de la extensión, deben coincidir con las fotos guardadas en la carpeta. Escribe el siguiente bloque en `obra.md` y sustituye los valores de ejemplo.

```yaml
---
titulo: "Título de la obra"
anio: "2026"
disciplina: Pintura
tecnica: Óleo sobre madera
medidas: 60 × 40 cm
orden: 4
visible: false
mostrar_texto: true
nombre_imagen: nueva-obra-oleo
titulo_seo: "Título de la obra — Óleo sobre madera | Javi Valls"
descripcion_seo: "Escribe una frase propia con datos de la pieza y su contexto."
alt: "Describe brevemente lo que se aprecia en la imagen principal."
imagenes:
  - archivo: 01-principal.jpg
  - archivo: 02-detalle-01.jpg
    alt: "Indica qué se aprecia en este detalle."
---
Aquí empieza el relato si la pieza lo necesita.
```

Elimina las dos líneas del detalle si solo hay una foto. La primera imagen es la principal. Las demás se colocan al final en el orden declarado. Si omites la lista completa, el generador usa las imágenes de la carpeta por orden alfabético. Retira imágenes de pruebas para evitar que se publiquen por error. Añade traducciones del relato en `obra.ca.md`, `obra.en.md` y `obra.de.md`.

- Cambia `visible` a `true` para verla en local y publicarla. Usa `mostrar_texto: false` si la obra solo lleva ficha técnica e imágenes.
- Si faltan `titulo_seo` o `descripcion_seo`, se genera una versión basada en la ficha. Para un dibujo usa `disciplina: Dibujo`. Si la técnica no sigue la fórmula «medio sobre soporte», define también `medio` y `soporte` por separado.
- Las seis obras iniciales llevan `conservar_jpg: true` para mantener los enlaces existentes. Omite este campo en creaciones nuevas. Mantén estable `nombre_imagen` una vez publicado.
- `borrador: true` está reservado a pruebas locales. En ese caso usa `py verificar_seo.py` sin `--publicar`. Las secciones con `visible: false` no aportan fotos ni obras. Con `mantener_rutas: true` solo se conserva un aviso en sus dos antiguas direcciones. Si el repositorio es público, cualquier fuente subida puede seguir siendo legible allí.
- Un código de imagen de menor tamaño no equivale a mejor calidad. Verifica los tonos y las texturas en un dispositivo real al añadir obras.

## Publicación

Consulta INSTRUCCIONES-APLICACION.txt. La acción de GitHub se ejecuta en main o manualmente, genera, verifica y sube únicamente el directorio site. Mantén los originales fuera del área pública de Pages. No compartas el ZIP del proyecto como descarga pública.
