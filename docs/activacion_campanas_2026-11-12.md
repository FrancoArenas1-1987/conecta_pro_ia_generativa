# Activación de campañas automáticas — 12 de noviembre de 2026

Las tres campañas aprobadas quedaron activadas en el VPS a las 20:40 de Chile: guía del siglo XXI, hogar y mascotas. Esta activación reemplaza el estado pendiente descrito en revision_videos_biblioteca_2026-11-12.md.

## Comportamiento

- Se usa el temporizador existente de autopublicación; no hay timers adicionales ni aumento de frecuencia.
- La campaña general es la primera elegible. Luego debe completarse una publicación habitual antes de otra campaña.
- Intervalo mínimo entre intentos de campaña: 24 horas. Repetición de una misma campaña: siete días. Ventanas, antispam e intervalo general siguen vigentes.
- Las campañas publican Reel y Story en Instagram, y video en Facebook según los destinos configurados. No se cambió la ruta de Facebook a Reels.
- El modo general permanece image_only y la generación inline permanece false. El timer de fábrica de imágenes está disabled. Carruseles y renovación Meta siguen activos.
- Cada envío se registra antes de llamar a Meta y su resultado se guarda por canal. Los resultados parciales o inciertos se ponen en cuarentena y requieren conciliación antes de un nuevo intento. No se reenvían automáticamente los destinos ya publicados.

## Código y datos

Se añadió src/conecta_video_ai/campaign_queue.py y scripts/campaign_status.py, y se integró la selección en scripts/run_instagram_autopublish_once.py. El código y las configuraciones preexistentes del contenedor productivo se conservaron; no se reemplazó pipelines.py, que tiene diferencias respecto a la copia local.

Manifiesto persistente: OUTPUT_ROOT/instagram/campaigns/manifest.json. Estado durable: queue.sqlite3 en la misma carpeta. Los borradores y resultados de publicaciones quedan en la carpeta habitual de drafts. Consultar estado con el comando documentado en automation_operations.md.

Los tres MP4 aprobados se sirven bajo HTTPS en conectaproia.cl/campanas con nombres derivados de su SHA-256. Solo se añadieron assets publicitarios a la carpeta pública, sin cambiar páginas ni configuración de Caddy. No se copiaron credenciales.

Se normalizó una copia del video general a 21,8 segundos con H.264, GOP de dos segundos, AAC 48 kHz, faststart y sin edit lists. Se retiró el inicio negro de esa copia. El original de revisión se conserva.

## Verificación

- 39 pruebas locales relacionadas pasaron; incluyen cola, runner, horarios, publicador y flujo anterior.
- 19 pruebas de campañas pasaron en un contenedor desechable del VPS. pytest se instaló solo en /tmp de ese contenedor; no se modificaron dependencias productivas.
- Los tres archivos finales pasaron el QC real del contenedor productivo con 100/100 y checksum correcto.
- Meta procesó los tres anuncios como Reels y devolvió FINISHED. También se verificó FINISHED para una Story de hogar.
- La primera prueba con enlace temporal de staging Facebook falló con 2207076. El mismo archivo funcionó con HTTPS estable, por lo que se usa esa entrega para la rotación.
- No se ejecutó media_publish en las pruebas de ingestión. Las campañas se dejan para los horarios autorizados.
- Una comprobación manual invocando el runner real fue rechazada por la revisión automática y no se ejecutó. Se sustituyó por una inspección sin red y en solo lectura, además de las pruebas automatizadas del runner. Esa inspección confirmó ventana cerrada, hashes correctos, campañas enabled y generación inline desactivada.

Al finalizar, systemd indicaba la próxima autopublicación para el 13/11 a las 11:33:55 de Chile (turno de 11:30 con demora aleatoria de hasta diez minutos). Su ejecución efectiva depende de las guardias y disponibilidad de Meta.

Se preservó la imagen before-campaigns-20261112 y los archivos anteriores en backups/campaigns_20261112T234037Z dentro del proyecto del VPS. El registro deployment.json conserva esta información. Para pausar solo campañas, establecer enabled=false en el manifiesto; la publicación de imágenes continúa.
