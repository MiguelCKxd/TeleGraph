"""Interface texts of the mobile app, wired into the desktop i18n.

The desktop translates Spanish keys to English (``TRANSLATIONS``) and English
to every other language (``CATALOGUES``). Mobile texts use the same scheme:
each Spanish key points at an English text; when that English text already
exists in the desktop catalogues it is translated into all languages, and
otherwise English is shown (Spanish keeps the key itself).
"""
from collections import ChainMap
from functools import lru_cache
import unicodedata

# The native stores request these profile and chat-list labels together, in this order.
NATIVE_PROFILE_LIST_KEYS = (
    "Subir", "Unirse / salir", "Diseño del perfil",
    "Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos",
    "Compartir con Apple TV", "Búsquedas recientes", "Borrar búsquedas recientes", "Chats frecuentes",
    "Secciones", "Botones", "Densidad", "Compacta", "Normal", "Amplia", "Alineación", "Al inicio",
    "Ancho de la tarjeta (px)", "Tamaño del avatar (px)", "Grosor del borde (px)", "Avatar circular",
    "Fondo de cabecera", "Texto de cabecera", "Acento del avatar", "Borde de cabecera",
    "Restaurar ficha predeterminada", "Call", "Video call", "No folders yet. Create one in Folders.",
    "Downloading…", "Could not open the file.", "Saved to Downloads/TG-ASCII.", "Profile photo",
    "No photo.", "Editar mi perfil", "Informacion", "Personal channel", "Suggest a birthday",
    "Suggest a photo", "Set a photo for this contact", "Remove the photo you set", "Photo removed.",
    "Joined", "Gift", "Story", "No results.",
    "Suggest this photo to {name}? They decide whether to use it.",
    "Set this photo for {name}? Only you will see it.", "Suggest", "Photo suggested.", "Photo saved.",
    "Birthday suggested.", "Desconectar Apple TV",
)

NATIVE_WINDOW_KEYS = (
    "Open chat in new window", "Windows", "Dock to the side", "Float", "Minimize", "Close chat",
    "Resize", "Close a window before opening another.", "Todos los temas", "Copiar", "The active account changed.",
)

NATIVE_COMPOSE_AI_KEYS = (
    "Telegram AI", "Proofread", "Add emojis", "Use in draft", "Draft changed. The result was not applied.",
)

NATIVE_CHAT_KEYS = ("Continue recording", "Read at", "Edited at", "Read today at", "Edited today at", "Close picker after choosing an emoji or sticker",
                    "Free crop", "Rotate", "Pencil", "Undo", "Green",
                    "Choose Text, then click the image to place it. Undo removes the last edit.",
                    # 4.0.2: one's own photo edited again, in its message or as a new one.
                    "Replace it in the message", "Send it as a new photo",
                    "New call", "Hide tab", "Show hidden tabs", "Light", "Dark",
                    # 4.1: «Edit profile», «Change photo» and «Use an emoji».
                    "Edit profile", "Enter your name and add an optional profile photo.", "Number",
                    "Chat automation", "Add a bot to reply to messages on your behalf.",
                    "Add another account", "Choose photo", "Take photo", "Use an emoji",
                    "You have no public channels", "Remove", "Add",
                    "Everyone can see your bio.", "Only your contacts can see your bio.", "Nobody can see your bio.",
                    "Everyone can see your birthday.", "Only your contacts can see your birthday.", "Nobody can see your birthday.",
                    "(with exceptions)", "Change", "Nobody",
                    "Show the year", "Remove birthday", "Remove bot", "Bot username", "More emoji", "Set",
                    "You can choose a username on Telegram. People will be able to find you by it and contact you without knowing your phone number. You can use a–z, 0–9 and underscores; minimum length is 5 characters.",
                    "Background")

NATIVE_CHAT_KEYS += (
    "Name", "Add icons to profile", "Add icons to replies", "Reset profile color",
    "Reset name color", "Use a gift", "My gifts", "Apply style", "Reply to your message",
    "Your name and replies to your messages will be shown in the selected color.",
    "Link preview", "Previews of links you send will also use this color.",
    "You can change your name color and customize replies to your messages.", "Change",
    "This color will be used for your name, links you send and replies to your messages.",
    "No gifts with a style yet.", "No icons available.", "Remove icon", "No colors available.",
)

# 4.2: chat folders, QR codes and the scanner.
NATIVE_CHAT_KEYS += (
    "%d chats", "1 chat", "Add chats", "Add chats to exclude", "Add chats to folder", "Add emoji", "Add folder",
    "Add this folder and join the checked chats?", "Add with QR code",
    "Anyone with this link can add the folder and join the chats you choose.", "Back", "Chat types",
    "Choose chats or types of chats that will appear in this folder.",
    "Choose chats or types of chats that will never appear in this folder.", "Colors", "Copied", "Create a folder",
    "Create an invite link", "Create folders for different groups of chats and quickly switch between them.",
    "Delete link", "Disable animations", "Display folder names for each chat in the chat list.", "Done", "Edit",
    "Edit folder", "Eliminar carpeta", "Eliminar esta carpeta de Telegram? Los chats se conservan.", "Emoji",
    "Enable animations", "Excluded chats", "Explore gifts", "Folder color", "Folder icon", "Folder name", "Folders",
    "Gifts", "Image saved to Photos.", "Included chats", "Join chats", "Join folder link",
    "Join the checked chats and add them to the folder?", "Leave folder", "Leave folder and its chats",
    "Leave folder, keep the chats", "Link copied.", "Link name", "New chats in this folder", "No color",
    "No gifts yet", "No new accessible chats in this folder.", "Not now", "Nueva carpeta",
    "Only groups and channels you can invite others to can be shared.", "QR code", "Remove emoji", "Remove gift",
    "Reorder", "Search", "Share access to some of this folder's groups and channels with others.", "Share folder",
    "Share…", "Show %d more chats", "Suggested folders", "Tap “Edit” to reorder or delete folders.",
    "The folder name must have 1 to 12 characters.", "This QR code does not belong to a Telegram account.",
    "This color will be used for the folder's tag in the chat list.",
    "Use any collectible gift you own to design your QR code.",
)

