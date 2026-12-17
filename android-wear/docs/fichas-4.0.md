# Fichas de tienda de TeleGraph 4.0

Borrador para App Store Connect y Play Console (fase 5b, `PENDIENTES-4.0.md` §1.3 y §2.5). Idioma principal: español de España. Los límites de cada campo están comprobados con `tests/test_store_builds_5.py`.

- **Capturas y gráficos:** `~/Developer/tg-ascii/entregas/candidatos-4.0/fichas/` (`capturas/` y `graficos/`). Datos de ejemplo de la vista previa nativa, sin cuentas reales.
- **Privacidad:** [PRIVACIDAD.md](https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md), publicada en GitHub. La 4.0 no recoge nada nuevo, así que no hay que cambiarla.
- **Soporte:** https://github.com/MiguelCKxd/TeleGraph/issues

## App Store (iPhone, iPad, Apple Watch y Apple TV)

**Lo que ya hay en App Store Connect** (leído el 12/12/2026, sin cambiar nada): la app `org.tgas.ios` en español de España, categoría Redes sociales y la URL de privacidad. Las versiones 3.3.0 de iOS y tvOS están en «Preparando el envío», con descripción, palabras clave y texto promocional de la 3.3. Nunca se han enviado. Las builds llegan hasta la 3.5.1 (1). Esta ficha parte de esos textos:
- se conserva lo que sigue siendo cierto: temas, debates, galería, «Ir al mensaje» o imagen dentro de imagen;
- se añaden los tres diseños y la 4.0;
- el subtítulo deja de decir «Telegram», porque es una marca ajena (antes: «Chats y llamadas de Telegram»).

| Campo | Texto |
| --- | --- |
| Nombre | TeleGraph |
| Subtítulo | Mensajería con tres diseños |
| Categoría | Redes sociales (secundaria: Productividad) |
| Palabras clave | mensajería,chat,mensajes,canales,grupos,llamadas,personalizar,diseños,reloj,privacidad,carpetas |
| URL de soporte | https://github.com/MiguelCKxd/TeleGraph/issues |
| URL de marketing | https://github.com/MiguelCKxd/TeleGraph |
| URL de política de privacidad | https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md |

### Texto promocional

Elige cómo se ve: Web, Clásico o Moderno. Tus chats, grupos y canales con pantallas nativas, en el iPhone, el iPad, el Apple Watch y el Apple TV.

### Descripción

TeleGraph es un cliente independiente de mensajería que se conecta con tu cuenta de Telegram. Organiza tus conversaciones por carpetas, cambia de cuenta y elige cómo se ve la app en tu iPhone y tu iPad.

TRES DISEÑOS EN UNA APP
• Web: la interfaz de siempre de TeleGraph.
• Clásico: pantallas nativas con el estilo de terminal de TeleGraph.
• Moderno: pantallas nativas con los controles y los movimientos del sistema.
Cambia de diseño cuando quieras. La paleta, el acento, la fuente, las esquinas, el fondo y las burbujas valen en los tres.

COMUNIDADES Y CONVERSACIONES
• Chats, grupos, canales y chats secretos.
• Temas en los grupos, cada uno con su historial y su borrador.
• Debates vinculados a los canales, con los comentarios de cada publicación.
• Carpetas, chats archivados, mensajes fijados, mensajes programados y Mensajes guardados.
• Respuestas, reacciones, reenvíos, encuestas y formato de texto.
• Historias y Noticias de los canales que sigues.
• Varias cuentas en el mismo dispositivo.

FOTOS, VÍDEOS Y LLAMADAS
• Fotos, vídeos, archivos, notas de voz y stickers.
• La galería de cada chat, con «Ir al mensaje» para volver a la conversación de origen.
• Llamadas de voz y vídeo, que siguen al salir de la app. El vídeo puede quedarse en imagen dentro de imagen.

HECHA PARA CADA PANTALLA
• iPhone y iPad, con gestos para volver, menús al mantener pulsado y acciones al deslizar.
• Apple Watch: lee y responde desde la muñeca, a través del iPhone o con su propia conexión.
• Apple TV: muestra en el televisor los chats que elijas desde el iPhone.
• Siri: envía mensajes por voz a los chats que elijas.

TU PRIVACIDAD
• TeleGraph no tiene servidores propios para tus conversaciones: la app habla directamente con Telegram.
• No añade publicidad propia, analítica ni rastreadores.
• Bloqueo de la app con código o Face ID.

TeleGraph usa la API de Telegram y no está afiliada a Telegram. Para iniciar sesión necesitas una cuenta de Telegram y acceso a su método de verificación.

### Novedades de la 4.0

TeleGraph 4.0 estrena pantallas nativas en el iPhone y el iPad. Elige el diseño en Personalización › Diseños:
• Web, la interfaz de siempre.
• Clásico, nativo y con el estilo de terminal de TeleGraph.
• Moderno, nativo y con los controles del sistema.
Las pantallas nuevas se apilan, se cierran deslizando y conservan su posición. Además, la app consume menos memoria en los relojes y en los chats largos.

### Apple TV

Los textos de la 3.3.0 de tvOS siguen siendo válidos: descripción, palabras clave y texto promocional. La app de Apple TV de la 4.0 es la de TestFlight 3.5.0 (3), con la tarjeta de contacto que se comparte desde el diseño Web del iPhone. Solo se añade:

**Novedades (Apple TV):** Compatible con TeleGraph 4.0 en el iPhone: comparte con el televisor los chats que elijas, uses el diseño que uses.

