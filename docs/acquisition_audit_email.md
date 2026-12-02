# Auditoría diaria y correo de resultados

La tarea `conectapro-acquisition-audit.timer` corre a las 21:00, America/Santiago, en el VPS. El servicio usa la imagen productiva existente y un lock independiente. Solo hace lecturas HTTP/Graph y consultas SQL agregadas con transacción read-only y timeout. No genera IA, publica en redes, envía mensajes de WhatsApp ni reserva servicios.

El informe incluye salud de web/API, enlaces HTML a WhatsApp, estado de la secuencia editorial, frescura de métricas y actividad operativa agregada durante las últimas 24 horas. Los datos de la aplicación abarcan todos los canales y pueden contener pruebas internas. `connected_at`, ofertas y opiniones son marcas registradas, no contratos verificados. El tiempo de procesamiento no equivale a respuesta efectiva. El chequeo del perfil no comprueba botones, fijados o destacados ni reemplaza una prueba visual desde un teléfono.

Los informes privados están en `OUTPUT_ROOT/instagram/analytics/acquisition_audit/latest.json`, `latest.txt` y archivos diarios. La ruta web de analytics permanece bloqueada. No se envían teléfonos, nombres, textos de conversaciones ni direcciones de clientes.

## Gmail

Remitente: conecta.pro.ia.2025@gmail.com. Destinatario: franco.arenas1@gmail.com. No se contrata un servicio nuevo. Se usan SMTP de Gmail con STARTTLS y validación TLS, sujetos a los límites de la cuenta.

La cuenta debe permitir contraseñas de aplicación y tener verificación en dos pasos. El usuario crea una contraseña de aplicación en su cuenta de Google. No debe compartirla en el chat, argumentos de comandos, Git ni archivos del proyecto.

En una terminal SSH interactiva del VPS, ejecutar:

```sh
sudo python3 /opt/conecta-pro-ia-generativa/scripts/configure_report_mail.py
```

El asistente exige TTY, lee la credencial con entrada oculta y prueba autenticación SMTP sin enviar correo. Solo si se autoriza, guarda `/etc/conectapro-reporting/gmail.json` con modo 0600 en directorio 0700. El contenedor recibe un montaje de solo lectura. La configuración pública solo contiene la ruta, nunca el secreto.

Sin credencial válida, la auditoría sigue y registra `awaiting_gmail_authorization`. El envío aún no está activo. Una vez configurada, el siguiente turno enviará el resumen. Para solicitar el primer resumen manualmente después de autorizar Gmail:

```sh
sudo systemctl start conectapro-acquisition-audit.service
sudo journalctl -u conectapro-acquisition-audit.service -n 20 --no-pager
```

El envío se registra por día local. Un timeout después de iniciar SMTP DATA queda incierto y no se reenvía automáticamente. Un fallo previo a enviar puede reintentarse después de corregirlo. `accepted_by_smtp` significa aceptación por Gmail, no llegada comprobada a la bandeja. No hay reintentos automáticos ni cambios de frecuencia de publicación.

Documentación oficial: https://support.google.com/accounts/answer/185833?hl=es y https://developers.google.com/workspace/gmail/imap/imap-smtp?hl=es.

## Recordatorios de revisión

El calendario explícito de `config/acquisition_audit.json` contiene 26 revisiones semanales desde el 9 de diciembre de 2026 hasta el 2 de junio de 2027. Cada cuatro semanas, la revisión se centra en alcance y conversión. No se renueva automáticamente después de esa fecha.

Los recordatorios se incluyen en el resumen de las 21:00 con asunto de revisión. El registro privado evita repetir recordatorios aceptados por SMTP o con entrega incierta; los pendientes por fallos previos al envío se incorporan a un resumen posterior. No ejecutan análisis con IA ni cambian publicaciones o estrategia.
