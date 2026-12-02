# Método automático de captación orgánica

El runner existente puede usar una secuencia por servicio: necesidad (Feed), guía (carrusel), ejemplo de primer mensaje (Reel) y contacto (Story). `config/editorial_method.json` controla el método. Al activarlo, todos los turnos usan la secuencia; el temporizador antiguo de carruseles se omite. Se conservan horarios y guardias de ventana, intervalo y antispam.

El foco inicial incluye gasfitería, soporte de notebook, fletes/mudanzas y electricidad. Se comprueba oferta activa antes de reclamar el turno y antes de enviar. No se promete cobertura por comuna.

## Preparación

`python scripts/editorial_method.py --prepare` construye y cachea los medios. Usa briefs y plantillas nativas revisadas, además del Feed fotográfico aprobado de gasfitería. El Reel muestra un mensaje ilustrativo, no una búsqueda real. Requiere fuentes aprobadas en el registro de servicios. No llama a OpenAI ni compra generación.

`EDITORIAL_PUBLIC_ASSETS_ROOT` apunta al directorio de medios públicos. Compose monta la carpeta de campañas existente. Solo se copian JPEG/MP4 por hash: no se exponen manifiestos, colas, captions privados ni informes. `--check-public` verifica los bytes HTTPS sin publicar. `--report` actualiza el informe privado desde observaciones guardadas.

## Orden y recuperación

El manifiesto y la cola están en `OUTPUT_ROOT/instagram/editorial`. La biblioteca y la cola históricas se conservan. La selección es transaccional. Solo se avanza cuando todos los destinos tienen comprobante. Un fallo previo al envío puede reintentarse después del intervalo; un resultado parcial o incierto bloquea la secuencia para conciliación. Mientras el método está activo no hay fallback al selector antiguo.

Si falta aprobación u oferta para la siguiente etapa, la secuencia espera. Los cambios de configuración con historial persistido requieren conciliación; el interruptor enabled no cambia la identidad del plan. `plan.build.lock` evita preparación concurrente. Tras una terminación inesperada, inspeccionar el PID antes de retirar ese archivo.

El carrusel editorial se publica en Instagram. Feed y Reel conservan Facebook cuando está configurado; la Story conserva Facebook Stories cuando están habilitadas. Esta entrega no añade álbumes de Facebook.

## Evaluación

Los borradores y observaciones conservan método, plan, secuencia, servicio, etapa, propósito y referencia. El recolector existente actualiza `OUTPUT_ROOT/instagram/analytics/editorial_method.json` y `.html`, sin cambiar horarios.

El informe usa snapshots de 48 a 96 horas para Feed/Reel/carrusel y de 12 a 24 horas para Stories. Agrupa por método, servicio, etapa, red y formato. Las métricas ausentes quedan desconocidas. Las referencias se comparten entre redes y repeticiones: no se suman como clientes únicos ni prueban contrataciones. No se comparan directamente formatos o servicios distintos. Los umbrales de seis posts con alcance y 200 de alcance sumado no declaran un ganador. La observación de cuatro semanas comienza con la primera publicación confirmada.

## Activación y reversión

Preparar desactivado, revisar medios, pruebas y HTTPS; después activar la configuración en la imagen desplegada. El siguiente turno elegible toma la primera etapa sin ejecutar publicaciones manuales.

Para revertir, restaurar la imagen Docker y el compose respaldados. Conservar ambas colas y los comprobantes. No borrar intentos parciales para desbloquearlos.

Las pruebas nuevas cubren orden, concurrencia, espera, incertidumbre, formatos, hashes y ausencia de fallback. Tres pruebas antiguas de test_publication_checks.py fallan por fixtures de oferta ya desactualizados; el mismo fallo se observa sin estos cambios.