NATIVE_CHAT_KEYS += (
    "Telegram chat themes", "Visible to everyone in this chat.", "Keep the emoji and sticker picker open",
    "New theme", "Edit theme", "Theme name", "Pattern", "Accent", "Animated", "Colors", "Brightness", "Play gradient",
)

NATIVE_CHAT_KEYS += (
    'Could not start recording.', 'Nothing was recorded.',
    'Crop', 'Original', 'Square', 'Mirror', 'Straighten', 'Horizontal perspective', 'Vertical perspective',
    'Draw', 'Highlighter', 'Neon', 'Arrow', 'Eraser', 'Thickness', 'Clear all', 'Outline', 'Font', 'Adjust',
    'Enhance', 'Exposure', 'Warmth', 'Fade', 'Highlights', 'Shadows', 'Vignette', 'Grain', 'Sharpen', 'Tint',
    'Radial', 'Linear', 'Curves', 'Add a caption', 'Video message', 'Switch camera', 'Flash', 'Lock recording',
    'Slide to cancel', 'Hold to record', 'Allow camera and microphone access', 'Trim start', 'Trim end',
    'Playback speed', 'Marker', 'Emoji', 'Alignment', 'Contrast', 'Saturation', 'Reset', 'Done', 'Size', 'Mute',
    'Unmute',
)

# 4.3: sticker and photo editors, tab shortcuts and album selection.
NATIVE_CHAT_KEYS += (
    'Create sticker', 'Cut out object', 'Erase', 'Restore', 'Add outline', 'Choose emoji for your sticker',
    'Send sticker', 'Add to Favorites', 'Add to pack', 'New pack', 'Pack name',
    'Duplicate', 'Opacity', 'Edit folders', 'Select {count} items',
    'Open app', 'Open mini app?', 'Expand', 'Close mini app?', 'Mini app unavailable.',
    'My themes', 'Edit a copy', 'Save to Telegram', 'Update Android System WebView to open mini apps.', 'Open link?',
)

# 4.3: replying to one photo of an album, and the button that puts the keyboard away.
NATIVE_CHAT_KEYS += ('Reply to photo', 'Hide keyboard', 'This reaction is from the pack', "Chats you haven't joined",
                     'Save to Photos', 'Maximum video size', 'Never', 'Delete all exceptions', 'Delete all exceptions?')
# 4.3 (punto 21): exceptions in notifications, privacy and automatic media download.
NATIVE_CHAT_KEYS += ('Add exception', 'Last seen and online', 'Forwarded messages', 'Peer-to-peer calls', 'Groups and channels',
                     'Find me by phone', 'Always allow', 'Never allow', 'Automatic media download', 'Other private chats',
                     'Maximum file size')
# 4.3: per-chat AI editor, including tone library actions that remain in native menus.
NATIVE_CHAT_KEYS += (
    'New tone', 'No tone', 'Show my name', 'Tone name', 'Try once', 'Writing style',
    'Translate', 'Style', 'Prompt', 'Emojify', 'Always use in this chat',
    'Every message you send in this chat will be rewritten with these settings.', 'Generate', 'Regenerate',
    'New style', 'Add a link to my account', 'Style name', 'Enter a prompt', 'Neutral', 'AI editor',
)
# 4.3: «Vista previa» of a chat from the list, as in Web (opened without marking it as read).
NATIVE_CHAT_KEYS += ('Preview: not marked as read', 'Mark as read')
NATIVE_CHAT_KEYS += ('Send when online',)





# 5.2.1 labels
NATIVE_CHAT_KEYS += ('Chat list header buttons',
 'The main menu stays available. Extra buttons are grouped when space is limited.',
 'When tabs do not fit',
 'The system bar fits five buttons, including Search. Choose how to show the rest.',
 'Use the custom bar only on overflow',
 'Use the system More tab',
 'Choose visible tabs',
 'Format bar position',
 'Selection menu only',
 'Above the message field',
 'Below the message field',
 'Show format bar',
 'Always',
 'When the message field has focus',
 'From the first character',
 'Only when selecting text',
 'Mono',
 'Code',
 'Add date',
 'Remove date',
 'Time',
 'Copy date',
 'Date copied to clipboard.',
 'Add to calendar',
 'Create a reminder',
 'Reminder',
 'Remind {date}',
 'You created a reminder in Saved Messages.',
 'Select up to 127 characters for a date.',
 'Choose a later time.',
 'Repeating reminders require Telegram Premium.',
 'Every day',
 'Every week',
 'Every two weeks',
 'Every month',
 'Every three months',
 'Every six months',
 'Every year',
 'Stickers and emojis',
 'Featured stickers',
 'Archived emojis',
 'Archived stickers',
 'Quick reaction',
 'Suggest stickers by emoji',
 'Large emojis',
 'Dynamic pack order',
 'Installed packs',
 'My sticker packs',
 'Suggest animated emojis',
 'When you type an emoji, you can replace it with an animated one.',
 'Recently used sticker packs appear above older ones.',
 'Create your own packs with @stickers',
 'Tap a pack to preview it.',
 'Older packs were archived.',
 'Search stickers',
 'Expand picker',
 'Collapse picker',
 'Add stickers',
 'Clear recent stickers',
 'Clear recent emoji',
 'Reminders',
 'No reminders yet.',
 'Invalid reminder.',
 'Check your reminders in Saved Messages.',
 'Sticker packs changed. Refresh and try again.',
 'Sticker pack update failed.',
 'Sticker pack added',
 'Copied.',
 'Remove overlapping formatting first.',
 'None', 'Archive')
