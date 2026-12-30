# Revisión del 30 de diciembre de 2026

- Se regeneró la salida `site/` desde las fuentes actuales. El ZIP de partida contenía una salida anterior al último diseño de galería.
- Se corrigió la correspondencia entre imágenes y textos de las piezas 2 y 3 en cuatro idiomas. Los relatos de La forma en disputa siguen ocultos.
- Se separaron títulos visibles y SEO, descripción de búsqueda, disciplina, medio y soporte. Gorrión figura como dibujo. Se mantienen los textos aprobados de las series.
- Se añadieron imágenes al mapa XML, campos de autor y obra en JSON-LD y dimensiones sociales. Los enlaces a JPEG y las direcciones de las fichas se conservan.
- Se ajustó la selección de tamaños, se incluyó WebP cuando aporta ahorro y se resolvió la doble petición de Bio. La foto para compartir Bio es la tercera.
- Se mantuvieron dos columnas móviles, altura común en escritorio, galerías sin leyendas y dos detalles al final de Cuervo. Se revisó el contraste del texto secundario. Las pestañas funcionan con teclado y las traducciones se leen en sucesión si falta JavaScript.
- Las antiguas páginas de texto de las series conducen a su sección mediante redirección HTML inmediata. Las dos rutas de Laboratorio conservan un aviso sin el texto de trabajo.
- Se añadió `verificar_seo.py` a la fase de construcción de GitHub Actions antes de subir el sitio. Bloquea errores de estructura y borradores. La prueba local no confirma el comportamiento del servidor ni la inclusión en Google.
