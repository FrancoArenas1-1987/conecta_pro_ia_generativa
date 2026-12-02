# Videos de biblioteca — revisión del 12 de noviembre de 2026

Se revisaron 23 PNG locales y el registro productivo (30 imágenes aprobadas). El VPS contiene 38 PNG y no tenía MP4 en imagenes_ig al inventariar. Se copiaron cinco fuentes aprobadas del VPS y se verificaron sus SHA-256 contra service_images.json. Tres copias locales diferían de sus equivalentes productivos; los anuncios se montaron con las fuentes aprobadas del VPS. No se modificaron imágenes existentes.

## Entregables

- hogar_sin_vueltas_v1: 20,07 segundos, electricidad, gasfitería y mudanzas.
- mascotas_bien_cuidadas_v1: 16,07 segundos, veterinaria y peluquería canina.
- Ambos: 1080 × 1920, 30 fps, H.264/yuv420p, AAC estéreo 48 kHz/192 kbps, GOP de 2 segundos, faststart y sin edit lists solicitado al exportar. Música de la biblioteca existente; sin locución.
- Galería local: output/video_ads/biblioteca_2026_11_12/revisar.html.
- MP4, portadas, captions y ficha de campañas subidos a una carpeta aislada de revisión bajo output/video_ads/revision_20261112 en producción. La ficha tiene enabled=false, aprobación pendiente y ninguna fecha de publicación.

## Verificación realizada

Los dos videos y la pieza general anterior se decodificaron completos con FFmpeg sin errores. Se verificaron audio no silencioso y sin clipping, cuadros, duración, resolución, codec, faststart y tamaño. Resultado en validacion_videos.json y cada validacion.json.

Los dos videos nuevos también pasaron el validador real del contenedor productivo con 100/100 y SHA-256 correcto. Esta prueba se ejecutó sin red y con los archivos en solo lectura. No se enviaron videos a Meta, no se crearon contenedores de publicación y no se puede afirmar aceptación real por Meta.

20 pruebas existentes de publicador, flujo y horarios pasaron: tests/test_instagram_graph_publisher.py, tests/test_instagram_publish_flow.py y tests/test_publish_schedule.py.

## Compatibilidad con la programación actual

El sistema ya implementa publicación de Instagram Reels, Stories y video en Facebook. La ruta de Facebook actual publica video por /videos; no equivale a una verificación de Facebook Reels.

Hay tres condiciones pendientes para integrar campañas preparadas:

1. El modo productivo es image_only. Conviene conservarlo como valor general y aplicar video_only únicamente al trabajo de campaña seleccionado, sin cambiar el resto de las publicaciones.
2. instagram_generate_video_from_image=false y el runner crea un borrador por ciclo. No existe una selección de esta ficha de campañas externas. Cambiar solo el modo o copiar archivos no basta para incorporar anuncios preparados.
3. La duración configurada es 8 segundos. El control de calidad marca estas piezas de 16–22 segundos fuera de tolerancia si se usa ese objetivo fijo. Debe usarse la duración validada de cada campaña.

La adaptación propuesta es seleccionar una campaña aprobada y habilitada dentro del runner existente, después de sus guardias de horario, intervalo y antispam, construir su borrador con portada, caption y video_qc, publicar con video_only por trabajo y persistir resultado por destino para evitar duplicados. Si no hay campaña elegible, continuar el ciclo de imágenes habitual. No activar generación de imágenes ni añadir un timer paralelo. La ficha actual no está conectada al runner.

También debe resolverse una URL de video accesible a Meta o el staging que ya implementa el publicador. instagram_public_base_url está vacío: el código dispone de staging de video no publicado en Meta como alternativa, pero ese camino no fue probado con estos archivos. Las URL de CDN temporales se deben resolver al publicar, no guardarlas como URL permanente de la campaña.

La fábrica de imágenes sigue deshabilitada. Publicación automática, carruseles y renovación de token permanecen activos. No se alteraron horarios, presupuestos ni credenciales.

## Siguientes líneas creativas

- Videos cortos por necesidad: mudanza, fuga de agua, electricidad, mascotas.
- Explicación en tres pasos: cuéntanos lo que necesitas, indica tu comuna, recibe contactos disponibles.
- Versiones de la misma campaña con ganchos distintos y etiquetas en el mensaje de WhatsApp para comparar consultas recibidas.
- Campaña para incorporar profesionales, con condiciones reales y claras.
- Rotación propuesta para revisar: publicidad general, hogar, mascotas y pieza educativa, alternadas con imágenes/carruseles existentes. Sin aumentar la frecuencia por defecto.

Referencia técnica primaria: https://github.com/fbsamples/reels_publishing_apis/blob/main/insta_reels_publishing_api_sample/README.md