# end 5.2.1
NATIVE_CHAT_KEYS += ('Incoming bubble color source', 'Original Telegram',
                     'Adapt incoming bubbles to wallpaper', 'Light themes keep incoming bubbles opaque.',
                     'Default video quality',
 'Default photo quality',
 'Media quality',
 'Next reaction',
 'Mark all reactions as read',
 'Accent gradient end',
 'Incoming bubble gradient end',
 'Outgoing bubble gradient end',
 'Chat separator intensity (%)',
 'App name',
 'Account name',
 'Custom text',
 'Show my emoji status in the chat list header',
 'Stories in the chat list header',
 'Open profile instead of chat when tapping a story author',
 'Chat header gradient',
 'Add music',
 'Search music in your chats')
NATIVE_ACCESSIBILITY_KEYS = ("Move to next corner",)

# 4.0.1: what a chat is doing in the chat list, and the options of points 4–6.
NATIVE_LIST_KEYS = (
    "typing…", "recording a voice message…", "recording a video message…", "sending a video…", "sending a photo…",
    "sending a file…", "choosing a sticker…", "playing a game…", "sending a location…", "choosing a contact…",
    "sending media…", "Folder tags in the chat list", "Bottom tabs", "Transparent mode (Modern)",
    # 5.0.1: the top of a chat.
    "Loading earlier messages…", "Beginning of the conversation",
    # 5.0.1.1: smaller rows in the chat list.
    "Compact chat list",
    # 5.1: the mini app menu and its retry.
    "Reload", "Retry",
    # 5.1: what the chat list says aloud: a secret chat, the unread counter and the @ and ♥ badges.
    "Secret chat", "1 unread message", "%d unread messages", "Unread mentions", "Unread reactions",
    # 5.1: why a chat has no composer (send_rules.py), and where a chat opens when it has unread messages.
    "Only admins can post in this channel.", "Sending messages is not allowed in this group.",
    "The admins of this group restricted you from writing here.", "You cannot send messages to this chat.",
    "Unread messages",
    # 5.1: a bot's reply keyboard under the composer.
    "Bot keyboard",
    # 5.1.1: «Tamaño de los chats» (it replaces the compact list) and the optional margin bands.
    "Chat size (%)",
    "Margin bands", "No bands", "Top", "Bottom", "Top and bottom",
    # 5.1.1: Telegram's search in the chat (the bar under the messages) and the option that keeps the old one.
    "Classic in-chat search", "{current} of {total}", "No results", "Previous result", "Next result",
    "Show results as a list", "Show results in the chat", "Jump to date",
    # 5.1.1: what VoiceOver and TalkBack say a forwarded message's «Reenviado de» header does.
    "Open the original message",
    # 5.1.1 (2): «Tamaño de las fotos» and the «Archivados» row over the list, hidden or shown as in Telegram.
    "Photo size (%)", "Archived chats in the chat list", "Hide archived chats", "Show archived chats",
)

