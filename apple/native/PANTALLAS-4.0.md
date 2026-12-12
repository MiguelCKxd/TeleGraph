# Pantallas nativas de la 4.0

Este mapa dice qué pantalla nativa sustituye a cada parte de la interfaz web y en qué fase de [PLAN-4.0.md](../../../PLAN-4.0.md) se hace.

El detalle de llamadas, función a función, está en [inventario-web.md](inventario-web.md), que se genera. El contrato está en [api-schema.json](api-schema.json): 256 métodos, 32 eventos y 11 recursos.

**Cómo leer las tablas:**
- **Web**: la función de `src/tg_ascii_mobile/web/` que se sustituye.
- **SwiftUI / Compose**: el componente nativo previsto.
- **Movimiento**: lo que la hace sentirse una app.

## Fase 1: armazón

| Pantalla | Web | SwiftUI / Compose | Movimiento |
|---|---|---|---|
| Raíz y estado | `syncState`, `render`, `EVENTS` | `TGRoot` con un `ObservableObject` / `ViewModel` alimentado por `state` y `/events` | Fundido entre inicio de sesión, bloqueo y app |
| Inicio de sesión | `loginView` (teléfono, código, QR, contraseña, alta) | Pila propia de pasos y QR nativo | Empuje lateral entre pasos y campo de código con vibración al fallar |
| Bloqueo | `lockView` | Pantalla de bloqueo con Face ID, Touch ID o huella (`unlock_biometric`) | Desenfoque de la app debajo |
| Elegir cuenta | `chooserView`, `account_select` | Lista de cuentas | **Reordenar** cuentas manteniendo pulsado |

## Fase 2: uso diario

| Pantalla | Web | SwiftUI / Compose | Movimiento |
|---|---|---|---|
| Lista de chats | `chatListView`, `fetchFolders`, `drawGlobal`, `folderSheet`, `muteSheet` | `NavigationStack` / `NavHost` con `List` / `LazyColumn`, pestañas de carpetas y búsqueda | **Deslizar**: archivar, silenciar, fijar y leído. **Reordenar** fijados y carpetas. **Botón flotante** de nuevo mensaje, arrastrable |
| Chat | `chatView`, `mountChatView`, composición, respuesta, edición, reacciones, borradores | Lista invertida de mensajes, barra de composición pegada al teclado, menú contextual del mensaje | Volver arrastrando desde el borde. **Deslizar para responder** con tope y vibración. Burbuja que se separa al mantener pulsado |
| Perfil | `profileView`, `openProfile` | Pantalla apilada | El avatar pasa de la cabecera del chat al perfil (transición compartida) |
| Archivos compartidos | `sharedView`, `media_gallery.js` | Rejilla con pestañas | La miniatura pasa al visor |
| Chats secretos | `secretChatSheet` | Hoja con alturas | Cierre deslizando |

## Fase 3: resto

| Pantalla | Web | SwiftUI / Compose | Movimiento |
|---|---|---|---|
| Visor de fotos y vídeos | `openMediaDialog`, `photo_gestures.js` | Visor a pantalla completa con zoom y paso entre elementos | Arrastrar hacia abajo para cerrar, con fondo que se aclara |
| Historias | `storiesView`, `openStories`, `stories.js` | Carrusel a pantalla completa | Cubo 3D entre usuarios, pulsar para avanzar y mantener para pausar |
| Noticias | `news.js`, `articleView` | Lista y lector | Lector apilado |
| Descargas | `downloads.js` | Pantalla y **botón flotante** de progreso | El botón se arrastra a cualquier borde |
| Ajustes | `settingsView` (todas las secciones) | `Form` / listas de preferencias por secciones | Empuje entre secciones |
| Contactos y dispositivos | `contactsView`, `devicesView` | Listas apiladas | Deslizar para cerrar una sesión |
| Foros y temas | `forumListView`, `forums.js` | Lista de temas apilada | **Reordenar** temas fijados |
| Exportación | `chat_export.js` | Hoja de exportación | Progreso en vivo |
| Encuestas, listas, contacto, artículo, programar | `pollSheet`, `checklistSheet`, `shareContactSheet`, `articleSheet`, `scheduleSheet` | Hojas con formulario | Hojas con alturas |
| Stickers | `packView` | Hoja de paquete | Vista previa al mantener |
| Llamadas | `callsView`, `groupCallSheet`, capas de llamada | Lista de llamadas; la llamada en curso sigue con su interfaz nativa actual | Minimizar la llamada a una burbuja **arrastrable** |
| Fondos de chat | `wallpapers.js` | Selector con vista previa | Vista previa a pantalla completa |
| Ventanas de chat | `openChatWindow`, `ChatWindowActivity` | Escena aparte (iPad) / ventana (Android) | Escena nativa |
| Historiales | `historySheet`, `openNotificationHistory`, `openDownloadHistory` | Listas | Deslizar para borrar |

## Reglas comunes

- **Pila de navegación real**: la pantalla anterior queda viva debajo, con su scroll intacto. No se vuelve a pedir lo que ya está en pantalla.
- **Las hojas** usan las alturas del sistema (mitad y completa). Al abrirse, la capa de debajo se oscurece y se encoge.
- **«Desactivar todas las animaciones»** (`reduce_animations`) quita el movimiento, pero no los gestos.
- **Bloqueo**: un evento `lock` vacía al instante lo que muestra la interfaz nativa, igual que hace hoy la web.
- **Cuentas**: cada llamada y cada evento llevan la cuenta (`account`). Una respuesta de otra cuenta se descarta, como hace `accountRevision` en `app.js`.
- **Textos**: siempre de los catálogos del núcleo (`strings`). Nunca se escriben a mano en Swift ni en Kotlin.