### Capturas

| Dispositivo | Tamaño | Estado |
| --- | --- | --- |
| iPhone 6,9" | 1320 × 2868 | Hechas: `iphone/6.9/` (5, Clásico y Moderno), ampliadas desde el simulador de 6,3" (1206 × 2622, en `iphone/6.3/`) |
| iPad 13" | 2064 × 2752 | Pendiente: necesita un simulador de iPad |
| Apple Watch | 422 × 514 (Ultra 3) o 416 × 496 | Pendiente: necesita un simulador de Apple Watch |
| Apple TV | 1920 × 1080 o 3840 × 2160 | Pendiente: necesita un simulador de Apple TV |

El diseño Web no sale en las capturas: la vista previa solo dibuja los diseños nativos, y la app real necesita una cuenta de Telegram.

## Google Play (Android y Wear OS)

> **Referencia histórica de la 4.0.** Desde la 5.0.0 (3), la ficha de Google Play describe únicamente las dos ediciones limitadas, teléfono y reloj. Para cada versión se mantienen aparte los dos APK completos de Telegram y GitHub. Revisar los campos con los AAB vigentes y los cambios exclusivos de tienda. En Play el teléfono ya no solicita instalar paquetes ni la excepción directa de batería y Wear OS utiliza QR y gestor de credenciales.

| Campo | Texto |
| --- | --- |
| Nombre | TeleGraph |
| Categoría | Comunicación |
| Correo de contacto | El que elija Miguel (Play lo muestra en la ficha) |
| Sitio web | https://github.com/MiguelCKxd/TeleGraph |
| Política de privacidad | https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md |

### Descripción breve

Mensajería con tres diseños: Web, Clásico y Moderno. También en Wear OS.

### Descripción completa

TeleGraph es un cliente independiente de mensajería que se conecta con tu cuenta de Telegram. Está pensado para quien quiere decidir cómo se ve su app.

TRES DISEÑOS EN UNA APP
• Web: la interfaz de siempre de TeleGraph.
• Clásico: pantallas nativas con el estilo de terminal de TeleGraph.
• Moderno: pantallas nativas con los controles y los movimientos de Material.
Cambia de diseño cuando quieras. La paleta, el acento, la fuente, las esquinas, el fondo y la composición de la lista valen en los tres.

TUS CONVERSACIONES
• Chats, grupos, canales y chats secretos.
• Carpetas, chats archivados, mensajes fijados y Mensajes guardados.
• Respuestas, reacciones, mensajes reenviados, encuestas y formato de texto.
• Fotos, vídeos, archivos, notas de voz y stickers.
• Llamadas de voz y vídeo.
• Historias y Noticias de los canales que sigues.
• Varias cuentas en el mismo dispositivo.

HECHA PARA CADA PANTALLA
• Teléfonos y tablets, con el gesto de volver, menús al mantener pulsado y acciones al deslizar.
• Wear OS: lee y responde desde el reloj con su propia conexión.
• Conexión mantenida en segundo plano, si la activas, para recibir los mensajes al momento.

TU PRIVACIDAD
• TeleGraph no tiene servidores propios para tus conversaciones: la app habla directamente con Telegram.
• No añade publicidad propia, analítica ni rastreadores.
• Bloqueo de la app con código o biometría.

TeleGraph usa la API de Telegram y no está afiliada a Telegram. Necesitas una cuenta de Telegram para iniciar sesión.

### Gráficos

| Recurso | Tamaño | Estado |
| --- | --- | --- |
| Icono | 512 × 512 | Hecho: `graficos/icono-512.png`, del icono principal de la app |
| Imagen destacada | 1024 × 500 | Propuesta: `graficos/destacada-1024x500.png` (logotipo, nombre y los tres diseños, en los colores de la app) |
| Capturas de teléfono | 1140 × 2280 (2:1) | Hechas: `android/` (4, Clásico y Moderno). Sin la barra de estado; los bordes se extienden hasta 2:1 |
| Capturas de Wear OS | 384 × 384 como mínimo, 1:1 | Pendiente: necesita un emulador de Wear OS |

## Cuestionarios históricos de la 4.0

Estas notas corresponden a la 4.0. Para Play, comprobar las declaraciones de datos y patrocinios de la versión actual y preparar un acceso de revisión reutilizable en ambos dispositivos. Un código temporal del titular no resuelve ese acceso.

- **Datos que recoge el proyecto:** ninguno. Telegram trata la cuenta y los mensajes; APNs y Firebase Cloud Messaging, los tokens de los avisos.
- **Anuncios:** TeleGraph no añade anuncios, pero en algunos canales se ven los mensajes patrocinados de Telegram («Patrocinado» en Noticias y en los canales). En Play conviene responder que la app muestra anuncios.
- **Cifrado (App Store):** la build no declara `ITSAppUsesNonExemptEncryption`. `tools/patch_ids.py` lo quita a propósito (commit `53119ef`), aunque `pyproject.toml` lo declara `false` desde `e3272c0`. Hay que responderlo en App Store Connect o decidir cuál de los dos se queda.
- **Acceso para la revisión:** una cuenta de Telegram de prueba y cómo recibir el código.
- **Permisos a partir de la 5.0.0 (3).** En Play, justificar en teléfono `specialUse` y los tipos de servicio de llamadas. `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` y `REQUEST_INSTALL_PACKAGES` quedan en el teléfono de distribución directa.