MOBILE = {
    'Desconectar Apple TV': 'Disconnect Apple TV',
    'Te tiene en sus contactos': 'Has you in their contacts',
    'No te tiene en sus contactos': 'Does not have you in their contacts',
    'Exportar chat': 'Export chat',
    'Incluir archivos multimedia': 'Include media files',
    'Tamaño máximo por archivo (MiB)': 'Maximum size per file (MiB)',
    'En los chats públicos solo se exportan tus mensajes.': 'Public chats export only your own messages.',
    'Omitidos': 'Skipped',
    'Cancelado': 'Cancelled',
    'Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos': 'Allow alerts and replies for this chat while both apps are open',
    'Guardar como…': 'Save',
    'Descartar': 'Remove',
    'Formato': 'Format',
    'Archivos': 'Files',
    'No disponible': 'Unavailable',
    'Listo': 'Done',
    'Compartir': 'Share',
    'Tamaño de mensajes (px)': 'Message size (px)',
    'Tamaño de cabecera (px)': 'Header size (px)',
    'Origen del color de las burbujas recibidas': 'Incoming bubble color source',
    'Telegram original': 'Original Telegram',
    'Adaptar las burbujas recibidas al fondo': 'Adapt incoming bubbles to wallpaper',
    'Los temas claros mantienen opacas las burbujas recibidas.': 'Light themes keep incoming bubbles opaque.',
    'Difuminado de la cabecera del chat': 'Chat header blur',
    'Difuminado de la cabecera de la lista de chats': 'Chat list header blur',
    'Tamaño de nombres (px)': 'Name size (px)',
    'Tamaño de previsualización (px)': 'Preview size (px)',
    'Tamaño de metadatos (px)': 'Metadata size (px)',
    'Interlineado de mensajes (%)': 'Message line height (%)',
    'Separación entre mensajes (px)': 'Space between messages (px)',
    'Relleno horizontal de mensajes (px)': 'Horizontal message padding (px)',
    'Relleno vertical de mensajes (px)': 'Vertical message padding (px)',
    'Altura mínima de botones (px)': 'Minimum button height (px)',
    'Líneas de previsualización': 'Preview lines',
    'Alineación de burbujas': 'Bubble alignment',
    'Según remitente': 'By sender',
    'Todas al inicio': 'All at the start',
    'Todas al final': 'All at the end',
    'Centradas': 'Centered',
    'Fotos en la lista de chats': 'Photos in the chat list',
    'Horas en la lista de chats': 'Times in the chat list',
    'Contadores en la lista de chats': 'Counters in the chat list',
    'Texto de mensajes recibidos': 'Incoming message text',
    'Texto de mensajes enviados': 'Outgoing message text',
    'Metadatos de mensajes recibidos': 'Incoming message metadata',
    'Metadatos de mensajes enviados': 'Outgoing message metadata',
    'Texto y legibilidad': 'Text and readability',
    'Navegación y controles': 'Navigation and controls',
    'Lista de chats': 'Chat list',
    'Mensajes y burbujas': 'Messages and bubbles',
    'Colores de interfaz y mensajes': 'Interface and message colors',
    'Vista previa del aspecto': 'Appearance preview',
    'Conversación de ejemplo': 'Example conversation',
    'Esta previsualización permite comprobar el tamaño y las líneas antes de volver a tus chats.': 'This preview lets you check the size and lines before returning to your chats.',
    'Así se verá un mensaje recibido con tus ajustes.': 'This is how an incoming message will look with your settings.',
    'Y así se verá tu respuesta.': 'And this is how your reply will look.',
    'Tú': 'You',
    'Ejemplo': 'Example',
    'Vista previa': 'Preview',
    'Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.': 'Zero inherits the general size. Independent sizes do not change your selected typeface.',
    'Los fondos de las burbujas se cambian con los colores de Apariencia.': 'Bubble backgrounds are changed using the Appearance colors.',
    'Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.': 'Telegram has temporarily limited downloads. Wait before trying again.',
    'Usar más diálogos del sistema': 'Use more system dialogs',
    'Cancelando…': 'Cancelling…',
    'Pausando…': 'Pausing…',
    'Pausada': 'Paused',
    'Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.': 'Notification privacy is awaiting confirmation. The app will retry; this does not invalidate registrations already accepted by Telegram.',
    'Descargas': 'Downloads',
    'En cola': 'Queued',
    'Descargando…': 'Downloading…',
    'Descarga completada': 'Download complete',
    'Descarga fallida': 'Download failed',
    'Descarga cancelada': 'Download cancelled',
    'Abriendo…': 'Opening…',
    'Guardando…': 'Saving…',
    'Preparando para compartir…': 'Preparing to share…',
    'Progreso de descarga': 'Download progress',
    'Reintentar desde el principio': 'Retry from the beginning',
    'No hay descargas.': 'No downloads.',
    'Este archivo está protegido o la cuenta ya no está disponible.': 'This file is protected or the account is no longer available.',
    'La descarga se interrumpió por falta de respuesta. Puedes reintentarla.': 'The download stopped because no response arrived. You can retry it.',
    'La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.': 'The download stopped. Check your connection and try again.',
    'No hay espacio suficiente para guardar el archivo.': 'There is not enough space to save the file.',
    'El archivo ya no está disponible.': 'The file is no longer available.',
    'No se pudo completar la descarga. Puedes reintentarla.': 'The download could not be completed. You can retry it.',
    'No se pudo abrir el archivo. Puedes guardarlo o compartirlo.': 'The file could not be opened. You can save or share it.',
    'Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa.': 'You can close this panel. Downloads will continue while the app is active.',
    'No se pudo consultar la descarga. Vuelve a intentarlo.': 'The download status could not be checked. Try again.',
    'No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.': 'The download could not be started. Check your connection and try again.',
    'No se pudo completar esta acción. Vuelve a intentarlo.': 'This action could not be completed. Try again.',
    'Comprobar notificaciones': 'Check notifications',
    'Permiso de notificaciones concedido por el sistema.': 'Notification permission granted by the system.',
    'Permiso del sistema: sin comprobar.': 'System permission: not checked.',
    'Actualizar': 'Refresh',
    'Esta comprobación consulta el registro. No envía una notificación de prueba.':
        'This check reads the registration status. It does not send a test notification.',
    'Las notificaciones están desactivadas en esta app.': 'Notifications are turned off in this app.',
    'Permiso denegado. Activa las notificaciones en Ajustes del sistema.':
        'Permission denied. Enable notifications in system Settings.',
    'Todavía no se ha concedido permiso para las notificaciones.': 'Notification permission has not been granted yet.',
    'Telegram ha aceptado el registro de {count} cuenta(s).': 'Telegram has accepted registration for {count} account(s).',
    'La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.':
        'Notification activation is incomplete. The app will retry automatically.',
    'Conecta una cuenta para comprobar el registro de notificaciones.':
        'Connect an account to check notification registration.',
    'El sistema no ha podido activar las notificaciones.': 'The system could not enable notifications.',
    'Esperando a que se complete el registro de notificaciones.': 'Waiting for notification registration to complete.',
    'Entorno de Apple: desarrollo.': 'Apple environment: development.',
    'Entorno de Apple: distribución.': 'Apple environment: distribution.',
    'Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema.':
        'If alerts do not appear, check notification permission and Focus modes in system Settings.',
    'No se pudo consultar el estado. Vuelve a intentarlo.': 'Could not check the status. Try again.',
    'No se pudo completar la activación de las notificaciones.': 'Notification activation could not be completed.',
    'Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.':
        'Accounts registered with Telegram: {registered}. Connected accounts: {connected}.',
    'Paso: permiso de notificaciones del sistema.': 'Step: system notification permission.',
    'Paso: registro del dispositivo con Apple.': 'Step: device registration with Apple.',
    'Paso: registro del dispositivo con el sistema.': 'Step: device registration with the system.',
    'Paso: privacidad de los avisos en Telegram.': 'Step: notification privacy on Telegram.',
    'Paso: registro con Telegram.': 'Step: registration with Telegram.',
    'Paso: activación de las notificaciones.': 'Step: notification activation.',
    'El sistema no ha autorizado los avisos.': 'The system has not authorized notifications.',
    'Falta solicitar el permiso de notificaciones.': 'Notification permission still needs to be requested.',
    'No se pudo consultar el permiso de notificaciones del sistema.': 'The system notification permission could not be checked.',
    'Telegram no confirmó los ajustes de privacidad de los avisos.': 'Telegram did not confirm notification privacy settings.',
    'Telegram no confirmó el registro de este dispositivo.': 'Telegram did not confirm this device registration.',
    'No se recibió a tiempo una respuesta a la solicitud.': 'The request did not receive a response in time.',
    'La conexión falló durante la solicitud.': 'The connection failed during the request.',
    'La app no pudo preparar o procesar la solicitud.': 'The app could not prepare or process the request.',
    'La activación falló por un error no identificado.': 'Activation failed because of an unidentified error.',
    'Falta la configuración del proveedor de notificaciones de esta app en Telegram.':
        'The notification provider configuration for this app is missing in Telegram.',
    'Telegram devolvió un error al procesar la solicitud.': 'Telegram returned an error while processing the request.',
    'Telegram rechazó el identificador de notificaciones del dispositivo.': 'Telegram rejected the device notification identifier.',
    'Telegram no pudo validar la sesión de esta cuenta.': 'Telegram could not validate this account session.',
    'Telegram ha limitado temporalmente estas solicitudes.': 'Telegram has temporarily limited these requests.',
    'Apple no pudo registrar el dispositivo para recibir avisos.': 'Apple could not register the device for notifications.',
    'No hay un código de error disponible para esta comprobación.': 'No error code is available for this check.',
    'Código: {code}.': 'Code: {code}.',
    'Restablecer': 'Reset',
    'Liquid Glass nativo': 'Native Liquid Glass',
    'Usar controles de cristal nativos de Apple en iOS 26 o posterior. Respeta Reducir transparencia y Reducir movimiento. Desactivado por defecto.':
        'Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.',
    'Conéctate para ir al mensaje.': 'Connect to go to the message.',
    'Abrir en el reproductor del sistema': 'Open in system player',
    'Se muestra una vista previa. Reintenta para cargar la calidad seleccionada.':
        'Showing a preview. Retry to load the selected quality.',
    'Tipo de contenido': 'Media type', 'Calidad de las fotos': 'Photo quality',
    'Restablecer ajustes de apariencia': 'Reset appearance settings',
    'Restablecer ajustes de personalización': 'Reset customization settings',
    'Restablecer todos los ajustes': 'Reset all settings',
    'Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.':
        'All settings of this app will be reset on this device. Your accounts, sessions, messages and security lock will be kept. Settings stored in Telegram will not change.',
    'Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.':
        'The settings in this section will be reset on this device. Your accounts, sessions, messages and security lock will be kept. Settings stored in Telegram will not change.',
    'Color de controles': 'Control color', 'Decoración de títulos y menús': 'Title and menu decoration',
    'Título de la lista de chats': 'Chat list title', 'Acción de cabecera': 'Header action',
    'Composición de la interfaz': 'Interface layout', 'Estilo de controles': 'Control style',
    'Entre corchetes': 'Bracketed', 'Sin corchetes': 'Plain', 'Iconos': 'Icons',
    'Navegación': 'Navigation', 'Menú': 'Menu', 'Pestañas inferiores': 'Bottom tabs',
    'Navegación principal': 'Main navigation', 'Alineación de cabecera': 'Header alignment',
    'Izquierda': 'Left', 'Centrada': 'Centered', 'Separadores de chats': 'Chat separators',
    'Discontinuos': 'Dashed', 'Continuos': 'Solid', 'Ninguno': 'None',
    'Color de títulos': 'Title color', 'Color secundario': 'Secondary color',
    'Color de paneles': 'Panel color', 'Color de separadores': 'Separator color',
    'Color de contadores': 'Counter color', 'Altura mínima de chats (px)': 'Minimum chat height (px)',
    'Tamaño de fotos en la lista (px)': 'List photo size (px)', 'Margen de separadores (px)': 'Separator inset (px)',
    'Grosor de títulos': 'Title weight', 'Ancho máximo de burbujas (%)': 'Maximum bubble width (%)',
    'Mostrar estado en línea de la conexión': 'Show online connection status',
    'Nombres de remitentes en chats privados': 'Sender names in private chats',
    'Bordes de burbujas': 'Bubble borders', 'Restablecer composición': 'Reset interface layout',
    'Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.':
        'Zero keeps the usual size. These options only change the appearance on this device.',
    'Compartir con Apple TV': 'Share with Apple TV',
    'Abrir tema': 'Open topic',
    'Activar temas': 'Enable topics',
    'Buscar temas': 'Search topics',
    'Cambiar nombre': 'Rename',
    'Cargar más': 'Load more',
    'Crear tema': 'New topic',
    'Debate vinculado': 'Linked discussion',
    'Desactivar temas': 'Disable topics',
    'Elegir tema': 'Choose a topic',
    'Eliminar tema': 'Delete topic',
    'Eliminar tema y todos sus mensajes': 'Delete this topic and all its messages?',
    'No puedes enviar mensajes a este tema': 'You cannot write in this topic.',
    'Nombre del tema': 'Topic name',
    'Oculto': 'Hidden',
    'Organizar el grupo por temas': 'Organize the group into topics',
    'Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo.': 'Organize this group into topics. A basic group will be upgraded to a supergroup.',
    'Tema cerrado': 'This topic is closed.',
    'Todos los temas': 'All topics',
    'Volver a mostrar todos los mensajes juntos': 'Show all messages together again',
    'Reabrir tema': 'Reopen topic',
    'Cerrar tema': 'Close topic',
    'Mostrar tema': 'Show General',
    'Ocultar tema': 'Hide General',
    'Menú del chat': 'Chat menu',
    'Archivo de audio': 'Audio file',
    'Marcar como leído o no leído': 'Mark as read or unread',
    'Archivar o desarchivar': 'Archive or unarchive',
    'Fijar o desfijar': 'Pin or unpin',
    'Sin acción': 'No action',
    'Buscar en ajustes': 'Search settings',
    'SF Compact (si está instalada)': 'SF Compact (when installed)', 'Política de privacidad': 'Privacy policy', 'Eliminar mi cuenta de Telegram': 'Delete my Telegram account',
    'Continuar en Telegram para confirmar la eliminación definitiva': 'Continue to Telegram to confirm permanent deletion',
    'Denunciar mensaje': 'Report message', 'Denuncia enviada a Telegram.': 'Report sent to Telegram.',
    'Comentario': 'Comment', 'Búsquedas recientes': 'Recent searches',
    'Borrar búsquedas recientes': 'Clear recent searches',
    'Chats frecuentes': 'Frequent chats',
    'Restablecer nombre': 'Reset app name',
    'Editado el': 'Edited on',
    'Previsualizar las fotos': 'Preview photos',
    'Al deslizar un chat hacia la izquierda': 'Swipe a chat to the left',
    'Al deslizar un chat hacia la derecha': 'Swipe a chat to the right',
    'Nombres de chats para Siri': 'Chat names for Siri',
    'Siri podrá usar los nombres de los chats que selecciones en esta cuenta.': 'Siri can use the names of the chats you select in this account.',
    'Desmarcar todos': 'Deselect all',
    'Nombre visible de la app': 'App display name',
    'Color de burbujas recibidas': 'Incoming bubble color',
    'Color de burbujas enviadas': 'Outgoing bubble color',
    'Iniciar sesion': 'Sign in',
    'Entrar con codigo QR': 'Sign in with QR code',
    'Te hemos enviado el codigo a Telegram o por SMS.': 'The code was sent to your Telegram app or by SMS.',
    'Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.':
        'Scan this code with Telegram on another device: Settings > Devices > Link Desktop Device.',
    'Volver': 'Back',
    'Archivados': 'Archived chats',
    'Cuentas': 'Accounts',
    'No hay chats.': 'No chats.',
    'Escribe un mensaje': 'Write a message…',
    'Enviar': 'Send',
    'Eliminar para todos': 'Delete for everyone',
    'Fijar': 'Pin',
    'Desfijar': 'Unpin',
    'Editando mensaje': 'Editing message',
    'Respondiendo a': 'Replying to',
    'Chat': 'Chat',
    'Entrante': 'Incoming',
    'Saliente': 'Outgoing',
    'Reenviar a...': 'Forward to…',
    'Pendiente de envio': 'Waiting to send',
    'Mensajes anteriores': 'Older messages',
    'Idioma': 'Language',
    'Tema': 'Theme',
    'Tamaño de letra': 'Font size',
    'Mostrar el texto solo en ASCII': 'Show text as ASCII only',
    'Mostrar segundos en la hora': 'Show seconds in timestamps',
    'Guardar una copia para usar sin conexion': 'Keep a copy to use offline',
    'Burbujas': 'Bubbles',
    'Unirse / salir': 'Join / leave',
    'Diseño del perfil': 'Profile design',
    'Secciones': 'Sections',
    'Botones': 'Buttons',
    'Densidad': 'Density',
    'Compacta': 'Compact',
    'Normal': 'Normal',
    'Amplia': 'Spacious',
    'Alineación': 'Alignment',
    'Al inicio': 'Start alignment',
    'Centrada': 'Centered',
    'Ancho de la tarjeta (px)': 'Card width (px)',
    'Tamaño del avatar (px)': 'Avatar size (px)',
    'Grosor del borde (px)': 'Border width (px)',
    'Avatar circular': 'Round avatar',
    'Fondo de cabecera': 'Header background',
    'Texto de cabecera': 'Header text',
    'Acento del avatar': 'Avatar accent',
    'Borde de cabecera': 'Header border',
    'Restaurar ficha predeterminada': 'Restore contact card defaults',
    'Borrar todos los datos': 'Delete all app data',
    'Caché': 'Cache',
    'Liberado: {size}': 'Freed: {size}',
    'Añadir cuenta': 'Add account',
    'Alias': 'Alias',
    'Usar': 'Use',
    'Acerca de': 'About',
    'Version': 'Version',
    '¿Cerrar la sesion de esta cuenta en este dispositivo?': 'Sign this account out on this device?',
    '¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.':
        'Delete all data? Every account on this device will be signed out.',
    'reenviado': 'Forwarded',
    'Error': 'Error',
    'Accion guardada; se enviara al volver la conexion.': '◷ Saved offline: it will be sent when the connection returns.',
    'Nombre visible solo en este dispositivo': 'Name shown only on this device',
    'Este chat es de solo lectura.': 'This chat is read-only.',
    'Reaccionar': 'React',
    'PIN o contraseña': 'App password',
    'Repetir': 'Confirm',
    'Contraseña incorrecta': 'Incorrect app password.',
    # 3.5.1: downloads, saving to the gallery and the history sheets.
    'Álbum': 'Album',
    'Pausar': 'Pause',
    'Reanudar': 'Resume',
    'Eliminar archivo': 'Delete file',
    '¿Eliminar el archivo descargado? No se puede deshacer.': 'Delete the downloaded file? This cannot be undone.',
    'Guardar en archivos': 'Save to Files',
    'Guardar en galería': 'Save to gallery',
    'Guardado en la galería.': 'Saved to the gallery.',
    'Historial de notificaciones': 'Notification history',
    'Historial de descargas': 'Download history',
    'Ir a la descarga': 'Go to download',
    'Gestionar en Descargas': 'Manage in Downloads',
    'Abrir Fotos': 'Open Photos',
    'Abrir en la galería': 'Open in the gallery',
    'Abrir la app Archivos': 'Open the Files app',
    'Abrir la copia guardada': 'Open the saved copy',
    'La copia guardada ya no está disponible.': 'The saved copy is no longer available.',
    'Ir al mensaje': 'Go to message',
    'Descargar de nuevo': 'Download again',
    'No hay notificaciones recientes.': 'No recent notifications.',
    'Limpiar': 'Clear',
    'Historial borrado.': 'History cleared.',
    # 4.0: «Diseños», the interface as a design the user chooses.
    'Diseños': 'Designs',
    # 4.0: the welcome screen, the first time the app opens.
    'Elige tu diseño': 'Choose your design',
    'Puedes cambiarlo cuando quieras en Ajustes.': 'You can change it at any time in Settings.',
    'Web': 'Web',
    'Clásico': 'Classic',
    'Moderno': 'Modern',
    'La interfaz de todas las versiones de TeleGraph, dibujada como una página web.':
        'The interface of every TeleGraph version, drawn as a web page.',
    'El aspecto de terminal de TeleGraph, con los controles del propio sistema.':
        'The terminal look of TeleGraph, with the controls of the system itself.',
    'Una interfaz redondeada con los movimientos del sistema.': 'A rounded interface with the movements of the system.',
    'Pronto podrás crear, guardar, nombrar y compartir tus propios diseños.':
        'Soon you will be able to create, save, name and share your own designs.',
    'Opciones de los diseños Clásico y Moderno': 'Options of the Classic and Modern designs',
    'Material de barras y menús': 'Bar and menu material',
    'Opaco': 'Opaque',
    'Translúcido': 'Translucent',
    'Velocidad de los movimientos': 'Speed of movements',
    'Rápida': 'Fast',
    'Suave': 'Gentle',
    'Vibración': 'Vibration',
    'Botón flotante': 'Floating button',
    'Solo en los diseños Clásico y Moderno. Todos los demás ajustes de apariencia y personalización se aplican a todos los diseños.':
        'Only in the Classic and Modern designs. All other appearance and personalization settings apply to every design.',
}


def _norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c)).strip(' .:…')


_installed = False


@lru_cache(maxsize=1)
def web_keys():
    """Read the generated translation index, including on native Wear without a WebView."""
    import json
    from pathlib import Path
    return tuple(json.loads(Path(__file__).with_name('web_keys.json').read_bytes()))


def install():
    """Register mobile keys (and reuse desktop translations by meaning)."""
    global _installed
    if _installed:
        return
    from tg_ascii import i18n
    from tg_ascii.translations import CATALOGUES
    from . import packed_languages
    if packed_languages.install(i18n, CATALOGUES):
        _installed = True
        return
    # A release ships the compiled overlays only. If its index is unreadable,
    # keep the independent shared catalogue instead of importing absent sources.
    from importlib.util import find_spec
    if find_spec(__package__ + '.translations_mobile') is None:
        _installed = True
        return
    from . import translations_mobile
    translations_mobile.install(CATALOGUES)
    for english, spanish in {
        'Use Telegram chat backgrounds when available': 'Usar los fondos de los chats de Telegram cuando estén disponibles',
        'Color / gradient': 'Color o degradado', 'All chats in this app': 'Todos los chats de esta app',
        'Preview and edit': 'Previsualizar y editar', 'No active stories.': 'No hay historias activas.',
        'Media unavailable.': 'El contenido ya no está disponible.', 'Intensity': 'Intensidad',
        'Restore default': 'Restaurar el fondo predeterminado', 'Audience': 'Audiencia',
        'Also in Telegram': 'También en Telegram', 'Apply to': 'Aplicar en',
        'Telegram keeps global solid and gradient backgrounds on this device.':
            'Telegram guarda los colores y degradados generales solo en este dispositivo.',
    }.items():
        CATALOGUES['es'].setdefault(english, spanish)
    # Desktop hint whose Spanish catalogue entry is missing (shown unaccented).
    CATALOGUES['es'].setdefault('Use + and your country calling code: +34 (Spain), +56 (Chile), +1 (US/Canada), etc.',
                                'Usa + y el prefijo de tu país: +34 (España), +56 (Chile), +1 (EE. UU./Canadá), etc.')
    # 3.5 (11): stories, News refresh and the watch chat history (entries above win).
    from . import translations_v351
    translations_v351.install(CATALOGUES)
    # 3.5.1: texts that had no translation in any language (entries above win).
    from . import translations_mobile_351
    translations_mobile_351.install(CATALOGUES)
    from . import translations_watch_351
    translations_watch_351.install(CATALOGUES)
    # 4.0: «Diseños».
    from . import translations_mobile_40
    translations_mobile_40.install(CATALOGUES)
    # 4.0 phase 3w: the core keeps «Encuestas» (the shared media's polls tab) as its own English text;
    # «Polls» says it in English and has its translations, with German's taken from «Encuestas».
    if i18n.TRANSLATIONS.get('Encuestas', 'Encuestas') == 'Encuestas':
        i18n.TRANSLATIONS['Encuestas'] = 'Polls'
        for catalogue in CATALOGUES.values():
            if 'Encuestas' in catalogue and 'Polls' not in catalogue:
                (catalogue.maps[-1] if isinstance(catalogue, ChainMap) else catalogue)['Polls'] = catalogue['Encuestas']
    # The profile tab is a noun. Punctuation-insensitive matching would pick the 'Saved.' toast.
    i18n.TRANSLATIONS['Saved'] = 'Saved'
    index = {}
    for english, spanish in CATALOGUES.get('es', {}).items():
        index.setdefault(_norm(spanish), english)
    for spanish, english in i18n.TRANSLATIONS.items():
        index.setdefault(_norm(spanish), english)
    for key in web_keys():
        if key in i18n.TRANSLATIONS:
            continue
        english = MOBILE.get(key) or index.get(_norm(key))
        if english:
            i18n.TRANSLATIONS[key] = english
            i18n._SPANISH_FALLBACK.setdefault(english, key)
    from . import translations_mobile_4b
    translations_mobile_4b.install(i18n, CATALOGUES)
    # 4.0 phase 5: what the parity review found missing.
    from . import translations_mobile_5
    translations_mobile_5.install(CATALOGUES)
    from . import translations_mobile_401b
    translations_mobile_401b.install(CATALOGUES)
    from . import translations_mobile_402b
    translations_mobile_402b.install(CATALOGUES)
    from . import translations_mobile_41b
    translations_mobile_41b.install(CATALOGUES)
    # 4.0.1 (points 3–6): activity in the list, folder tags, bottom tabs and transparent mode.
    from . import translations_mobile_401a
    translations_mobile_401a.install(CATALOGUES)
    # 4.0.2: editing one's own photo again.
    from . import translations_mobile_402a
    translations_mobile_402a.install(CATALOGUES)
    # 4.1 (points 15 and 16): «Edit profile», «Change photo» and «Use an emoji».
    from . import translations_mobile_41a
    translations_mobile_41a.install(CATALOGUES)
    # 4.1: the 80 languages; last, after every layer above.
    from . import languages
    languages.install(i18n, CATALOGUES)
    # 4.2: chat folders, the QR codes and the scanner.
    from . import translations_mobile_42a
    translations_mobile_42a.install(CATALOGUES)
    from . import translations_mobile_42b
    translations_mobile_42b.install(CATALOGUES)
    from . import translations_mobile_42c
    translations_mobile_42c.install(CATALOGUES)
    # 4.3: replying to photos, keyboard controls and sticker editor.
    from . import translations_mobile_43a, translations_mobile_43b, translations_mobile_43c
    translations_mobile_43a.install(CATALOGUES)
    translations_mobile_43b.install(CATALOGUES)
    translations_mobile_43c.install(CATALOGUES)
    from . import translations_mobile_43d, translations_mobile_43e
    translations_mobile_43e.install(CATALOGUES)
    translations_mobile_43d.install(CATALOGUES)
    from . import translations_mobile_43f
    translations_mobile_43f.install(CATALOGUES)
    # 4.3: «Send when online» among the choices of holding «Enviar».
    from . import translations_mobile_43s
    translations_mobile_43s.install(CATALOGUES)
    # 5.0.1: the top of a chat while older messages load, and the beginning of the conversation.
    from . import translations_mobile_501
    translations_mobile_501.install(CATALOGUES)
    from . import translations_mobile_5011
    translations_mobile_5011.install(CATALOGUES)
    # 5.1: «Recargar» in the mini app menu and «Reintentar» after a failed launch.
    from . import translations_mobile_51
    translations_mobile_51.install(CATALOGUES)
    # 5.1: why a chat has no composer (send_rules.py).
    from . import translations_mobile_51_send
    translations_mobile_51_send.install(CATALOGUES)
    # 5.1: the chat list's spoken labels (secret chat, unread counter, @ and ♥ badges).
    from . import translations_mobile_51_list
    translations_mobile_51_list.install(CATALOGUES)
    # 5.1.1: the size of the chat list's rows and the margin bands.
    from . import translations_mobile_511
    translations_mobile_511.install(CATALOGUES)
    # 5.1.1: Telegram's search in the chat and «Búsqueda clásica en el chat».
    from . import translations_mobile_511_search
    translations_mobile_511_search.install(CATALOGUES)
    # 5.1.1: «Reenviado de X» opens the original chat or channel, and Telegram's notices when it cannot.
    from . import translations_mobile_511_forward
    translations_mobile_511_forward.install(CATALOGUES)
    # 5.1.1 (2): «Tamaño de las fotos» and the «Archivados» row that can be hidden.
    from . import translations_mobile_5112
    translations_mobile_5112.install(CATALOGUES)
    from . import translations_mobile_52_list
    translations_mobile_52_list.install(CATALOGUES)
    from . import translations_mobile_52
    translations_mobile_52.install(CATALOGUES)
    from . import translations_mobile_521
    translations_mobile_521.install(CATALOGUES)
    from . import translations_mobile_53
    translations_mobile_53.install(CATALOGUES)
    from . import translations_incoming
    translations_incoming.install(CATALOGUES)
    from . import translations_mobile_531
    translations_mobile_531.install(CATALOGUES)
    from . import translations_home_icons
    translations_home_icons.install(CATALOGUES)
    from . import translations_story_author
    translations_story_author.install(CATALOGUES)
    from . import translations_target
    translations_target.install(CATALOGUES)
    from . import translations_gestures
    translations_gestures.install(CATALOGUES)
    from . import translations_menus
    translations_menus.install(CATALOGUES)
    from . import translations_cloud_531
    translations_cloud_531.install(CATALOGUES)
    from tg_ascii import translations_tools_531
    translations_tools_531.install(CATALOGUES)
    # The mobile entry opens the group's moderation controls.
    CATALOGUES['fil']['Moderation'] = 'Pangangasiwa sa grupo'
    _installed = True
