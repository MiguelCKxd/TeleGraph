'use strict';
/* TeleGraph mobile interface. All Telegram work happens in the Python core
   (the desktop's tg_ascii package); this file only draws it and forwards
   taps. Interface texts are the desktop's Spanish keys, translated by the
   core's i18n through /api/strings. */

const Q = new URLSearchParams(location.search);
const TOKEN = Q.get('t') || '';
const PLATFORM = Q.get('platform') || '';
// Desktop "Complex features" (on by default on mobile): Ajustes › Funciones complejas.
const feature = (key) => !(typeof state !== 'undefined' && state.settings && state.settings.advanced_features
  && state.settings.advanced_features[key] === false);
// A chat in its own system window (iPadOS scene, Android task): only that chat.
const WINDOW_CHAT = Q.get('window') === '1' && /^-?\d+$/.test(Q.get('chat') || '') ? Number(Q.get('chat')) : null;
const WINDOW_ACCOUNT = WINDOW_CHAT === null ? null : Q.get('account') || '!';
const resourceAuth = () => 't=' + encodeURIComponent(TOKEN) +
  (WINDOW_ACCOUNT === null ? '' : '&window_account=' + encodeURIComponent(WINDOW_ACCOUNT));
const unavailableWindow = () => WINDOW_ACCOUNT !== null && WINDOW_ACCOUNT !== state.account;
// The iOS app running on a Mac: pointer, keyboard and resizable windows.
const MAC = Q.get('mac') === '1';
const TOUCH = (PLATFORM === 'Android' || PLATFORM === 'iOS') && !MAC;
// iPad, Mac and wide windows: chat list beside the conversation.
// View setting (Settings › Appearance › View): automatic, single or double.
const LISTS = ['news', 'stories', 'chats', 'archived', 'contacts', 'settings', 'calls'];
const WIDE = () => {
  if (WINDOW_CHAT !== null) return false;  // a system window shows only its chat
  const layout = (typeof state !== 'undefined' && state.appearance && state.appearance.layout) || 'auto';
  if (layout === 'single') return false;
  const sections = state.appearance?.presentation?.split_sections;
  const section = state.view === 'devices' ? 'settings' : LISTS.includes(state.view) ? state.view : state.list;
  if (sections && section && !['chats','archived'].includes(section) && !sections.split(',').includes(section)) return false;
  return innerWidth >= (layout === 'double' ? 560 : 760);
};
// The list covers the whole width (dragged over the chat): chats open full screen.
const listCoversAll = () => { const width = Number((state.appearance || {}).side_width) || 0; return width >= 2 && width >= innerWidth - 160; };
// Safe areas measured by the native shell (iOS); CSS env() is the fallback.
for (const [name, value] of [['--top', Q.get('top')], ['--bottom', Q.get('bottom')]]) {
  if (value && Number(value) > 0) document.documentElement.style.setProperty(name, Number(value) + 'px');
}
const QUICK = ['👍', '❤', '😂', '😮', '😢', '🔥', '👏', '🎉'];

const KEYS = [
  'Action menus', 'Tap to show or hide an action. Drag to reorder.', 'Selected chats', 'Selected messages', 'Chat header', 'Chat list header', 'Selected contacts', 'Featured actions', 'Highlight action', 'Remove highlight', 'Bubble tails',
  /* Telegram tools */ 'Telegram tools', 'Mentions', 'Mark all mentions as read', 'Media calendar', 'Send as', 'Send anonymously', 'Story albums', 'Public posts', 'Telegram Business', 'Quick replies', 'Requests and recent actions', 'Statistics', 'Next mention', 'Next month', 'Previous month', 'Mention',
  /* Shared composer and presentation controls */ 'Invite links', 'Moderation', 'Restrict saving content', 'Caption below', 'Caption above', 'Search with bot', 'View as messages', 'Content protection', 'Caption above media',
  /* cloud keys */ 'Unsupported draft. Changes stay on this device.', 'Address (up to 96 characters)', 'Your system may use its own sound for some notifications.', 'Next poll', 'Unread poll votes', 'Mark all poll votes as read', 'Search filters', 'Chat type', 'Video messages', 'Archived only', 'From date', 'To date', 'Type at least two characters or choose a media type.', 'Birthdays', 'Tomorrow', 'Telegram sounds', 'Add sound', 'Save for notifications', 'Play sound', 'Stop playback', 'Remove this sound from your account?', 'Sound limit reached.', 'Choose a shorter or smaller audio file.', 'Maximum duration', 'Maximum size', 'Business hours', 'Business location', 'Open 24 hours', 'Add interval', 'Next day', 'Opening time', 'Closing time', 'Include coordinates', 'Latitude', 'Longitude', 'Remove business hours', 'Remove business location', 'Telegram Business is unavailable for this account.', 'Enter valid coordinates.', 'Check the opening and closing times.', 'Next poll vote', 'GIF', 'Archived chats', 'Archived chats only', 'Clear', 'Check the date range.', 'Enter two characters or select a media type.', 'Today', 'Yesterday', 'Remove location', 'Use both coordinates or leave both blank.', 'Check the address and coordinates.', 'You need Telegram Business to edit this information.', 'Remove interval', 'Notification sounds', 'Upload sound', 'Remove sound', 'Remove this notification sound from your Telegram account?', 'Sound saved.', 'This audio file is too large.', 'Could not play this sound.', 'Manage sounds', 'Use this sound', 'No notification sounds yet.', 'System notification settings', 'Sound settings', 'Select a sound', 'Choose a time zone', 'Notification sound limits',

  'Saved', 'Saved Tags', 'Tags', 'Search by tags', 'Tags require Telegram Premium.', 'Edit tag',
  'Choose one or more tags to filter.', 'Could not save changes.', 'Remove the old reactions from this message before adding tags.',
  'Top gradient', 'Gray background for pinned chats', 'Telegram blur', 'Show peer colors', 'Use channel colors in News', 'Bottom bar style', 'Custom', 'Search bubble', 'Show tab labels', 'Tab color', 'Tab order', 'Third-party verification', 'Colored silhouettes', 'Move up', 'Move down', 'Música del perfil',
  'Business introduction', 'Full screen', 'Exit full screen', 'Mini app', 'Add to profile', 'No messages yet', 'Send a message or tap the sticker', 'Music', 'monthly users', 'Open in Telegram', 'Showing saved news', 'Shuffle', 'Repeat', 'Packs', 'View {count} packs',
  // 3.5.1 histories: retention choices and «Delete by period» presets.
  '1 day', '7 days', '30 days', '90 days', '1 year', 'Unlimited', 'Last hour', 'Last 24 hours', 'Last 7 days',
  'Last 4 weeks', 'All time', 'Between two dates',
  'Photos and videos', 'All', 'Videos', 'SD · Standard', 'HD · High quality', 'Original as file',
  'Share screen', 'Stop sharing screen', 'Picture in Picture', 'Picture in Picture is unavailable.',
  'Conectando...', 'Sin conexion', 'En linea', 'Reintentar', 'Iniciar sesion', 'Numero de telefono',
  'Include + and your country calling code. Example: +1 202 555 0123', 'Continuar',
  'Entrar con codigo QR', 'Codigo de Telegram', 'Te hemos enviado el codigo a Telegram o por SMS.',
  'Contraseña de verificacion en dos pasos', 'Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.',
  'Volver', 'Chats', 'Buscar', 'Ajustes', 'Archivados', 'Cuentas', 'No hay chats.', 'No hay mensajes en este chat.', 'Cargando...',
  'Escribe un mensaje', 'Enviar', 'Responder', 'Copiar', 'Editar', 'Eliminar', 'Eliminar para todos',
  'Reenviar', 'Fijar', 'Desfijar', 'Silenciar', 'Activar sonido', 'Archivar', 'Desarchivar',
  'Marcar como no leido', 'Marcar como leido', 'Cancelar', 'Copiado.', 'Editando mensaje', 'Respondiendo a',
  'Mensaje', 'Chat', 'Reenviar a...', 'Enviado.', 'Pendiente de envio', 'No enviado', 'Quitar',
  'Mensajes anteriores', 'Idioma', 'Tema', 'Oscuro', 'Claro', 'Sistema', 'Tamaño de letra',
  'Enter envia mensajes', 'Mostrar el texto solo en ASCII', 'Mostrar segundos en la hora',
  'Guardar una copia para usar sin conexion', 'Burbujas', 'Apariencia', 'Mensajes', 'Datos de la app',
  'Borrar caché', 'Borrar todos los datos', 'Caché', 'Liberado: {size}', 'Añadir cuenta', 'Cerrar sesion',
  'Alias', 'Usar', 'Subir', 'Acerca de', 'Version', '¿Cerrar la sesion de esta cuenta en este dispositivo?',
  '¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.', 'Activado', 'Desactivado',
  'Hoy', 'Ayer', 'Tu', 'editado', 'reenviado', 'Error', 'Accion guardada; se enviara al volver la conexion.',
  'Buscar en el chat', 'Sin resultados.', 'Nombre visible solo en este dispositivo', 'Guardar',
  'Este chat es de solo lectura.', 'Reaccionar', 'Más', 'Adjuntar', 'Foto', 'Vídeo', 'Archivo', 'Enviando...',
  'Contactos', 'Nuevo chat', 'Carpetas', 'Todos los chats', 'Saved Messages', 'Search in Telegram', 'Profile',
  'Phone number', 'Username', 'Bio', 'Members', 'Member', 'Owner', 'Administrator', 'Open chat', 'Open', 'Play', 'Typing…', 'Draft',
  'Send without sound', 'Schedule message', 'Open link', 'Copy link', 'Introduce un @usuario o telefono internacional.', 'Join',
  'Accent color', 'Unlimited local pins (device only)', 'Move pin up', 'Move pin down', 'Monochrome', 'Audio',
  'Select', 'Clear history', 'Delete chat', 'Leave', 'Vote', 'Retract vote', 'Pinned messages', 'App lock', 'Lock now',
  'Unlock', 'My profile', 'First name', 'Last name', 'Notificaciones', 'Reactions', 'Poll', 'Go to message', 'Save',
  'Saved.', 'Contraseña incorrecta', 'PIN o contraseña', 'Repetir',
  'Preview', 'Mark as read', 'Preview: not marked as read', 'Gallery', 'Camera', 'Contact', 'Block', 'Unblock',
  'Add contact', 'Edit contact', 'Delete contact', 'Groups in common', 'Shared media', 'Photos', 'Files', 'Links',
  'Voice messages', 'Save to Saved Messages', 'Question', 'Answer', 'Add answer', 'Multiple answers', 'Quiz',
  'Anonymous', 'Correct answer', 'Share contact', 'Create', 'Information',
  'Text color', 'Background color', 'Bubble corners', 'Button corners', 'Menu corners', 'Interface background image',
  'Chat background', 'Remove background', 'Custom app icon', 'Image', 'Default', 'Light', 'Orange', 'Blue', 'Red', 'Pink',
  'Brightness', 'Typeface', 'Use the interface background', 'Remove', 'Reconnect', 'Restart the app', 'Quit Tg-As',
  'Use device authentication', 'Change app password', 'Enable app lock', 'Disable app lock', 'The passwords do not match.',
  'Incorrect app password.', 'Unlock your messages', 'Remember this password. It is separate from your Telegram password and cannot be recovered.',
  'Confirm', 'Close chat', 'Open chat in new window', 'Windows', 'Choose account',
  'Choose account at startup when several are saved', 'Lock after', 'Immediately', '1 minute', '5 minutes', '1 hour',
  'Double view by section', 'All sections', 'Choose sections', 'Chats always uses double view when it is on.',
  'Incoming call', 'Outgoing call', 'Expanded story alignment', 'Left', 'Centered', 'Right', 'Text and element alignment', 'Chat names', 'Chat previews', 'Message text', 'Message field', 'Conversation title', 'News text', 'Menu items', 'Panel titles',
  'Swipe on the chat list', 'Chat actions', 'Switch folders', 'Mixed',
  'Edit folder', 'Add chats', 'Read all', 'Mute all', 'Unmute all', 'Show unread', 'Reorder tabs', 'Share folder', 'Done', 'Delete', 'Edit folders', 'Mute all chats in this folder?', 'Unmute all chats in this folder?', 'Mark all chats in this folder as read?', 'Some chats could not be updated.', 'Folder changed. Refresh and try again.',
  'Chats tab counter', 'Counter background', 'Counter number',
  'Counter shape', 'Number only', 'Pill',
  'Rounded square', 'Custom bar only',
  'Animate gradient',
  'Animate custom gradients',
  'Reset the stream key? This disconnects external encoders.', 'Start streaming now?', 'Delete this comment?',
  'Microphone is unavailable.', 'Stream unavailable.', 'No camera on this device.',
  'Show stream key', 'Hide stream key', 'Discard collage?',
  'Photo', 'Video', 'Live',
  'Collage', 'Dual camera', 'Flash',
  'Switch camera', 'Camera is unavailable.', 'Allow camera access in Settings.',
  'Microphone', 'Allow microphone access in Settings.', 'Retake',
  'Post as', 'Post to my profile', 'Allow screenshots',
  'Exclude people', 'Allow comments', 'Stars per comment',
  'Start live stream', 'Stream with another app', 'Live settings',
  'Stream key', 'Reset stream key', 'End live stream',
  'End this live stream?', 'Start live story as', 'Story duration',
  'Available stories', 'Weekly limit', 'Monthly limit',
  'Story limits', 'Photo library', 'Personal account',
  'Video cover', 'Mute video', 'Add link',
  'Add reaction', 'Add music', 'Add location',
  'Story unavailable.', 'Story limit reached.', 'Check your story settings.',
  'Delete comment', 'Save draft', 'Discard draft',
  'My story', 'Grid', 'Use this video',
  'Choose a photo or a video up to 60 seconds long.', 'Allow access', 'Start recording',
  'Stop recording', 'Add weather', 'Temperature',
  'Stream URL', 'Reset the stream key?', 'Anyone with the stream key can broadcast. Keep it private.',
  'Save on this device', 'Resume draft', 'The previous draft will be replaced.',
  'Active stories', 'Allow replies', 'Change layout',
  'Move elements by dragging them on the preview.', 'Video duration', 'Split into {count} stories and publish?',
  'Parts already published', 'Part', 'A live story is already active.',
  'Story posting requires Telegram Premium.', 'Try again later.', 'Live stream unavailable.',
  'A story can last up to 60 seconds.', 'Your weekly story limit has been reached.', 'Your monthly story limit has been reached.',
  'Live stream', 'Selected people', 'Stream ended.',
  'Active story limit', 'Trim video', 'Start time',
  'End time', 'Split into %d stories', 'Published parts',
  'There are not enough available stories for this video.', 'Review the published parts before trying again.', 'Temperature (°C)',
  'Move on the preview', 'Preview story', 'Story elements',
  'Story link', 'Discard this story?', 'Only photos and videos can be used in a story.',
  'Who can see your story?', 'Caption formatting', 'Video processing failed.',
  'Preparing video',
  'Recent calls', 'All calls', 'Missed calls', 'Call details', 'Clear call history', 'Delete these call entries and their service messages?', 'Delete the entire call history and its service messages?',
  'Create call link', 'Call link', 'Anyone with this link can join the call.', 'Open call', 'Join with camera on', 'Revoke the link and end the call for everyone?', 'Revoke call link', 'Get QR code', 'Missed call color', 'Incoming', 'Outgoing',
  'Calls are unavailable on this device.', 'Single view', 'Double view', 'Automatic', 'Reset panel sizes', 'Swap panels', 'Dock to the side', 'Float', 'Minimize', 'View',
  'Funciones complejas', 'Watch with its own connection',
  'The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives.',
  'Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.',
  'Iniciar chat secreto', 'Clave de cifrado y autodestrucción',
  'Rotar clave ahora (PFS)', 'Cerrar chat secreto', 'Desactivado',
  'Unmute microphone', 'Mute microphone', 'Stop camera', 'Start camera', 'Stop sharing screen', 'Share screen',
  'Disable reminder', 'Remind me', 'Lower hand', 'Raise hand', 'Conference call', 'Group call',
  'Search results', 'Recent', 'Favorites', 'Pack saved', 'Save pack', 'Verified', 'Bot', 'Scam', 'Fake',
  'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday',
  'Group', 'Channel', 'User', 'Biografia', 'Description', 'Linked discussion / channel',
  'Accept calls', 'Accept secret chats',
  'Accessibility', 'System default', 'Unirse / salir', 'Diseño del perfil',
  // deletionItems: its labels and questions reach t() through a variable.
  'Delete for me', 'Delete for everyone', 'Delete this message for everyone?', 'Delete this message for you?',
  // FORMAT_BUTTONS: the titles of the format bar reach t() through a variable.
  'Spoiler', 'Monospace', 'Quote', 'Collapsed quote', 'Clear formatting',
  // 4.0 phase 3n: SETTINGS_SECTIONS, the states of the notification history and MOBILE_FEATURES reach t() through
  // a variable; the native Settings ask for them by name.
  'This section opens in the Web design.',
  'Customization', 'Cuenta', 'App data', 'Received', 'Duplicate suppressed', 'Not shown', 'Shown in app',
  'Submitted to system', 'Delivery failed',
  'Original media in the viewer',
  'Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory.',
  'Native Liquid Glass',
  'Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.',
  'Encuestas y cuestionarios', 'Crear, votar y consultar resultados.', 'Listas de tareas',
  'Crear y editar listas compartidas; requiere Premium para crearlas.', 'Compartir contactos',
  'Elegir los datos de contacto que se enviarán.', 'Artículos', 'Crear y abrir publicaciones largas.',
  'Estrellas y regalos', 'Catálogo, regalos, reacciones de pago y enlaces oficiales de compra.',
  'Enlaces, menciones y etiquetas', 'Abrir enlaces de Telegram, perfiles y búsquedas de hashtags.',
  'Historias y publicaciones del perfil', 'Consultar y publicar historias sólo al abrir su sección.',
  'Traducción de chats', 'Traducir el historial del chat seleccionado con Telegram Premium.', 'Registro de llamadas',
  'Consultar el historial de llamadas al abrir su pestaña.', 'Calls and video',
  'Enable calls in Complex features. Microphone and camera start only when you call or answer.',
  'Activity in the chat list',
  'Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter.',
  'Contact list details', 'Shows profile photo, activity status and Premium emoji status in the contact list.',
  'Keep more loaded',
  'TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory.',
  'Prepare content at startup',
  'Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup.',
  // The headings of the stories list (stories.js storiesView picks them with a condition).
  'New', 'Seen',
  // News: the sections, what Telegram may answer instead of a feed and the labels news.js names with a variable.
  'Añadidos', 'Para ti', 'Noticias requiere Telegram Premium.', 'Noticias no está disponible en esta cuenta.',
  'Esta versión no admite Noticias de Telegram.', 'No hay publicaciones.', 'Patrocinado', 'Recomendado',
  'No se pudieron cargar las noticias.',
  // Calls: the states drawNativeCall and drawGroupCall name with a variable.
  'Calling…', 'Ringing…', 'Connecting…', 'Connected',
];

const S = {};
const t = (key, vars) => {
  let text = S[key] || key;
  // Keep existing translation keys and the actual Downloads folder name.
  if (key !== 'Saved to Downloads/TG-ASCII.' && /TG-ASCII|Tg-As/.test(key)) {
    text = text.replace(/TG-ASCII|Tg-As/g, 'TeleGraph');
  }
  if (vars) for (const [name, value] of Object.entries(vars)) text = text.replace('{' + name + '}', value);
  return text;
};

const state = {
  stage: 'loading', error: '', connection: 'connecting', accounts: [], settings: {}, version: '',
  chats: [], archived: null, archiveSummary: null, view: 'chats', open: null, reply: null, editing: null, search: '',
  qr: null, busy: false, selected: null, forwarding: null, results: null, attachments: [], uploading: 0, formats: {},
  folders: [], folder: null, global: null, contacts: null, profile: null, drafts: {},
  customEmoji: {}, locked: false, lock_enabled: false, selection: null, accountRevision: 0, me: null, keepUnlocked: false,
  list: 'chats', shared: null, appearance: {}, lock: {}, windows: [],
};

// -- plumbing -----------------------------------------------------------------
// Calls that create something are not repeated (a lost answer could mean done).
const NO_RETRY = new Set(['mini_app_open', 'mini_app_session', 'business_intro', 'profile_music_save', 'story_react', 'story_reply', 'story_share', 'story_hide', 'story_pin', 'story_delete', 'story_report', 'reply_to_notice', 'delete', 'delete_many', 'news_page', 'news_ad_event', 'native_dialog', 'download_open', 'download_cancel', 'download_retry', 'react', 'window_send', 'send_article', 'send_checklist', 'save_to_saved', 'share_contacts', 'bot_button', 'forum_create', 'forum_manage', 'contact_photo', 'suggest_birthday', 'forum_send', 'forum_forward', 'move_pin', 'scheduled_action', 'account.add', 'login.qr', 'restart', 'reset_settings', 'report_message', 'apply_chat_wallpaper', 'publish_story', 'voice_start', 'voice_stop', 'notify_reset', 'group_call_action', 'group_call_manage', 'send', 'send_files', 'send_voice', 'send_sticker', 'send_poll', 'poll_answer', 'poll_close', 'send_contact', 'forward', 'forward_many', 'create_group', 'create_community', 'member_admin', 'member_restrict', 'members_add', 'set_discussion', 'group_change', 'call_action', 'secret_start', 'secret_ttl', 'secret_rekey', 'secret_screenshot', 'secret_discard']);
NO_RETRY.add('scheduled_edit');
NO_RETRY.add('story_read');
// A lost response does not imply a failed mutation. Replay only the user's explicit retry.
for (const method of ['folder_pin', 'download_history_locate', 'download_pause', 'download_resume', 'download_dismiss',
  'delete_chat', 'clear_chat', 'delete_all', 'delete_contact', 'add_contact', 'join', 'leave_chat',
  'block', 'vote', 'mark_read_chat', 'mark_unread', 'outbox.retry', 'outbox.remove', 'outbox.edit', 'lock_remove',
  'download_start', 'download_delete', 'download_history_clear', 'download_history_delete', 'download_history_delete_range',
  'clear_cache', 'clear_background', 'window_open', 'window_close', 'draft', 'forum_draft']) NO_RETRY.add(method);
NO_RETRY.add('read');
NO_RETRY.add('call_history_delete');
NO_RETRY.add('call_link');
NO_RETRY.add('story_live');
NO_RETRY.add('publish_story');
NO_RETRY.add('folder_bulk');
NO_RETRY.add('typing');
for (const name of ['open', 'forum_open', 'close', 'group_call_action', 'call_action']) NO_RETRY.add(name);
for (const method of ['telegram_panel', 'mentions', 'tone_change', 'poll_votes', 'business_hours', 'business_location']) NO_RETRY.add(method);
for (const method of ['save_folder', 'delete_folder', 'reorder_folders', 'set_folder_tags', 'save_folder_link',
  'delete_folder_link', 'join_folder_link', 'answer_folder_updates']) NO_RETRY.add(method);
for (const method of ['scan_qr', 'scan_qr_photo', 'approve_login', 'qr_export']) NO_RETRY.add(method);
NO_RETRY.add('date_reminder');
NO_RETRY.add('note_reminder');
for (const method of ['saved_view', 'saved_tag', 'saved_tag_title', 'saved_order', 'saved_pin']) NO_RETRY.add(method);
// Do not replay a privacy or exception change when a response was lost.
for (const method of ['set_auto_download', 'reset_auto_download', 'set_auto_save', 'set_auto_save_exception',
  'remove_auto_save_exception', 'clear_auto_save_exceptions', 'set_privacy_rule', 'set_account_notifications',
  'remove_notify_exception', 'clear_notify_exceptions', 'set_birthday', 'set_profile_privacy', 'set_personal_channel',
  'set_style', 'set_my_photo', 'delete_my_photo', 'set_emoji_photo', 'save_chat_theme', 'apply_chat_theme']) NO_RETRY.add(method);
async function api(method, params = {}, signal) {
  const revision = state.accountRevision;
  const scoped = ['read', 'chats', 'archived', 'archived_unread'].includes(method);
  const owner = WINDOW_ACCOUNT ?? (scoped ? state.account ?? null : null);
  if (method === 'read' && !owner) throw new Error(t('Error'));
  let response;
  for (let attempt = 0; ; attempt++) {
    try {
      if (signal?.aborted || (attempt && state.accountRevision !== revision)) throw new Error(t('Reconnecting…'));
      response = await fetch('/api/' + method.replace(/\./g, '_'), {
        method: 'POST', headers: {'X-TG-Token': TOKEN, 'Content-Type': 'application/json',
          ...(owner === null ? {} : {'X-TG-Window-Account': owner})},
        body: JSON.stringify(params), signal,
      });
      break;
    } catch (error) {
      // The app's local server is being restored (back from the background): wait and retry.
      if (signal?.aborted || attempt >= 6 || NO_RETRY.has(method) || state.accountRevision !== revision) throw new Error(t('Reconnecting…'));
      await new Promise((resolve) => setTimeout(resolve, 400 * (attempt + 1)));
    }
  }
  if (!response.ok) throw new Error('HTTP ' + response.status);
  const data = await response.json();
  if (!data.ok) throw new Error(data.error || t('Error'));
  return data.result;
}

// None of these handlers cancels the gesture. Passive listeners let the browser
// scroll at once instead of waiting for the page's script on every touch.
const PASSIVE_EVENTS = new Set(['touchstart', 'touchmove', 'wheel', 'scroll']);
function h(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key.startsWith('on')) {
      const type = key.slice(2);
      node.addEventListener(type, value, PASSIVE_EVENTS.has(type) ? { passive: true } : undefined);
    }
    else if (key === 'html') node.innerHTML = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  if (tag === 'input' && attrs?.type === 'search') installSearchHistory(node);
  // A class for CSS instead of .setting:has(select), which iOS before 15.4 does not know.
  if (typeof attrs?.class === 'string' && /(^| )setting( |$)/.test(attrs.class) && node.querySelector('select')) node.classList.add('with-select');
  const role = attrs?.role;
  if ((role === 'button' || role === 'link') && attrs.onclick && tag !== 'button' && tag !== 'a') {
    if (attrs.tabindex == null) node.tabIndex = 0;
    node.addEventListener('keydown', (event) => {
      if (event.defaultPrevented || event.target !== node ||
          (event.key !== 'Enter' && (role !== 'button' || event.key !== ' '))) return;
      event.preventDefault();
      if (!event.repeat) node.click();
    });
  }
  return node;
}

// Pictures served by the app (avatars, previews, custom emoji) load a few at a
// time, the ones on screen (or about to be) first. The web view opens only six
// connections to the app and one is the event stream: without a limit, slow
// first downloads took them all and every tap waited behind them.
const IMAGE_SLOTS = 3;
const imageQueue = new Set();
const imagesToWatch = new Set();
const imageObservers = new Map();
const loadingImages = new Set();
let imageWatchFrame = 0;
function pumpImages() {
  if (!imageQueue.size || loadingImages.size > IMAGE_SLOTS) return;
  // A slow preview can still be downloading after its chat was closed. Let the
  // new screen use one extra slot, leaving a connection for taps besides SSE.
  const detached = loadingImages.size === IMAGE_SLOTS && [...loadingImages].some(img => !img.isConnected);
  const limit = detached ? IMAGE_SLOTS + 1 : IMAGE_SLOTS;
  if (loadingImages.size >= limit) return;
  const ready = [...imageQueue].reverse();  // the most recently shown first
  // Small visible covers must not queue behind a whole grid of sticker art.
  if (currentSheetPanel?.classList.contains('sticker-panel')) {
    const cover = ready.findIndex(img => img.classList.contains('pack-cover'));
    if (cover > 0) ready.unshift(...ready.splice(cover, 1));
  }
  for (const img of ready) {
    if (loadingImages.size >= limit) return;
    imageQueue.delete(img);
    const src = img.dataset.src;
    if (!src || !img.isConnected) continue;
    img.lazyObserver?.unobserve(img);
    delete img.dataset.src;
    loadingImages.add(img);
    let released = false;
    const release = () => {
      if (released) return;
      released = true; clearTimeout(timer); loadingImages.delete(img);
      img.removeEventListener('load', release); img.removeEventListener('error', release);
      pumpImages();
    };
    const timer = setTimeout(release, 15000);  // a stuck download frees its turn
    img.addEventListener('load', release); img.addEventListener('error', release);
    img.src = src;
  }
}
function imageObserver(root) {
  let observer = imageObservers.get(root);
  if (!observer) {
    observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) imageQueue.add(entry.target); else imageQueue.delete(entry.target);
      }
      pumpImages();
    }, { root, rootMargin: keepLoaded() ? '1800px 0px' : '900px 0px' });
    imageObservers.set(root, observer);
    for (const [key, pending] of imageObservers) if (key && !key.isConnected) {
      pending.disconnect(); imageObservers.delete(key);
    }
  }
  return observer;
}
function watchImagesNow() {
  imageWatchFrame = 0;
  for (const img of imagesToWatch) {
    imagesToWatch.delete(img);
    if (!img.dataset.src || !img.isConnected) continue;
    const root = img.closest('.scroll, .winbody') || null;
    if (img.lazyObserver && img.lazyRoot === root) continue;
    img.lazyObserver?.unobserve(img);
    img.lazyRoot = root; img.lazyObserver = imageObserver(root);
    img.lazyObserver.observe(img);
  }
}
function watchImage(img) {
  imagesToWatch.add(img);
  if (!imageWatchFrame) imageWatchFrame = requestAnimationFrame(watchImagesNow);
}
// Pictures still waiting inside redrawn content (rows reused in a new list).
function watchImages(scope) {
  if (!scope) return;
  for (const img of scope.querySelectorAll('img[data-src]')) watchImage(img);
}
// Complex features › Keep more loaded (off by default): work like an installed
// messaging app. Pictures stay in the web view, the core asks Telegram only
// for what is new, each chat reopens where it was left.
const keepLoaded = () => !!(state.settings?.advanced_features?.keep_loaded);
const avatarVersions = new Map(); // Only photos changed explicitly in this account.
const photoIds = new Map();      // chat -> its current photo id (from the list)
const chatPlaces = new Map();    // chat -> distance from the newest message when it was left
function rememberChatPlace() {
  const open = state.open, box = document.getElementById('scroll');
  if (!open || !box || open.thread || !keepLoaded()) return;
  const distance = box.scrollHeight - box.scrollTop - box.clientHeight;
  if (distance > 120) chatPlaces.set(state.account + ':' + open.peer, distance);
  else chatPlaces.delete(state.account + ':' + open.peer);
  while (chatPlaces.size > 50) chatPlaces.delete(chatPlaces.keys().next().value);
}

function lazySrc(img, src) {
  if (!('IntersectionObserver' in window)) { img.src = src; return img; }
  img.dataset.src = src;
  watchImage(img);
  return img;
}

const button = (label, action, extra = '') => h('button', { class: 'btn ' + extra, onclick: action }, label);
function symbolButton(symbol, label, action, disabled = false) {
  const node = h('button', { class: 'btn', 'aria-label': label, onclick: action, disabled }, symbol);
  return window.tgPresentation?.iconize(node, symbol) || node;
}
const backButton = () => symbolButton('<', t('Volver'), back);

// Line icons in the style of Telegram's own (sticker with a peeled corner, smiley, microphone).
const ICON_PATHS = {
  sticker: '<path d="M6 3h8.5L21 9.5V18a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z"/><path d="M14.5 3v3.5a3 3 0 0 0 3 3H21"/><path d="M8.5 14.5c1.6 1.8 4.4 1.8 6 0"/><circle cx="9" cy="10" r=".6" fill="currentColor"/><circle cx="14" cy="10" r=".6" fill="currentColor"/>',
  emoji: '<circle cx="12" cy="12" r="9"/><path d="M8.3 14.2c2 2.3 5.4 2.3 7.4 0"/><circle cx="9" cy="10" r=".7" fill="currentColor"/><circle cx="15" cy="10" r=".7" fill="currentColor"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/><path d="M12 18v3"/>',
  format: '<path d="M4 19 9.5 5h1L16 19"/><path d="M6.3 14h7.4"/><path d="M17.5 19v-6.5a2.2 2.2 0 0 1 4.4 0V19"/>',
};
const icon = (name) => h('span', { class: 'icon', 'aria-hidden': 'true', html: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + ICON_PATHS[name] + '</svg>' });
const iconButton = (name, label, action, extra = '') => h('button', { class: 'btn bare icon-button ' + extra, onclick: action, title: label, 'aria-label': label }, icon(name));
let toastTimer = null;
function toast(text, kind = '') {
  const node = document.getElementById('toast');
  node.textContent = text; node.className = kind; node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.hidden = true; }, 3200);
}
async function attempt(work, done) {
  try { const result = await work(); if (done) done(result); return result; }
  catch (error) { toast(error.message, 'error'); }
}

// The desktop's palettes (themes.py) and custom colours (appearance.app_palette).
const PALETTES = {
  dark: { bg: '#08100c', panel: '#0e1b13', text: '#8cf5a6', muted: '#80a98c', line: '#294d34', selected: '#284f35', strong: '#bdffcd' },
  light: { bg: '#f4f8f3', panel: '#ffffff', text: '#14532d', muted: '#4a6854', line: '#b2c9b7', selected: '#d4ebd9', strong: '#0b4521' },
};
function blend(a, b, weight) {
  return '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - weight) + parseInt(b.slice(i, i + 2), 16) * weight)
    .toString(16).padStart(2, '0')).join('');
}
const FONTS = { courier: '"Courier New", Courier, monospace', sans: 'system-ui, -apple-system, Roboto, "Segoe UI", sans-serif',
  serif: 'Georgia, "Times New Roman", serif', system: 'system-ui, sans-serif', sf: '-apple-system, BlinkMacSystemFont, system-ui, sans-serif',
  rounded: 'ui-rounded, -apple-system, system-ui, sans-serif', humanist: '"Trebuchet MS", Roboto, sans-serif',
  classic: 'Palatino, "Palatino Linotype", serif', book: 'Georgia, "Noto Serif", serif', mono: 'ui-monospace, Menlo, "Roboto Mono", monospace',
  // 3.2 · Apple system faces (San Francisco and New York), shown on Apple devices.
  sf_rounded: 'ui-rounded, "SF Pro Rounded", -apple-system, system-ui, sans-serif',
  sf_mono: 'ui-monospace, "SF Mono", Menlo, monospace', new_york: 'ui-serif, "New York", Georgia, serif',
  sf_compact: '"SF Compact", "SF Compact Text", -apple-system, system-ui, sans-serif',
  // 3.2 · Android system families (fonts.xml aliases): no download needed.
  condensed: '"sans-serif-condensed", "Roboto Condensed", "Arial Narrow", sans-serif',
  light: '"sans-serif-light", "Roboto Light", system-ui, sans-serif', medium: '"sans-serif-medium", "Roboto Medium", system-ui, sans-serif',
  noto_serif: '"Noto Serif", serif', typewriter: '"serif-monospace", "Cutive Mono", "Courier New", monospace',
  casual: 'casual, "Coming Soon", "Comic Sans MS", cursive', handwriting: '"Dancing Script", cursive',
  smallcaps: '"sans-serif-smallcaps", "Carrois Gothic SC", sans-serif' };
// Which typefaces each system offers in Appearance (all keys stay valid everywhere).
// SF Compact ships with Apple Watch only; elsewhere it exists if the user installed it.
// Measured once: a different width than the fallback means the family is present.
function fontInstalled(family) {
  try {
    const context = document.createElement('canvas').getContext('2d');
    const sample = 'mmmmmmmmmmlli WW 0123';
    return ['monospace', 'serif'].some(fallback => {
      context.font = '32px ' + fallback;
      const plain = context.measureText(sample).width;
      context.font = '32px "' + family + '", ' + fallback;
      return context.measureText(sample).width !== plain;
    });
  } catch (error) { return false; }
}
const COMPACT_INSTALLED = typeof document !== 'undefined' && (fontInstalled('SF Compact') || fontInstalled('SF Compact Text'));
const APPLE_FONTS = [['sf', 'SF Pro'], ['sf_rounded', 'SF Pro Rounded'], ['sf_mono', 'SF Mono'], ['new_york', 'New York'],
  ['sf_compact', 'SF Compact']];
// Shown at selection time, when the interface strings are loaded.
const appleFontLabel = ([value, text]) => value === 'sf_compact' && !COMPACT_INSTALLED
  ? [value, text + ' (' + t('Sistema') + ': SF Pro)'] : [value, text];
const ANDROID_FONTS = [['condensed', 'Roboto Condensed'], ['light', 'Roboto Light'], ['medium', 'Roboto Medium'], ['noto_serif', 'Noto Serif'],
  ['typewriter', 'Cutive Mono'], ['casual', 'Coming Soon'], ['handwriting', 'Dancing Script'], ['smallcaps', 'Carrois Gothic SC']];
const backgroundUrl = (name) => '/background?' + resourceAuth() + '&name=' + encodeURIComponent(name);
function backdropVeil() {
  const dim = Number((state.appearance || {}).dim ?? 55);
  const veil = 'color-mix(in srgb, var(--bg) ' + dim + '%, transparent)';
  return 'linear-gradient(' + veil + ', ' + veil + '), ';
}
function backdrop(name) {
  return name ? backdropVeil() + 'url("' + backgroundUrl(name) + '")' : '';
}
function validRamp(colors) {
  return Array.isArray(colors) && colors.length >= 2 && colors.length <= 4 &&
    colors.every(c => /^#[0-9a-f]{6}$/i.test(c));
}
function rampMoves(key, ui = state.appearance?.presentation) {
  return !!key && !!ui?.animate_color_stops !== (ui?.color_motion_exceptions || '').split(',').includes(key);
}
function rampMotionEdit(ui, changes) {
  const keys = new Set((ui?.color_motion_exceptions || '').split(',').filter(Boolean));
  for (const [key, active] of Object.entries(changes)) {
    if (active === !!ui?.animate_color_stops) keys.delete(key); else keys.add(key);
  }
  return [...keys].sort().join(',');
}
function rampPaint(colors, key, moving = rampMoves(key)) {
  if (!validRamp(colors)) return '';
  const angle = moving ? 'var(--tg-ramp-angle,135deg)' : '135deg';
  return 'linear-gradient(' + angle + ', ' + colors.join(', ') + ')';
}
function syncRampMotion() {
  const look = state.appearance || {};
  const animated = Object.keys(look.color_stops || {}).some(key => rampMoves(key)) ||
    ['accent','bubble_in','bubble_out'].some(key => state.settings?.[key+'_end_color'] && rampMoves('s:'+key+'_color'));
  document.documentElement.toggleAttribute('data-ramp-motion', !!(animated && !state.locked && !document.hidden &&
    !state.settings?.reduce_animations && window.CSS?.registerProperty));
}
document.addEventListener('visibilitychange', syncRampMotion);
function applyRamps(look) {
  syncRampMotion();
  const html = document.documentElement;
  for (const [prefix,fields] of [['p', ['title','secondary','panel','separator','badge','control','tab','missed_call',
      'incoming_text','outgoing_text','incoming_metadata','outgoing_metadata']],
      ['s',['text','background']],['e',['button_border','menu_border']]]) {
    for (const field of fields) {
      const key = prefix + ':' + field + '_color';
      const paint = rampPaint(look.color_stops?.[key], key);
      const name = 'ramp-' + field.replaceAll('_','-');
      html.toggleAttribute('data-' + name, !!paint);
      html.style.setProperty('--' + name, paint);
    }
  }
}

function applySettings() {
  updateConnectionIndicator();
  const scope = translationScope();
  if (state.renderedTranslationScope !== scope) {
    state.renderedTranslationScope = scope;
    for (const chat of [state.open, ...(state.windows || [])]) {
      if (!chat?.translate) continue;
      clearTimeout(chat.translateTimer);
      chat.translating = new Set();
      // Leave manual translations and the user's per-message original choices intact.
      queueMicrotask(() => {
        if (!translationViewActive(chat) || !chat.translate) return;
        if (state.open === chat) drawMessages(false); else drawWindowMessages(chat, false);
        translatePending(chat);
      });
    }
  }
  const settings = state.settings || {};
  const theme = settings.theme === 'system'
    ? (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark') : (settings.theme || 'dark');
  document.documentElement.dataset.theme = theme;
  const style = document.documentElement.style;
  const colors = { ...PALETTES[theme] };
  if (settings.text_color) colors.text = settings.text_color;
  if (settings.background_color) colors.bg = settings.background_color;
  if (settings.text_color || settings.background_color) {
    const fg = colors.text, bg = colors.bg;
    Object.assign(colors, { panel: blend(bg, fg, .05), selected: blend(bg, fg, .19), muted: blend(bg, fg, .70), line: blend(bg, fg, .30), strong: fg });
    for (const [name, value] of Object.entries(colors)) style.setProperty('--' + name, value);
  } else for (const name of Object.keys(colors)) style.removeProperty('--' + name);
  if (settings.accent_color) {
    style.setProperty('--accent', settings.accent_color);
    style.setProperty('--strong', settings.accent_color);
    style.setProperty('--selected', blend(colors.bg, settings.accent_color, .35));
  } else style.removeProperty('--accent');
  document.title = settings.app_display_name || 'TeleGraph';
  const gradients = settings.color_gradients?.[theme] || {};
  function applyGradient(name, prefix) {
    const paint = gradients[name];
    const valid = paint && [paint.start, paint.end, paint.ink].every(value => /^#[0-9a-f]{6}$/i.test(value));
    document.documentElement.toggleAttribute('data-' + name.replace('_', '-') + '-gradient', !!valid);
    if (!valid) return false;
    style.setProperty(prefix, rampPaint(validRamp(paint.colors) ? paint.colors : [paint.start, paint.end], 's:' + name + '_color'));
    style.setProperty(prefix + '-ink', paint.ink);
    return true;
  }
  if (!applyGradient('accent', '--accent-gradient')) {
    style.removeProperty('--accent-gradient');
    style.removeProperty('--accent-gradient-ink');
  }
  for (const direction of ['in', 'out']) {
    const color = settings['bubble_' + direction + '_color'];
    const prefix = '--bubble-' + direction;
    const gradient = applyGradient('bubble_' + direction, prefix);
    document.documentElement.toggleAttribute('data-bubble-' + direction, !!color || gradient);
    if (gradient) continue;
    if (!color) {
      style.removeProperty(prefix);
      style.removeProperty(prefix + '-ink');
      continue;
    }
    const rgb = color.slice(1).match(/../g).map(hex => parseInt(hex, 16) / 255)
      .map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    const luminance = .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2];
    style.setProperty(prefix, color);
    style.setProperty(prefix + '-ink', luminance > .179 ? '#000' : '#fff');
  }
  document.documentElement.toggleAttribute('data-round-tails', Number(settings.bubble_radius) >= 14);
  // 0 keeps each element's usual shape.
  for (const [key, name] of [['bubble_radius', '--bubble-radius'], ['button_radius', '--button-radius'], ['menu_radius', '--menu-radius']]) {
    if (Number(settings[key]) > 0) style.setProperty(name, Number(settings[key]) + 'px'); else style.removeProperty(name);
  }
  const look = state.appearance || {};
  if (FONTS[look.font]) style.setProperty('--font', FONTS[look.font]); else style.removeProperty('--font');
  // Text and control effects (Settings › Personalization).
  const fx = look.effects || {}, rootClasses = document.documentElement.classList;
  for (const key of ['text_bold', 'text_italic', 'text_strike', 'text_uppercase']) rootClasses.toggle('fx-' + key.slice(5), !!fx[key]);
  // Personalization › Disable all animations: transitions stop and animated emoji stay still.
  const still = !!settings.reduce_animations;
  if (rootClasses.contains('no-motion') !== still) {
    rootClasses.toggle('no-motion', still);
    if (still) {
      stopInterfaceAnimations();
      for (const node of document.querySelectorAll('.animated')) PLAYING.get(node)?.pause();
    }
  }
  const effect = (name, value) => { if (value) style.setProperty(name, value); else style.removeProperty(name); };
  effect('--fx-underline', fx.text_underline ? fx.text_underline + 'px' : '');
  effect('--fx-underline-color', fx.text_underline_color || '');
  effect('--fx-text-shadow', fx.text_shadow ? '0 0 ' + fx.text_shadow + 'px ' + (fx.text_shadow_color || 'var(--bg)') + ', 1px 1px ' + Math.ceil(fx.text_shadow / 2) + 'px ' + (fx.text_shadow_color || 'var(--bg)') : '');
  effect('--fx-text-border', fx.text_border ? fx.text_border / 2 + 'px ' + (fx.text_border_color || 'var(--bg)') : '');
  effect('--fx-button-border', fx.button_border ? fx.button_border + 'px solid ' + (fx.button_border_color || 'var(--line)') : '');
  effect('--fx-button-shadow', fx.button_shadow ? '0 0 ' + fx.button_shadow + 'px ' + (fx.button_shadow_color || 'var(--line)') : '');
  effect('--fx-menu-border', fx.menu_border ? fx.menu_border + 'px solid ' + (fx.menu_border_color || 'var(--line)') : '');
  effect('--fx-menu-shadow', fx.menu_shadow ? '0 0 ' + fx.menu_shadow + 'px ' + (fx.menu_shadow_color || 'var(--line)') : '');
  applyRamps(look);
  document.getElementById('app').style.backgroundImage = backdrop(look.background) ||
    rampPaint(look.color_stops?.['s:background_color'], 's:background_color');
  const scroll = document.getElementById('scroll');
  if (scroll && state.open) paintChatWallpaper(scroll, state.open.peer);
  for (const win of state.windows) {
    const body = win.node?.querySelector('.winbody');
    if (body) paintChatWallpaper(body, win.peer);
  }
  const size = Number(settings.font_size) || 10;
  document.documentElement.classList.toggle('large-type', size > 19);
  document.documentElement.style.setProperty('--size', Math.round(size * 1.25) + 'px');
  document.documentElement.dir = state.rtl ? 'rtl' : 'ltr';
  document.documentElement.lang = state.language || 'en';
  document.dispatchEvent(new Event('appearancechange'));
  window.tgPresentation?.apply();
  window.tgNews?.refreshColors();
  window.tgNativeGlass?.refresh();
  window.tgNativeDialogs?.sync();
}

async function loadStrings() {
  const language = state.language;
  const keys = [
    ...(window.tgPresentation?.labels || []), ...(window.tgNews?.labels || []),
    ...swipeOptions.map(([, label]) => label), 'Al deslizar un chat hacia la derecha', 'Al deslizar un chat hacia la izquierda',
    ...Object.values(CALL_STATUS), ...MOBILE_FEATURES.flatMap(([, label, note]) => [label, note]),
    ...[...PROFILE_SECTIONS, ...SETTINGS_SECTIONS, ...SHARED_KINDS].map(([, label]) => label),
    ...FORMAT_BUTTONS.map(([, , label]) => label),
  ];
  const labels = await api('strings', {keys, include_web: true});
  if (state.language === language) Object.assign(S, labels);
}

// -- events from the core ------------------------------------------------------
let source = null;
function listen() {
  source = new EventSource('/events?' + resourceAuth());
  source.onmessage = (event) => {
    let packet; try { packet = JSON.parse(event.data); } catch { return; }
    const account = WINDOW_ACCOUNT ?? state.account;
    if (account != null && packet.account !== account && !['stage', 'lock'].includes(packet.type)) return;
    const handler = EVENTS[packet.type];
    if (handler) handler(packet.data, packet.account);
  };
  source.onerror = () => { /* EventSource reconnects by itself; resync when it does. */ };
  source.onopen = () => { if (state.started) resync().catch(() => {}); };
}
// Back from the background: the event stream may have been closed meanwhile.
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'visible' || !state.started) return;
  if (!source || source.readyState === EventSource.CLOSED) { try { source && source.close(); } catch (error) {} listen(); }
  else resync().catch(() => setTimeout(() => resync().catch(() => {}), 3000));
});

let notificationRoute = null;
let checkingNotificationRoute = false;
async function openAndroidNotification() {
  if (!['Android', 'iOS'].includes(PLATFORM) || WINDOW_CHAT !== null || !state.started || document.hidden ||
      state.locked || !state.accounts?.length || checkingNotificationRoute || !['choose_account', 'ready'].includes(state.stage)) return;
  checkingNotificationRoute = true;
  try {
    const route = await api('take_notification_chat');
    if (route) notificationRoute = route;
    if (!notificationRoute || state.locked) return;
    const {account, peer, home_icon: homeIcon} = notificationRoute;
    if (homeIcon) notificationRoute = null;
    if (!state.accounts.some(item => item.key === account)) { notificationRoute = null; return; }
    if (state.stage === 'choose_account') {
      await api('choose_account', {key: account, ask: state.settings.ask_account_startup !== false});
      return;
    }
    if (state.account !== account) {
      if (!(await flushOpenDrafts())) return;
      await api('account.select', {key: account});
      await resync();
    }
    if (!homeIcon && !state.locked && state.stage === 'ready' && state.account === account) {
      notificationRoute = null;
      await openChat(peer);
    }
  } finally { checkingNotificationRoute = false; }
}

const downloads = createDownloadController();
const chatExporter = createChatExporter();

// A whole live list supersedes a pending snapshot. Individual changes need its
// unchanged rows too, so replay just those changes before installing the snapshot.
let pendingList = null, archiveRequest = 0;
function rememberRow(chat, move) {
  if (!pendingList) return;
  // Keep the latest version per peer, in order of last move.
  const moved = move || pendingList.get(chat.id)?.move;
  if (move) pendingList.delete(chat.id);
  pendingList.set(chat.id, {chat, move:moved});
}
function updateChatRow(list, chat, move) {
  const index = list.findIndex(item => item.id === chat.id);
  if (!move) {
    if (index >= 0) list[index] = chat;
    return index >= 0;
  }
  if (index >= 0) list.splice(index, 1);
  if (!chat.archived) {
    const pinned = list.filter(item => item.pinned).length;
    list.splice(chat.pinned ? Math.max(index, 0) : pinned, 0, chat);
  }
  return true;
}
async function readChatList() {
  const account = state.account, revision = state.accountRevision;
  const pending = pendingList = new Map();
  if (WINDOW_CHAT === null) {
    // The local service does not replay the archive event on subscription.
    const previous = state.archiveSummary, request = ++archiveRequest;
    api('archived_unread').then(summary => {
      if (account === state.account && revision === state.accountRevision && !state.locked &&
          request === archiveRequest && state.archiveSummary === previous) EVENTS.archived_unread(summary);
    }, () => {});
  }
  try {
    const chats = await api('chats');
    if (pendingList !== pending || account !== state.account || revision !== state.accountRevision || state.locked) return;
    for (const {chat, move} of pending.values()) updateChatRow(chats, chat, move);
    state.chats = chats;
    drawChatList();
  } finally { if (pendingList === pending) pendingList = null; }
}

// The event stream can outrun the cached open response, including on resume.
// Only retain deltas for the main pane request currently in flight.
function pendingPage(peer) {
  const pending = state.openingChat;
  if (pending?.peer === peer && pending.account === state.account && pending.revision === state.accountRevision)
    return pending;
}
function mergePage(data, pending) {
  if (pending.outbox) data.outbox = pending.outbox;
  if (pending.header) Object.assign(data, pending.header);
  // A refresh already displayed the live page. Do not edit its array in place.
  if (pending.history && pending.refresh) return;
  if (pending.history) Object.assign(data, pending.history);
  if (pending.changes.size) {
    const rows = new Map(data.messages.map(message => [message.id, message]));
    for (const [id, change] of pending.changes) {
      if (!change) rows.delete(id);
      else if (change.add || rows.has(id)) rows.set(id, change.message);
    }
    data.messages = [...rows.values()];
  }
  if (pending.read != null) data.messages = data.messages.map(item =>
    item.out && item.id <= pending.read ? {...item, read:true} : item);
}
const EVENTS = {
  news_settings(data) { window.tgNews?.settingsChanged(data); },
  // 4.0: «Ajustes» chosen in a native design shows these Settings, with the way back in the bar.
  designs(payload) { designVisit(payload); },
  downloads(payload) { downloads.update(payload); },
  chat_export(payload) { chatExporter.update(payload); },
  companion_export_request(payload) { chatExporter.companion(payload); },
  notification_route() { openAndroidNotification().catch(() => {}); },
  // A draft changed on another device (or was sent from there).
  ringtones({account}) {
    if (state.account === account && currentSheetPanel?.classList.contains('tone-library')) toneLibrary();
  },
  draft({ account, peer, thread_root, record }) {
    if (state.locked || typeof record?.text !== 'string' ||
        (thread_root != null && (!Number.isSafeInteger(thread_root) || thread_root <= 0))) return;
    const composer = thread_root == null ? peer : peer + '/' + thread_root;
    if (account !== state.account || draftWrites.has(draftKey(composer)) || failedDraftWrites.has(draftKey(composer))) return;
    if (thread_root != null) {
      if (!Number.isSafeInteger(peer) || !peer) return;
      if (['custom', 'formats', 'files'].some(key => key in record && !Array.isArray(record[key]))) return;
      record = {...emptyDraft(), ...record};
    }
    state.drafts[composer] = record;
    if (thread_root != null) {
      const preview = forumDraftPreview(record);
      for (const page of pendingForumPages) {
        if (page.account === account && page.peer === peer) page.changes.set(thread_root, preview);
      }
      if (state.open?.peer === peer && state.open.forumList) {
        const row = state.open.forumList.topics.find(topic=>topic.id===thread_root);
        const label = document.getElementById('topic-draft-'+thread_root);
        if (row) Object.assign(row, preview);
        if (row && label) {
          label.hidden=!row.has_draft;
          label.textContent=t('Draft')+(row.draft ? ' · '+row.draft : '');
        }
      }
      if (state.open && composerPeer() === composer && !state.editing && !state.open.sending)
        restoreComposer(document.getElementById('field'), record);
      return;
    }
    for (const win of state.windows) if (win.peer === peer && !win.sending) restoreWindowDraft(win, record);
    if (state.open?.peer === peer && !state.open.thread && !state.editing && !state.open.sending) {
      restoreComposer(document.getElementById('field'), record);
    }
    queueChatList();
  },
  stage(data) {
    if (state.stage !== data.stage) state.accountRevision++;
    const wasReady = state.stage === 'ready' && state.account === data.account && !unavailableWindow();
    adopt(data);
    if (unavailableWindow()) { render(); return; }
    if (state.stage === 'ready' && !state.locked && !wasReady) {
      state.view = 'chats'; state.open = null;
      const account = state.account, revision = state.accountRevision;
      readChatList().then(() => {
        if (state.account !== account || revision !== state.accountRevision || state.locked) return;
        if (WINDOW_CHAT === null) restoreWindows();
      }, () => {});
      if (WINDOW_CHAT === null) refreshCallState(); else openChat(WINDOW_CHAT, true);
    }
    if (!(wasReady && state.stage === 'ready')) render();
    openAndroidNotification().catch(() => {});
  },
  connection(value) { state.connection = value; updateStatus(); drawHeaderStatus(); if (value === 'online') savedChanged(); },
  saved_changed() { savedChanged(); },
  accounts(list) {
    state.accounts = list;
    syncPublicPostSearch();
    if (state.view === 'settings') render();
    else if (document.getElementById('chat-list-title')) queueChatList();
  },
  settings(values) { state.settings = values; applySettings(); },
  appearance(values) { state.appearance = values; applySettings(); if (state.view === 'settings') render(); },
  native_call(snapshot) { receiveCall(snapshot); },
  group_call(snapshot) { receiveGroupCall(snapshot); },
  chats(list) {
    pendingList = null;
    state.chats = list;
    window.tgPresentation?.updateTabCounter();
    for (const win of state.windows) {
      const forum = list.find(chat => chat.id === win.peer && chat.forum);
      if (forum) showFloatingForum(win, forum);
    }
    if (state.open && (!state.open.thread || state.open.topic)) {
      const current = list.find(item => item.id === state.open.peer);
      if (current) {
        if (!state.open.thread) Object.assign(state.open.chat, current);
        syncAuthor(current);
        updateReactionButton();
      }
    }
    if (state.view === 'archived') fetchArchived().catch(() => {});
    queueChatList();
    // Folder membership changes rarely: ask for it at most every few seconds.
    if (state.folders.length && Date.now() - (state.foldersAt || 0) > 4000) {
      state.foldersAt = Date.now();
      fetchFolders(false).catch(() => {});
    }
  },
  folders(list) {
    if (state.locked || !Array.isArray(list)) return;
    state.folders = list;
    drawFolderTabs();
    queueChatList();
  },
  // 5.1.1 (2): how many archived chats have news, for the «Archivados» row over the list.
  archived_unread(summary) { state.archiveSummary = summary; queueChatList(); },
  // A chat changed without moving (read receipts, pending messages).
  chat_patch(chat) {
    if (chat.forum) showFloatingForum(state.windows.find(win => win.peer === chat.id), chat);
    syncAuthor(chat);
    rememberRow(chat, false);
    if (!updateChatRow(state.chats, chat, false)) return;
    if (state.open && !state.open.thread && state.open.peer === chat.id) Object.assign(state.open.chat, chat);
    updateReactionButton();
    queueChatList();
  },
  chat(chat) {
    syncAuthor(chat);
    if (chat.forum) showFloatingForum(state.windows.find(win => win.peer === chat.id), chat);
    rememberRow(chat, true);
    updateChatRow(state.chats, chat, true);
    if (state.open && !state.open.thread && state.open.peer === chat.id) Object.assign(state.open.chat, chat);
    updateReactionButton();
    queueChatList();
  },
  forum_topics({peer, topic_id}) { return refreshOpenForum(peer, topic_id); },
  peer_palettes({styles}) {
    state.peerPalettes = new Map((styles || []).map(style => [style.color, style]));
    window.tgNews?.refreshColors();
    queueChatList();
  },
  emoji_status({peer, status, until}) {
    for (const list of [state.chats, state.archived, state.contacts, state.global?.chats]) {
      if (!Array.isArray(list)) continue;
      const matching = list.find(item => item.id === peer);
      if (matching) Object.assign(matching, {emoji_status: status, emoji_status_until: until});
    }
    if (state.open?.peer === peer && !state.open.thread) {
      state.open.chat.emoji_status = status;
      const title = document.querySelector('.bar .title.with-avatar .names > .name');
      if (title) {
        title.querySelector('.emoji-status')?.remove();
        if (status) title.append(emojiStatusBadge(status));
      }
    }
    for (const win of state.windows) if (win.peer === peer) {
      win.emojiStatus = status;
      const name = win.node?.querySelector('.winbar .name');
      name?.replaceWith(nameWithStatus(win.name, status));
    }
    if (state.profile?.id === peer) {
      state.profile.emoji_status = status;
      if (state.view === 'profile') render();
    }
    if (state.view === 'contacts') drawContacts();
    else queueChatList();
  },
  message({ peer, message }) {
    if (message) pendingPage(peer)?.changes.set(message.id, {message, add:true});
    for (const win of state.windows) if (win.peer === peer && !win.forumChat && message && !win.messages.some((item) => item.id === message.id)) {
      win.pendingPage?.changes.set(message.id, {message, add:true});
      win.messages.push(message); drawWindowMessages(win, true);
    }
    const open = state.open;
    if (open && open.peer === peer && message && (!open.thread || (open.topic ? message.topic_id === open.topic.id : message.thread_root === open.thread.root)) && !open.messages.some((item) => item.id === message.id)) {
      // Reading an old stretch: the newest messages come with «newer» or the down button. Something
      // sent from here goes back to them, as in Telegram.
      if (open.detached && !open.thread) { if (message.out) showLatest(open); else updateDownButton(); return; }
      open.messages.push(message);
      appendMessage(message);
    }
  },
  header({ peer, status, can_join, can_send }) {
    const pending = pendingPage(peer);
    if (pending) pending.header = {status, can_send, can_join};
    if (typeof can_send === 'boolean') for (const win of state.windows) {
      if (win.peer !== peer) continue;
      if (win.pendingPage) win.pendingPage.canSend = can_send;
      if (!win.opened || win.canSend === can_send) continue;
      win.canSend = can_send;
      if (win.docked && WIDE()) render(); else drawWindow(win);
    }
    if (state.open && state.open.peer === peer) {
      state.open.status = status; drawHeaderStatus();
      // 5.0.1: a group or channel the account is not in offers «Join» in place of the composer.
      if (typeof can_join === 'boolean' && !state.open.thread) { state.open.canJoin = can_join; drawJoinBar(); }
      if (typeof can_send === 'boolean') state.open.canSend = can_send;
      syncAuthor(state.open.chat);
    }
  },
  typing({ peer, status }) {
    // "Activity in the chat list": ··· while someone is typing.
    state.listTyping = state.listTyping || {};
    if (status) state.listTyping[peer] = Date.now() + 6000; else delete state.listTyping[peer];
    const row = chatRows.rows.get(peer);
    if (feature('chat_list_activity') && row?.isConnected) {
      row.updateActivity(Date.now(), true);
      const until = state.listTyping[peer];
      if (until && (!chatRows.expiry || until < chatRows.expiry)) setChatListExpiry(until);
    }
    const open = state.open;
    if (!open || open.peer !== peer) return;
    open.typing = status;
    clearTimeout(open.typingTimer);
    if (status) open.typingTimer = setTimeout(() => {
      if (state.open === open) { open.typing = ''; drawHeaderStatus(); }
    }, 6000);
    drawHeaderStatus();
  },
  chat_translation({account, peer, thread_root, ...translation}) {
    if (account !== state.account) return;
    const open = state.open;
    if (open?.peer === peer && (open.thread?.root ?? null) === thread_root) {
      applyChatTranslation(open, translation);
      drawMessages(false);
    }
    if (thread_root === null) {
      for (const win of state.windows) if (win.peer === peer) {
        applyChatTranslation(win, translation);
        drawWindowMessages(win, false);
      }
    }
  },
  history(update, account) {
    const {peer, messages, translate, translated} = update;
    const pending = pendingPage(peer);
    if (pending && pending.account === account) {
      pending.history = update;
      pending.historyFailed = '';
      pending.changes.clear();
      pending.read = null;
    }
    const open = state.open;
    if (open && open.peer === peer && !open.thread) receiveOpenHistory(open, update);
    for (const win of state.windows) if (win.peer === peer && !win.forumChat) {
      if (win.translate) {
        const previous = new Map(win.messages.map(message => [message.id, translationText(message)]));
        for (const message of messages) {
          if (previous.get(message.id) !== translationText(message)) delete win.translated[message.id];
        }
      }
      applyChatTranslation(win, {translate, translated});
      if (win.pendingPage) win.pendingPage.history = true;
      win.messages = messages.slice();
      win.historyLoaded = true;
      drawWindowMessages(win, false);
    }
  },
  history_error({ peer, error }) {
    const pending = pendingPage(peer);
    if (pending && !pending.history) pending.historyFailed = error || t('Error');
    const open = state.open;
    if (!open || open.peer !== peer || open.thread || open.historyLoaded) return;
    open.historyFailed = error || t('Error');
    drawMessages(false);
  },
  edit({ peer, message }) {
    const changes = pendingPage(peer)?.changes;
    if (message && changes) changes.set(message.id, {message, add:changes.get(message.id)?.add});
    for (const win of state.windows) if (win.peer === peer && message) {
      const edits = win.pendingPage?.changes;
      if (edits) edits.set(message.id, {message, add:edits.get(message.id)?.add});
      const at = win.messages.findIndex((item) => item.id === message.id);
      if (at >= 0) {
        if (win.translate && translationText(win.messages[at]) !== translationText(message)) delete win.translated[message.id];
        win.messages[at] = message;
        drawWindowMessages(win, false);
      }
    }
    const open = state.open;
    if (!open || open.peer !== peer || !message) return;
    const index = open.messages.findIndex((item) => item.id === message.id);
    if (index >= 0) {
      const before = open.messages[index];
      open.messages[index] = message;
      if (open.translate && translationText(before) !== translationText(message)) {
        delete open.translated[message.id];
        translatePending();
      }
      replaceMessage(message);
    }
  },
  delete({ peer, ids }) {
    const changes = pendingPage(peer)?.changes;
    if (changes) for (const id of ids) changes.set(id, null);
    for (const win of state.windows) if (win.peer === peer) {
      if (win.pendingPage) for (const id of ids) win.pendingPage.changes.set(id, null);
      const gone = new Set(ids); win.messages = win.messages.filter((item) => !gone.has(item.id)); drawWindowMessages(win, false);
    }
    const open = state.open;
    if (!open || open.peer !== peer) return;
    const gone = new Set(ids);
    const before = open.messages.length;
    open.messages = open.messages.filter((item) => !gone.has(item.id));
    if (open.messages.length !== before) drawMessages(false);  // Also drops empty day separators.
  },
  read({ peer, max_id }) {
    const pending = pendingPage(peer);
    if (pending) pending.read = Math.max(pending.read ?? max_id, max_id);
    for (const win of state.windows) if (win.peer === peer) {
      if (win.pendingPage) win.pendingPage.read = Math.max(win.pendingPage.read ?? max_id, max_id);
      let changed = false;
      for (let i = 0; i < win.messages.length; ++i) {
        const item = win.messages[i];
        if (item.out && !item.read && item.id <= max_id) {
          win.messages[i] = {...item, read:true}; changed = true;
        }
      }
      if (changed) drawWindowMessages(win, false);
    }
    const open = state.open;
    if (!open || open.peer !== peer) return;
    // New objects (the drawn nodes are keyed by what each message holds), one redraw for a group.
    const changed = [];
    open.messages = open.messages.map((message) => {
      if (!message.out || message.id > max_id || message.read) return message;
      const read = {...message, read: true};
      changed.push(read);
      return read;
    });
    if (!changed.length) return;
    if (open.chat?.kind === 'group') drawMessages(false);
    else for (const message of changed) replaceMessage(message);
  },
  outbox(data) {
    const pending = pendingPage(data.peer);
    if (pending && data.account === state.account) pending.outbox = data;
    if (state.open?.peer === data.peer && state.account === data.account) {
      state.open.outbox = data.items.filter(item => item.thread_root === (state.open.thread?.root ?? null));
      drawOutbox();
    }
  },
  qr(data) { state.qr = data; if (state.stage === 'qr') render(); },
  lock(value) {
    if (value === state.locked) return;
    if (value) document.getElementById('message-notice')?.remove();
    state.accountRevision++;
    if (value) {
      notificationRoute = null;
      pendingList = state.openingChat = state.pendingPane = null;
    }
    if (value) document.querySelector('.media-viewer[open]')?.close();
    state.locked = value;
    if (value) miniViewer?.close();
    if (value) downloads.reset();
    drawNativeCall();
    drawGroupCall();
    if (value) { flushOpenDrafts(); state.bioTried = false; render(); }
    else resync().then(openAndroidNotification).catch(() => {});
  },
  notice_revoked(tokens) {
    const current = document.getElementById('message-notice');
    if (!current) return;
    if (tokens.includes(current.nextNotice?.reply)) current.nextNotice = null;
    if (tokens.includes(current.replyToken)) current.dismiss();
  },
  message_notice(data) {
    if (WINDOW_CHAT !== null || document.hidden || state.locked) return;
    const previous = document.getElementById('message-notice');
    if (previous?.dataset.editing) {
      previous.nextNotice = data;
      return;
    }
    previous?.remove();
    const notice = h('div', {id:'message-notice', 'aria-live':'polite'});
    const dismiss = () => {
      if (!notice.isConnected) return;
      notice.remove();
      if (notice.nextNotice) EVENTS.message_notice(notice.nextNotice);
    };
    notice.replyToken = data.reply;
    notice.dismiss = dismiss;
    const open = h('button', {class:'notice-open', type:'button', onclick: () => attempt(async () => {
      notice.remove();
      if (state.locked) return;
      if (state.account !== data.account) {
        if (!(await flushOpenDrafts())) return;
        await api('account.select', {key:data.account});
        await resync();
      }
      if (!state.locked && state.account === data.account) await openChat(data.peer);
    })}, data.sender && data.account === state.account ? avatar(data.sender,data.title) : null,
      h('span', {}, h('strong', {}, data.title), data.conversation ? h('small', {}, data.conversation) : null, h('span', {}, data.body)));
    notice.append(open);
    const timer = setTimeout(dismiss, 5500);
    if (data.reply) notice.append(button(t('Reply'), () => {
      clearTimeout(timer);
      notice.dataset.editing = 'true';
      const input = h('textarea', {'aria-label':t('Reply'), rows:2, maxlength:4096});
      const status = h('small', {role:'status'});
      const cancel = button(t('Cancelar'), dismiss);
      const send = button(t('Enviar >'), async () => {
        if (send.disabled || !input.value.trim() || !notice.isConnected || state.locked) return;
        send.disabled = true; cancel.disabled = true; input.readOnly = true;
        let result;
        try { result = await api('reply_to_notice', {token:data.reply, text:input.value}); }
        catch (_) { result = 'offline'; }
        if (!notice.isConnected) return;
        if (result === 'sent') { dismiss(); return; }
        status.textContent = t(result === 'offline' ? 'Sin conexion' : 'No disponible');
        cancel.disabled = false;
        // A timeout may follow acceptance. Retry only the exact same text and token.
        send.disabled = result !== 'offline';
      }, 'primary');
      notice.replaceChildren(h('strong', {}, data.title), input, status, h('div', {class:'actions'}, cancel, send));
      input.focus();
    }));
    document.body.append(notice);
  },
  toast(data) { toast(data.text, data.kind); },
  status(data) { if (data.text) toast(data.text); },
};

function adopt(snapshot) {
  const downloadContextChanged = state.account !== snapshot.account || snapshot.locked;
  if (snapshot.locked || state.account !== snapshot.account) document.getElementById('message-notice')?.remove();
  if (snapshot.locked || state.account !== snapshot.account || snapshot.stage !== 'ready')
    document.querySelector('.media-viewer[open]')?.close();
  if (snapshot.locked && !state.locked) state.accountRevision++;
  if (!snapshot.locked && state.account !== snapshot.account) {
    state.accountRevision++;
    state.contacts = state.contactSelection = state.forwarding = null;
    state.visibleContacts = [];
    state.folders = []; state.folder = null; state.unreadOnly = false; state.foldersLoaded = false; state.foldersAt = 0;
    state.settingsQuery = ''; state.listTyping = {}; state.list = 'chats'; state.me = null;
    state.premiumInfo = null; state.shared = null; state.visibleChats = [];
    state.peerPalettes = null; tagCache = null;
    photoIds.clear(); avatarVersions.clear(); chatPlaces.clear(); chatRows.rows.clear(); setChatListExpiry(0);
    pendingList = state.openingChat = state.pendingPane = null;
    state.archiveSummary = archiveRowNode = null;
    state.chats = []; state.archived = state.global = state.results = null;
    state.search = ''; state.selection = state.chatSelection = null;
    state.account = snapshot.account;
    for (const win of state.windows) win.node?.remove();
    state.windows = [];
    state.windowsRestored = false;
    windowLayer.querySelectorAll('.closing-window').forEach(node => node.remove());
    closeSheet(true);
    state.open = state.reply = state.editing = null;
    state.profile = null;
    state.profileTabs = {};
    receiveCall(null);
    state.attachments = [];
    state.drafts = {}; state.formats = {}; state.customEmoji = {};
    state.view = 'chats';
  }
  if (state.language !== snapshot.language) state.languages = null;
  Object.assign(state, {
    stage: snapshot.stage, error: snapshot.error, connection: snapshot.connection,
    accounts: snapshot.accounts, settings: snapshot.settings, version: snapshot.version,
    language: snapshot.language, rtl: snapshot.rtl, locked: snapshot.locked, lock_enabled: snapshot.lock_enabled,
    appearance: snapshot.appearance || {}, lock: snapshot.lock || {},
  });
  syncPublicPostSearch();
  if (downloadContextChanged) downloads.reset();
  if (snapshot.downloads) downloads.update(snapshot.downloads);
  applySettings();
}

let resyncing = null, resyncRevision = null, resyncAgain = false;
function resync() {
  if (resyncing) {
    if (resyncRevision !== state.accountRevision) resyncAgain = true;
    return resyncing;
  }
  resyncRevision = state.accountRevision;
  resyncing = syncState().finally(() => {
    resyncing = null;
    if (resyncAgain) {resyncAgain = false; return resync();}
  });
  return resyncing;
}
async function syncState() {
  const revision = state.accountRevision;
  const snapshot = await api('state');
  if (revision !== state.accountRevision) return;
  const languageChanged = snapshot.language !== state.language;
  adopt(snapshot);
  const adopted = state.accountRevision;
  // Drop the previous account's DOM even if the next RPC stalls or fails.
  if (state.locked || revision !== adopted || state.stage !== 'ready') render();
  if (languageChanged) await loadStrings();
  if (adopted !== state.accountRevision) return;
  if (state.stage === 'ready' && !state.locked && !unavailableWindow()) {
    const account = state.account;
    await readChatList();
    if (state.account !== account || adopted !== state.accountRevision || state.locked) return;
    if (WINDOW_CHAT === null) {
      if (state.windowsRestored) {
        await Promise.all(state.windows.map(async (win) => {
          if (failedDraftWrites.has(draftKey(win.peer))) await saveWindowDraft(win);
          if (state.account === account && adopted === state.accountRevision && !state.locked && state.windows.includes(win)) {
            await refreshFloatingWindow(win, false);
          }
        }));
        if (state.account !== account || adopted !== state.accountRevision || state.locked) return;
      } else restoreWindows();
    }
    refreshCallState();
    if (state.open && !state.editing && !state.open.sending) {
      const open = state.open;
      if (open.topic) await openForumTopic(open.chat, open.topic, false);
      else if (open.forumList) await openForumList(open.chat, false, open.forumList.query);
      else if (open.thread) await loadComments(open.thread.source, open.thread.post, open.thread.channel, false, open.thread.sourcePreview);
      else await refreshOpenChat(open);
    } else if (WINDOW_CHAT !== null && !state.open) {
      await openChat(WINDOW_CHAT, true);
    }
  }
  if (adopted === state.accountRevision) render();
}

// -- navigation (history: Android back gesture / button) -----------------------
// Only the destination survives a trip through a single-pane tab. In particular,
// a hidden pane never owns a reader, reaction watcher, editor or typing timer.
let parkedChat = null, closingPane = null;
const sectionView = () => LISTS.includes(state.view) || state.view === 'devices';
const showsChat = () => state.view === 'chat' || (sectionView() && WIDE() && !listCoversAll());
function startPaneRequest() {
  parkedChat = null;
  return state.openRequest = (state.openRequest || 0) + 1;
}
function closeMainPane(account) {
  const close = api('close', {account}).catch(error => {
    if (account === state.account && !state.locked) toast(error.message, 'error');
  }).finally(() => { if (closingPane === close) closingPane = null; });
  closingPane = close;
}
function syncSplitChat() {
  if (WINDOW_CHAT !== null) return;
  const account = state.account, revision = state.accountRevision;
  if (!account || state.locked || state.stage !== 'ready' || parkedChat &&
      (parkedChat.account !== account || parkedChat.revision !== revision)) {
    parkedChat = null;
    return;
  }
  if (!sectionView()) return;
  if (!showsChat()) {
    const open = state.open;
    if (!open && !parkedChat?.restoring && !(state.pendingPane && state.pendingPane !== state.view)) return;
    if (open) {
      rememberChatPlace();
      saveDraft();
      parkedChat = {account, revision, peer:open.peer, preview:!!(open.thread?.sourcePreview ?? open.preview), topic:open.topic?.id,
        forum:!!open.forumList, source:open.thread?.source, post:open.thread?.post};
    }
    if (parkedChat) parkedChat.restoring = false;
    state.openRequest = (state.openRequest || 0) + 1;
    state.open = state.reply = state.editing = state.selection = state.openingChat = state.pendingPane = null;
    state.attachments = [];
    closeMainPane(account);
    return;
  }
  if (!parkedChat || state.open || parkedChat.restoring) return;
  const target = parkedChat;
  target.restoring = true;
  const request = state.openRequest;
  Promise.resolve(closingPane).then(async () => {
    if (request !== state.openRequest || target !== parkedChat || !showsChat() || !sectionView() ||
        state.open || state.account !== account || state.accountRevision !== revision || state.locked) return;
    const chat = id => state.chats.find(item => item.id === id) || {id, name:String(id)};
    let task;
    if (target.topic) task = openForumTopic(chat(target.peer), {id:target.topic}, false, true);
    else if (target.forum) task = openForumList(chat(target.peer), false, '', true);
    else if (target.post) task = loadComments(target.source, target.post, chat(target.source), false, target.preview);
    else task = openChat(target.peer, false, null, target.preview);
    // Keep the destination cancellable during the request, including rapid tab changes.
    parkedChat = target;
    try { await task; }
    finally { if (parkedChat === target && request + 1 === state.openRequest) parkedChat = null; }
  });
}

function splitSectionSettings(look) {
  const selected = look.presentation?.split_sections || '';
  const choices = [['chats','Chats'],['contacts','Contactos'],['news','Noticias'],['calls','Calls'],
    ['settings','Ajustes'],['stories','Stories']];
  const included = new Set(selected ? selected.split(',') : choices.map(([key]) => key));
  const save = values => saveLook({presentation_changes:{split_sections:values.join(',')}});
  const label = t('Double view by section');
  return h('div', {class:'split-sections'},
    h('label', {class:'setting'}, h('span',{},label),
      h('select', {'aria-label':label, onchange:e=>save(e.target.value === 'all' ? [] : [...included])},
        h('option',{value:'all',selected:!selected},t('All sections')),
        h('option',{value:'choose',selected:!!selected},t('Choose sections')))),
    selected ? h('div', {class:'muted small'}, t('Chats always uses double view when it is on.')) : null,
    selected ? choices.map(([key,name]) => {
      if ((key==='calls' && !feature('call_history')) || (key==='stories' && !feature('stories'))) return null;
      const row = switchSetting(t(name), key==='chats' || included.has(key), () => {
        if (key === 'chats') return;
        const next = new Set(included);
        if (next.has(key)) next.delete(key); else next.add(key);
        save([...next]);
      });
      if (key==='chats') row.querySelector('button').disabled = true;
      return row;
    }) : null);
}

function go(view, extra = {}) {
  Object.assign(state, extra, { view });
  history.pushState({ view }, '');
  render();
}
let synchronizingHistory = false;
window.addEventListener('popstate', () => {
  if (synchronizingHistory) synchronizingHistory = false;
  else back(false);
});
// Native back button (Android): true when the interface went back a step.
window.tgBack = () => {
  if (window.tgNativeDialogs?.cancel()) return true;
  const sheetOpen = !document.getElementById('sheet-layer').hidden;
  if (sheetOpen) { closeSheet(); return true; }
  const shown = document.querySelector('.media-viewer[open]');
  if (shown) {
    if (shown.classList.contains('immersive')) { toggleMediaFullscreen(shown, shown._fsBtn); return true; }
    shown.close();
    return true;
  }
  if (state.stage === 'qr') { api('login.qr_cancel').catch(() => {}); state.stage = 'phone'; render('back'); return true; }
  if (state.stage !== 'ready' || state.view === 'chats') return false;
  back();
  return true;
};
async function back(pop = true) {
  if (window.tgNativeDialogs?.cancel()) return;
  if (pop && synchronizingHistory) return;
  if (!document.getElementById('sheet-layer').hidden) { closeSheet(); return; }
  if (WINDOW_CHAT !== null && state.view === 'chat' && !state.open?.thread) return;  // the system closes this window
  if (state.view === 'chat' && state.open?.thread) {
    if (pop && history.state?.discussion) { history.back(); return; }
    const open = state.open;
    saveDraft().then(saved => {
      if (!saved || state.open !== open) return;
      if (open.topic) openForumList(open.chat, false);
      else openChat(open.thread.source, false, open.thread.channel, open.thread.sourcePreview);
    });
    return;
  }
  if (state.view === 'chat') {
    const open = state.open;
    rememberChatPlace();
    if (!(await saveDraft()) || state.open !== open || state.view !== 'chat') return;
    state.openRequest = (state.openRequest || 0) + 1;
    parkedChat = null;
    closeMainPane(state.account);
    state.open = null; state.reply = state.editing = null; state.attachments = []; state.selection = null;
  }
  const list = LISTS.includes(state.list) ? state.list : 'chats';
  const from = state.view;
  if (from === 'forward') state.forwarding = null;
  state.view = from === 'forward' ? (state.open ? 'chat' : list)
    : from === 'shared' ? 'profile'
    : from === 'devices' ? 'settings'
    : from === 'profile' ? (state.open ? 'chat' : list)
    : from === 'chat' ? list : 'chats';
  if (LISTS.includes(state.view)) state.list = state.view;
  state.results = null;
  if (pop && history.state && history.length > 1) {
    // The view and its draft have already been handled above.
    synchronizingHistory = true;
    history.back();
  }
  render('back');
}

// -- rendering -------------------------------------------------------------------
const root = document.getElementById('app');
function listView(view) {
  if (view === 'calls') return callHistoryView();
  if (view === 'news') return tgNews.view();
  if (view === 'stories') return storiesView();
  if (view === 'settings') return settingsView();
  if (view === 'forward') return chatListView(true);
  if (view === 'archived') return chatListView(false, true);
  if (view === 'contacts') return contactsView();
  if (view === 'devices') return devicesView();
  return chatListView();
}
function render(direction = 'forward') {
  syncSplitChat();
  wasWide = WIDE();
  if (miniViewer && !miniViewer.current()) miniViewer.close();
  const open = state.open;
  const screen = [state.accountRevision, state.locked, state.stage, state.view, open?.peer, open?.thread?.root,
    open?.topic?.id, !!open?.forumList, state.view === 'profile' ? state.profile?.id : '', state.view === 'shared' ? state.shared?.kind : ''].join('|');
  const section = state.view === 'settings' ? state.settingsTab || 'appearance' : state.view === 'profile' ? state.profileSection || 'info' : '';
  const changed = screen !== state.lastScreen, sectionChanged = section !== state.lastSection;
  window.tgNews?.sync();
  const previous = state.lastScreen;
  if (changed) closeSheet(true);
  state.lastScreen = screen;
  state.lastSection = section;
  const previousList = document.getElementById('chatlist');
  const listTop = previousList?.parentElement.scrollTop || 0;
  const settingsTop = document.getElementById('settings-scroll')?.scrollTop || 0;
  const previousScroll = document.getElementById('scroll');
  const sameChat = !!open && showsChat() && !open.forumList && root.mountedConversation === open;
  const position = sameChat && previousScroll ? {top:previousScroll.scrollTop,
    bottom:previousScroll.scrollHeight - previousScroll.clientHeight - previousScroll.scrollTop} : null;
  // A preference refresh must not detach an active mobile composer: WebKit would dismiss its keyboard.
  const kept = sameChat && !root.classList.contains('wide') && (!WIDE() || listCoversAll())
    ? {scroll:previousScroll, composer:root.querySelector(':scope > .composer'),
       pinned:root.querySelector(':scope > #pinned')} : null;
  renderContent(kept);
  downloads.mountIndicator();
  mountChatView(kept);
  root.mountedConversation = state.locked || state.stage !== 'ready' ? null : open;
  if (position) {
    const box = document.getElementById('scroll');
    if (box) box.scrollTop = position.bottom <= 4 ? box.scrollHeight : position.top;
    if (position.bottom > 4) open.stickUntil = 0;
  }
  window.tgPresentation?.mount();
  const list = document.getElementById('chatlist'), settings = document.getElementById('settings-scroll');
  // Populate the mounted list before the first paint. An empty scroller clamps
  // every restored position to zero, including the side pane of an open chat.
  if (list) {
    drawFolderTabs(); drawChatList(); drawChatSelection();
    if (listTop && previousList.listScope === list.listScope) list.parentElement.scrollTop = listTop;
  }
  if (settings && settingsTop) settings.scrollTop = settingsTop;
  updateConnectionIndicator();
  window.tgNativeDialogs?.sync();
  if (!previous || state.locked || unavailableWindow() || (!changed && !sectionChanged)) return;
  let surface = root;
  if (!changed) surface = document.getElementById(state.view === 'settings' ? 'settings-scroll' : 'profile-scroll');
  else if (root.classList.contains('wide')) surface = root.querySelector(LISTS.includes(state.view) || ['devices', 'forward'].includes(state.view) ? '.pane.side' : '.pane.main');
  animateSurface(surface, direction === 'back' ? 'back' : 'forward');
}
function renderContent(kept = null) {
  const paint = (...nodes) => {
    const next = nodes.map(node => {
      if (kept?.pinned && node.id === 'pinned') return kept.pinned;
      if (kept?.scroll && node.id === 'scroll') {
        kept.scroll.className = node.className;
        kept.scroll.style.cssText = node.style.cssText;
        return kept.scroll;
      }
      if (kept?.composer && node.classList.contains('composer')) {
        const existing = kept.composer.querySelector('#field'), updated = node.querySelector('#field');
        if (existing && updated) {
          existing.readOnly = updated.readOnly;
          existing.placeholder = updated.placeholder;
          existing.setAttribute('aria-label', updated.getAttribute('aria-label'));
        }
        const prompt = kept.composer.querySelector('.composer-prompt');
        if (prompt) prompt.textContent = node.querySelector('.composer-prompt').textContent;
        const format = kept.composer.querySelector('#selection-format');
        if (format) format.textContent = t('Format');
        const controls = '.line > button:not(#author-choice), .format-bar > button';
        const updatedButtons = [...node.querySelectorAll(controls)];
        kept.composer.querySelectorAll(controls).forEach((button, index) => {
          const replacement = updatedButtons[index];
          for (const name of ['title', 'aria-label']) {
            if (replacement?.hasAttribute(name)) button.setAttribute(name, replacement.getAttribute(name));
            else button.removeAttribute(name);
          }
        });
        return kept.composer;
      }
      return node;
    });
    const retained = new Set(next);
    // Remove obsolete siblings first. Moving the retained composer before an old
    // sibling via insertBefore would still blur its field, even within one parent.
    for (const child of [...root.children]) if (!retained.has(child)) child.remove();
    reconcile(root, next);
  };
  root.className = '';
  windowLayer.hidden = state.locked || state.stage !== 'ready' || !!state.welcome;
  if (windowLayer.hidden || unavailableWindow()) windowLayer.querySelectorAll('.closing-window').forEach(node => node.remove());
  if (state.locked) return paint(...lockView().filter(Boolean));
  if (state.welcome && WINDOW_CHAT === null) return paint(...welcomeView());
  if (unavailableWindow()) return paint(h('div', {class: 'center'}, t('The active account changed.')));
  if (state.stage === 'choose_account') return paint(...chooserView().filter(Boolean));
  if (state.stage !== 'ready') return paint(...loginView().filter(Boolean));
  if (WINDOW_CHAT !== null && state.view === 'chats' && !state.open)
    return paint(h('div', {class: 'center'}, t('Cargando...')));
  if (LISTS.includes(state.view)) state.list = state.view;
  const detail = (state.view === 'chat' && state.open) || state.view === 'profile' || state.view === 'shared';
  if (!WIDE() || (listCoversAll() && (detail || sectionView()))) {
    syncWindows(false);
    if (state.view === 'chat' && state.open) return paint(...chatView(kept).filter(Boolean));
    if (state.view === 'profile') return paint(...profileView().filter(Boolean));
    if (state.view === 'shared' && state.shared) return paint(...sharedView().filter(Boolean));
    return paint(...listView(state.view).filter(Boolean));
  }
  // Wide (iPad, Mac, landscape tablets): list on the side, chat or profile beside it.
  root.className = state.appearance?.presentation?.swap_panels ? 'wide swapped' : 'wide';
  const side = h('div', { class: 'pane side', id:'list-pane' }, ...listView(listMode()));
  const divider = panelDivider(side);
  let main;
  if (state.view === 'profile') main = profileView();
  else if (state.view === 'shared' && state.shared) main = sharedView();
  else if (state.open) main = chatView();
  else main = [h('div', { class: 'placeholder' }, logo(), h('div', { class: 'muted' }, t('Chats')))];
  paint(side, divider, h('div', { class: 'pane main' }, ...main), ...syncWindows(true));
}
let wasWide = WIDE();
window.addEventListener('resize', () => {
  const wide = WIDE();
  if (wide === wasWide) return;
  wasWide = wide;
  if (state.stage === 'ready' && !state.locked) render();
});

function statusNode() {
  const offline = state.connection === 'offline' || state.connection === 'reconnecting';
  const online = state.connection === 'online';
  const label = t(online || offline ? 'En linea' : 'Conectando...');
  // Offline, the status keeps its own width (its wording is hidden) and hosts
  // the connection alert stacked in the same cell: the header geometry is the
  // same in both states and nothing is reserved while online.
  if (offline) return h('span', {id: 'status', class: 'status connection-host'},
    h('span', {class: 'connection-label', 'aria-hidden': 'true'}, h('span', {}, '●'), h('span', {class: 'status-word'}, label)));
  return h(online ? 'span' : 'button', {id: 'status', class: 'status', title: label,
    'aria-label': online ? label : label + ' · ' + t('Reconnect'), onclick: online ? null : reconnect},
    h('span', {'aria-hidden': 'true'}, online ? '●' : '◌'), h('span', {class: 'status-word'}, label));
}
function connectionHost(bar) {
  // A visible status hosts the alert in place. Without one (a chat, or the
  // status hidden by Presentation) a zero-width cell after the title places it
  // in the title's own end padding: the title box and the controls never move.
  const status = bar.querySelector(':scope > #status.connection-host');
  if (status && status.getClientRects().length) return status;
  const title = bar.matches('.bar') && bar.querySelector(':scope > .title');
  if (!title) return bar;  // e.g. a floating window bar: the alert ends the bar
  let cell = bar.querySelector(':scope > .connection-cell');
  if (!cell) cell = h('span', {class: 'connection-cell'});
  if (cell.previousElementSibling !== title) title.after(cell);
  // Explicit state class (not :has(), unavailable before Safari 15.4): the title
  // reserves its end padding only while the cell holds the alert.
  bar.classList.add('connection-in-title');
  return cell;
}
function updateConnectionIndicator() {
  const badge = connectionAlert;
  badge.hidden = state.locked || unavailableWindow() || state.stage !== 'ready' || !['offline', 'reconnecting'].includes(state.connection);
  const label = t(state.connection === 'reconnecting' ? 'Conectando...' : 'Sin conexion') + ' · ' + t('Reconnect');
  badge.title = label;
  badge.setAttribute('aria-label', label);
  const pane = root.classList.contains('wide') ? root.querySelector(':scope > .pane.main') : root;
  const bar = !badge.hidden && pane?.querySelector(':scope > .bar, :scope > .winbar');
  const host = bar ? connectionHost(bar) : document.body;
  if (badge.parentElement !== host) host.append(badge);
  // A cell exists only while it holds the alert: never an empty reserved slot.
  for (const cell of document.querySelectorAll('.connection-cell')) if (cell !== host) cell.remove();
  for (const other of document.querySelectorAll('.connection-in-title'))
    if (!other.querySelector(':scope > .connection-cell')) other.classList.remove('connection-in-title');
}
function updateStatus() {
  document.getElementById('status')?.replaceWith(statusNode());
  updateConnectionIndicator();
}

const brandUrl = (options) => '/logo?' + new URLSearchParams(
  options.t ? (WINDOW_ACCOUNT !== null ? {...options, window_account: WINDOW_ACCOUNT} : options)
    : {...options, face: 3}).toString();

function logo() {
  const look = state.appearance;
  const src = look?.brand_photo && !state.locked ? brandUrl({photo: look.brand_photo, t: TOKEN})
      : brandUrl(look?.brand_logo || {variant: 'title-short', color: 'default',
        theme: document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'});
  return h('img', {class: 'logo', src, alt: state.settings?.app_display_name || 'TeleGraph'});
}

let loginPhone = '';
function loginView() {
  const wrap = h('div', { class: 'center' }, logo());
  const submit = async (method, field) => {
    const input = document.getElementById(field);
    state.busy = true; render();
    try { await api(method, { [field]: input?.value || '' }); }
    catch (error) { state.error = error.message; }
    finally { state.busy = false; if (state.stage !== 'ready') render(); }
  };
  const form = (id, label, type, method, help, autocomplete) => {
    // The number typed stays after a refused attempt (only the phone: a wrong code or password starts anew).
    const input = h('input', { id, type, autocomplete, inputmode: type === 'tel' ? 'tel' : type === 'text' ? 'numeric' : null,
      value: id === 'phone' ? loginPhone : null, oninput: id === 'phone' ? (event) => { loginPhone = event.target.value; } : null,
      onkeydown: (event) => { if (event.key === 'Enter' && !event.isComposing) submit(method, id); } });
    return [h('div', { class: 'field' }, h('label', { for: id }, label), input, help ? h('small', { class: 'muted' }, help) : null),
      button(t('Continuar'), () => submit(method, id), 'primary')];
  };
  if (state.busy || state.stage === 'loading') {
    wrap.append(h('h2', {}, state.settings?.app_display_name || 'TeleGraph'), h('div', { class: 'spinner' }, t('Conectando...') + ' '));
  } else if (state.stage === 'phone') {
    wrap.append(h('h2', {}, t('Iniciar sesion')), ...form('phone', t('Numero de telefono'), 'tel', 'login.phone',
      t('Include + and your country calling code. Example: +1 202 555 0123'), 'tel'),
      button(t('Entrar con codigo QR'), () => { state.qr = null; api('login.qr').then(() => { state.stage = 'qr'; render(); }, (e) => toast(e.message, 'error')); }),
      button(t('New account'), () => attempt(() => api('login.signup_help'))));
  } else if (state.stage === 'code') {
    wrap.append(...form('code', t('Codigo de Telegram'), 'text', 'login.code', t('Te hemos enviado el codigo a Telegram o por SMS.'), 'one-time-code'));
  } else if (state.stage === 'signup') {
    wrap.append(h('h2', {}, t('New account')),
      h('p', {}, t('Create your account in the official Telegram app for iPhone or Android, then return here to sign in.')),
      button(t('Open') + ' Telegram (Android / iOS)', () => openUrl('https://telegram.org/apps'), 'primary'),
      button(t('Sign in again'), () => attempt(() => api('login.back'))));
  } else if (state.stage === 'password') {
    wrap.append(...form('password', t('Contraseña de verificacion en dos pasos'), 'password', 'login.password', '', 'current-password'));
  } else if (state.stage === 'qr') {
    wrap.append(h('p', {}, t('Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.')),
      state.qr ? h('div', { class: 'qr', html: state.qr.svg }) : h('div', { class: 'spinner' }, ''),
      button(t('Volver'), () => { api('login.qr_cancel').catch(() => {}); state.stage = 'phone'; render(); }));
  } else {
    wrap.append(h('p', { class: 'error' }, state.error || t('Error')), button(t('Reintentar'), () => attempt(() => api('retry')), 'primary'));
  }
  if (state.error && state.stage !== 'error' && !state.busy) wrap.append(h('p', { class: 'error', role: 'alert' }, state.error));
  const accounts = state.accounts.filter((item) => item.label && !item.current);
  if (accounts.length && ['phone', 'qr', 'signup'].includes(state.stage)) {
    wrap.append(h('div', { class: 'muted' }, t('Cuentas')), ...accounts.map((item) =>
      button(item.alias || item.label, () => attempt(() => api('account.select', { key: item.key })))));
  }
  return [wrap];
}

// chat list -----------------------------------------------------------------------
// Telegram's seven default avatar gradients, indexed by the unmarked peer id.
const avatarColors = [['#ff845e','#d45246'], ['#febb5b','#f68136'], ['#b694f9','#6c61df'], ['#9ad164','#46ba43'],
  ['#5bcbe3','#359ad4'], ['#5caffa','#408acf'], ['#ff8aac','#d95574']];
let initialSegments;
function initials(name) {
  const words = String(name || '?').trim().split(/\s+/u).filter(Boolean);
  const first = word => {
    if (!word) return '';
    if (typeof Intl.Segmenter !== 'function') return Array.from(word)[0];
    initialSegments ||= new Intl.Segmenter(undefined, {granularity: 'grapheme'});
    return initialSegments.segment(word)[Symbol.iterator]().next().value.segment;
  };
  return (first(words[0]) + (words.length > 1 ? first(words[words.length - 1]) : '')).toLocaleUpperCase() || '?';
}
function avatarBackground(id, color) {
  if (state.appearance?.presentation?.peer_colors === false) color = null;
  const numeric = Number(id) || 0;
  const raw = numeric <= -1000000000000 ? -numeric - 1000000000000 : Math.abs(numeric);
  const colors = avatarColors[Number.isInteger(color) && color >= 0 && color < avatarColors.length ? color : raw % avatarColors.length];
  return 'linear-gradient(' + colors.join(',') + ')';
}
function avatar(id, name, extra = '', owner = null, color = null) {
  const numeric = Number(id) || 0;
  const box = h('div', {class: 'avatar' + (extra ? ' ' + extra : ''), 'aria-hidden': 'true',
    style: 'background:' + avatarBackground(id, color)}, h('span', {}, initials(name)));
  if (id != null && id !== '' && (owner != null || photoIds.get(numeric) !== '0')) {
    const photo = photoIds.get(numeric), version = avatarVersions.get(numeric);
    const url = owner != null ? '/account-avatar?' + resourceAuth() + '&account=' + encodeURIComponent(owner) :
      '/avatar?' + resourceAuth() + '&peer=' + numeric + '&account_key=' + encodeURIComponent(state.account || '') +
      (version ? '&v=' + version : '') + (photo ? '&p=' + photo : '');
    const img = lazySrc(h('img', {alt: '', decoding: 'async'}), url);
    img.onload = () => box.classList.add('photo');
    img.onerror = () => img.remove();
    box.append(img);
  }
  return box;
}
function shortTime(seconds, formats = {}) {
  if (!seconds) return '';
  const date = new Date(seconds * 1000), now = new Date();
  if (Number.isNaN(date.getTime())) return date.toString();
  if (date.toDateString() === now.toDateString()) return date.toTimeString().slice(0, 5);
  const days = (now - date) / 86400000;
  if (days < 7) {
    formats.weekday ||= new Intl.DateTimeFormat(state.language, { weekday: 'short' });
    return formats.weekday.format(date);
  }
  formats.date ||= new Intl.DateTimeFormat(state.language, { day: '2-digit', month: '2-digit', year: '2-digit' });
  return formats.date.format(date);
}

// Refresh only the changed heading. Keep focus, scroll and the playing badge
// while an account event or a typing update refreshes the other rows.
function updateListHeading(node) {
  if (!node) return 0;
  const p = state.appearance?.presentation || {};
  const account = !state.locked && state.accounts?.find(item => item.current && item.key === state.account);
  const mode = p.list_title_mode || (p.list_title ? 'custom' : 'app');
  const app = state.settings?.app_display_name || 'TeleGraph';
  const text = mode === 'chats' ? t('Chats') : mode === 'account' ? account?.alias || account?.label || app :
    mode === 'custom' ? p.list_title || app : app;
  const until = Number(account?.emoji_status_until || 0) * 1000;
  const status = p.list_status !== false && !state.settings?.ascii_text && (!until || until > Date.now()) ?
    account?.emoji_status : null;
  if (text !== node.heading || status !== node.status || state.account !== node.account) {
    node.replaceChildren(nameWithStatus(text, status));
    Object.assign(node, {heading:text, status, account:state.account});
  }
  return status ? until : 0;
}

function canSearchPublicPosts() {
  return !state.locked && state.stage === 'ready' && state.account &&
    state.accounts?.some(item => item.current && item.key === state.account && item.premium === true);
}

function syncPublicPostSearch(search = document.getElementById('cloud-filter')?.parentElement) {
  if (!search) return;
  const previous = search.querySelector('#public-posts');
  if (!canSearchPublicPosts()) {
    previous?.remove();
    return;
  }
  if (!previous) search.querySelector('#cloud-filter')?.before(h('button',{
    class:'btn',id:'public-posts',type:'button',
    onclick:()=>{ if (canSearchPublicPosts()) telegramTools('posts'); },
    title:t('Public posts'),'aria-label':t('Public posts')},'⌕'));
}

function chatListView(forwarding = false, archived = false) {
  const title = forwarding ? (state.forwarding?.people ? t('Share contact') : t('Reenviar a...')) : archived ? t('Archivados') : '';
  const search = h('div', { class: 'search' }, h('input', {
    type: 'search', 'data-search-scope': forwarding ? 'forward' : archived ? 'archived' : 'chats', placeholder: t('Buscar'), value: state.search,
    oninput: (event) => { state.search = event.target.value; scroll.scrollTop = 0; drawChatList(); },
  }));
  const main = !forwarding && !archived;
  if (main) {
    search.classList.add('cloud-search');
    search.append(h('button',{class:'btn',id:'cloud-filter',type:'button',onclick:filterSearch,
      'aria-pressed':String(!!globalFilters().kind),title:t('Search filters'),'aria-label':t('Search filters')},'☷'));
  }
  if (main) syncPublicPostSearch(search);
  const tabs = main ? h('div', { class: 'tabs', id: 'tabs', role: 'tablist', 'aria-label': t('Carpetas') }) : null;
  const list = h('div', { id: 'chatlist' });
  // Only reconcile the rows. Search keeps its focus, and the folder strip docks
  // under the title as a single scroll moves all three surfaces.
  // The fade belongs to the stationary header, outside either translating page.
  const fadeLayer = h('div', {class:'chat-list-edge', 'aria-hidden':'true'});
  const scroll = h('div', { class: 'scroll chat-list-scroll' }, main ? search : null, tabs, fadeLayer, list);
  const controls = main ? window.tgPresentation?.listHeader(() => {
    scroll.scrollTop = 0;
    search.querySelector('input').focus();
  }) : null;
  const compose = main && state.appearance?.presentation?.primary_action === 'compose' && !controls?.compose;
  const bar = h('div', { class: 'bar' + (controls ? ' custom-chat-header' : '') },
    main ? controls?.left : backButton(),
    h('div', { class: 'title', id:main ? 'chat-list-title' : null }, title), statusNode(), controls?.right,
    compose ? symbolButton('✎', t('Nuevo chat'), newChat) : null,
    main ? symbolButton(compose ? '⋯' : '≡', t('More options'), chatsMenu) : null);
  if (main) updateListHeading(bar.querySelector('#chat-list-title'));
  if (controls) {
    const count = bar.querySelectorAll('[data-header-action], .chat-header-actions:not(.pair) > [aria-haspopup]').length;
    bar.classList.toggle('many-actions', count + Number(compose) > 3);
  }
  const selectionBar = forwarding ? null : h('div', { class: 'selection-bar', id: 'chat-selection-bar', hidden: true });
  if (!forwarding && !archived && !state.foldersLoaded) {
    state.foldersLoaded = true;
    const revision = state.accountRevision;
    // Match persisted rules to local chats while the server refresh is in flight.
    // Once a live update has arrived, a late local read can no longer replace it.
    if (!state.folders.length) fetchFolders(false).catch(() => {});
    fetchFolders(true).catch(() => { if (revision === state.accountRevision) state.foldersLoaded = false; });
  }
  if (archived && state.archived === null) attempt(fetchArchived);
  // Only these controls belong to this list. The conversation beside it keeps its own header.
  if (main && TOUCH) {
    installFolderPaging(list, tabs, scroll);
    list.classList.toggle('folder-pages', (state.appearance?.presentation?.chat_swipe_mode || 'actions') !== 'actions');
  }
  const shelf = main ? chatStories.install(scroll, bar.querySelector('#chat-list-title')) : null;
  list.storyShelf = shelf;
  const surfaces = [bar, selectionBar, search, tabs, shelf?.strip].filter(Boolean);
  for (const node of surfaces) node.classList.add('chat-list-header');
  list.pinFraction = 0;
  let coverage = 0, fade = 0, height = 0;
  list.refreshEdge = () => {
    if (list.edgeFrame) return;
    list.edgeFrame = requestAnimationFrame(() => {
      list.edgeFrame = 0;
      if (!list.isConnected) return;
      const origin = scroll.getBoundingClientRect().top;
      const tab = tabs?.getBoundingClientRect(), end = list.pinnedEnd;
      const edge = tab?.height ? tab.bottom : origin;
      const bottom = end?.isConnected ? end.getBoundingClientRect().bottom : origin;
      const clamp = value => Math.max(0, Math.min(1, value));
      const overlay = document.documentElement.hasAttribute('data-list-gradient') ||
        document.documentElement.hasAttribute('data-list-blur');
      // Keep exactly one grey across the bar, search and tabs. Only fade to
      // the normal surface while the last pin actually passes behind them.
      const transition = Math.min(24, tab?.height || 0);
      const tone = transition ? clamp((bottom - edge + transition) / transition)
        : overlay ? clamp((bottom - edge) / 22) : Number(bottom > edge);
      const depth = overlay ? clamp((edge - list.getBoundingClientRect().top) / 22) : 0;
      list.pinFraction = bottom > edge ? 1 : 0;
      if (height !== (tab?.height || 0)) {
        height = tab?.height || 0;
        fadeLayer.style.setProperty('--folder-height', height + 'px');
      }
      if (coverage !== tone) {
        coverage = tone;
        for (const node of [...surfaces, fadeLayer]) node.style.setProperty('--pin-coverage', String(tone));
      }
      if (fade !== depth) { fade = depth; fadeLayer.style.setProperty('--list-fade', String(depth)); }
    });
  };
  scroll.addEventListener('scroll', list.refreshEdge, {passive:true});
  const geometry = new ResizeObserver(list.refreshEdge);
  for (const item of [scroll, tabs, shelf?.strip, search]) if (item) geometry.observe(item);
  return [bar, selectionBar, main ? null : search, scroll];
}

async function fetchArchived() {
  const account = state.account, revision = state.accountRevision;
  const request = state.archiveRequest = {};
  const chats = await api('archived');
  if (state.archiveRequest !== request || account !== state.account || revision !== state.accountRevision ||
      state.locked || (state.view !== 'archived' && state.list !== 'archived')) return;
  state.archived = chats; queueChatList();
}

// Which list is on screen (on wide screens it stays beside an open chat).
function listMode() {
  if (LISTS.includes(state.view) || state.view === 'forward' || state.view === 'devices') return state.view;
  return state.list || 'chats';
}

// A folder name with its custom emoji (animated unless the folder asks not to).
function folderTitle(folder) {
  if (!folder.emojis || !folder.emojis.length) return folder.title;
  const parts = richText(folder.title, folder.emojis, false);
  const box = h('span', {}, ...parts);
  if (folder.still && animationObserver) box.querySelectorAll('[data-anim]').forEach((node) => { animationObserver.unobserve(node); delete node.dataset.anim; });
  return box;
}

async function fetchFolders(refresh) {
  const account = state.account, revision = state.accountRevision;
  const previous = state.folders;
  const folders = await api('folders', {refresh, account});
  if (revision !== state.accountRevision || account !== state.account || state.locked) return null;
  if (!refresh && previous !== state.folders) return state.folders;
  state.folders = folders; drawFolderTabs(); queueChatList();
  return folders;
}

function orderedTabs(folders = state.folders) {
  const tabs = folders.slice();
  tabs.splice(folders[0]?.all_chats || 0, 0, {id:null, title:t('Todos los chats')});
  return tabs;
}

function sourceForFolder(source, folder, filterUnread) {
  if (folder) {
    const ids = new Set(folder.chats);
    source = source.filter(chat => ids.has(chat.id));
    if (!state.settings.local_pins) {
      const rank = new Map((folder.pins || []).map((peer, index) => [peer, index]));
      source = source.map(chat => ({...chat, pinFolder: folder.id, pinned: rank.has(chat.id)}))
        .sort((a, b) => (rank.get(a.id) ?? rank.size) - (rank.get(b.id) ?? rank.size));
    }
  }
  if (filterUnread && !folder?.exclude_read) {
    const unread = source.filter(chat => chat.unread > 0 || chat.unread_mark);
    if (unread.length) return unread;
  }
  return source;
}

function selectChatFolder(id, unread = state.unreadOnly) {
  const tabs = document.getElementById('tabs');
  if (!tabs || tabs.reordering || !tabs.buttons?.has(id)) return;
  const scroll = tabs.parentElement;
  const previous = state.folder;
  state.folder = id;
  state.unreadOnly = !!unread;
  for (const [key, item] of tabs.buttons) {
    const active = key === id;
    item.classList.toggle('on', active);
    item.setAttribute('aria-selected', String(active));
    item.tabIndex = active ? 0 : -1;
  }
  // Keep the search bar in its current state, but never inherit a deep scroll from another folder.
  if (previous !== id || unread) scroll.scrollTop = Math.min(scroll.scrollTop, tabs.offsetTop);
  drawChatList();
  const button = tabs.buttons.get(id);
  const a = button.getBoundingClientRect(), b = tabs.getBoundingClientRect();
  if (a.left < b.left || a.right > b.right) tabs.scrollBy({left:(a.left + a.right - b.left - b.right) / 2,
    behavior:state.settings.reduce_animations ? 'auto' : 'smooth'});
}

function folderTabMenu(id) {
  const folder = state.folders.find(f => f.id === id);
  if ((id !== null && !folder) || state.chatSelection || state.locked) return;
  const account = state.account, revision = state.accountRevision;
  const live = () => account === state.account && revision === state.accountRevision && !state.locked;
  const members = new Set(folder?.chats || []);
  const rows = folder ? state.chats.filter(c => members.has(c.id)) : state.chats;
  const unread = rows.some(c => c.unread > 0 || c.unread_mark);
  const muted = rows.length > 0 && rows.every(c => c.muted);
  const bulk = (action, text) => () => confirmThen(text, () => {
    if (!live()) return;
    attempt(() => api('folder_bulk', {account, folder:id, action}), data => {
      if (!live()) return;
      if (Array.isArray(data.folders)) state.folders = data.folders;
      drawFolderTabs(); drawChatList();
      if (data.failed) toast(t('Some chats could not be updated.'), 'error');
    });
  });
  const commands = [
    folder ? [t('Edit folder'), () => folderManager(id)] : [t('Edit folders'), () => folderManager()],
    folder && [t('Add chats'), () => folderManager(id, 'add')],
    folder && unread && [t('Read all'), bulk('read', t('Mark all chats in this folder as read?'))],
    folder && members.size > 0 && members.size <= 200 && (muted
      ? [t('Unmute all'), bulk('unmute', t('Unmute all chats in this folder?'))]
      : [t('Mute all'), bulk('mute', t('Mute all chats in this folder?'))]),
    unread && !folder?.exclude_read && !state.unreadOnly && [t('Show unread'), () => selectChatFolder(id, true)],
    folder?.can_share && [t('Share folder'), () => folderManager(id, 'share')],
    folder && [folder.shared ? t('Leave folder') : t('Delete'), () => folderManager(id, 'delete'), 'danger'],
    [t('Reorder tabs'), reorderChatTabs],
  ].filter(Boolean);
  sheet(folder?.title || t('Todos los chats'), commands.map(([title, action, kind]) =>
    [title, () => { if (live()) action(); }, kind]));
}

function reorderChatTabs() {
  const tabs = document.getElementById('tabs'), list = document.getElementById('chatlist');
  if (!tabs || !list || tabs.reordering || !state.folders.length) return;
  const account = state.account, revision = state.accountRevision;
  const premium = state.accounts?.some(a => a.current && a.key === account && a.premium);
  const order = orderedTabs().map(f => f.id ?? 0), initial = order.slice();
  let saving = false;
  const live = () => tabs.isConnected && revision === state.accountRevision && account === state.account && !state.locked;
  const done = h('button', {class:'tab-order-done', onclick:() => finish(true)}, t('Done'));
  const close = h('button', {class:'tab-order-cancel', onclick:() => finish(false), 'aria-label':t('Cancelar')}, '×');
  const panel = h('div',{class:'tab-order-controls'}, close, done);
  const bar = tabs.parentElement.parentElement.querySelector('.bar');
  (bar || tabs.parentElement).prepend(panel);
  const release = () => {
    panel.remove();
    tabs.reordering = false;
    list.removeAttribute('inert'); list.classList.remove('ordering-tabs');
    tabs.classList.remove('ordering-tabs');
    tabs.onkeydown = null;
    drawFolderTabs(); drawChatList();
  };
  async function finish(save, remove = null) {
    if (!live() || saving) return;
    if (save && initial.join() !== order.join()) {
      if (orderedTabs().map(f => f.id ?? 0).join() !== initial.join()) {
        release(); toast(t('Folder changed. Refresh and try again.'), 'error'); return;
      }
      saving = done.disabled = close.disabled = true;
      try {
        const folders = await api('reorder_folders', {order:order.slice(), account});
        if (!live()) return;
        if (Array.isArray(folders)) state.folders = folders;
      } catch (error) {
        if (live()) { saving = done.disabled = close.disabled = false; toast(error.message, 'error'); }
        return;
      }
    }
    release();
    if (remove) folderManager(remove, 'delete');
  }
  tabs.reordering = true;
  tabs.classList.add('ordering-tabs');
  list.classList.add('ordering-tabs'); list.setAttribute('inert', '');
  tabs.onkeydown = e => { if (e.key === 'Escape') finish(false); };
  const labels = new Map(orderedTabs().map(f => [f.id ?? 0, f]));
  const tab = id => {
    const label = labels.get(id);
    const grip = h('button', {type:'button', class:'tab-grip', 'aria-label':label.title}, folderTitle(label));
    const remove = id ? h('button', {type:'button', class:'tab-remove', 'aria-label':t('Delete') + ' · ' + label.title,
      onclick:() => finish(true, id)}, '×') : null;
    const node = h('div', {class:'tab' + (state.folder === label.id ? ' on' : ''), 'data-order':id}, grip, remove);
    const move = next => {
      const from = order.indexOf(id);
      if (saving || from === next || next < 0 || next >= order.length) return;
      const proposal = order.slice();
      proposal.splice(next, 0, proposal.splice(from, 1)[0]);
      if (!premium && proposal.indexOf(0) !== initial.indexOf(0)) return;
      order.splice(0, order.length, ...proposal);
      // Move siblings around the grabbed tab so pointer capture stays attached.
      if (from < next) for (let i=from; i<next; i++) node.before(node.nextElementSibling);
      else for (let i=from; i>next; i--) node.after(node.previousElementSibling);
    };
    grip.onkeydown = e => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      e.preventDefault();
      move(order.indexOf(id) + ((e.key === 'ArrowRight') !== (getComputedStyle(tabs).direction === 'rtl') ? 1 : -1));
      node.scrollIntoView({block:'nearest',inline:'nearest'});
    };
    grip.onpointerdown = e => {
      if (!e.isPrimary || e.button !== 0 || (!id && !premium) || saving) return;
      grip.setPointerCapture(e.pointerId);
      node.classList.add('moving');
    };
    grip.onpointermove = e => {
      if (!grip.hasPointerCapture(e.pointerId)) return;
      const rect = tabs.getBoundingClientRect();
      if (e.clientX > rect.right - 28) tabs.scrollLeft += 14;
      if (e.clientX < rect.left + 28) tabs.scrollLeft -= 14;
      const target = document.elementFromPoint(e.clientX, rect.top + rect.height/2)?.closest('[data-order]');
      if (target && target.parentNode === tabs) move(order.indexOf(Number(target.dataset.order)));
    };
    grip.onlostpointercapture = () => node.classList.remove('moving');
    return node;
  };
  tabs.replaceChildren(...order.map(tab));
  done.focus({preventScroll:true});
}

function drawFolderTabs() {
  const tabs = document.getElementById('tabs');
  if (!tabs || tabs.reordering) return;
  if (!state.folders.some(folder => folder.id === state.folder)) state.folder = null;
  tabs.buttons = new Map();
  if (!state.folders.length) { state.unreadOnly = false; tabs.folderPeers = null; tabs.replaceChildren(); return; }
  const restoreFocus = tabs.contains(document.activeElement);
  const tab = ({id, ...folder}) => {
    const hold = holdContextMenu(() => folderTabMenu(id), 500);
    const button = h('button', { class:'tab' + (state.folder === id ? ' on' : ''), ...hold.events,
      role:'tab', 'aria-controls':'chatlist', 'aria-selected':String(state.folder === id), tabindex:state.folder === id ? 0 : -1,
      onclick:e => { if (!hold.fired || e.detail === 0) selectChatFolder(id, state.unreadOnly && state.folder !== id); },
      onkeydown:event => {
        hold.events.onkeydown();
        const choices = Array.from(tabs.buttons.values()), index = choices.indexOf(event.currentTarget);
        const forward = getComputedStyle(tabs).direction === 'rtl' ? -1 : 1;
        const next = {Home:0, End:choices.length - 1, ArrowLeft:index - forward, ArrowRight:index + forward}[event.key];
        if (next === undefined) return;
        event.preventDefault();
        const target = choices[(next + choices.length) % choices.length];
        target.focus(); target.click();
      }}, folderTitle(folder));
    tabs.buttons.set(id, button);
    return button;
  };
  tabs.replaceChildren(...orderedTabs().map(tab));
  tabs.folderPeers = state.folders.map(folder => new Set(folder.chats));
  if (restoreFocus) tabs.querySelector('[aria-selected="true"]').focus({preventScroll:true});
}

// Last message of a chat: waiting to be sent, sent, read (as in Telegram).
const TICKS = { pending: '◷', failed: '⚠', sent: '✓', read: '✓✓' };

// Puts exactly `nodes` in `parent`, in this order, touching only what changed.
// Rows and messages that stay keep their pictures, players and animations
// (no reload, no flicker, no lost scroll position).
function reconcile(parent, nodes) {
  let cursor = parent.firstChild;
  let retained;
  for (const node of nodes) {
    // A deletion before the cursor must not detach and reinsert all surviving
    // siblings. Doing so also blurs focused controls and can restart players.
    if (cursor && node !== cursor && node.parentNode === parent) {
      retained ||= new Set(nodes);
      while (cursor && !retained.has(cursor)) {
        const next = cursor.nextSibling;
        cursor.remove();
        cursor = next;
      }
    }
    if (node === cursor) { cursor = cursor.nextSibling; continue; }
    parent.insertBefore(node, cursor);
  }
  while (cursor) { const next = cursor.nextSibling; cursor.remove(); cursor = next; }
}

// Several updates in the same frame (typing, new messages, read receipts) draw the list once.
let chatListFrame = 0;
function queueChatList() {
  if (chatListFrame) return;
  chatListFrame = requestAnimationFrame(() => { chatListFrame = 0; drawChatList(); });
}

// Keep each row and its controls attached while list events update individual fields.
const chatRows = {context: '', rows: new Map(), expiry: 0, timer: null};
function setChatListExpiry(expiry) {
  if (chatRows.expiry === expiry) return;
  clearTimeout(chatRows.timer);
  chatRows.expiry = expiry;
  if (expiry) chatRows.timer = setTimeout(() => {
    chatRows.expiry = 0;
    queueChatList();
  }, Math.min(2147483647, Math.max(0, expiry - Date.now())));
}

function rowIndicator(node, parent, before, className, value, title = '') {
  if (!value) { node?.remove(); return null; }
  if (!node) {
    node = h('span');
    parent.insertBefore(node, before);
  }
  node.className = className; node.textContent = value;
  if (title) node.title = title; else node.removeAttribute('title');
  return node;
}

const folderInks = ['#e15052', '#e0802b', '#a05ff3', '#27a910', '#27acce', '#3391d4', '#dd4371'];
let tagCache;
function tagsForChatList(mode) {
  if (mode === 'forward' || !state.appearance?.native?.folder_tags) return null;
  const selected = mode === 'chats' ? state.folder : null;
  if (tagCache?.folders === state.folders && tagCache?.selected === selected) return tagCache.tags;
  const tags = new Map();
  for (const folder of state.folders || []) {
    if (folder.id === selected || folder.color === -1) continue;
    for (const peer of folder.chats || []) {
      if (!tags.has(peer)) tags.set(peer, []);
      const row = tags.get(peer);
      if (row.length < 3) row.push(folder);
    }
  }
  tagCache = {folders:state.folders, selected, tags};
  return tags;
}
function listAvatar(chat) {
  if (chat.self) return h('div', {class:'avatar saved-avatar', 'aria-hidden':'true'},
    h('span', {class:'saved-mark'}));
  return avatar(chat.id, chat.name, '', null, chat.color);
}
function peerInk(item, enabled = state.appearance?.presentation?.peer_colors !== false) {
  if (!enabled || item.self) return '';
  const theme = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  const style = item.peer_style || {};
  const code = style.color ?? item.color;
  const color = style[theme]?.[0] || state.peerPalettes?.get(code)?.[theme]?.[0] || folderInks[code];
  return /^#[a-f0-9]{6}$/i.test(color) ? color : '';
}
function verificationBadge(id) {
  if (!id) return null;
  const label = t('Third-party verification');
  return h('span', {class:'verification-icon', role:'img', title:label, 'aria-label':label}, customEmoji(id, '', false));
}
// Count peers, not messages. The All Chats tab has no counter. Reuse
// existing buttons so a read event cannot move keyboard focus or restart emoji.
function updateFolderCounts(pending) {
  const tabs = document.getElementById('tabs');
  if (!tabs?.childElementCount || !tabs.folderPeers || tabs.reordering) return;
  tabs.folderPeers.forEach((peers, i) => {
    const node = tabs.buttons.get(state.folders[i]?.id);
    if (!node) return;
    let count = 0, unmuted = false;
    for (const peer of peers) {
      if (!pending.has(peer)) continue;
      count++;
      if (pending.get(peer)) unmuted = true;
    }
    const value = count > 999 ? '999+' : String(count);
    if (!count) { node.counter?.remove(); node.counter = null; return; }
    if (!node.counter) { node.counter = h('span', {class:'folder-unread'}); node.append(node.counter); }
    if (node.counter.textContent !== value) node.counter.textContent = value;
    node.counter.classList.toggle('muted', !unmuted);
  });
}

function chatRow(chat, mode, selecting, formats) {
  const actions = !selecting && mode !== 'forward';
  const hold = holdContextMenu(() => { if (mode !== 'forward') chatMenu(chat); }, 550);
  const mark = selecting ? h('span', {class: 'mark'}) : null;
  let picture = listAvatar(chat), storyEntry;
  const avatarButton = actions ? h('button', {type:'button', class:'chat-avatar-button',
    onclick: event => {
      event.stopPropagation();
      if (hold.fired) return;
      if (storyEntry) chatStories.show(storyEntry, chat.id);
      else chatMenu(chat);
    }}, picture) : null;
  const name = nameWithStatus(chat.name, null, true);
  const label = name.firstElementChild;
  const when = h('span', {class:'when'}), preview = h('span', {class:'preview'});
  const top = h('div', {class:'top'}, name, when), bottom = h('div', {class:'bottom'}, preview);
  // Screen readers hear the last message, its time and the unread count with the chat's name.
  const described = 'row-' + mode + '-' + chat.id;
  bottom.id = described + '-text'; when.id = described + '-when';
  label.setAttribute('aria-describedby', bottom.id + ' ' + when.id);
  let activity = null, tick = null, flags = null, unread = null, heart = null, poll = null;
  let tags = null, verified = null, verification = null, openApp = null;
  const body = h('div', {class:'body'}, top, bottom);
  const row = peerControl({class:'row peer-control', ...hold.events,
    onclick: () => {
      if (hold.fired) return;
      if (selecting) toggleChatSelected(chat.id);
      else if (mode === 'forward') forwardTo(chat);
      else openChat(chat.id);
    }}, mark, avatarButton || picture, body);
  const last = {photo: chat.photo, version: avatarVersions.get(chat.id), name: chat.name,
    color: chat.color, self: chat.self, peerColors:state.appearance?.presentation?.peer_colors};
  row.updateActivity = (now, showActivity) => {
    const indicator = showActivity && (state.listTyping || {})[chat.id] > now ? '···' : showActivity && chat.online ? '●' : '';
    if (last.indicator !== indicator) {
      activity = rowIndicator(activity, top, tick || when, indicator === '●' ? 'activity online' : 'activity',
        indicator, indicator === '●' ? t('Online') : '');
      last.indicator = indicator;
    }
  };
  row.updateChat = (latest, now, showActivity, today, dates) => {
    chat = latest;
    const active = state.open?.peer === chat.id && mode !== 'forward';
    if (last.active !== active) { row.classList.toggle('on', active); last.active = active; }
    if (mark) {
      const chosen = state.chatSelection.has(chat.id);
      if (last.chosen !== chosen) {
        mark.textContent = chosen ? '☑' : '☐';
        label.setAttribute('aria-pressed', String(chosen));
        row.classList.toggle('selected', chosen);
        last.chosen = chosen;
      }
    }
    const version = avatarVersions.get(chat.id);
    const peerColors = state.appearance?.presentation?.peer_colors;
    if (last.photo !== chat.photo || last.version !== version || last.self !== chat.self) {
      const replacement = listAvatar(chat);
      last.self = chat.self;
      picture.replaceWith(replacement); picture = replacement;
      last.photo = chat.photo; last.version = version;
    } else if (!chat.self) {
      if (last.name !== chat.name) picture.firstElementChild.textContent = initials(chat.name);
      if (last.color !== chat.color || last.peerColors !== peerColors) picture.style.background = avatarBackground(chat.id, chat.color);
    }
    last.peerColors = peerColors;
    const ink = peerInk(chat);
    if (last.ink !== ink) { label.style.color = ink; last.ink = ink; }
    const pinned = !!(state.appearance?.presentation?.pinned_background && chat.pinned && !state.search.trim() && mode !== 'forward');
    if (last.pinned !== pinned) { row.classList.toggle('tg-pinned', pinned); last.pinned = pinned; }
    const folders = dates?.tags?.get(chat.id);
    if (last.folders !== folders || last.tags !== !!dates?.tags) {
      tags?.remove();
      if (dates?.tags) {
        tags = h('div', {class:'folder-tags'}, (folders || []).map(folder => {
          const tag = h('span', {class:'folder-tag', dir:'auto'}, folderTitle(folder));
          if (folderInks[folder.color]) tag.style.color = folderInks[folder.color];
          return tag;
        }));
        body.append(tags);
      }
      last.folders = folders; last.tags = !!dates?.tags;
    }
    if (last.verification !== chat.bot_verification_icon) {
      verification?.remove();
      verification = verificationBadge(chat.bot_verification_icon);
      if (verification) name.prepend(verification);
      last.verification = chat.bot_verification_icon;
    }
    const markText = chat.scam ? t('Scam') : chat.fake ? t('Fake') : chat.verified ? '✓' : '';
    if (last.markText !== markText) {
      verified = rowIndicator(verified, name, null, chat.verified ? 'verified-icon' : 'warning-icon', markText,
        chat.verified ? t('Verified') : markText);
      last.markText = markText;
    }
    const hasApp = !!(actions && chat.bot_has_main_app && chat.bot_username);
    if (hasApp !== last.hasApp) {
      openApp?.remove();
      if (hasApp) {
        openApp = h('button', {type:'button', class:'row-open-app', onclick:event => {
          event.stopPropagation();
          if (!hold.fired) openBotApp(chat);
        }}, t('Open'));
        row.append(openApp);
      }
      last.hasApp = hasApp;
    }
    if (last.name !== chat.name) label.textContent = chat.name;
    if (avatarButton) {
      const group = !chat.self && dates?.stories?.peers.get(chat.id);
      storyEntry = group ? dates.stories : null;
      const ring = !group ? '' : group.unread ? 'new' : 'seen';
      if (last.ring !== ring || last.avatarLabel !== chat.name) {
        avatarButton.setAttribute('aria-label', (group ? t('Stories') + ' · ' + t(group.unread ? 'New' : 'Seen') :
          t('Menú del chat')) + ' · ' + chat.name);
        avatarButton.classList.toggle('story-avatar', !!group);
        avatarButton.classList.toggle('unread', !!group?.unread);
        last.avatarLabel = chat.name;
        last.ring = ring;
      }
    }
    last.name = chat.name; last.color = chat.color;
    const status = chat.emoji_status_until && chat.emoji_status_until * 1000 <= now ? null : chat.emoji_status;
    if (last.status !== status) {
      name.querySelector('.emoji-status')?.remove();
      if (status) name.append(emojiStatusBadge(status));
      last.status = status;
    }
    row.updateActivity(now, showActivity);
    const draft = (state.drafts[chat.id] ? state.drafts[chat.id].text : chat.draft) || '';
    const emojis = chat.emojis?.length && !draft ? JSON.stringify(chat.emojis) : '';
    const detail = draft?'':[chat.author,chat.preview_id,chat.preview_revision,chat.preview_thumb,chat.preview_media,
      chat.preview_formats?.length ? JSON.stringify(chat.preview_formats):''].join('|');
    if (last.detail !== detail || last.draft !== draft || (!draft && (last.preview !== chat.preview || last.out !== chat.out || last.emojis !== emojis))) {
      preview.classList.toggle('draft', !!draft);
      if (draft) preview.textContent = t('Draft') + ': ' + draft;
      else preview.replaceChildren(...previewParts(chat));
      last.detail = detail;
      last.draft = draft; last.preview = chat.preview; last.out = chat.out; last.emojis = emojis;
    }
    if (last.tick !== chat.status) {
      tick = rowIndicator(tick, top, when, 'tick ' + chat.status, TICKS[chat.status]);
      last.tick = chat.status;
    }
    if (last.date !== chat.date || last.day !== today) {
      when.textContent = shortTime(chat.date, dates);
      last.date = chat.date; last.day = today;
    }
    const symbols = (chat.pinned ? '*' : '') + (chat.muted ? '~' : '');
    if (last.flags !== symbols) {
      flags = rowIndicator(flags, bottom, unread, 'flags', symbols);
      last.flags = symbols;
    }
    if (last.pollVotes !== chat.poll_votes) {
      poll = rowIndicator(poll,bottom,unread,'badge',chat.poll_votes>0?'▥ '+chat.poll_votes:'');
      poll?.setAttribute('aria-label',t('Unread poll votes')+' · '+chat.poll_votes);
      last.pollVotes=chat.poll_votes;
    }
    if (last.reactions !== chat.reactions) {
      heart = rowIndicator(heart, bottom, unread, 'badge reaction-count', chat.reactions > 0 ? '♥' : '');
      heart?.setAttribute('aria-label', t('Unread reactions') + ' · ' + chat.reactions);
      last.reactions = chat.reactions;
    }
    const count = chat.unread || (chat.unread_mark ? '•' : '');
    if (last.count !== count || last.muted !== chat.muted) {
      unread = rowIndicator(unread, bottom, null, chat.muted ? 'badge muted' : 'badge', count);
      last.count = count; last.muted = chat.muted;
    }
  };
  row.updateChat(chat, Date.now(), feature('chat_list_activity'), new Date().toDateString(), formats);
  return actions && TOUCH ? swipeChatRow(row, () => chat) : row;
}

// A live update can move an offscreen chat to the front. Keep the same
// visible rows at their pixel offsets, without scanning the entire list.
// Use neighbours in case the first visible chat itself moved or disappeared.
function keepChatRows(scroll, list) {
  const top = scroll.scrollTop;
  if (top < 1 || !list.childElementCount) return null;
  const edge = scroll.getBoundingClientRect().top;
  if (list.getBoundingClientRect().top >= edge) return null;
  const rows = list.children;
  let start = 0, end = rows.length;
  while (start < end) {
    const mid = (start + end) >>> 1;
    if (rows[mid].getBoundingClientRect().bottom <= edge) start = mid + 1;
    else end = mid;
  }
  const anchors = [];
  for (let i = start; i < Math.min(rows.length, start + 3); i++) {
    anchors.push([rows[i], rows[i].getBoundingClientRect().top]);
  }
  return () => {
    const shifts = anchors.filter(([row]) => row.parentElement === list)
      .map(([row, y]) => row.getBoundingClientRect().top - y).sort((a,b) => a - b);
    if (!shifts.length) return;
    const delta = shifts[Math.floor(shifts.length / 2)];
    if (!delta) return;
    // scrollTop may round to device pixels. Keep only the fractional remainder
    // while stationary, never across a user scroll or change of list.
    const last = list.scrollRounding;
    const carry = last?.scope === list.listScope && last.top === top ? last.remainder : 0;
    const target = scroll.scrollTop + delta + carry;
    scroll.scrollTop = target;
    const applied = scroll.scrollTop;
    list.scrollRounding = Math.abs(target - applied) < 1
      ? {scope:list.listScope, top:applied, remainder:target - applied} : null;
  };
}

function drawChatList() {
  window.tgPresentation?.updateTabCounter();
  const list = document.getElementById('chatlist');
  if (!list) return;
  const query = state.search.trim().toLowerCase();
  const mode = listMode();
  let source = mode === 'archived' ? (state.archived || []) : state.chats;
  const pending = mode === 'chats' && state.folders.length ? new Map() : null;
  for (const chat of source) {
    if (pending && (chat.unread > 0 || chat.unread_mark)) pending.set(chat.id, !chat.muted);
    if (chat.photo != null) photoIds.set(chat.id, chat.photo);
    else photoIds.delete(chat.id);
  }
  if (pending) updateFolderCounts(pending);
  const folder = mode === 'chats' && state.folder !== null ? state.folders.find((item) => item.id === state.folder) : null;
  if (mode === 'chats') {
    if (state.unreadOnly && (folder?.exclude_read || !pending?.size || (folder && !folder.chats.some(id => pending.has(id)))))
      state.unreadOnly = false;
    source = sourceForFolder(source, folder, state.unreadOnly);
    const tabs = document.getElementById('tabs');
    for (const [id, button] of tabs?.buttons || [])
      button.classList.toggle('unread-only', !!state.unreadOnly && id === state.folder);
  }
  const previousScope = list.listScope;
  list.listScope = JSON.stringify([state.accountRevision, state.account, mode, folder?.id, query, !!state.unreadOnly]);
  const restoreRows = previousScope === list.listScope ? keepChatRows(list.parentElement, list) : null;
  const filters=mode==='chats' ? globalFilters() : {};
  const filtered=!!filters.kind;
  const remote=mode==='chats' && (query.length>=2 || filtered && filters.kind!=='all');
  const chats = filtered && remote ? [] : source.filter((chat) => !query || chat.name.toLowerCase().includes(query));
  state.visibleChats = chats.map(chat => chat.id);
  let nextExpiry = updateListHeading(document.getElementById('chat-list-title'));
  const stories = chatStories.snapshot(mode);
  list.storyShelf?.draw(stories);
  if (stories?.wake && (!nextExpiry || stories.wake < nextExpiry)) nextExpiry = stories.wake;
  const archive = mode === 'chats' && !folder && !query && !state.chatSelection ? archiveRow() : null;
  if (!chats.length && !archive) {
    chatRows.rows.clear(); setChatListExpiry(nextExpiry);
    list.pinnedEnd = null; list.refreshEdge?.();
    const loading = !source.length && !folder && state.connection !== 'offline' && (mode !== 'archived' || state.archived === null);
    const global = remote ? globalSection(query) : null;
    if (global) list.replaceChildren(global);
    else list.replaceChildren(h('div', { class: 'empty' }, loading ? t('Cargando...') : t('No hay chats.')));
    return;
  }
  const scroll = list.parentElement, top = scroll.scrollTop;
  const selecting = mode !== 'forward' && state.chatSelection;
  const activity = feature('chat_list_activity');
  const today = new Date().toDateString();
  const context = [state.account, mode, !!selecting, state.language, state.rtl,
    state.settings?.ascii_text, animationEnabled()].join('|');
  if (context !== chatRows.context) { chatRows.context = context; chatRows.rows.clear(); }
  // Date formatters share the current language and time zone for this draw only.
  const now = Date.now(), kept = new Map(), formats = {tags:tagsForChatList(mode), stories};
  const rows = chats.map(chat => {
    const typingUntil = state.listTyping?.[chat.id];
    if (typingUntil && typingUntil <= now) delete state.listTyping[chat.id];
    if (activity && typingUntil > now && (!nextExpiry || typingUntil < nextExpiry)) nextExpiry = typingUntil;
    const expiry = chat.emoji_status && chat.emoji_status_until * 1000;
    if (expiry > now && (!nextExpiry || expiry < nextExpiry)) nextExpiry = expiry;
    let row = !kept.has(chat.id) && chatRows.rows.get(chat.id);
    if (row) row.updateChat(chat, now, activity, today, formats);
    else row = chatRow(chat, mode, selecting, formats);
    kept.set(chat.id, row);
    return row;
  });
  setChatListExpiry(nextExpiry);
  chatRows.rows = kept;
  // The results from Telegram stay mounted below the chats: a list update (typing, a new message)
  // must not rebuild them or clamp the scroll of someone reading them.
  const global = remote ? globalSection(query) : null;
  const shade = !!state.appearance?.presentation?.pinned_background && mode !== 'forward' && !query;
  archive?.classList.toggle('tg-pinned', shade);
  reconcile(list, [...(archive ? [archive] : []), ...rows, ...(global ? [global] : [])]);
  list.pinnedEnd = null;
  if (shade) {
    list.pinnedEnd = archive;
    for (let i = 0; i < chats.length && chats[i].pinned; i++) list.pinnedEnd = rows[i];
  }
  list.refreshEdge?.();
  watchImages(list);
  reviveAnimations(list);
  if (restoreRows) restoreRows();
  else if (scroll.scrollTop !== top) scroll.scrollTop = top;
}

// 5.1.1 (2): the «Archivados» row over the chat list while the archive holds a chat, as in Telegram and the native
// designs: how many archived chats have news (grey when all of them are muted). Held (or its menu key), it offers to
// hide itself; the list's menu and «Lista de chats» show it again.
let archiveRowNode = null;
function archiveRow() {
  const summary = state.archiveSummary;
  if (!summary?.total || state.appearance?.presentation?.archive_row === false) return null;
  const count = summary.chats > 999 ? '999+' : String(summary.chats || '');
  const key = [state.account, state.language, count, !!summary.unmuted].join('|');
  if (archiveRowNode?.dataset.key === key) return archiveRowNode;
  const hold = holdContextMenu(() => sheet(t('Archivados'), [[t('Hide archived chats'), () => showArchiveRow(false)]]), 550);
  const spoken = summary.chats === 1 ? t('1 chat') : t('%d chats').replace('%d', String(summary.chats || 0));
  archiveRowNode = h('div', {class: 'row archive-row', role: 'button', tabindex: 0, 'data-key': key, ...hold.events,
    onclick: () => { if (!hold.fired) go('archived', {archived: null, search: ''}); },
    onkeydown: event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); go('archived', {archived: null, search: ''}); }
      else if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) {
        event.preventDefault(); sheet(t('Archivados'), [[t('Hide archived chats'), () => showArchiveRow(false)]]);
      }
    }},
    h('div', {class: 'avatar archive-avatar', 'aria-hidden': 'true'}, h('span', {}, '▤')),
    h('div', {class: 'body'}, h('div', {class: 'top'}, h('span', {class: 'name'}, t('Archivados'))),
      h('div', {class: 'bottom'}, h('span', {class: 'preview'}),
        summary.chats ? h('span', {class: summary.unmuted ? 'badge' : 'badge muted', 'aria-label': spoken}, count) : null)));
  return archiveRowNode;
}
function showArchiveRow(shown) {
  return saveLook({presentation_changes: {archive_row: shown}});
}

// global search (chats, people and messages on Telegram) -----------------------------
let globalTimer = null;
// The shell reports both product support and whether the native host is ready.
function availableDesigns(result) {
  return Array.isArray(result?.designs) ? result.designs.filter(d => d.available === true) : [];
}
function designMenu() {
  const account = state.account, revision = state.accountRevision;
  sheet(t('Diseños'), state.designChoices.map(d => [(d.id === 'web' ? '✓ ' : '') + t(d.name), async () => {
    if (d.id === 'web' || !await flushOpenDrafts()) return;
    await appearanceWrites;
    if (state.account !== account || state.accountRevision !== revision || state.locked) return;
    await attempt(() => api('design', {design:d.id}), designVisit);
  }]));
}

function chatsMenu() {
  actionSheet('chats', t('Chats'), [
    ['folders', t('Edit folders'), () => folderManager()],
    ['downloads', t('Descargas'), () => downloads.show()],
    ['contacts', t('Contactos'), () => go('contacts', { contacts: null, search: '' })],
    ['news', t('Noticias'), tgNews.open],
    ...(feature('stories') ? [['stories', t('Stories'), openStories]] : []),
    ...(feature('call_history') ? [['calls', t('Calls'), () => callsView(false)]] : []),
    ['saved', t('Saved Messages'), () => attempt(() => api('saved_messages'), (me) => openChat(me.id, true, { id: me.id, self:true, name: t('Saved Messages') }))],
    ['new_chat', t('Nuevo chat'), newChat],
    ['new_group', t('Nuevo grupo'), () => createCommunity(false)],
    ['new_channel', t('New channel'), () => createCommunity(true)],
    ['archive', t('Archivados'), () => go('archived', { archived: null, search: '' })],
    // 5.1.1 (2): the archive's row, hidden from its own menu, comes back from here (as in Telegram).
    ...(state.appearance?.presentation?.archive_row === false ? [['show_archive', t('Show archived chats'), () => showArchiveRow(true)]] : []),
    ...(WINDOW_CHAT === null && !state.designVisit && state.designChoices?.length > 1
      ? [['designs', t('Diseños'), designMenu]] : []),
    ['settings', t('Ajustes'), () => go('settings')],
    ...state.accounts.filter((item) => !item.current && item.label).map((item) =>
      ['accounts', accountMenuLabel(item,t('Usar') + ': ' + (item.alias || item.label)), () => switchAccount(item.key)]),
    ['add_account', t('Añadir cuenta'), async () => { if (await flushOpenDrafts()) await attempt(() => api('account.add')); }],
    ...appLifeItems().map((row, i) => [['reconnect','restart','quit'][i], ...row]),
  ]);
}

// Reconnect now, restart everything, quit (Android only: iOS apps may not quit themselves).
function appLifeItems() {
  return [
    [t('Reconnect'), reconnect],
    [t('Restart the app'), restartApp],
    PLATFORM === 'Android' ? [t('Quit Tg-As'), () => attempt(() => api('quit')), 'danger'] : null,
  ].filter(Boolean);
}
function reconnect() {
  state.connection = 'reconnecting'; updateStatus();
  attempt(() => api('reconnect'), (value) => { state.connection = value; updateStatus(); drawHeaderStatus(); });
}
async function restartApp() {
  if (!(await saveDraft())) return;
  state.locked = false;
  root.replaceChildren(h('div', { class: 'center' }, logo(), h('div', { class: 'spinner muted' }, t('Cargando...') + ' ')));
  try { await api('restart'); } catch (error) { /* the page reloads either way */ }
  setTimeout(() => location.reload(), 300);
}

function folderPin(chat, changes) {
  const revision = state.accountRevision;
  return attempt(() => api('folder_pin', {folder: chat.pinFolder, peer: chat.id, account: state.account, ...changes}),
    folders => { if (revision === state.accountRevision) { state.folders = folders; queueChatList(); } });
}

function pinMoves(chat) {
  if (!chat.pinned || (chat.kind === 'secret' && !state.settings.local_pins)) return [];
  return [[-1, 'Move pin up'], [1, 'Move pin down']].map(([direction, label]) =>
    [direction < 0 ? 'move_up' : 'move_down', t(label), () => chat.pinFolder != null ? folderPin(chat, {direction}) : attempt(() => api('move_pin', {peer: chat.id, direction, account: state.account}), async () => {
      if (chat.archived) await attempt(fetchArchived);
    })]);
}

// The preview stays inside the existing sheet and never opens a conversation.
// Keep message links, keyboards, view counters and players out of this surface.
function summaryText(text,formats,emojis) {
  const safe=(formats||[]).map(([a,b,k])=>[a,b, k==='pre'?'code':k==='quote'||k==='collapsed_quote'?'italic':k]);
  return formatText(text||'',safe,emojis||[],false);
}
function rowMedia(chat) {
  if(!chat.preview_thumb || !chat.preview_id || chat.protected || chat.kind==='secret')return null;
  const image=h('img',{class:'summary-photo',decoding:'async',loading:'lazy',alt:'',
    onerror:event=>{event.currentTarget.style.visibility='hidden';}});
  const url='/media?'+resourceAuth()+'&account_key='+encodeURIComponent(state.account)+'&peer='+chat.id+
    '&id='+chat.preview_id+'&thumb=1'+(chat.preview_revision?'&v='+encodeURIComponent(chat.preview_revision):'');
  return lazySrc(image,url);
}
function previewParts(chat) {
  const author=chat.out?t('Tu'):chat.author;
  const image=rowMedia(chat);
  return [author&&chat.preview?h('span',{class:'summary-author'},author+': '):null,image,
    ...summaryText(chat.preview,chat.preview_formats,chat.emojis)].filter(v=>v!=null);
}
async function peekChat(chat,panel) {
  if(!panel||chat.kind==='secret'||chat.protected||state.locked)return;
  const account=state.account, revision=state.accountRevision;
  const live=()=>panel===currentSheetPanel&&state.accountRevision===revision&&state.account===account&&!state.locked;
  const tail=h('div',{class:'chat-peek bubbles',inert:true});
  if (state.settings?.bubbles !== false && adaptiveIncoming(chat.id)) paintChatWallpaper(tail, chat.id);
  if(chat.preview)tail.append(h('div',{class:'msg'+(chat.out?' out':''),dir:'auto'},previewParts(chat)));
  panel.querySelector('h3')?.after(tail);
  try {
    const data=await api('telegram_panel',{page:'chat_preview',peer:chat.id,account,args:{}});
    if(!live()||!data?.messages?.length)return;
    const visible=data.messages.slice(-5).filter(m=>!m.protected);
    if(!visible.length)return;
    const nodes=visible.map(m=>{
      const text=m.visual?m.caption:m.text;
      const photo=m.visual&&m.id ? h('img',{alt:'',decoding:'async',class:'peek-photo',loading:'lazy',
        src:'/media?'+resourceAuth()+'&account_key='+encodeURIComponent(account)+'&peer='+chat.id+'&id='+m.id+'&thumb=1',
        onerror:event=>event.currentTarget.remove()}) : null;
      return h('div',{class:'msg'+(m.out?' out':'')+(m.service?' service':''),dir:'auto'},
        !m.out&&chat.kind==='group'?h('b',{},m.sender||''):null,photo,
        h('span',{class:'peek-text'},summaryText(text,m.formats,m.custom_emojis)),
        h('small',{},m.time||''));
    });
    if (bubbleTailsEnabled()) nodes.forEach((node,i) => shapeBubble(node,visible[i],visible[i-1],visible[i+1],isSavedChat(chat)));
    if(live()) tail.replaceChildren(...nodes);
  } catch(_) { /* The local last message is still useful offline. */ }
}
function accountMenuLabel(item,label) {
  const mode=state.appearance?.presentation?.account_menu_status||'badge';
  const picture=avatar(item.user_id||0,item.label||item.alias,'small',item.key);
  const title=h('span',{class:'account-menu-name',dir:'auto'},label);
  const row=h('span',{class:'account-menu-line'},picture,title);
  const until=Number(item.emoji_status_until||0)*1000;
  if(item.emoji_status && (!until||until>Date.now()) && mode!=='photo' && !state.locked) {
    if(mode==='badge') row.append(emojiStatusBadge(item.emoji_status));
    else {
      const account=state.account, revision=state.accountRevision;
      api('telegram_panel',{account,page:'account_emoji',args:{id:item.emoji_status}}).then(value=>{
        if(row.isConnected&&revision===state.accountRevision&&account===state.account&&!state.locked&&value?.emoji)
          title.append(' '+value.emoji);
      }).catch(()=>{});
    }
  }
  return row;
}

function chatMenu(chat) {
  const previous=currentSheetPanel;
  const read = chat.unread || chat.unread_mark;
  actionSheet('chat', nameWithStatus(chat.name, chat.emoji_status), [
    ['preview', t('Preview'), () => openChat(chat.id, true, chat, true)],
    ['select', t('Select'), () => toggleChatSelected(chat.id)],
    ['read', read ? t('Marcar como leido') : t('Marcar como no leido'), () => read
      ? attempt(() => api('mark_read_chat', { peer: chat.id }), queuedNote)
      : attempt(() => api('mark_unread', { peer: chat.id, unread: true }), queuedNote)],
    ['pin', chat.pinned ? t('Desfijar') : t('Fijar'), () => chat.pinFolder != null ? folderPin(chat, {pinned: !chat.pinned}) : attempt(() => api('pin_chat', { peer: chat.id, pinned: !chat.pinned }), queuedNote)],
    ['mute', chat.muted ? t('Activar sonido') : t('Silenciar'), () => muteSheet(chat)],
    ['notifications', t('Notifications'), () => chatNotifications(chat)],
    ['archive', chat.archived ? t('Desarchivar') : t('Archivar'), () => attempt(() => api('archive_chat', { peer: chat.id, archived: !chat.archived }), (result) => {
      queuedNote(result); if (state.view === 'archived') { state.archived = null; render(); }
    })],
    ['folder', t('Add to folder'), () => folderSheet([chat.id])],
    ...pinMoves(chat),
    ...chatTools(chat, false),
    ...leaveItems(chat, false),
  ]);
  if(currentSheetPanel!==previous) peekChat(chat,currentSheetPanel);
}

// Tools of a chat shared by the list menu and the in-chat ⋯ menu (desktop: chat_menus.in_chat_entries).
function shareChatWithTV(chat, topic, account) {
  const revision = state.accountRevision;
  const [toggle, allowed] = check(t('Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos'));
  const consent = chat.kind === 'channel' ? [] : [toggle];
  const [cardToggle, cardAllowed] = check(t('Contact card'));
  if (chat.kind === 'user' && !chat.self) consent.push(cardToggle);
  formSheet(t('Compartir con Apple TV'), [h('p', {}, topic ? chat.name + ' · ' + topic.title : chat.name), ...consent], t('Compartir'), async () => {
    if (state.locked || account !== state.account || revision !== state.accountRevision) return false;
    await attempt(() => api('tv_share', {peer: chat.id, account, topic_id: topic?.id ?? null, allow_replies: consent.length > 0 && allowed.checked, include_contact_card: cardAllowed.checked}));
  });
}

function chatTools(chat, inChat) {
  const dial = state.callsAvailable && feature('calls') && chat.kind === 'user' && !chat.self;
  const community = state.groupCallsAvailable && feature('calls') && (chat.kind === 'group' || chat.kind === 'channel');
  const isSecret = chat.kind === 'secret';
  const origin = inChat && isSavedChat(chat) && state.open?.bySource && state.open.savedFilter?.peer;
  return [
    dial ? ['call', t('Call'), () => nativeCallAction('start', {peer: chat.id})] : null,
    dial ? ['video', t('Video call'), () => nativeCallAction('start', {peer: chat.id, video: true})] : null,
    dial && state.groupCallsAvailable ? ['conference', t('Conference call'), () => groupCallAction('conference', {peer: chat.id})] : null,
    community ? ['group_call', t('Group call'), () => groupCallSheet(chat)] : null,
    chat.kind === 'user' && !chat.self && !chat.bot ? ['start_secret', '🔒 ' + t('Iniciar chat secreto'), () => startSecretChat(chat.id)] : null,
    isSecret ? ['secret_key', '🔒 ' + t('Clave de cifrado y autodestrucción'), () => secretChatSheet(chat)] : null,
    !isSecret ? ['export', t('Exportar chat'), () => chatExporter.open(chat.id)] : null,
    ['profile', t('Profile'), () => openProfile(chat)],
    ['search', t('Buscar en el chat'), async () => { if (!inChat) await openChat(chat.id, true, chat); searchInChat(); }],
    PLATFORM === 'iOS' && !isSecret ? ['tv', t('Mostrar en Apple TV'), () => shareChatWithTV(chat, null, state.account)] : null,
    PLATFORM === 'iOS' ? ['tv_disconnect', t('Desconectar Apple TV'), () => attempt(() => api('tv_disconnect'))] : null,
    ['media', t('Shared media'), () => openShared(chat, 'photos')],
    chat.forum ? ['forum_view', t('Forum view'),()=>telegramTools('forum_view',chat.id)] : null,
    !isSecret ? ['tools', t('Telegram tools'),()=>telegramTools('tools',chat.id,inChat?state.open?.topic?.id:null)] : null,
    !isSecret ? ['calendar', t('Media calendar'),()=>telegramTools('calendar',chat.id,inChat?state.open?.topic?.id:null,
      origin ? {saved_peer:origin} : {})] : null,
    chat.can_admin ? ['admin', t('Requests and recent actions'),()=>telegramTools('admin',chat.id)] : null,
    chat.can_view_stats && chat.id<=-1000000000000 ? ['stats', t('Statistics'),()=>telegramTools('stats',chat.id)] : null,
    chat.kind==='user' && !chat.self && !chat.bot ? ['shortcuts', t('Quick replies'),()=>telegramTools('shortcuts',chat.id)] : null,
    !isSecret ? [inChat ? 'pin' : 'pinned', t('Pinned messages'), () => pinnedList(chat)] : null,
    !isSecret ? ['scheduled', t(isSavedChat(chat) ? 'Reminders' : 'Scheduled messages'), () => scheduledList(chat)] : null,
    ['wallpaper', t('Chat background'), () => chatBackgroundMenu(chat)],
    !isSecret && inChat && feature('chat_translation') ? ['translate', (state.open && state.open.translate ? '✓ ' : '') + t('Automatic translation (Premium)'), translateChat] : null,
    ['new_window', t('Open chat in new window'), () => openChatWindow(chat)],
  ].filter(Boolean);
}

// Clear history, leave a group or channel, delete a chat (asks first).
function leaveItems(chat, inChat) {
  const after = (result) => { queuedNote(result); if (inChat) back(); };
  const items = [['clear', t('Clear history'), () => confirmThen(t('Clear history') + '?', () => attempt(() => api('clear_chat', { peer: chat.id }), (result) => {
    queuedNote(result); if (state.open && state.open.peer === chat.id) { state.open.messages = []; state.open.historyLoaded = true; drawMessages(true); }
  })), 'danger']];
  if (chat.kind === 'secret') items.push(['close_secret', t('Cerrar chat secreto'), () => confirmThen(t('Cerrar chat secreto') + ': ' + chat.name + '?',
    () => attempt(() => api('secret_discard', { peer: chat.id, delete_history: true }), after)), 'danger']);
  else if (chat.kind === 'channel' || chat.kind === 'group') items.push(['leave', t('Leave'), () => confirmThen(t('Leave') + ': ' + chat.name + '?',
    () => attempt(() => api('leave_chat', { peer: chat.id }), after)), 'danger']);
  else items.push(['delete', t('Delete chat'), () => confirmThen(t('Delete chat') + ': ' + chat.name + '?',
    () => attempt(() => api('delete_chat', { peer: chat.id }), after)), 'danger']);
  return items;
}

function startSecretChat(peer) {
  const revision = state.accountRevision;
  toast(t('Iniciando chat secreto...'));
  attempt(() => api('secret_start', { peer }), (chat) => {
    if (revision === state.accountRevision && !state.locked && chat && chat.id) openChat(chat.id, true, chat);
  });
}

function secretKeyGrid(rows) {
  if (!rows.length) return null;
  const grid = h('canvas', { width: 144, height: 144, 'aria-hidden': 'true',
    style: 'display:block;margin:6px auto;max-width:100%;height:auto' });
  const paint = grid.getContext('2d');
  if (!paint) return h('pre', { dir: 'ltr' }, rows.join('\n'));
  const colors = { '□': '#ffffff', '▤': '#d5e6f3', '▦': '#2d5775', '■': '#2f99c9' };
  rows.forEach((row, y) => Array.from(row).forEach((cell, x) => {
    paint.fillStyle = colors[cell];
    paint.fillRect(x * 12, y * 12, 12, 12);
  }));
  return grid;
}

function secretChatSheet(chat) {
  const revision = state.accountRevision;
  attempt(() => api('secret_info', { peer: chat.id }), (info) => {
    if (revision !== state.accountRevision) return;
    const layer = document.getElementById('sheet-layer');
    const emojis = (info.emojis || '').split(' ').join('  ') || '🔒';
    const grid = secretKeyGrid(info.grid || []);
    let confirmedTtl = Number(info.ttl) || 0;
    const ttlValues = [...new Set([...info.ttl_choices, confirmedTtl])].sort((a, b) => a - b);
    const ttlLabel = (seconds) => {
      if (!seconds) return t('Desactivado');
      const [size, unit] = [[604800, 'week'], [86400, 'day'], [3600, 'hour'], [60, 'minute'], [1, 'second']]
        .find(([size]) => seconds % size === 0);
      return new Intl.NumberFormat(state.language || 'en', {style: 'unit', unit}).format(seconds / size);
    };
    const ttlSelect = h('select', { onchange: async (event) => {
      const select = event.target;
      const seconds = Number(select.value);
      select.disabled = true;
      try {
        const result = await attempt(() => api('secret_ttl', { peer: chat.id, seconds }));
        if (result) {
          confirmedTtl = Number(result.ttl) || 0;
          if (![...select.options].some((option) => Number(option.value) === confirmedTtl)) {
            select.append(h('option', { value: confirmedTtl }, ttlLabel(confirmedTtl)));
          }
          toast(t('Temporizador de autodestrucción (TTL)') + ': ' + ttlLabel(confirmedTtl));
        }
        select.value = String(confirmedTtl);
      } finally {
        select.disabled = false;
      }
    } }, ttlValues.map((seconds) => h('option', { value: seconds, selected: confirmedTtl === seconds }, ttlLabel(seconds))));
    const close = () => closeSheet();
    layer.replaceChildren(h('div', { class: 'sheet tall', onclick: (event) => event.stopPropagation() },
      h('h3', {}, '🔒 ' + (chat.name || t('Cifrado de extremo a extremo'))),
      h('div', { class: 'muted small' }, t('Cifrado de extremo a extremo') + (info.layer ? ' · MTProto ' + info.layer : '')),
      h('div', { dir: 'ltr', style: 'font-size:1.6em;text-align:center;margin:8px 0;letter-spacing:4px' }, emojis),
      grid,
      info.hex ? h('div', { class: 'muted small', style: 'word-break:break-all;text-align:center;margin:4px 0' }, 'HEX · ', h('bdi', { dir: 'ltr' }, info.hex)) :
        info.state === 'active' ? h('div', { class: 'muted small' }, 'HEX · ', t('Unavailable')) : null,
      grid ? h('div', { class: 'muted small', style: 'margin:6px 0' },
        t('Si estos 5 emojis y la cuadrícula coinciden con los del teléfono de {name}, el cifrado de extremo a extremo está garantizado.',
          {name: info.user_name || t('tu contacto')})) : null,
      labelled(t('Temporizador de autodestrucción (TTL)'), ttlSelect),
      h('button', { class: 'item', onclick: () => attempt(() => api('secret_rekey', { peer: chat.id }), () => { close(); toast(t('Rotación de clave solicitada (PFS).')); }) }, t('Rotar clave ahora (PFS)')),
      h('button', { class: 'item', onclick: () => attempt(() => api('secret_screenshot', { peer: chat.id }), () => { close(); toast(t('Enviado.')); }) }, t('Enviar aviso de captura de pantalla')),
      h('button', { class: 'item danger', onclick: () => { close(); confirmThen(t('Cerrar chat secreto') + ': ' + chat.name + '?',
        () => attempt(() => api('secret_discard', { peer: chat.id, delete_history: true }), () => { if (state.open && state.open.peer === chat.id) back(); })); } }, t('Cerrar chat secreto')),
      h('button', { class: 'item', onclick: close }, t('Cancelar'))));
    activateSheet(layer);
    layer.onclick = close;
  });
}

// Mute for a while or until turned back on (desktop: Mute menu with a duration).
function muteSheet(chat, done) {
  const finish = (muted) => (result) => { chat.muted = muted; queuedNote(result); if (done) done(); drawChatList(); };
  if (chat.muted) return attempt(() => api('mute_chat', { peer: chat.id, muted: false }), finish(false));
  const mute = (duration) => attempt(() => api('mute_chat', { peer: chat.id, muted: true, duration }), finish(true));
  sheet(t('Silenciar') + ': ' + chat.name, [
    [t('For 1 hour'), () => mute(3600)], [t('For 8 hours'), () => mute(8 * 3600)], [t('For 1 day'), () => mute(86400)],
    [t('For 7 days'), () => mute(7 * 86400)], [t('Forever'), () => mute(null)],
  ]);
}

// Telegram folders: add or remove one chat, or add the selected chats.
function folderSheet(peers, done) {
  const revision = state.accountRevision, account = state.account;
  attempt(() => fetchFolders(true), (folders) => {
    if (!folders || revision !== state.accountRevision) return;
    if (!folders.length) { folderManager(); return; }
    sheet(t('Add to folder'), folders.map((folder) => {
      const inside = peers.length === 1 && folder.chats.includes(peers[0]);
      return [(inside ? '✓ ' : '') + folder.title, () => attempt(() => peers.length === 1
        ? api('folder_membership', { account, folder: folder.id, peer: peers[0], include: !inside })
        : api('chats_batch', { peers, action: 'folder', value: folder.id, account }), (result) => {
        if (revision !== state.accountRevision) return;
        if (Array.isArray(result)) state.folders = result;
        drawFolderTabs(); drawChatList(); toast(t('Saved.')); if (done) done();
      })];
    }));
  });
}

// Pinned messages of a chat: tap one to go to it.
async function pinnedList(chat, thread_root) {
  const revision = state.accountRevision;
  const list = await attempt(() => api('pinned', {peer: chat.id, thread_root}));
  if (!list || revision !== state.accountRevision || state.locked) return;
  if (!list.length) { toast(t('Sin resultados.')); return; }
  sheet(t('Pinned messages'), list.map((message) => [((message.visual ? message.caption : message.text) || message.kind || '').replace(/\s+/g, ' ').slice(0, 90) || '…',
    async () => { if (!state.open || state.open.peer !== chat.id) await openChat(chat.id, true, chat); jumpTo(message.id); }]));
}

function isSavedChat(chat) {
  return !!chat && (chat.self || chat.is_self || (chat.id === state.open?.peer && state.open?.isSelf));
}

// Scheduled messages use their own id space. A new note never replaces the
// existing composer draft when opened from the Reminders list.
async function scheduledList(chat, thread_root) {
  const revision = state.accountRevision, saved = !thread_root && isSavedChat(chat);
  const valid = () => revision === state.accountRevision && !state.locked;
  const list = await attempt(() => api('scheduled', {peer: chat.id, thread_root}));
  if (!list || !valid()) return;
  if (!saved && !list.length) { toast(t('No scheduled messages.')); return; }
  const when = seconds => seconds ? new Date(seconds * 1000).toLocaleString(state.language || undefined, {dateStyle:'short', timeStyle:'short'}) : '';
  const title = m => [m.sender_name, m.when_online ? t('Send when online') : when(m.scheduled)].filter(Boolean).join(' · ');
  const target = state.open;
  const canEdit = () => valid() && target && target === state.open && target.peer === chat.id &&
    (target.thread?.root ?? null) === (thread_root ?? null) && !state.editing && !target.sending && !state.uploading;
  const reschedule = message => {
    if (!valid()) return;
    const min = new Date(Date.now() + 60000);
    const prior = message.when_online || !message.scheduled ? Date.now() + 3600000 : message.scheduled * 1000;
    const input = dateInput(new Date(Math.max(prior, Date.now() + 120000)), min);
    let busy = false;
    formSheet(t('Schedule message'), [input], t('Guardar'), async () => {
      if (busy || !valid() || !input.reportValidity()) return false;
      busy = true;
      // Leave text, formatting and custom emoji untouched on a time-only edit.
      const result = await attempt(() => api('scheduled_edit', {peer:chat.id, id:message.id, schedule:input.value}));
      busy = false;
      if (result === undefined) return false;
      if (valid() && input.isConnected && currentSheetPanel?.contains(input)) scheduledList(chat, thread_root);
    });
  };
  const items = list.map(message => [title(message) + ' · ' + ((message.visual ? message.caption : message.text) || message.kind || '').replace(/\s+/g, ' ').slice(0, 70),
    () => {
      const act = send_now => valid() && attempt(() => api('scheduled_action', {peer:chat.id, id:message.id, send_now}), () => {
        if (!valid()) return;
        toast(t(send_now ? 'Enviado.' : 'Saved.'));
        if (saved) scheduledList(chat);
      });
      if (!valid()) return;
      sheet(title(message), [
        [t('Send now'), () => act(true)],
        ...(message.words != null && message.scheduled && canEdit() ? [[t('Editar'), () => {
          if (canEdit()) beginMessageEdit({...message, edit_text:message.words, edit_until:null,
            editSchedule:message.when_online ? 'online' : new Date(message.scheduled * 1000).toISOString()});
        }]] : []),
        [t('Schedule message'), () => reschedule(message)],
        [t('Delete'), () => confirmThen(t('Delete') + '?', () => act(false)), 'danger'],
      ]);
    }]);
  if (saved) items.unshift([t('Create a reminder'), () => {
    if (!valid()) return;
    const note = h('textarea', {rows:3, maxlength:4096, placeholder:t('Escribe un mensaje')});
    reminderSheet(null, options => api('note_reminder', {account:state.account, peer:chat.id, text:note.value, ...options}), note,
      () => { if (valid()) scheduledList(chat); });
  }]);
  sheet(saved ? t('Reminders') + (!list.length ? ' · ' + t('No reminders yet.') : '') : t('Scheduled messages'), items);
}

// Selecting several chats in the list (desktop: Select, then the selection's Actions).
function toggleChatSelected(id) {
  if (!state.chatSelection) state.chatSelection = new Set();
  if (state.chatSelection.has(id)) state.chatSelection.delete(id); else state.chatSelection.add(id);
  if (!state.chatSelection.size) state.chatSelection = null;
  drawChatSelection(); drawChatList();
}
function drawChatSelection() {
  const bar = document.getElementById('chat-selection-bar');
  if (!bar) return;
  if (!state.chatSelection) { bar.hidden = true; bar.replaceChildren(); return; }
  const clear = () => { state.chatSelection = null; drawChatSelection(); drawChatList(); };
  const actions = button(t('Actions'), () => chatSelectionMenu(clear), 'primary');
  actions.disabled = !state.chatSelection.size;
  bar.replaceChildren(h('span', { class: 'count' }, t('Selected') + ': ' + state.chatSelection.size),
    bulkButtons(() => { state.chatSelection = new Set(state.visibleChats || []); drawChatSelection(); drawChatList(); }, clear),
    actions, symbolButton('x', t('Cancelar'), clear));
  bar.hidden = false;
}
function chatSelectionMenu(clear) {
  const peers = [...state.chatSelection];
  const run = (action, value = true) => attempt(() => api('chats_batch', { peers, action, value, account: state.account }), () => {
    toast(t('Saved.')); clear();
    if (state.view === 'archived') { state.archived = null; render(); }
  });
  actionSheet('chat_selection', t('Selected') + ': ' + peers.length, [
    ['select_all', t('Select all'), () => { state.chatSelection = new Set(state.visibleChats || peers); drawChatSelection(); drawChatList(); }],
    ['archive', t('Archivar'), () => run('archive', true)], ['unarchive', t('Desarchivar'), () => run('archive', false)],
    ['mute', t('Silenciar'), () => run('mute', true)], ['unmute', t('Activar sonido'), () => run('mute', false)],
    ['read', t('Marcar como leido'), () => run('read', true)], ['unread', t('Marcar como no leido'), () => run('read', false)],
    ['pin', t('Fijar'), () => run('pin', true)], ['unpin', t('Desfijar'), () => run('pin', false)],
    ['folder', t('Add to folder'), () => folderSheet(peers, clear)],
    ['delete', t('Delete chat'), () => confirmThen(t('Delete chat') + ' (' + peers.length + ')?', () => run('delete')), 'danger'],
  ]);
}
const queuedNote = (result) => {
  if (result && result.queued) toast(t('Accion guardada; se enviara al volver la conexion.'));
  // Apply Telegram's answer at once: own edits do not always come back as updates.
  const message = result && result.message;
  if (message && state.open) EVENTS.edit({ peer: state.open.peer, message });
};

async function flushOpenDrafts() {
  const account = state.account;
  const results = await Promise.all([saveDraft(), ...state.windows.filter(win => win.opened && win.draftReady)
    .map(win => saveWindowDraft(win))]);
  return state.account === account && results.every(Boolean);
}

async function switchAccount(key) {
  if (!(await flushOpenDrafts())) return;
  state.open = null; state.chats = []; state.view = 'chats';
  render();
  await attempt(() => api('account.select', { key }));
}

// conversation --------------------------------------------------------------------
async function openChat(peer, navigate = true, known = null, preview = false, newsSource = null, jumpFromSaved = false) {
  if (known?.forum) return openForumList(known, navigate);
  const account = state.account;
  const request = startPaneRequest(), revision = state.accountRevision;
  if (closingPane) await closingPane;
  const current = () => revision === state.accountRevision && account === state.account && request === state.openRequest && !state.locked && !unavailableWindow() && (!newsSource || newsSource.active());
  rememberChatPlace();
  if (state.open && !(await saveDraft())) return;
  if (!current()) return;
  // The fresh history event can arrive before the request returns its cached page.
  state.pendingPane = state.view;
  const previousDraft = state.drafts[peer];
  const pending = state.openingChat = {account, peer, revision, changes:new Map()};
  let data, bySource = false;
  try {
    data = await api('open', {peer, read: !preview, window: WINDOW_CHAT === peer, account}, newsSource?.signal);
    if (!data || !current()) return;
    if (!data.forum && (!Array.isArray(data.messages) || !Array.isArray(data.outbox?.items)))
      throw new Error(t('Reconnecting…'));
    const chat = data.chat || state.chats.find(row=>row.id === peer);
    if (chat?.self || chat?.is_self || known?.self || data.is_self)
      bySource = (await api('saved_view', {account}).catch(()=>false)) === true;
  }
  catch (error) { if (current()) toast(error.message, 'error'); return; }
  finally { if (state.openingChat === pending) state.openingChat = state.pendingPane = null; }
  if (!data || !current()) return;
  if (data.forum) return openForumList(data.chat, navigate, '', !navigate && sectionView());
  mergePage(data, pending);
  const found = data.chat || state.chats.find((item) => item.id === peer) || known || {id:peer, name:String(peer)};
  const isSelf = !!(found.self || found.is_self || known?.self || data.is_self);
  state.open = { peer, chat: found, isSelf, canSend:data.can_send,
    canJoin:data.can_join, preferredSaved:bySource, bySource:bySource && !jumpFromSaved,
    messages: data.messages, historyLoaded: !!pending.history || data.messages.length > 0, historyFailed: pending.historyFailed,
    outbox: data.outbox.items.filter(item => item.thread_root == null), loadingOlder: false, done: false,
    status: pending.header?.status || '', typing: '', preview,
    // Automatic translation kept for this account and chat (shown from the saved translations).
    translate: data.translate || null, translated: data.translated || {}, translating: new Set(), originals: new Set() };
  state.selection = null;
  // On wide screens the list stays; opening another chat replaces the open one.
  if (navigate && WIDE() && state.view === 'chat') navigate = false;
  state.reply = state.editing = null;
  if (state.drafts[peer] === previousDraft && !draftWrites.has(draftKey(peer)) &&
      !failedDraftWrites.has(draftKey(peer))) state.drafts[peer] = data.draft;
  adoptUnread(state.open, data);
  if (navigate) go('chat'); else render();
  if (state.open && state.open.translate) translatePending();
  return state.open;
}

// Back from the background or a lost connection: the open chat catches up where it is. Opening it again
// would rebuild it at the newest message, dropping the place of someone reading back and the older pages.
async function refreshOpenChat(open) {
  const account = state.account, revision = state.accountRevision;
  if (!(await saveDraft()) || state.open !== open || state.openingChat || revision !== state.accountRevision) return;
  const previousDraft = state.drafts[open.peer];
  const pending = state.openingChat = {account, peer:open.peer, revision, refresh:true, changes:new Map()};
  let data;
  try {
    data = await api('open', {peer:open.peer, read:!open.preview, account, window:WINDOW_CHAT === open.peer});
    if (state.openingChat !== pending) return;
  } catch { return; }  // what is shown stays; the event stream brings the rest
  finally { if (state.openingChat === pending) state.openingChat = null; }
  if (state.open !== open || account !== state.account || revision !== state.accountRevision || state.locked || !data) return;
  if (data.forum) { await openForumList(data.chat, false); return; }
  if (!Array.isArray(data.messages) || !Array.isArray(data.outbox?.items)) return;
  mergePage(data, pending);
  if (typeof data.can_send === 'boolean') open.canSend = data.can_send;
  if (data.chat) Object.assign(open.chat, data.chat);
  syncAuthor(open.chat);
  open.outbox = (data.outbox?.items || []).filter(item => item.thread_root == null);
  drawOutbox();
  const key = draftKey(open.peer), field = document.getElementById('field');
  if (state.drafts[open.peer] === previousDraft && !draftWrites.has(key) &&
      !failedDraftWrites.has(key) && !state.editing && !open.sending) {
    state.drafts[open.peer] = data.draft;
    // A draft changed on another device meanwhile (its event was missed while disconnected).
    if (field && document.activeElement !== field && field.value !== (data.draft?.text || '')) restoreComposer(field, data.draft);
  }
  // An empty cache is not a successful load. A live history already updated
  // this pane, including any scroll decisions taken since then.
  if (!pending.history && data.messages.length)
    receiveOpenHistory(open, {...data, first_unread: null, unread_above: false});
}

// The open chat's newest page (EVENTS.history).
function receiveOpenHistory(open, update) {
  const {messages, translate, translated} = update;
  if (open.translate) {
    const previous = new Map(open.messages.map((message) => [message.id, translationText(message)]));
    for (const message of messages) {
      if (previous.get(message.id) !== translationText(message)) delete open.translated[message.id];
    }
    if (open.translate === translate) Object.assign(open.translated, translated);
  }
  open.historyFailed = '';
  const scroll = document.getElementById('scroll');
  if (open.wantsLatest) {
    // The newest messages, asked for after reading an old stretch: nothing of before stays.
    open.wantsLatest = false; open.detached = false; open.done = false; open.olderFailed = false;
    open.messages = messages; open.historyLoaded = true;
    drawMessages(true);
    return;
  }
  adoptUnread(open, update);
  // Reading the messages around an old one: they stay until the newest are asked for.
  if (open.detached) { open.historyLoaded = true; updateDownButton(); return; }
  const atEnd = !scroll || nearBottom(scroll) || Date.now() < (open.stickUntil || 0) || !open.historyLoaded;
  const oldest = messages.length ? messages[0].id : null;
  const last = open.messages.length ? open.messages[open.messages.length - 1].id : null;
  if (!atEnd && oldest !== null && last !== null && oldest > last && !messages.some(item => item.id === last)) {
    // 5.1: the newest page no longer meets what is loaded (the app slept, the connection dropped).
    // Someone reading back keeps their place and reads on into the missing messages (newer).
    open.detached = true; open.historyLoaded = true; updateDownButton();
    return;
  }
  if (!atEnd && oldest !== null) {
    // Someone reading further up keeps their place and the older pages already loaded.
    open.messages = [...open.messages.filter((item) => item.id < oldest), ...messages];
  } else {
    open.messages = messages;
    open.done = false;
  }
  open.historyLoaded = true;
  const placing = open.firstUnread != null && !open.unreadPlaced;
  drawMessages(atEnd && !placing);
  if (placing) placeUnread(open);
}

// 5.1: where reading stopped (the core's open, history and unread answers): «Unread messages» above the
// first unread message, and the chat opens there instead of at the newest one, as in Telegram.
function adoptUnread(open, data) {
  if (!open || open.thread || open.unreadPlaced || !data) return;
  if (data.unread_above && open.firstUnread == null) { openAtUnread(open); return; }
  const first = data.first_unread;
  if (first != null && open.messages.some(item => item.id === first)) open.firstUnread = first;
}
// The unread messages begin before the newest page: the page where reading stopped takes its place,
// its newer messages come with «newer» while reading down.
async function openAtUnread(open) {
  if (open.unreadAsked) return;
  open.unreadAsked = true;
  const account = state.account, revision = state.accountRevision;
  let page;
  try { page = await api('unread', {peer: open.peer, account}); } catch { return; }
  if (state.open !== open || account !== state.account || revision !== state.accountRevision || state.locked ||
      open.unreadPlaced || open.moved || open.jumpRequest || open.wantsLatest) return;
  const first = page.first_unread;
  if (first == null || !page.messages.some(item => item.id === first)) return;
  open.messages = page.messages; open.done = false; open.olderFailed = false; open.historyLoaded = true;
  open.detached = !!page.more;
  if (open.translate === page.translate && open.translated) Object.assign(open.translated, page.translated);
  open.firstUnread = first;
  drawMessages(false);
  placeUnread(open);
}
// Show «Unread messages» near the top, with the newest message read just above it.
function placeUnread(open) {
  const scroll = document.getElementById('scroll'), mark = document.getElementById('unread-separator');
  if (state.open !== open || !scroll || !mark || open.unreadPlaced) return;
  open.unreadPlaced = true;
  open.stickUntil = 0;
  const offset = mark.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
  scroll.scrollTop = Math.max(0, scroll.scrollTop + offset - Math.min(scroll.clientHeight * .25, 80));
  updateDownButton();
}
// Read on from an old stretch (a jump, the unread page): the page after the last message loaded.
function loadNewer(open = state.open) {
  if (!open || !open.detached || open.thread || open.newerRequest || open.wantsLatest || !open.messages.length ||
      state.connection === 'offline' || Date.now() < (open.newerRetryAt || 0)) return;
  const account = state.account, revision = state.accountRevision;
  const cursor = open.messages[open.messages.length - 1].id;
  const token = open.newerToken = {};
  const active = () => state.open === open && account === state.account && revision === state.accountRevision &&
    !state.locked && open.detached && !open.wantsLatest && open.newerToken === token &&
    open.messages[open.messages.length - 1]?.id === cursor;
  open.newerRequest = (async () => {
    try {
      const page = await api('newer', {peer: open.peer, after: cursor, account});
      if (!active()) return;
      const known = new Set(open.messages.map(item => item.id));
      const fresh = page.messages.filter(item => !known.has(item.id));
      if (fresh.length) open.messages = [...open.messages, ...fresh];
      if (open.translate === page.translate && open.translated) Object.assign(open.translated, page.translated);
      if (!page.more) open.detached = false;
      open.newerRetryAt = 0;
      drawMessages(false);
      updateDownButton();
    } catch {
      if (active()) open.newerRetryAt = Date.now() + 3000;  // offline or slow: the next scroll tries again a little later
    } finally { if (open.newerToken === token) open.newerRequest = null; }
  })();
}
// Back to the newest messages after reading an old stretch. The core answers with what it keeps and reads
// the newest again: its «history» then replaces everything (none comes when they already end at the newest).
async function showLatest(open = state.open) {
  if (!open || open.thread || open.wantsLatest) return;
  if (!open.detached) { const box = document.getElementById('scroll'); if (box) box.scrollTop = box.scrollHeight; return; }
  const account = state.account, revision = state.accountRevision;
  open.wantsLatest = open.fetchingLatest = true;
  updateDownButton();
  let data;
  try { data = await api('open', {peer: open.peer, read: !open.preview, account:state.account}); }
  catch (error) {
    if (state.open === open) { open.wantsLatest = false; toast(error.message, 'error'); }
    return;
  } finally {
    open.fetchingLatest = false;
    if (state.open === open) updateDownButton();
  }
  if (state.open !== open || account !== state.account || revision !== state.accountRevision || !open.wantsLatest) return;
  open.detached = false; open.done = false; open.olderFailed = false;
  open.jumpRequest = (open.jumpRequest || 0) + 1;
  if (data?.messages?.length) open.messages = data.messages;
  drawMessages(true);
  updateDownButton();
  // A «history» in the next seconds is still the newest page: it replaces these.
  setTimeout(() => { if (state.open === open) open.wantsLatest = false; }, 6000);
}

const draftWrites = new Map();
const failedDraftWrites = new Set();
const draftSends = new Set();
const composerPeer = (open = state.open) => open.thread ? open.peer + '/' + open.thread.root : open.peer;
const sendDestination = (open = state.open) => ({
  peer: open.peer, account: state.account, thread_root: open.thread?.root, topic_id: open.topic?.id, reply_to: state.reply?.id ?? null,
});
function consumeReply(open, id) {
  if (id !== null && state.open === open && state.reply?.id === id) {
    state.reply = null;
    drawContext();
    saveDraft();
  }
}
const draftKey = (peer) => state.account + ':' + peer;
const emptyDraft = () => ({text: '', formats: [], custom: [], files: [], reply: null});
const codePointOffset = (text, index) => [...text.slice(0, index)].length;

function draftContents(peer, text) {
  const formats = (state.formats[peer] || []).map(({start, end, style, argument}) =>
    [codePointOffset(text, start), codePointOffset(text, end), style, argument || '']);
  let cursor = 0;
  const custom = [];
  for (const [id, alt, offset] of state.customEmoji[peer] || []) {
    const at = offset ?? text.indexOf(alt, cursor);
    if (at < 0 || !alt || text.slice(at, at + alt.length) !== alt) continue;
    custom.push([codePointOffset(text, at), codePointOffset(text, at + alt.length), id, alt]);
    cursor = at + alt.length;
  }
  custom.sort((left, right) => left[0] - right[0]);
  return { text, formats, custom, reply: state.reply?.id || null,
    files: state.attachments.map(file => file.key),
    ...(state.attachments.length ? {photo_quality: selectedPhotoQuality(state)} : {}) };
}

function updateDraftEmoji(peer, text, inserted) {
  const previous = state.editing?.currentText ?? state.drafts[peer]?.text ?? '';
  if (state.editing) state.editing.currentText = text;
  let prefix = 0, oldEnd = previous.length, newEnd = text.length;
  while (prefix < oldEnd && prefix < newEnd && previous[prefix] === text[prefix]) prefix++;
  while (oldEnd > prefix && newEnd > prefix && previous[oldEnd - 1] === text[newEnd - 1]) {
    oldEnd--; newEnd--;
  }
  const emojis = (state.customEmoji[peer] || []).flatMap(([id, alt, at]) => {
    if (at == null || at + alt.length <= prefix) return [[id, alt, at]];
    return at >= oldEnd ? [[id, alt, at + newEnd - oldEnd]] : [];
  });
  if (inserted) emojis.push(inserted);
  state.customEmoji[peer] = emojis;
}

function insertDraftEmoji(field, item) {
  if (!field) return;
  const at = field.selectionStart;
  field.setRangeText(item.emoji, at, field.selectionEnd, 'end');
  field.dispatchEvent(new CustomEvent('input', {detail: {emoji: [item.id, item.emoji, at]}}));
}

function draftSpans(record) {
  if (!record.formats.length) return [];
  const chars = [...record.text];
  const offset = index => chars.slice(0, index).join('').length;
  return record.formats.map(([start, end, style, argument]) =>
    ({start: offset(start), end: offset(end), style, argument, text: chars.slice(start, end).join('')}));
}

function restoreComposer(field, record) {
  if (!field || !state.open) return;
  record = record || emptyDraft();
  if (record.unsupported && !field.dataset.protectedDraft)
    toast(t('Unsupported draft. Changes stay on this device.'));
  if (record.unsupported) field.dataset.protectedDraft='1';
  else if (field.dataset) delete field.dataset.protectedDraft;
  const peer = composerPeer();
  const chars = record.custom.length ? [...record.text] : [];
  const offset = (index) => chars.slice(0, index).join('').length;
  if (field.value !== record.text) field.value = record.text;
  if (state.editing) state.editing.currentText = record.text;
  resizeComposer(field);
  state.formats[peer] = draftSpans(record);
  state.customEmoji[peer] = record.custom.map(([start, , id, alt]) => [id, alt, offset(start)]);
  state.reply = record.reply ? state.open.messages.find(item => item.id === record.reply) ||
    {id: record.reply, sender: '', text: t('Mensaje')} : null;
  state.photo_quality = selectedPhotoQuality(record);
  state.attachments = record.files.map(file => typeof file === 'string'
    ? {key: file, name: file.slice(file.indexOf('-') + 1), size: 0} : file);
  drawContext(); drawAttachments(); drawFormatPreview();
}

function saveDraft() {
  const field = document.getElementById('field');
  if (!state.open || !field || state.editing || state.open.sending) return Promise.resolve(true);
  const open = state.open, peer = composerPeer(open);
  const record = {...draftContents(peer, field.value), files: [...state.attachments]};
  return writeDraft(peer, record, {peer: open.peer, thread_root: open.thread?.root, window_peer: WINDOW_CHAT});
}

function writeDraft(peer, record, destination, sourceWindow = null) {
  const account = state.account, key = draftKey(peer);
  if (draftSends.has(key)) return Promise.resolve(false);
  const current = state.drafts[peer];
  const payload = {...record, files: record.files.map(file => file.key || file)};
  const known = current && {...current, files: current.files.map(file => file.key || file)};
  const previous = draftWrites.get(key);
  if (!failedDraftWrites.has(key) && known && JSON.stringify(known) === JSON.stringify(payload)) return previous || Promise.resolve(true);
  if (!known && !record.text && !record.files.length && !record.reply) return Promise.resolve(true);
  state.drafts[peer] = record;
  if (!destination.thread_root) {
    queueChatList();
    for (const win of state.windows) if (win.peer === peer && win !== sourceWindow && !win.sending) restoreWindowDraft(win, record);
    if (sourceWindow && state.open?.peer === peer && !state.open.thread && !state.editing && !state.open.sending) {
      restoreComposer(document.getElementById('field'), record);
    }
  }
  const write = (previous || Promise.resolve()).then(async () => {
    try {
      await api('draft', {account, ...destination, ...payload});
      failedDraftWrites.delete(key);
      return true;
    } catch (error) {
      if (state.account === account && draftWrites.get(key) === write) {
        failedDraftWrites.add(key);
        toast(error.message, 'error');
      }
      return false;
    }
  }).finally(() => { if (draftWrites.get(key) === write) draftWrites.delete(key); });
  draftWrites.set(key, write);
  return write;
}

function newChat() {
  promptThen(t('Nuevo chat'), { value: '@', note: t('Introduce un @usuario o telefono internacional.') }, (value) => {
    if (!value || value.trim() === '@') return false;
    const revision = state.accountRevision;
    attempt(() => api('resolve', { value: value.trim() }), (chat) => {
      if (revision === state.accountRevision && !state.locked) openChat(chat.id, true, chat);
    });
  });
}

// Saved Messages always navigates inside the self chat. The source peer is only a filter.
function savedHeader(open) {
  const title = open.chat.name || t('Saved Messages');
  return h('div', {class:'title with-avatar saved-header'},
    h('button', {class:'saved-avatar', 'aria-label':t('Profile'), onclick:()=>openProfile(open.chat)},
      avatar(open.peer, title, 'small')),
    h('button', {class:'names saved-switch', 'aria-label':title, onclick:()=>showSaved(open, !open.bySource)},
      h('span', {class:'name', dir:'auto'}, title), h('span', {class:'sub', id:'chat-status'})));
}

function showSaved(open, chats, search = false) {
  const panel = document.getElementById('saved-browser'), scroll = document.getElementById('scroll');
  if (state.open !== open || !panel || state.locked) return;
  if (chats && panel.hidden && scroll) {
    open.savedPlace = {top:scroll.scrollTop, end:scroll.scrollHeight-scroll.scrollTop-scroll.clientHeight <= 4};
    document.getElementById('field')?.blur();
  }
  open.bySource = chats;
  panel.hidden = !chats;
  document.querySelector('.saved-switch')?.setAttribute('title', chats ? t('View as Messages') : t('View as Chats'));
  if (!chats) {
    panel.replaceChildren();
    panel.refreshSaved = null;
    if (scroll && open.savedPlace) scroll.scrollTop = open.savedPlace.end ? scroll.scrollHeight : open.savedPlace.top;
    open.savedPlace = null;
    open.savedFilter = null;
    return;
  }
  if (search) open.savedFilter = {all:true};
  savedBrowser(panel, open);
  if (search) panel.querySelector('input')?.focus();
}

function savedMenu(open) {
  const account = state.account, revision = state.accountRevision;
  const current = () => state.open === open && !state.locked && revision === state.accountRevision;
  const option = (chats, title) => [chats ? 'as_chats' : 'as_messages', (open.preferredSaved === chats ? '✓ ' : '') + title, async () => {
    if (!current() || open.savingView) return;
    open.savingView = true;
    try {
      const mode = await api('saved_view', {account, chats});
      if (current()) {
        open.preferredSaved = mode;
        if (mode) open.savedFilter = null;
        showSaved(open, mode);
      }
    } catch (error) { if (current()) toast(error.message, 'error'); }
    finally { open.savingView = false; }
  }];
  return [option(false,t('View as Messages')), option(true,t('View as Chats')),
    ['search_tags', t('Search Saved Messages'), () => { if (current()) showSaved(open, true, true); }]];
}

function savedChanged() {
  const active = document.querySelector('.saved-browser:not([hidden])');
  active?.refreshSaved?.();
  const open = state.open;
  if (!open?.tagTitles || !isSavedChat(open.chat)) return;
  clearTimeout(open.tagTimer);
  open.tagTimer = setTimeout(()=>loadSavedTitles(open), 220);
}

async function loadSavedTitles(open) {
  const revision = state.accountRevision;
  if (state.open !== open || state.locked || !showsChat()) return;
  const ticket = open.tagRequest = (open.tagRequest || 0)+1;
  const data = await api('saved_tags', {account:state.account}).catch(()=>null);
  if (open.tagRequest !== ticket) return;
  if (!data || state.open !== open || revision !== state.accountRevision || state.locked) return;
  open.tagTitles = new Map(data.tags.map(row=>[row.value,row.title]));
  document.querySelectorAll('#messages [data-saved-tag]').forEach(node=>{
    node.textContent = open.tagTitles.get(node.dataset.savedTag) || '';
  });
}

function savedTagChip(value, title, action, on = false) {
  return h('button', {class:'saved-chip', type:'button', 'aria-pressed':String(on), onclick:action},
    reactionEmoji(value), title ? h('span', {dir:'auto'}, title) : null);
}

function editSavedTitle(tag, current, refresh) {
  const input = h('input', {type:'text', 'aria-label':t('Tag name'), placeholder:t('Tag name'), value:tag.title});
  formSheet(t('Edit tag name'), [h('div', {class:'saved-tools'}, reactionEmoji(tag.value), input)], t('Done'), async ()=>{
    if (!current()) return;
    const title = input.value.trim();
    if (Array.from(title).length > 12) { toast(t('Tag names can have up to 12 characters.'), 'error'); return false; }
    try {
      await api('saved_tag_title', {account:state.account, value:tag.value, title});
      if (current()) { savedChanged(); refresh?.(); }
    } catch (error) { if (current()) toast(error.message,'error'); return false; }
  });
}

async function savedTagEditor(message, me, current) {
  if (!current()) return;
  if (message.legacy_reactions) return toast(t('Remove the old reactions before adding tags.'));
  const account = state.account;
  const data = await attempt(()=>api('saved_tags', {account}));
  if (!current() || !data) return;
  if (!data.premium) return toast(t('Saved message tags require Telegram Premium.'));
  const choices = h('div', {class:'saved-tags'});
  const values = new Map(data.tags.map(tag=>[tag.value,tag.title]));
  for (const value of [...data.defaults,...(message.saved_tags || [])]) if (!values.has(value)) values.set(value,'');
  let busy = false;
  const apply = async value => {
    if (busy || !current() || !value) return;
    busy = true;
    const enabled = !message.saved_tags?.includes(value);
    try {
      const result = await api('saved_tag', {account, id:message.id, value, enabled});
      if (!current()) return;
      message.saved_tags = result.saved_tags;
      const item = state.open?.peer === me && state.open.messages.find(row=>row.id === message.id);
      if (item) {
        item.saved_tags = result.saved_tags;
        item.reactions = result.saved_tags.map(v=>[v,1,true]);
        if (showsChat()) replaceMessage(item);
      }
      values.set(value, values.get(value) || '');
      draw();
      savedChanged();
    } catch (error) { if (current()) toast(error.message,'error'); }
    finally { busy = false; }
  };
  function draw() {
    choices.replaceChildren(...Array.from(values, ([value,title]) =>
      savedTagChip(value, title, ()=>apply(value), message.saved_tags?.includes(value))));
  }
  draw();
  const input = h('input', {type:'text', 'aria-label':t('Emoji or custom emoji ID'), placeholder:t('Choose emoji'), maxlength:32});
  const add = h('div', {class:'saved-tools'}, input, symbolButton('+', t('Add tag'), ()=>apply(input.value.trim())));
  const options = [choices, add, button(t('Custom emoji'), ()=>stickerPicker(true, doc=>apply(String(doc.id))))];
  for (const tag of data.tags) options.push(h('button', {class:'item saved-edit', onclick:()=>editSavedTitle(tag,current)},
    reactionEmoji(tag.value), ' ', tag.title, ' · ', t('Edit tag name')));
  formSheet(t('Edit tags'), options, t('Done'), ()=>!busy);
  input.blur();
}

function savedBrowser(panel, owner, profile = false) {
  const account = state.account, revision = state.accountRevision;
  const filter = owner.savedFilter ||= profile ? {peer:owner.peer, name:owner.name} : {};
  const selected = filter.tags ||= [];
  // A layout change may replace the field before the debounce timer fires.
  const text = filter.typed ?? filter.query ?? '';
  filter.query = text.trim();
  const input = h('input', {type:'search', value:text, placeholder:t('Search Saved Messages'),
    'aria-label':t('Search Saved Messages'), maxlength:256});
  const current = () => !state.locked && account === state.account && revision === state.accountRevision &&
    panel.isConnected && !panel.hidden && panel.contains(input) &&
    (profile ? state.view === 'shared' && state.shared === owner : showsChat() && state.open === owner);
  const scope = h('div', {class:'saved-tools'});
  const tags = h('div', {class:'saved-tags', 'aria-label':t('Filter by tags'), role:'group'});
  const list = h('div', {class:'scroll saved-rows'});
  const status = h('div', {class:'saved-status', role:'status'});
  const search = h('form', {class:'saved-tools', onsubmit:e=>{e.preventDefault();reload();}}, input,
    symbolButton('×', t('Clear filters'), ()=>{input.value='';selected.length=0;filter.all=false;reload();}));
  panel.replaceChildren(scope, search, tags, list, status);
  let rows = [], catalogue = [], premium = false, me, sequence = 0, tagRequest = 0, timer, refreshTimer, writing = false;
  const history = () => !!(filter.peer || filter.all || selected.length || filter.query);
  function paintTools() {
    scope.replaceChildren();
    if (!profile && (filter.peer || filter.all)) {
      scope.append(symbolButton('‹', t('All saved chats'), ()=>{
        owner.savedFilter = {restore:filter.previous};
        savedBrowser(panel,owner);
      }),
        h('strong', {dir:'auto'}, filter.name || t('All Messages')));
    }
    const names = new Map(catalogue.map(row=>[row.value,row]));
    for (const value of selected) if (!names.has(value)) names.set(value,{value});
    tags.replaceChildren(...Array.from(names.values(), tag=>savedTagChip(tag.value,
      [tag.title,tag.count].filter(Boolean).join(' · '), ()=>{
        const at = selected.indexOf(tag.value);
        if (at < 0) selected.push(tag.value); else selected.splice(at,1);
        reload();
      }, selected.includes(tag.value))));
  }
  async function loadTags() {
    const ticket = ++tagRequest;
    const response = await api('saved_tags', {account, peer:filter.peer ?? null}).catch(()=>null);
    if (!current() || ticket !== tagRequest || !response) return;
    catalogue = response.tags;
    paintTools();
    for (const node of list.querySelectorAll('[data-saved-tag]'))
      node.textContent = catalogue.find(tag=>tag.value===node.dataset.savedTag)?.title || '';
  }
  function options(row) {
    const pins = rows.filter(r=>r.pinned).map(r=>r.id), at = pins.indexOf(row.id);
    async function update(delta) {
      if (!current() || writing) return;
      writing = true;
      try {
        if (delta) {
          [pins[at],pins[at+delta]] = [pins[at+delta],pins[at]];
          await api('saved_order', {account,peers:pins});
        } else await api('saved_pin',{account,peer:row.id,pinned:!row.pinned});
        if (current()) panel.refreshSaved();
      } catch (error) { if (current()) toast(error.message,'error'); }
      finally { writing = false; }
    }
    sheet(row.name, [[row.pinned ? t('Unpin chat') : t('Pin chat'), ()=>update(0)],
      at>0 && [t('Move up'),()=>update(-1)], at>=0 && at<pins.length-1 && [t('Move down'),()=>update(1)]].filter(Boolean));
  }
  async function openItem(row) {
    if (!current()) return;
    if (!history()) {
      owner.savedFilter = {peer:row.id, name:row.name, previous:{top:list.scrollTop, rows, cursor:filter.cursor, premium, me, catalogue}};
      savedBrowser(panel,owner);
      return;
    }
    const open = profile ? await openChat(me,true,{id:me, self:true, name:t('Saved Messages')},false,null,true) : owner;
    if (!open || state.open !== open || state.accountRevision !== revision || state.locked || open.peer !== me) return;
    showSaved(open,false);
    await jumpTo(row.id);
  }
  function rowNode(row) {
    const result = history();
    const label = row.self ? t('My Notes') : row.anonymous ? t('Hidden Author') : row.name;
    const text = result ? row.caption || row.text || row.filename || row.kind || t('Go to message') : label;
    const sub = result ? (row.saved_tags || []).map(value=>h('span', {class:'saved-label'}, reactionEmoji(value),
      h('span', {'data-saved-tag':value}, catalogue.find(tag=>tag.value===value)?.title || ''))) : row.preview;
    const action = result ? premium && !row.service && symbolButton('＋',t('Edit tags'),()=>savedTagEditor(row,me,current))
      : symbolButton('⋯',t('More options'),()=>options(row));
    return h('div', {class:'saved-row'}, h('button', {class:'saved-open', onclick:()=>openItem(row)},
      result ? null : avatar(row.anonymous ? null : row.id,label,'small'),
      h('span', {class:'saved-text'}, h('strong', {dir:'auto'},text), h('span', {dir:'auto'}, sub)),
      h('small', {}, row.pinned ? '📌 ' : '',shortTime(row.date))), action);
  }
  async function load(offset, keep = false) {
    if (!current()) return;
    const ticket = ++sequence, result = history();
    const params = result ? {account,peer:filter.peer ?? null,query:filter.query || '',tags:selected.slice(),offset:offset||0}
      : {account,offset:offset||''};
    status.replaceChildren(t('Cargando...'));
    try {
      const page = await api(result ? 'saved_history' : 'saved_dialogs', params);
      if (!current() || ticket !== sequence) return;
      me=page.me;
      premium=page.premium;
      if (!offset) {
        const top = keep ? list.scrollTop : 0;
        rows=[];
        list.replaceChildren();
        list.scrollTop = 0;
        if (premium && (!catalogue.length || keep)) loadTags();
        if (!premium) { catalogue=[]; paintTools(); }
        if (keep) list.restoreTop = top;
      }
      const seen = new Set(rows.map(r=>r.id));
      for (const row of result ? page.messages : page.dialogs) {
        if (seen.has(row.id)) continue;
        seen.add(row.id);
        if (!result && (row.self || row.anonymous)) row.name = row.self ? t('My Notes') : t('Hidden Author');
        rows.push(row);
        list.append(rowNode(row));
      }
      if (keep) list.scrollTop = list.restoreTop || 0;
      filter.cursor = page.next;
      status.replaceChildren();
      if (page.next && page.next !== offset) status.append(button(t('Load more'), ()=>load(page.next)));
      else if (!rows.length) status.append(filter.query || selected.length ? t('No results') :
        filter.peer ? t('No messages saved from this chat.') : t('No saved messages yet.'));
    } catch (error) {
      if (current() && ticket === sequence) status.replaceChildren(error.message, button(t('Retry'),()=>load(offset,keep)));
    }
  }
  function reload() {
    clearTimeout(timer);
    filter.typed = input.value;
    filter.query = input.value.trim();
    paintTools();
    list.replaceChildren();
    load();
  }
  input.addEventListener('input', ()=>{
    sequence++;
    filter.typed = input.value;
    clearTimeout(timer);
    clearTimeout(refreshTimer);
    timer=setTimeout(()=>{if(current()) reload();},300);
  });
  panel.refreshSaved = ()=>{
    filter.previous = null;
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(()=>{ if(current() && input.value.trim()===filter.query) load(null,true); },250);
  };
  if (filter.restore) {
    const restore = filter.restore;
    filter.restore = null;
    ({rows, me, premium, catalogue} = restore);
    filter.cursor = restore.cursor;
    list.append(...rows.map(rowNode));
    if (restore.cursor) status.append(button(t('Load more'), ()=>load(restore.cursor)));
    requestAnimationFrame(()=>{if (current()) list.scrollTop = restore.top;});
  } else queueMicrotask(()=>load());
  paintTools();
}

function chatView(kept = null) {
  const open = state.open;
  if (open.forumList) return forumListView(open);
  const {chat, thread} = open;
  const wide = WIDE() && !listCoversAll();
  const bar = h('div', { class: 'bar conversation-header' }, WINDOW_CHAT !== null && !thread ? null
      : symbolButton('<', t('Volver'), () => {
          if (sectionView()) state.view = 'chat';
          back();
        }),
    !thread && isSavedChat(chat) ? savedHeader(open) : peerControl({ class: 'title with-avatar peer-control', onclick: () => openProfile(chat) }, avatar(chat.id, chat.name, 'small'),
      h('div', { class: 'names' }, nameWithStatus(open.topic?.title || (thread ? t('Comments') : chat.name), thread ? null : chat.emoji_status, true), h('span', { class: 'sub', id: 'chat-status' }, thread?.channel.name || ''))),
    wide && !thread && WINDOW_CHAT === null ? h('button', { class: 'btn', title: t('Open chat in new window'), onclick: () => openChatWindow(chat) }, '⧉') : null,
    chat.kind === 'secret' && !thread ? h('button', { class: 'btn', title: t('Clave de cifrado y autodestrucción'), onclick: () => secretChatSheet(chat) }, '🔒') : null,
    symbolButton('⋯', t('More options'), () => conversationMenu(chat)));
  const account = state.account, revision = state.accountRevision;
  const previewBar = open.preview ? h('div', { class: 'preview-bar', id: 'preview-bar' },
    h('span', {}, '👁 ' + t('Preview: not marked as read')),
    button(t('Mark as read'), async () => {
      const current = () => state.open === open && open.preview && !state.locked && !unavailableWindow() &&
        state.account === account && state.accountRevision === revision;
      if (open.marking || !current()) return;
      open.marking = true;
      try {
        const result = await api('read', {peer: open.peer});
        if (!current()) return;
        if (result !== true && typeof result?.queued !== 'boolean') throw new Error(t('Error'));
        queuedNote(result); open.preview = false;
        syncAuthor(open.chat);
        document.getElementById('preview-bar')?.remove(); updateReactionButton();
      } catch (error) {
        if (current()) toast(error.message, 'error');
      } finally { open.marking = false; }
    })) : null;
  const scroll = h('div', { class: 'scroll chat-scroll' + (state.settings.bubbles ? ' bubbles' : ''), id: 'scroll',
    onscroll: (event) => chatScrolled(event.target),
    // The person scrolls: stop keeping the newest message in view.
    ontouchmove: () => { if (state.open) { state.open.stickUntil = 0; state.open.moved = true; } },
    onwheel: () => { if (state.open) { state.open.stickUntil = 0; state.open.moved = true; } } },
    h('div', { class: 'messages', id: 'messages' }), h('div', { class: 'messages', id: 'outbox' }));
  paintChatWallpaper(scroll, state.open.peer);
  const pinned = h('div', { class: 'pinned', id: 'pinned', hidden: true });
  const down = h('button', { class: 'btn down', id: 'down', hidden: true, title: t('Bajar'), 'aria-label': t('Bajar'),
    onclick: () => showLatest(state.open) }, 'v');
  loadPinned();
  const readonly = !!open.topic && !open.topic.can_send;
  const selectionBar = h('div', { class: 'selection-bar', id: 'selection-bar', hidden: true });
  const joinBar = h('div', { class: 'join-bar', id: 'join-bar', hidden: true },
    h('button', { class: 'btn primary', type: 'button', title: t('Unirse al grupo o canal'), onclick: joinOpenChat }, t('Unirse')));
  const saved = !thread && isSavedChat(chat) ? h('section', {class:'saved-browser', id:'saved-browser', hidden:true}) : null;
  if (saved) {
    bar.classList.add('saved-bar');
    bar.querySelector('.saved-switch').title = open.bySource ? t('View as Messages') : t('View as Chats');
  }
  if (saved && open.bySource) queueMicrotask(()=>{ if (saved.isConnected && open === state.open) showSaved(open, true); });
  const jumps = h('div', {class:'chat-jumps'}, down, reactionButton(open), pollButton(open), mentionButton(open));
  return [bar, saved, previewBar, pinned, selectionBar, scroll, jumps, joinBar, readonly ? h('div', { class: 'readonly' }, t('Este chat es de solo lectura.')) : composer()].filter(Boolean);
}

// Complete the mounted conversation in the same task as the new DOM. Restoring
// a multiline draft or scroll on a later timer exposed an intermediate layout.
function mountChatView(kept = null) {
  const open = state.open, box = document.getElementById('scroll');
  if (!open || open.forumList || !box || !document.getElementById('messages')) return;
  const field = document.getElementById('field');
  if (field && !kept?.composer && !open.sending) {
    if (state.editing) field.value = state.editing.currentText || '';
    else restoreComposer(field, state.drafts[composerPeer(open)]);
  }
  if (field) {
    drawContext(); drawAttachments(); drawFormatPreview(); resizeComposer(field); composerMode();
    syncAuthor(open.chat);
  }
  if (!open.thread) { drawHeaderStatus(); drawJoinBar(); }
  drawMessages(!kept?.scroll); drawOutbox();
  // Once per opening, not when a preference or an event redraws the same chat.
  const key = state.account + ':' + open.peer;
  const place = keepLoaded() && !open.thread && !open.placed ? chatPlaces.get(key) : undefined;
  open.placed = true;
  if (place !== undefined) {
    chatPlaces.delete(key);
    box.scrollTop = Math.max(0, box.scrollHeight - box.clientHeight - place);
    open.stickUntil = 0;
  }
  if (open.firstUnread != null && !open.unreadPlaced) placeUnread(open);
  updateDownButton();
  drawSelection();
}

// At most once per frame: ask for older messages well before the top is reached
// (about two screens ahead), so scrolling up never stops at an empty edge.
let chatScrollFrame = 0;
function chatScrolled(box) {
  if (chatScrollFrame) return;
  chatScrollFrame = requestAnimationFrame(() => {
    chatScrollFrame = 0;
    if (!box.isConnected) return;
    const ahead = Math.max(600, box.clientHeight * 2);
    if (box.scrollTop < ahead) loadOlder();
    if (state.open?.detached && box.scrollHeight - box.scrollTop - box.clientHeight < ahead) loadNewer();
    updateDownButton();
  });
}

function reactionSource(open) {
  return open && !open.preview && !open.forumList && (!open.thread || open.topic) ? open.topic || open.chat : null;
}

function reactionButton(open) {
  const title = t('Next reaction');
  const menu = holdContextMenu(() => {
    if (open !== state.open || !reactionSource(open)?.reactions) return;
    sheet(t('Unread reactions'), [[t('Mark all reactions as read'), () => acknowledgeReactions(open, 'all')]]);
  }, 480);
  return h('button', {class:'btn down unread-reaction', id:'next-reaction', hidden:true, title, 'aria-label':title,
    ...menu.events, onclick: () => { if (!menu.fired) acknowledgeReactions(open, 'next'); }},
    h('span', {'aria-hidden':'true'}, '♡'), h('span', {class:'badge'}));
}

function visibleReaction(open, id) {
  const node = document.getElementById('m' + id), box = document.getElementById('scroll');
  if (!node || !box || !box.contains(node)) return null;
  const chip = node.querySelector('.reactions') || node;
  const bounds = box.getBoundingClientRect(), rect = chip.getBoundingClientRect();
  const y = rect.top + rect.height / 2;
  if (!rect.height || y < bounds.top || y >= bounds.bottom || y < 0 || y >= innerHeight) return null;
  const at = document.elementFromPoint(rect.left + rect.width / 2, y);
  return node.contains(at) ? chip : null;
}

async function acknowledgeReactions(open, action, ids = []) {
  const account = state.account, revision = state.accountRevision;
  const current = () => open === state.open && account === state.account && revision === state.accountRevision &&
    showsChat() && !state.locked && !document.hidden && reactionSource(open);
  if (!current() || open.reactionBusy) return;
  const invoke = (action, ids) => api('unread_reactions', {account, peer:open.peer, action, ids,
    topic_id:open.topic?.id, window_peer:WINDOW_CHAT});
  clearTimeout(open.reactionTimer);
  open.reactionBusy = true;
  try {
    let result = await invoke(action, ids);
    if (!current()) return;
    if (action === 'next' && result.id) {
      await jumpTo(result.id);
      if (!current()) return;
      const chip = visibleReaction(open, result.id);
      if (!chip) return;
      if (!state.settings.reduce_animations) chip.animate?.([{transform:'scale(1)'},{transform:'scale(1.14)'},
        {transform:'scale(1)'}], {duration:350});
      ids = [result.id];
      result = await invoke('seen', ids);
      if (!current()) return;
    }
    for (const m of open.messages) if (action === 'all' || ids.includes(m.id)) m.unseen_reaction = false;
    reactionSource(open).reactions = result.count;
    updateReactionButton();
  } catch (error) {
    if (current() && action !== 'seen') toast(error.message, 'error');
  } finally { open.reactionBusy = false; }
}

function updateReactionButton() {
  syncPollButton(state.open);
  syncMentions(state.open);
  const open = state.open, node = document.getElementById('next-reaction');
  if (!open || !node) return;
  const count = reactionSource(open)?.reactions || 0;
  node.hidden = count < 1;
  if (!count) return;
  const badge = node.lastElementChild;
  if (badge.textContent !== String(count)) {
    badge.textContent = String(count);
    node.setAttribute('aria-label', t('Next reaction') + ' · ' + count);
  }
  if (open.reactionBusy || state.locked || document.hidden) return;
  clearTimeout(open.reactionTimer);
  open.reactionTimer = setTimeout(() => {
    if (open !== state.open || !reactionSource(open)?.reactions || document.hidden || state.locked || open.reactionBusy) return;
    const ids = open.messages.filter(m => m.unseen_reaction && visibleReaction(open, m.id)).map(m => m.id);
    if (ids.length) acknowledgeReactions(open, 'seen', ids.slice(0, 100));
  }, 350);
}

document.addEventListener('visibilitychange', updateReactionButton);

function updateDownButton() {
  updateReactionButton();
  const box = document.getElementById('scroll'), down = document.getElementById('down');
  if (!box || !down) return;
  const hidden = nearBottom(box) && !state.open?.detached;
  if (down.hidden !== hidden) down.hidden = hidden;
  down.disabled = !!state.open?.fetchingLatest;
}

async function loadPinned() {
  const open = state.open;
  if (!open || open.chat?.kind === 'secret') return;
  const account = state.account, revision = state.accountRevision;
  const pending = open.pinnedRequest;
  if (pending?.account === account && pending.revision === revision) return pending.promise;
  const request = {account, revision};
  open.pinnedRequest = request;
  request.promise = (async () => {
    try {
      const list = await api('pinned', {peer: open.peer, thread_root: open.thread?.root});
      const bar = document.getElementById('pinned');
      if (!bar || state.open !== open || state.account !== account || state.accountRevision !== revision || state.locked) return;
      if (!list.length) {
        if (!bar.hidden) bar.hidden = true;
        if (bar.childNodes.length) bar.replaceChildren();
        bar.onclick = null;
        delete bar.dataset.pinnedSignature;
        return;
      }
      const latest = list[0];
      const label = '📌 ' + t('Pinned messages') + (list.length > 1 ? ' (' + list.length + ')' : '') + ': ';
      const text = ((latest.visual ? latest.caption : latest.text) || '').replace(/\s+/g, ' ').slice(0, 120);
      const signature = JSON.stringify([latest.id, label, text]);
      if (bar.dataset.pinnedSignature !== signature) {
        bar.replaceChildren(h('span', {class: 'muted'}, label), h('span', {}, text));
        bar.onclick = () => jumpTo(latest.id);
        bar.dataset.pinnedSignature = signature;
      }
      if (bar.hidden) bar.hidden = false;
    } catch (error) { /* Keep the last known pinned message while offline. */ }
    finally { if (open.pinnedRequest === request) delete open.pinnedRequest; }
  })();
  return request.promise;
}

async function jumpTo(id) {
  const open = state.open;
  if (!open || open.forumList) return;
  const account = state.account, revision = state.accountRevision;
  const request = open.jumpRequest = (open.jumpRequest || 0) + 1;
  const active = () => state.open === open && state.account === account && revision === state.accountRevision &&
    open.jumpRequest === request && showsChat() && !state.locked;
  const target = () => document.getElementById('m' + id);
  // chatView schedules its initial drawing and bottom scroll when opening a chat.
  await new Promise(resolve => setTimeout(resolve, 0));
  if (!active()) return;
  if (!target() && open.olderRequest) await open.olderRequest;
  if (!active()) return;
  if (!target()) {
    const params = {account, peer: open.peer, id, window_peer: WINDOW_CHAT};
    if (open.topic) params.topic_id = open.topic.id;
    else if (open.thread) params.thread_root = open.thread.root;
    let page;
    try { page = await api('context', params); }
    catch (error) { if (active()) toast(error.message, 'error'); return; }
    if (!active()) return;
    const messages = open.thread ? page.messages : page;
    if (!messages.some(item => item.id === id)) {
      toast(t('This message is no longer available in this chat.'), 'error');
      return;
    }
    // A replacement stretch owns both cursors, even if its final id happens to match.
    open.olderToken = open.newerToken = open.olderRequest = open.newerRequest = null;
    open.loadingOlder = false;
    open.newerRetryAt = 0;
    open.wantsLatest = false;
    if (open.thread) {
      const root = !open.topic && open.messages.find(item => item.id === open.thread.root);
      open.messages = root ? [root, ...messages.filter(item => item.id !== root.id)] : messages;
      open.thread.cursor = page.next;
      open.done = !page.more;
      if (open.translate === page.translate && open.translated) Object.assign(open.translated, page.translated);
    } else {
      // The page around it reaches the newest message only when it ends where the loaded ones ended.
      const newest = open.detached || !open.messages.length ? Infinity : open.messages[open.messages.length - 1].id;
      open.detached = !messages.length || messages[messages.length - 1].id < newest;
      open.messages = messages;
      open.done = false; open.olderFailed = false;
    }
    open.historyLoaded = true;
    drawMessages(false);
    updateDownButton();
  }
  open.stickUntil = 0;
  const node = target();
  if (node) focusMessageNode(node);
}

// selecting several messages ------------------------------------------------------
function toggleSelected(message) {
  if (!state.selection) state.selection = new Set();
  if (state.selection.has(message.id)) state.selection.delete(message.id); else state.selection.add(message.id);
  if (!state.selection.size) state.selection = null;
  const entering = state.selection && state.selection.size === 1 && state.selection.has(message.id);
  if (entering || !state.selection) drawMessages(false);  // show / hide the ☐ markers
  else {
    const node = document.getElementById('m' + message.id);
    node?.classList.toggle('selected', state.selection.has(message.id));
    const mark = node?.querySelector('.mark'); if (mark) mark.textContent = state.selection.has(message.id) ? '☑ ' : '☐ ';
  }
  drawSelection();
}

function drawSelection() {
  const bar = document.getElementById('selection-bar');
  if (!bar) return;
  if (!state.selection) { bar.hidden = true; bar.replaceChildren(); return; }
  const ids = [...state.selection];
  const clear = () => {
    state.selection = null; drawSelection(); drawMessages(false);
  };
  bar.replaceChildren(h('span', { class: 'count' }, t('Selected') + ': ' + ids.length),
    bulkButtons(() => { state.selection = new Set(state.open.messages.filter(m => !m.service).map(m => m.id)); drawMessages(false); drawSelection(); }, clear),
    button(t('Actions'), () => selectionMenu(ids, clear), 'primary'), symbolButton('x', t('Cancelar'), clear));
  bar.hidden = false;
}

// The tools for the selected messages (desktop: interactions.selection_actions).
function selectionMenu(ids, clear) {
  const peer = state.open.peer;
  const selectedIds = new Set(ids);
  const chosen = state.open.messages.filter(item => selectedIds.has(item.id));
  const isSecret = state.open.chat?.kind === 'secret';
  const protectedOne = isSecret || state.open.chat?.protected || chosen.length !== ids.length || chosen.some((item) => item.protected);
  const items = [
    ['select_all', t('Select all'), () => { state.selection = new Set(state.open.messages.filter((m) => !m.service).map((m) => m.id)); drawMessages(false); drawSelection(); }],
    !protectedOne && ['copy', t('Copy text'), () => { copy(chosen.map((m) => m.sender + ': ' + (m.text || '')).join('\n\n')); clear(); }],
  ];
  if (!protectedOne) items.push(
    ['forward', t('Forward message'), () => { clear(); chooseForwardTarget({peer, ids}); }],
    ['save_messages', t('Save to Saved Messages'), () => attempt(() => api('forward_many', { account: state.account, peer, ids, destination: 'me' }), (result) => { queuedNote(result); clear(); })]);
  if (chosen.length === ids.length) items.push(...deletionItems(state.open, state.open.chat, chosen, clear));
  actionSheet('message_selection', t('Selected') + ': ' + ids.length, items);
}

// 5.0.1: «Join» stands where the composer goes while the open group or channel is one the account is not in.
function drawJoinBar() {
  const bar = document.getElementById('join-bar');
  if (!bar || !state.open) return;
  const show = !!state.open.canJoin && !state.open.thread;
  bar.hidden = !show;
  const writer = bar.nextElementSibling;
  if (writer && (writer.classList.contains('composer') || writer.classList.contains('readonly'))) writer.hidden = show;
  const button = bar.querySelector('button');
  if (button) button.disabled = !!state.open.joining;
}

async function joinOpenChat() {
  const open = state.open;
  if (!open || !open.canJoin || open.joining) return;
  open.joining = true; drawJoinBar();
  try {
    const result = await api('join', { peer: open.peer });
    if (state.open !== open) return;
    if (result && result.queued) queuedNote(result);
    else if (result && result.requested) toast(t('Solicitud enviada. Un administrador debe aprobarla.'));
    else open.canJoin = false;
  } catch (error) {
    if (state.open === open) toast(error.message, 'error');
  } finally {
    open.joining = false;
    if (state.open === open) { drawJoinBar(); syncAuthor(open.chat); }
  }
}

function drawHeaderStatus() {
  const node = document.getElementById('chat-status');
  if (!node || !state.open) return;
  const discussion = state.open.thread;
  node.className = 'sub' + (state.open.typing ? ' typing' : '');
  node.textContent = state.open.typing || discussion?.channel.name || state.open.status || '';
}

function conversationMenu(chat) {
  if (state.open?.thread) {
    const open = state.open;
    if (open.topic) { forumTopicMenu(open.chat, open.topic); return; }
    const group = {id: open.peer, name: t('Comments')};
    actionSheet('conversation', t('Comments'), [
      ['search', t('Buscar en el chat'), searchInChat],
      ['pin', t('Pinned messages'), () => pinnedList(group, open.thread.root)],
      ['scheduled', t('Scheduled messages'), () => scheduledList(group, open.thread.root)],
      feature('chat_translation') ? ['translate', (state.open.translate ? '✓ ' : '') + t('Automatic translation (Premium)'), translateChat] : null,
      ['wallpaper', t('Chat background'), () => chatBackgroundMenu(group)],
    ]);
    return;
  }
  const person = chat.kind === 'user' && !(state.open && state.open.isSelf) && !chat.self;
  actionSheet('conversation', chat.name, [
    ...(isSavedChat(chat) ? savedMenu(state.open) : []),
    ...chatTools(chat, true),
    chat.has_link ? ['discussion', t('Debate vinculado'), () => openLinkedDiscussion(chat)] : null,
    chat.forum ? ['topics', t('Todos los temas'), () => openForumList(chat, false)] : null,
    WINDOW_CHAT !== null ? ['display_name', t('Nombre visible de la app'), editDisplayName] : null,
    person ? ['share', t('Share contact'), () => shareContacts([chat.id])] : null,
    ['mute', chat.muted ? t('Activar sonido') : t('Silenciar'), () => muteSheet(chat)],
    ['notifications', t('Notifications'), () => chatNotifications(chat)],
    ['pin_chat', chat.pinned ? t('Desfijar') : t('Fijar'), () => attempt(() => api('pin_chat', { peer: chat.id, pinned: !chat.pinned }), (result) => { queuedNote(result); })],
    ['archive', chat.archived ? t('Desarchivar') : t('Archivar'), () => attempt(() => api('archive_chat', { peer: chat.id, archived: !chat.archived }), (result) => { chat.archived = !chat.archived; queuedNote(result); })],
    ['folder', t('Add to folder'), () => folderSheet([chat.id])],
    ...leaveItems(chat, true),
  ].filter(Boolean));
}

function searchInChat(query = '') {
  const layer = document.getElementById('sheet-layer');
  const input = h('input', { type: 'search', 'data-search-scope': 'messages:' + state.open.peer, placeholder: t('Buscar en el chat'), value: typeof query === 'string' ? query : '' });
  const today = new Date();
  const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000);
  const day = h('input', { type: 'date', 'aria-label': t('Date'), max: localToday.toISOString().slice(0, 10) });
  const results = h('div', {});
  let revision = 0;
  const run = async () => {
    const open = state.open, request = ++revision;
    const text = input.value.trim(), date = day.value;
    if (!open || (!text && !date)) { results.replaceChildren(); return; }
    let dayBounds = null;
    if (date) {
      const start = new Date(date + 'T00:00:00');
      const end = new Date(start);
      end.setDate(end.getDate() + 1);
      dayBounds = [start.getTime() / 1000, end.getTime() / 1000];
    }
    const found = await attempt(() => api('search_messages', {peer: open.peer, query: text,
      thread_root: open.thread?.root, date: date || null, day_bounds: dayBounds}));
    if (!found || state.open !== open || request !== revision || !results.isConnected || layer.hidden) return;
    if (!text && date && found.length) {
      closeSheet(); jumpTo(found[0].id); return;
    }
    results.replaceChildren(...(found.length ? found.map((message) => h('button', { class: 'item', onclick: () => {
      closeSheet(); jumpTo(message.id);
    } }, (message.time || '') + ' ' + message.sender + ': ' + (message.text || '').slice(0, 120))) : [h('div', { class: 'empty' }, t('Sin resultados.'))]));
  };
  input.addEventListener('keydown', (event) => { if (event.key === 'Enter') run(); });
  day.addEventListener('change', run);
  layer.replaceChildren(h('div', { class: 'sheet', onclick: (event) => event.stopPropagation() },
    h('h3', {}, t('Buscar en el chat')), h('div', { class: 'quick' }, input, button(t('Buscar'), run)),
    labelled(t('Date'), day), results));
  activateSheet(layer);
  layer.onclick = closeSheet;
  input.focus();
  if (input.value) run();
}

function dayLabel(seconds) {
  const date = new Date(seconds * 1000), now = new Date();
  const yesterday = new Date(now); yesterday.setDate(now.getDate() - 1);
  if (date.toDateString() === now.toDateString()) return t('Hoy');
  if (date.toDateString() === yesterday.toDateString()) return t('Ayer');
  return date.toLocaleDateString(state.language, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

// 4.0: when someone joined Telegram ({year, month, approx, after} from the core), as «≈ marzo de 2015»
// in the app's language: ≈ marks an estimate from the user ID, ≥ a month past the newest known point.
function joinedText(joined) {
  if (!joined || !joined.year || !joined.month) return '';
  const moment = Date.UTC(joined.year, joined.month - 1, 15);
  let text = String(joined.month).padStart(2, '0') + '/' + joined.year;
  for (const language of [state.language, String(state.language || '').split('-')[0], undefined]) {
    try {
      text = new Intl.DateTimeFormat(language || undefined, { year: 'numeric', month: 'long', timeZone: 'UTC', calendar: 'gregory' }).format(moment);
      break;
    } catch (_) { /* a language tag Intl does not accept (oc-aran): try the next one */ }
  }
  return (joined.after ? '≥ ' : joined.approx ? '≈ ' : '') + text;
}

const lastTap = { id: null, at: 0 };
function quickReact(message, node) {
  const value = (state.settings && state.settings.quick_reaction) || '👍';
  node.classList.add('reacted'); setTimeout(() => node.classList.remove('reacted'), 400);
  react(message, value);
}

// A WebView can emit contextmenu before or after the long-press timer. Both
// signals belong to the same press; a later pointer or keyboard starts anew.
function gestureValue(key, fallback) {
  const v = state.appearance?.presentation?.[key];
  return v > 0 ? v : fallback;
}
const dragDistance = base => gestureValue('drag_threshold', base);
const swipeDistance = base => base * gestureValue('swipe_threshold', 100) / 100;
function holdContextMenu(action, delay, replacement = null) {
  const interval = () => gestureValue('long_press_ms', delay);
  let timer, fired = false, untrack;
  const clear = () => { clearTimeout(timer); untrack?.(); untrack = null; };
  function open(node, vibrate) {
    clear();
    if (fired || (!node.isConnected && !replacement?.())) return;
    fired = true;
    action(vibrate);
  }
  return {
    get fired() { return fired; },
    events: {
      onpointerdown: event => {
        clear(); fired = false;
        if (!replacement || event.pointerType === 'touch' || event.button !== 0 ||
            event.target.closest('button, a, input, [role=button]')) return;
        const node = event.currentTarget, x = event.clientX, y = event.clientY;
        // Observe the press outside the old node too. An edited bubble can be
        // replaced while the mouse is still down. Never capture a text drag.
        const move = event => {
          if (Math.hypot(event.clientX - x, event.clientY - y) > dragDistance(8)) clear();
        };
        const stops = ['pointerup', 'pointercancel', 'scroll'];
        window.addEventListener('pointermove', move, {capture:true, passive:true});
        for (const name of stops) window.addEventListener(name, clear, {capture:true, passive:true});
        // Only the owning window's blur, not the capture phase of child events.
        window.addEventListener('blur', clear);
        untrack = () => {
          window.removeEventListener('pointermove', move, true);
          for (const name of stops) window.removeEventListener(name, clear, true);
          window.removeEventListener('blur', clear);
        };
        timer = setTimeout(() => open(node, false), interval());
      },
      onkeydown: () => { fired = false; },
      oncontextmenu: event => {
        event.preventDefault();
        if (event.pointerType === 'touch' && state.appearance?.presentation?.long_press_ms > 0) return;
        open(event.currentTarget, false);
      },
      ontouchstart: event => {
        clear(); fired = false;
        const node = event.currentTarget;
        if (event.touches.length === 1) timer = setTimeout(() => open(node, true), interval());
      },
      ontouchend: clear, ontouchmove: clear, ontouchcancel: clear,
    },
  };
}

function messageActionKey(event, action) {
  if (event.target !== event.currentTarget) return;
  if (event.key !== 'Enter' && event.key !== 'ContextMenu' && !(event.shiftKey && event.key === 'F10')) return;
  event.preventDefault();
  if (!event.repeat) action();
}

// Emoji-only text follows Telegram's scale by row/column count, including ZWJ and flags.
const graphemes = typeof Intl.Segmenter === 'function' ? new Intl.Segmenter(undefined, {granularity: 'grapheme'}) : null;
function bigEmoji(message) {
  if (state.appearance?.presentation?.large_emoji === false) return null;
  const text = message.text;
  if (!text || message.visual || message.service || message.poll || message.webpage ||
      message.formats?.length || state.settings?.ascii_text || ['audio', 'file'].includes(message.kind)) return null;
  let lines = 1, widest = 0, column = 0, count = 0, single = '', offset = 0;
  const custom = new Map((message.custom_spans || []).map(([start, , id, alt]) => [start, {id, alt}]));
  const marks = graphemes ? graphemes.segment(text) : Array.from(text);
  for (const part of marks) {
    const mark = part.segment ?? part;
    const doc = custom.get(offset);
    offset += Array.from(mark).length;
    if (/^[\r\n]+$/.test(mark)) { lines++; column = 0; continue; }
    if (/^\s+$/.test(mark)) continue;
    if (doc?.alt !== mark && !/[\p{Extended_Pictographic}\p{Regional_Indicator}\u20e3]/u.test(mark)) return null;
    count++; widest = Math.max(widest, ++column); single = mark;
  }
  if (!count) return null;
  const factors = [1, .84, .69, .53, .46, .38, .32, .27, .24, .21];
  return {single: count === 1 ? single : null, side: Math.floor(94 * factors[Math.min(10, Math.max(lines, widest)) - 1])};
}

const effectObserver = 'IntersectionObserver' in window ? new IntersectionObserver(records => {
  for (const entry of records) if (entry.isIntersecting) {
    effectObserver.unobserve(entry.target);
    entry.target.playEffect?.();
  }
}) : null;
function attachMessageEffect(node, query) {
  if (!animationEnabled()) return;
  let version = 0;
  const revision = state.accountRevision;
  node.playEffect = async () => {
    const mine = ++version;
    const current = () => node.isConnected && !state.locked && animationEnabled() && mine === version && revision === state.accountRevision;
    if (!current()) return;
    node.querySelector('.message-effect')?.remove();
    const main = node.querySelector('.animated');
    if (main) PLAYING.get(main)?.replay?.();
    try {
      const doc = await api('message_effect', query);
      if (!current() || !doc?.id) return;
      const animation = await loadAnimation(doc.id);
      if (!current() || animation?.kind !== 'lottie') return;
      const lottie = await ensureLottie();
      if (!current() || !lottie) return;
      const box = h('span', {class: 'message-effect animated', 'aria-hidden': 'true'});
      node.append(box);
      const player = lottie.loadAnimation({container: box, renderer: 'svg', loop: false, autoplay: true,
        animationData: JSON.parse(JSON.stringify(animation.data))});
      PLAYING.set(box, {play: () => player.play(), pause: () => player.pause(), destroy: () => player.destroy()});
      player.addEventListener('complete', () => box.remove());
      setTimeout(() => box.remove(), 10000);
    } catch { /* The original emoji or sticker remains usable offline. */ }
  };
  node.addEventListener('click', event => {
    if (state.selection) return;
    event.stopPropagation();
    node.playEffect();
  });
  effectObserver?.observe(node);
}

function styleMessageMedia(node, message) {
  if (message.kind === 'sticker' && !message.caption) {
    node.classList.add('bare-art');
    const sticker = node.querySelector('.media.sticker');
    if (message.sticker_effect && sticker) attachMessageEffect(sticker, {sticker: message.sticker_id});
    return;
  }
  const big = bigEmoji(message);
  if (!big) return;
  const original = node.querySelector('.text:not(.translated)');
  if (!original) return;
  node.classList.add('bare-art');
  original.classList.add('large-emoji');
  original.style.setProperty('--glyph-size', big.side + 'px');
  if (message.custom_spans?.length) {
    const chars = Array.from(message.text), parts = [];
    let at = 0;
    for (const [start, end, id, alt] of message.custom_spans) {
      parts.push(chars.slice(at, start).join(''), customEmoji(id, alt, !big.single));
      at = end;
    }
    parts.push(chars.slice(at).join(''));
    original.replaceChildren(...parts);
  }
  if (!big.single) return;
  if (!message.custom_emojis?.length && animationEnabled()) {
    const img = h('img', {class: 'custom-emoji', alt: big.single, title: big.single});
    original.replaceChildren(img);
    animated(img, 'emoji:' + big.single);
  }
  attachMessageEffect(original, {emoji: big.single});
}

function messageNode(message) {
  const open = state.open;
  if (message.service) return h('div', { class: 'msg service', id: 'm' + message.id }, message.text);
  const replied = message.reply_to ? open.messages.find((item) => item.id === message.reply_to) : null;
  const current = () => state.open === open && !state.locked && open.messages.find(row => row.id === message.id);
  const hold = holdContextMenu(vibrate => {
    const target = current();
    if (state.selection || !target || target.service) return;
    if (vibrate && navigator.vibrate) navigator.vibrate(12);
    messageMenu(target);
  }, 500, () => current() && document.getElementById('m' + message.id));
  let held = false;
  // Swipe a message to the side (left; right in RTL languages) to reply.
  let startX = 0, startY = 0, shift = 0, swiping = false, scrolling = false;
  const direction = state.rtl ? 1 : -1;
  const resetSwipe = () => {
    node.style.transition = ''; node.style.transform = ''; node.classList.remove('swipe-ready');
    shift = 0; swiping = false;
  };
  const node = h('article', { tabindex: 0, 'aria-haspopup': 'dialog', class: 'msg' + (message.out ? ' out' : '') + (state.selection && state.selection.has(message.id) ? ' selected' : ''), id: 'm' + message.id,
    // As on the desktop: a tap selects (in selection mode), a double tap sends the
    // quick reaction, a long press (or right click) opens the message's tools.
    onclick: () => {
      if (held || hold.fired) return;
      if (state.selection) { toggleSelected(message); return; }
      const now = Date.now();
      if (lastTap.peer === open.peer && lastTap.revision === state.accountRevision && lastTap.id === message.id && now - lastTap.at < gestureValue('double_tap_ms', 350)) { lastTap.id = null; quickReact(message, node); }
      else { lastTap.peer = open.peer; lastTap.revision = state.accountRevision; lastTap.id = message.id; lastTap.at = now; }
    },
    ...hold.events,
    onkeydown: (event) => messageActionKey(event, () => {
      const target = current();
      if (!target || target.service) return;
      if (state.selection) toggleSelected(target);
      else messageMenu(target);
    }),
    ontouchstart: (event) => {
      held = false; swiping = scrolling = false; shift = 0;
      const point = event.touches[0]; startX = point.clientX; startY = point.clientY;
      if (!state.selection) hold.events.ontouchstart(event);
    },
    ontouchmove: (event) => {
      const point = event.touches[0], dx = point.clientX - startX, dy = point.clientY - startY;
      if (Math.abs(dx) > dragDistance(8) || Math.abs(dy) > dragDistance(8)) hold.events.ontouchend();
      if (scrolling || state.selection || state.editing) return;
      if (!swiping) {
        if (Math.abs(dy) > 10 && Math.abs(dy) >= Math.abs(dx)) { scrolling = true; return; }
        if (dx * direction > dragDistance(14)) { swiping = true; node.style.transition = 'none'; } else return;
      }
      shift = Math.max(0, Math.min(Math.max(90, swipeDistance(60) + 12), dx * direction));
      node.style.transform = 'translateX(' + (shift * direction) + 'px)';
      node.classList.toggle('swipe-ready', shift > swipeDistance(60));
    },
    ontouchend: () => {
      hold.events.ontouchend();
      if (!swiping) return;
      const reply = shift > swipeDistance(60);
      resetSwipe();
      if (reply) { held = true; startReply(message); setTimeout(() => { held = false; }, 400); }
    },
    ontouchcancel: () => { hold.events.ontouchcancel(); resetSwipe(); } },
    h('div', { class: 'head' }, state.selection ? h('span', { class: 'mark' }, state.selection.has(message.id) ? '☑ ' : '☐ ') : null,
      h('span', { class: 'who', style:peerInk(message) ? 'color:' + peerInk(message) : null }, message.sender, message.member_tag ? h('small',{class:'member-tag'},' · '+message.member_tag) : null,
        message.via_username ? ' · @'+message.via_username : ''), h('time', {class: 'header-clock'}, messageClock(message))),
    // 5.1.1: «Reenviado de X» opens the original chat at the original message, as in Telegram.
    message.forwarded ? h('div', { class: 'meta forward-origin', role: 'button', title: t('Open the original message'),
      onclick: (event) => { event.stopPropagation(); if (!state.selection) openForwardOrigin(message); } },
      '» ' + t('reenviado') + (message.forward_from ? ' · ' + message.forward_from : '')) : null,
    message.reply_to ? h('div', { class: 'reply', role: 'button', onclick: (event) => { event.stopPropagation(); if(message.quote_peer && message.quote_peer!==state.open.peer) {
        const source=state.chats.find(x=>x.id===message.quote_peer);
        if(source) openChat(source.id,true,source).then(()=>{if(state.open?.peer===source.id)jumpTo(message.reply_to);});
        else toast(t('This message is no longer available in this chat.'),'error');
      } else jumpTo(message.reply_to); } },
      message.quote_text || message.reply_quote || (replied ? [replied.sender + ': ', richText((replied.text || '').replace(/\s+/g, ' '), replied.custom_emojis || [], false)] : '↩ ' + t('Go to message'))) : null,
    message.effect_id ? h('button',{class:'effect-repeat',title:t('Replay effect'),onclick:e=>{
      e.stopPropagation(); if(!state.selection) telegramTools('effects',state.open.peer,state.open.topic?.id,{message_id:message.id});
    }},message.effect_emoji||'✨') : null,
    message.webpage && message.caption_above ? webpageNode(message) : null,
    message.visual && !message.caption_above ? mediaNode(message) : null,
    !message.poll && (message.visual ? message.caption : message.text) ? messageText(message) : null,
    fileNode(message),
    message.visual && message.caption_above ? mediaNode(message) : null,
    message.webpage && !message.caption_above ? webpageNode(message) : null,
    message.poll ? pollNode(message) : null,
    message.keyboard ? keyboardNode(message) : null,
    message.kind === 'conference' && state.groupCallsAvailable ? h('button', { class: 'comments-button', onclick: (event) => { event.stopPropagation(); if (!state.selection) conferenceInvitation(message); } }, '📞 ' + t('Join call')) : null,
    message.kind === 'article' ? h('button', { class: 'comments-button', onclick: (event) => { event.stopPropagation(); if (!state.selection) articleView(message); } }, '📰 ' + t('Read article')) : null,
    typeof message.comments === 'number' ? h('button', { class: 'comments-button', onclick: (event) => { event.stopPropagation(); if (!state.selection) openComments(message); } },
      '💬 ' + (message.comments ? message.comments + ' ' + t('Comments') : t('Leave a comment'))) : null,
    messageReactions(message, open.peer),
    messageFooter(message));
  styleMessageMedia(node, message);
  return node;
}

function reactionEmoji(value) {
  return /^\d+$/.test(String(value)) ? customEmoji(String(value), '◆', false) : value;
}
// A tap toggles the reaction. Holding its chip opens a read-only list, never the bubble menu.
function messageReactions(message, peer) {
  if (!message.reactions?.length) return null;
  const revision = state.accountRevision, open = state.open;
  if (message.saved_tags?.length && open?.peer === peer && isSavedChat(open.chat) && !open.tagTitles) {
    open.tagTitles = new Map();
    queueMicrotask(()=>loadSavedTitles(open));
  }
  return h('div', {class:'reactions'}, message.reactions.map(([value, count, chosen]) => {
    let chip, pending = false;
    const valid = () => state.accountRevision === revision && !state.locked && chip.isConnected;
    const show = async (offset = '') => {
      if (!valid() || pending || message.id <= 0) return;
      const chat = state.open?.peer === peer ? state.open.chat : state.chats?.find?.(c => c.id === peer);
      if (chat?.kind === 'secret' || chat?.kind === 'channel') return;
      // A newer menu may already have been opened and dismissed by the time the list arrives.
      const visit = ++sheetGeneration;
      const current = () => valid() && visit === sheetGeneration && !currentSheetPanel;
      pending = true;
      let data;
      try { data = await api('reaction_list', {account:state.account, peer, id:message.id, value, offset}); }
      catch (error) { if (current()) toast(error.message, 'error'); return; }
      finally { pending = false; }
      if (!current() || !data) return;
      const items = data.people.map(person => [person.name + ' · ' + new Date(person.date * 1000)
        .toLocaleString(state.language || undefined, {dateStyle:'short', timeStyle:'short'}), () => {
          if (valid()) openProfile({id:person.peer, name:person.name});
        }]);
      if (data.next && data.next !== offset) items.push([t('Next page'), () => show(data.next)]);
      sheet(t('Reactions') + ' · ' + data.total, items);
    };
    const hold = holdContextMenu(() => show(), 480);
    const events = {};
    for (const [name, handle] of Object.entries(hold.events)) events[name] = event => {
      event.stopPropagation();
      handle(event);
    };
    chip = h('button', {class:'reaction' + (chosen ? ' chosen' : ''), 'aria-pressed':String(!!chosen),
      ...events, onclick:event => {
        event.stopPropagation();
        if (!hold.fired && valid()) react(message, value, peer);
      }}, reactionEmoji(value), message.saved_tags?.includes(String(value)) ?
        h('span', {'data-saved-tag':String(value)}, state.open?.tagTitles?.get(String(value)) || '') : ' ' + count);
    return chip;
  }));
}

// The message's text, or its translation while the chat is being translated.
function messageText(message, open = state.open) {
  const translated = open?.translate && autoTranslateMessage(message) && open.translated?.[message.id];
  const toggle = (label) => h('div', { class: 'meta translation-toggle', dir: document.documentElement.dir, role: 'button',
    onclick: (event) => { event.stopPropagation(); if (open !== state.open || !state.selection) toggleOriginal(message, open); } }, '⇄ ' + label);
  if (translated && translated.text.trim() && !(open.originals && open.originals.has(message.id))) return h('div', { class: 'text translated', dir: 'auto' },
    formatText(translated.text, translated.formats, translated.emojis, true, message, open), toggle(t('Translation') + ' · ' + t('Show original')));
  const original = h('div', { class: 'text', dir: 'auto' }, formatText(message.visual ? message.caption : message.text, message.formats, message.custom_emojis, true, message, open));
  if (translated && translated.text.trim()) original.append(toggle(t('Translation')));
  return original;
}

// translation and Telegram AI (desktop: Message tools, Telegram AI) -------------------
const TRANSLATE_LANGS = [['es', 'Español'], ['en', 'English'], ['ca', 'Català'], ['gl', 'Galego'], ['eu', 'Euskara'], ['pt', 'Português'],
  ['fr', 'Français'], ['it', 'Italiano'], ['nl', 'Nederlands'], ['pl', 'Polski'], ['ru', 'Русский'], ['uk', 'Українська'],
  ['ro', 'Română'], ['el', 'Ελληνικά'], ['tr', 'Türkçe'], ['ar', 'العربية'], ['he', 'עברית'], ['hi', 'हिन्दी'], ['zh', '中文'],
  ['ja', '日本語'], ['ko', '한국어'], ['vi', 'Tiếng Việt'], ['th', 'ไทย'], ['id', 'Bahasa Indonesia']];
function targetCode(value) {
  const code = String(value || '').toLowerCase().split(/[-_]/)[0];
  return code === 'oc' ? 'ca' : code === 'an' ? 'es' : /^[a-z]{2,3}$/.test(code) && code !== 'de' ? code : '';
}
const interfaceLanguage = () => targetCode(state.language) || 'en';
function preferredTranslation() {
  const p = state.appearance?.presentation || {};
  if (p.translation_mode === 'auto') return interfaceLanguage();
  return p.translation_mode === 'fixed' ? targetCode(p.translation_language) : '';
}
function translationScope() {
  const scope = state.appearance?.presentation?.translation_scope;
  return scope === 'received' || scope === 'sent' ? scope : 'all';
}
function autoTranslateMessage(message) {
  const scope = translationScope();
  return scope === 'all' || Boolean(message.out) === (scope === 'sent');
}
function translationScopeSetting() {
  const label = t('Automatic translation');
  const select = h('select', {'aria-label':label, onchange: () =>
    saveLook({presentation_changes:{translation_scope:select.value}})},
    [['all', t('Translate entire chat')], ['sent', t('Translate sent messages only')],
      ['received', t('Translate received messages only')]].map(([value, name]) =>
      h('option',{value, selected:value === translationScope()},name)));
  return h('div',{class:'setting column'},h('span',{},label),select);
}
function translationSetting() {
  const p = state.appearance?.presentation || {}, mode = p.translation_mode || 'ask';
  const save = changes => saveLook({presentation_changes:changes});
  const label = t('Translation language'), fixed = t('Always translate to…');
  const select = h('select', {'aria-label':label, onchange: () => {
    if (select.value === 'fixed') { select.value = mode; choose(); }
    else save({translation_mode:select.value});
  }}, [['ask',t('Ask every time')],['auto',t('Automatic (app language)')],['fixed',fixed]]
    .map(([value,title]) => h('option',{value,selected:mode===value},title)));
  const names = new Map(TRANSLATE_LANGS), chosen = targetCode(p.translation_language);
  const change = button(names.get(chosen) || chosen.toUpperCase(), () => choose());
  if (chosen && !names.has(chosen)) names.set(chosen,chosen.toUpperCase());
  const node = h('div',{class:'setting column'},h('span',{},label), select, mode === 'fixed' && change);
  let catalogue;
  async function choose() {
    // Cancel/Back leaves the previous pair untouched.
    catalogue ||= api('languages').catch(() => []);
    const list = await catalogue;
    if (!node.isConnected || state.locked) return;
    for (const [locale,name] of list || []) {
      const code = targetCode(locale);
      if (code && !names.has(code)) names.set(code,name);
    }
    sheet(fixed,[...names].map(([language,name]) => [name, () => {
      if (node.isConnected) save({translation_mode:'fixed',translation_language:language});
    }]),null,false);
  }
  return node;
}
function chooseLanguage(title, done) {
  const preferred = preferredTranslation();
  if (preferred) return done(preferred);
  const mine = interfaceLanguage();
  const list = [...TRANSLATE_LANGS.filter(([code]) => code === mine), ...TRANSLATE_LANGS.filter(([code]) => code !== mine)];
  sheet(title, list.map(([code, name]) => [name, () => done(code)]));
}
function resultSheet(title, result, apply = null) {
  const layer = document.getElementById('sheet-layer');
  layer.replaceChildren(h('div', { class: 'sheet tall', onclick: (event) => event.stopPropagation() },
    h('h3', {}, title), h('div', { class: 'result-text' }, formatText(result.text || '', result.formats, result.emojis || [])),
    h('div', { class: 'actions' },
      apply ? button(t('Use in draft'), () => { closeSheet(); apply(result); }, 'primary') : null,
      button(t('Copy'), () => copy(result.text || '')), button(t('Cancelar'), closeSheet))));
  activateSheet(layer); layer.onclick = closeSheet;
}
function translateMessage(message) {
  const open = state.open, revision = state.accountRevision, peer = open.peer;
  const current = () => state.open === open && state.accountRevision === revision && !state.locked;
  chooseLanguage(t('Translation'), (language) => current() && attempt(() => api('translate', { peer, ids: [message.id], language }), (result) => {
    if (!current()) return;
    const value = result[String(message.id)];
    if (value) resultSheet(t('Translation'), value); else toast(t('Sin resultados.'));
  }));
}
function summarizeMessage(message) {
  const open = state.open, revision = state.accountRevision, peer = open.peer;
  toast(t('Cargando...'));
  attempt(() => api('summarize', { peer, id: message.id, language: interfaceLanguage() }), (result) => {
    if (state.open === open && state.accountRevision === revision && !state.locked) resultSheet(t('Summarize with Telegram AI'), result);
  });
}
function transcribeMessage(message) {
  const open = state.open, revision = state.accountRevision, peer = open.peer;
  toast(t('Cargando...'));
  attempt(() => api('transcribe', { peer, id: message.id }), (result) => {
    if (state.open !== open || state.accountRevision !== revision || state.locked) return;
    resultSheet(t('Transcribe audio'), result);
    if (result.pending) toast(t('Transcription pending. Open this action again later.'));
  });
}
// Translate the whole chat (Telegram Premium): every message is shown translated.
function translationViewActive(open) {
  return !state.locked && (state.open === open || state.windows.includes(open));
}
function applyChatTranslation(open, result) {
  if (open.translate !== result.translate || !open.translating) {
    open.translate = result.translate;
    open.translated = {};
    open.translating = new Set();
    open.originals = new Set();
  }
  Object.assign(open.translated, result.translated);
}
function translateChat(open = state.open) {
  if (!open) return;
  const persist = async (language) => {
    if (!translationViewActive(open)) return;
    const result = await attempt(() => api('set_chat_translation', {peer: open.peer, thread_root: open.thread?.root, window_peer: WINDOW_CHAT, language}));
    if (!result || !translationViewActive(open)) return;
    applyChatTranslation(open, result);
    if (open === state.open) drawMessages(false); else drawWindowMessages(open, false);
  };
  if (open.translate) return persist(null);
  chooseLanguage(t('Automatic translation (Premium)'), persist);
}

// One message in its original language (or back to the translation).
function toggleOriginal(message, open) {
  if (!open?.translate) return;
  if (open.originals.has(message.id)) open.originals.delete(message.id); else open.originals.add(message.id);
  if (open === state.open) replaceMessage(message); else drawWindowMessages(open, false);
}
const translationText = (message) => message.visual ? message.caption : message.text;
function translatePending(open = state.open) {
  if (!open?.translate) return;
  clearTimeout(open.translateTimer);
  open.translateTimer = setTimeout(async () => {
    if (!translationViewActive(open) || !open.translate) return;
    const translating = open.translating;
    if (translating.size) return;
    const messages = open.messages.filter((m) => !m.service && autoTranslateMessage(m) && translationText(m) && !(m.id in open.translated)).slice(-60);
    if (!messages.length) return;
    const ids = messages.map((m) => m.id);
    ids.forEach((id) => translating.add(id));
    const language = open.translate;
    const current = () => translationViewActive(open) && open.translating === translating;
    try {
      const result = await api('translate', {peer: open.peer, thread_root: open.thread?.root, window_peer: WINDOW_CHAT, ids, language, chat: true});
      if (!current()) return;
      for (const before of messages) {
        const message = open.messages.find((item) => item.id === before.id);
        if (message && autoTranslateMessage(message) && translationText(message) === translationText(before)) {
          open.translated[message.id] = result[String(message.id)] || {text: '', emojis: []};
          if (open === state.open) replaceMessage(message);
        }
      }
      if (open === state.open) translatePending(open); else drawWindowMessages(open, false);
    } catch (error) {
      if (current()) toast(error.message, 'error');
    } finally {
      translating.clear();
    }
  }, 300);
}
// Telegram AI on the text being written: proofread, add emoji, translate.
function composeAI() {
  const field = document.getElementById('field');
  if (!state.open || !field || !field.value.trim()) { toast(t('Escribe un mensaje')); return; }
  const open = state.open, revision = state.accountRevision, original = field.value;
  const current = () => state.open === open && state.accountRevision === revision && !state.locked && field.isConnected;
  const key = composerPeer();
  if (window.tgAIWriter) return window.tgAIWriter.classic(field);
  const emojis = (state.customEmoji[key] || []).filter(([, alt]) => original.includes(alt));
  const run = (mode, language = interfaceLanguage()) => current() && attempt(() => api('compose_ai', { text: original, mode, language, emojis }), (result) => {
    if (!current()) return;
    resultSheet(t('Telegram AI'), result, (value) => {
      if (!current()) return;
      if (field.value !== original) { toast(t('Draft changed. The result was not applied.')); return; }
      field.value = value.text; state.customEmoji[key] = value.emojis.map(([id, alt]) => [id, alt]);
      field.dispatchEvent(new Event('input')); field.focus();
    });
  });
  sheet(t('Telegram AI'), [
    [t('Proofread'), () => run('proofread')],
    [t('Add emojis'), () => run('emojify')],
    [t('Translation'), () => chooseLanguage(t('Translation'), (language) => run('translate', language))],
  ]);
}

// channel comments (desktop: the post's discussion thread) ------------------------------
function openComments(post) {
  const {peer, chat} = state.open;
  return loadComments(peer, post.id, chat, true, !!state.open.preview);
}

async function loadComments(source, post, channel, openThread = true, sourcePreview = false) {
  const account = state.account;
  const request = startPaneRequest();
  if (closingPane) await closingPane;
  const current = () => account === state.account && request === state.openRequest && !state.locked && !unavailableWindow();
  if (!(await saveDraft()) || !current()) return;
  let data;
  state.pendingPane = state.view;
  try { data = await api('comments', {peer: source, id: post, window_peer: WINDOW_CHAT}); }
  catch (error) { if (current()) toast(error.message, 'error'); return; }
  finally { if (request === state.openRequest) state.pendingPane = null; }
  if (!data || !current()) return;
  const previous = state.open;
  const thread = {source, post, channel, sourcePreview, root: data.root_id, cursor: data.next};
  const open = {peer: data.peer, chat: channel, thread,
    messages: [data.root, ...data.messages].filter(Boolean),
    outbox: data.outbox,
    loadingOlder: false, done: !data.more, status: '', typing: '',
    translate: data.translate || null, translated: data.translated || {}, translating: new Set(), originals: new Set()};
  if (openThread && previous && !previous.thread) history.pushState({view: 'chat', discussion: true}, '');
  state.open = open;
  state.reply = state.editing = state.selection = null;
  const peer = composerPeer(open);
  if (!draftWrites.has(draftKey(peer)) && !failedDraftWrites.has(draftKey(peer))) state.drafts[peer] = data.draft;
  render();
}

const CALL_STATUS = {
  incoming: 'Incoming call', preparing: 'Calling…', ringing: 'Ringing…',
  connecting: 'Connecting…', active: 'Connected',
};
let frameTimer = null;

async function refreshCallState() {
  const account = state.account, revision = state.accountRevision;
  if (!account || state.locked) return;
  const current = () => !state.locked && account === state.account && revision === state.accountRevision;
  // A push event wins over a snapshot that was already in flight, independently for each type.
  const call = state.callRevision, group = state.groupRevision;
  const request = state.callRefresh = {};
  await Promise.all([
    api('call_state').then(result => {
      if (!current() || state.callRefresh !== request) return;
      state.callsAvailable = result.available;
      if (state.callRevision === call) receiveCall(result.call);
    }).catch(() => {}),
    api('group_call_state').then(result => {
      if (!current() || state.callRefresh !== request) return;
      state.groupCallsAvailable = result.available;
      if (state.groupRevision === group) receiveGroupCall(result.call);
    }).catch(() => {}),
  ]);
}

function receiveCall(snapshot) {
  state.callRevision = (state.callRevision || 0) + 1;
  if (snapshot?.state === 'incoming') document.querySelector('.media-viewer[open]')?.close();
  const was = state.nativeCall;
  state.nativeCall = snapshot && snapshot.token && !['idle', 'ended'].includes(snapshot.state) ? snapshot : null;
  if (was && !state.nativeCall && snapshot?.error) toast(snapshot.error, 'error');
  drawNativeCall();
}

async function nativeCallAction(action, params = {}) {
  const account = state.account;
  const call = state.nativeCall;
  const result = await attempt(() => api('call_action', {action, token: call?.token, ...params}));
  if (result && account === state.account && state.nativeCall === call) receiveCall(result);
}

function callPipButton(call, group = false) {
  return button(t('Picture in Picture'), async () => {
    const opened = await attempt(() => api('call_pip', {token: call.token, group}));
    if (opened === false) toast(t('Picture in Picture is unavailable.'), 'error');
  });
}

function drawNativeCall() {
  const layer = document.getElementById('call-layer');
  if (!layer) return;
  clearTimeout(frameTimer);
  const call = state.nativeCall;
  layer.hidden = state.locked || state.stage !== 'ready' || !call;
  if (layer.hidden) {
    layer.replaceChildren();
    return;
  }
  const peer = state.chats.find(item => item.id === call.peer);
  const name = peer?.name || String(call.peer);
  const remote = h('img', {class: 'call-remote', alt: '', hidden: true});
  const local = h('img', {class: 'call-local', alt: '', hidden: true});
  const active = call.state === 'active';
  const actions = call.state === 'incoming'
    ? [button(t('Accept'), () => nativeCallAction('accept'), 'primary'),
       call.video ? button(t('Answer with video'), () => nativeCallAction('accept', {video: true})) : null,
       button(t('Decline'), () => nativeCallAction('end'), 'danger')]
    : [active && call.can_pip && (call.video || call.remote_video || call.screen) ? callPipButton(call) : null,
       active ? button(t(call.muted ? 'Unmute microphone' : 'Mute microphone'), () => nativeCallAction('mute', {value: !call.muted})) : null,
       active && !call.screen ? button(t(call.video ? 'Stop camera' : 'Start camera'), () => nativeCallAction('camera', {value: !call.video})) : null,
       active && call.can_share_screen ? button(t(call.screen ? 'Stop sharing screen' : 'Share screen'),
         () => nativeCallAction('screen', {value: !call.screen})) : null,
       button(t('Hang up'), () => nativeCallAction('end'), 'danger')];
  layer.replaceChildren(h('section', {class: 'sheet call-sheet', 'aria-label': t('Call')},
    h('h3', {}, name), h('div', {class: 'muted'}, t(CALL_STATUS[call.state] || 'Call')),
    call.emojis ? h('div', {class: 'call-fingerprint'}, call.emojis) : null,
    remote, local, h('div', {class: 'line'}, ...actions.filter(Boolean))));
  if (!active || !(call.remote_video || call.video)) return;

  const readFrames = async () => {
    try {
      const frames = await api('call_frames', {token: call.token});
      if (state.nativeCall !== call || state.locked || !local.isConnected) return;
      for (const [image, frame] of [[remote, frames.remote], [local, frames.local]]) {
        if (frame) {
          image.src = 'data:image/jpeg;base64,' + frame;
          image.hidden = false;
        }
      }
    } catch (error) {}
    if (state.nativeCall === call && !state.locked && local.isConnected) frameTimer = setTimeout(readFrames, 160);
  };
  readFrames();
}

// group voice/video chats and conferences (desktop: calls_group) ---------------------------
let groupTimer = null;
let groupFrameTimer = null;

function receiveGroupCall(snapshot) {
  state.groupRevision = (state.groupRevision || 0) + 1;
  const was = state.groupCall;
  state.groupCall = snapshot && snapshot.token && !['idle', 'ended'].includes(snapshot.state) ? snapshot : null;
  if (was && !state.groupCall && snapshot?.error) toast(snapshot.error, 'error');
  if (!state.groupCall || state.groupCall.token !== was?.token) state.groupDetails = null;
  drawGroupCall();
}

async function groupCallAction(action, params = {}) {
  const account = state.account;
  const call = state.groupCall;
  if (['join', 'create', 'conference', 'invitation'].includes(action)) {
    state.groupCall = {state: 'preparing', token: '', peer: params.peer, name: ''};
    drawGroupCall();
  }
  const result = await attempt(() => api('group_call_action', {action, token: call?.token, ...params}));
  if (account !== state.account) return;
  if (result) receiveGroupCall(result);
  else if (!state.groupCall?.token) { state.groupCall = null; drawGroupCall(); }
  return result;
}

// The group or channel's voice/video chat: join it, or start one as an administrator.
async function groupCallSheet(chat) {
  const account = state.account;
  if (state.groupCall?.token && state.groupCall.peer === chat.id) { drawGroupCall(); return; }
  const info = await attempt(() => api('group_call_info', {peer: chat.id}));
  if (!info || account !== state.account) return;
  const items = [];
  const manage = (action, value) => attempt(() => api('group_call_manage', {peer: chat.id, call_id: info.call_id, action, value}), () => toast(t('Saved.')));
  if (info.active && info.scheduled) {
    if (info.admin) {
      items.push([t('Start now'), () => manage('start')]);
      items.push([t('Cancelar'), () => manage('cancel'), 'danger']);
    } else items.push([t(info.subscribed ? 'Disable reminder' : 'Remind me'), () => manage('subscribe', !info.subscribed)]);
  } else if (info.active && !info.rtmp) {
    items.push([t('Join call'), () => groupCallAction('join', {peer: chat.id})]);
    items.push([t('Video call'), () => groupCallAction('join', {peer: chat.id, video: true})]);
  } else if (!info.active && info.admin) {
    items.push([t('Start now'), () => groupCallAction('create', {peer: chat.id})]);
  }
  if (info.active && info.admin && !info.scheduled)
    items.push([t('End call for everyone'), () => confirmThen(t('End call for everyone?'), () => manage('end')), 'danger']);
  const lines = [info.title || chat.name];
  if (info.active) lines.push(t('Participants') + ': ' + (info.participants_count || 0));
  else if (!info.admin) lines.push(t('No active call'));
  if (info.scheduled) lines.push(new Date(info.scheduled * 1000).toLocaleString());
  sheet(lines.join(' · '), items);
}

function drawGroupCall() {
  const layer = document.getElementById('group-call-layer');
  if (!layer) return;
  clearTimeout(groupTimer); clearTimeout(groupFrameTimer);
  const call = state.groupCall;
  layer.hidden = state.locked || state.stage !== 'ready' || !call || state.groupMinimised;
  const pill = document.getElementById('group-call-pill');
  if (pill) {
    pill.hidden = state.locked || state.stage !== 'ready' || !call?.token || !state.groupMinimised;
    pill.replaceChildren(call?.token ? h('button', {class: 'btn primary', onclick: () => { state.groupMinimised = false; drawGroupCall(); }},
      '◉ ' + (call.name || t('Group call'))) : '');
  }
  if (layer.hidden) { layer.replaceChildren(); return; }
  const active = call.state === 'active';
  const details = state.groupDetails;
  const control = details?.control || {};
  const remote = h('img', {class: 'call-remote', alt: '', hidden: true});
  const local = h('img', {class: 'call-local', alt: '', hidden: true});
  const previousGrid = layer.querySelector('.call-video-grid');
  const grid = previousGrid?.dataset.token === call.token
    ? previousGrid : h('div', {class: 'call-video-grid', hidden: true});
  grid.dataset.token = call.token;
  const mine = details?.items?.find(item => item.is_self);
  const actions = active ? [
    call.can_pip && (call.video || call.remote_video || call.screen || details?.items?.some(item => item.video || item.screen)) ? callPipButton(call, true) : null,
    call.view_only ? null : button(t(call.muted ? 'Unmute microphone' : 'Mute microphone'), () => groupCallAction('mute', {value: !call.muted}), call.muted ? '' : 'primary'),
    call.view_only || call.screen ? null : button(t(call.video ? 'Stop camera' : 'Start camera'), () => groupCallAction('camera', {value: !call.video})),
    !call.view_only && call.can_share_screen ? button(t(call.screen ? 'Stop sharing screen' : 'Share screen'),
      () => groupCallAction('screen', {value: !call.screen})) : null,
    !call.live_story && !call.conference && !call.view_only && mine ? button(t(mine.raised_hand ? 'Lower hand' : 'Raise hand'), () =>
      groupCallAction('raise_hand', {value: !mine.raised_hand}).then(refreshGroupDetails)) : null,
    !call.live_story && (call.conference || call.can_manage) ? button(t('Add members'), () => inviteToGroupCall(call)) : null,
    button(t('Minimize'), () => { state.groupMinimised = true; drawGroupCall(); }),
    button(t('Hang up'), () => groupCallAction('leave'), 'danger'),
    call.can_manage && !call.conference ? button(t('End call for everyone'), () => confirmThen(t('End call for everyone?'),
      () => groupCallAction('end_all'))) : null,
  ] : [button(t('Cancelar'), () => call.token ? groupCallAction('leave') : null, 'danger')];
  const people = (details?.items || []).map(person => h('div', {class: 'call-person', onclick: () => groupParticipantMenu(call, person)},
    avatar(person.id, person.name),
    h('span', {class: 'grow'}, (person.name || String(person.id)) + (person.is_self ? ' · ' + t('You') : '')),
    h('span', {class: 'muted'}, [person.invitation ? t('Invited') : '', person.raised_hand ? '✋' : '',
      person.video ? '▣' : '', person.screen ? '▭' : '', person.muted ? '🔇' : '🎙'].filter(Boolean).join(' '))));
  layer.replaceChildren(h('section', {class: 'sheet call-sheet group-call-sheet', 'aria-label': t('Group call')},
    h('h3', {}, control.title || call.name || t(call.conference ? 'Conference call' : 'Group call')),
    h('div', {class: 'muted'}, t(CALL_STATUS[call.state] || 'Group call') +
      (details ? ' · ' + t('Participants') + ': ' + (details.items || []).filter(item => !item.invitation).length : '')),
    control.recording ? h('div', {class: 'muted'}, '● ' + t('Record call')) : null,
    remote, grid, local,
    h('div', {class: 'call-people'}, ...people),
    h('div', {class: 'line'}, ...actions.filter(Boolean))));
  if (!active) return;
  if (!details) refreshGroupDetails();
  else groupTimer = setTimeout(refreshGroupDetails, 4000);
  const readFrames = async () => {
    try {
      const frames = await api('group_call_frames', {token: call.token});
      if (state.groupCall !== call || state.locked || !local.isConnected) return;
      if (frames.tiles) {
        const activeIds = new Set(frames.tiles);
        const images = new Map();
        for (const image of [...grid.children]) {
          if (!activeIds.has(image.dataset.ssrc)) image.remove();
          else images.set(image.dataset.ssrc, image);
        }
        for (const [ssrc, frame] of Object.entries(frames.cameras || {})) {
          if (!activeIds.has(ssrc)) continue;
          const image = images.get(ssrc) || h('img', {alt: ''});
          image.dataset.ssrc = ssrc;
          image.src = 'data:image/jpeg;base64,' + frame;
          if (!images.has(ssrc)) grid.append(image);
        }
        grid.hidden = !grid.childElementCount;
      }
      for (const [image, frame] of [[remote, frames.remote], [local, frames.local]]) {
        if (frame) { image.src = 'data:image/jpeg;base64,' + frame; image.hidden = false; }
      }
    } catch (error) {}
    if (state.groupCall === call && !state.locked && local.isConnected) groupFrameTimer = setTimeout(readFrames, 200);
  };
  if (call.video || call.remote_video || details?.items?.some(item => item.video || item.screen)) readFrames();
}

async function refreshGroupDetails() {
  const call = state.groupCall;
  if (!call?.token || call.state !== 'active') return;
  try {
    const details = await api('group_call_details', {token: call.token});
    if (state.groupCall?.token !== call.token) return;
    state.groupDetails = details;
  } catch (error) {}
  if (state.groupCall?.token === call.token) drawGroupCall();
}

function groupParticipantMenu(call, person) {
  const items = [];
  if (person.video) items.push([t('Show'), () => groupCallAction('view', {user: person.id})]);
  if (person.screen) items.push([t('View screen'), () => groupCallAction('view', {user: person.id, value: true})]);
  if (person.can_set_volume && !person.is_self && !person.invitation) {
    items.push([t('Volume (%)'), () => {
      const input = h('input', {type: 'number', min: 0, max: 200, step: 1, inputmode: 'numeric', required: true,
        value: Math.max(0, Math.min(200, person.volume ?? 100))});
      formSheet(person.name || String(person.id), [labelled(t('Volume (%)'), input)], t('Save'), async () => {
        if (!input.reportValidity() || state.groupCall?.token !== call.token) return false;
        const saved = await groupCallAction('participant_volume',
          {token: call.token, user: person.id, value: input.valueAsNumber});
        if (!saved) return false;
        refreshGroupDetails();
        return true;
      });
    }]);
  }
  if (call.can_manage && !person.is_self && !person.invitation)
    items.push([t(person.muted ? 'Unmute microphone' : 'Mute microphone'), () => groupCallAction('mute_participant', {user: person.id, value: !person.muted}).then(refreshGroupDetails)]);
  if (call.can_manage && person.raised_hand && !person.is_self)
    items.push([t('Lower hand'), () => groupCallAction('mute_participant', {user: person.id, value: false}).then(refreshGroupDetails)]);
  if (person.invitation) items.push([t('Send invitation again'), () => groupCallAction('invite', {user: person.id})]);
  items.push([t('Profile'), () => openProfile({id: person.id, name: person.name, kind: 'user'})]);
  sheet(person.name || String(person.id), items);
}

// A conference call invitation in a private chat (desktop: desktop_conference).
async function conferenceInvitation(message, peer = state.open?.peer) {
  const account = state.account;
  const info = await attempt(() => api('conference_invitation', {peer, message: message.id}));
  if (!info || account !== state.account) return;
  if (!info.joinable) {
    sheet(info.state === 'missed' ? t('Perdida') : t('This invitation is no longer available.'), []);
    return;
  }
  sheet(info.title + ' · ' + t('Participants') + ': ' + info.count + (info.participants.length ? ' (' + info.participants.join(', ') + ')' : ''), [
    [t('Join call'), () => groupCallAction('invitation', {peer, message: message.id})],
    [t('Video call'), () => groupCallAction('invitation', {peer, message: message.id, video: true})],
  ]);
}

async function inviteToGroupCall(call) {
  const account = state.account;
  const contacts = await attempt(() => api('contacts'));
  if (!contacts || account !== state.account) return;
  const search = h('input', {type: 'search', 'aria-label': t('Search contacts'), placeholder: t('Search contacts')});
  const list = h('div', {});
  const draw = () => {
    const query = search.value.trim().toLowerCase();
    list.replaceChildren(...contacts.filter(person => (person.name + ' ' + (person.username || '')).toLowerCase().includes(query))
      .slice(0, 100).map(person => h('button', {class: 'item', onclick: async () => {
        closeSheet();
        if (await groupCallAction('invite', {user: person.id})) { toast(t('Invited') + ': ' + person.name); refreshGroupDetails(); }
      }}, person.name)));
  };
  search.addEventListener('input', draw);
  draw();
  formSheet(t('Add members'), [search, list], t('Cancelar'), () => true);
}

// call history (desktop: Calls) -----------------------------------------------------------
function callsView(missed = false) {
  go('calls', {callsMissed:missed});
}

function showCallPanel(title, ...children) {
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class:'sheet tall call-options', onclick:e=>e.stopPropagation()},
    h('h3',{},title), ...children, button(t('Cancelar'),closeSheet,'item'));
  layer.replaceChildren(panel);
  activateSheet(layer);
  layer.onclick = closeSheet;
  return panel;
}

async function newCallPanel() {
  const account = state.account, revision = state.accountRevision;
  const valid = () => !state.locked && account === state.account && revision === state.accountRevision;
  const canGroup = feature('calls') && state.groupCallsAvailable;
  const canDial = feature('calls') && state.callsAvailable;
  const search = h('input',{type:'search',placeholder:t('Search contacts'),'aria-label':t('Search contacts')});
  const list = h('div',{class:'scroll'}, t('Cargando...'));
  const [toggle, camera] = check(t('Join with camera on'));
  const selected = new Set();
  const dial = button(t('Call'),async () => {
    if (!selected.size || !valid() || dial.disabled) return;
    dial.disabled = true;
    const [peer,...others] = [...selected], video = camera.checked;
    closeSheet();
    if (!others.length && canDial) return nativeCallAction('start',{peer,video});
    if (!canGroup) return;
    const call = await groupCallAction('conference',{peer,video});
    for (const user of others) {
      if (!valid() || !call?.token || call.token !== state.groupCall?.token) break;
      await groupCallAction('invite',{user});
    }
  },'primary');
  dial.disabled = true;
  const link = button(t('Create call link'), async () => {
    if (link.disabled || !valid()) return;
    link.disabled = true;
    const data = await attempt(()=>api('call_link',{account,action:'create'}));
    link.disabled = false;
    if (data && valid() && panel.isConnected) showCallLink(data,account,valid);
  },'item');
  const panel = showCallPanel(t('New call'),canGroup && link,search,toggle,dial,list);
  const contacts = await attempt(()=>api('contacts'));
  if (!valid() || !panel.isConnected) return;
  const self = state.accounts?.find(a=>a.key===account)?.user_id;
  const people = new Map();
  for (const person of [...(contacts || []),...state.chats.filter(c=>c.kind==='user')]) {
    if (person.id>0 && person.id!==self && !person.self && !person.is_self && !person.bot && !people.has(person.id))
      people.set(person.id,person);
  }
  const draw = () => {
    const searchText = value => value.normalize('NFKD').toLowerCase().replace(/[\u0300-\u036f]/g, '');
    const query = searchText(search.value);
    const matches = [...people.values()].filter(p=>!query || searchText(p.name+' '+(p.username||'')).includes(query));
    let offset = 0;
    list.replaceChildren();
    function page() {
      for (const person of matches.slice(offset,offset+80)) {
        const row = h('button',{class:'item', 'aria-pressed':String(selected.has(person.id)),onclick:()=>{
          if (selected.has(person.id)) selected.delete(person.id);
          else {
            if (!canGroup) selected.clear();
            selected.add(person.id);
          }
          for (const node of list.querySelectorAll('[data-person]')) {
            node.setAttribute('aria-pressed',String(selected.has(Number(node.dataset.person))));
          }
          dial.disabled = !selected.size;
          dial.textContent = t('Call') + (selected.size ? ' (' + selected.size + ')' : '');
        },'data-person':person.id},avatar(person.id,person.name,'small'),h('bdi',{},person.name));
        list.append(row);
      }
      offset += 80;
      if (matches.length > offset) {
        const more = button(t('More'),()=>{more.remove();page();});
        list.append(more);
      }
    }
    page();
    if (!matches.length) list.append(h('div',{class:'empty'},t('Sin resultados.')));
  };
  search.oninput=draw;
  draw();
}

function showCallLink(data, account, valid) {
  const {matrix,link,token} = data;
  const url = h('input',{type:'text',readonly:true,value:link,'aria-label':t('Call link'),onclick:e=>e.target.select()});
  const qr = h('div',{class:'call-qr',hidden:true});
  const qrButton = button(t('Get QR code'),()=>{
    if (!qr.firstChild) {
      const n = matrix.length, code = h('canvas',{class:'invite-code',width:(n+8)*5,height:(n+8)*5,'aria-label':'QR'});
      const ctx = code.getContext('2d');
      ctx.fillStyle='white'; ctx.fillRect(0,0,code.width,code.height);
      ctx.fillStyle='black';
      matrix.forEach((line,y)=>line.forEach((dark,x)=>{if(dark)ctx.fillRect((x+4)*5,(y+4)*5,5,5);}));
      qr.append(code);
    }
    qr.hidden=!qr.hidden;
    qrButton.setAttribute('aria-expanded',String(!qr.hidden));
  },'item');
  const join = button(t('Open call'),async ()=>{
    if (!valid() || join.disabled) return;
    join.disabled=true;
    const result = await attempt(()=>api('call_link',{account,action:'join',token}));
    join.disabled=false;
    if (result && valid()) {
      if (panel.isConnected) closeSheet();
      receiveGroupCall(result);
    }
  },'item');
  const revoke = button(t('Revoke call link'),()=>{
    if (!valid()) return;
    // Keep the link visible if the confirmation is cancelled or the request fails.
    revoke.hidden=true;
    const controls=h('div',{},h('p',{},t('Revoke the link and end the call for everyone?')),
      button(t('Confirm'),async e=>{
        if (!valid() || e.currentTarget.disabled) return;
        const confirm=e.currentTarget;
        confirm.disabled=true;
        const ok=await attempt(()=>api('call_link',{account,action:'revoke',token}));
        if (ok && valid() && panel.isConnected) closeSheet();
        else confirm.disabled=false;
      },'danger'),button(t('Cancelar'),()=>{controls.remove();revoke.hidden=false;}));
    revoke.after(controls);
  },'item danger');
  const panel = showCallPanel(t('Call link'),h('div',{class:'scroll'},url,
    h('p',{class:'muted small'},t('Anyone with this link can join the call.')),join,
    button(t('Copy link'),()=>copy(link),'item'),
    navigator.share && button(t('Share'),()=>navigator.share({url:link}).catch(error=>{
      if (error.name!=='AbortError') toast(error.message,'error');
    }),'item'),qrButton,qr,revoke));
}

function callHistoryView() {
  const account = state.account, revision = state.accountRevision;
  const missed = !!state.callsMissed;
  const canCall = feature('calls') && (state.callsAvailable || state.groupCallsAvailable);
  const list = h('div',{class:'scroll calls'},h('div',{class:'empty spinner'},t('Cargando...')));
  const current = () => list.isConnected && account===state.account && revision===state.accountRevision && !state.locked;
  const status = h('div',{class:'muted small',role:'status'});
  const more = button(t('More'),()=>load(true));
  more.hidden=true;
  const selected = new Set();
  let next=null, items=[], editing=false, loading=false;
  const when = seconds => seconds ? new Date(seconds*1000).toLocaleString(state.language || undefined,{dateStyle:'short',timeStyle:state.settings?.show_seconds?'medium':'short'}) : '';
  const info = group => {
    const first = group[0];
    const details = group.map(row=>h('p',{},[when(row.date), t(row.outgoing?'Outgoing call':'Incoming call'),
      t(row.conference?'Conference call':row.video?'Video call':'Call'), row.outcome_label,
      row.duration ? clockTime(row.duration) : ''].filter(Boolean).join(' · ')));
    showCallPanel(t('Call details'),h('div',{class:'scroll'},h('bdi',{},first.name),...details),
      button(t('Open chat'),()=>{closeSheet();openChat(first.peer);},'item'),
      button(t('Profile'),()=>{closeSheet();openProfile({id:first.peer,name:first.name,kind:'user'});},'item'),
      button(t('Delete for me'),()=>remove(group,false),'item danger'),
      button(t('Delete for everyone'),()=>remove(group,true),'item danger'));
  };
  const remove = (rows,everyone) => {
    if (!current() || !rows.length) return;
    const clear = rows === items;
    const batches = new Map();
    if (!clear) for (const row of rows) {
      if (!batches.has(row.peer)) batches.set(row.peer,[]);
      batches.get(row.peer).push(row.id);
    }
    const label = t(everyone?'Delete for everyone':'Delete for me');
    confirmThen(label + ' · ' + t(clear?'Delete the entire call history and its service messages?':'Delete these call entries and their service messages?'), async ()=>{
      if (!current() || loading) return;
      loading = true;
      try {
        if (clear) await api('call_history_delete',{account,clear:true,everyone});
        else for (const [peer,ids] of batches) for (let i=0;i<ids.length;i+=100) {
          if (!current()) return;
          await api('call_history_delete',{account,peer,ids:ids.slice(i,i+100),everyone});
        }
      } catch(error) { if (current()) toast(error.message,'error'); }
      finally { loading=false; if (current()) {editing=false;selected.clear();load();} }
    });
  };
  const edit = button(t('Editar'),()=>{editing=!editing;selected.clear();draw();});
  const erase = button(t('Clear call history'),()=>{
    const rows = selected.size ? items.filter(row=>selected.has(row)) : items;
    if (rows.length) sheet(erase.textContent,[[t('Delete for me'),()=>remove(rows,false),'danger'],
      [t('Delete for everyone'),()=>remove(rows,true),'danger']]);
  },'danger');
  const draw = () => {
    erase.hidden=!editing || !items.length;
    erase.textContent=selected.size ? t('Eliminar')+' ('+selected.size+')' : t('Clear call history');
    edit.textContent=editing ? t('Cancelar') : t('Editar');
    const groups=[];
    for (const item of items) {
      const previous = groups[groups.length-1], last=previous?.[0];
      if (last && last.peer===item.peer && last.missed===item.missed && !last.conference && !item.conference &&
          new Date(last.date*1000).toDateString()===new Date(item.date*1000).toDateString()) previous.push(item);
      else groups.push([item]);
    }
    list.replaceChildren(canCall ? button(t('New call'),newCallPanel,'item') : h('div',{class:'muted small'},t('Calls are unavailable on this device.')),
      h('h3',{},t('Recent calls')));
    if (!items.length) list.append(h('div',{class:'empty'},t('Sin resultados.')));
    for (const group of groups) {
      const call=group[0];
      const label=group.map(r=>t(r.outgoing?'Outgoing':'Incoming'));
      const row=h('button',{class:'row', 'aria-pressed':editing?String(selected.has(call)):null, onclick:()=>{
        if (editing) {
          const top = list.scrollTop, add = !selected.has(call);
          for (const item of group) if (add) selected.add(item); else selected.delete(item);
          draw();list.scrollTop=top;
        } else if (call.conference && canCall && state.groupCallsAvailable) conferenceInvitation(call,call.peer);
        else if (canCall && state.callsAvailable && !call.conference) nativeCallAction('start',{peer:call.peer,video:!!call.video});
        else info(group);
      }}, avatar(call.peer,call.name),h('div',{class:'body'},
        h('div',{class:'top'},h('span',{class:'name'+(call.missed?' missed':'')},call.name),h('span',{class:'when'},when(call.date))),
        h('div',{class:'bottom'},h('span',{class:'preview'}, call.missed ? t('Missed') : [...new Set(label)].join(', ')))));
      list.append(h('div',{class:'call-group'},row,editing ? null : symbolButton('ⓘ',t('Call details'),()=>info(group))));
    }
    list.append(status,more);
  };
  async function load(page=false) {
    if (loading || (page && more.hidden)) return;
    loading=more.disabled=true;
    status.textContent='';
    try {
      const data=await api('calls',{account,offset:page?next:null,missed});
      if (!current()) return;
      const unique=new Map((page?items:[]).map(row=>[row.peer+':'+row.id,row]));
      for (const row of data.items) {
        const key=row.peer+':'+row.id;
        if (!unique.has(key)) unique.set(key,row);
      }
      items=[...unique.values()];
      next=data.next;
      more.hidden=!data.more;
      draw();
    } catch(error) {
      if (!current()) return;
      if (!page) list.replaceChildren(status,button(t('Retry'),()=>load()));
      status.textContent=error.message;
    } finally {loading=more.disabled=false;}
  }
  const header = h('div',{class:'bar'},backButton(),h('div',{class:'title'},t('Calls')),edit,
    canCall && symbolButton('+',t('New call'),newCallPanel));
  const tabs=h('div',{class:'tabs'},...[false,true].map(value=>h('button',{class:'tab'+(value===missed?' on':''),
    onclick:()=>{if (value!==missed) {state.callsMissed=value;render();}}},t(value?'Missed calls':'All calls'))));
  edit.disabled=true;
  erase.hidden=true;
  queueMicrotask(()=>{if(current()) load().finally(()=>{edit.disabled=false;});});
  return [header,tabs,erase,list];
}

// articles (Telegram rich messages: Markdown or HTML) and checklists ---------------------
function articleSheet() {
  const destination = sendDestination();
  const source = h('textarea', { rows: 10, placeholder: '# ' + t('Title') + '\n\n' + t('Text') + ' **' + t('Bold') + '** _' + t('Italic') + '_\n\n![](https://…)' });
  const format = h('select', {}, h('option', { value: 'markdown' }, 'Markdown'), h('option', { value: 'html' }, 'HTML'));
  const [rtlRow, rtl] = check(t('Right to left'));
  const [linksRow, noLinks] = check(t('Do not turn addresses into links'));
  formSheet(t('Article'), [source, labelled(t('Format'), format), rtlRow, linksRow], t('Enviar'), async () => {
    if (!source.value.trim()) return false;
    const ok = await attempt(() => api('send_article', { ...destination, source: source.value, format: format.value, rtl: rtl.checked, noautolink: noLinks.checked }));
    return ok ? undefined : false;
  });
}
function checklistSheet() {
  const destination = sendDestination();
  const title = h('input', { type: 'text', maxlength: 255 });
  const items = h('textarea', { rows: 6, placeholder: t('One task per line') });
  formSheet(t('Checklist'), [labelled(t('Title'), title), labelled(t('Tasks'), items)], t('Enviar'), async () => {
    const list = items.value.split('\n').map((line) => line.trim()).filter(Boolean);
    if (!title.value.trim() || !list.length) return false;
    const ok = await attempt(() => api('send_checklist', { ...destination, title: title.value, items: list }));
    return ok ? undefined : false;
  });
}
// Next lies to the left in a right-to-left gallery. A swipe moves the content
// in the opposite direction to the arrow that selects the same item.
const galleryStep = (towardRight) => towardRight !== Boolean(state.rtl) ? 1 : -1;

// An article on its own page, with its photos as a carousel.
async function articleView(message) {
  const revision = state.accountRevision;
  const peer = state.open.peer;
  const data = await attempt(() => api('article', { peer, id: message.id }));
  if (!data || revision !== state.accountRevision) return;
  const layer = document.getElementById('sheet-layer');
  let index = 0;
  const photoUrl = (i) => mediaUrl(peer, message.id, false) + '&photo=' + i;
  const carousel = data.photos ? h('div', { class: 'carousel' }) : null;
  const drawCarousel = () => {
    if (!carousel) return;
    const previousFocus = carousel.querySelector('button:focus')?.getAttribute('aria-label');
    let startX = null;
    carousel.replaceChildren(
      state.settings?.photo_previews === false ? button(t('Foto'), () => imageViewer(photoUrl(index), t('Article'))) :
      h('img', { src: photoUrl(index), alt: t('Foto'), role: 'button', onclick: () => imageViewer(photoUrl(index), t('Article')),
        ontouchstart: (event) => { startX = event.touches[0].clientX; },
        ontouchend: (event) => { if (startX === null) return; const dx = event.changedTouches[0].clientX - startX; startX = null;
          if (Math.abs(dx) > swipeDistance(40)) { index = Math.max(0, Math.min(data.photos - 1, index + galleryStep(dx < 0))); drawCarousel(); } } }),
      h('div', { class: 'carousel-nav' }, symbolButton('‹', t('Previous page'), () => { index--; drawCarousel(); }, index === 0),
        h('bdi', { class: 'muted', dir: 'ltr' }, (index + 1) + '/' + data.photos),
        symbolButton('›', t('Next page'), () => { index++; drawCarousel(); }, index === data.photos - 1)));
    if (previousFocus) {
      const buttons = [...carousel.querySelectorAll('button:not(:disabled)')];
      (buttons.find(node => node.getAttribute('aria-label') === previousFocus) || buttons[0])?.focus();
    }
  };
  drawCarousel();
  layer.replaceChildren(h('div', { class: 'sheet tall article', onclick: (event) => event.stopPropagation() },
    h('h3', {}, t('Article')), carousel, h('div', { class: 'result-text' }, linkify(data.text)),
    h('div', { class: 'actions' }, button(t('Copy'), () => copy(data.text)), button(t('Cancelar'), closeSheet))));
  activateSheet(layer); layer.onclick = closeSheet;
}

// polls and bot buttons ---------------------------------------------------------------
function pollNode(message) {
  const poll = message.poll;
  const box = h('div', { class: 'poll', onclick: (event) => event.stopPropagation() },
    h('div', { class: 'question' }, (poll.quiz ? '? ' : '≡ ') + poll.question));
  const open = state.open;
  const destination = {peer: open.peer, id: message.id, account: state.account};
  const attachment = (kind, part) => {
    const url = mediaUrl(open.peer, message.id, kind !== 'video') + '&poll=' + part;
    if (kind === 'photo' && state.settings?.photo_previews === false)
      return button(t('Foto'), () => imageViewer(url, t('Foto')));
    if (kind === 'photo') return h('img', {class: 'poll-attachment', src: url, alt: t('Attachment'), loading: 'lazy'});
    if (kind === 'video') return h('video', {class: 'poll-attachment', src: url, controls: true, playsinline: true, preload: 'none'});
    return null;
  };
  const attached = attachment(poll.attached_media, 'attached');
  if (attached) box.append(attached);
  const votedOrClosed = poll.voted || poll.closed;
  const showResults = poll.closed || (poll.voted && !poll.hidden_results);
  const picked = new Set();
  const answers = [...poll.answers];
  if (poll.shuffle) {
    open.pollOrder ||= new Map();
    if (!open.pollOrder.has(message.id)) open.pollOrder.set(message.id, new Map());
    const order = open.pollOrder.get(message.id);
    for (const {option} of answers) if (!order.has(option)) order.set(option, Math.random());
    answers.sort((a, b) => order.get(a.option) - order.get(b.option));
  }
  for (const answer of answers) {
    const share = poll.total ? Math.round(answer.voters * 100 / poll.total) : 0;
    const row = h('button', { class: 'answer' + (answer.chosen ? ' chosen' : '') + (answer.correct ? ' correct' : ''),
      disabled: votedOrClosed || null, onclick: () => {
        if (poll.multiple) { if (picked.has(answer.option)) picked.delete(answer.option); else picked.add(answer.option); row.classList.toggle('picked'); }
        else vote([answer.option]);
      } },
      h('span', { class: 'label' }, (answer.chosen ? '[x] ' : '[ ] ') + answer.text),
      showResults ? h('span', { class: 'share' }, share + '%') : null,
      showResults ? h('span', { class: 'fill', style: 'width:' + share + '%' }) : null);
    box.append(row);
  }
  const apply = (result) => {
    if (result.message && state.open === open) EVENTS.edit({peer: open.peer, message: result.message});
    queuedNote(result);
  };
  const vote = (options) => attempt(() => api('vote', {...destination, options}), apply);
  box.append(h('div', { class: 'meta' }, t(poll.quiz ? 'Quiz' : 'Poll') +
    (poll.hidden_results && !poll.closed ? '' : ' · ' + poll.total)));
  if (!votedOrClosed && poll.multiple) {
    const selectAnswers = checked => {
      picked.clear();
      if (checked) answers.forEach(answer => picked.add(answer.option));
      box.querySelectorAll('button.answer').forEach(row => row.classList.toggle('picked', checked));
    };
    box.append(bulkButtons(() => selectAnswers(true), () => selectAnswers(false)),
      button(t('Vote'), () => picked.size && vote([...picked]), 'primary'));
  }
  if (poll.voted && !poll.closed && poll.revoting) box.append(button(t('Retract vote'), () => vote([])));
  if (votedOrClosed || poll.creator) {
    if (poll.solution) box.append(h('div', {class: 'text'}, poll.solution));
    const solution = attachment(poll.solution_media, 'solution');
    if (solution) box.append(solution);
  }
  if (!poll.closed && poll.open_answers) box.append(button(t('Add answer'), () => {
    const input = h('input', {type: 'text', maxlength: 100});
    formSheet(t('Add answer'), [labelled(t('Answer'), input)], t('Add answer'), async () => {
      if (state.open !== open) return false;
      return !!(await attempt(() => api('poll_answer', {...destination, answer: input.value}), apply));
    });
  }));
  if (!poll.closed && (message.out || poll.creator)) box.append(button(t('Close poll'), () =>
    confirmThen(t('Close poll') + '?', () => {
      if (state.open === open) attempt(() => api('poll_close', destination), apply);
    })));
  return box;
}

function keyboardNode(message) {
  const box = h('div', { class: 'keyboard', onclick: (event) => event.stopPropagation() });
  for (const row of message.keyboard) box.append(h('div', { class: 'krow' }, row.map((key) =>
    h('button', { class: 'key', disabled: key.supported ? null : true, onclick: () => pressButton(message, key) }, key.text))));
  return box;
}

async function pressButton(message, key) {
  const open = state.open, revision = state.accountRevision;
  const answer = await attempt(() => api('bot_button', { peer: open.peer, id: message.id, row: key.row, column: key.column, signature: key.signature }));
  if (!answer || state.open !== open || revision !== state.accountRevision || state.locked) return;
  if (answer.notice) { if (answer.alert) alert(answer.notice); else toast(answer.notice); }
  if (answer.copy) copy(answer.copy);
  if (answer.url) openUrl(answer.url);
  if (answer.profile) openProfile({ id: answer.profile, name: '' });
}

// links and files ------------------------------------------------------------------
// No lookbehind here: WebKit before iOS 16.4 rejects the whole script for one. A mention or a
// hashtag keeps the character before it in its own group (1 or 3), the name in the next one.
const LINK = /\b(?:https?:\/\/|t\.me\/|www\.)[^\s<>"]+[^\s<>".,;:!?)\]'»]|\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(^|[^\w@])(@[A-Za-z]\w{3,31})\b|(^|[^\w#&])(#[\p{L}\p{N}_]{1,64})/giu;
// Only web addresses: "Open link" and the shared links must not turn a mention or an email into one.
const WEB_LINK = /\b(?:https?:\/\/|t\.me\/|www\.)[^\s<>"]+[^\s<>".,;:!?)\]'»]/giu;
// Text with Telegram's custom emoji drawn as images (each one replaces its fallback emoji, in order).
// Text with its formatting (bold, italic, underline, strikethrough, spoiler, code,
// links, quotes) and custom emoji, as Telegram shows it.
function codeBlock(text, language, interactive, message, view) {
  const copyable = interactive && !message?.protected && !view?.chat?.protected;
  return h('span', {class:'code-block', dir:'ltr'},
    h('span', {class:'code-head'}, h('span', {class:'small'}, language || t('Code')),
      copyable ? button(t('Copiar'), event => {
        event.stopPropagation();
        if (!message || accessibleMessage(view, message)) copy(text);
      }, 'bare') : null), h('code', {}, text));
}

function parseFormattedDate(argument) {
  const match = /^(\d{1,10})(?::(\d{1,2}))?$/.exec(argument);
  if (!match || Number(match[1]) > 2147483647) return null;
  const flags = Number(match[2] || 0);
  if (flags > 63 || (flags & 1 && flags !== 1) || (flags & 6) === 6 || (flags & 24) === 24) return null;
  return {date: new Date(Number(match[1]) * 1000), flags};
}

function dateLabel(date, flags, original) {
  const locale = state.language || undefined;
  if (!flags) return original;
  if (flags === 1 && typeof Intl.RelativeTimeFormat === 'function') {
    const delta = (date.getTime() - Date.now()) / 1000;
    for (const [seconds, unit] of [[31536000,'year'],[2592000,'month'],[86400,'day'],[3600,'hour'],[60,'minute'],[0,'second']]) {
      if (Math.abs(delta) >= seconds) return new Intl.RelativeTimeFormat(locale, {numeric:'auto'}).format(Math.round(delta / (seconds || 1)), unit);
    }
  }
  const parts = [];
  if (flags & 32) parts.push(date.toLocaleDateString(locale, {weekday:'long'}));
  if (flags & 6) parts.push(date.toLocaleTimeString(locale, {timeStyle:flags & 2 ? 'short' : 'medium'}));
  if (flags & 24) parts.push(date.toLocaleDateString(locale, {dateStyle:flags & 8 ? 'short' : 'long'}));
  return parts.join(' ') || original;
}

let dateTimer;
function refreshRelativeDates() {
  dateTimer = null;
  const nodes = document.querySelectorAll('[data-relative-time]');
  if (!nodes.length || document.hidden) return;
  let delay = 60000;
  for (const node of nodes) {
    const date = new Date(Number(node.dataset.relativeTime));
    if (Math.abs(date.getTime() - Date.now()) < 60000) delay = 1000;
    const label = dateLabel(date, 1, node.textContent);
    if (node.textContent !== label) node.textContent = label;
  }
  dateTimer = setTimeout(refreshRelativeDates, delay);
}
document.addEventListener('visibilitychange', () => {
  clearTimeout(dateTimer); refreshRelativeDates();
});

function formattedDateNode(text, argument, interactive, message, view) {
  const value = parseFormattedDate(argument);
  if (!value) return text;
  const {date, flags} = value;
  const label = dateLabel(date, flags, text);
  const title = date.toLocaleString(state.language || undefined, {dateStyle:'long', timeStyle:'short'});
  const relative = flags === 1 ? date.getTime() : null;
  if (relative != null && !dateTimer && !document.hidden) dateTimer = setTimeout(refreshRelativeDates, 1000);
  return h(interactive ? 'button' : 'span', {class:'formatted-date', title, 'data-relative-time':relative,
    onclick: interactive ? event => {
      event.stopPropagation();
      dateActions(view, message, date, title);
    } : null}, label);
}

function accessibleMessage(view, message) {
  if (!view || state.locked || (view !== state.open && !(view.account === state.account && state.windows.includes(view)))) return false;
  const latest = view.messages.find(row => row.id === message.id);
  return !!latest && !latest.protected && !view.chat?.protected && latest.text === message.text &&
    latest.caption === message.caption && JSON.stringify(latest.formats) === JSON.stringify(message.formats);
}

function dateActions(view, message, date, title) {
  const allowed = () => !message || accessibleMessage(view, message);
  const actions = [[t('Add to calendar'), () => calendarFile(date)]];
  if (allowed()) actions.unshift([t('Copy date'), () => { if (allowed()) copy(title); }]);
  if (message && allowed() && (view.chat?.kind || view.kind) !== 'secret' && message.id > 0) {
    actions.push([t('Create a reminder'), () => reminderSheet(date, async options => {
      if (!allowed()) throw new Error(t('Error'));
      return api('date_reminder', {account:state.account, peer:view.peer, message:message.id, ...options});
    })]);
  }
  sheet(title, actions);
}

// Local import only. Do not send chat content to an external calendar service.
function calendarFile(date) {
  const stamp = d => d.toISOString().replace(/[-:]|\.\d{3}/g, '');
  const lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//TeleGraph//Reminder//EN','BEGIN:VEVENT',
    'UID:' + stamp(date) + '@telegraph.local', 'DTSTAMP:' + stamp(new Date()), 'DTSTART:' + stamp(date),
    'DTEND:' + stamp(new Date(date.getTime() + 3600000)), 'SUMMARY:' + t('Reminder').replace(/[\r\n,;\\]/g, ' '),
    'END:VEVENT','END:VCALENDAR',''];
  const url = URL.createObjectURL(new Blob([lines.join('\r\n')], {type:'text/calendar;charset=utf-8'}));
  const link = h('a', {download:'TeleGraph-' + stamp(date) + '.ics', href:url});
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

const FORMAT_TAGS = { bold: 'b', italic: 'i', underline: 'u', strike: 's', code: 'code' };
function formatText(text, formats, emojis, open = true, message = null, view = null) {
  if (!formats || !formats.length || (state.settings && state.settings.ascii_text)) return richText(text, emojis, open);
  const placed = [];
  let from = 0;
  for (const [id, alt] of emojis || []) {
    const at = text.indexOf(alt, from);
    if (at < 0) continue;
    placed.push([at, at + alt.length, id, alt]); from = at + alt.length;
  }
  const cuts = new Set([0, text.length]);
  for (const [a, b] of formats) { cuts.add(Math.max(0, Math.min(text.length, a))); cuts.add(Math.max(0, Math.min(text.length, b))); }
  for (const [a, b] of placed) { cuts.add(a); cuts.add(b); }
  const points = [...cuts].sort((x, y) => x - y);
  const parts = [];
  for (let i = 0; i < points.length - 1; i++) {
    const a = points[i], b = points[i + 1];
    if (a >= b) continue;
    const block = formats.find(([x, y, style]) => (style === 'date' || style === 'pre') && x <= a && y >= b);
    if (block) {
      // Keep code (including literal URLs) and date labels intact across all
      // cuts. In particular custom-emoji boundaries must not duplicate them.
      const [x, y, style, argument] = block;
      if (a !== Math.max(0, x)) continue;
      const label = text.slice(a, y);
      if (style === 'pre') parts.push(codeBlock(label, argument, open, message, view));
      else parts.push(formattedDateNode(label, argument, open, message, view));
      continue;
    }
    const emoji = placed.find(([x, y]) => x <= a && y >= b);
    const link = open && feature('links') && formats.find(([x, y, style]) => style === 'link' && x <= a && y >= b);
    let node = emoji ? (emoji[0] === a ? customEmoji(emoji[2], emoji[3], open && !link) : null)
      : h('span', {}, ...(open && !link ? linkify(text.slice(a, b)) : [text.slice(a, b)]));
    if (!node) continue;
    for (const [x, y, style, argument] of formats) {
      if (x > a || y < b) continue;
      if (FORMAT_TAGS[style]) node = h(FORMAT_TAGS[style], {}, node);
      else if (style === 'spoiler') node = h('span', { class: 'spoiler', onclick: (event) => { if (!event.currentTarget.classList.contains('shown')) { event.stopPropagation(); event.currentTarget.classList.add('shown'); } } }, node);
      else if (style === 'quote' || style === 'collapsed_quote') node = h('span', { class: 'quote' + (style === 'collapsed_quote' ? ' collapsed' : ''),
        onclick: style === 'collapsed_quote' ? (event) => { event.stopPropagation(); event.currentTarget.classList.toggle('collapsed'); } : null }, node);
    }
    const url = link && messageBrowserUrl(link[3]);
    parts.push(url ? messageLink(url, node) : node);
  }
  return parts;
}

// Text with its custom emoji as pictures. open=false: no links and no pack on tap
// (chat list, reply quotes, reactions), so the tap goes to the row itself.
function richText(text, emojis, open = true) {
  const plain = open ? linkify : (value) => [value];
  if (!emojis || !emojis.length || (state.settings && state.settings.ascii_text)) return plain(text);
  const parts = [];
  let from = 0;
  for (const [id, alt] of emojis) {
    const at = text.indexOf(alt, from);
    if (at < 0) continue;
    if (at > from) parts.push(...plain(text.slice(from, at)));
    parts.push(customEmoji(id, alt, open));
    from = at + alt.length;
  }
  if (from < text.length) parts.push(...plain(text.slice(from)));
  return parts;
}
function stickerUrl(id) {
  const key = String(id);
  return '/sticker?' + resourceAuth() + (key.startsWith('emoji:') ? '&emoji=' + encodeURIComponent(key.slice(6)) : '&id=' + key);
}
// Keep the button in place when the image is replaced by an animation or a fallback.
function emojiStatusBadge(status) {
  if (!status) return null;
  const label = t('Emoji status') + ' · ' + t('View pack');
  const badge=h('button', {type: 'button', class: 'emoji-status', title: label, 'aria-label': label,
    onclick: (event) => {
      event.stopPropagation();
      if (!state.selection) packView({id: status}, true);
    }}, customEmoji(status, '★', false));
  observeStatusTint(badge,String(status));
  return badge;
}
function peerControl({ onclick, ...attrs }, ...children) {
  const node = h('div', { ...attrs, role: 'group' }, ...children);
  node.querySelector('.peer-open').addEventListener('click', onclick);
  return node;
}
function nameWithStatus(name, status, action = false, pressed = null) {
  if (!status && !action) return h('span', { class: 'name', dir: 'auto' }, name);
  // A primary action and an emoji pack need sibling controls in WebKit's accessibility tree.
  const label = action ? h('button', { type: 'button', class: 'label peer-open', dir: 'auto',
    'aria-pressed': pressed == null ? null : String(pressed) }, name) : h('bdi', { class: 'label' }, name);
  return h('span', { class: 'name with-status' }, label, status ? emojiStatusBadge(status) : null);
}

function customEmoji(id, alt, open = true) {
  const img = lazySrc(h('img', { class: 'custom-emoji', alt, title: alt, decoding: 'async',
    onerror: () => img.replaceWith(document.createTextNode(alt)) }), stickerUrl(id));
  animated(img, id);
  if (!open) return img;
  // The animation and its fallback may replace the image while the control has focus.
  return h('button', { type: 'button', class: 'inline-emoji-pack',
    'aria-label': [alt, t('View pack')].filter(Boolean).join(' · '),
    onclick: event => {
      if (state.selection) return;
      event.stopPropagation();
      packView({id}, true);
    } }, img);
}

// Animated stickers and custom emoji (Lottie from TGS, or WebM): the still picture
// first, the animation once it is on screen; paused again when it scrolls away.
const ANIMATION_DATA = new Map();   // id -> Promise of {kind, data|url} (null: still picture)
const PLAYING = new WeakMap();      // element -> {play, pause}
const WEBKIT = PLATFORM === 'iOS' || MAC;
let alphaDecodeQueue = Promise.resolve();
const animationObserver = 'IntersectionObserver' in window ? new IntersectionObserver((entries) => {
  for (const entry of entries) {
    const player = PLAYING.get(entry.target);
    if (player) { if (entry.isIntersecting && animationEnabled()) player.play(); else player.pause(); continue; }
    if (entry.isIntersecting) startAnimation(entry.target);
  }
}, { rootMargin: '80px' }) : null;
function animationEnabled() {
  const settings = state.settings || {};
  return settings.animated_emoji !== false && !settings.reduce_animations;
}
// The Lottie player (about 150 KB of script) loads the first time an animated
// sticker or emoji is shown, not with the app.
let lottieLoading = null;
function ensureLottie() {
  if (window.lottie) return Promise.resolve(window.lottie);
  lottieLoading ||= new Promise((resolve) => {
    const script = h('script', { src: 'vendor/lottie_light.min.js' });
    script.onload = () => resolve(window.lottie || null);
    script.onerror = () => { lottieLoading = null; resolve(null); };
    document.head.append(script);
  });
  return lottieLoading;
}
function animated(img, id) {
  if (!animationObserver || !id) return;
  img.dataset.anim = id;
  animationObserver.observe(img);
}
function loadAnimation(id) {
  if (!ANIMATION_DATA.has(id)) {
    ANIMATION_DATA.set(id, fetch(stickerUrl(id) + '&anim=1').then(async (response) => {
      if (response.status === 204) return null;
      if (!response.ok) throw new Error('Sticker unavailable');
      const type = response.headers.get('content-type') || '';
      if (type.includes('json')) return { kind: 'lottie', data: await response.json() };
      if (type.includes('mp4')) return {kind: 'video', url: stickerUrl(id) + '&anim=1'};
      if (!type.includes('webm')) return null;
      if (!WEBKIT) return {kind: 'video', url: stickerUrl(id) + '&anim=1'};
      const buffer = await response.arrayBuffer();
      const job = alphaDecodeQueue.then(() => decodeWebmAlpha(buffer));
      alphaDecodeQueue = job.catch(() => null);
      const animation = await job;
      if (animation?.opaque) return {kind: 'video', url: stickerUrl(id) + '&anim=1'};
      return animation ? {kind: 'alpha', ...animation} : null;
    }).catch(() => { ANIMATION_DATA.delete(id); return null; }));
    // Decoded canvases are much larger than the downloaded sticker.
    while (ANIMATION_DATA.size > (WEBKIT ? 8 : 128)) ANIMATION_DATA.delete(ANIMATION_DATA.keys().next().value);
  }
  return ANIMATION_DATA.get(id);
}
function playWebmAlpha(box, animation) {
  const {width, height, times, frames} = animation;
  const canvas = h('canvas', {width, height, 'aria-hidden': 'true'});
  box.append(canvas);
  const context = canvas.getContext('2d');
  const last = times.length - 1;
  const period = times[last] + (times[last] - (times[last - 1] ?? -33) || 33);
  let since = null, current = -1, task = null;
  const draw = (now) => {
    if (since === null) since = now;
    const position = (now - since) % period;
    let next = 0;
    while (next < last && times[next + 1] <= position) next++;
    if (next !== current) {
      current = next;
      context.putImageData(frames[next], 0, 0);
    }
    task = requestAnimationFrame(draw);
  };
  const play = () => { if (task === null) task = requestAnimationFrame(draw); };
  const pause = () => { if (task !== null) cancelAnimationFrame(task); task = null; };
  context.putImageData(frames[0], 0, 0);
  return {play, pause, replay: () => { since = null; play(); }, destroy: pause};
}
async function startAnimation(img) {
  const id = img.dataset.anim;
  if (!id || img.dataset.started || !animationEnabled()) return;
  img.dataset.started = '1';
  const animation = await loadAnimation(id);
  if (!animation || !img.isConnected) {
    animationObserver.unobserve(img);
    if (img.isConnected && id.startsWith('emoji:')) img.replaceWith(document.createTextNode(img.alt));
    return;
  }
  const box = h('span', { class: img.className + ' animated', title: img.title,
    role: img.alt ? 'img' : null, 'aria-label': img.alt || null, 'data-anim-id': id });
  const lottie = animation.kind === 'lottie' ? await ensureLottie() : null;
  if (animation.kind === 'lottie' && (!lottie || !img.isConnected)) { animationObserver.unobserve(img); return; }
  if (animation.kind === 'lottie') {
    const once = !!img.closest('.large-emoji, .media.sticker[data-special]');
    const player = lottie.loadAnimation({ container: box, renderer: 'svg', loop: !once, autoplay: true,
      animationData: animation.data, rendererSettings: { preserveAspectRatio: 'xMidYMid meet', progressiveLoad: true } });
    PLAYING.set(box, { play: () => player.play(), replay: () => player.goToAndPlay(0, true), pause: () => player.pause(), destroy: () => player.destroy() });
  } else if (animation.kind === 'alpha') {
    const player = playWebmAlpha(box, animation);
    PLAYING.set(box, player);
    player.play();
  } else {
    const video = h('video', { src: animation.url, autoplay: true, loop: true, muted: true, playsinline: true });
    video.muted = true;
    box.append(video);
    PLAYING.set(box, { play: () => video.play().catch(() => {}), replay: () => { video.currentTime = 0; video.play().catch(() => {}); }, pause: () => video.pause(), destroy: () => video.pause() });
  }
  animationObserver.unobserve(img);
  img.replaceWith(box);
  animationObserver.observe(box);
}

// Intersection observations do not keep detached images or animations alive.
const animationCleanup = new MutationObserver(records => {
  for (const record of records) for (const node of record.removedNodes) {
    if (!(node instanceof Element) || node.isConnected) continue;
    for (const audio of node.querySelectorAll('audio.profile-song')) {
      if (!audio.isConnected) { audio.pause(); audio.removeAttribute('src'); audio.load(); }
    }
    for (const target of node.querySelectorAll('.large-emoji, .media.sticker')) effectObserver?.unobserve(target);
    const elements = [...node.querySelectorAll('img, .animated, [data-anim]')];
    if (node.matches('img, .animated, [data-anim]')) elements.push(node);
    for (const element of elements) {
      if (element.isConnected) continue;
      if (element.tagName === 'IMG') {
        element.lazyObserver?.unobserve(element);
        delete element.lazyObserver; delete element.lazyRoot;
        imageQueue.delete(element); imagesToWatch.delete(element);
      }
      PLAYING.get(element)?.destroy();
      PLAYING.delete(element);
      animationObserver?.unobserve(element);
    }
  }
  for (const [root, observer] of imageObservers) if (root && !root.isConnected) {
    observer.disconnect(); imageObservers.delete(root);
  }
});
animationCleanup.observe(document.body, {subtree: true, childList: true});

// Rows and messages reused after a redraw: animations stopped while they were
// off the page start again (from the still picture, as the first time).
function reviveAnimations(scope) {
  if (!animationObserver || !scope) return;
  for (const element of scope.querySelectorAll('.animated, [data-anim]')) {
    if (!element.classList.contains('animated')) { animationObserver.observe(element); continue; }
    if (PLAYING.has(element)) { animationObserver.observe(element); continue; }
    const id = element.dataset.animId;
    if (!id) continue;
    const alt = element.getAttribute('aria-label') || '';
    const img = lazySrc(h('img', { class: element.className.replace(/\banimated\b/, '').trim(), alt, title: element.title || null,
      decoding: 'async', onerror: () => img.replaceWith(document.createTextNode(alt)) }), stickerUrl(id));
    element.replaceWith(img);
    animated(img, id);
  }
}

function messageBrowserUrl(value) {
  if (!value || /[\s\u0000-\u001f\u007f]/u.test(value)) return null;
  try {
    const url = new URL(/^[a-z][a-z0-9+.-]*:/i.test(value) ? value : 'https://' + value);
    if (['http:', 'https:'].includes(url.protocol) && url.hostname && !url.username && !url.password) return url.href;
  } catch (error) {}
  return null;
}
function messageLink(url, label) {
  return h('a', {href: url, target: '_blank', rel: 'noopener',
    onclick: event => { event.preventDefault(); event.stopPropagation(); if (!state.selection) openUrl(url); }}, label);
}
function linkify(text) {
  if (!feature('links')) return text ? [text] : [];
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(LINK)) {
    const value = match[2] || match[4] || match[0];
    const start = match.index + match[0].length - value.length;
    if (start > last) parts.push(text.slice(last, start));
    const mention = value[0] === '@';
    if (mention || value[0] === '#') {
      parts.push(h('a', {href: '#', onclick: event => {
        event.preventDefault(); event.stopPropagation();
        if (state.selection) return;
        if (mention) openTelegramName(value.slice(1)); else searchInChat(value);
      }}, value));
    } else {
      const target = /^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$/i.test(value) ? 'mailto:' + value : messageBrowserUrl(value);
      parts.push(target ? messageLink(target, value) : value);
    }
    last = start + value.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

async function openTelegramName(name) {
  const account = state.account;
  try {
    const chat = await api('resolve', {value: '@' + name});
    if (account === state.account) await openChat(chat.id, true, chat);
  } catch (error) { if (account === state.account) toast(error.message, 'error'); }
}

// 5.1.1: where a forwarded message came from (forward_origin.py): that chat or channel at that message (a public
// channel not joined opens as a preview with «Join»), or Telegram's notice when it is hidden or private.
async function openForwardOrigin(message) {
  const open = state.open, account = state.account;
  if (!open || open.forumList || state.selection || open.forwardOpening) return;
  open.forwardOpening = true;
  let found;
  try { found = await api('forward_origin', {peer: open.peer, id: message.id, account}); }
  catch (error) { if (account === state.account) toast(error.message, 'error'); return; }
  finally { open.forwardOpening = false; }
  if (account !== state.account || state.open !== open || !found) return;
  if (found.notice) { toast(found.notice); return; }
  if (!found.chat) return;
  if (found.chat.id !== open.peer) await openChat(found.chat.id, true, found.chat);
  else if (found.message === message.id) return;
  if (found.message && account === state.account && state.open?.peer === found.chat.id) jumpTo(found.message);
}

let miniViewer = null;
function openBotApp(chat) {
  const name = chat.bot_username;
  if (!chat.bot_has_main_app || !/^[a-zA-Z][a-zA-Z0-9_]{0,31}$/.test(name || '')) return;
  const account = state.account, revision = state.accountRevision;
  const current = () => !state.locked && state.stage === 'ready' && state.account === account && revision === state.accountRevision;
  const url = 'https://t.me/' + name + '?startapp';
  const fallback = () => { if (current()) confirmThen(t('Open in Telegram') + ' · @' + name, () => {
    if (current()) openUrl(url);
  }, 'primary'); };
  // Only an ephemeral, sandboxed browsing context may receive a signed URL.
  // Public links are the only thing ever handed to the OS.
  if (typeof HTMLIFrameElement === 'undefined' || !('credentialless' in HTMLIFrameElement.prototype)) return fallback();
  confirmThen(t('Open mini app?') + ' · @' + name, async () => {
    if (!current() || miniViewer) return;
    const frame = h('iframe', {sandbox:'allow-forms allow-scripts allow-same-origin', referrerpolicy:'no-referrer', title:chat.name});
    frame.credentialless = true;
    const close = () => {
      if (miniViewer !== viewer) return;
      miniViewer = null;
      clearTimeout(watch); clearInterval(timer);
      window.removeEventListener('message', receive);
      window.removeEventListener('resize', viewport);
      frame.remove(); document.removeEventListener('keydown', escape); dialog.remove();
      if (session) api('mini_app_session', {account, session, action:'close'}).catch(() => {});
    };
    const external = () => { close(); fallback(); };
    let session, origin, timer, watch, full = false, confirmExit = false;
    const exit = () => {
      if (!confirmExit || window.confirm(t('Close mini app?'))) close();
    };
    const bar = h('div', {class:'actions'}, button(t('Close'), exit), h('bdi', {}, chat.name),
      button(t('Full screen'), () => fullscreen(!full)), button(t('Open in Telegram'), external));
    const actions = h('div', {class:'actions'});
    let loaded = false;
    frame.addEventListener('load', () => {
      if (!frame.hasAttribute('src')) return;
      if (loaded) {
        actions.replaceChildren();
        confirmExit = false;
      }
      loaded = true;
      viewport();
    });
    const dialog = h('div', {class:'bot-app', role:'dialog', 'aria-label':chat.name}, bar, frame, actions);
    const viewer = miniViewer = {close, current};
    const emit = (eventType, eventData = {}) => {
      if (current() && origin && miniViewer === viewer) frame.contentWindow?.postMessage(JSON.stringify({eventType, eventData}), origin);
    };
    const viewport = () => emit('viewport_changed', {height:frame.clientHeight, width:frame.clientWidth, is_expanded:true, is_state_stable:true});
    function fullscreen(value) {
      full = value;
      dialog.classList.toggle('expanded', value);
      bar.querySelectorAll('button')[1].textContent = t(full ? 'Exit full screen' : 'Full screen');
      emit('fullscreen_changed', {is_fullscreen:full, blur_enabled:false});
      viewport();
    }
    function receive(event) {
      if (!current() || !origin || event.source !== frame.contentWindow || event.origin !== origin ||
          typeof event.data !== 'string' || event.data.length > 32768) return;
      let message;
      try { message = JSON.parse(event.data); } catch { return; }
      const data = message?.eventData || {};
      switch (message?.eventType) {
        case 'web_app_ready': clearTimeout(watch); viewport(); break;
        case 'web_app_request_theme': emit('theme_changed', {theme_params:{}}); break;
        case 'web_app_request_viewport': viewport(); break;
        case 'web_app_request_safe_area': case 'web_app_request_content_safe_area':
          emit(message.eventType.includes('content') ? 'content_safe_area_changed' : 'safe_area_changed',
               {top:0, bottom:0, left:0, right:0}); break;
        case 'web_app_close': close(); break;
        case 'web_app_request_fullscreen': fullscreen(true); break;
        case 'web_app_exit_fullscreen': fullscreen(false); break;
        case 'web_app_setup_closing_behavior': confirmExit = data.need_confirmation === true; break;
        case 'web_app_setup_main_button': case 'web_app_setup_secondary_button': {
          const main = message.eventType === 'web_app_setup_main_button';
          const id = main ? 'main_button_pressed' : 'secondary_button_pressed';
          actions.querySelector('.' + id)?.remove();
          const label = typeof data.text === 'string' ? [...data.text.trim()].slice(0,128).join('') : '';
          if (data.is_visible === true && /[^\s\p{Cf}\p{Cc}\uFE0E\uFE0F]/u.test(label)) {
            const action = button(label, () => emit(id), id + (main ? ' primary' : ''));
            action.disabled = data.is_active === false;
            actions.append(action);
          }
          viewport(); break;
        }
      }
    }
    const escape = event => { if (event.key === 'Escape') { event.preventDefault(); exit(); } };
    document.addEventListener('keydown', escape);
    try {
      const launch = await api('mini_app_open', {account, platform:'web', theme:{}, peer:chat.id, main:true});
      session = launch.session;
      if (miniViewer !== viewer || !current()) {
        if (miniViewer === viewer) close();
        else api('mini_app_session', {account, session, action:'close'}).catch(() => {});
        return;
      }
      const destination = new URL(launch.url);
      if (destination.protocol !== 'https:' || destination.origin === location.origin) return external();
      origin = destination.origin;
      window.addEventListener('message', receive);
      window.addEventListener('resize', viewport);
      frame.src = launch.url;
      document.body.append(dialog);
      if (launch.fullscreen) fullscreen(true);
      watch = setTimeout(() => {
        if (miniViewer === viewer) actions.append(button(t('Retry'), () => { close(); openBotApp(chat); }));
      }, 20000);
      timer = setInterval(async () => {
        if (!current()) return close();
        try {
          const result = await api('mini_app_session', {account, session, action:'prolong'});
          if (result.active === false) close();
        } catch { /* a connection loss is not a request to discard the app */ }
      }, 50000);
    } catch { if (miniViewer === viewer) external(); }
  }, 'primary');
}

function greetingCard(view, label) {
  const account = state.account, revision = state.accountRevision, peer = view.peer;
  const box = h('div', {class:'empty greeting', role:'status'}, t(label));
  if (!view.historyLoaded || view.thread || view.preview || view.chat?.kind !== 'user' || view.chat.is_self ||
      peer <= 0 || view !== state.open || view.historyFailed) return box;
  const current = () => state.open === view && state.account === account && state.accountRevision === revision &&
    !state.locked && !view.messages.length && box.isConnected;
  if (!view.greeting) view.greeting = api('greeting', {account, peer}).catch(() => null);
  view.greeting.then(intro => {
    if (!current() || !intro) return;
    const sticker = intro.sticker;
    box.replaceChildren(h('strong', {}, intro.title || (intro.business ? '' : t('No messages yet'))),
      h('p', {}, intro.description || (!intro.business && sticker ? t('Send a message or tap the sticker') : '')));
    if (!sticker?.id) return;
    const send = h('button', {class:'btn', 'aria-label':t('Send sticker'), onclick: async () => {
      if (!current() || send.disabled) return;
      send.disabled = true;
      const destination = sendDestination(view);
      try {
        await api('send_sticker', {...destination, id:sticker.id});
        if (current()) consumeReply(view, destination.reply_to);
      } catch (error) { if (current()) { send.disabled = false; toast(error.message, 'error'); } }
    }}, h('img', {src:stickerUrl(sticker.id), alt:sticker.emoji || '👋', width:144, height:144}));
    box.append(send);
  });
  return box;
}

function editBusinessIntro(data) {
  const account = state.account, intro = data.business_intro || {};
  let sticker = intro.sticker || null, busy = false;
  const title = h('input', {maxlength:32, value:intro.title || ''}), description = h('textarea', {maxlength:70}, intro.description || '');
  const list = h('div', {class:'intro-picker'});
  const selected = h('div', {class:'actions'});
  const choose = id => {
    sticker = id; selected.replaceChildren();
    if (id) selected.append(h('img', {src:stickerUrl(id), width:72, height:72}), button(t('Remove'), () => choose(null)));
  };
  choose(sticker);
  const packs = h('select', {'aria-label':t('Stickers')}, h('option', {value:''}, t('Recent')), h('option', {value:'favourites'}, t('Favorites')));
  const load = () => {
    const pack = packs.value || null;
    attempt(() => api('sticker_documents', {pack}), docs => {
      if (account !== state.account || (packs.value || null) !== pack) return;
      list.replaceChildren(...docs.filter(doc => doc.id).map(doc => h('button', {class:'btn', onclick:() => choose(doc.id)},
        h('img', {loading:'lazy', src:stickerUrl(doc.id), width:62, height:62, alt:doc.emoji || ''}))));
    });
  };
  packs.onchange = load;
  attempt(() => api('sticker_packs', {custom:false}), items => {
    for (const pack of items) packs.append(h('option', {value:pack.id}, pack.title));
  });
  formSheet(t('Business introduction'), [labelled(t('Title'), title), labelled(t('Description'), description), selected, packs, list],
    t('Guardar'), async () => {
      if (busy || state.account !== account || state.locked) return false;
      busy = true;
      try {
        await api('business_intro', {account, title:title.value, description:description.value, sticker});
        if (state.account === account) refreshProfile();
        return true;
      } catch (error) { toast(error.message, 'error'); return false; }
      finally { busy = false; }
    });
  load();
}

// A song is chosen from the account's own chats. Never share a local file or send a message to pick it.
function chooseProfileSong() {
  const account = state.account, revision = state.accountRevision;
  const query = h('input', {type:'search', maxlength:160, placeholder:t('Search music in your chats')});
  const list = h('div', {class:'profile-music-picker', style:'max-height:42vh;overflow:auto;overscroll-behavior:contain'});
  const valid = () => list.isConnected && state.account === account && state.accountRevision === revision && !state.locked;
  let saving = false, previous;
  const add = async (item, target) => {
    if (!valid() || saving) return;
    saving = target.disabled = true;
    try {
      await api('profile_music_save', {account, peer:item.peer, id:String(item.message), expected:item.id});
      if (state.account !== account || state.accountRevision !== revision || state.locked) return;
      if (valid()) closeSheet();
      musicChanged();
      toast(t('Saved.'));
    } catch (error) { if (valid()) toast(error.message, 'error'); }
    finally { saving = target.disabled = false; }
  };
  const search = async () => {
    if (!valid() || saving) return false;
    previous?.abort();
    const request = previous = new AbortController();
    list.replaceChildren(h('div', {class:'muted'}, t('Cargando...')));
    try {
      const songs = await api('profile_music_search', {account, query:query.value.trim()}, request.signal);
      if (!valid() || request.signal.aborted) return false;
      list.replaceChildren(...songs.map(item => h('div', {class:'setting', style:'flex-wrap:wrap'},
        h('span', {style:'min-width:8em;overflow-wrap:anywhere'},
          [item.performer,item.title].filter(Boolean).join(' – ') || t('Music')),
        button(t('Add to profile'), event => add(item, event.currentTarget)))));
      if (!songs.length) list.append(h('div', {class:'muted'}, t('No results.')));
      list.scrollTop = 0;
    } catch (error) {
      if (valid() && !request.signal.aborted) list.replaceChildren(h('div', {role:'alert'}, error.message));
    }
    return false;
  };
  query.onkeydown = event => {
    if (event.key === 'Enter' && !event.isComposing) { event.preventDefault(); search(); }
  };
  formSheet(t('Add music'), [labelled(t('Search music in your chats'), query), list], t('Buscar'), search);
  search();
}

function musicChanged() {
  for (const key of Object.keys(state.profileTabs || {}))
    if (key.endsWith(':profile_music')) delete state.profileTabs[key];
  if (state.profile?.is_self) refreshProfile();
}

function addSongFromChat(message, peer) {
  const account = state.account, revision = state.accountRevision;
  const valid = () => state.account === account && state.accountRevision === revision && !state.locked;
  let saving = false;
  return async () => {
    if (saving || !valid()) return;
    saving = true;
    try {
      await api('profile_music_save', {account, peer, id:String(message.id)});
      if (valid()) { musicChanged(); toast(t('Saved.')); }
    } catch (error) { if (valid()) toast(error.message, 'error'); }
    finally { saving = false; }
  };
}

// A download, thumbnail, muted loop or failed attempt never marks the note as heard.
function notePlayed(message, peer, account, revision) {
  if (!message.media_unread || message.out || (!message.voice && !message.round) || state.locked ||
      state.account !== account || revision !== state.accountRevision || state.open?.preview) return;
  message.media_unread = false;
  const view=state.open;
  api('played', {account, peer, id:message.id}).then(result=>{
    if (state.account===account && state.open===view && view?.peer===peer &&
        Number.isInteger(result?.mention_count) && reactionSource(view)) {
      message.unseen_mention=false;
      reactionSource(view).mentions=result.mention_count;
      syncMentions(view);
    }
  }).catch(() => {});
}

function musicQueue(items, account, profile, redraw) {
  const audio = h('audio', {controls:true, preload:'none', class:'profile-song'});
  const now = h('strong', {}, t('Music'));
  let current = -1, shuffle = false, saving = false;
  const revision = state.accountRevision;
  const action = button(t('Add to profile'), () => buttons[current]?.click());
  const update = () => {
    const row = buttons[current];
    action.hidden = !row;
    if (row) { action.textContent = row.textContent; action.disabled = row.disabled || saving; }
  };
  action.hidden = true;
  const owner = () => audio.isConnected && revision === state.accountRevision && account === state.account && !state.locked && state.profile?.id === profile.id;
  const play = index => {
    if (!owner() || !items[index]) return;
    current = index;
    update();
    const item = items[index];
    now.textContent = [item.performer,item.title].filter(Boolean).join(' – ') || t('Music');
    audio.src = '/profile-music?' + resourceAuth() + '&account=' + encodeURIComponent(account) + '&id=' + encodeURIComponent(item.id);
    audio.play().catch(() => { if (owner()) toast(t('Media unavailable.'), 'error'); });
  };
  const advance = () => play(shuffle && items.length > 1 ? (current + 1 + Math.floor(Math.random()*(items.length-1))) % items.length : current + 1);
  audio.onended = advance;
  const controls = h('div', {class:'actions'}, button(t('Previous'), () => play(current-1)), button(t('Next'), advance),
    button(t('Shuffle'), e => e.currentTarget.setAttribute('aria-pressed', String(shuffle = !shuffle))),
    button(t('Repeat'), e => e.currentTarget.setAttribute('aria-pressed', String(audio.loop = !audio.loop))));
  const buttons = [];
  const songs = items.map((item, index) => {
    const toggle = button('', async () => {
      if (saving || toggle.disabled || !owner()) return;
      saving = toggle.disabled = true;
      update();
      try {
        await api('profile_music_save', {account,id:item.id,remove:toggle.saved});
        if (!owner()) return;
        toggle.update(!toggle.saved);
        if (profile.is_self) { items.splice(index,1); redraw(true); refreshProfile(); }
        else toast(t('Saved.'));
      } catch (err) { if (owner()) toast(err.message, 'error'); }
      finally { saving = toggle.disabled = false; update(); }
    });
    toggle.update = saved => { toggle.saved = saved; toggle.textContent = t(saved ? 'Remove from profile' : 'Add to profile'); };
    toggle.update(!!profile.is_self);
    toggle.disabled = !profile.is_self;
    buttons.push(toggle);
    return h('div', {class:'setting',style:'flex-wrap:wrap;overflow-wrap:anywhere'}, button('▶ ' + ([item.performer,item.title].filter(Boolean).join(' – ') || t('Audio')), () => play(index)),
      h('span', {class:'muted'}, item.duration ? clockTime(item.duration) : ''), toggle);
  });
  if (!profile.is_self) api('profile_music_ids', {account}).catch(() => []).then(ids => {
    if (!owner()) return;
    const known = new Set(ids);
    buttons.forEach((b,i) => { b.update(known.has(items[i].id)); b.disabled = false; });
    update();
  });
  return [now, audio, controls, action, ...songs];
}

async function openUrl(url) {
  try {
    const result = await api('open_url', { url });
    if (!result.opened) window.open(url, '_blank', 'noopener');
  } catch (error) { toast(error.message, 'error'); }
}

// A link preview: site, title, description and photo; tap opens the link.
function webpageNode(message) {
  const page = message.webpage, peer = state.open?.peer;
  const card = h('div', { class: 'webpage', role: 'link', tabindex: 0,
    onclick: (event) => {
      event.stopPropagation();
      const url = messageBrowserUrl(page.url);
      if (url && !state.selection) openUrl(url);
    } },
    page.site ? h('div', { class: 'site' }, page.site) : null,
    page.title ? h('div', { class: 'title' }, page.title) : null,
    page.description ? h('div', { class: 'description' }, page.description) : null);
  if (page.photo && peer != null && state.settings?.photo_previews !== false) card.append(h('img', { alt: '', loading: 'lazy', decoding: 'async',
    src: '/media?' + resourceAuth() + '&peer=' + peer + '&id=' + message.id + '&thumb=1',
    onerror: (event) => event.target.remove() }));
  if (message.preview_size==='small') card.classList.add('small-preview');
  return card;
}

function fileNode(message) {
  if (message.visual || !['file', 'audio'].includes(message.kind) || message.service) return null;
  const peer = state.open.peer;
  const box = h('div', { class: 'file', onclick: (event) => event.stopPropagation() });
  if (message.kind === 'audio') {
    const account = state.account, revision = state.accountRevision;
    const player = h('audio', { controls: true, preload: message.voice ? 'metadata' : 'none', src: audioUrl(peer, message.id) });
    box.append(player);
    if (message.voice && message.media_unread) {
      const dot = h('span', {'aria-hidden':true}, '•');
      box.append(dot);
      player.addEventListener('playing', () => {
        if (!player.isConnected || player.muted || player.volume === 0) return;
        notePlayed(message, peer, account, revision);
        if (!message.media_unread) dot.remove();
      });
    } else if (!message.voice && !message.protected && !state.open.chat?.protected && state.open.chat?.kind !== 'secret') {
      box.append(button(t('Add to profile'), addSongFromChat(message, peer)));
    }
  }
  const label = message.voice ? t('Voice message') + (message.duration ? ' · ' + clockTime(message.duration) : '')
    : message.kind === 'audio' && (message.title || message.performer) ? [message.performer, message.title].filter(Boolean).join(' – ')
    : (message.filename || t('File')) + (message.size ? ' · ' + humanSize(message.size) : '');
  box.append(h('span', { class: 'name' }, label),
    button(t('Open'), () => openFile(message)), button(t('Save'), () => openFile(message, state.open.peer, 'save')),
    button(t('Share'), () => openFile(message, state.open.peer, 'share')));
  return box;
}

// Downloads the file once (the core keeps it), then opens, saves or shares it.
function openFile(message, peer = state.open.peer, action = 'file', report = toast) {
  return downloads.start(message, peer, action);
}
async function openNativeMedia(request, action, report) {
  keepUnlocked(action === 'save' ? 30 : 120);
  report(t('Downloading…'));
  try {
    const result = await request();
    if (!result.opened) { report(t('Could not open the file.'), 'error'); return false; }
    const saved = action === 'save' && PLATFORM === 'Android';
    if (saved || report !== toast) report(saved ? t('Saved to Downloads/TG-ASCII.') : '');
    return true;
  } catch (error) { report(error.message, 'error'); return false; }
}

// Voice messages are Ogg/Opus; WebKit (iOS, Mac) plays the same audio from CAF.
const audioUrl = (peer, id) => mediaUrl(peer, id, false) + (PLATFORM === 'iOS' || MAC ? '&play=caf' : '');
const stagedUrl = (key) => '/staged?' + resourceAuth() + '&key=' + encodeURIComponent(key);
const clockTime = (seconds) => { seconds = Math.max(0, Math.round(seconds)); return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0'); };

// voice messages (desktop: Attach › Record voice message) ---------------------------
// Tap ◉: record; Stop to listen before sending, Send, or Cancel.
async function voiceRecorder() {
  if (!state.open || state.voice) return;
  const open = state.open;
  const destination = sendDestination(open);
  const capture = crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');
  const layer = document.getElementById('sheet-layer');
  const clock = h('div', { class: 'voice-clock' }, '0:00');
  const meter = h('div', { class: 'voice-meter' }, '');
  const status = h('div', { class: 'muted small' }, t('Preparing the microphone…'));
  const actions = h('div', { class: 'voice-actions' });
  const panel = h('div', { class: 'sheet voice', onclick: (event) => event.stopPropagation() },
    h('h3', {}, t('Voice message')), status, clock, meter, actions);
  layer.replaceChildren(panel); activateSheet(layer);
  if (!layer.contains(panel)) return;
  state.voice = {peer: open.peer, capture};
  let timer = null, recorded = null, finished = false, recording = false;
  const close = () => {
    finished = true; recording = false; clearTimeout(timer);
    if (state.voice?.capture === capture) state.voice = null;
    panel.onDismiss = null;
    if (layer.contains(panel)) closeSheet();
  };
  const cancel = () => {
    api('voice_cancel', { capture, keys: recorded && !sending ? [recorded.key, recorded.preview] : [] }).catch(() => {});
    close();
  };
  layer.onclick = () => {};  // a stray tap outside must not throw the recording away
  let sending = false;
  panel.onDismiss = cancel;
  const sendNow = async (result) => {
    if (sending) return false;
    if (state.open !== open || state.account !== destination.account) { cancel(); return true; }
    sending = true;
    const sent = await attempt(() => api('send_voice', {...destination, key: result.key, preview: result.preview, duration: result.duration}));
    sending = false;
    if (!sent) return false;
    close();
    consumeReply(open, destination.reply_to);
    return true;
  };
  const stop = async (andSend) => {
    recording = false; clearTimeout(timer);
    actions.replaceChildren();
    status.textContent = t('Saving…');
    try {
      recorded = await api('voice_stop', {capture});
    } catch (error) { if (!finished) { toast(error.message, 'error'); close(); } return; }
    if (finished) { api('voice_cancel', { capture, keys: [recorded.key, recorded.preview] }).catch(() => {}); return; }
    if (andSend && await sendNow(recorded)) return;
    status.textContent = t('Listen before sending');
    clock.textContent = clockTime(recorded.duration);
    meter.replaceChildren(h('audio', { controls: true, preload: 'auto', src: stagedUrl(PLATFORM === 'iOS' || MAC ? recorded.preview : recorded.key) }));
    actions.replaceChildren(
      h('button', { class: 'btn primary', onclick: () => sendNow(recorded) }, t('Enviar')),
      h('button', { class: 'btn', onclick: () => { api('voice_cancel', { capture, keys: [recorded.key, recorded.preview] }).catch(() => {}); close(); voiceRecorder(); } }, t('Record again')),
      h('button', { class: 'btn danger', onclick: cancel }, t('Delete')));
  };
  actions.append(h('button', { class: 'btn', onclick: cancel }, t('Cancelar')));
  try {
    await api('voice_start', {capture, account: destination.account});
  } catch (error) { if (!finished) { toast(error.message, 'error'); close(); } return; }
  if (finished) { api('voice_cancel', {capture}).catch(() => {}); return; }
  status.textContent = t('Recording…');
  actions.replaceChildren(
    h('button', { class: 'btn primary', onclick: () => stop(true) }, t('Enviar')),
    h('button', { class: 'btn', onclick: () => stop(false) }, t('Stop')),
    h('button', { class: 'btn danger', onclick: cancel }, t('Cancelar')));
  recording = true;
  const readLevel = async () => {
    try {
      const info = await api('voice_level', {capture});
      if (finished || !recording || !info.recording) return;
      clock.textContent = '● ' + clockTime(info.seconds);
      const bars = Math.round(info.level * 20);
      meter.textContent = '█'.repeat(bars) + '░'.repeat(20 - bars);
    } catch (error) { /* the next tick tries again */ }
    finally {
      if (!finished && recording) timer = setTimeout(readLevel, 250);
    }
  };
  timer = setTimeout(readLevel, 250);
}

// media (phase 2) ---------------------------------------------------------------
function mediaUrl(peer, id, thumb, viewing = false, stream = '') {
  const owner = WINDOW_ACCOUNT === null && state.account ? '&window_account=' + encodeURIComponent(state.account) : '';
  const quality = viewing && !thumb && !state.settings?.advanced_features?.media_originals ? '&quality=display' : '';
  return '/media?' + resourceAuth() + owner + '&peer=' + peer + '&id=' + id + '&thumb=' + (thumb ? 1 : 0) +
    quality + (!thumb && stream ? '&stream=' + encodeURIComponent(stream) : '');
}

// A preview picture that takes its final size before it arrives (the core sends
// the media's proportions), so loading it never pushes the conversation around.
function mediaImage(message, src) {
  const img = lazySrc(h('img', { decoding: 'async', alt: '' }), src);
  const ratio = message.w > 0 && message.h > 0 ? message.w / message.h : 0;
  if (ratio) {
    img.classList.add('sized');
    img.style.setProperty('--ar', Math.min(4, Math.max(0.25, ratio)).toFixed(4));
  }
  return img;
}

function mediaNode(message) {
  const peer = state.open.peer;
  const wrap = h('div', { class: 'media ' + message.kind,
    ...(message.kind === 'sticker' || state.selection ? {} : {role:'button', 'aria-haspopup':'dialog',
      'aria-label':t(message.kind === 'video' ? 'Vídeo' : message.kind === 'gif' ? 'GIF' : 'Foto')}),
    onclick: (event) => {
      event.stopPropagation();
      if (state.selection) return;
      // Desktop: a sticker opens its whole pack (send one, or save the pack).
      if (message.kind === 'sticker') { if (message.sticker_id && !message.sticker_effect) packView({ id: message.sticker_id }, false); }
      else viewer(message, peer);
    } });
  if ((state.settings?.inline_media === false || state.settings?.photo_previews === false) && message.kind !== 'sticker') {
    // "Show media in the chat" off: a placeholder; the photo opens in the viewer.
    wrap.append(h('span', { class: 'meta media-placeholder' }, (message.kind === 'video' ? '▶ ' : '▣ ') + t(message.kind === 'video' ? 'Vídeo' : 'Foto')));
    return wrap;
  }
  const img = mediaImage(message, mediaUrl(peer, message.id, true));
  img.addEventListener('error', () => { wrap.replaceChildren(h('span', { class: 'meta' }, '[' + (message.filename || message.kind) + ']')); });
  wrap.append(img);
  if (message.kind === 'sticker') {
    if (message.sticker_effect) wrap.dataset.special = '1';
    if (message.sticker_id) animated(img, message.sticker_id);
  } else {
    wrap.classList.add('fitted-media');
    img.addEventListener('load', () => {
      if (img.naturalWidth && img.naturalHeight && img.naturalWidth / img.naturalHeight < 1.65)
        wrap.style.setProperty('--photo-backdrop', 'url(' + JSON.stringify(img.currentSrc || img.src) + ')');
    }, {once: true});
  }
  if (message.kind === 'video') wrap.append(h('span', { class: 'play' }, '▶'));
  return wrap;
}

function syncMediaInert() {
  document.getElementById('app').inert = !document.getElementById('sheet-layer').hidden ||
    !!document.querySelector('.media-viewer[open]');
}

function mediaDialog(title) {
  document.querySelector('.media-viewer[open]')?.close();
  const layer = h('dialog', { class: 'media-viewer', 'aria-label': title, onclose: () => {
    if (layer._esc) { document.removeEventListener('keydown', layer._esc); layer._esc = null; }
    if (layer._fsSync) { document.removeEventListener('fullscreenchange', layer._fsSync); layer._fsSync = null; }
    if (document.fullscreenElement === layer) document.exitFullscreen?.().catch(() => {});
    layer.remove();
    syncMediaInert();
  } });
  // <dialog> arrived in Safari 15.4. Before it the element is a plain one: give it the open state,
  // show() and close() with its «close» event, so photos and videos open on iOS 15.0–15.3 too.
  if (typeof layer.show !== 'function') {
    Object.defineProperty(layer, 'open', {configurable: true,
      get() { return layer.hasAttribute('open'); }, set(value) { layer.toggleAttribute('open', !!value); }});
    layer.show = layer.showModal = () => layer.setAttribute('open', '');
    layer.close = () => {
      if (!layer.hasAttribute('open')) return;
      layer.removeAttribute('open');
      layer.dispatchEvent(new Event('close'));
    };
  }
  document.body.append(layer);
  return layer;
}

function toggleMediaFullscreen(layer, toggleBtn = null) {
  if (!layer?.open) return;
  const next = !layer.classList.contains('immersive');
  layer.classList.toggle('immersive', next);
  if (toggleBtn) {
    const label = t(next ? 'Exit full screen' : 'Full screen');
    toggleBtn.setAttribute('aria-pressed', String(next));
    toggleBtn.setAttribute('aria-label', label);
    toggleBtn.title = label;
  }
  if (!layer._fsControls) {
    const exitBtn = symbolButton('⛶', t('Exit full screen'), () => toggleMediaFullscreen(layer, layer._fsBtn));
    const closeBtn = symbolButton('×', t('Close'), () => layer.close());
    layer._fsControls = h('div', { class: 'fs-controls' }, exitBtn, closeBtn);
  }
  if (!layer._fsControls.isConnected) layer.append(layer._fsControls);
  if (!layer._fsSync) {
    layer._fsSync = () => {
      if (!document.fullscreenElement && layer.classList.contains('immersive') && layer._fsNative) {
        layer._fsNative = false;
        layer.classList.remove('immersive');
        if (layer._fsBtn) layer._fsBtn.setAttribute('aria-pressed', 'false');
      }
    };
    document.addEventListener('fullscreenchange', layer._fsSync);
  }
  if (next && !document.fullscreenElement && typeof layer.requestFullscreen === 'function') {
    layer.requestFullscreen().then(() => { layer._fsNative = true; }).catch(() => {});
  } else if (!next && document.fullscreenElement === layer) {
    layer._fsNative = false;
    document.exitFullscreen?.().catch(() => {});
  }
}

function openMediaDialog(layer) {
  if (!layer.open) layer.show();
  layer.setAttribute('aria-modal', 'true');
  layer.tabIndex = -1;
  document.getElementById('app').inert = true;
  if (!layer._esc) {
    layer._esc = (event) => {
      if (!layer.open || !document.getElementById('sheet-layer').hidden) return;
      if ((event.key === 'f' || event.key === 'F' || event.key === 'F11') &&
          !event.ctrlKey && !event.metaKey && !event.altKey &&
          !event.target?.matches?.('input, textarea, select') && layer._fsBtn) {
        event.preventDefault();
        toggleMediaFullscreen(layer, layer._fsBtn);
        return;
      }
      if (event.key === 'Escape') {
        event.preventDefault();
        if (layer.classList.contains('immersive')) toggleMediaFullscreen(layer, layer._fsBtn);
        else layer.close();
      }
    };
    document.addEventListener('keydown', layer._esc);
  }
  layer.focus({ preventScroll: true });
}


// Photo/video viewer. Swipe left or right (or ‹ ›, arrow keys) for the other
// photos and videos of the same chat or shared-media list.
function viewer(message, peer = state.open.peer, shared = null, floating = null) {
  const revision = state.accountRevision, account = state.account;
  const layer = mediaDialog(t('Shared media'));
  const initialOpen = floating || (state.open?.peer === peer ? state.open : null);
  const chat = (initialOpen?.chat?.id === peer && initialOpen.chat) || state.chats.find(row => row.id === peer) ||
    {id: peer, name: shared?.name || floating?.name || String(peer), kind: floating?.kind};
  const origin = {account, peer, chat, thread: shared ? null : initialOpen?.thread, floating};
  const currentOpen = () => {
    if (floating) return state.windows.includes(floating) ? floating : null;
    const open = state.open;
    return open?.peer === peer && open.thread?.root === initialOpen?.thread?.root &&
      open.thread?.source === initialOpen?.thread?.source && open.thread?.post === initialOpen?.thread?.post &&
      open.topic?.id === initialOpen?.topic?.id ? open : null;
  };
  const active = () => account === state.account && revision === state.accountRevision && !state.locked &&
    (shared ? state.shared === shared && state.view === 'shared' : !!currentOpen());
  const visual = item => item.visual && ['image', 'video', 'gif'].includes(item.kind) &&
    (!shared || shared.kind !== 'photos_only' || item.kind === 'image') &&
    (!shared || shared.kind !== 'videos' || item.kind === 'video');
  const images = new Map([[message.id, message]]);
  const stream = globalThis.crypto?.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2);
  let entries;
  function collect() {
    for (const item of (shared?.items || currentOpen()?.messages || [])) if (visual(item)) images.set(item.id, item);
    entries = [...images.values()].sort((a, b) => a.id - b.id);
  }
  collect();
  const more = () => active() && state.connection !== 'offline' &&
    (shared ? !shared.galleryDone : !currentOpen().done);
  async function load() {
    if (shared) {
      await loadSharedPage(shared);
    } else if (!await loadOlder(true, currentOpen())) {
      throw new Error(t('Media unavailable.'));
    }
    if (active()) collect();
  }
  let historyTarget = null;
  async function syncChat(item, live) {
    if (!shared) return;
    historyTarget = item.id;
    const open = currentOpen();
    while (live() && historyTarget === item.id && open && open === currentOpen() && !open.thread &&
      !open.done && open.messages.length && open.messages[0].id > item.id) {
      if (!await loadOlder(false, open)) break;
    }
  }
  presentGallery({layer, title: t('Shared media'), items: () => entries, selected: message,
    source: (item, thumb) => mediaUrl(peer, item.id, thumb, true,
      item.kind === 'video' || item.kind === 'gif' ? stream : ''), olderStep: -1, hasMore: more, loadPage: load,
    goToMessage: (item, close) => revealGalleryMessage(item, origin, close), allowSystemPlayer: true,
    exportItem: (initialOpen?.chat || state.chats.find(chat => chat.id === peer))?.protected ? null :
      (item, action, report) => openFile(item, peer, action, report), active, onSelected: syncChat,
    onPlaying: item => { if (active() && item.round) notePlayed(item, peer, account, revision); }});
}

function imageViewer(url, title, onError) {
  const layer = mediaDialog(title);
  const close = () => layer.close();
  const img = h('img', { src: url, alt: title });
  if (onError) img.onerror = () => { if (layer.open) { close(); onError(); } };
  const stage = h('div', { class: 'stage' }, img);
  const fsBtn = symbolButton('⛶', t('Full screen'), () => toggleMediaFullscreen(layer, fsBtn));
  layer._fsBtn = fsBtn;
  const releaseGestures = photoGestures(stage, img, null, () => toggleMediaFullscreen(layer, fsBtn));
  layer.addEventListener('close', releaseGestures, {once: true});
  layer.append(h('div', { class: 'bar' }, symbolButton('x', t('Close'), close), h('div', { class: 'title' }, title), fsBtn), stage);
  openMediaDialog(layer);
}

async function avatarViewer(data) {
  const revision = state.accountRevision, account = state.account, peer = data.id;
  const title = [t('Profile photo'), data.name].filter(Boolean).join(' · ');
  const layer = mediaDialog(title);
  const current = () => !state.locked && revision === state.accountRevision && layer.open;
  layer.append(h('div', {class: 'bar'}, symbolButton('×', t('Close'), () => layer.close()), h('div', {class: 'title'}, title)),
    h('div', {class: 'stage'}, t('Cargando...')));
  openMediaDialog(layer);
  const entries = [], ids = new Set();
  let cursor = 0;
  async function load() {
    const offset = cursor;
    const page = await api('profile_photos', {peer, account, offset});
    if (!current()) return;
    for (const item of page.items) {
      if (!ids.has(item.id)) { ids.add(item.id); entries.push(item); }
    }
    cursor = page.next !== null && page.next > offset ? page.next : null;
  }
  try {
    if (state.connection !== 'offline') await load();
    else cursor = null;
  } catch { cursor = null; }
  if (!current()) return;
  // Telegram can expose a personal or public fallback photo to this account
  // while omitting it from the history. Keep it as the first visible entry.
  if ((data.photo_id && !ids.has(data.photo_id)) || (!entries.length && data.has_photo !== false)) {
    entries.unshift({id: data.photo_id || 'current', current: true, kind: 'image'});
  }
  if (!entries.length) { layer.close(); toast(t('No photo.')); return; }
  const owner = WINDOW_ACCOUNT === null ? '&window_account=' + encodeURIComponent(account) : '';
  const base = resourceAuth() + owner + '&peer=' + peer;
  const url = (item, thumb) => item.current ? '/avatar?' + base + (thumb ? '' : '&big=1') +
    '&v=' + encodeURIComponent(avatarVersions.get(peer) || item.id) :
    '/profile-photo?' + base + '&' + new URLSearchParams({account, photo: item.id, offset: item.offset, thumb: thumb ? 1 : 0});
  presentGallery({layer, title, items: () => entries, selected: entries[0], source: url,
    olderStep: 1, hasMore: () => cursor !== null && state.connection !== 'offline', loadPage: load, active: current,
    exportItem: (item, action, report) => openNativeMedia(() => api('open_profile_photo',
      {account, peer, action, photo: item.current ? null : item.id, offset: item.offset || 0}), action, report)});
}

function nearBottom(scroll) { return scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 120; }

function emptyHistory(view) {
  if (!view.historyLoaded && view.historyFailed && view === state.open) {
    return h('div', { class: 'empty', role: 'status' }, h('p', {}, view.historyFailed), button(t('Reintentar'), () => {
      if (view.retrying) return;
      view.retrying = true;
      openChat(view.peer, false, null, view.preview).finally(() => { view.retrying = false; });
    }));
  }
  const label = view.historyLoaded ? 'No hay mensajes en este chat.' : state.connection === 'offline' ? 'Sin conexion' : 'Cargando...';
  return greetingCard(view, label);
}

// Message nodes already drawn for the open chat, reused while the message and
// everything its node shows stay the same: refreshing the history or loading
// older pages does not rebuild (and reload) the pictures already on screen.
function messageContext(open) {
  const settings = state.settings || {};
  return [state.language, state.rtl, !!state.selection, !!state.groupCallsAvailable, settings.inline_media, settings.photo_previews,
    settings.ascii_text, settings.show_seconds, state.appearance?.presentation?.large_emoji, animationEnabled(), open.translate || '', open.translate ? translationScope() : ''].join('|');
}
// A message's JSON, once per object: messages are replaced, never changed in place, so a redraw of a
// long history (a new message in a group) does not serialize all of them again.
const messageSignatures = new WeakMap();
function messageSignature(message) {
  let signature = messageSignatures.get(message);
  if (signature === undefined) { signature = JSON.stringify(message); messageSignatures.set(message, signature); }
  return signature;
}
function messageKey(message, open, replied) {
  return messageSignature(message) + '\u0001' + (replied ? JSON.stringify([replied.sender, replied.text, replied.custom_emojis]) : '') +
    '\u0001' + (state.selection?.has(message.id) ? 1 : 0) + '\u0001' + JSON.stringify(open.translated?.[message.id] ?? null) +
    '\u0001' + (open.originals?.has(message.id) ? 1 : 0);
}
function messageCache(open) {
  const context = messageContext(open);
  if (!open.nodeCache || open.nodeCache.context !== context) open.nodeCache = { context, nodes: new Map() };
  return open.nodeCache;
}
function cachedMessageNode(message, open, replied, kept) {
  const cache = messageCache(open);
  const key = messageKey(message, open, replied);
  const known = cache.nodes.get(message.id);
  const node = known && known.key === key && !kept?.has(message.id) ? known.node : messageNode(message);
  (kept || cache.nodes).set(message.id, { key, node });
  return node;
}

// Anchor a reader to the first visible message that survives a redraw. A change
// below it (new group messages, edits, deletions) must not move the viewport.
// The distance from the bottom is still right at the end or for a replaced page.
function keepMessagePosition(scroll, container) {
  const distance = scroll.scrollHeight - scroll.scrollTop;
  const anchors = [];
  if (distance > scroll.clientHeight + 4) {
    const viewport = scroll.getBoundingClientRect();
    const rows = container.children;
    let first = 0, end = rows.length;
    while (first < end) {
      const mid = (first + end) >>> 1;
      if (rows[mid].getBoundingClientRect().bottom <= viewport.top) first = mid + 1;
      else end = mid;
    }
    for (let i = first; i < rows.length; i++) {
      const row = rows[i], rect = row.getBoundingClientRect();
      if (rect.top >= viewport.bottom) break;
      // An album is one horizontal strip in the vertical list.
      const id = row.id || row.querySelector('.msg[id]')?.id;
      if (id) anchors.push([id, rect.top - viewport.top]);
    }
  }
  return () => {
    for (const [id, top] of anchors) {
      const message = document.getElementById(id);
      if (!message || !container.contains(message)) continue;
      const row = message.closest('.photo-album') || message;
      const delta = row.getBoundingClientRect().top - scroll.getBoundingClientRect().top - top;
      if (Math.abs(delta) >= 1) scroll.scrollTop += delta;
      return;
    }
    const target = scroll.scrollHeight - distance;
    if (Math.abs(scroll.scrollTop - target) >= 1) scroll.scrollTop = target;
  };
}

function drawMessages(toBottom) {
  const container = document.getElementById('messages');
  const scroll = document.getElementById('scroll');
  if (!container || !state.open) return;
  const open = state.open;
  const restore = toBottom ? null : keepMessagePosition(scroll, container);
  const nodes = [];
  if (open.olderFailed) nodes.push(button(t('Reintentar'), () => loadOlder(true)));
  const byId = new Map(open.messages.map((message) => [message.id, message]));
  const cache = messageCache(open), kept = new Map();
  const days = open.dayNodes || new Map(), keptDays = new Map();
  const previousAlbums = open.albumNodes || new Map(), albums = new Map();
  let lastDay = '';
  for (const [index, message] of open.messages.entries()) {
    if (message.date) {
      const day = new Date(message.date * 1000).toDateString();
      if (day !== lastDay) {
        const label = dayLabel(message.date);
        const known = days.get(day);
        const node = known && known.textContent === label && !keptDays.has(day) ? known : h('div', { class: 'day' }, label);
        keptDays.set(day, node);
        nodes.push(node); lastDay = day;
      }
    }
    if (message.id === open.firstUnread) {
      open.unreadNode ||= h('div', { class: 'day unread-separator', id: 'unread-separator', role: 'separator' }, t('Unread messages'));
      nodes.push(open.unreadNode);
    }
    const node = cachedMessageNode(message, open, message.reply_to ? byId.get(message.reply_to) : null, kept);
    const above = open.messages[index-1], below = open.messages[index+1];
    const split = bubbleTailsEnabled() && open.firstUnread != null;
    groupSender(node, message, split && message.id===open.firstUnread ? null : above,
      split && below?.id===open.firstUnread ? null : below, open.chat?.kind === 'group', isSavedChat(open.chat));
    if (message.album && message.visual && ['image','video','gif'].includes(message.kind)) {
      let album = albums.get(message.album);
      if (!album) {
        const strip = previousAlbums.get(message.album) || h('div', {class: 'photo-album', role: 'group', 'aria-label': t('Álbum')});
        albums.set(message.album, album = {strip, children: []});
        nodes.push(strip);
      }
      album.children.push(node);
    } else nodes.push(node);
  }
  open.albumNodes = new Map();
  for (const [id, album] of albums) {
    reconcile(album.strip, album.children); open.albumNodes.set(id, album.strip);
  }
  cache.nodes = kept; open.dayNodes = keptDays;
  if (!nodes.length) nodes.push(emptyHistory(open));
  reconcile(container, nodes);
  updateReactionButton();
  watchImages(container);
  reviveAnimations(container);
  if (open.translate) translatePending();
  if (toBottom) { scroll.scrollTop = scroll.scrollHeight; open.stickUntil = Date.now() + 5000; }
  else restore();
}
// Pictures load after the chat is drawn: stay at the newest message meanwhile.
document.addEventListener('load', (event) => {
  if (event.target.tagName !== 'IMG' || !state.open || Date.now() > (state.open.stickUntil || 0)) return;
  const scroll = document.getElementById('scroll');
  if (scroll && scroll.contains(event.target)) scroll.scrollTop = scroll.scrollHeight;
}, true);

function appendMessage(message) {
  const container = document.getElementById('messages');
  const scroll = document.getElementById('scroll');
  if (!container) return;
  const open = state.open;
  const stick = nearBottom(scroll) || message.out;
  if (message.album || open.chat?.kind === 'group') { drawMessages(stick); return; }
  container.querySelector('.empty')?.remove();
  const replied = message.reply_to ? open.messages.find((item) => item.id === message.reply_to) : null;
  const current = cachedMessageNode(message, open, replied);
  if (bubbleTailsEnabled()) {
    const i = open.messages.length - 1, previous = open.messages[i-1];
    if (open.messages[i]?.id !== message.id || previous?.album ||
        (previous && new Date(previous.date*1000).toDateString() !== new Date(message.date*1000).toDateString())) {
      drawMessages(stick); return;
    }
    const last = previous && messageCache(open).nodes.get(previous.id)?.node;
    if (last) shapeBubble(last,previous,previous.id===open.firstUnread?null:open.messages[i-2],message,isSavedChat(open.chat));
    shapeBubble(current,message,previous,null,isSavedChat(open.chat));
  }
  container.append(current);
  if (open.translate) translatePending();
  if (stick) { scroll.scrollTop = scroll.scrollHeight; open.stickUntil = Date.now() + 5000; }
}

function replaceMessage(message) {
  const node = document.getElementById('m' + message.id);
  if (!node || !state.open) return;
  const open = state.open;
  if (open.chat?.kind === 'group') { drawMessages(false); return; }
  const replied = message.reply_to ? open.messages.find((item) => item.id === message.reply_to) : null;
  const restore = keepMessagePosition(document.getElementById('scroll'), document.getElementById('messages'));
  messageCache(open).nodes.delete(message.id);
  node.replaceWith(cachedMessageNode(message, open, replied));
  if (bubbleTailsEnabled()) {
    const i = open.messages.findIndex(row => row.id === message.id);
    for (let j = Math.max(0,i-1); j < Math.min(open.messages.length,i+2); ++j) {
      const row = open.messages[j], view = messageCache(open).nodes.get(row.id)?.node;
      if (view) shapeBubble(view,row,row.id === open.firstUnread ? null : open.messages[j-1],
        open.messages[j+1]?.id === open.firstUnread ? null : open.messages[j+1], isSavedChat(open.chat));
    }
  }
  restore();
}

function drawOutbox() {
  const container = document.getElementById('outbox');
  if (!container || !state.open) return;
  const scroll = document.getElementById('scroll');
  const stick = nearBottom(scroll);
  container.replaceChildren(...(state.open.outbox || []).map((item) => h('div', { class: 'msg out ' + (item.state === 'failed' ? 'failed' : 'pending') },
    h('div', { class: 'head' }, h('span', { class: 'who' }, item.sender_name || t('Tu'))),
    h('div', { class: 'text' }, item.text),
    h('div', { class: 'meta message-footer' }, h('time', {class: 'bubble-clock'}, item.created ? new Date(item.created * 1000).toLocaleTimeString(state.language || undefined, {hour: '2-digit', minute: '2-digit'}) : ''), item.state === 'failed' ? '⚠ ' + t('No enviado') + (item.error ? ': ' + item.error : '') : '◷ ' + t('Pendiente de envio')),
    item.state === 'sending' ? null : h('div', {},
      item.state === 'failed' ? button(t('Reintentar'), () => api('outbox.retry', { peer: state.open.peer, key: item.key })) : null,
      item.files ? null : button(t('Editar'), () => editPending(item)),
      button(t('Eliminar'), () => api('outbox.remove', { peer: state.open.peer, key: item.key }), 'danger')))));
  if (bubbleTailsEnabled()) {
    const pending = (state.open.outbox || []).map(item => ({out:true,date:item.created}));
    Array.from(container.children).forEach((view,i) => shapeBubble(view,pending[i],pending[i-1],pending[i+1]));
  }
  if (stick) scroll.scrollTop = scroll.scrollHeight;
}

// A message still waiting to be sent (no connection): change its text first.
function editPending(item) {
  const peer = state.open.peer;
  const field = h('textarea', { rows: 5, maxlength: 4096 }); field.value = item.full ?? item.text;
  formSheet(t('Editar'), [field], t('Guardar'), async () => {
    const text = field.value.trim();
    if (!text) return false;
    try { await api('outbox.edit', { peer, key: item.key, text }); }
    catch (error) { toast(error.message, 'error'); return false; }
  });
}

function loadOlder(retry = false, open = state.open) {
  if (!open) return false;
  if (open.olderRequest) return open.olderRequest;
  if ((open.olderFailed && !retry) || open.done || !open.messages.length || state.connection === 'offline') return false;
  const revision = state.accountRevision, account = state.account;
  const token = open.olderToken = {};
  const cursor = open.thread ? open.thread.cursor : open.messages[0].id;
  const active = () => revision === state.accountRevision && account === state.account && !state.locked &&
    open.olderToken === token && cursor === (open.thread ? open.thread.cursor : open.messages[0]?.id) &&
    (state.open === open || state.windows.includes(open));
  const redraw = () => { if (state.open === open) drawMessages(false); else drawWindowMessages(open, false); };
  open.loadingOlder = true;
  open.olderRequest = (async () => {
    try {
      const thread = open.thread;
      const page = open.topic
        ? await api('forum_older', {peer: open.peer, topic_id: open.topic.id, before: thread.cursor, account, window_peer: WINDOW_CHAT})
        : thread ? await api('comments_older', {peer: open.peer, root_id: thread.root, offset: thread.cursor, window_peer: WINDOW_CHAT})
        : await api('older', {peer: open.peer, before: open.messages[0].id, account});
      if (!active()) return false;
      const known = new Set(open.messages.map(item => item.id));
      const fresh = page.messages.filter(item => !known.has(item.id));
      if (thread) {
        open.done = !page.more || thread.cursor === page.next;
        thread.cursor = page.next;
        open.messages.splice(open.topic ? 0 : 1, 0, ...fresh);
      } else {
        if (!fresh.length) open.done = true;
        open.messages = [...fresh, ...open.messages];
      }
      if (open.translate === page.translate && open.translated) Object.assign(open.translated, page.translated);
      open.olderFailed = false;
      redraw();
      return true;
    } catch {
      if (active()) { open.olderFailed = true; redraw(); }
      return false;
    } finally { if (open.olderToken === token) { open.loadingOlder = false; open.olderRequest = null; } }
  })();
  return open.olderRequest;
}

function resizeComposer(field) {
  field.style.height = 'auto';
  if (field.value) {
    const borders = field.offsetHeight - field.clientHeight;
    field.style.height = (field.scrollHeight + borders) + 'px';
  }
}

function composer() {
  const context = h('div', { class: 'context', id: 'context' });
  const prompt = t('Escribe un mensaje');
  const field = h('textarea', { id: 'field', dir: 'auto', rows: 1, placeholder: prompt, 'aria-label': prompt,
    ...draftGestures(),
    readonly: !!state.open && draftSends.has(draftKey(composerPeer())),
    oninput: (event) => {
      resizeComposer(event.target);
      quickReplyShortcut(event);
      composerMode();
      if (state.open) updateDraftEmoji(composerPeer(), event.target.value, event.detail?.emoji);
      if (state.open && state.formats[composerPeer()]) { refreshFormats(event.target.value); drawFormatPreview(); }
      saveDraft();
      const now = Date.now();
      if (state.open && event.target.value && now - (state.open.typingSent || 0) > 5000 && state.connection !== 'offline') {
        state.open.typingSent = now; api('typing', { peer: state.open.peer }).catch(() => {});
      }
    },
    onkeydown: (event) => {
      // Not while an input method is composing (Chinese, Japanese, Korean): Enter there picks the words.
      if (event.isComposing || event.keyCode === 229) return;
      if (event.key === 'Enter' && !event.shiftKey && state.settings.enter_send && !TOUCH) {
        event.preventDefault(); send();
      } else if (event.key === 'Escape' && (state.editing || state.reply)) {
        event.preventDefault(); cancelComposerContext();
      }
    } });
  const attach = symbolButton('+', t('Adjuntar'), attachMenu);
  attach.id = 'attach-button';
  return h('div', { class: 'composer' }, context, h('div', { class: 'attachments', id: 'attachments' }),
    formatBar(field),
    h('div', { class: 'format-preview', id: 'format-preview', hidden: true }),
    h('div', { class: 'line', id: 'composer-line' }, attach,
      iconButton('emoji', t('Custom emoji') + ' / ' + t('Stickers'), () => stickerPicker(true), 'sticker-button'),
      h('div', { class: 'composer-field' }, field, h('span', { class: 'composer-prompt', 'aria-hidden': 'true' }, prompt),
        selectionFormat(field)),
      iconButton('mic', t('Voice message'), voiceRecorder, 'voice-button'), sendButton()));
}

// The browser's native Edit menu cannot accept app actions. In menu-only
// mode show one small, selection-anchored trigger and keep the usual menu.
const FORMAT_BUTTONS = [['quote', '❝', 'Quote'], ['spoiler', '▒', 'Spoiler'], ['bold', 'B', 'Bold'],
  ['italic', 'I', 'Italic'], ['code', '<>', 'Mono'], ['link', '🔗', 'Link'], ['date', '▣', 'Date'],
  ['strike', 'S', 'Strikethrough'], ['underline', 'U', 'Underline'], ['pre', '</>', 'Code'],
  ['collapsed_quote', '❝…', 'Collapsed quote'], ['clear', '✕', 'Clear formatting']];
function formatBar(field, win = null) {
  return h('div', { class: 'format-bar', id: win ? null : 'format-bar', hidden: true, role: 'toolbar', 'aria-label': t('Formatting') },
    FORMAT_BUTTONS.map(([style, label, title]) => h('button', { class: 'btn', title: t(title), 'aria-label': t(title),
      onmousedown: event => event.preventDefault(), onclick: () => applyFormat(style, field, win) },
      h('span', { 'data-format': style }, label))));
}
function selectionFormat(field, win = null) {
  return h('button', { class: 'selection-format', id: win ? null : 'selection-format', hidden: true, 'aria-haspopup': 'dialog',
    onmousedown: event => event.preventDefault(), onclick: () => showFormatMenu(field, win) }, t('Format'));
}
function draftGestures() {
  let tap, previous, count = 0, scheduled = 0;
  const refresh = event => {
    const field = event.currentTarget;
    if (scheduled) return;
    scheduled = requestAnimationFrame(() => { scheduled = 0; if (field.isConnected) updateFormatUI(field); });
  };
  const selectAll = field => {
    if (field.readOnly || !field.value || document.activeElement !== field) return;
    field.setSelectionRange(0, field.value.length);
    updateFormatUI(field);
  };
  const cancel = () => { count = 0; previous = tap = null; };
  return {
    onfocus: refresh, onblur: refresh, onselect: refresh, onkeyup: refresh, onscroll: refresh,
    onselectionchange: refresh, onpointercancel: cancel,
    onpointerdown: event => {
      if (!event.isPrimary || event.button !== 0) return cancel();
      tap = { x: event.clientX, y: event.clientY, at: event.timeStamp };
    },
    onpointerup: event => {
      if (!tap || Math.hypot(event.clientX - tap.x, event.clientY - tap.y) > 10 || event.timeStamp - tap.at > 330) return cancel();
      count = previous && tap.at - previous.at < 370 && Math.hypot(previous.x - tap.x, previous.y - tap.y) <= 23 ? count + 1 : 1;
      previous = tap; tap = null;
      const field = event.currentTarget;
      if (count === 3) {
        cancel();
        // Wait for WebKit/Chromium's paragraph selection before replacing it.
        requestAnimationFrame(() => selectAll(field));
      } else refresh(event);
    },
    onclick: event => { if (event.detail === 3) selectAll(event.currentTarget); },
  };
}

function updateFormatUI(field) {
  const root = field.closest('.composer, .wincompose');
  const bar = root?.querySelector('.format-bar'), trigger = root?.querySelector('.selection-format');
  if (!bar || !trigger) return;
  const prefs = state.appearance?.presentation || {};
  const focused = document.activeElement === field || document.activeElement === trigger || bar.contains(document.activeElement);
  const selected = focused && field.selectionStart !== field.selectionEnd;
  const visible = {always: true, keyboard: focused, typing: field.value.length > 0, selection: selected}[prefs.format_visibility] ?? selected;
  const menu = prefs.format_position === 'menu';
  bar.hidden = menu || !visible;
  bar.classList.toggle('below', prefs.format_position !== 'above');
  trigger.hidden = !menu || !selected || field.readOnly;
  if (!trigger.hidden) positionFormatTrigger(field, trigger);
}

function positionFormatTrigger(field, button) {
  // A textarea exposes UTF-16 offsets but no DOM Range. Measure one marker
  // with the same wrapping, only while the menu affordance is visible.
  const style = getComputedStyle(field);
  const mirror = h('div', {'aria-hidden': 'true', class: 'selection-mirror'});
  for (const key of ['font', 'lineHeight', 'letterSpacing', 'wordSpacing', 'padding', 'textAlign', 'direction', 'tabSize']) mirror.style[key] = style[key];
  mirror.style.width = field.clientWidth + 'px';
  const marker = h('span', {}, '\u200b');
  mirror.append(field.value.slice(0, field.selectionStart), marker, field.value.slice(field.selectionStart));
  document.body.append(mirror);
  const x = marker.offsetLeft + field.clientLeft - field.scrollLeft;
  const y = marker.offsetTop + field.clientTop - field.scrollTop;
  mirror.remove();
  button.style.left = Math.max(0, Math.min(field.offsetWidth - button.offsetWidth, x - button.offsetWidth / 2)) + 'px';
  button.style.top = Math.max(0, Math.min(field.clientHeight, y)) - button.offsetHeight - 6 + 'px';
}

function showFormatMenu(field, win) {
  const start = field.selectionStart, end = field.selectionEnd, value = field.value;
  const open = win || state.open;
  if (start === end || !open || field.readOnly) return;
  sheet(t('Format'), FORMAT_BUTTONS.map(([style, , title]) => [t(title), () => {
    if (!field.isConnected || field.value !== value || (win || state.open) !== open) return;
    field.setSelectionRange(start, end);
    applyFormat(style, field, win);
  }]));
}

function applyFormat(style, field, win) {
  const open = win || state.open;
  if (!field.isConnected || field.readOnly || !open) return;
  const peer = win ? win.peer : composerPeer(open), draft = field.value, revision = state.accountRevision;
  const start = field.selectionStart, end = field.selectionEnd;
  const list = win ? draftSpans(win.draft) : state.formats[peer] || [];
  const save = spans => {
    if (win) {
      win.draft = {...win.draft, formats: spans.map(({start, end, style, argument}) =>
        [codePointOffset(draft, start), codePointOffset(draft, end), style, argument || ''])};
      saveWindowDraft(win);
    } else {
      state.formats[peer] = spans;
      drawFormatPreview(); saveDraft();
    }
  };
  const outside = span => span.end <= start || span.start >= end;
  const existing = list.find(span => span.start === start && span.end === end && span.style === style);
  if (style === 'clear') {
    save(start === end ? [] : list.filter(outside)); return;
  }
  if (start === end) { toast(t('Select the text to format first.')); return; }
  const add = (argument = '') => {
    if (state.accountRevision !== revision || field.value !== draft || !field.isConnected || field.readOnly ||
        (win ? win.peer !== peer || !state.windows.includes(win) : state.open !== open || composerPeer(open) !== peer)) return;
    const exclusive = ['pre', 'code', 'date'];
    if (exclusive.includes(style) && !existing) {
      const first = codePointOffset(draft, start), last = codePointOffset(draft, end);
      const custom = win ? win.draft.custom : draftContents(peer, draft).custom;
      if (custom.some(([a,b]) => a < last && first < b)) {
        toast(t('Remove overlapping formatting first.'), 'error'); return;
      }
    }
    const rest = list.filter(span => span !== existing && (outside(span) || (!exclusive.includes(style) && !exclusive.includes(span.style))));
    if (!existing && rest.some(span => !outside(span) && (
      !(start <= span.start && end >= span.end || span.start <= start && span.end >= end) ||
      (style === 'link' && span.style === style) ||
      (['quote','collapsed_quote'].includes(style) && ['quote','collapsed_quote'].includes(span.style))))) {
      toast(t('Remove overlapping formatting first.'), 'error'); return;
    }
    if (!existing || (argument && argument !== existing.argument)) rest.push({start, end, style, argument, text: draft.slice(start, end)});
    save(rest); field.focus(); field.setSelectionRange(end, end);
    updateFormatUI(field);
  };
  if (style === 'date') {
    if (end - start > 127) return toast(t('Select up to 127 characters for a date.'), 'error');
    return formatDateSheet(existing?.argument, add);
  }
  if (style === 'link' && !existing) promptThen(t('Link'), { value: 'https://', inputmode: 'url' }, (url) => {
    if (!/^(https?|tg):\/\/\S+$/i.test(url.trim())) { toast(t('Use an https://, http:// or tg:// link.'), 'error'); return false; }
    add(url.trim());
  });
  else add();
}
// After an edit, each span follows its text (or is dropped if that text is gone).
function refreshFormats(value) {
  const peer = composerPeer();
  state.formats[peer] = (state.formats[peer] || []).flatMap((span) => {
    if (!span.text) return [];
    if (value.slice(span.start, span.end) === span.text) return [span];
    let best = -1;
    for (let at = value.indexOf(span.text); at >= 0; at = value.indexOf(span.text, at + 1))
      if (best < 0 || Math.abs(at - span.start) < Math.abs(best - span.start)) best = at;
    return best < 0 ? [] : [{ ...span, start: best, end: best + span.text.length }];
  });
  if (!state.formats[peer].length) delete state.formats[peer];
}
function drawFormatPreview() {
  const box = document.getElementById('format-preview');
  const field = document.getElementById('field');
  if (!box || !field || !state.open) return;
  const spans = state.formats[composerPeer()] || [];
  box.hidden = !spans.length;
  if (spans.length) box.replaceChildren(h('span', { class: 'muted' }, t('Preview') + ': '),
    ...formatText(field.value, spans.map((span) => [span.start, span.end, span.style, span.argument]), [], false));
}

// Like Telegram: an empty composer offers stickers and the microphone; while
// writing (or with attachments, or editing) the send button
// takes its place, so the text field keeps room for its prompt.
function composerMode() {
  const line = document.getElementById('composer-line');
  const field = document.getElementById('field');
  if (!line || !field) return;
  const writing = Boolean(field.value.trim() || state.attachments.length || state.editing);
  line.classList.toggle('writing', writing);
  const attach = line.querySelector('#attach-button'), author = line.querySelector('#author-choice');
  if (attach) attach.hidden = !!state.editing && !state.editing.edit_media;
  if (author) author.hidden = !!state.editing;
  const submit = line.querySelector('.send-button');
  if (submit) {
    submit.textContent = state.editing ? '✓' : '>';
    submit.title = t(state.editing ? 'Guardar' : 'Enviar');
    submit.setAttribute('aria-label', submit.title);
  }
  updateFormatUI(field);
  fitPrompt();
  window.tgAIWriter?.update(field);
}

// The full prompt when it fits; otherwise Telegram's short "Message", never cut.
function fitPrompt() {
  const prompt = document.querySelector('.composer-prompt');
  if (!prompt) return;
  // Some translations end in "…", which reads as cut-off text in a prompt.
  const plain = (text) => text.replace(/\s*(…|\.\.\.)\s*$/, '');
  const anonymous = !state.editing && state.open?.chat?.kind === 'group' &&
    document.getElementById('author-choice')?.dataset.sender === String(state.open.peer);
  prompt.classList.toggle('anonymous', anonymous);
  const text = t(anonymous ? 'Send anonymously' : 'Escribe un mensaje');
  const field = document.getElementById('field');
  if (field && field.placeholder !== text) {
    field.placeholder = text;
    field.setAttribute('aria-label', text);
  }
  prompt.textContent = plain(text);
  if (!anonymous && prompt.offsetParent && prompt.scrollWidth > prompt.clientWidth + 1) prompt.textContent = plain(t('Message'));
}
window.addEventListener('resize', () => fitPrompt());

function sendButton() {
  // Tap: send. Hold (or right click): send without sound / schedule.
  const hold = holdContextMenu(sendOptions, 550);
  // The field keeps the focus (and the keyboard stays up) when the message goes, as in Telegram.
  return h('button', {class: 'btn primary send-button', title: t('Enviar'), 'aria-label': t('Enviar'), ...hold.events,
    onmousedown: (event) => event.preventDefault(),
    onclick: () => { if (!hold.fired) send(); }}, '>');
}

function localMinute(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}
function dateInput(initial, min) {
  const max = new Date(Date.now() + 1098 * 86400000);
  return h('input', {type:'datetime-local', value:localMinute(initial), min:localMinute(min), max:localMinute(max), required:true});
}
function formatDateSheet(argument, apply) {
  const previous = parseFormattedDate(argument);
  const input = dateInput(previous?.date || new Date(), new Date(0));
  const remove = previous ? button(t('Remove date'), () => { closeSheet(); apply(); }, 'danger') : null;
  formSheet(t('Date'), [labelled(t('Date'), input), remove], t(previous ? 'Guardar' : 'Add date'), () => {
    if (!input.reportValidity()) return false;
    if (previous && input.value === localMinute(previous.date)) return;
    const seconds = Math.floor(new Date(input.value).getTime() / 1000);
    apply(String(seconds) + (previous?.flags ? ':' + previous.flags : ''));
  });
}

function reminderSheet(initial, submit, note = null, after = null) {
  const account = state.account, revision = state.accountRevision, now = Date.now();
  const earliest = new Date(now + 15000);
  const input = dateInput(initial && initial.getTime() >= now + 75000 ? initial : new Date(now + 300000), earliest);
  const intervals = [[0,'Never'], [1,'Every day'], [7,'Every week'], [14,'Every two weeks'], [30,'Every month'],
    [91,'Every three months'], [182,'Every six months'], [365,'Every year']];
  const repeat = h('select', {}, intervals.map(([days, label]) => h('option', {value:days * 86400}, t(label))));
  const [toggle, silent] = check(t('Send without sound'));
  let panel, saving = false;
  const valid = () => !state.locked && account === state.account && revision === state.accountRevision && currentSheetPanel === panel;
  const nodes = [note ? labelled(t('Mensaje'), note) : null, labelled(t('Date'), input), labelled(t('Repeat'), repeat), toggle];
  formSheet(t('Reminder'), nodes, t('Create a reminder'), async () => {
    if (!valid() || saving || !input.reportValidity()) return false;
    if (note && !note.value.trim()) { note.focus(); return false; }
    const when = Math.floor(new Date(input.value).getTime() / 1000);
    if (!Number.isFinite(when) || when < Date.now() / 1000 + 15) {
      toast(t('Choose a later time.'), 'error'); return false;
    }
    const options = {when:String(when), repeat_period:Number(repeat.value), silent:silent.checked};
    saving = true;
    const controls = panel.querySelectorAll('input, select, textarea, .primary');
    for (const control of controls) control.disabled = true;
    try {
      if (options.repeat_period && !(await api('premium'))?.premium) {
        if (valid()) toast(t('Repeating reminders require Telegram Premium.'), 'error');
        return false;
      }
      if (!valid() || !(await submit(options))) return false;
      if (valid()) {
        closeSheet();
        toast(t('You created a reminder in Saved Messages.'));
        after?.();
      }
    } catch (error) {
      if (valid()) toast(error.message, 'error');
      return false;
    } finally {
      saving = false;
      for (const control of controls) control.disabled = false;
    }
  });
  panel = currentSheetPanel;
  note?.focus();
}

function sendOptions() {
  const isSecret = state.open && state.open.chat && state.open.chat.kind === 'secret';
  sheet(t('Enviar'), [
    !isSecret ? [t('Telegram AI'), composeAI] : null,
    ...(window.tgAIWriter?.options() || []),
    !state.editing ? [t('Send without sound'), () => send({ silent: true })] : null,
    !isSecret && !state.editing ? [t(isSavedChat(state.open?.chat) ? 'Create a reminder' : 'Schedule message'), scheduleSheet] : null,
  ].filter(Boolean));
}

function scheduleSheet() {
  const open = state.open, field = document.getElementById('field');
  const saved = isSavedChat(open?.chat);
  if (saved && !state.attachments.length && !open.thread && field?.value.trim()) {
    const text = field.value;
    return reminderSheet(null, options => {
      if (state.open !== open || state.editing || state.attachments.length || field.value !== text || !field.isConnected) return false;
      return send({reminder:options});
    });
  }
  const layer = document.getElementById('sheet-layer');
  const soon = new Date(Date.now() + 3600000);
  const local = new Date(soon.getTime() - soon.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const input = h('input', { type: 'datetime-local', value: local, required:true, min:localMinute(new Date(Date.now()+60000)) });
  layer.replaceChildren(h('div', { class: 'sheet', onclick: (event) => event.stopPropagation() },
    h('h3', {}, t(saved ? 'Create a reminder' : 'Schedule message')), h('div', { class: 'quick' }, input),
    h('button', { class: 'item', onclick: () => {
      if (!input.value || !input.reportValidity()) return;
      closeSheet();
      if (state.open === open && !state.editing) send({schedule:input.value});
    } }, t('Enviar')),
    open.chat?.kind === 'user' && open.chat.send_when_online && !open.thread && !saved ?
      h('button', {class:'item', onclick:() => {
        closeSheet();
        if (state.open === open && !state.editing) send({schedule:'online'});
      }}, t('Send when online')) : null,
    h('button', { class: 'item', onclick: closeSheet }, t('Cancelar'))));
  activateSheet(layer);
  layer.onclick = closeSheet;
}

function drawContext() {
  const context = document.getElementById('context');
  if (!context) return;
  const target = state.editing || state.reply;
  if (!target) { context.replaceChildren(); return; }
  const cancel = h('button', { class: 'btn', type: 'button', title: t('Cancelar'), 'aria-label': t('Cancelar'),
    onmousedown: (event) => event.preventDefault(), onclick: cancelComposerContext }, 'x');
  context.replaceChildren(h('span', {}, (state.editing ? t('Editando mensaje') : t('Respondiendo a') + ' ' + target.sender) + ': ' + (target.text || '').replace(/\s+/g, ' ')),
    cancel);
}
// Stop replying or editing (the context's × or Escape in the field). An edit gives the field back to the
// draft written before it; a reply that goes away is also gone from the saved draft.
function dropEditAttachment() {
  const files = state.attachments;
  state.attachments = [];
  for (const file of files) if (file.preview?.startsWith('blob:')) URL.revokeObjectURL(file.preview);
  if (files.length && !state.open?.sending) api('discard_files', {keys: files.map(file => file.key)}).catch(() => {});
}

function beginMessageEdit(message) {
  const field = document.getElementById('field');
  if (!field || state.open?.sending || state.uploading || message.edit_text == null ||
      (message.edit_until && message.edit_until <= Date.now() / 1000)) return;
  if (state.editing) dropEditAttachment();
  else saveDraft();
  const text = message.edit_text;
  state.editing = {...message, currentText: text};
  // Message ranges use UTF-16 for formatting and code points for custom emoji.
  const formats = (message.edit_formats || message.formats || []).map(([start, end, ...style]) =>
    [codePointOffset(text, start), codePointOffset(text, end), ...style]);
  restoreComposer(field, {...emptyDraft(), text, formats, custom: message.edit_custom || message.custom_spans || []});
  composerMode();
  field.focus();
  field.setSelectionRange(text.length, text.length);
}

function cancelComposerContext() {
  const field = document.getElementById('field');
  if (state.editing) {
    if (state.open?.sending) return;
    dropEditAttachment();
    state.editing = null; state.reply = null;
    if (field && state.open) { restoreComposer(field, state.drafts[composerPeer()]); composerMode(); }
    else drawContext();
    return;
  }
  if (!state.reply) return;
  state.reply = null;
  drawContext();
  saveDraft();
}

// attachments (phase 2) --------------------------------------------------------------
function composeTool(mode,extra={}) {
  const open=state.open, field=document.getElementById('field');
  if(!open || open.chat.kind==='secret' || open.thread && !open.topic || state.editing || !field || state.attachments.length) return;
  const draft=draftContents(composerPeer(open),field.value);
  telegramTools('compose',open.peer,open.topic?.id || null,
    {mode,text:draft.text,spans:draft.formats,custom:draft.custom,reply_to:draft.reply,...extra},null,field);
}

function attachMenu() {
  const chat = state.open.chat;
  const isSecret = chat.kind === 'secret';
  if (state.editing) {
    const kind = state.editing.edit_media;
    if (!kind || state.open.sending) return;
    return sheet(t('Adjuntar'), [
      ...(['all', 'visual'].includes(kind) ? [
        [t('Gallery'), () => chooseFiles('gallery', {limit: 1})],
        [t('Camera'), () => chooseFiles('camera', {limit: 1})],
      ] : []),
      ...(['all', 'audio'].includes(kind) ?
        [[t('Archivo de audio'), () => chooseFiles('audio', {limit: 1, accept: 'audio/*'})]] : []),
      ...(['all', 'file'].includes(kind) ? [[t('Archivo'), () => chooseFiles('any', {limit: 1})]] : []),
    ]);
  }
  const items = [
    [t('Gallery'), () => chooseFiles('gallery')],
    [t('Camera'), () => chooseFiles('camera')],
    ...(!isSecret && (!state.open.thread || state.open.topic) && !state.attachments.length ? [
      [t('Inline bot'),()=>composeTool('bot')],
      [t('Link preview'),()=>composeTool('preview')],
      ...(chat.kind==='user' && !chat.self?[[t('Message effects'),()=>composeTool('effects')]]:[])
    ]:[]),
    [t('Audio') + ' · ' + t('Voice message'), voiceRecorder],
    [t('Archivo de audio'), () => chooseFiles('audio', {accept: 'audio/*'})],
    [t('Archivo'), () => chooseFiles('any')],
  ];
  // Telegram accepts polls in groups and channels (and bots / Saved Messages).
  if (!isSecret && (chat.kind !== 'user' || state.open.isSelf) && feature('polls')) items.push([t('Poll'), pollSheet]);
  if (!isSecret && feature('contacts')) items.push([t('Contact'), shareContactSheet]);
  if (!isSecret && feature('articles')) items.push([t('Article'), articleSheet]);
  if (!isSecret && feature('checklists')) items.push([t('Checklist'), checklistSheet]);
  sheet(t('Adjuntar'), items);
}

// panes and chat windows (desktop: resizable panes, chats in their own windows) -------
let appearanceWrites = Promise.resolve();
const saveLook = (values, refresh = render) => {
  const account = state.account, revision = state.accountRevision;
  appearanceWrites = appearanceWrites.catch(() => {}).then(() => {
    if (state.account !== account || state.accountRevision !== revision || state.locked) return;
    const patch = typeof values === 'function' ? values(state.appearance || {}) : values;
    return attempt(() => api('appearance', { values: patch, account }), (result) => {
      if (state.account !== account || state.accountRevision !== revision) return;
      state.appearance = result; applySettings(); refresh();
    });
  });
  return appearanceWrites;
};

function panelDivider(side) {
  const title = t('Double view');
  const divider = h('div', {class:'divider', role:'separator', tabindex:0, 'aria-orientation':'vertical',
    'aria-controls':side.id, 'aria-label':title, 'aria-haspopup':'dialog', 'aria-valuemin':0,
    'aria-valuemax':100, title:title + ' · ' + t('Menú')});
  const direction = () => (document.documentElement.dir === 'rtl') !== root.classList.contains('swapped') ? -1 : 1;
  function setWidth(width) {
    side.classList.toggle('collapsed', width === 1);
    side.style.width = width >= 2 ? Math.min(width, innerWidth - 7) + 'px' : '';
    divider.setAttribute('aria-valuenow', width === 1 ? 0 : width >= 2 ? Math.min(100, Math.round(width * 100 / innerWidth)) : 34);
  }
  setWidth(Number(state.appearance?.side_width) || 0);
  // Only change layout. Do not detach the composer, reset scroll or reopen the chat.
  function refresh() {
    if (!divider.isConnected || listCoversAll()) return render();
    root.classList.toggle('swapped', !!state.appearance?.presentation?.swap_panels);
    setWidth(Number(state.appearance?.side_width) || 0);
  }
  const reset = () => saveLook({side_width:0}, refresh);
  const swap = () => saveLook(look => ({presentation_changes:{swap_panels:!look.presentation?.swap_panels}}), refresh);
  const menu = () => {
    if (divider.isConnected && !state.locked && !root.inert)
      sheet(title, [[t('Reset panel sizes'), reset], [t('Swap panels'), swap]]);
  };
  const clamp = width => Math.max(0, Math.min(4000, innerWidth - 7, Math.round(width)));
  const commit = width => saveLook({side_width:width < 80 ? 1 : width}, refresh);
  let press, held = false;
  // Touch release after a hold must not synthesize a click on the newly opened sheet.
  divider.addEventListener('touchend', event => { if (held) event.preventDefault(); }, {passive:false});
  divider.ondblclick = reset;
  divider.oncontextmenu = event => {
    event.preventDefault();
    if (!press) menu();
  };
  divider.onkeydown = event => {
    if (['Enter',' ','ContextMenu'].includes(event.key) || (event.shiftKey && event.key === 'F10')) menu();
    else if (event.key === 'Home') reset();
    else if (['ArrowLeft','ArrowRight'].includes(event.key)) {
      const delta = direction() * (event.key === 'ArrowLeft' ? -1 : 1);
      commit(clamp(side.offsetWidth + (side.offsetWidth ? 24 : 100) * delta));
    } else return;
    event.preventDefault();
    event.stopPropagation();
  };
  divider.onpointerdown = event => {
    if (event.button !== 0 || !event.isPrimary || press) return;
    event.preventDefault();
    held = false;
    divider.setPointerCapture(event.pointerId);
    divider.classList.add('active');
    const start = side.getBoundingClientRect().width;
    press = {id:event.pointerId, x:event.clientX, y:event.clientY, start, sign:direction(),
      timer:setTimeout(() => {
        held = press.menu = true;
        divider.classList.remove('active');
        menu();
      }, gestureValue('long_press_ms', 500))};
  };
  divider.onpointermove = event => {
    if (event.pointerId !== press?.id || press.menu) return;
    const dx = event.clientX - press.x;
    if (press.width === undefined && Math.hypot(dx, event.clientY - press.y) < dragDistance(5)) return;
    clearTimeout(press.timer);
    if (!dx && press.width === undefined) return;
    press.width = clamp(press.start + dx * press.sign);
    setWidth(press.width < 80 ? 1 : press.width);
  };
  divider.onpointerup = divider.onpointercancel = divider.onlostpointercapture = event => {
    if (event.pointerId !== press?.id) return;
    const {timer,width} = press;
    press = null;
    clearTimeout(timer);
    divider.classList.remove('active');
    if (width === undefined || !divider.isConnected) return;
    if (event.type === 'pointerup') commit(width);
    else setWidth(Number(state.appearance?.side_width) || 0);
  };
  return divider;
}

const windowLayer = document.body.appendChild(h('div', { id: 'windows' }));
function saveWindows() {
  const windows = state.windows.map((win) => ({ peer: win.peer, name: win.name, docked: win.docked,
    x: Math.round(win.x), y: Math.round(win.y), w: Math.round(win.w), h: Math.round(win.h) }));
  const account = state.account;
  api('appearance', { values: { windows }, account }).then((result) => {
    if (state.account === account) state.appearance = result;
  }, () => {});
}
function defaultGeometry(index) {
  const w = Math.min(400, innerWidth - 24), h = Math.min(560, innerHeight - 90);
  return { x: Math.max(8, innerWidth - w - 24 - 28 * index), y: 70 + 28 * index, w, h };
}
// A system window when the device has them (iPad, Android split screen and
// free-form windows), the in-app floating window otherwise.
async function openChatWindow(chat) {
  const account = state.account;
  try {
    const result = await api('system_window', { peer: chat.id, account });
    if (result.opened) return;
  } catch (error) {}
  if (state.account === account && !state.locked) return openWindow(chat);
}

async function openWindow(chat, docked = false, restore = null) {
  const account = state.account;
  let win = state.windows.find((item) => item.peer === chat.id);
  const current = state.chats.find(item => item.id === chat.id);
  const forum = current?.forum ? current : chat.forum ? chat : win?.forumChat;
  if (forum && !restore) {
    if (win) showFloatingForum(win, forum);
    return openFloatingForum(forum, win);
  }
  const entering = !win || win.minimized;
  if (!win) {
    win = { peer: chat.id, name: chat.name || String(chat.id), docked, messages: [], reply: null,
      ...defaultGeometry(state.windows.length), ...(restore || {}), account, forumChat: forum };
    state.windows.push(win);
    restoreWindowDraft(win, state.drafts[win.peer]);
    if (!restore) saveWindows();
  }
  win.minimized = false;
  if (win.docked && WIDE()) render(); else drawWindow(win);
  if (entering && !restore) animateSurface(win.node, 'window');
  if (!forum) await refreshFloatingWindow(win, true, !restore);
}
async function openFloatingForum(chat, win) {
  if (await openForumList(chat) && win) await closeWindow(win);
}
function showFloatingForum(win, chat) {
  if (!win || !chat.forum || win.account !== state.account) return;
  const changed = !win.forumChat || win.forumChat.name !== chat.name;
  if (win.opened && !win.sending) saveWindowDraft(win);
  win.forumChat = chat;
  win.name = chat.name;
  win.opened = false;
  win.messages = [];
  win.nodeCache = null;
  if (changed) { if (win.docked && WIDE()) render(); else drawWindow(win); }
}
async function refreshFloatingWindow(win, read = true, navigateForum = false) {
  if (win.forumChat) return;
  const account = win.account;
  const request = win.request = (win.request || 0) + 1;
  const initialDraft = state.drafts[win.peer];
  const revision = state.accountRevision;
  const pending = win.pendingPage = {changes:new Map()};
  const initialTranslation = win.translating;
  let data;
  try { data = await api('window_open', { peer: win.peer, account, read }); }
  catch (error) {
    if (!win.opened && !win.forumChat && state.account === account && !state.locked && state.windows.includes(win) && win.request === request) {
      win.loadFailed = true;
      if (win.docked && WIDE()) render(); else drawWindow(win);
    }
    return;
  }
  finally { if (win.pendingPage === pending) win.pendingPage = null; }
  if (data && state.account === account && state.accountRevision === revision && !state.locked && state.windows.includes(win) && win.request === request) {
    if (data.forum || win.forumChat) {
      if (data.forum) showFloatingForum(win, data.chat);
      if (navigateForum) await openFloatingForum(win.forumChat, win);
      return;
    }
    if (pending.canSend !== undefined) data.can_send = pending.canSend;
    let redraw = !win.opened || (win.canSend === false) !== (data.can_send === false);
    win.canSend = data.can_send;
    win.opened = true;
    win.loadFailed = false;
    if (!pending.history && (data.messages.length || !win.messages.length)) {
      const rows = new Map(data.messages.map(item => [item.id, item]));
      for (const [id, delta] of pending.changes) {
        if (!delta) rows.delete(id);
        else if (delta.add || rows.has(id)) rows.set(id, delta.message);
      }
      win.messages = [...rows.values()].map(item => item.out && item.id <= pending.read ? {...item, read:true} : item);
      if (win.messages.length) win.historyLoaded = true;
    }
    if (data.chat) {
      redraw ||= win.kind !== data.chat.kind || win.name !== data.chat.name || win.emojiStatus !== data.chat.emoji_status;
      win.name = data.chat.name; win.kind = data.chat.kind; win.emojiStatus = data.chat.emoji_status;
      win.chat = data.chat;
    }
    if (redraw) { if (win.docked && WIDE()) render(); else drawWindow(win); }
    const key = draftKey(win.peer);
    if (state.drafts[win.peer] === initialDraft && !draftWrites.has(key) && !failedDraftWrites.has(key) && !draftSends.has(key)) {
      state.drafts[win.peer] = data.draft;
    }
    if (win.translating === initialTranslation) applyChatTranslation(win, data);
    if (!win.sending) restoreWindowDraft(win, state.drafts[win.peer]);
    drawWindowMessages(win, read);
  }
}
async function closeWindow(win) {
  if (win.sending || (win.opened && win.draftReady && !(await saveWindowDraft(win))) || !state.windows.includes(win)) return;
  const node = win.node;
  if (node && !win.docked) {
    node.inert = true;
    node.classList.add('closing-window');
    animateSurface(node, 'window', true, () => node.remove());
  } else node?.remove();
  state.windows = state.windows.filter((item) => item !== win);
  api('window_close', {peer: win.peer, account: win.account}).catch(() => {});
  saveWindows();
  if (win.docked && WIDE()) render();
}
// Docked windows are columns of the wide layout (returned to render); the rest float.
function syncWindows(wide) {
  const docked = [];
  for (const win of state.windows) {
    if (win.docked && wide) { win.node?.remove(); win.node = null; docked.push(drawWindow(win, true)); }
    else if (!win.node || !win.node.isConnected || win.node.classList.contains('docked')) drawWindow(win);
  }
  return docked;
}
function drawWindow(win, asColumn = false) {
  const docked = asColumn;
  const prompt = t('Escribe un mensaje');
  const field = h('textarea', { dir: 'auto', rows: 1, placeholder: prompt, 'aria-label': prompt,
    ...draftGestures(), oninput: () => { saveWindowDraft(win); updateFormatUI(field); },
    onkeydown: (event) => { if (event.key === 'Enter' && !event.shiftKey && !TOUCH && !event.isComposing && event.keyCode !== 229) { event.preventDefault(); sendFromWindow(win); } } });
  field.value = win.draft?.text || '';
  field.readOnly = !win.opened || win.canSend === false || !win.draftReady || draftSends.has(draftKey(win.peer));
  const tool = (label, title, action, attrs = {}) => h('button', { class: 'btn bare wintool', title, 'aria-label': title,
    onclick: (event) => { event.stopPropagation(); action(); }, ...attrs }, label);
  const bar = h('div', { class: 'winbar', onpointerdown: (event) => { if (!docked) dragWindow(event, win); } },
    avatar(win.peer, win.name, 'small'), nameWithStatus(win.name, win.emojiStatus),
    docked ? null : tool(win.minimized ? '▢' : '_', t('Minimize'), () => { win.minimized = !win.minimized; drawWindow(win); }),
    WIDE() ? tool(win.docked ? '⧉' : '⇥', win.docked ? t('Float') : t('Dock to the side'), () => {
      win.docked = !win.docked; win.node?.remove(); win.node = null; saveWindows(); render(); }) : null,
    win.opened && win.kind && win.kind !== 'secret' && feature('chat_translation')
      ? tool('⇄', t('Automatic translation (Premium)'), () => translateChat(win), {'data-translation-toggle': ''}) : null,
    tool('↗', t('Open chat'), () => win.forumChat ? openFloatingForum(win.forumChat, win) : openChat(win.peer, true, { id: win.peer, name: win.name })),
    tool('x', t('Close chat'), () => closeWindow(win)));
  const node = h('div', { class: 'chatwin ' + (docked ? 'docked pane' : 'floating') + (win.minimized && !docked ? ' min' : '') },
    bar, h('div', { class: 'winbody' }, win.forumChat ? button(t('Todos los temas'), () => openFloatingForum(win.forumChat, win))
      : win.opened ? null : win.loadFailed ? button(t('Reintentar'), () => refreshFloatingWindow(win, true, true)) : t('Cargando...')),
    win.opened && win.canSend !== false ? h('div', { class: 'wincompose' }, h('div', { class: 'context' }),
      formatBar(field, win),
      h('div', { class: 'line' }, h('div', { class: 'composer-field' }, field, selectionFormat(field, win)),
        h('button', { class: 'btn primary', onclick: () => sendFromWindow(win) }, '>'))) : null,
    docked ? null : h('div', { class: 'grip', onpointerdown: (event) => resizeWindow(event, win) }));
  if (!docked) {
    win.x = Math.max(0, Math.min(win.x, innerWidth - 120)); win.y = Math.max(0, Math.min(win.y, innerHeight - 50));
    Object.assign(node.style, { left: win.x + 'px', top: win.y + 'px', width: win.w + 'px', height: win.minimized ? 'auto' : win.h + 'px' });
  }
  const old = win.node;
  win.node = node;
  updateFormatUI(field);
  paintChatWallpaper(node.querySelector('.winbody'), win.peer);
  if (!docked) { if (old && old.isConnected && !old.classList.contains('docked')) old.replaceWith(node); else { old?.remove(); windowLayer.append(node); } }
  drawWindowMessages(win, true);
  drawWindowContext(win);
  return node;
}
function drawWindowMessages(win, toBottom) {
  const body = win.node?.querySelector('.winbody');
  if (!body || !win.opened || win.forumChat) return;
  const stick = toBottom || body.scrollHeight - body.scrollTop - body.clientHeight < 80;
  // Same reuse as the main chat: unchanged messages keep their node and picture.
  const context = [state.language, state.settings?.ascii_text, state.settings?.show_seconds, state.settings?.photo_previews, win.translate || '', win.translate ? translationScope() : ''].join('|');
  body.classList.toggle('bubbles', !!state.settings?.bubbles);
  if (!win.nodeCache || win.nodeCache.context !== context) win.nodeCache = { context, nodes: new Map() };
  const kept = new Map();
  const nodes = win.messages.slice(-200).map((message, index, visible) => {
    const key = JSON.stringify(message) + '\u0001' + JSON.stringify(win.translated?.[message.id] ?? null) + (win.originals?.has(message.id) ? 1 : 0);
    const known = win.nodeCache.nodes.get(message.id);
    const node = known && known.key === key && !kept.has(message.id) ? known.node : windowMessage(win, message);
    groupSender(node, message, visible[index-1], visible[index+1], win.kind === 'group', isSavedChat(win.chat || win));
    kept.set(message.id, { key, node });
    return node;
  });
  win.nodeCache.nodes = kept;
  reconcile(body, nodes.length ? nodes : [emptyHistory(win)]);
  watchImages(body);
  reviveAnimations(body);
  if (stick) body.scrollTop = body.scrollHeight;
  win.node.querySelector('[data-translation-toggle]')?.setAttribute('aria-pressed', String(!!win.translate));
  translatePending(win);
}
function windowMessage(win, message) {
  if (message.service) return h('div', { class: 'msg service' }, message.text);
  const text = message.visual ? message.caption : message.text;
  const showMenu = () => {
    if (state.locked || win.account !== state.account || !state.windows.includes(win)) return;
    const target = win.messages.find(row => row.id === message.id);
    if (target && !target.service) windowMessageMenu(win, target);
  };
  const hold = holdContextMenu(showMenu, 500, () => win.nodeCache?.nodes.get(message.id)?.node.isConnected);
  const node = h('article', { tabindex: 0, 'aria-haspopup': 'dialog', class: 'msg' + (message.out ? ' out' : ''),
    ...hold.events, onkeydown: (event) => messageActionKey(event, showMenu),
    onclick: () => { if (!hold.fired) showMenu(); } },
    h('div', { class: 'head' }, h('span', { class: 'who', style:peerInk(message) ? 'color:' + peerInk(message) : null }, message.sender), h('time', {class: 'header-clock'}, messageClock(message))),
    message.visual ? h('div', { class: 'media ' + message.kind, onclick: (event) => { event.stopPropagation(); if (message.kind !== 'sticker') viewer(message, win.peer, null, win); } },
      state.settings?.photo_previews === false && message.kind !== 'sticker' ? t(message.kind === 'video' ? 'Vídeo' : 'Foto') : mediaImage(message, mediaUrl(win.peer, message.id, true))) : null,
    text ? messageText(message, win) : null,
    !message.visual && ['file', 'audio'].includes(message.kind)
      ? h('div', { class: 'file' }, h('button', { class: 'btn', onclick: (event) => { event.stopPropagation(); openFile(message, win.peer); } }, t('Open'))) : null,
    // 4.0 phase 3w: «Join call» under a conference invitation, as in the chat (calls are the active account's).
    message.kind === 'conference' && state.groupCallsAvailable && win.account === state.account
      ? h('button', { class: 'comments-button', onclick: (event) => { event.stopPropagation(); conferenceInvitation(message, win.peer); } }, '📞 ' + t('Join call')) : null,
    messageReactions(message, win.peer),
    messageFooter(message));
  if (message.kind === 'sticker' && message.sticker_id) {
    const img = node.querySelector('.media.sticker img');
    if (img) animated(img, message.sticker_id);
  }
  styleMessageMedia(node, message);
  return node;
}
function windowMessageMenu(win, message) {
  const revision = state.accountRevision;
  const valid = () => !state.locked && revision === state.accountRevision && state.windows.includes(win) &&
    win.account === state.account && !win.protected && !win.chat?.protected &&
    win.messages.find(row => row.id === message.id) === message && !message.protected;
  actionSheet('message', t('Mensaje'), [
    ['reply', t('Responder'), () => {
      if (!win.opened || win.canSend === false || !win.draftReady || draftSends.has(draftKey(win.peer))) return;
      win.reply = message; drawWindowContext(win); saveWindowDraft(win); win.node?.querySelector('textarea')?.focus();
    }],
    !message.protected && !win.chat?.protected && !win.protected && ['copy', t('Copiar'), () => valid() && copy(message.visual ? message.caption || '' : message.text || '')],
    ...deletionItems(win, state.chats.find(chat => chat.id === win.peer) || win.chat || win, [message]),
  ], [...new Set([state.settings?.quick_reaction || '👍', ...QUICK])]
    .map(value => [reactionEmoji(value), () => react(message, value, win.peer)]));
  showMessageDates(message, win.peer, win.kind, false);
}
function drawWindowContext(win) {
  const context = win.node?.querySelector('.wincompose .context');
  if (!context) return;
  context.replaceChildren(...(win.reply ? [h('span', {}, t('Respondiendo a') + ' ' + win.reply.sender + ': ' + (win.reply.text || '').replace(/\s+/g, ' ')),
    button('x', () => {
      if (draftSends.has(draftKey(win.peer))) return;
      win.reply = null; drawWindowContext(win); saveWindowDraft(win);
    })] : []),
    ...(win.draft?.files || []).map((file) => h('span', {}, file.name || file)),
    ...((win.draft?.files || []).some(isPhotoAttachment) ? [photoQualityControl(win.draft, value => {
      if (draftSends.has(draftKey(win.peer))) return;
      win.draft = {...win.draft, photo_quality: value};
      saveWindowDraft(win);
    }, draftSends.has(draftKey(win.peer)))] : []));
}
function restoreWindowDraft(win, record) {
  win.draftReady = !!record;
  win.draft = record || emptyDraft();
  win.reply = win.draft.reply ? win.messages.find(item => item.id === win.draft.reply)
    || {id: win.draft.reply, sender: '', text: t('Mensaje')} : null;
  const field = win.node?.querySelector('textarea');
  if (field) {
    if (field.value !== win.draft.text) field.value = win.draft.text;
    updateFormatUI(field);
    field.readOnly = !win.opened || win.canSend === false || !win.draftReady || draftSends.has(draftKey(win.peer));
  }
  drawWindowContext(win);
}
function saveWindowDraft(win) {
  if (!win.opened || win.canSend === false || !win.draftReady || win.account !== state.account || !state.windows.includes(win)
      || draftSends.has(draftKey(win.peer))) return Promise.resolve(false);
  const field = win.node?.querySelector('textarea');
  if (!field) return Promise.resolve(true);
  const previous = win.draft || emptyDraft();
  const text = field.value;
  const before = [...previous.text], after = [...text];
  let start = 0, oldEnd = before.length, newEnd = after.length;
  while (start < oldEnd && start < newEnd && before[start] === after[start]) start++;
  while (oldEnd > start && newEnd > start && before[oldEnd - 1] === after[newEnd - 1]) {
    oldEnd--; newEnd--;
  }
  const rebase = (spans) => spans.flatMap(([a, b, ...rest]) => {
    if (b <= start) return [[a, b, ...rest]];
    if (a >= oldEnd) return [[a + newEnd - oldEnd, b + newEnd - oldEnd, ...rest]];
    return [];
  });
  win.draft = {...previous, text, formats: rebase(previous.formats), custom: rebase(previous.custom),
    reply: win.reply?.id ?? null};
  return writeDraft(win.peer, win.draft, {peer: win.peer}, win);
}
async function sendFromWindow(win) {
  const field = win.node?.querySelector('textarea');
  const key = draftKey(win.peer);
  if (!field || !win.opened || win.canSend === false || !win.draftReady || win.account !== state.account || draftSends.has(key)
      || (!field.value.trim() && !win.draft?.files.length)) return;
  const write = saveWindowDraft(win);
  const {text, reply, files, formats, custom} = win.draft;
  const photo_quality = selectedPhotoQuality(win.draft);
  win.sending = true;
  draftSends.add(key);
  syncDraftReadOnly(win.peer);
  const params = {peer: win.peer, account: win.account, reply_to: reply, spans: formats, custom};
  try {
    if (!(await write) || state.account !== win.account || !state.windows.includes(win)) return;
    const result = await api('window_send', {...params, keys: files.map(file => file.key || file), text, photo_quality});
    if (result && state.account === win.account && state.windows.includes(win)) {
      if (result.forum) { showFloatingForum(win, result.chat); return; }
      state.drafts[win.peer] = emptyDraft();
      restoreWindowDraft(win, state.drafts[win.peer]);
      drawChatList();
    }
  } catch (error) { toast(error.message, 'error'); }
  finally {
    win.sending = false;
    draftSends.delete(key);
    if (win.account === state.account) syncDraftReadOnly(win.peer);
  }
}
function syncDraftReadOnly(peer) {
  const sending = draftSends.has(draftKey(peer));
  for (const win of state.windows) {
    const field = win.peer === peer && win.node?.querySelector('textarea');
    if (field) field.readOnly = !win.opened || win.canSend === false || !win.draftReady || sending;
    const quality = win.peer === peer && win.node?.querySelector('.photo-quality select');
    if (quality) quality.disabled = sending;
  }
  const field = state.open && composerPeer() === peer && document.getElementById('field');
  if (field) {
    field.readOnly = sending;
    const quality = field.closest('.composer')?.querySelector('.photo-quality select');
    if (quality) quality.disabled = sending;
  }
}
function dragWindow(event, win) {
  if (event.target.closest('button')) return;
  event.preventDefault();
  const bar = event.currentTarget, node = win.node;
  bar.setPointerCapture(event.pointerId);
  const startX = event.clientX - win.x, startY = event.clientY - win.y;
  const body = node.querySelector('.winbody');
  windowLayer.append(node);  // to the front
  const move = (moved) => {
    win.x = Math.max(-win.w + 80, Math.min(innerWidth - 80, moved.clientX - startX));
    win.y = Math.max(0, Math.min(innerHeight - 40, moved.clientY - startY));
    node.style.left = win.x + 'px'; node.style.top = win.y + 'px';
    incomingFields.get(body)?.place?.();
  };
  bar.addEventListener('pointermove', move);
  const done = () => { bar.removeEventListener('pointermove', move); saveWindows(); };
  bar.addEventListener('pointerup', done, { once: true });
  bar.addEventListener('pointercancel', done, { once: true });
}
function resizeWindow(event, win) {
  event.preventDefault();
  const grip = event.currentTarget, node = win.node;
  grip.setPointerCapture(event.pointerId);
  const move = (moved) => {
    win.w = Math.max(260, Math.min(innerWidth - win.x, moved.clientX - win.x));
    win.h = Math.max(200, Math.min(innerHeight - win.y, moved.clientY - win.y));
    node.style.width = win.w + 'px'; node.style.height = win.h + 'px';
  };
  grip.addEventListener('pointermove', move);
  const done = () => { grip.removeEventListener('pointermove', move); saveWindows(); };
  grip.addEventListener('pointerup', done, { once: true });
  grip.addEventListener('pointercancel', done, { once: true });
}
function restoreWindows() {
  if (state.windowsRestored) return;
  state.windowsRestored = true;
  for (const item of (state.appearance || {}).windows || []) {
    if (item.account === state.account) openWindow({ id: item.peer, name: item.name }, item.docked, item);
  }
}

// one picture from the gallery (backgrounds) -----------------------------------------
async function pickImage() {
  const file = await pickOnePhoto();
  return file?.key || null;
}

async function chooseBackground(target, sync = '') {
  const account = state.account, revision = state.accountRevision;
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  let key;
  try { key = await pickImage(); } catch (error) { if (current()) toast(error.message, 'error'); return; }
  if (!key) return;
  if (!current()) { api('discard_files', {keys: [key]}).catch(() => {}); return; }
  toast(t('Cargando...'));
  try {
    const look = await api('set_background', {key, target, sync, account});
    if (current()) { state.appearance = look; applySettings(); if (state.view === 'settings') render(); }
  } catch (error) { if (current()) toast(error.message, 'error'); }
}
// Where a new background applies: this device, all your devices, or (private chats) also the other person.
function backgroundSync(done, general = false, chat = null) {
  const items = [[t('Only on this device'), () => done('')],
    [general ? t('On all my TG-ASCII devices') : t('On all my devices (Telegram)'), () => done('devices')]];
  if (chat && chat.kind === 'user' && !chat.self) items.push([t('Also for {name}').replace('{name}', chat.name), () => done('both')]);
  sheet(t('Background'), items);
}

function chatBackgroundMenu(chat) {
  openWallpaperMenu(chat);
}

// The whole ramp is one edit. Cancel, switching account and locking never
// leave an intermediate colour in storage. Contact cards own their outer draft.
function rampEditor(label, initial, changed, moving) {
  const values = initial.slice();
  const box = h('div',{class:'ramp-editor'});
  const [toggle, motion] = check(t('Animate gradient'), moving);
  toggle.classList.add('ramp-toggle');
  motion.onchange = () => update();
  const preview = h('div',{class:'ramp-preview','aria-hidden':'true'});
  const update = () => {
    preview.style.background = rampPaint(values, '', motion.checked) || values[0] || '';
    preview.classList.toggle('moving', validRamp(values) && motion.checked);
    changed(values.slice(), motion.checked);
  };
  function draw() {
    preview.style.background = rampPaint(values, '', motion.checked) || values[0] || '';
    box.replaceChildren(preview,...values.map((color,i) => h('div',{class:'ramp-stop'},
      h('input',{type:'color',value:color,'aria-label':label + ' ' + (i+1),
        oninput:e => { values[i] = e.target.value; update(); }}),
      values.length > 1 && symbolButton('−',t('Remove')+' '+(i+1),() => {values.splice(i,1);update();draw();}))),
      values.length < 4 && symbolButton('+', t('Add'), () => {
        values.push(values[values.length - 1] === '#ffffff' ? '#000000' : '#ffffff'); update(); draw();
      }));
    toggle.hidden = !validRamp(values);
    preview.classList.toggle('moving', !toggle.hidden && motion.checked);
    box.append(toggle);
  }
  draw();
  return box;
}
function rampButton(key,label,first,last) {
  const current = state.appearance?.color_stops?.[key];
  const initial = validRamp(current) ? current : [first,last].filter(c => /^#[0-9a-f]{6}$/i.test(c));
  if (!initial.length) initial.push('#808080');
  const title = t('Color / gradient') + ' · ' + label;
  const control = symbolButton('＋',title,() => {
    const owner = state.account, revision = state.accountRevision;
    let values = initial.slice();
    let moving = rampMoves(key);
    const editor = rampEditor(label,values,(v,on) => {values = v; moving = on;},moving);
    formSheet(title,[editor,button(t('Restablecer'),() => {
      values = []; editor.replaceChildren(t('Default'));
    })],t('Guardar'),async () => {
      if (!editor.isConnected || state.locked || state.account !== owner || state.accountRevision !== revision) return false;
      return Boolean(await saveLook(current => {
        const patch = {color_stops:{[key]:values}};
        if (validRamp(values) && rampMoves(key,current.presentation) !== moving) {
          patch.presentation_changes = {color_motion_exceptions:rampMotionEdit(current.presentation, {[key]:moving})};
        }
        return patch;
      }));
    });
  });
  control.dataset.ramp = key;
  if (validRamp(initial)) control.style.backgroundImage = rampPaint(initial);
  return control;
}

function appearanceSection(save) {
  const settings = state.settings, look = state.appearance || {};
  const theme = document.documentElement.dataset.theme || 'dark';
  const color = (key, label, fallback) => h('div', { class: 'setting' }, h('span', {}, label),
    h('input', { type: 'color', 'aria-label':label, 'data-color': key,
      value: settings[key] || getComputedStyle(document.documentElement).getPropertyValue('--' + fallback).trim() || PALETTES[theme][fallback],
      onchange: (event) => save({ [key]: event.target.value }) }),
    !key.endsWith('_end_color') && rampButton('s:'+key,label,settings[key] || PALETTES[theme][fallback],
      settings[key.replace('_color','_end_color')]),
    settings[key] ? button('x', () => save({ [key]: '' })) : null);
  const slider = (key, label) => h('div', {class: 'setting effect-setting'}, h('span', {}, label),
    numericSlider(label, settings[key] || 0, 0, settings.radius_max || 48, value => save({[key]: value}), 48));
  const choices = [['', t('Default')], ['courier', 'Courier'], ['sans', 'Sans'], ['serif', 'Serif'], ['system', t('Sistema')],
    ['rounded', 'Rounded'], ['humanist', 'Trebuchet / Roboto'], ['classic', 'Palatino'], ['book', 'Georgia'], ['mono', 'Monospace']];
  if (PLATFORM === 'iOS' || MAC || PLATFORM === 'macOS') choices.push(...APPLE_FONTS.map(appleFontLabel));
  else if (PLATFORM === 'Android') choices.push(...ANDROID_FONTS);
  // A choice made on another device stays selected and named here.
  if (look.font && !choices.some(([value]) => value === look.font)) {
    const known = [...APPLE_FONTS, ...ANDROID_FONTS].find(([value]) => value === look.font);
    if (known) choices.push(known);
  }
  const fonts = h('select', {'aria-label': t('Typeface'), onchange: event => saveLook({font: event.target.value})},
    choices.map(([value, text]) => h('option', {value, selected: (look.font || '') === value,
      style: 'font-family:' + (FONTS[value] || 'inherit')}, text)));
  const brightness = numericSlider(t('Brightness'), 100 - Number(look.dim ?? 55), 0, 100, value => saveLook({dim: 100 - value}));
  return {
    colors: [color('text_color', t('Text color'), 'text'), color('background_color', t('Background color'), 'bg'), color('accent_color', t('Accent color'), 'strong'),
      color('accent_end_color', t('Accent gradient end'), 'strong'),
      color('bubble_in_color', t('Color de burbujas recibidas'), 'panel'),
      color('bubble_in_end_color', t('Incoming bubble gradient end'), 'panel'),
      adaptiveIncomingControl(),
      color('bubble_out_color', t('Color de burbujas enviadas'), 'selected'),
      color('bubble_out_end_color', t('Outgoing bubble gradient end'), 'selected')],
    corners: [slider('bubble_radius', t('Bubble corners')), slider('button_radius', t('Button corners')), slider('menu_radius', t('Menu corners'))],
    typeface: h('div', { class: 'setting' }, h('span', {}, t('Typeface')), fonts),
    backgrounds: [
      h('div', { class: 'setting' }, h('span', {}, t('All chats in this app')),
        button(t('Chat background'), () => openWallpaperMenu(null))),
      button(t('Telegram chat themes'), () => tgChatThemes.open(null)),
      switchSetting(t('Use Telegram chat backgrounds when available'), !!look.chat_wallpapers?._follow,
        () => setWallpaperFollowing(!look.chat_wallpapers?._follow)),
      h('div', { class: 'setting' }, h('span', {}, t('Interface background image')),
        button(t('Image'), () => backgroundSync((sync) => chooseBackground('interface', sync), true)),
        look.background ? button(t('Remove'), () => attempt(() => api('clear_background'), (result) => { state.appearance = result; applySettings(); render(); }), 'danger') : null),
      look.background ? h('div', { class: 'setting' }, h('span', {}, t('Brightness')), brightness) : null,
      switchSetting(t('Sync the background with my other TG-ASCII devices'), look.background_sync, () => saveLook({ background_sync: !look.background_sync })),
      h('div', { class: 'muted small' }, t('Chat backgrounds: ⋯ in each chat › Chat background. They can stay on this device, appear on all your devices, or also for the other person.'))],
    view: h('div', { class: 'setting' }, h('span', {}, t('View')), h('select', { onchange: (event) => saveLook({ layout: event.target.value }) },
      [['auto', t('Automatic')], ['single', t('Single view')], ['double', t('Double view')]].map(([value, label]) =>
        h('option', { value, selected: (look.layout || 'auto') === value }, label)))),
    sections: splitSectionSettings(look),
    reset: button(t('Reset panel sizes'), () => {
      state.windows.forEach((win, index) => Object.assign(win, defaultGeometry(index)));
      saveLook({ side_width: 0, windows: state.windows.map((win) => ({ peer: win.peer, name: win.name, docked: win.docked, x: win.x, y: win.y, w: win.w, h: win.h })) });
    }),
  };
}

// Confirm / ask for text inside the app: WebViews do not show prompt() / confirm().
function confirmThen(text, action, kind = 'danger', native = true) {
  if (native && window.tgNativeDialogs?.confirm(text, action, kind, () => confirmThen(text, action, kind, false))) return;
  sheet(text, [[t('Confirm'), action, kind]], null, false);
}
function promptThen(title, options, action, native = true) {
  if (native && window.tgNativeDialogs?.prompt(title, options, action, () => promptThen(title, options, action, false))) return;
  const input = h('input', { type: options.type || 'text', value: options.value || '', maxlength: options.maxlength || null, placeholder: options.placeholder || '',
    autocomplete: 'off', inputmode: options.inputmode || null });
  formSheet(title, [input, options.note ? h('div', { class: 'muted small' }, options.note) : null].filter(Boolean),
    options.submit || t('Continuar'), () => action(input.value));
}
// Marks that a system screen (picker, viewer, other app) is about to cover ours.
function keepUnlocked(seconds = 120) {
  state.keepUnlocked = true;
  clearTimeout(state.keepTimer);
  state.keepTimer = setTimeout(() => { state.keepUnlocked = false; }, seconds * 1000);
  api('expect_external', { seconds }).catch(() => {});
}

// forms in a sheet ---------------------------------------------------------------------
function formSheet(title, nodes, submitLabel, submit) {
  if (window.tgNativeDialogs?.sync()) return;
  const layer = document.getElementById('sheet-layer');
  let panel;
  const run = async () => {
    const ok = await submit();
    if (ok !== false && currentSheetPanel === panel) closeSheet();
  };
  layer.replaceChildren(h('div', { class: 'sheet form', onclick: (event) => event.stopPropagation() },
    h('h3', {}, title), ...nodes,
    h('div', { class: 'actions' }, button(submitLabel, run, 'primary'), button(t('Cancelar'), closeSheet))));
  activateSheet(layer);
  panel = currentSheetPanel;
  layer.onclick = closeSheet;
  layer.querySelector('input')?.focus();
}
const labelled = (label, input) => h('label', { class: 'field wide' }, h('span', {}, label), input);
const check = (label, checked = false) => {
  const input = h('input', { type: 'checkbox' }); input.checked = checked;
  return [h('label', { class: 'check' }, input, h('span', {}, label)), input];
};

function pollSheet() {
  const open = state.open;
  const destination = sendDestination(open);
  const question = h('input', {type: 'text', maxlength: 300});
  const answers = h('div', {class: 'answers'});
  const options = [];
  const [quizRow, quiz] = check(t('Quiz'));
  const [anonymousRow, anonymous] = check(t('Anonymous votes'), true);
  const [multipleRow, multiple] = check(t('Multiple answers'));
  const [openRow, openAnswers] = check(t('Participants can add answers'));
  const [revotingRow, revoting] = check(t('Allow changing the vote'), true);
  const [shuffleRow, shuffle] = check(t('Shuffle answer order'));
  const [hiddenRow, hidden] = check(t('Hide results until the poll closes'));
  const [subscribersRow, subscribers] = check(t('Only eligible subscribers can vote'));
  const explanation = h('textarea', {maxlength: 200, rows: 2});
  const files = {};
  const attachment = (slot) => {
    const name = h('span', {}, t('Attachment'));
    const removeFile = button(t('Remove file'), () => {
      if (!files[slot]) return;
      api('discard_files', {keys: [files[slot]]}).catch(() => {});
      delete files[slot];
      name.textContent = t('Attachment');
      removeFile.hidden = true;
    });
    removeFile.hidden = true;
    return h('div', {class: 'actions'}, name, button(t('Choose file'), () => {
      chooseFiles('media', {limit: 1, accept: '.jpg,.jpeg,.png,.mp4', receive: ([file]) => {
        if (!file || !name.isConnected) return;
        if (files[slot]) api('discard_files', {keys: [files[slot]]}).catch(() => {});
        files[slot] = file.key;
        name.textContent = file.name;
        removeFile.hidden = false;
      }});
    }), removeFile);
  };
  const explanationRow = h('div', {}, labelled(t('Quiz explanation'), explanation), attachment('solution_media'));
  const countries = h('input', {type: 'text'});
  const duration = h('input', {type: 'number', min: 5, step: 1});
  const add = button(t('Add answer'), addAnswer);
  const remove = button(t('Remove last answer'), () => {
    if (options.length <= 2) return;
    options.pop().row.remove();
    refresh();
  });
  function addAnswer() {
    if (options.length >= 12) return;
    const label = t('Answer') + ' ' + (options.length + 1);
    const input = h('input', {type: 'text', maxlength: 100, placeholder: label, 'aria-label': label});
    const [correctRow, correct] = check(t('Correct answer'));
    const row = h('div', {}, input, correctRow);
    options.push({row, input, correctRow, correct});
    answers.append(row);
    refresh();
  }
  function refresh() {
    for (const {correctRow} of options) correctRow.hidden = !quiz.checked;
    explanationRow.hidden = !quiz.checked;
    openRow.hidden = revotingRow.hidden = quiz.checked;
    remove.disabled = options.length <= 2;
    add.disabled = options.length >= 12;
  }
  quiz.addEventListener('change', refresh);
  addAnswer();
  addAnswer();
  let submitting = false;
  formSheet(t('Poll'), [labelled(t('Question'), question), attachment('attached_media'), quizRow, answers,
    h('div', {class: 'actions'}, add, remove), explanationRow, anonymousRow, multipleRow,
    h('details', {}, h('summary', {}, t('More options')), openRow, revotingRow, shuffleRow, hiddenRow,
      subscribersRow, labelled(t('Allowed country codes, comma-separated (optional)'), countries),
      labelled(t('Close after this many seconds (optional)'), duration))], t('Create'), async () => {
    if (submitting || state.uploading || state.open !== open) return false;
    submitting = true;
    try {
      const attachments = {...files};
      if (!quiz.checked) delete attachments.solution_media;
      const result = await attempt(() => api('send_poll', {...destination, question: question.value,
        answers: options.map(({input}) => input.value.trim()),
        quiz: quiz.checked, correct: options.flatMap(({correct}, index) => correct.checked ? [index] : []),
        solution: explanation.value, anonymous: anonymous.checked, multiple: multiple.checked,
        open_answers: !quiz.checked && openAnswers.checked, revoting: !quiz.checked && revoting.checked,
        shuffle: shuffle.checked, hidden_results: hidden.checked, subscribers_only: subscribers.checked,
        countries: countries.value.split(',').map((value) => value.trim()).filter(Boolean),
        close_period: duration.value ? Number(duration.value) : null, files: attachments}));
      if (!result || state.open !== open) return false;
      if (result.message) EVENTS.message({peer: open.peer, message: result.message});
      consumeReply(open, destination.reply_to);
      queuedNote(result);
    } finally { submitting = false; }
  });
}

async function shareContactSheet() {
  const open = state.open;
  const destination = sendDestination(open);
  const sendCard = (first, last, phone) => {
    if (state.open !== open) return;
    return attempt(() => api('send_contact', {...destination, first, last, phone}), (result) => {
      consumeReply(open, destination.reply_to);
      queuedNote(result);
    });
  };
  const manual = () => {
    const first = h('input', { type: 'text' }), last = h('input', { type: 'text' }), phone = h('input', { type: 'tel', placeholder: '+34…' });
    formSheet(t('Share contact'), [labelled(t('First name'), first), labelled(t('Last name'), last), labelled(t('Phone number'), phone)],
      t('Enviar'), async () => (await sendCard(first.value, last.value, phone.value)) ? true : false);
  };
  const revision = state.accountRevision;
  if (state.contacts === null) await loadContacts();
  if (state.accountRevision !== revision || state.locked || state.open !== open) return;
  const people = (state.contacts || []).filter((item) => item.phone);
  sheet(t('Share contact'), [[t('First name') + ' / ' + t('Phone number') + '…', manual],
    ...people.map((item) => [item.name + ' · +' + item.phone, () => sendCard(item.first || item.name, item.last || '', item.phone)])]);
}

async function chooseFiles(kind, {receive = addAttachments, limit = 10 - state.attachments.length, accept = null} = {}) {
  const open = state.open, revision = state.accountRevision, panel = currentSheetPanel, edit = state.editing;
  const current = () => state.open === open && state.editing === edit && revision === state.accountRevision && !state.locked &&
    (receive === addAttachments || !panel || currentSheetPanel === panel);
  const discard = files => files?.length && api('discard_files', {keys: files.map(file => file.key)}).catch(() => {});
  if (open?.sending) return;
  const received = files => {
    if (receive === addAttachments && files?.length) {
      if (kind === 'any') state.photo_quality = 'original';
      else if (!state.attachments.length || (state.photo_quality !== 'original' && !state.attachments.some(isPhotoAttachment))) {
        state.photo_quality = files.some(isPhotoAttachment)
          ? selectedPhotoQuality({photo_quality: state.appearance?.presentation?.default_photo_quality}) : 'sd';
      }
    }
    receive(files);
  };
  keepUnlocked(120);
  if (PLATFORM === 'Android') {
    state.uploading += 1; drawAttachments();
    try {
      const files = await api('pick_files', {kind});
      const keep = current() ? (files || []).slice(0, limit) : [];
      discard((files || []).slice(keep.length));
      if (current()) received(keep);
    }
    catch (error) { toast(error.message, 'error'); }
    finally { state.uploading -= 1; drawAttachments(); }
    return;
  }
  const camera = kind === 'camera';
  const input = h('input', { type: 'file', multiple: !camera && limit > 1, hidden: true,
    accept: accept || (camera ? 'image/*' : ['media', 'gallery'].includes(kind) ? 'image/*,video/*' : null),
    capture: camera && !MAC ? 'environment' : null });
  input.addEventListener('cancel', () => input.remove(), {once: true});
  input.addEventListener('change', async () => {
    if (!current()) { input.remove(); return; }
    const files = [...input.files].slice(0, limit);
    input.remove();
    for (const file of files) {
      if (!current()) break;
      state.uploading += 1; drawAttachments();
      try {
        const response = await fetch('/upload?' + resourceAuth() + '&name=' + encodeURIComponent(file.name),
          { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file });
        if (!response.ok) throw new Error('HTTP ' + response.status);
        const data = await response.json();
        if (current()) received([{...data.result,
          preview: receive === addAttachments && file.type.startsWith('image/') ? URL.createObjectURL(file) : null}]);
        else discard([data.result]);
      } catch (error) { toast(error.message, 'error'); }
      finally { state.uploading -= 1; drawAttachments(); }
    }
  });
  document.body.append(input);
  input.click();
}

function addAttachments(files) {
  if (state.editing && files?.length) {
    const allowed = state.editing.edit_media && !state.open?.sending;
    if (allowed) dropEditAttachment();
    const removed = files.slice(allowed ? 1 : 0);
    if (removed.length) api('discard_files', {keys: removed.map(file => file.key)}).catch(() => {});
    files = allowed ? files.slice(0, 1) : [];
  }
  for (const file of files || []) if (state.attachments.length < 10) state.attachments.push(file);
  drawAttachments(); saveDraft();
}

function humanSize(bytes) {
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes, unit = 0;
  while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit += 1; }
  return (unit ? value.toFixed(1) : value) + ' ' + units[unit];
}

const PHOTO_QUALITY_CHOICES = [['sd', 'SD · Standard'], ['hd', 'HD · High quality'], ['original', 'Original as file']];
const selectedPhotoQuality = record => PHOTO_QUALITY_CHOICES.some(([value]) => value === record?.photo_quality)
  ? record.photo_quality : 'sd';
const isPhotoAttachment = file => /\.(jpe?g|png|webp)$/i.test(typeof file === 'string' ? file : file.name || file.key || '');
function photoQualityControl(record, changed, disabled = false) {
  const select = h('select', {'aria-label': t('Photo quality'), disabled,
    onchange: event => changed(event.target.value)}, PHOTO_QUALITY_CHOICES.map(([value, label]) =>
      h('option', {value}, t(label))));
  select.value = selectedPhotoQuality(record);
  return h('label', {class: 'photo-quality'}, h('span', {}, t('Photo quality') + ' '), select);
}

function drawAttachments() {
  const box = document.getElementById('attachments');
  if (!box) return;
  box.replaceChildren(...state.attachments.map((file, index) => h('div', { class: 'chip' },
    file.preview ? h('img', { src: file.preview, alt: '' }) : null,
    h('span', {}, file.name + ' · ' + humanSize(file.size)),
    button('x', () => {
      if (state.open?.sending) return;
      const removed = state.attachments.splice(index, 1)[0];
      if (state.editing) api('discard_files', {keys: [removed.key]}).catch(() => {});
      if (removed.preview?.startsWith('blob:')) URL.revokeObjectURL(removed.preview);
      drawAttachments(); saveDraft();
    }))),
    ...(state.uploading ? [h('div', { class: 'chip' }, h('span', { class: 'spinner' }, t('Enviando...') + ' '))] : []),
    ...(!state.editing && state.open?.chat.kind!=='secret' && state.attachments.length && state.attachments.every(f=>isPhotoAttachment(f)||String(f.type||f.name).match(/video|[.](mp4|mov|webm)$/i)) ?
      [button(t(state.open.captionAbove?'Caption above':'Caption below'),()=>{state.open.captionAbove=!state.open.captionAbove;drawAttachments();})] : []),
    ...(!state.editing && state.attachments.some(isPhotoAttachment) ? [photoQualityControl(state, value => {
      if (state.open?.sending) return;
      state.photo_quality = value; saveDraft();
    }, !!state.open?.sending)] : []));
  composerMode();
}

async function send(options = {}) {
  const field = document.getElementById('field');
  const open = state.open;
  if (!field || !open || open.sending || state.uploading) return;
  const peer = composerPeer(open), key = draftKey(peer), account = state.account;
  if (draftSends.has(key)) return;
  const text = field.value;
  if (state.editing) {
    const target = state.editing;
    const {formats, custom, files} = draftContents(peer, text);
    if (!text.trim() && !files.length && (!target.kind || target.kind === 'webpage')) return;
    if (files.length && !target.edit_media) return;
    open.sending = true;
    draftSends.add(key);
    syncDraftReadOnly(peer);
    try {
      const edit = {peer:open.peer, id:target.id, text, custom, media:files[0] || null};
      const result = target.editSchedule
        ? await attempt(() => api('scheduled_edit', {...edit, schedule:target.editSchedule, spans:formats}), () => toast(t('Saved.')))
        : await attempt(() => api('edit', {...edit, formats}), queuedNote);
      if (result !== undefined && state.open === open && state.editing === target) {
        dropEditAttachment();
        state.editing = null;
        restoreComposer(document.getElementById('field'), state.drafts[peer]);
      }
    } finally {
      open.sending = false;
      draftSends.delete(key);
      if (state.account === account) syncDraftReadOnly(peer);
      if (state.open === open) composerMode();
    }
    return;
  }
  if (!text.trim() && !state.attachments.length) return;
  const write = saveDraft();
  open.sending = true;
  draftSends.add(key);
  syncDraftReadOnly(peer);
  const {formats, custom, reply, files, photo_quality} = draftContents(composerPeer(open), text);
  const params = {peer: open.peer, account: state.account, reply_to: reply, thread_root: open.thread?.root, topic_id: open.topic?.id, ...options};
  try {
    if (!(await write) || state.open !== open) return;
    const result = options.reminder
      ? await api('note_reminder', {account, peer:open.peer, text, spans:formats, custom, reply_to:reply, clear_draft:true, ...options.reminder})
      : files.length ? await api('send_files', {...params, keys: files, caption: text, spans: formats, custom, photo_quality, ...(open.captionAbove?{caption_above:true}:{})})
      : await api('send', {...params, text, spans: formats, custom});
    if (result && state.open === open) {
      for (const file of state.attachments) if (file.preview?.startsWith('blob:')) URL.revokeObjectURL(file.preview);
      open.captionAbove=false;
      state.drafts[peer] = emptyDraft();
      restoreComposer(document.getElementById('field'), state.drafts[peer]);
      drawChatList();
      if (options.schedule) toast(t(isSavedChat(open.chat) ? 'Create a reminder' : 'Schedule message') + ' ✓');
    }
    return result;
  } catch (error) { toast(error.message, 'error'); }
  finally {
    open.sending = false;
    draftSends.delete(key);
    if (state.account === account) syncDraftReadOnly(peer);
  }
}

// Stickers and custom emoji (desktop: sticker_picker.open_picker): packs, recent,
// search by name / keyword / emoji, send or insert, view and save a pack.
function stickerPreview(doc, custom, use, viewPack) {
  const panel = currentSheetPanel;
  if (!panel) return;
  panel.querySelector('.sticker-preview')?.remove();
  const close = () => preview.remove();
  const show = action => () => { close(); action(); };
  const art = doc.standard ? doc.emoji : customEmoji(doc.id, doc.emoji, false);
  const preview = h('div', {class: 'sticker-preview', role: 'dialog', 'aria-label': doc.emoji || 'GIF',
    onclick: event => { event.stopPropagation(); if (event.target === preview) close(); },
    onkeydown: event => { if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); } }},
    h('div', {class: 'sticker-preview-art'}, art),
    doc.emoji ? h('span', {class: 'sticker-preview-emoji'}, doc.emoji) : null,
    h('div', {class: 'actions'}, button(t(custom ? 'Add' : 'Enviar'), show(use), 'primary'),
      viewPack ? button(t('View pack'), show(viewPack)) : null,
      doc.savedGifAction && state.open && state.open.chat.kind!=='secret' ? button(t('Saved GIFs'),show(()=>
        telegramTools('gif',state.open.peer,state.open.topic?.id,{document_id:String(doc.id)}))) : null, button(t('Cerrar'), close)));
  panel.append(preview);
  preview.querySelector('button').focus({preventScroll: true});
}

function stickerGridCell(doc, custom, use, viewPack = null) {
  const hold = holdContextMenu(() => stickerPreview(doc, custom, use, viewPack), 450);
  let art = doc.emoji;
  if (!doc.standard) {
    art = lazySrc(h('img', {alt: doc.emoji || 'GIF', decoding: 'async', onerror: event => {
      const img = event.target;
      if (!img.dataset.retried) {
        img.dataset.retried = '1';
        setTimeout(() => { if (img.isConnected) img.src = stickerUrl(doc.id) + '&r=1'; }, 1500);
      } else img.replaceWith(doc.emoji || 'GIF');
    }}), stickerUrl(doc.id));
    if (doc.animated || doc.video) animated(art, doc.id);
  }
  return h('button', {class: 'sticker-cell' + (doc.standard ? ' standard-emoji' : ''), title: doc.emoji || 'GIF',
    ...hold.events, onclick: () => { if (!hold.fired) use(); }}, art);
}

NO_RETRY.add('sticker_manage');
NO_RETRY.add('sticker_create');

// A cover is a versioned, opaque image token. It is never a sendable document.
function stickerCover(pack) {
  const fallback = () => h('span', {class: 'pack-initial'}, Array.from(pack.title || '?')[0]);
  return pack.cover ? lazySrc(h('img', {class: 'pack-cover', alt: '', decoding: 'async',
    onerror: event => event.target.replaceWith(fallback())}), stickerUrl(pack.cover)) : fallback();
}

function stickerConfirm(panel, label, action, declined = null) {
  const previous = document.activeElement;
  const restore = () => { overlay.remove(); previous?.focus({preventScroll: true}); };
  const cancel = () => { restore(); declined?.(); };
  const yes = button(t('Confirm'), () => { restore(); action(); }, 'danger');
  const no = button(t('Cancelar'), cancel);
  const overlay = h('div', {class: 'sticker-preview', role: 'alertdialog', 'aria-label': label,
    onclick: event => { if (event.target === overlay) cancel(); },
    onkeydown: event => {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); cancel(); }
      if (event.key === 'Tab') { event.preventDefault(); (event.target === no ? yes : no).focus(); }
    }}, h('div', {class: 'picker-confirm'}, h('strong', {}, label), h('div', {class: 'actions'}, no, yes)));
  panel.append(overlay); no.focus({preventScroll: true});
}

function stickerPicker(custom, onChoose = null, gifs = false, expanded = false, onDismiss = null, includeStandard = false) {
  const open = state.open, revision = state.accountRevision, account = state.account;
  if (!open && !onChoose) return;
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class: 'sheet tall sticker-panel', 'aria-label': gifs ? 'GIF' : t(custom ? 'Emojis' : 'Stickers'),
    onclick: event => event.stopPropagation()});
  const owner = () => !state.locked && account === state.account && revision === state.accountRevision &&
    (onChoose || state.open === open);
  const lifetime = new AbortController();
  const recent = new Set();
  panel.classList.toggle('reduce-motion', !!state.settings?.reduce_animations);
  const current = () => owner() && panel.isConnected && !layer.hidden && currentSheetPanel === panel;
  const search = h('input', {type: 'search', placeholder: t('Buscar'), 'aria-label': t('Search packs, keywords or an emoji')});
  const rail = h('div', {class: 'pack-choices'});
  const feed = h('div', {class: 'picker-feed'});
  const scroll = h('div', {class: 'picker-scroll'});
  const status = h('div', {class: 'muted small', role: 'status'});
  const more = button(t('More'), () => runSearch(true)); more.hidden = true;
  const reload = () => { if (owner()) stickerPicker(custom, onChoose, gifs, expanded, onDismiss, includeStandard); };
  const settings = featured => { if (current()) stickerLibrary(featured ? 'featured' : 'main', reload); };
  let packs = null, timer = null, railTimer = null, version = 0, results = [], next = null;
  let sections = [], active, frame = 0, observer, jumpTarget;
  for (const type of ['pointerdown', 'touchstart', 'wheel', 'keydown']) {
    scroll.addEventListener(type, () => { jumpTarget = null; }, {passive: true});
  }
  function alignTarget(entry) {
    if (jumpTarget !== entry || !current() || !entry.node.isConnected) return;
    scroll.scrollTop = entry.node.offsetTop;
    select(entry);
    if (!entry.pending && entry.docs) jumpTarget = null;
  }
  const use = doc => {
    if (!current() || (!onChoose && (!custom && state.editing || open.sending))) return;
    if (onChoose) { if (includeStandard || !doc.standard) { closeSheet(); onChoose(doc); } return; }
    if (custom) {
      const field = document.getElementById('field');
      if (!field) return;
      if (doc.standard) {
        field.setRangeText(doc.emoji, field.selectionStart, field.selectionEnd, 'end');
        field.dispatchEvent(new Event('input'));
      } else insertDraftEmoji(field, doc);
      closeSheet(); field.focus();
    } else {
      const destination = sendDestination(open);
      closeSheet();
      attempt(() => api('send_sticker', {...destination, id: doc.id}), () => consumeReply(open, destination.reply_to));
    }
  };
  const cell = doc => stickerGridCell(gifs ? {...doc,savedGifAction:true} : doc, custom, () => use(doc),
    doc.standard || onChoose || gifs ? null : () => packView(doc, custom));
  const clearRecent = () => stickerConfirm(panel, t(custom ? 'Clear recent emoji' : 'Clear recent stickers'), async () => {
    if (!current()) return;
    const result = await attempt(() => api('sticker_manage', {action: 'clear_recent', account, custom}));
    if (current() && result?.ok) reset(packs || []);
  });
  const select = entry => {
    if (!entry || active === entry) return;
    active?.jump.removeAttribute('aria-current');
    active = entry;
    entry.jump.setAttribute('aria-current', 'true');
    const rect = entry.jump.getBoundingClientRect(), box = rail.getBoundingClientRect();
    if (rect.left < box.left || rect.right > box.right) rail.scrollLeft += rect.left - box.left + (rect.width - box.width) / 2;
  };
  function track() {
    frame = 0;
    if (!current() || !sections.length) return;
    const y = scroll.scrollTop + 12;
    let low = 0, high = sections.length;
    while (low + 1 < high) {
      const mid = (low + high) >> 1;
      if (sections[mid].node.offsetTop <= y) low = mid; else high = mid;
    }
    const last = scroll.scrollHeight > scroll.clientHeight && scroll.scrollHeight - scroll.clientHeight - scroll.scrollTop < 2;
    select(jumpTarget || (last ? sections[sections.length - 1] : sections[low]));
    if (!observer) for (const entry of sections) {
      const section = entry.node;
      visible(entry, section.offsetTop < y + scroll.clientHeight + 260 && section.offsetTop + section.offsetHeight >= y - 260);
    }
  }
  const schedule = () => { if (!frame) frame = requestAnimationFrame(track); };
  scroll.addEventListener('scroll', schedule, {passive: true});

  // Keep the entire scroll extent, but only mount and animate nearby packs.
  // Never fetch every sticker in order to draw the horizontal rail.
  const reserve = entry => {
    const count = Math.max(1, entry.size ?? entry.pack?.count ?? 1);
    entry.grid.style.aspectRatio = (custom ? 8 : 5) + '/' + Math.ceil(count / (custom ? 8 : 5));
  };
  function visible(entry, show) {
    if (entry.shown === show || (!show && entry === jumpTarget)) return;
    entry.shown = show;
    if (!show) {
      if (entry.pack && !entry.grid.contains(document.activeElement)) {
        entry.grid.replaceChildren(); reserve(entry);
        if (entry.docs) {
          recent.add(entry);
          if (recent.size > 8) {
            const oldest = recent.values().next().value;
            oldest.docs = null; recent.delete(oldest);
          }
        }
      }
    } else {
      recent.delete(entry); load(entry);
    }
  }
  async function load(entry) {
    if (!current() || entry.pending || !entry.node.isConnected) return;
    if (!entry.docs) {
      entry.pending = true;
      entry.grid.setAttribute('aria-busy', 'true');
      try {
        if (entry.pack && entry !== jumpTarget) {
          // A fast fling past dozens of sets should not trigger dozens of requests.
          await new Promise(resolve => setTimeout(resolve, 55));
          if (!current() || !entry.node.isConnected || !entry.shown) return;
        }
        const docs = await api('sticker_documents', {pack: entry.id}, lifetime.signal);
        if (!entry.shown || !entry.node.isConnected) return;
        entry.docs = docs; entry.size = docs.length;
      } catch {
        if (current() && entry.node.isConnected) {
          if (jumpTarget === entry) jumpTarget = null;
          entry.grid.replaceChildren(button(t('Reintentar'), () => load(entry)));
          entry.grid.style.aspectRatio = '';
        }
        return;
      } finally { entry.pending = false; entry.grid.removeAttribute('aria-busy'); }
    }
    if (!current() || !entry.node.isConnected || !entry.shown) return;
    const docs = onChoose && !includeStandard ? entry.docs.filter(doc => !doc.standard) : entry.docs;
    const create = entry.id === null && !onChoose && !state.editing && state.open.chat?.kind !== 'secret';
    if (!docs.length && !create && !entry.pack) {
      observer?.unobserve(entry.node);
      entry.jump.remove(); entry.node.remove();
      sections = sections.filter(item => item !== entry);
      if (!sections.length && !search.value.trim()) status.textContent = t('No results.');
      schedule(); return;
    }
    entry.grid.style.aspectRatio = '';
    entry.grid.replaceChildren(...docs.map(cell));
    if (create) entry.grid.prepend(h('button', {class: 'sticker-cell create-sticker', onclick: () => createWebSticker(current, reload)},
      h('span', {}, '+'), t('Create sticker')));
    if (entry.clear) entry.clear.hidden = !docs.length;
    if (jumpTarget) alignTarget(jumpTarget);
    schedule();
  }
  function section(id, title, symbol = null, pack = null, docs = null) {
    const grid = h('div', {class: 'sticker-grid' + (custom ? ' emoji' : gifs ? ' gifs' : '')});
    const clear = (id === null || id === 'recent_emoji') ? h('button', {hidden: true,
      title: t(custom ? 'Clear recent emoji' : 'Clear recent stickers'), onclick: clearRecent}, '×') : null;
    const node = h('section', {class: 'picker-section'},
      h('div', {class: 'picker-title'}, h('bdi', {}, title), clear), grid);
    const jump = h('button', {class: 'pack-jump', title, 'aria-label': title, onclick: () => {
      if (!current()) return;
      jumpTarget = entry;
      scroll.scrollTop = node.offsetTop; select(entry); visible(entry, true);
      if (entry.docs) alignTarget(entry);
    }}, pack ? stickerCover(pack) : symbol, h('small', {dir: 'auto'}, title));
    const entry = {node, grid, jump, id, pack, docs, clear};
    node.pickerSection = entry;
    if (pack) reserve(entry);
    sections.push(entry); rail.append(jump); feed.append(node);
    // The first section is always visible after reset. Start its read in the
    // catalogue callback, without waiting for a later IntersectionObserver frame.
    if (docs || sections.length === 1) visible(entry, true);
    if (!docs) observer?.observe(node);
    return entry;
  }
  function reset(list, found = null) {
    observer?.disconnect(); recent.clear(); sections = []; active = null; jumpTarget = null;
    rail.replaceChildren(); feed.replaceChildren();
    scroll.scrollTop = 0; rail.scrollLeft = 0;
    status.textContent = ''; more.hidden = true;
    if (gifs) rail.hidden = true;
    else if (!custom && !onChoose)
      rail.append(h('button', {class: 'pack-jump', title: t('Add stickers'), onclick: () => settings(true)}, '⊞'));
    if (found) {
      if (found.documents.length) section('results', t('Search results'), '⌕', null, found.documents);
      if (!list.length && !found.documents.length) status.textContent = t('No results.');
      more.hidden = found.next == null;
    } else if (gifs) section('gifs', 'GIF', 'GIF');
    else {
      section(custom ? 'recent_emoji' : null, t('Recent'), '◷');
      if (!custom) section('favourites', t('Favorites'), '☆');
    }
    for (const pack of list) section(pack.id, pack.title, null, pack);
    select(sections[0]); schedule();
  }
  async function runSearch(page = false) {
    if (!current()) return;
    const value = search.value.trim(), mine = ++version;
    if (!value) {
      if (packs) reset(packs);
      else {
        status.textContent = t('Cargando...');
        try {
          const list = await api('sticker_packs', {custom}, lifetime.signal);
          if (!current() || mine !== version) return;
          packs = list; reset(list);
        } catch { if (current() && mine === version) fail(); }
      }
      return;
    }
    status.textContent = t('Cargando...'); more.hidden = true;
    try {
      const found = await api('sticker_search', {query: value, custom: gifs ? 'gifs' : custom, offset: page ? next : 0}, lifetime.signal);
      if (!current() || mine !== version) return;
      next = found.next;
      if (page && results.length) {
        results.push(...found.documents);
        sections[0].grid.append(...found.documents.map(cell));
        status.textContent = ''; more.hidden = next == null;
      } else {
        results = found.documents; reset(found.packs || [], found);
      }
    } catch { if (current() && mine === version) fail(page); }
  }
  function fail(page = false) {
    status.replaceChildren(t('Search failed.'), button(t('Reintentar'), () => runSearch(page)));
  }
  search.oninput = () => { version++; more.hidden = true; clearTimeout(timer); timer = setTimeout(() => runSearch(), 280); };
  const tabs = onChoose || state.editing ? null : h('div', {class: 'picker-tabs'},
    ...[['GIF', false, true], [t('Stickers'), false, false], [t('Emojis'), true, false]].map(([label, isCustom, isGif]) =>
      h('button', {'aria-pressed': String(custom === isCustom && gifs === isGif), onclick: () => {
        if (current() && (custom !== isCustom || gifs !== isGif)) stickerPicker(isCustom, null, isGif, expanded);
      }}, label)));
  const filters = h('div', {class: 'picker-search'}, search,
    ...['❤️', '👍', '😂', '😭', '😍'].map(value => h('button', {onclick: () => {
      search.value = value; search.oninput();
    }}, value)));
  const resize = h('button', {class: 'picker-resize', onclick: () => expand(!expanded)});
  function expand(value) {
    expanded = value;
    panel.classList.toggle('expanded', value);
    resize.title = t(value ? 'Collapse picker' : 'Expand picker');
    resize.setAttribute('aria-label', resize.title);
    resize.setAttribute('aria-expanded', String(value));
    resize.textContent = value ? '⌄' : '⌃';
    schedule();
  }
  let drag = null, suppressClick = false;
  resize.addEventListener('click', event => {
    if (suppressClick && event.detail) event.stopImmediatePropagation();
    suppressClick = false;
  }, true);
  resize.onpointerdown = event => { drag = event.clientY; suppressClick = false; resize.setPointerCapture(event.pointerId); };
  resize.onpointercancel = () => { drag = null; };
  resize.onpointerup = event => {
    if (drag !== null && Math.abs(event.clientY - drag) > 24) {
      expand(event.clientY < drag);
      suppressClick = true;
    }
    drag = null;
  };
  const magnify = () => {
    rail.classList.add('browsing'); clearTimeout(railTimer);
    railTimer = setTimeout(() => rail.classList.remove('browsing'), 1400);
  };
  rail.addEventListener('wheel', magnify, {passive: true});
  rail.addEventListener('touchmove', magnify, {passive: true});
  const close = h('button', {class: 'picker-close', title: t('Cerrar'), onclick: () => {
    closeSheet();
    if (custom && !onChoose && owner()) document.getElementById('field')?.focus();
  }}, custom && !onChoose ? '⌨︎' : '×');
  const erase = custom && !onChoose ? h('button', {class: 'picker-gear', title: t('Delete'), onclick: () => {
    const field = document.getElementById('field');
    if (!current() || !field || field.readOnly || !field.selectionEnd) return;
    let start = field.selectionStart;
    if (start === field.selectionEnd) {
      const prefix = field.value.slice(0, start);
      start = graphemes ? graphemes.segment(prefix).containing(start - 1).index : start - Array.from(prefix).pop().length;
    }
    field.setRangeText('', start, field.selectionEnd, 'end');
    field.dispatchEvent(new Event('input'));
  }}, '⌫') : null;
  const gear = h('button', {class: 'picker-gear', title: t('Stickers and emojis'), onclick: () => settings(false)}, '⚙︎');
  scroll.append(filters, status, feed, more);
  if (custom) scroll.append(h('div', {class: 'muted small'}, t('Some emoji require Telegram Premium.')));
  panel.append(h('div', {class: 'picker-top'}, rail, erase ? gear : null, resize), scroll,
    h('div', {class: 'picker-bar'}, close, tabs, erase || gear));
  layer.replaceChildren(panel); activateSheet(layer); layer.onclick = closeSheet;
  if (!current()) return;
  if ('IntersectionObserver' in window) observer = new IntersectionObserver(entries => {
    for (const event of entries) if (event.target.isConnected) visible(event.target.pickerSection, event.isIntersecting);
  }, {root: scroll, rootMargin: '260px 0px'});
  panel.onDismiss = () => {
    lifetime.abort(); observer?.disconnect(); cancelAnimationFrame(frame); clearTimeout(timer); clearTimeout(railTimer); version++;
    if (onDismiss) queueMicrotask(() => { if (layer.hidden && !currentSheetPanel) onDismiss(); });
  };
  expand(expanded);
  if (gifs) { packs = []; reset([]); } else runSearch();
}

// Keep all library actions scoped to the account that supplied the sticker sets.
function stickerLibrary(start, returnToPicker) {
  const account = state.account, revision = state.accountRevision;
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class: 'sheet tall sticker-library', onclick: event => event.stopPropagation()});
  const title = h('h3');
  const current = () => currentSheetPanel === panel && panel.isConnected && !layer.hidden &&
    !state.locked && account === state.account && revision === state.accountRevision;
  let timer, page, version = 0, sets = [], offset = '', busy = false, editing = false, drag;
  const stack = [], selected = new Set(), read = new Set();
  let visiting = new AbortController();
  const fetchPage = params => api('sticker_library', {account, ...params}, visiting.signal);
  const back = () => { if (!busy && current()) stack.length ? visit(stack.pop(), true) : returnToPicker(); };
  const nav = h('button', {class: 'library-back', title: t('Volver'), onclick: back}, '‹');
  const edit = h('button', {class: 'library-edit', onclick: () => { editing = !editing; selected.clear(); draw(); }});
  const scroll = h('div', {class: 'library-scroll'});
  const search = h('input', {type: 'search', placeholder: t('Search stickers'), 'aria-label': t('Search stickers')});
  const settings = h('div', {class: 'library-settings'});
  const list = h('div', {class: 'library-list'});
  const actions = h('div', {class: 'library-actions'});
  const status = h('div', {class: 'small muted', role: 'status'});
  const more = button(t('More'), () => load(true));
  const help = h('button', {class: 'library-help', onclick: () => openUrl('https://t.me/stickers')},
    t('Create your own packs with @stickers'));
  const description = h('div', {class: 'muted small'}, t('Tap a pack to preview it.'));
  const labels = {main: 'Stickers and emojis', emoji: 'Emojis', featured: 'Featured stickers',
    archived: 'Archived stickers', archivedEmoji: 'Archived emojis'};
  const custom = () => page === 'emoji' || page === 'archivedEmoji';
  const installed = () => page === 'main' || page === 'emoji';
  const section = name => name === 'featured' ? 'featured' : name.startsWith('archived') ? 'archived' : 'installed';
  const link = pack => /^[a-zA-Z0-9_]+$/.test(pack.short_name || '') ?
    'https://t.me/' + (custom() ? 'addemoji/' : 'addstickers/') + pack.short_name : '';
  const row = (label, action, trailing) => h('button', {class: 'library-option', onclick: action},
    h('span', {}, label), trailing, h('span', {'aria-hidden': 'true'}, '›'));
  function setup() {
    const prefs = state.appearance?.presentation || {};
    const mine = version;
    const save = async (key, value) => {
      if (busy || !current()) return;
      block(true);
      try { await saveLook({presentation_changes: {[key]: value}}); }
      finally { block(false); }
      if (!current() || version !== mine) return;
      const control = settings.querySelector('[data-pref="' + key + '"]');
      const actual = state.appearance?.presentation?.[key] ?? prefs[key] ?? (key === 'large_emoji' || key === 'suggest_animated_emoji');
      if (key === 'sticker_suggestions') control.value = actual || 'all';
      else {
        control.setAttribute('aria-checked', String(!!actual));
        control.textContent = actual ? 'x' : ' ';
      }
    };
    const toggle = (key, label, initial = true) => {
      const on = prefs[key] ?? initial;
      const setting = switchSetting(t(label), on, () => save(key, control.getAttribute('aria-checked') !== 'true'));
      const control = setting.querySelector('button');
      control.dataset.pref = key;
      return setting;
    };
    const folder = name => {
      const count = h('span', {class: 'muted'});
      const destination = row(t(labels[name]), () => visit(name), count);
      fetchPage({section: section(name), custom: name === 'emoji' || name === 'archivedEmoji'})
        .then(data => {
          if (!current() || !count.isConnected || version !== mine) return;
          count.textContent = String(data.unread || data.count || 0);
          count.classList.toggle('library-badge', !!data.unread);
        }).catch(() => {});
      return destination;
    };
    settings.replaceChildren();
    if (page === 'main') {
      const reaction = h('span', {}, reactionEmoji(String(state.settings?.quick_reaction || '👍')));
      fetchPage({section: 'settings'}).then(data => {
        if (!current() || version !== mine || !reaction.isConnected || !data?.current) return;
        reaction.replaceChildren(reactionEmoji(String(data.current)));
      }).catch(() => {});
      const choices = h('select', {'data-pref': 'sticker_suggestions', 'aria-label': t('Suggest stickers by emoji'),
        onchange: () => save('sticker_suggestions', choices.value)},
        ...[['all', 'All'], ['installed', 'Installed packs'], ['none', 'None']].map(([value, name]) =>
          h('option', {value, selected: value === (prefs.sticker_suggestions || 'all')}, t(name))));
      settings.append(h('div', {class: 'library-group'}, folder('featured'), folder('emoji'),
        row(t('Quick reaction'), chooseDefaultReaction, reaction), folder('archived')),
        h('div', {class: 'library-group'}, h('label', {class: 'setting'}, h('span', {}, t('Suggest stickers by emoji')), choices),
          toggle('large_emoji', 'Large emojis'), toggle('dynamic_pack_order', 'Dynamic pack order', false)),
        h('div', {class: 'small muted'}, t('Recently used sticker packs appear above older ones.')),
        h('div', {class: 'picker-title'}, t('My sticker packs')));
    } else if (page === 'emoji') {
      settings.append(h('div', {class: 'library-group'}, folder('archivedEmoji')),
        h('div', {class: 'library-group'}, toggle('suggest_animated_emoji', 'Suggest animated emojis')),
        h('div', {class: 'small muted'}, t('When you type an emoji, you can replace it with an animated one.')));
    }
  }
  function visit(name, returning = false) {
    if (!current() || busy) return;
    if (page && !returning) stack.push(page);
    visiting.abort(); visiting = new AbortController();
    page = name; version++; clearTimeout(timer);
    title.textContent = t(labels[name]);
    edit.hidden = name === 'featured'; editing = name === 'main';
    search.hidden = name !== 'featured'; search.value = '';
    help.hidden = description.hidden = !installed();
    scroll.scrollTop = 0; selected.clear(); sets = [];
    load(false); setup();
  }
  function block(value) {
    busy = value; panel.setAttribute('aria-busy', String(value));
    scroll.inert = value; actions.inert = value; search.disabled = edit.disabled = nav.disabled = value;
  }
  async function load(append) {
    if (!current() || busy) return;
    const mine = ++version;
    if (!append) { offset = ''; sets = []; selected.clear(); draw(); }
    status.textContent = t('Cargando...'); more.hidden = true;
    try {
      const result = await fetchPage({section: section(page), custom: custom(),
        query: search.value.trim(), offset: append ? offset : ''});
      if (!current() || version !== mine) return;
      const seen = new Set(sets.map(pack => pack.id));
      for (const pack of result.packs) if (!seen.has(pack.id)) { sets.push(pack); seen.add(pack.id); }
      offset = result.next;
      more.hidden = offset == null;
      status.textContent = sets.length ? '' : t('No results.');
      draw();
      if (page === 'featured') {
        const ids = result.packs.filter(pack => pack.unread && !read.has(pack.id)).map(pack => pack.id);
        if (ids.length) {
          ids.forEach(id => read.add(id));
          api('sticker_manage', {account, custom: false, action: 'read', ids}).catch(() => ids.forEach(id => read.delete(id)));
        }
      }
    } catch (error) {
      if (current() && version === mine) status.replaceChildren(error.message, button(t('Reintentar'), () => load(append)));
    }
  }
  async function change(action, ids, patched = null) {
    if (!current() || busy || !ids.length) return;
    block(true);
    try {
      const result = await api('sticker_manage', {account, action, custom: custom(), ids});
      if (!current()) return;
      if (result?.archived) toast(t('Older packs were archived.'));
      if (patched) sets = patched;
      else if (page === 'featured') sets = sets.map(pack => ids.includes(pack.id) ? {...pack, installed: true} : pack);
      else sets = sets.filter(pack => !ids.includes(pack.id));
      selected.clear(); draw();
      if (!sets.length && offset != null) { block(false); load(false); }
    } catch (error) {
      if (current()) {
        toast(error.message, 'error');
        block(false); load(false);
      }
    } finally { block(false); }
  }
  function move(from, to) {
    if (!installed() || !editing || busy || !Number.isInteger(from) || from === to || to < 0 || to >= sets.length) return;
    const sorted = sets.slice(); sorted.splice(to, 0, ...sorted.splice(from, 1));
    change('reorder', sorted.map(pack => pack.id), sorted);
  }
  function controls() {
    const picked = sets.filter(pack => selected.has(pack.id));
    const links = picked.map(link).filter(Boolean);
    const share = button(t('Share'), async () => {
      if (!current() || !links.length) return;
      const text = links.join('\n');
      try { if (navigator.share) await navigator.share({text}); else await copy(text); }
      catch (error) { if (error.name !== 'AbortError') await copy(text); }
    });
    share.disabled = !links.length || links.length !== picked.length;
    const command = (label, action) => {
      const run = button(t(label), () => stickerConfirm(panel, t(label) + ' · ' + picked.length,
        () => change(action, picked.map(item => item.id))));
      run.disabled = !picked.length; return run;
    };
    actions.hidden = !editing;
    actions.replaceChildren(command('Delete', 'uninstall'), installed() ? command('Archive', 'archive') : command('Add', 'unarchive'), share);
  }
  async function preview(pack, container) {
    if (!current() || busy) return;
    if (container.hasChildNodes()) { container.hidden = !container.hidden; return; }
    container.textContent = t('Cargando...');
    try {
      const docs = await api('sticker_documents', {pack: pack.id}, visiting.signal);
      if (!current() || !container.isConnected) return;
      const grid = h('div', {class: 'sticker-grid' + (custom() ? ' emoji' : '')});
      for (const doc of docs) grid.append(h('div', {class: 'sticker-cell'}, customEmoji(doc.id, doc.emoji, false)));
      container.replaceChildren(grid);
    } catch (error) { container.replaceChildren(); if (current() && container.isConnected) toast(error.message, 'error'); }
  }
  function packRow(pack, index) {
    const content = h('div', {class: 'library-preview'});
    const info = h('button', {class: 'library-name', onclick: () => preview(pack, content)},
      page === 'featured' ? null : stickerCover(pack),
      h('span', {}, h('bdi', {}, pack.title), h('small', {}, pack.count + ' ' + t(custom() ? 'Emojis' : 'Stickers'))));
    const row = h('div', {class: 'library-row'}, info);
    if (editing) {
      const check = h('input', {type: 'checkbox', 'aria-label': pack.title, checked: selected.has(pack.id),
        onchange: () => { if (check.checked) selected.add(pack.id); else selected.delete(pack.id); controls(); }});
      row.prepend(check);
    }
    if (!installed() && !editing) {
      const add = button(t(pack.installed ? 'Sticker pack added' : 'Add'), () => change('install', [pack.id]), 'primary');
      add.disabled = !!pack.installed; row.append(add);
    }
    if (editing && installed()) {
      row.draggable = true;
      row.ondragstart = event => { drag = index; event.dataTransfer.effectAllowed = 'move'; event.dataTransfer.setData('text/plain', ''); };
      row.ondragover = event => { if (drag != null) event.preventDefault(); };
      row.ondrop = event => { event.preventDefault(); move(drag, index); drag = null; };
      row.ondragend = () => { drag = null; };
      row.append(...[-1, 1].map(delta => h('button', {class: 'pack-move', title: t(delta < 0 ? 'Move up' : 'Move down'),
        disabled: delta < 0 ? !index : index === sets.length - 1, onclick: () => move(index, index + delta)}, delta < 0 ? '↑' : '↓')));
    }
    const group = h('div', {class: 'library-pack'}, row);
    if (page === 'featured') {
      const previews = pack.previews?.slice(0, 5) || [];
      group.append(h('button', {class: 'library-samples', title: t('View pack'), onclick: () => preview(pack, content)},
        previews.length ? previews.map(doc => lazySrc(h('img', {alt: doc.emoji || '', decoding: 'async'}), stickerUrl(doc.id))) : stickerCover(pack)));
    }
    group.append(content); return group;
  }
  function draw() {
    edit.textContent = t(editing ? 'Done' : 'Editar');
    list.replaceChildren(...sets.map(packRow));
    controls();
  }
  search.oninput = () => { version++; clearTimeout(timer); timer = setTimeout(() => load(false), 300); };
  panel.append(h('div', {class: 'library-heading'}, nav, title, edit), search, scroll, actions);
  scroll.append(settings, list, status, more, help, description);
  layer.replaceChildren(panel); activateSheet(layer); layer.onclick = back;
  panel.onDismiss = () => { visiting.abort(); clearTimeout(timer); version++; };
  visit(start);
}

// The chosen image stays local until a sticker action is explicitly confirmed.
function createWebSticker(current, reload) {
  if (!current() || !state.open || state.open.chat?.kind === 'secret') return;
  const destination = sendDestination(), open = state.open, revision = state.accountRevision;
  const input = h('input', {type: 'file', accept: 'image/png,image/jpeg,image/webp,image/gif'});
  input.onchange = async () => {
    const file = input.files[0];
    if (!current() || !file) return;
    const canvas = h('canvas', {class: 'sticker-composition', width: 512, height: 512});
    const src = URL.createObjectURL(file);
    try {
      const img = new Image(); img.src = src; await img.decode();
      const ratio = 512 / Math.max(img.naturalWidth, img.naturalHeight);
      const width = img.naturalWidth * ratio, height = img.naturalHeight * ratio;
      canvas.getContext('2d').drawImage(img, (512 - width) / 2, (512 - height) / 2, width, height);
    } catch { if (current()) toast(t('Error'), 'error'); return; }
    finally { URL.revokeObjectURL(src); }
    if (!current()) return;
    const owner = () => currentSheetPanel === panel && state.open === open && state.account === destination.account &&
      state.accountRevision === revision && !state.locked && !state.editing;
    const layer = document.getElementById('sheet-layer');
    const emoji = h('input', {maxlength: 64, placeholder: t('Choose emoji for your sticker'), 'aria-label': t('Choose emoji for your sticker')});
    const title = h('input', {maxlength: 64, hidden: true, placeholder: t('Pack name'), 'aria-label': t('Pack name')});
    const packs = h('select', {'aria-label': t('Add to pack'), hidden: true});
    const modes = h('select', {'aria-label': t('Create sticker'), onchange: () => {
      title.hidden = modes.value !== 'create'; packs.hidden = modes.value !== 'add';
    }}, ...[['send', 'Send sticker'], ['favorite', 'Add to Favorites'], ['create', 'New pack']].map(([value, name]) =>
      h('option', {value}, t(name))));
    const submit = button(t('Confirm'), async () => {
      if (!owner() || submit.disabled) return;
      if (!emoji.value.trim()) { emoji.focus(); return; }
      const action = modes.value;
      if (action === 'create' && !title.value.trim()) { title.focus(); return; }
      submit.disabled = true;
      const result = await attempt(() => api('sticker_create', {...destination, action, png: canvas.toDataURL('image/png').split(',')[1],
        emoji: emoji.value.trim(), pack: packs.value || null, title: title.value.trim()}));
      submit.disabled = false;
      if (result?.ok && owner()) {
        if (action === 'send') { consumeReply(open, destination.reply_to); closeSheet(); }
        else { toast(t('Saved.')); reload(); }
      }
    }, 'primary');
    const back = () => { if (owner() && !submit.disabled) reload(); };
    const panel = h('div', {class: 'sheet form', onclick: event => event.stopPropagation()}, h('h3', {}, t('Create sticker')),
      canvas, emoji, modes, title, packs, h('div', {class: 'actions'}, button(t('Cancelar'), back), submit));
    layer.replaceChildren(panel); activateSheet(layer); layer.onclick = back;
    api('sticker_owned').then(owned => {
      if (!owner() || !owned?.length) return;
      modes.append(h('option', {value: 'add'}, t('Add to pack')));
      packs.append(...owned.map(pack => h('option', {value: pack.id}, pack.title)));
    }).catch(() => {});
  };
  input.click();
}

// A composer replacement, a different caret, or a switch of account invalidates pending matches.
let suggestionTimer, suggestionRequest;
function draftStickerSuggestions(field) {
  const box = field.closest('.composer'), open = state.open, revision = state.accountRevision, account = state.account;
  clearTimeout(suggestionTimer); suggestionRequest?.abort();
  box?.querySelector('.draft-stickers')?.remove();
  if (!box || !open || !account || field.readOnly || field.selectionStart !== field.selectionEnd || !field.selectionStart) return;
  const text = field.value, end = field.selectionStart;
  // Examine only the immediate suffix, never a long draft on every keystroke.
  const tail = text.slice(Math.max(0, end - 64), end);
  if (!/[\p{Extended_Pictographic}\p{Regional_Indicator}\p{Emoji_Modifier}\u20e3\ufe0f]$/u.test(tail)) return;
  const mark = graphemes ? graphemes.segment(tail).containing(tail.length - 1)?.segment : Array.from(tail).pop();
  if (!mark || !/[\p{Extended_Pictographic}\p{Regional_Indicator}\u20e3]/u.test(mark)) return;
  const start = end - mark.length, peer = composerPeer();
  if (state.customEmoji[peer]?.some(([, , at]) => at === start)) return;
  const prefs = state.appearance?.presentation || {};
  const animated = prefs.suggest_animated_emoji !== false;
  const stickers = text === mark && !state.editing && !state.attachments.length ? prefs.sticker_suggestions || 'all' : 'none';
  if (!animated && stickers === 'none') return;
  const request = suggestionRequest = new AbortController();
  const valid = () => !request.signal.aborted && field.isConnected && !state.locked && revision === state.accountRevision &&
    state.account === account && state.open === open && field.value === text && field.selectionStart === end && field.selectionEnd === end;
  suggestionTimer = setTimeout(async () => {
    if (!valid() || document.activeElement !== field) return;
    const strip = h('div', {class: 'draft-stickers', onmousedown: event => event.preventDefault()});
    const use = async (item, custom) => {
      if (!valid() || open.sending || field.readOnly) return;
      if (custom) {
        field.setSelectionRange(start, end);
        insertDraftEmoji(field, {...item, emoji: mark}); field.focus();
      } else if (!state.editing && !state.attachments.length) {
        const destination = sendDestination(open);
        strip.inert = true;
        const sent = await attempt(() => api('send_sticker', {...destination, id: item.id}));
        strip.inert = false;
        if (!sent || state.open !== open || state.accountRevision !== revision) return;
        consumeReply(open, destination.reply_to);
        if (!valid() || state.editing) return;
        field.value = ''; field.dispatchEvent(new Event('input'));
      }
    };
    await Promise.all([true, false].map(async custom => {
      if (custom ? !animated : stickers === 'none') return;
      try {
        const docs = await api('sticker_suggestions', {account, emoji: mark, custom, installed: !custom && stickers === 'installed'}, request.signal);
        if (!valid() || !docs?.length || document.activeElement !== field) return;
        if (!strip.isConnected) box.prepend(strip);
        const cells = docs.filter(item => item.id).map(item => {
          const own = h('button', {class: custom ? 'suggested-emoji' : 'suggested-sticker', title: t(custom ? 'Custom emoji' : 'Sticker'),
            onclick: () => use(item, custom)}, lazySrc(h('img', {alt: item.emoji || mark, decoding: 'async'}), stickerUrl(item.id)));
          return own;
        });
        if (custom) strip.prepend(...cells); else strip.append(...cells);
      } catch { /* Optional, so a failed suggestion never interrupts the draft. */ }
    }));
  }, 240);
}
document.addEventListener('input', event => {
  if (event.target.id !== 'field' || event.isComposing) return;
  // The field's input handler first updates custom emoji spans and the draft.
  queueMicrotask(() => { if (event.target.isConnected) draftStickerSuggestions(event.target); });
}, true);
document.addEventListener('focusout', event => {
  if (event.target.id !== 'field' && !event.target.closest?.('.draft-stickers')) return;
  if (event.target.id === 'field' && !event.relatedTarget?.closest('.draft-stickers')) {
    clearTimeout(suggestionTimer); suggestionRequest?.abort();
  }
  const strip = event.target.closest('.composer')?.querySelector('.draft-stickers');
  if (strip && !strip.contains(event.relatedTarget)) strip.remove();
});

// The pack of a sticker / custom emoji, with Save pack (desktop: show_pack).
function packView(doc, custom, loaded = null) {
  const open = state.open, revision = state.accountRevision;
  const layer = document.getElementById('sheet-layer');
  const status = h('div', {class: 'muted small'}, t('Cargando...'));
  const list = h('div', {class: 'pack-groups'});
  const current = () => list.isConnected && !layer.hidden && !state.locked && revision === state.accountRevision;
  layer.replaceChildren(h('div', {class: 'sheet tall', onclick: event => event.stopPropagation()},
    h('h3', {}, t('View pack')), status, list, button(t('Cerrar'), closeSheet)));
  activateSheet(layer); layer.onclick = closeSheet;
  const request = loaded || api('sticker_pack_of', {id: doc.id}).then(data => [data]);
  request.then(groups => {
    if (!current()) return;
    status.textContent = groups.length ? '' : t('Pack unavailable.');
    for (const data of groups) {
      const emoji = data.pack.emoji ?? custom;
      const use = item => {
        if (!open || state.open !== open || !current() || (state.editing && !emoji)) return;
        closeSheet();
        if (emoji) {
          const field = document.getElementById('field');
          if (field) { insertDraftEmoji(field, item); field.focus(); }
        } else {
          const destination = sendDestination(open);
          attempt(() => api('send_sticker', {...destination, id: item.id}), () => consumeReply(open, destination.reply_to));
        }
      };
      const save = button(t(data.installed ? 'Pack saved' : 'Save pack'), async () => {
        if (!current() || save.disabled) return;
        save.disabled = true;
        const result = await attempt(() => api('install_pack', {id: data.pack.id}));
        if (!current()) return;
        if (!result) { save.disabled = false; return; }
        save.textContent = t('Pack saved');
        if (result.archived) toast(t('Telegram archived older packs to make room for this pack.'));
      }, 'primary');
      save.disabled = data.installed;
      list.append(h('div', {class: 'pack-heading'}, h('strong', {}, data.pack.title), save),
        h('div', {class: 'sticker-grid' + (emoji ? ' emoji' : '')},
          data.documents.map(item => stickerGridCell(item, emoji, () => use(item)))));
    }
  }, error => { if (current()) status.textContent = error.message || t('Pack unavailable.'); });
}

function react(message, value, peer = state.open?.peer) {
  if (peer != null) return attempt(() => api('react', {peer, id: message.id, value}), queuedNote);
}

function startReply(message) {
  if (state.open?.sending) return;
  if (state.editing) cancelComposerContext();
  state.editing = null; state.reply = message; drawContext(); saveDraft();
  document.getElementById('field')?.focus();
}

// Long press does not select text; this sheet shows it selectable (desktop: copy / select).
function selectTextSheet(message,quote=false) {
  const area = h('textarea', { readonly: true, rows: 10, class: 'select-text' }); area.value = (message.visual ? message.caption : message.text) || '';
  if (quote) {
    const current=state.open;
    formSheet(t('Quote selection'),[area],t('Quote'),async()=>{
      if(current!==state.open || current.sending) return false;
      const start=area.selectionStart,end=area.selectionEnd;
      const part=end>start ? area.value.slice(start,end) : area.value;
      if(!part.trim() || part.length>1024) {toast(t('Shorten the quote.'),'error');return false;}
      closeSheet();
      composeTool('quote',{message_id:message.id,quote:part,quote_offset:end>start ? start : 0});
      return false;
    });
    area.focus();area.select();return;
  }
  formSheet(t('Select text'), [area], t('Copy text'), async () => {
    const start = area.selectionStart, end = area.selectionEnd;
    await copy(end > start ? area.value.slice(start, end) : area.value);
  });
  setTimeout(() => { area.focus(); area.setSelectionRange(0, 0); }, 50);
}

function messageMenu(message) {
  const isSecret = state.open && state.open.chat && state.open.chat.kind === 'secret';
  // A photo's or video's words are its caption.
  const words = (message.visual ? message.caption : message.text) || '';
  const items = [
    ['reply', t('Responder'), () => startReply(message)],
    ...(!message.protected && !state.open.chat.protected ? [['copy', t('Copy text'), () => copy(words)],
      ['select_text', t('Select text'), () => selectTextSheet(message)]] : []),
    ...(!isSecret && !message.service && words && !state.editing && !state.attachments.length &&
      (!state.open.thread || state.open.topic) && !message.protected && !state.open.chat.protected ?
        [['quote', t('Quote selection'),()=>selectTextSheet(message,true)]] : []),
  ];
  const open = state.open, chat = open.chat, revision = state.accountRevision;
  if (!isSecret && message.gif && !chat.protected && !message.protected)
    items.push(['gif', t('Saved GIFs'),()=>telegramTools('gif',open.peer,open.topic?.id,{message_id:message.id})]);
  if (!isSecret && message.effect_id)
    items.push(['effect', t('Replay effect'),()=>telegramTools('effects',open.peer,open.topic?.id,{message_id:message.id})]);
  if (chat.kind==='group' && message.sender_id>0 && chat.can_admin)
    items.push(['tags', t('Member tags'),()=>telegramTools('tags',open.peer,null,{user_id:message.sender_id})]);
  if (isSavedChat(chat) && !open.thread && !message.service && message.id > 0) {
    items.unshift(['saved_tags', t('Edit tags'), ()=>savedTagEditor(message,open.peer,
      ()=>state.accountRevision === revision && state.open === open && !state.locked && state.view === 'chat')]);
  }
  if (message.out && !message.service && !isSavedChat(chat) && !open.isSelf && message.date &&
      Date.now()/1000 - message.date <= 7*86400 && (chat.kind === 'group' || (chat.kind === 'user' && message.read))) {
    const current = () => state.open === open && state.accountRevision === revision && !state.locked;
    items.push(['read_time', t('Read time'), async () => {
      if (!current()) return;
      const data = await attempt(() => api('message_read_details', {account:state.account,
        peer:open.peer, id:message.id, group:chat.kind === 'group'}));
      if (!current() || !data) return;
      const first = data.readers?.[0]?.date;
      if (first) toast(t('Read at') + ' ' + new Date(first*1000).toLocaleString(state.language || undefined) + ' (' + data.readers.length + ')');
      else if (data.today) toast(t('Read today at') + ' ' + data.today);
      else if (data.read) toast(t('Read at') + ' ' + data.read);
      else toast(t('Not read yet.'));
    }]);
  }
  const ids = message.kind === 'sticker' && message.sticker_id ? [message.sticker_id] :
    Array.from(new Set((message.custom_emojis || []).map(([id]) => id)));
  const packs = ids.length ? api('message_packs', {ids}).catch(() => []) : null;
  if (packs) items.push(['pack', t('View pack'), () => packView({id: ids[0]}, message.kind !== 'sticker', packs), 'message-packs']);
  if (!isSecret && !message.service && (message.visual ? message.caption : message.text) && message.kind !== 'poll') items.push(
    ['translate', t('Translation'), () => translateMessage(message)], ['summarize', t('Summarize with Telegram AI'), () => summarizeMessage(message)]);
  if (!isSecret && (message.voice || message.round)) items.push(['transcribe', t('Transcribe audio'), () => transcribeMessage(message)]);
  if (!message.protected && !chat.protected && message.kind && !message.service && message.kind !== 'poll') items.push(
    ['open', t('Open'), () => openFile(message)], ['save', t('Save'), () => openFile(message, state.open.peer, 'save')],
    ['share', t('Share'), () => openFile(message, state.open.peer, 'share')]);
  if (!isSecret && message.edit_text != null && (!message.edit_until || message.edit_until > Date.now() / 1000))
    items.push(['edit', t('Editar'), () => beginMessageEdit(message)]);
  if (!isSecret && !message.protected && !state.open.chat.protected && message.kind === 'audio' && message.id>0) {
    items.push(['tone', ...soundAction(message,open.peer)]);
  }
  if (!isSecret && !message.protected && !state.open.chat.protected && message.kind === 'audio' && !message.voice) {
    items.push(['profile_music', t('Add to profile'), addSongFromChat(message, state.open.peer)]);
  }
  const links = words.match(WEB_LINK) || [];
  if (links.length) {
    const url = /^https?:/i.test(links[0]) ? links[0] : 'https://' + links[0];
    items.push(['open_link', t('Open link'), () => openUrl(url)], ['copy_link', t('Copy link'), () => copy(url)]);
  }
  const thread = state.open.thread;
  if (thread) {
    const source = String(thread.source);
    const location = thread.channel.username || (source.startsWith('-100') ? 'c/' + source.slice(4) : '');
    if (location) {
      const url = 'https://t.me/' + location + '/' + thread.post + (message.id === thread.root ? '' : '?comment=' + message.id);
      items.push(['copy_comment', t('Copy link') + ' · ' + t('Comments'), () => copy(url)]);
    }
  }
  if (!isSecret && !message.protected && !chat.protected) items.push(['forward', t('Reenviar'), () => chooseForwardTarget({peer: state.open.peer, id: message.id})],
    ['save_messages', t('Save to Saved Messages'), () => attempt(() => api('save_to_saved', { peer: state.open.peer, id: message.id }), (result) => {
      if (result && result.queued) queuedNote(result); else toast(t('Saved.'));
    })]);
  if (!isSecret) items.push(['pin', t('Fijar'), () => attempt(() => api('pin_message', { peer: state.open.peer, id: message.id }), queuedNote)]);
  if (!isSecret && !message.out && !message.service)
    items.push(['report', t('Denunciar mensaje'), () => reportMessage(state.account, state.open.peer, message.id)]);
  items.push(['select', t('Select'), () => toggleSelected(message)]);
  if (!isSecret) items.push(['react', t('Reactions'), () => reactionPicker(message)]);
  items.push(...deletionItems(state.open, state.open.chat, [message]));
  // The menu can outlive a deletion, an edit, protection or an account change.
  const protectedAtOpen = !!chat.protected;
  const valid = () => !state.locked && state.open === open && state.accountRevision === revision &&
    !!open.chat.protected === protectedAtOpen && open.messages.find(row => row.id === message.id) === message;
  const guarded = items.map(row => row && typeof row[2] === 'function'
    ? [row[0], row[1], (...args) => valid() && row[2](...args), ...row.slice(3)] : row);
  actionSheet('message', t('Mensaje'), guarded, isSecret ? [] : QUICK.map((emoji) => [emoji, () => valid() && react(message, emoji)]));
  if (packs) {
    const item = document.querySelector('#sheet-layer .message-packs');
    if (item) packs.then(groups => {
      if (!item.isConnected) return;
      if (!groups.length) { item.remove(); return; }
      item.textContent = groups.length === 1 ? t('View pack') + ' · ' + groups[0].pack.title :
        t('View {count} packs').replace('{count}', String(groups.length));
    });
  }
  showMessageDates(message, state.open.peer, state.open.chat.kind, state.open.chat.self || state.open.isSelf);
}

async function reportMessage(account, peer, id, option = '', comment = '') {
  if (account !== state.account || state.locked) return;
  const result = await attempt(() => api('report_message', {account, peer, id, option, comment}));
  if (!result || state.account !== account || state.locked) return;
  if (result.reported) { closeSheet(); toast(t('Denuncia enviada a Telegram.')); }
  else if (result.options) {
    sheet(result.title || t('Denunciar mensaje'), result.options.map(item =>
      [item.text, () => reportMessage(account, peer, id, item.option)]));
  } else if (result.comment) {
    const field = h('textarea', {maxlength: 1024, placeholder: t('Comentario'), 'aria-label': t('Comentario')});
    formSheet(t('Denunciar mensaje'), [field], t('Enviar'), async () => {
      if (!field.value.trim() && !result.optional) { field.focus(); return false; }
      await reportMessage(account, peer, id, result.option, field.value.trim());
      return false;
    });
  }
}

async function reactionPicker(message) {
  const revision = state.accountRevision, open = state.open;
  const current = () => revision === state.accountRevision && open === state.open && !state.locked;
  const reactHere = value => current() && react(message, value, open.peer);
  const data = await attempt(() => api('reactions', { peer: open.peer, id: message.id }));
  if (!data || !current()) return;
  sheet(t('Reactions'), [], data.standard.map((emoji) => [emoji, () => reactHere(emoji)]));
  // Custom emoji reactions (Telegram Premium): recent ones, and any custom emoji.
  const panel = document.querySelector('#sheet-layer .sheet');
  if (!panel) return;
  const row = h('div', { class: 'quick custom-reactions' }, (data.custom || []).map((id) =>
    h('button', { onclick: () => { closeSheet(); reactHere(id); } }, customEmoji(id, '◆', false))),
    h('button', { title: t('Custom emoji'), onclick: () => stickerPicker(true, (doc) => reactHere(doc.id)) }, '+'));
  panel.insertBefore(row, panel.querySelector(':scope > .menu-featured, :scope > .item'));
}

function deletionItems(view, chat, messages, clearSelection = null) {
  if (!messages.length) return [];
  const account = state.account, revision = state.accountRevision;
  const peer = view.peer, ids = messages.map(message => message.id);
  // Opening a message link may precede the chat descriptor. A positive marked peer is a user.
  const kind = chat.kind || (Number.isSafeInteger(peer) && peer > 0 ? 'user' : null);
  const floating = state.windows.includes(view);
  const current = () => !state.locked && account === state.account && revision === state.accountRevision &&
    (floating ? state.windows.includes(view) && view.account === account : state.open === view);
  const selected = !!clearSelection;
  const choice = (everyone, label) => [everyone ? 'delete_everyone' : 'delete', t(label), () => {
    if (!current()) return;
    let used = false;
    const question = t(everyone ? 'Delete this message for everyone?' : 'Delete this message for you?');
    confirmThen(question + (selected ? ' (' + ids.length + ')' : ''), () => {
      if (used || !current()) return;
      used = true;
      return attempt(() => selected ? api('delete_many', {account, peer, ids, everyone}) :
        api('delete', {account, peer, id: ids[0], everyone}), result => {
        if (current()) { queuedNote(result); clearSelection?.(); }
      });
    });
  }, 'danger'];
  const options = [];
  if (chat.delete_local !== false && kind !== 'channel')
    options.push(choice(false, 'Delete for me'));
  const allOwn = messages.every(message => message.out);
  if (kind === 'secret' || kind === 'user' || kind === 'bot' ||
      (['group', 'channel'].includes(kind) && (allOwn || chat.delete_received)))
    options.push(choice(true, selected ? 'Delete for everyone' : 'Eliminar para todos'));
  return options;
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const area = h('textarea', {}, text); document.body.append(area); area.select();
    document.execCommand('copy'); area.remove();
  }
  toast(t('Copiado.'));
}

function chooseForwardTarget(payload) {
  state.forwarding = {account: state.account, ...payload};
  go('forward', {search: ''});
}

async function forwardTo(chat, topic_id = null) {
  const request = state.forwarding;
  if (state.view !== 'forward' || !request || request.account !== state.account || state.locked) return;
  if (chat.forum && topic_id === null) {
    return chooseForumTarget(chat, topic => {
      if (state.forwarding === request && state.account === request.account) forwardTo(chat, topic.id);
    });
  }
  state.forwarding = null;
  back();
  if (request.people) {
    return attempt(() => api('share_contacts', {...request, target: chat.id, topic_id}), () => toast(t('Contact shared.')));
  }
  if (request.story) {
    return attempt(() => api('story_share', {account: request.account, ...request.story, target: chat.id}), () => toast(t('Story shared.')));
  }
  return attempt(() => api(request.ids ? 'forward_many' : 'forward', {...request, destination: chat.id, topic_id}), (result) => {
    if (result && result.queued) queuedNote(result); else toast(t('Enviado.'));
  });
}

// sheets ---------------------------------------------------------------------------
let sheetReturnFocus = null, currentSheetPanel = null, sheetGeneration = 0;
function activateSheet(layer) {
  ++sheetGeneration;
  if (window.tgNativeDialogs?.sync()) {
    // A rich sheet can arrive asynchronously while the system owns the tap.
    layer.replaceChildren();
    return;
  }
  const previous = currentSheetPanel;
  const replacing = !!previous || layer.classList.contains('closing-sheet');
  layer.classList.remove('closing-sheet');
  layer.inert = false;
  if (previous && previous !== layer.firstElementChild) previous.onDismiss?.();
  currentSheetPanel = layer.firstElementChild;
  if (state.locked || unavailableWindow()) {
    layer.replaceChildren();
    closeSheet(true);
    return;
  }
  if (layer.hidden) sheetReturnFocus = document.activeElement;
  const panel = layer.firstElementChild;
  const title = panel.querySelector('h3');
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');
  if (title) {
    title.id = 'sheet-title';
    panel.setAttribute('aria-labelledby', title.id);
  }
  panel.tabIndex = -1;
  layer.hidden = false;
  panel.focus({ preventScroll: true });
  if (!previous || previous.querySelector('h3')?.textContent !== title?.textContent) animateSurface(panel, replacing ? 'forward' : 'sheet');
  document.getElementById('app').inert = true;
  const shown = document.querySelector('.media-viewer[open]');
  if (shown) shown.inert = true;
  layer.onkeydown = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      layer.click();
      return;
    }
    if (event.key !== 'Tab') return;
    const items = [...panel.querySelectorAll('button, a[href], input, textarea, select, [tabindex]')]
      .filter((item) => item.tabIndex >= 0 && !item.matches(':disabled') && item.getClientRects().length);
    const current = items.indexOf(document.activeElement);
    if (current === -1 || (event.shiftKey ? current === 0 : current === items.length - 1)) {
      event.preventDefault();
      (items[event.shiftKey ? items.length - 1 : 0] || panel).focus();
    }
  };
}

function actionLabels(kind) {
  switch (kind) {
    case 'chat': return [
      ['preview',t('Preview')],
      ['select',t('Select')],
      ['read',t('Marcar como leido')],
      ['pin',t('Fijar')],
      ['mute',t('Silenciar')],
      ['notifications',t('Notifications')],
      ['archive',t('Archivar')],
      ['folder',t('Add to folder')],
      ['move_up',t('Move pin up')],
      ['move_down',t('Move pin down')],
      ['call',t('Call')],
      ['video',t('Video call')],
      ['conference',t('Conference call')],
      ['group_call',t('Group call')],
      ['start_secret',t('Iniciar chat secreto')],
      ['secret_key',t('Clave de cifrado y autodestrucción')],
      ['export',t('Exportar chat')],
      ['profile',t('Profile')],
      ['search',t('Buscar en el chat')],
      ['tv',t('Mostrar en Apple TV')],
      ['tv_disconnect',t('Desconectar Apple TV')],
      ['media',t('Shared media')],
      ['forum_view',t('Forum view')],
      ['tools',t('Telegram tools')],
      ['calendar',t('Media calendar')],
      ['admin',t('Requests and recent actions')],
      ['stats',t('Statistics')],
      ['shortcuts',t('Quick replies')],
      ['pinned',t('Pinned messages')],
      ['scheduled',t('Scheduled messages')],
      ['wallpaper',t('Chat background')],
      ['new_window',t('Open chat in new window')],
      ['clear',t('Clear history')],
      ['close_secret',t('Cerrar chat secreto')],
      ['leave',t('Leave')],
      ['delete',t('Delete chat')],
    ];
    case 'chats': return [
      ['folders',t('Edit folders')],
      ['downloads',t('Descargas')],
      ['contacts',t('Contactos')],
      ['news',t('Noticias')],
      ['stories',t('Stories')],
      ['calls',t('Calls')],
      ['saved',t('Saved Messages')],
      ['new_chat',t('Nuevo chat')],
      ['new_group',t('Nuevo grupo')],
      ['new_channel',t('New channel')],
      ['archive',t('Archivados')],
      ['show_archive',t('Show archived chats')],
      ['designs',t('Diseños')],
      ['settings',t('Ajustes')],
      ['accounts',t('Cuentas')],
      ['add_account',t('Añadir cuenta')],
      ['reconnect',t('Reconnect')],
      ['restart',t('Restart the app')],
      ['quit',t('Quit Tg-As')],
    ];
    case 'conversation': return [
      ['as_messages',t('View as Messages')],
      ['as_chats',t('View as Chats')],
      ['search_tags',t('Search Saved Messages')],
      ['call',t('Call')],
      ['video',t('Video call')],
      ['conference',t('Conference call')],
      ['group_call',t('Group call')],
      ['start_secret',t('Iniciar chat secreto')],
      ['secret_key',t('Clave de cifrado y autodestrucción')],
      ['export',t('Exportar chat')],
      ['profile',t('Profile')],
      ['search',t('Buscar en el chat')],
      ['tv',t('Mostrar en Apple TV')],
      ['tv_disconnect',t('Desconectar Apple TV')],
      ['media',t('Shared media')],
      ['forum_view',t('Forum view')],
      ['tools',t('Telegram tools')],
      ['calendar',t('Media calendar')],
      ['admin',t('Requests and recent actions')],
      ['stats',t('Statistics')],
      ['shortcuts',t('Quick replies')],
      ['pin',t('Pinned messages')],
      ['scheduled',t('Scheduled messages')],
      ['wallpaper',t('Chat background')],
      ['translate',t('Automatic translation (Premium)')],
      ['new_window',t('Open chat in new window')],
      ['discussion',t('Debate vinculado')],
      ['topics',t('Todos los temas')],
      ['display_name',t('Nombre visible de la app')],
      ['share',t('Share contact')],
      ['mute',t('Silenciar')],
      ['notifications',t('Notifications')],
      ['pin_chat',t('Fijar')],
      ['archive',t('Archivar')],
      ['folder',t('Add to folder')],
      ['clear',t('Clear history')],
      ['close_secret',t('Cerrar chat secreto')],
      ['leave',t('Leave')],
      ['delete',t('Delete chat')],
    ];
    case 'chat_selection': return [
      ['select_all',t('Select all')],
      ['archive',t('Archivar')],
      ['unarchive',t('Desarchivar')],
      ['mute',t('Silenciar')],
      ['unmute',t('Activar sonido')],
      ['read',t('Marcar como leido')],
      ['unread',t('Marcar como no leido')],
      ['pin',t('Fijar')],
      ['unpin',t('Desfijar')],
      ['folder',t('Add to folder')],
      ['delete',t('Delete chat')],
    ];
    case 'message_selection': return [
      ['select_all',t('Select all')],
      ['copy',t('Copy text')],
      ['forward',t('Forward message')],
      ['save_messages',t('Save to Saved Messages')],
      ['delete',t('Delete for me')],
      ['delete_everyone',t('Delete for everyone')],
    ];
    case 'contact_selection': return [
      ['select_all',t('Select all')],
      ['share',t('Share contact')],
      ['new_group',t('Nuevo grupo con seleccionados')],
      ['profile',t('Contact card')],
    ];
    case 'message': return [
      ['saved_tags',t('Edit tags')],
      ['reply',t('Responder')],
      ['copy',t('Copy text')],
      ['select_text',t('Select text')],
      ['quote',t('Quote selection')],
      ['gif',t('Saved GIFs')],
      ['effect',t('Replay effect')],
      ['tags',t('Member tags')],
      ['read_time',t('Read time')],
      ['pack',t('View pack')],
      ['translate',t('Translation')],
      ['summarize',t('Summarize with Telegram AI')],
      ['transcribe',t('Transcribe audio')],
      ['open',t('Open')],
      ['save',t('Save')],
      ['share',t('Share')],
      ['edit',t('Editar')],
      ['tone',t('Save for notifications')],
      ['profile_music',t('Add to profile')],
      ['open_link',t('Open link')],
      ['copy_link',t('Copy link')],
      ['copy_comment',t('Copy link') + ' · ' + t('Comments')],
      ['forward',t('Reenviar')],
      ['save_messages',t('Save to Saved Messages')],
      ['pin',t('Fijar')],
      ['report',t('Denunciar mensaje')],
      ['select',t('Select')],
      ['react',t('Reactions')],
      ['delete',t('Delete for me')],
      ['delete_everyone',t('Delete for everyone')],
    ];
    case 'news': return [
      ['more',t('More like this')],
      ['less',t('Less like this')],
      ['share',t('Share')],
    ];
    default: return [];
  }
}
// Only operate on the actions offered by the current chat, account and message.
// Saved identifiers never provide a callback or bypass a permission check.
function menuLayout(kind, items, p = state.appearance?.presentation || {}) {
  const tokens = (p['menu_' + kind] || '').split(',').filter(Boolean);
  const position = new Map(), hidden = new Set();
  for (const token of tokens) {
    const id = token.replace(/^-/, '');
    if (position.has(id)) continue;
    position.set(id, position.size);
    if (token.startsWith('-') && id !== 'settings') hidden.add(id);
  }
  const rank = id => position.get(id) ?? position.size;
  const rows = items.filter(Boolean).sort(([a],[b]) => rank(a) - rank(b));
  const top = p['menu_top_' + kind] || '';
  const defaults = kind === 'news' ? ['more','less'] : [];
  const known = defaults.length || kind === 'message' ? new Set(actionLabels(kind).map(([id]) => id)) : new Set();
  const savedPins = top.replace(/^!/, '').split(',').filter(Boolean);
  const pins = top ? savedPins.filter(id => known.has(id) && !hidden.has(id)).slice(0,4) : defaults.filter(id => !hidden.has(id));
  return {rows, hidden, pins, savedPins, enabled: top ? !top.startsWith('!') : !!defaults.length, tokens};
}
function orderedActions(kind, items) {
  const {rows, hidden, pins, enabled} = menuLayout(kind, items);
  const shown = rows.filter(([id]) => !hidden.has(id));
  const featured = enabled ? pins.map(key => shown.find(([id]) => id === key)).filter(Boolean) : [];
  return [featured, shown.filter(row => !featured.includes(row))];
}
function actionSheet(kind, title, items, quick = null) {
  const [top, regular] = orderedActions(kind, items);
  const actions = rows => rows.map(([, ...action]) => action);
  sheet(title, actions(regular), quick, true, actions(top));
}
function actionMenuSettings() {
  const titles = {chat:'Chats', message:'Mensaje', chats:'Chat list header', conversation:'Chat header',
    chat_selection:'Selected chats', message_selection:'Selected messages', contact_selection:'Selected contacts', news:'Noticias'};
  return h('div', {class:'section'}, h('h4', {}, t('Action menus')),
    Object.entries(titles).map(([kind,key]) => h('button', {class:'btn', 'data-edit-menu':kind,
      onclick:() => editActionMenu(kind,t(key))}, t(key))));
}
function editActionMenu(kind, title) {
  const features = kind === 'message' || kind === 'news';
  const lines = actionLabels(kind);
  const available = lines.filter(([id]) => {
    if (id === 'designs') return WINDOW_CHAT === null && !state.designVisit && state.designChoices?.length > 1;
    if (id === 'quit') return PLATFORM === 'Android';
    if (id === 'tv' || id === 'tv_disconnect') return PLATFORM === 'iOS';
    return true;
  });
  const labels = new Map(available);
  const original = menuLayout(kind, available);
  let draft = original, touched = false, featuredChanged = false;
  const list = h('div', {class:'edit-actions'}), featured = h('div', {class:'edit-featured'});
  function move(rows, from, to) {
    if (to < 0 || from === to || to >= rows.length) return;
    rows.splice(to, 0, rows.splice(from,1)[0]);
    if (rows === draft.pins) featuredChanged = true;
    else touched = true;
  }
  function handle(rows, index) {
    const grip = h('span', {class:'menu-grip', 'aria-hidden':'true'}, '☰');
    let active;
    const finish = event => {
      if (event.pointerId !== active) return;
      active = null;
      draw();
    };
    grip.onpointerdown = event => {
      if (!event.isPrimary || event.button !== 0) return;
      event.preventDefault();
      active = event.pointerId;
      grip.setPointerCapture(active);
      grip.parentElement.classList.add('moving');
    };
    grip.onpointermove = event => {
      if (event.pointerId !== active) return;
      const row = grip.parentElement, parent = row.parentElement;
      const panel = parent.closest('.sheet'), box = panel.getBoundingClientRect();
      if (event.clientY < box.top + 44) panel.scrollTop -= 12;
      if (event.clientY > box.bottom - 44) panel.scrollTop += 12;
      const nodes = [...parent.children].sort((a,b) => +a.style.order - +b.style.order);
      const target = nodes.reduce((n, other) => {
        if (row === other) return n;
        const bounds = other.getBoundingClientRect();
        return n + (event.clientY > bounds.top + bounds.height / 2 ? 1 : 0);
      }, 0);
      if (target === index) return;
      move(rows,index,target);
      nodes.splice(target,0,nodes.splice(index,1)[0]);
      // Keep pointer capture on touch screens by leaving the handle attached.
      nodes.forEach((element,i) => { element.style.order = i; });
      index = target;
    };
    grip.onlostpointercapture = grip.onpointerup = grip.onpointercancel = finish;
    return grip;
  }
  function row(rows, i, id, pinned) {
    const shown = !draft.hidden.has(id), label = labels.get(id) || id;
    const picked = draft.pins.includes(id);
    const change = () => {
      if (shown) draft.hidden.add(id); else draft.hidden.delete(id);
      if (shown && picked) { draft.pins.splice(draft.pins.indexOf(id),1); featuredChanged = true; }
      touched = true; draw();
    };
    const pin = () => {
      if (picked) draft.pins.splice(draft.pins.indexOf(id),1);
      else if (shown && draft.pins.length < 4) draft.pins.push(id);
      featuredChanged = true; draw();
    };
    const arrow = by => {
      move(rows,i,i+by); draw();
      (pinned ? featured : list).children[i+by]?.querySelector('button')?.focus();
    };
    return h('div', {class:'edit-action', 'data-action':id},
      handle(rows,i),
      pinned ? h('span',{class:'action-name'},label) : h('button', {class:'action-name', 'aria-pressed':String(shown),
        disabled:id === 'settings',onclick:change}, (shown ? '✓ ' : '○ ') + label),
      features && draft.enabled ?
        symbolButton(picked?'★':'☆',t(picked?'Remove highlight':'Highlight action')+' · '+label,pin,
          !shown || (!picked && draft.pins.length >= 4)) : null,
      symbolButton('↑',t('Subir')+' · '+label,()=>arrow(-1),i===0),
      symbolButton('↓',t('Bajar')+' · '+label,()=>arrow(1),i===rows.length-1));
  }
  const toggle = h('button',{class:'btn',onclick:()=>{
    draft.enabled = !draft.enabled; featuredChanged = true;
    if (draft.enabled && !draft.pins.length) {
      draft.pins = (kind === 'message' ? ['reply','copy','forward'] : ['more','less']).filter(id=>!draft.hidden.has(id));
    }
    draw();
  }});
  function draw() {
    toggle.setAttribute('aria-pressed',String(draft.enabled));
    toggle.textContent = (draft.enabled ? '✓ ' : '○ ') + t('Featured actions') + (draft.enabled ? ' · '+draft.pins.length+'/4' : '');
    featured.replaceChildren(...(draft.enabled ? draft.pins.map((id,i)=>row(draft.pins,i,id,true)) : []));
    list.replaceChildren(...draft.rows.map(([id],i)=>row(draft.rows,i,id,false)));
  }
  const restore = button(t('Restablecer'), () => {
    draft = menuLayout(kind, available, {}); touched = featuredChanged = false; reset = true; draw();
  });
  let reset = false;
  const account = state.account, revision = state.accountRevision;
  draw();
  formSheet(title,[h('p',{class:'muted small'},t('Tap to show or hide an action. Drag to reorder.')),
    restore, features ? toggle : null, features ? featured : null, list],t('Guardar'), async () => {
    if (account !== state.account || revision !== state.accountRevision || state.locked) return;
    const patch = {};
    if (touched || reset) {
      const arranged = draft.rows.map(([id]) => (draft.hidden.has(id)?'-':'') + id);
      // Keep the relative positions of actions available only in another design.
      const saved = original.tokens.map(token => labels.has(token.replace(/^-/,'')) ? arranged.shift() : token);
      patch['menu_'+kind] = touched ? saved.concat(arranged).join(',') :
        original.tokens.filter(token => !labels.has(token.replace(/^-/,''))).join(',');
    }
    if (features && (featuredChanged || reset)) {
      const current = featuredChanged ? draft.pins.slice() : [];
      const pins = original.savedPins.map(id => labels.has(id) ? current.shift() : id).filter(Boolean).concat(current);
      const disabled = featuredChanged && (!draft.enabled || !pins.length);
      patch['menu_top_'+kind] = (disabled ? '!' : '') + pins.join(',');
    }
    if (Object.keys(patch).length) return Boolean(await saveLook({presentation_changes:patch}));
  });
}

function sheet(title, items, quick = null, native = true, featured = []) {
  if (window.tgNativeDialogs?.sync()) return;
  if (native && !featured.length && window.tgNativeDialogs?.menu(title, items, quick, () => sheet(title, items, quick, false))) {
    ++sheetGeneration;
    return;
  }
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', { class: 'sheet', onclick: (event) => event.stopPropagation() }, h('h3', {}, title));
  if (quick) panel.append(h('div', { class: 'quick' }, quick.map(([label, action]) =>
    h('button', { onclick: () => { closeSheet(); action(); } }, label))));
  const item = ([label, action, kind]) => h('button', { class: 'item' + (kind ? ' ' + kind : ''),
    onclick: () => { closeSheet(); action(); } }, label);
  if (featured.length) panel.append(h('div',{class:'menu-featured'},featured.map(item)));
  for (const row of items) panel.append(item(row));
  panel.append(h('button', { class: 'item', onclick: closeSheet }, t('Cancelar')));
  layer.replaceChildren(panel);
  activateSheet(layer);
  layer.onclick = closeSheet;
}
function closeSheet(immediate = false) {
  window.tgNativeDialogs?.cancel();
  const layer = document.getElementById('sheet-layer');
  if (layer.hidden) {
    if (immediate === true && layer.classList.contains('closing-sheet')) {
      layer.classList.remove('closing-sheet');
      layer.replaceChildren();
    }
    return;
  }
  const dismissed = currentSheetPanel;
  currentSheetPanel = null;
  layer.hidden = true;
  layer.inert = true;
  dismissed?.onDismiss?.();
  const shown = document.querySelector('.media-viewer[open]');
  if (shown) shown.inert = false;
  document.getElementById('app').inert = !!shown;
  if (sheetReturnFocus?.isConnected) sheetReturnFocus.focus({ preventScroll: true });
  sheetReturnFocus = null;
  if (immediate === true || !dismissed) { layer.replaceChildren(); return; }
  layer.classList.add('closing-sheet');
  animateSurface(dismissed, 'sheet', true, () => {
    if (layer.hidden && layer.firstElementChild === dismissed) {
      layer.classList.remove('closing-sheet');
      layer.replaceChildren();
    }
  });
}

// contacts ---------------------------------------------------------------------------
async function loadContacts() {
  const revision = state.accountRevision;
  const contacts = await attempt(() => api('contacts'));
  if (contacts && revision === state.accountRevision && !state.locked) {
    state.contacts = contacts;
    drawContacts();
  }
}

function contactsView() {
  loadBirthdays();
  const bar = h('div', { class: 'bar' }, backButton(), h('div', { class: 'title' }, t('Contactos')), statusNode(),
    symbolButton('+', t('Actions'), () => sheet(t('Contactos'), [
      [t('Add contact'), () => contactForm(null)],
      ...(canScanQR() ? [[t('Add with QR code'), scanContactQR]] : []),
      [t('Add by username'), addByUsername],
      [t('Nuevo grupo'), () => newGroup([])],
    ])));
  const search = h('div', { class: 'search' }, h('input', { type: 'search', placeholder: t('Search contacts'), value: state.search,
    oninput: (event) => { state.search = event.target.value; drawContacts(); } }));
  const selection = h('div', { class: 'selection-bar', id: 'contact-selection-bar', hidden: true });
  const list = h('div', { class: 'scroll', id: 'contactlist' });
  if (state.contacts === null) loadContacts();
  setTimeout(drawContacts, 0);
  return [bar, selection, search, list];
}

// Desktop contact list: search by name, @username or phone; select several to
// share them, start a group with them or open their cards.
function drawContacts() {
  const list = document.getElementById('contactlist');
  if (!list) return;
  drawContactSelection();
  if (state.contacts === null) { list.replaceChildren(h('div', { class: 'empty' }, t('Cargando...'))); return; }
  const query = state.search.trim().toLowerCase().replace(/^@/, '');
  const digits = query.replace(/[^\d]/g, '');
  const contacts = state.contacts.filter((item) => !query || item.name.toLowerCase().includes(query) || item.username.toLowerCase().includes(query)
    || (digits.length >= 3 && String(item.phone || '').includes(digits)));
  state.visibleContacts = contacts.map((item) => item.id);
  const chosen = state.contactSelection;
  const menu = (item) => sheet(item.name, [
    [t('Open chat'), () => openChat(item.id, true, { id: item.id, name: item.name, kind: 'user' })],
    [t('Contact card'), () => openProfile({ id: item.id, name: item.name })],
    [t('Select'), () => toggleContactSelected(item.id)],
    [t('Share contact'), () => shareContacts([item.id])],
    [t('Edit contact'), () => contactForm({ id: item.id, first: item.first, last: item.last, phone: item.phone })],
    [t('Delete contact'), () => deleteContact({ id: item.id, name: item.name }), 'danger'],
  ]);
  list.replaceChildren(...(!query && !chosen ? birthdayRows() : []), ...(contacts.length ? contacts.map((item) => {
    const hold = holdContextMenu(() => menu(item), 550), on = chosen && chosen.has(item.id);
    return peerControl({ class: 'row peer-control' + (on ? ' selected' : ''),
    ...hold.events,
    onclick: () => { if (hold.fired) return; if (chosen) toggleContactSelected(item.id); else openChat(item.id, true, { id: item.id, name: item.name, kind: 'user' }); },
    },
    chosen ? h('span', { class: 'mark' }, on ? '☑' : '☐') : null,
    feature('contact_list_details') ? avatar(item.id, item.name) : null,
    h('div', { class: 'body' }, h('div', { class: 'top' }, nameWithStatus(item.name, item.emoji_status, true, chosen ? !!on : null)),
      h('div', { class: 'bottom' }, h('span', { class: 'preview' }, (item.username ? '@' + item.username : '') + (feature('contact_list_details') && item.status ? (item.username ? ' · ' : '') + item.status : ''))))); })
    : [h('div', { class: 'empty' }, t('Sin resultados.'))]));
}

function toggleContactSelected(id) {
  if (!state.contactSelection) state.contactSelection = new Set();
  if (state.contactSelection.has(id)) state.contactSelection.delete(id); else state.contactSelection.add(id);
  if (!state.contactSelection.size) state.contactSelection = null;
  drawContacts();
}
function drawContactSelection() {
  const bar = document.getElementById('contact-selection-bar');
  if (!bar) return;
  if (!state.contactSelection) { bar.hidden = true; bar.replaceChildren(); return; }
  const ids = [...state.contactSelection];
  const clear = () => { state.contactSelection = null; drawContacts(); };
  bar.replaceChildren(h('span', { class: 'count' }, t('Selected') + ': ' + ids.length),
    bulkButtons(() => { state.contactSelection = new Set(state.visibleContacts || []); drawContacts(); }, clear),
    button(t('Actions'), () => actionSheet('contact_selection', t('Selected') + ': ' + ids.length, [
      ['select_all', t('Select all'), () => { state.contactSelection = new Set(state.visibleContacts || ids); drawContacts(); }],
      ['share', t('Share contact'), () => { clear(); shareContacts(ids); }],
      ['new_group', t('Nuevo grupo con seleccionados'), () => newGroup(ids, clear)],
      ids.length === 1 ? ['profile', t('Contact card'), () => openProfile(state.contacts.find((item) => item.id === ids[0]) || { id: ids[0], name: '' })] : null,
    ].filter(Boolean)), 'primary'), symbolButton('x', t('Cancelar'), clear));
  bar.hidden = false;
}

// Send contact cards to a chat chosen from the list.
function shareContacts(ids) {
  chooseForwardTarget({people: ids});
}

function createCommunity(channel) {
  const title = h('input', {type: 'text', maxlength: 128, required: true});
  const about = h('textarea', {rows: 3, maxlength: 255});
  const account = state.account;
  let creating = false;
  const titleLabel = channel ? t('Title') : t('Nombre del grupo:');
  const [forumRow, forumOption] = check(t('Organizar el grupo por temas'));
  formSheet(channel ? t('New channel') : t('Nuevo grupo'),
    [labelled(titleLabel, title), labelled(t('Description'), about), ...(channel ? [] : [forumRow])], t('Create'), async () => {
      if (!title.reportValidity() || !title.value.trim() || creating || account !== state.account) return false;
      creating = true;
      try {
        const chat = await api('create_community', {title: title.value.trim(), about: about.value, channel, account, forum: !channel && forumOption.checked});
        if (account === state.account) {
          closeSheet();
          await openChat(chat.id, true, chat);
        }
        return true;
      } catch (error) {
        toast(error.message, 'error');
        return false;
      } finally {
        creating = false;
      }
    });
}

function newGroup(ids, done) {
  const revision = state.accountRevision;
  if (!ids.length) {
    toast(t('Selecciona participantes en la lista.'));
    if (state.view !== 'contacts') go('contacts', { contacts: null, search: '' });
    state.contactSelection = new Set(); drawContacts();
    return;
  }
  promptThen(t('Nuevo grupo'), { placeholder: t('Nombre del grupo:') }, (title) => {
    if (!title.trim()) return false;
    attempt(() => api('create_group', { title, people: ids }), (chat) => {
      if (revision !== state.accountRevision || state.locked) return;
      if (done) done();
      if (chat.missing) toast(t('Grupo creado; algunos usuarios no pudieron ser invitados.'));
      openChat(chat.id, true, chat);
    });
  });
}

function addByUsername() {
  promptThen(t('Add by username'), { value: '@', placeholder: '@username' }, (value) => {
    if (!value || value.trim() === '@') return false;
    attempt(() => api('resolve', { value: value.trim() }), (chat) => {
      if (chat.kind !== 'user') { toast(t('Choose a person, not a channel or group.'), 'error'); return; }
      openProfile(chat);
    });
  });
}

// New contact (by phone) or save / edit the person shown (by id).
function contactForm(person) {
  const revision = state.accountRevision;
  const first = h('input', { type: 'text', value: person ? person.first || '' : '' });
  const last = h('input', { type: 'text', value: person ? person.last || '' : '' });
  const phone = h('input', { type: 'tel', placeholder: '+34…', value: person && person.phone ? '+' + String(person.phone).replace(/^\+/, '') : '' });
  formSheet(person ? (person.contact === false ? t('Add contact') : t('Edit contact')) : t('Add contact'),
    [labelled(t('First name'), first), labelled(t('Last name'), last), labelled(t('Phone number'), phone)], t('Save'), async () => {
      const result = await attempt(() => api('add_contact', { first: first.value, last: last.value, phone: phone.value, peer: person ? person.id : null }));
      if (!result || revision !== state.accountRevision || state.locked) return false;
      toast(t('Saved.'));
      state.contacts = null;
      if (state.view === 'contacts') { loadContacts(); }
      if (state.view === 'profile' && state.profile && person && state.profile.id === person.id) { state.profile.contact = true; refreshProfile(); }
      if (!person && result.id) openChat(result.id, true, { id: result.id, name: (first.value + ' ' + last.value).trim(), kind: 'user' });
    });
}

function deleteContact(person) {
  confirmThen(t('Delete contact') + ': ' + person.name + '?', () => attempt(() => api('delete_contact', { peer: person.id }), (result) => {
    queuedNote(result); state.contacts = null;
    if (state.view === 'contacts') loadContacts();
    if (state.profile && state.profile.id === person.id) {
      state.profile.contact = false;
      state.profile.mutual_contact = null;
      state.profile.saved_contact_at = null;
      if (state.view === 'profile') { render(); refreshProfile(); }
    }
  }));
}

function refreshProfile() {
  const profile = state.profile, account = state.account;
  if (!profile) return;
  const request = profile.request = (profile.request || 0) + 1;
  if (profile.error) { profile.error = null; if (state.view === 'profile') render(); }
  attempt(() => api('profile', {peer: profile.id}).catch((error) => {
    // A profile that can't load says so and offers to try again, instead of «Loading…» for good.
    if (state.account === account && state.profile === profile && profile.request === request && profile.loading) {
      profile.error = error.message;
      if (state.view === 'profile') render();
    }
    throw error;
  }), (data) => {
    if (state.account !== account || state.profile !== profile || profile.request !== request) return;
    state.profile = data;
    if (state.view === 'profile') render();
    if ((data.kind === 'user' || data.is_secret) && !data.is_self && !data.bot && !data.deleted) {
      api('contact_facts', {account, peer: data.id}).then(facts => {
        if (state.locked || state.account !== account || state.profile !== data || data.request || state.view !== 'profile') return;
        const changed = 'mutual_contact' in facts && facts.mutual_contact !== data.mutual_contact;
        if (changed) data.mutual_contact = facts.mutual_contact;
        data.saved_contact_at = facts.saved_contact_at;
        data.first_message_at = facts.first_message_at;
        if (state.profileSection === 'info' && (changed || data.saved_contact_at || data.first_message_at)) {
          const top = document.getElementById('profile-scroll')?.scrollTop || 0;
          render();
          const scroll = document.getElementById('profile-scroll');
          if (scroll) scroll.scrollTop = top;
        }
      }, () => {});
    }
    if (data.personal_channel && data.personal_channel_message) {
      api('personal_channel_preview', {peer: data.personal_channel, id: data.personal_channel_message}).then(preview => {
        if (!preview || state.account !== account || state.profile !== data) return;
        data.personal_channel_preview = preview;
        if (state.view === 'profile' && state.profileSection === 'info') {
          const top = document.getElementById('profile-scroll')?.scrollTop || 0;
          render();
          const scroll = document.getElementById('profile-scroll');
          if (scroll) scroll.scrollTop = top;
        }
      }, () => {});
    }
  });
}

// profile ----------------------------------------------------------------------------
function openProfile(chat) {
  if (!state.profile || state.profile.id !== chat.id) state.profileSection = 'info';
  state.profile = {id: chat.id, name: chat.name, loading: true};
  go('profile');
  refreshProfile();
}

const PROFILE_SECTIONS = [['info', 'Informacion'], ['photos', 'Photos'], ['files', 'Files'], ['audio', 'Audio'], ['voice', 'Voice messages'],
  ['links', 'Links'], ['gifs', 'GIF'], ['saved', 'Saved'], ['polls', 'Encuestas'], ['posts', 'Publicaciones'], ['gifts', 'Regalos'],
  ['profile_music', 'Música del perfil'], ['similar', 'Canales similares'], ['settings', 'Ajustes']];
const PROFILE_TABS = new Set(['posts', 'gifts', 'profile_music', 'similar']);

const PROFILE_ACTIONS = {message: 'Abrir chat', call: 'Call', video_call: 'Video call', notifications: 'Notifications',
  edit_contact: 'Edit contact', share: 'Share contact', add_username: 'Add by username', membership: 'Unirse / salir',
  edit_self: 'Editar mi perfil', profile_design: 'Diseño del perfil', refresh: 'Actualizar', manage: 'Ajustes'};

async function contactCardAppearance(data) {
  const account = state.account;
  const active = () => state.account === account && state.view === 'profile' && state.profile?.id === data.id && !state.locked;
  const config = await attempt(() => api('contact_card_appearance', {account}));
  if (!config || !active()) return;
  const editable = values => Object.fromEntries(Object.entries(values).map(([key, value]) =>
    [key, Array.isArray(value) ? value.slice() : value]));
  let draft = editable(config.values), ramps = {}, motion = {};
  const draw = () => {
    const select = (key, label, choices) => labelled(label, h('select', {onchange: e => { draft[key] = e.target.value; }},
      choices.map(([value, name]) => h('option', {value, selected: draft[key] === value}, name))));
    const size = (key, label, min, max) => labelled(label, h('input', {type: 'number', value: draft[key], min, max, step: 1, required: true,
      oninput: e => { draft[key] = e.target.valueAsNumber; }}));
    const color = (key, label) => {
      const input = h('input', {type: 'color', value: draft[key] || '#808080',
        'aria-label': label, oninput: e => {
          draft[key] = e.target.value; inherit.disabled = false;
          const previous = ramps[id] ?? config.color_stops?.[id];
          if (previous) ramps[id] = [draft[key], ...previous.slice(1)];
          editor.replaceChildren(); expand.setAttribute('aria-expanded','false');
        }});
      const id = 'c:' + key, editor = h('div',{class:'card-ramp'});
      const expand = symbolButton('＋',t('Color / gradient')+' · '+label,() => {
        if (editor.childElementCount) editor.replaceChildren();
        else {
          const saved = ramps[id] ?? config.color_stops?.[id];
          editor.append(rampEditor(label,saved?.length ? saved : [input.value],(values,on) => {
            motion[id] = on;
            ramps[id] = values; input.value = draft[key] = values[0]; inherit.disabled = false;
          }, motion[id] ?? rampMoves(id,config)));
        }
        expand.setAttribute('aria-expanded',String(!!editor.childElementCount));
      });
      expand.dataset.ramp = id;
      const inherit = h('button', {type: 'button', class: 'btn', disabled: !draft[key], onclick: () => {
        draft[key] = ''; inherit.disabled = true; input.value = '#808080';
        ramps[id] = []; editor.replaceChildren(); expand.setAttribute('aria-expanded','false');
      }}, t('Default'));
      return h('div',{},h('div', {class: 'setting'}, h('span', {}, label), input, expand, inherit), editor);
    };
    function orderControls(group, names, protectedKey) {
      const order = draft['contact_' + group + '_order'], hidden = draft['contact_hidden_' + group + 's'];
      const list = h('div', {class: 'card-order'});
      function rows(focusKey, action) {
        list.replaceChildren(...order.map((key, i) => {
          const move = delta => {
            order.splice(i, 1); order.splice(i + delta, 0, key);
            rows(key, delta < 0 ? 0 : 1);
          };
          const [label, visible] = check(t(names[key]), !hidden.includes(key));
          visible.disabled = key === protectedKey;
          visible.onchange = () => {
            if (visible.checked) hidden.splice(hidden.indexOf(key), 1);
            else hidden.push(key);
          };
          return h('div', {class: 'setting', 'data-key': key}, label,
            symbolButton('↑', t('Subir') + ' · ' + t(names[key]), () => move(-1), i === 0),
            symbolButton('↓', t('Bajar') + ' · ' + t(names[key]), () => move(1), i === order.length - 1));
        }));
        if (focusKey) {
          const controls = list.querySelector('[data-key="' + focusKey + '"]').querySelectorAll('button');
          (controls[action].disabled ? controls[1 - action] : controls[action]).focus();
        }
      }
      rows();
      return h('details', {}, h('summary', {}, group === 'section' ? t('Secciones') : t('Botones')), list);
    }
    const [round, checkbox] = check(t('Avatar circular'), draft.contact_round_avatar);
    checkbox.onchange = () => { draft.contact_round_avatar = checkbox.checked; };
    formSheet(t('Apariencia'), [
      select('contact_density', t('Densidad'), [['compact', t('Compacta')], ['comfortable', t('Normal')], ['spacious', t('Amplia')]]),
      select('contact_alignment', t('Alineación'), [['left', t('Al inicio')], ['center', t('Centrada')]]),
      size('contact_card_width', t('Ancho de la tarjeta (px)'), 320, 1200),
      size('contact_avatar_size', t('Tamaño del avatar (px)'), 48, 192),
      size('contact_border_width', t('Grosor del borde (px)'), 0, 8), round,
      color('contact_background', t('Fondo de cabecera')), color('contact_text', t('Texto de cabecera')),
      color('contact_accent', t('Acento del avatar')), color('contact_border_color', t('Borde de cabecera')),
      orderControls('section', Object.fromEntries(PROFILE_SECTIONS), 'settings'),
      orderControls('action', PROFILE_ACTIONS, 'manage'),
      button(t('Restaurar ficha predeterminada'), () => { draft = editable(config.defaults); motion = {}; ramps = Object.fromEntries(Object.keys(config.color_stops || {}).map(k => [k,[]])); draw(); }),
    ], t('Guardar'), async () => {
      if (!active()) return false;
      const invalid = document.querySelector('#sheet-layer input[type=number]:invalid');
      if (invalid) { invalid.reportValidity(); return false; }
      const changes = Object.fromEntries(Object.entries(draft).filter(([key, value]) =>
        JSON.stringify(value) !== JSON.stringify(config.values[key])));
      if (Object.keys(ramps).length) changes.color_stops = ramps;
      if (Object.keys(motion).length) changes.color_motion_exceptions = rampMotionEdit(config, motion);
      const saved = await attempt(() => api('contact_card_appearance', {account, changes}));
      if (!saved || !active()) return false;
      state.profile.card = {...saved.values,color_stops:saved.color_stops};
      if (state.appearance?.presentation && saved.color_motion_exceptions != null) {
        state.appearance.presentation.color_motion_exceptions = saved.color_motion_exceptions;
        const current = state.appearance.color_stops ||= {};
        for (const k of Object.keys(current)) if (k.startsWith('c:')) delete current[k];
        Object.assign(current, saved.color_stops);
        syncRampMotion();
      }
      render();
      return true;
    });
  };
  draw();
}

function profileHeaderContrast(head, colors, patterned) {
  const rgb = hex => [1, 3, 5].map(start => parseInt(hex.slice(start, start + 2), 16) / 255);
  const luminance = channels => {
    const [r, g, b] = channels.map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  };
  const palette = colors.map(rgb);
  const opacity = patterned ? .22 : 0;
  // Bound every colour in the gradient, including a black or white pattern.
  const darkest = luminance([0, 1, 2].map(i => Math.min(...palette.map(c => c[i])) * (1 - opacity)));
  const lightest = luminance([0, 1, 2].map(i => Math.max(...palette.map(c => c[i])) * (1 - opacity) + opacity));
  let ink = '#fff';
  if ((darkest + .05) / (luminance(rgb('#101820')) + .05) >= 4.5) ink = '#101820';
  else if (1.05 / (lightest + .05) < 4.5) {
    if ((darkest + .05) / .05 >= 4.5) ink = '#000';
    else head.classList.add('caption-background');
  }
  head.style.setProperty('--profile-ink', ink);
}

// The contact card (desktop: contact_profile): header with the Telegram profile
// colour, actions, then one section at a time (information, shared media, tabs).
function profileView() {
  const data = state.profile || {};
  const person = data.kind === 'user' && !data.is_self && !data.loading;
  const community = ['group', 'channel'].includes(data.kind);
  const rights = data.rights || {};
  const canManage = community && (rights.can_edit_info || rights.can_ban || rights.can_set_ttl ||
    rights.can_manage_reactions || rights.can_change_username || rights.can_invite || data.can_add_members || data.can_link_discussion);
  function selectSection(key) {
    state.profileSection = key;
    render();
    document.querySelector('.profile-section')?.focus({preventScroll: true});
  }
  const badges = [['premium', 'Premium'], ['verified', 'Verified'], ['bot', 'Bot'], ['scam', 'Scam'], ['fake', 'Fake'], ['blocked', 'Block']]
    .filter(([key]) => data[key]).map(([, label]) => t(label));
  const bar = h('div', { class: 'bar' }, backButton(), h('div', { class: 'title' }, t('Profile')), statusNode());
  const copyField = (label, value) => value ? h('div', { class: 'setting copyable', role: 'button', onclick: () => copy(value) },
    h('span', { class: 'muted' }, label), h('span', { class: 'value' }, value), h('span', { class: 'copy-hint' }, t('Copy'))) : null;
  const field = (label, value, action) => value ? h('div', { class: 'setting', role: action ? 'button' : null, onclick: action || null },
    h('span', { class: 'muted' }, label), h('span', { class: 'value' }, value)) : null;

  // Header band: the profile colour (gradient) and its emoji pattern, as on desktop.
  const banner = state.appearance?.presentation?.peer_colors === false ? {} : data.banner || {};
  const card = data.card || {};
  const ramps = card.color_stops || {};
  const headerColors = banner.colors?.length ? banner.colors : validRamp(ramps['c:contact_background']) ?
    ramps['c:contact_background'] : card.contact_background ? [card.contact_background] : [];
  const head = h('div', { class: 'profile-head' + (banner.colors && banner.colors.length ? ' coloured' : '') },
    h('div', { role: data.loading ? null : 'button', 'aria-label': t('Profile photo'), onclick: data.loading ? null : () => avatarViewer(data) }, avatar(data.id, data.name || '', 'big')),
    h('div', { class: 'profile-names' }, h('div', { class: 'name with-status' },
      verificationBadge(data.bot_verification_icon),
      h('bdi', { class: 'label', role: data.name ? 'button' : null, 'aria-label': data.name ? t('Copy') + ' · ' + data.name : null, onclick: data.name ? () => copy(data.name) : null }, data.name || ''),
      emojiStatusBadge(data.emoji_status)),
      h('div', { class: 'muted', role: data.error ? 'alert' : null }, data.error ? data.error : data.loading ? t('Cargando...') : data.deleted ? t('Deleted account') : (data.status || '')),
      data.error ? button(t('Reintentar'), refreshProfile) : null));
  if (data.saved_music?.id) head.append(button('▶ ' + ([data.saved_music.performer,data.saved_music.title].filter(Boolean).join(' – ') || t('Music')), () => selectSection('profile_music')));
  if (data.is_self) {
    head.style.flexWrap = 'wrap';
    head.append(button(t('Add music'), chooseProfileSong));
  }
  if (data.is_self && data.premium) head.append(button(t('Business introduction'), () => editBusinessIntro(data)));
  if (data.bot_has_main_app && data.bot_username) head.append(button(t('Open'), () => openBotApp(data), 'primary'));
  if (headerColors.length) {
    head.style.background = headerColors.length > 1
      ? rampPaint(headerColors, banner.colors?.length ? null : 'c:contact_background') : headerColors[0];
    if (!card.contact_text) profileHeaderContrast(head, headerColors, !!banner.pattern);
  }
  if (banner.pattern) head.append(h('div', { class: 'profile-pattern', 'aria-hidden': 'true',
    style: 'background-image: url("' + stickerUrl(banner.pattern) + '")' }));

  const dial = state.callsAvailable && feature('calls') && person && !data.is_self && !data.bot;
  const available = {
    message: state.open?.peer === data.id ? null : button(t('Abrir chat'), () => openChat(data.id, true, { id: data.id, name: data.name })),
    call: dial && data.phone_calls_available ? button(t('Call'), () => nativeCallAction('start', { peer: data.id })) : null,
    video_call: dial && data.video_calls_available ? button(t('Video call'), () => nativeCallAction('start', { peer: data.id, video: true })) : null,
    notifications: button(t('Notifications'), () => chatNotifications(data)),
    edit_contact: person ? button(data.contact ? t('Edit contact') : t('Add contact'), () => contactForm(data)) : null,
    add_username: button(t('Add by username'), addByUsername),
    refresh: button(t('Actualizar'), refreshProfile),
    manage: button(t('Ajustes'), () => selectSection('settings')),
    share: person || data.is_self ? [
      person ? button(t('Share contact'), () => shareContacts([data.id])) : null,
      !data.deleted && !data.error && !data.is_secret ? button(t('QR code'), () => contactQR(data.is_self ? null : data.id)) : null,
    ].filter(Boolean) : null,
    membership: (data.can_join || data.member === false) && community ? button(t('Unirse'), () => attempt(() => api('join', { peer: data.id }), (result) => {
      queuedNote(result); data.member = !(result && result.joined === false); data.can_join = false; render();
    }), 'primary') : null,
    edit_self: data.is_self ? button(t('Editar mi perfil'), () => { state.settingsTab = 'account'; go('settings'); }) : null,
    profile_design: data.is_self ? button(t('Diseño del perfil'), () => tgAccountStyle.open('style')) : null,
  };
  const actions = data.loading ? null : h('div', {class: 'profile-actions'},
    ...(card.contact_action_order || Object.keys(available)).filter(key => !card.contact_hidden_actions?.includes(key)).flatMap(key => available[key]),
    person && !data.bot ? button('🔒 ' + t('Iniciar chat secreto'), () => startSecretChat(data.id)) : null,
    data.is_secret ? button('🔒 ' + t('Clave de cifrado y autodestrucción'), () => secretChatSheet({id: data.id, name: data.name, kind: 'secret'})) : null,
    community && state.groupCallsAvailable && feature('calls') ? button(t('Group call'), () => groupCallSheet(data)) : null,
    button(t('Apariencia'), () => contactCardAppearance(data)));

  const gated = { polls: 'polls', posts: 'stories', gifts: 'stars_gifts', links: 'links' };
  const sections = PROFILE_SECTIONS.filter(([key]) => !card.contact_hidden_sections?.includes(key) &&
    (key !== 'saved' || canBrowseSaved(data)) &&
    (!gated[key] || feature(gated[key])) && (key !== 'similar' || data.kind === 'channel') &&
    (key !== 'profile_music' || data.kind === 'user') && !(data.loading && key !== 'info'));
  if(data.id && !data.is_secret && !data.loading && !data.bot && feature('stories')) sections.push(['albums','Story albums']);
  if(canManage) sections.push(['admin','Requests and recent actions']);
  if(rights.can_view_stats && data.id<=-1000000000000) sections.push(['stats','Statistics']);
  const order = card.contact_section_order;
  if (order) sections.sort(([a], [b]) => order.indexOf(a) - order.indexOf(b));
  const current = sections.some(([key]) => key === state.profileSection) ? state.profileSection :
    sections.find(([key]) => key === 'info' || key === 'settings' || PROFILE_TABS.has(key))?.[0] || 'info';
  const selector = h('select', { class: 'profile-section', 'aria-label': t('Informacion'), onchange: (event) => {
    const key = event.target.value;
    if(['albums','stats','admin'].includes(key)) {event.target.value=current;telegramTools(key,data.id);return;}
    if (PROFILE_TABS.has(key) || key === 'info' || key === 'settings') selectSection(key);
    else { event.target.value = current; openShared(data, key); }
  } }, sections.map(([key, label]) => h('option', { value: key, selected: key === current }, t(label))));

  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const weekdayMinute = (value) => {
    const day = days[Math.floor(value / 1440) % 7];
    const hours = String(Math.floor(value / 60) % 24).padStart(2, '0');
    const minutes = String(value % 60).padStart(2, '0');
    return t(day) + ' ' + hours + ':' + minutes;
  };
  const relatedProfile = (peer, label) => peer ? button(t(label), () => openProfile({id: peer, name: t(label)})) : null;
  const cardDate = stamp => stamp ? new Date(stamp * 1000).toLocaleDateString(state.language || undefined,
    {year: 'numeric', month: 'long', day: 'numeric'}) : '';
  const intro = data.business_intro;
  const verification = data.bot_verification;
  const profileLinks = new Set((data.usernames || []).map(name => 'https://t.me/' + name));
  if (data.link) profileLinks.add(data.link);
  const info = h('div', { class: 'section' },
    copyField(t({ user: 'Contact', bot: 'Bot', group: 'Group', channel: 'Channel' }[data.kind] || 'Contact'), data.name || ''),
    ...(data.usernames || []).map((name) => copyField(t('Nombre de usuario'), '@' + name)),
    copyField('Telegram ID', data.telegram_id ? String(data.telegram_id) : ''),
    copyField(t('Telefono internacional'), data.phone ? '+' + String(data.phone).replace(/^\+/, '') : ''),
    copyField(t('Birthday'), data.birthday || ''),
    person ? field(t('Joined Telegram'), joinedText(data.joined)) : null,
    field(t('Saved in your contacts'), cardDate(data.saved_contact_at)),
    field(t('First retained message'), cardDate(data.first_message_at)),
    typeof data.mutual_contact === 'boolean'
      ? field(t('Contactos'), data.mutual_contact ? t('Te tiene en sus contactos') : t('No te tiene en sus contactos')) : null,
    person ? copyField(t('Type'), t(data.contact ? 'Contact' : 'User')) : null,
    field(t('Members'), data.members ? data.members.toLocaleString(state.language) + (data.online ? ' · ' + data.online + ' ' + t('Online') : '') : ''),
    field(t('Administrators'), data.admins ? String(data.admins) : ''),
    copyField(t('Address'), data.address),
    data.work_hours ? field(t('Time zone'), data.work_hours.timezone) : null,
    ...(data.work_hours?.periods || []).map(([from, to]) =>
      field(t('Opening hours'), weekdayMinute(from) + ' — ' + weekdayMinute(to))),
    relatedProfile(data.linked_peer, 'Linked discussion / channel'),
    relatedProfile(data.personal_channel, 'Personal channel'),
    data.personal_channel_preview ? h('button', {
      class: 'item personal-channel-preview', onclick: async () => {
        const open = await openChat(data.personal_channel, true, {id: data.personal_channel, name: t('Personal channel'), kind: 'channel'});
        if (open && state.open === open && open.peer === data.personal_channel) await jumpTo(data.personal_channel_message);
      },
    }, ...richText(data.personal_channel_preview.text || t('Go to message'), data.personal_channel_preview.emojis, false)) : null,
    intro ? h('div', {class: 'about'},
      h('div', {class: 'muted'}, intro.title || t('Description')),
      intro.sticker ? customEmoji(intro.sticker, '', true) : null,
      h('div', {class: 'text'}, linkify(intro.description))) : null,
    verification ? h('div', {class: 'setting'},
      customEmoji(verification.icon, '✓', false), h('span', {class: 'value'}, verification.description)) : null,
    data.about ? h('div', { class: 'about' }, h('div', { class: 'muted' }, t(data.kind === 'user' ? 'Biografia' : 'Description')), h('div', { class: 'text' }, linkify(data.about))) : null,
    badges.length ? field(t('Status'), badges.join(' · ')) : null,
    data.share_link && !profileLinks.has(data.share_link) ? copyField(t('Link'), data.share_link) : null,
    ...Array.from(profileLinks, url => h('button', {class: 'btn wide-link', onclick: () => copy(url)}, url)),
    person && data.contact ? field(t('Note (only you can see it)'), data.note || '+', () => editNote(data)) : null);

  const more = data.loading ? null : h('div', { class: 'section' },
    button(data.muted ? t('Activar sonido') : t('Silenciar'), () => muteSheet(data, () => render())),
    data.rights?.can_view_members ? button(t('Members'), () => communityMembers(data)) : null,
    person && data.common ? button(t('Groups in common') + ' (' + data.common + ')', () => commonGroups(data)) : null,
    person && data.contact ? button(t('Delete contact'), () => deleteContact(data), 'danger') : null,
    person && data.contact && !data.birthday ? button(t('Suggest a birthday'), () => suggestBirthday(data)) : null,
    person && !data.has_photo ? button(t('Suggest a photo'), () => contactPhoto(data, true)) : null,
    person ? button(t('Set a photo for this contact'), () => contactPhoto(data, false)) : null,
    person && data.personal_photo ? button(t('Remove the photo you set'), () => confirmThen(t('Remove the photo you set') + '?',
      () => attempt(() => api('contact_photo', { peer: data.id }), () => { toast(t('Photo removed.')); avatarVersions.set(data.id, Date.now()); refreshProfile(); }))) : null,
    data.can_leave && data.member !== false && community
      ? button(t('Leave'), () => confirmThen(t('Leave') + ': ' + data.name + '?', () => attempt(() => api('leave_chat', { peer: data.id }), (result) => {
        queuedNote(result); data.member = false; data.can_join = true; render(); })), 'danger') : null,
    person ? button(data.blocked ? t('Unblock') : t('Block'), () => {
      const run = () => attempt(() => api('block', { peer: data.id, blocked: !data.blocked }), (result) => { queuedNote(result); data.blocked = !data.blocked; render(); });
      if (data.blocked) run(); else confirmThen(t('Block') + ': ' + data.name + '?', run);
    }, data.blocked ? '' : 'danger') : null);

  const settings = () => h('div', {class: 'section'},
    button(t('Notifications'), () => chatNotifications(data)),
    canManage ? button(t('Ajustes'), () => manageCommunity(data)) : null,
    more);
  const content = current === 'info' ? [info, more] : current === 'settings' ? [settings()] : [profileTab(data, current)];
  const body = h('div', { class: 'scroll', id: 'profile-scroll' }, head,
    badges.length ? h('div', { class: 'badges' }, badges.map((label) => h('span', { class: 'badge-tag' }, label))) : null,
    actions, data.loading ? null : selector, ...content);
  if (card.contact_card_width) {
    body.style.maxInlineSize = card.contact_card_width + 'px';
    body.style.inlineSize = '100%';
    body.style.alignSelf = 'center';
    const space = {compact: 8, comfortable: 16, spacious: 24}[card.contact_density];
    head.style.padding = space + 'px';
    head.style.gap = (space / 2) + 'px';
    head.classList.toggle('centered', card.contact_alignment === 'center');
    if (card.contact_border_width) head.style.border = card.contact_border_width + 'px solid ' + (card.contact_border_color || 'var(--line)');
    if (card.contact_text) head.style.setProperty('--profile-ink', card.contact_text);
    const face = head.querySelector('.avatar');
    face.style.inlineSize = face.style.blockSize = card.contact_avatar_size + 'px';
    face.style.borderRadius = card.contact_round_avatar ? '50%' : '0';
    if (card.contact_accent) face.style.background = rampPaint(ramps['c:contact_accent'], 'c:contact_accent') || card.contact_accent;
    if (card.contact_border_width && validRamp(ramps['c:contact_border_color']))
      head.style.borderImage = rampPaint(ramps['c:contact_border_color'], 'c:contact_border_color') + ' 1';
    if (validRamp(ramps['c:contact_text'])) {
      head.classList.add('ramp-profile');
      head.style.setProperty('--ramp-profile',rampPaint(ramps['c:contact_text'], 'c:contact_text'));
    }
  }
  return [bar, body];
}

// Publicaciones, Regalos, Música del perfil, Canales similares (desktop: profile_tabs).
function profileTab(data, kind) {
  const box = h('div', { class: 'section profile-tab' }, h('div', { class: 'muted' }, t('Cargando...')));
  const key = data.id + ':' + kind, account = state.account;
  const cache = state.profileTabs = state.profileTabs || {};
  const draw = (removed = false) => {
    const page = cache[key];
    if (!page) return;
    if (removed && page.next != null) page.next = page.items.length;
    const rows = kind === 'profile_music' && page.items.length ? musicQueue(page.items, account, data, draw) : page.items.map((item) => {
      if (kind === 'similar') return peerControl({ class: 'row peer-control', onclick: () => openProfile({ id: item.id, name: item.name, kind: 'channel' }) },
        avatar(item.id, item.name), h('div', { class: 'body' }, h('div', { class: 'top' }, nameWithStatus(item.name, item.emoji_status, true)),
          h('div', { class: 'bottom' }, h('span', { class: 'preview' }, item.member ? t('Joined') : t('Channel')))));
      if (kind === 'gifts') return h('div', { class: 'setting gift' }, item.sticker ? h('img', { class: 'custom-emoji gift-sticker', src: stickerUrl(item.sticker), alt: '' }) : null,
        h('span', {}, [item.title || t('Gift'), item.from ? '· ' + item.from : '', item.stars ? '· ★ ' + item.stars : ''].filter(Boolean).join(' ')),
        h('span', { class: 'muted' }, item.date ? new Date(item.date * 1000).toLocaleDateString(state.language) : ''));
      return h('div', { class: 'setting' }, h('span', {}, (item.kind === 'video' ? '▶ ' : '▣ ') + (item.caption || t('Story'))),
        h('span', { class: 'muted' }, item.date ? new Date(item.date * 1000).toLocaleDateString(state.language) : ''));
    });
    box.replaceChildren(...(rows.length ? rows : [h('div', { class: 'empty' }, t('No results.'))]),
      page.next != null ? button(t('More'), () => load(page.next)) : null);
  };
  const load = (offset = 0) => attempt(() => api('profile_tab', { peer: data.id, kind, offset }), (result) => {
    if (state.account !== account || state.profileTabs !== cache || state.locked) return;
    const previous = offset && cache[key] ? cache[key].items : [];
    cache[key] = { items: [...previous, ...result.items], next: result.next };
    if (state.account === account && state.profile?.id === data.id && state.profileSection === kind) draw();
  });
  if (cache[key]) setTimeout(() => { if (state.account === account) draw(); }, 0); else load();
  return box;
}

function manageCommunity(chat) {
  const account = state.account;
  const rights = chat.rights;
  let busy = false;
  const update = async (method, fields) => {
    if (state.account !== account || busy) return undefined;
    busy = true;
    try {
      const result = await api(method, {peer: chat.id, account, ...fields});
      if (state.account !== account) return undefined;
      refreshProfile();
      return result;
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      busy = false;
    }
  };
  const change = (field, value, key) => update('group_change', {field, value, key});
  const textForm = (field, label, value, limit) => {
    const input = field === 'about' ? h('textarea', {rows: 3, maxlength: limit}, value)
      : h('input', {type: 'text', maxlength: limit, value});
    formSheet(label, [labelled(label, input)], t('Guardar'), async () => Boolean(await change(field, input.value)));
  };
  const choose = (field, label, values) => sheet(label, values.map(([value, text]) =>
    [(chat[field] === value ? '✓ ' : '') + text, () => change(field, value)]));
  const permissions = async () => {
    const fields = await attempt(() => api('community_permissions', {peer: chat.id}));
    if (!fields || state.account !== account) return;
    const rows = fields.map(([key, label, enabled]) => {
      const [node, input] = check(label, enabled);
      return {key, node, input, enabled};
    });
    formSheet(t('Permissions'), [bulkCheckRows(rows), ...rows.map(row => row.node)], t('Guardar'), async () => {
      const changes = Object.fromEntries(rows.filter(row => row.enabled !== row.input.checked)
        .map(row => [row.key, row.input.checked]));
      return !Object.keys(changes).length || Boolean(await change('permissions', changes));
    });
  };
  sheet(chat.name, [
    chat.creator && chat.kind === 'group' ? [chat.forum ? t('Desactivar temas') : t('Activar temas'), () =>
      confirmThen(chat.forum ? t('Volver a mostrar todos los mensajes juntos') : t('Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo.'), async () => {
        const changed = await update('forum_toggle', {enabled: !chat.forum, migrate: !chat.is_channel});
        if (changed) {closeSheet(); openChat(changed.id, true, changed);}
      }, 'primary')] : null,
    rights.can_edit_info ? [t('Edit title'), () => textForm('title', t('Edit title'), chat.name, 128)] : null,
    rights.can_edit_info ? [t('Description'), () => textForm('about', t('Description'), chat.about, 255)] : null,
    rights.can_edit_info ? [t('Change photo'), async () => {
      const photo = await attempt(() => pickOnePhoto());
      if (photo && await change('photo', null, typeof photo === 'string' ? photo : photo.key)) {
        avatarVersions.set(chat.id, Date.now());
        refreshProfile();
      }
    }] : null,
    rights.can_edit_info && chat.has_photo ? [t('Remove photo'), () => confirmThen(t('Remove photo') + '?', async () => {
      if (await change('photo', null)) { avatarVersions.set(chat.id, Date.now()); refreshProfile(); }
    })] : null,
    rights.can_change_username ? [t('Change username'), () => textForm('username', t('Change username'), chat.usernames[0] || '', 32)] : null,
    rights.can_set_ttl ? [t('Auto-delete messages'), () => choose('ttl', t('Auto-delete messages'),
      [[0, t('Off')], [86400, t('1 day')], [604800, t('1 week')], [2678400, t('1 month')]])] : null,
    rights.can_ban && chat.kind === 'group' ? [t('Permissions'), permissions] : null,
    rights.can_ban && chat.kind === 'group' && chat.is_channel ? [t('Slow mode'), () => choose('slowmode', t('Slow mode'),
      [[0, t('Off')], ...[10, 30, 60, 300, 900, 3600].map(seconds =>
        [seconds, new Intl.NumberFormat(state.language || 'en', {style: 'unit', unit: 'second'}).format(seconds)])])] : null,
    rights.can_manage_reactions ? [t('Reactions'), () => choose('reactions', t('Reactions'),
      [['all', t('All')], ['none', t('Off')]])] : null,
    chat.can_add_members ? [t('Add members'), () => inviteCommunityMembers(chat, update)] : null,
    rights.can_invite ? [t('Invite link'), async () => {
      const result = await change('invite');
      if (result?.link) sheet(result.link, [[t('Copy link'), () => copy(result.link)]]);
    }] : null,
    chat.can_link_discussion ? [t('Manage linked chats'), () => discussionGroups(chat, update)] : null,
  ].filter(Boolean));
}

async function inviteCommunityMembers(chat, update) {
  const account = state.account;
  const contacts = await attempt(() => api('contacts'));
  if (!contacts || account !== state.account) return;
  const search = h('input', {type: 'search', 'aria-label': t('Search contacts'), placeholder: t('Search contacts')});
  const list = h('div', {});
  const selected = new Set();
  const draw = () => {
    const query = search.value.trim().toLowerCase();
    list.replaceChildren(...contacts.filter(person => (person.name + ' ' + (person.username || '')).toLowerCase().includes(query))
      .slice(0, 100).map(person => {
        const [label, input] = check(person.name, selected.has(person.id));
        input.addEventListener('change', () => {
          if (input.checked && (chat.is_channel ? selected.size >= 50 : selected.size >= 1)) {
            input.checked = false;
            return;
          }
          if (input.checked) selected.add(person.id); else selected.delete(person.id);
        });
        return label;
      }));
  };
  search.addEventListener('input', draw);
  draw();
  const controls = chat.is_channel ? bulkButtons(() => {
    const filter = searchText(search.value);
    for (const person of contacts) {
      if (selected.size >= 50) break;
      if (searchText(person.name + ' ' + (person.username || '')).includes(filter)) selected.add(person.id);
    }
    draw();
  }, () => { selected.clear(); draw(); }) : null;
  formSheet(t('Add members'), [search, controls, list], t('Confirm'), async () => {
    if (!selected.size) { toast(t('Selecciona participantes en la lista.')); return false; }
    const result = await update('members_add', {users: [...selected]});
    if (result) toast(result.missing ? t('Add members') + ' · ' + (selected.size - result.missing) + '/' + selected.size : t('Saved.'));
    return Boolean(result);
  });
}

async function discussionGroups(chat, update) {
  const account = state.account;
  const data = await attempt(() => api('discussion_groups', {peer: chat.id}));
  if (!data || state.account !== account) return;
  const existing = data.linked == null ? null : -1000000000000 - data.linked;
  const set = (group, expose = false, migrate = false) => update('set_discussion', {
    group, expose, migrate, expected: data.linked,
  });
  sheet(t('Link discussion group'), [
    existing ? [t('Open linked group'), () => openChat(existing)] : null,
    existing ? [t('Unlink discussion group'), () => confirmThen(t('Unlink discussion group') + '?', () => set(null))] : null,
    ...data.items.filter(group => group.id !== existing).map(group => [group.name,
      () => confirmThen(group.name + ' · ' + (group.basic
        ? t('Linking makes the discussion history visible to new members. A basic group must be upgraded first.')
        : t('Link this discussion group and make its history visible?')),
      () => set(group.id, true, group.basic))]),
  ].filter(Boolean));
}

function communityMembers(data, selectedMode = 'members') {
  const account = state.account;
  const layer = document.getElementById('sheet-layer');
  const search = h('input', {type: 'search', placeholder: t('Buscar'), 'aria-label': t('Buscar')});
  const list = h('div', {class: 'scroll'});
  const tabs = [
    ['members', t('Members')], ['admins', t('Administrators')],
    ...(data.is_channel && data.rights.can_ban ? [
      ['restricted', t('Restricted')], ['removed', t('Removed')],
    ] : []),
  ];
  let mode = selectedMode, generation = 0, timer;
  search.hidden = mode === 'admins';
  const tabButtons = tabs.map(([key, label]) => h('button', {
    class: 'btn', 'aria-pressed': key === mode ? 'true' : 'false',
    onclick: () => {
      mode = key;
      tabButtons.forEach((tab, index) => tab.setAttribute('aria-pressed', tabs[index][0] === mode));
      search.hidden = mode === 'admins';
      reload();
    },
  }, label));
  const panel = h('div', {class: 'sheet tall', onclick: event => event.stopPropagation()},
    h('h3', {}, data.name), h('div', {class: 'quick'}, tabButtons), search, list,
    button(t('Cancelar'), closeSheet));
  layer.replaceChildren(panel);
  activateSheet(layer);
  layer.onclick = closeSheet;

  function reload() {
    clearTimeout(timer);
    const current = ++generation;
    list.replaceChildren(h('div', {class: 'muted', role: 'status'}, t('Cargando...')));
    timer = setTimeout(() => load(0, current), 220);
  }

  async function load(offset, current) {
    const active = () => generation === current && state.account === account && panel.isConnected;
    if (!active()) return;
    const params = {
      peer: data.id, offset, query: mode === 'admins' ? '' : search.value.trim(),
      admins: mode === 'admins', mode: mode === 'admins' ? 'members' : mode,
    };
    try {
      const result = await api('members', params);
      if (!active()) return;
      if (!offset) list.replaceChildren();
      if (!result.items.length && !offset && !result.more) {
        list.append(h('div', {class: 'muted'}, t('Sin resultados.')));
      }
      for (const member of result.items) {
        const role = [t(member.role), member.rank, member.status].filter(Boolean).join(' · ');
        list.append(h('button', {class: 'row', onclick: () => {
          if (data.add_admins || data.rights.can_ban) {
            communityMember(data, member, panel, () => communityMembers(data, mode));
          } else {
            closeSheet(); openProfile(member);
          }
        }},
          avatar(member.id, member.name, 'small'), h('div', {class: 'body'},
            h('span', {class: 'name'}, member.name), h('div', {class: 'muted'}, role))));
      }
      if (result.more && result.next > offset) {
        const more = button(t('Más'), () => {
          more.remove();
          load(result.next, current);
        });
        list.append(more);
      }
    } catch (error) {
      if (!active()) return;
      if (!offset) list.replaceChildren();
      list.append(h('div', {class: 'muted', role: 'alert'}, error.message),
        button(t('Reintentar'), event => {
          const retry = event.currentTarget;
          retry.previousElementSibling?.remove();
          retry.remove();
          load(offset, current);
        }));
    }
  }

  search.addEventListener('input', reload);
  reload();
}

async function communityMember(chat, member, source, backToMembers) {
  const account = state.account;
  const target = {account, peer: chat.id, user: member.id};
  const details = await attempt(() => api('member', target));
  if (!details || account !== state.account || !source.isConnected) return;

  let saving = false;
  const save = async (method, values) => {
    if (saving || account !== state.account) return false;
    saving = true;
    try {
      await api(method, {...target, ...values});
      if (account === state.account && state.view === 'profile' && state.profile?.id === chat.id) backToMembers();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      saving = false;
    }
    return false;
  };

  const rightsForm = () => {
    const rank = h('input', {type: 'text', maxlength: 16, value: details.rank});
    const fields = details.basic
      ? [['administrator', t('Administrator'), details.role === 'Administrator', true]]
      : details.admin_rights;
    const rows = fields.map(([key, label, enabled, grantable]) => {
      const [node, input] = check(label, enabled);
      input.disabled = !grantable && !enabled;
      return {key, node, input, enabled};
    });
    formSheet(t('Administrator permissions'), [
      bulkCheckRows(rows), ...rows.map(row => row.node),
      details.basic ? null : labelled(t('Administrator title'), rank),
    ], t('Guardar'), () => {
      const changes = Object.fromEntries(rows.filter(row => row.input.checked !== row.enabled)
        .map(row => [row.key, row.input.checked]));
      const title = !details.basic && rank.value !== details.rank ? rank.value : null;
      if (!Object.keys(changes).length && title === null) { backToMembers(); return false; }
      return save('member_admin', {changes, rank: title});
    });
  };

  const restrictions = (action) => {
    const rows = action === 'restrict' ? details.permissions.map(([key, label, enabled]) => {
      const [node, input] = check(label, enabled);
      return {key, node, input, enabled};
    }) : [];
    const remaining = Math.floor((details.until || 0) - Date.now() / 1000);
    const durations = [['', t('Forever')], [3600, t('For 1 hour')], [86400, t('For 1 day')], [604800, t('For 7 days')]];
    if (remaining >= 60 && action === 'restrict') {
      durations.unshift(['current', new Date(details.until * 1000).toLocaleString(state.language)]);
    }
    const period = h('select', {}, durations.map(([value, label]) => h('option', {value}, label)));
    const title = action === 'ban' ? t('Ban member') + ': ' + member.name : t('Apply member permissions');
    formSheet(title, [bulkCheckRows(rows), ...rows.map(row => row.node), labelled(t('Duration'), period)], t('Confirm'), () => {
      const changes = Object.fromEntries(rows.filter(row => row.input.checked !== row.enabled)
        .map(row => [row.key, row.input.checked]));
      const duration = period.value === 'current' ? Math.max(60, Math.floor(details.until - Date.now() / 1000))
        : period.value ? Number(period.value) : null;
      return save('member_restrict', {action, changes, duration});
    });
  };
  const confirm = (label, action) => confirmThen(label + ': ' + member.name + '?',
    () => save('member_restrict', {action}));
  const banned = details.role === 'Removed';
  sheet(member.name + ' · ' + t(details.role), [
    [t('Contact card'), () => openProfile(member)],
    details.can_admin && !banned ? [t('Administrator permissions'), rightsForm] : null,
    details.can_restrict && !banned ? [t('Apply member permissions'), () => restrictions('restrict')] : null,
    details.can_ban && details.role === 'Restricted'
      ? [t('Remove restrictions'), () => confirm(t('Remove restrictions'), 'unban')] : null,
    details.can_ban && !banned ? [t('Remove member'), () => confirm(t('Remove member'), 'remove'), 'danger'] : null,
    details.can_ban && !details.basic && !banned ? [t('Ban member'), () => restrictions('ban'), 'danger'] : null,
    details.can_ban && banned ? [t('Unban member'), () => confirm(t('Unban member'), 'unban')] : null,
    [t('Members'), backToMembers],
  ].filter(Boolean));
}

// Suggest a profile photo (they decide whether to use it) or set one only you see.
async function contactPhoto(data, suggest) {
  const revision = state.accountRevision;
  let file;
  try { file = await pickOnePhoto(); } catch (error) { toast(error.message, 'error'); return; }
  if (!file) return;
  const key = typeof file === 'string' ? file : file.key;
  if (revision !== state.accountRevision || state.locked) {
    api('discard_files', {keys: [key]}).catch(() => {});
    return;
  }
  const question = suggest ? t('Suggest this photo to {name}? They decide whether to use it.') : t('Set this photo for {name}? Only you will see it.');
  sheet(question.replace('{name}', data.name || ''), [
    [suggest ? t('Suggest') : t('Save'), () => attempt(() => api('contact_photo', { peer: data.id, key, suggest }), () => {
      if (revision !== state.accountRevision || state.locked) return;
      toast(suggest ? t('Photo suggested.') : t('Photo saved.'));
      if (!suggest) { avatarVersions.set(data.id, Date.now()); refreshProfile(); }
    })],
  ]);
  // Cancel throws the picture away.
  const layer = document.getElementById('sheet-layer');
  const cancel = [...layer.querySelectorAll('.item')].pop();
  if (cancel) cancel.addEventListener('click', () => api('discard_files', { keys: [key] }).catch(() => {}));
}

function editNote(data) {
  const area = h('textarea', { rows: 4, maxlength: 4096 }, data.note || '');
  formSheet(t('Note (only you can see it)'), [area], t('Save'), async () => {
    const ok = await attempt(() => api('contact_note', { peer: data.id, text: area.value }));
    if (!ok) return false;
    data.note = area.value; render();
  });
}

function suggestBirthday(data) {
  const input = h('input', { type: 'date' });
  formSheet(t('Suggest a birthday'), [input], t('Suggest'), async () => {
    const [year, month, day] = (input.value || '').split('-').map(Number);
    if (!day || !month) { toast(t('Invalid date.'), 'error'); return false; }
    const ok = await attempt(() => api('suggest_birthday', { peer: data.id, day, month, year }));
    if (!ok) return false;
    toast(t('Birthday suggested.'));
  });
}

async function commonGroups(data) {
  const revision = state.accountRevision;
  const chats = await attempt(() => api('common_chats', { peer: data.id }));
  if (!chats || revision !== state.accountRevision) return;
  sheet(t('Groups in common'), chats.map((chat) => [chat.name, () => openChat(chat.id, true, chat)]));
}

// shared media of a chat ----------------------------------------------------------------
const SHARED_KINDS = [['photos', 'Photos and videos'], ['files', 'Files'], ['audio', 'Audio'], ['voice', 'Voice messages'], ['links', 'Links'], ['gifs', 'GIF'], ['polls', 'Encuestas']];
function canBrowseSaved(data) {
  return WINDOW_CHAT === null && !data.loading && !data.error && !data.is_self && !data.self && !data.card?.contact_hidden_sections?.includes('saved') &&
    ['user','channel','group'].includes(data.kind);
}
function openShared(data, kind) {
  const profile = state.profile?.id === data.id ? state.profile : data;
  if (kind === 'saved' && !canBrowseSaved(profile)) return;
  state.shared = { peer: data.id, name: data.name, profile, kind, items: null, account: state.account, revision: state.accountRevision };
  if (state.view === 'shared') render(); else go('shared');
  if (kind === 'saved') return;
  const shared = state.shared, revision = state.accountRevision;
  attempt(() => api('shared_media', {peer: data.id, kind, account: state.account}), (items) => {
    if (state.shared === shared && revision === state.accountRevision) {
      shared.items = items; shared.galleryDone = items.length < 50;
      if (state.view === 'shared') render();
    }
  });
}

function loadSharedPage(shared) {
  if (shared.loading) return shared.loading;
  if (shared.galleryDone || !shared.items?.length) return Promise.resolve();
  const before = shared.items[shared.items.length - 1].id;
  shared.loading = (async () => {
    const found = await api('shared_media', {account: shared.account, peer: shared.peer, kind: shared.kind, offset: before});
    if (state.shared !== shared || state.accountRevision !== shared.revision || state.locked) return;
    const older = found.filter(item => item.id < before);
    shared.items.push(...older);
    shared.galleryDone = !older.length || found.length < 50;
  })().finally(() => {shared.loading = null;});
  return shared.loading;
}

function sharedView() {
  const shared = state.shared;
  const bar = h('div', { class: 'bar' }, backButton(),
    h('div', { class: 'title' }, t('Shared media'), h('span', { class: 'sub' }, shared.name)), statusNode());
  const visual = ['photos', 'photos_only', 'videos'].includes(shared.kind);
  if(visual && shared.profile?.kind!=='secret') bar.append(symbolButton('▦',t('Media calendar'),()=>telegramTools('calendar',shared.peer)));
  const kinds = [...SHARED_KINDS];
  if (shared.profile && canBrowseSaved(shared.profile)) {
    kinds.splice(kinds.length-1,0,['saved','Saved']);
    const order = shared.profile.card?.contact_section_order;
    if (order) kinds.sort(([a],[b])=>order.indexOf(a)-order.indexOf(b));
  }
  const tabs = h('div', { class: 'tabs' }, kinds.map(([kind, label]) => h('button', { class: 'tab' +
    (shared.kind === kind || (kind === 'photos' && visual) ? ' on' : ''),
    onclick: () => openShared({ id: shared.peer, name: shared.name }, kind) }, t(label))));
  let content;
  if (shared.kind === 'saved') {
    const panel = h('section', {class:'saved-browser'});
    savedBrowser(panel,shared,true);
    return [bar,tabs,panel];
  }
  if (shared.items === null) content = h('div', { class: 'empty spinner' }, t('Cargando...') + ' ');
  else if (!shared.items.length) content = h('div', { class: 'empty' }, t('Sin resultados.'));
  else if (visual || shared.kind === 'gifs') content = h('div', { class: 'grid' }, shared.items.map((message) =>
    h('button', { class: 'cell', onclick: () => viewer(message, shared.peer, shared), 'aria-label': t(message.kind === 'video' ? 'Vídeo' : 'Foto') + ' ' + (message.time || '') },
      state.settings?.photo_previews === false ? t(message.kind === 'video' ? 'Vídeo' : 'Foto') :
        h('img', { loading: 'lazy', alt: '', src: mediaUrl(shared.peer, message.id, true) }))));
  else content = h('div', {}, shared.items.map((message) => {
    const text = (message.filename || message.caption || message.text || '').replace(/\s+/g, ' ');
    const links = shared.kind === 'links' ? (message.text || '').match(WEB_LINK) || [] : [];
    return h('div', { class: 'row', role: 'button', onclick: () => {
      if (links.length) openUrl(/^https?:/i.test(links[0]) ? links[0] : 'https://' + links[0]);
      else openFile(message, shared.peer);
    } }, h('div', { class: 'body' }, h('div', { class: 'top' }, h('span', { class: 'name' }, text || message.kind),
      h('span', { class: 'when' }, shortTime(message.date))), h('div', { class: 'bottom' }, h('span', { class: 'preview' }, message.sender))));
  }));
  const filters = visual ? h('div', {class: 'tabs shared-filters', role: 'group', 'aria-label': t('Media type')},
    [['photos', 'All'], ['photos_only', 'Photos'], ['videos', 'Videos']].map(([kind, label]) =>
      h('button', {type: 'button', class: 'tab' + (shared.kind === kind ? ' on' : ''),
        'aria-pressed': String(shared.kind === kind),
        onclick: () => openShared({id: shared.peer, name: shared.name}, kind)}, t(label)))) : null;
  const more = shared.items?.length && !shared.galleryDone ? button(t('Load more'), async () => {
    more.disabled = true;
    const scroll = more.closest('.scroll'), top = scroll?.scrollTop;
    await attempt(() => loadSharedPage(shared));
    if (state.shared === shared && state.view === 'shared') {
      render();
      const replacement = document.getElementById('shared-scroll');
      if (replacement && top !== undefined) replacement.scrollTop = top;
    }
  }) : null;
  return [bar, tabs, filters, h('div', { class: 'scroll', id: 'shared-scroll' }, content, more)];
}

// settings -------------------------------------------------------------------------
// devices (Settings › Accounts) --------------------------------------------------------
function devicesView() {
  const account = state.account, revision = state.accountRevision;
  const list = h('div', { class: 'scroll', id: 'devicelist' }, h('div', { class: 'empty' }, t('Cargando...')));
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  const when = (stamp) => stamp ? new Date(stamp * 1000).toLocaleString(state.language || undefined,
    { dateStyle: 'short', timeStyle: 'short' }) : '—';
  const draw = (data) => {
    const box = list;
    if (!current() || !box.isConnected || document.getElementById('devicelist') !== box) return;
    const row = (item) => h('div', { class: 'device' + (item.current ? ' current' : '') },
      h('div', { class: 'name' }, item.device || item.app || t('Devices')),
      h('div', { class: 'muted small' }, [item.app, [item.platform, item.system].filter(Boolean).join(' '), item.place, item.ip].filter(Boolean).join(' · ')),
      h('div', { class: 'muted small' }, t('Last active: {time}', { time: when(item.active) }) + ' · ' + t('Signed in: {time}', { time: when(item.created) })),
      item.current ? null : h('div', { class: 'device-actions' },
        ...[['calls', 'Accept calls'], ['secret_chats', 'Accept secret chats']].map(([key, label]) => {
          const [node, input] = check(t(label), item[key]);
          input.onchange = () => attempt(() => api('device_flags', { hash: item.hash, [key]: input.checked }))
            .then((ok) => { if (ok === undefined) input.checked = !input.checked; });
          return node;
        }),
        button(t('End session'), () => confirmThen((item.device || item.app) + ' — ' + t('Sign this device out of Telegram?'),
          () => attempt(() => api('device_end', { hash: item.hash }), () => { toast(t('Session ended.')); reload(); })), 'danger')));
    const mine = data.sessions.filter((item) => item.current), others = data.sessions.filter((item) => !item.current);
    const ttl = h('select', { onchange: (event) => attempt(() => api('devices_ttl', { days: Number(event.target.value) })) },
      [7, 30, 90, 183, 365].map((days) => h('option', { value: days, selected: days === data.ttl_days }, t('{days} days', { days }))));
    box.replaceChildren(
      h('div', { class: 'section' }, h('h4', {}, t('This device')), ...mine.map(row)),
      button(t('Connected websites'),()=>telegramTools('websites')),
      h('div', { class: 'section' }, h('h4', {}, t('Other sessions')),
        others.length ? others.map(row) : h('div', { class: 'muted' }, t('No other sessions.')),
        others.length ? button(t('End all other sessions'), () => confirmThen(t('Sign out every other device? Only this one stays signed in.'),
          () => attempt(() => api('devices_end_others'), () => { toast(t('Session ended.')); reload(); })), 'danger') : null),
      h('div', { class: 'section' }, h('div', { class: 'setting' }, h('span', {}, t('End inactive sessions after')), ttl)),
      h('div', { class: 'section' }, h('div', { class: 'muted small' }, t('Scan the login QR code shown on another device to sign it in with this account.')),
        button(t('Scan QR code'), () => scanLogin(reload), 'primary'), button(t('From a photo'), () => scanLoginPhoto(reload))));
  };
  const reload = () => current() && attempt(() => api('devices'), draw);
  reload();
  return [h('div', { class: 'bar' }, backButton(), h('div', { class: 'title' }, t('Devices')), statusNode()), list];
}

// A Telegram login QR (another phone, a computer, a watch): sign that device in here.
function approveScanned(result, done) {
  if (!result || !result.text) return;
  if (!result.login) { toast(t('This is not a Telegram login code.'), 'error'); return; }
  const account = state.accounts.find((item) => item.current) || {};
  const key = state.account, revision = state.accountRevision;
  confirmThen(t('Sign in the device showing this code with {account}? Only scan codes from your own devices.',
    { account: account.alias || account.label || '' }), () => {
    if (!key || key !== state.account || revision !== state.accountRevision || state.locked) return;
    attempt(() => api('approve_login', { url: result.text, key }), () => {
      if (revision !== state.accountRevision || state.locked) return;
      toast(t('Device signed in.')); if (done) done();
    });
  }, 'primary');
}
function scanQRWithCamera() {
  keepUnlocked(180);
  const params = new URLSearchParams(location.search);
  const origin = params.get('platform') === 'iOS' && params.get('window') === '1'
    ? { window_peer: Number(params.get('chat')), window_account: params.get('account') } : {};
  return api('scan_qr', origin);
}
function scanLogin(done) {
  const revision = state.accountRevision;
  attempt(scanQRWithCamera, result => {
    if (revision === state.accountRevision && !state.locked) approveScanned(result, done);
  });
}
async function pickOnePhoto() {
  const revision = state.accountRevision;
  const current = () => revision === state.accountRevision && !state.locked;
  keepUnlocked(120);
  const accept = files => {
    const keep = current() ? files.slice(0, 1) : [];
    const discarded = files.slice(keep.length);
    if (discarded.length) api('discard_files', {keys: discarded.map(file => file.key)}).catch(() => {});
    return keep[0] || null;
  };
  if (PLATFORM === 'Android') return accept(await api('pick_files', {kind: 'gallery'}));
  return new Promise((resolve, reject) => {
    const input = h('input', {type: 'file', accept: 'image/*', hidden: true});
    input.addEventListener('cancel', () => {input.remove(); resolve(null);}, {once: true});
    input.addEventListener('change', async () => {
      const file = input.files[0]; input.remove();
      if (!file || !current()) return resolve(null);
      try {
        const response = await fetch('/upload?' + resourceAuth() + '&name=' + encodeURIComponent(file.name),
          {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: file});
        if (!response.ok) throw new Error('HTTP ' + response.status);
        resolve(accept([(await response.json()).result]));
      } catch (error) { reject(error); }
    }, {once: true});
    document.body.append(input); input.click();
  });
}

async function scanLoginPhoto(done) {
  const revision = state.accountRevision;
  try {
    const file = await pickOnePhoto();
    if (!file) return;
    const result = await api('scan_qr_photo', { key: file.key });
    if (revision !== state.accountRevision || state.locked) return;
    if (!result.text) { toast(t('No QR code found in this photo.'), 'error'); return; }
    approveScanned(result, done);
  } catch (error) { toast(error.message, 'error'); }
}

// Settings in sections, as on the desktop (Settings › category list).
// The reaction of a double tap on a message (desktop: quick reaction), standard
// or custom emoji; also Telegram's default reaction for the official apps.
function defaultReactionSetting() {
  const value = String((state.settings && state.settings.quick_reaction) || '👍');
  const shown = reactionEmoji(value);
  return h('div', { class: 'setting' }, h('span', {}, t('Default reaction')),
    h('button', { class: 'btn', onclick: chooseDefaultReaction }, shown));
}

async function chooseDefaultReaction() {
  const account = state.account;
  const data = await attempt(() => api('default_reaction_choices'));
  if (!data || account !== state.account) return;
  const choose = (value) => {
    if (state.account !== account) return;
    return attempt(() => api('set_default_reaction', {value, account}), (result) => {
      if (state.account !== account) return;
      state.settings.quick_reaction = result.current;
      closeSheet();
      if (state.view === 'settings') render();
      toast(result.synced ? t('Saved.') : t('Saved.') + ' · ' + t('This device'));
    });
  };
  const layer = document.getElementById('sheet-layer');
  const grid = h('div', { class: 'sticker-grid emoji' }, ...data.standard.map((emoji) =>
    h('button', { class: 'sticker-cell standard-emoji' + (emoji === data.current ? ' on' : ''), onclick: () => choose(emoji) }, emoji)),
    ...data.custom.map((id) => h('button', { class: 'sticker-cell' + (id === data.current ? ' on' : ''), onclick: () => choose(id) }, customEmoji(id, '◆', false))));
  layer.replaceChildren(h('div', { class: 'sheet tall', onclick: (event) => event.stopPropagation() },
    h('h3', {}, t('Default reaction')), grid,
    h('button', { class: 'item', onclick: () => stickerPicker(true, (doc) => choose(String(doc.id))) }, t('Custom emoji') + '…'),
    h('button', { class: 'item', onclick: closeSheet }, t('Cancelar'))));
  activateSheet(layer);
  layer.onclick = closeSheet;
}

// Ajustes › Funciones complejas (desktop: advanced_features.FEATURES), same store.
const MOBILE_FEATURES = [
  ['media_originals', 'Original media in the viewer', 'Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory.'],
  ['native_liquid_glass', 'Native Liquid Glass', 'Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.'],
  ['polls', 'Encuestas y cuestionarios', 'Crear, votar y consultar resultados.'],
  ['checklists', 'Listas de tareas', 'Crear y editar listas compartidas; requiere Premium para crearlas.'],
  ['contacts', 'Compartir contactos', 'Elegir los datos de contacto que se enviarán.'],
  ['articles', 'Artículos', 'Crear y abrir publicaciones largas.'],
  ['stars_gifts', 'Estrellas y regalos', 'Catálogo, regalos, reacciones de pago y enlaces oficiales de compra.'],
  ['links', 'Enlaces, menciones y etiquetas', 'Abrir enlaces de Telegram, perfiles y búsquedas de hashtags.'],
  ['stories', 'Historias y publicaciones del perfil', 'Consultar y publicar historias sólo al abrir su sección.'],
  ['chat_translation', 'Traducción de chats', 'Traducir el historial del chat seleccionado con Telegram Premium.'],
  ['call_history', 'Registro de llamadas', 'Consultar el historial de llamadas al abrir su pestaña.'],
  ['calls', 'Calls and video', 'Enable calls in Complex features. Microphone and camera start only when you call or answer.'],
  ['chat_list_activity', 'Activity in the chat list', 'Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter.'],
  ['contact_list_details', 'Contact list details', 'Shows profile photo, activity status and Premium emoji status in the contact list.'],
  // 3.0.0.2, off by default.
  ['keep_loaded', 'Keep more loaded', 'TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory.'],
  ['preload_startup', 'Prepare content at startup', 'Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup.'],
];
function switchSetting(label, enabled, change) {
  return h('div', { class: 'setting' }, h('span', {}, label),
    h('button', { class: 'btn toggle', role: 'switch', 'aria-label': label,
      'aria-checked': String(Boolean(enabled)), onclick: change }, enabled ? 'x' : ' '));
}

// Off unless turned on (the rest are on unless turned off).
const FEATURES_OFF = new Set(['keep_loaded', 'preload_startup', 'media_originals', 'native_liquid_glass']);
function complexFeatures(save) {
  const enabled = (state.settings && state.settings.advanced_features) || {};
  const on = (key) => FEATURES_OFF.has(key) ? enabled[key] === true : enabled[key] !== false;
  return h('div', { class: 'section' }, ...MOBILE_FEATURES.filter(([key]) => key !== 'native_liquid_glass' || PLATFORM === 'iOS').map(([key, label, note]) => h('div', { class: 'setting column' },
    switchSetting(t(label), on(key), () => save({ advanced_features: { [key]: !on(key) } })),
    h('div', { class: 'muted small' }, t(note)))));
}

const SETTINGS_SECTIONS = [['appearance', 'Apariencia'], ['customization', 'Customization'], ['chats', 'Chats'],
  ['notifications', 'Notifications'], ['account', 'Cuenta'], ['premium', 'Telegram Premium'], ['logos', 'App logos'],
  ['accessibility', 'Accessibility'], ['advanced', 'Funciones complejas'], ['data', 'App data']];
function logoSettings() {
  const account = state.account, revision = state.accountRevision;
  const isCurrent = () => state.account === account && state.accountRevision === revision && !state.locked;
  const look = state.appearance;
  const holder = h('div', {class: 'setting column'}, t('Cargando...'));
  const load = async () => {
    const catalogue = state.logoCatalogue || await attempt(() => api('logo_catalogue'));
    if (!catalogue) {
      holder.replaceChildren(button(t('Reintentar'), load));
      return;
    }
    state.logoCatalogue = catalogue;
    if (!holder.isConnected) return;
    const current = look.brand_logo || {};
    const select = (choices, value) => h('select', {onchange: draw}, choices.map(([key, label]) =>
      h('option', {value: key, selected: key === value}, label)));
    const paletteLabels = {default: t('Default'), light: t('Light'), orange: t('Orange'),
      blue: t('Blue'), red: t('Red'), pink: t('Pink'), monochrome: t('Monochrome')};
    const variant = select(catalogue.variants, current.variant);
    const color = select(catalogue.colors.map(key => [key, paletteLabels[key]]), current.color);
    const theme = select([['dark', t('Oscuro')], ['light', t('Claro')]], current.theme);
    const preview = h('img', {class: 'logo logo-preview', alt: 'TeleGraph'});
    const settings = () => ({variant: variant.value, color: color.value, theme: theme.value});
    function draw() {
      preview.src = brandUrl(settings());
      preview.alt = variant.options[variant.selectedIndex].text;
    }
    holder.replaceChildren(h('h4', {}, 'TeleGraph'), variant, color, theme, preview,
      button(t('Apply'), () => saveLook({brand_logo: settings(), apply_native_logo: TOUCH})),
      h('span', {class: 'muted'}, t('Selected') + ': ' +
        (look.brand_photo ? t('Image') :
          (catalogue.variants.find(([key]) => key === current.variant)?.[1] || 'Tg-Gr') + ' · ' +
          (paletteLabels[current.color] || t('Default')) + ' · ' + t(current.theme === 'light' ? 'Claro' : 'Oscuro'))));
    draw();
  };
  setTimeout(load, 0);
  const photo = async () => {
    if (!isCurrent()) return;
    let key;
    try { key = await pickImage(); } catch (error) { if (isCurrent()) toast(error.message, 'error'); return; }
    if (!key) return;
    if (!isCurrent()) { api('discard_files', {keys: [key]}).catch(() => {}); return; }
    try {
      const result = await api('set_logo_photo', {key, account});
      if (isCurrent()) { state.appearance = result; render(); }
    } catch (error) { if (isCurrent()) toast(error.message, 'error'); }
  };
  const custom = button(t('Custom app icon'), async () => {
    if (!isCurrent() || custom.disabled) return;
    custom.disabled = true;
    try {
      const shown = ['Android', 'iOS'].includes(PLATFORM) &&
        await api('open_home_icons', {account});
      if (shown === false && isCurrent()) openHomeIconEditor(isCurrent);
    } catch (error) {
      if (isCurrent()) toast(t('Unavailable on this device.'), 'error');
    } finally { custom.disabled = false; }
  });
  return [holder, h('div', {class: 'setting'}, custom),
    h('div', {class: 'setting'}, button(t('Image'), photo),
    look.brand_photo ? button(t('Remove'), () => saveLook({brand_photo: ''})) : null)];
}

async function notificationOptions(params = {}) {
  const revision = state.accountRevision;
  const [current, ringtones] = await Promise.all([
    attempt(() => api('notify_preferences', params)),
    api('ringtones').catch(() => []),
  ]);
  if (current && revision === state.accountRevision && !state.locked) return {current, ringtones};
}

async function chatNotifications(chat) {
  const account = state.account;
  const options = await notificationOptions({peer: chat.id});
  if (options) notificationForm(chat.name, chat.id, options.current, account, options.ringtones);
}

function notificationFailureDetails(status, kind = 'error') {
  // Never render an exception message or an arbitrary value from the bridge.
  const causes = {
    permission_denied: 'El sistema no ha autorizado los avisos.',
    permission_not_requested: 'Falta solicitar el permiso de notificaciones.',
    permission_query_failed: 'No se pudo consultar el permiso de notificaciones del sistema.',
    privacy_registration: 'Telegram no confirmó los ajustes de privacidad de los avisos.',
    registration_rejected: 'Telegram no confirmó el registro de este dispositivo.',
    registration_error: 'La activación falló por un error no identificado.',
    TimeoutError: 'No se recibió a tiempo una respuesta a la solicitud.',
    ConnectionError: 'La conexión falló durante la solicitud.',
    ConnectionResetError: 'La conexión falló durante la solicitud.',
    ConnectionAbortedError: 'La conexión falló durante la solicitud.',
    BrokenPipeError: 'La conexión falló durante la solicitud.',
    OSError: 'La conexión falló durante la solicitud.',
    TypeError: 'La app no pudo preparar o procesar la solicitud.',
    ValueError: 'La app no pudo preparar o procesar la solicitud.',
    RuntimeError: 'La app no pudo preparar o procesar la solicitud.',
    RPCError: 'Telegram devolvió un error al procesar la solicitud.',
    BadRequestError: 'Telegram devolvió un error al procesar la solicitud.',
    ServerError: 'Telegram devolvió un error al procesar la solicitud.',
    RpcCallFailError: 'Telegram devolvió un error al procesar la solicitud.',
    TokenInvalidError: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TokenEmptyError: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TokenTypeInvalidError: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TokenWasInvalidatedError: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TOKEN_EMPTY: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TOKEN_INVALID: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TOKEN_TYPE_INVALID: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    TOKEN_WAS_INVALIDATED: 'Telegram rechazó el identificador de notificaciones del dispositivo.',
    AppPushApiKeyMissingError: 'Falta la configuración del proveedor de notificaciones de esta app en Telegram.',
    APP_PUSH_APIKEY_MISSING: 'Falta la configuración del proveedor de notificaciones de esta app en Telegram.',
    AuthKeyUnregisteredError: 'Telegram no pudo validar la sesión de esta cuenta.',
    AuthKeyInvalidError: 'Telegram no pudo validar la sesión de esta cuenta.',
    AuthKeyDuplicatedError: 'Telegram no pudo validar la sesión de esta cuenta.',
    SessionRevokedError: 'Telegram no pudo validar la sesión de esta cuenta.',
    SessionExpiredError: 'Telegram no pudo validar la sesión de esta cuenta.',
    FloodWaitError: 'Telegram ha limitado temporalmente estas solicitudes.',
    FloodPremiumWaitError: 'Telegram ha limitado temporalmente estas solicitudes.',
  };
  const raw = typeof status.error === 'string' ? status.error : '';
  const appleCode = /^APNs_-?\d{1,10}$/.test(raw);
  const code = appleCode || Object.prototype.hasOwnProperty.call(causes, raw) ? raw : null;
  const phases = {
    permission: 'Paso: permiso de notificaciones del sistema.',
    native: status.provider === 'APNs' ? 'Paso: registro del dispositivo con Apple.'
      : 'Paso: registro del dispositivo con el sistema.',
    privacy: 'Paso: privacidad de los avisos en Telegram.',
    telegram: 'Paso: registro con Telegram.',
  };
  const fallback = code?.startsWith('permission_') ? 'permission'
    : code === 'privacy_registration' ? 'privacy' : appleCode ? 'native' : code ? 'telegram' : null;
  const phase = Object.prototype.hasOwnProperty.call(phases, status.phase) ? status.phase : fallback;
  return [
    h('p', {}, t(phases[phase] || 'Paso: activación de las notificaciones.')),
    h('p', {class: kind}, t(appleCode ? 'Apple no pudo registrar el dispositivo para recibir avisos.'
      : code ? causes[code] : 'No hay un código de error disponible para esta comprobación.')),
    code ? h('p', {class: 'muted small'}, t('Código: {code}.', {code})) : null,
  ].filter(Boolean);
}

function checkNotificationStatus() {
  const account = state.account, revision = state.accountRevision;
  const layer = document.getElementById('sheet-layer');
  const result = h('div', {'aria-live': 'polite'});
  const refresh = button(t('Actualizar'), load);
  const panel = h('div', {class: 'sheet form', onclick: event => event.stopPropagation()},
    h('h3', {}, t('Comprobar notificaciones')), result,
    h('p', {class: 'muted small'}, t('Esta comprobación consulta el registro. No envía una notificación de prueba.')),
    h('div', {class: 'actions'}, refresh, button(t('Close'), closeSheet)));
  layer.replaceChildren(panel); activateSheet(layer); layer.onclick = closeSheet;
  async function load() {
    refresh.disabled = true;
    result.replaceChildren(h('p', {}, t('Cargando...')));
    const current = () => currentSheetPanel === panel && state.account === account &&
      state.accountRevision === revision && !state.locked;
    try {
      const status = await api('notification_status');
      if (!current()) return;
      const registered = Number.isInteger(status.registered_accounts) ? status.registered_accounts : 0;
      const connected = Number.isInteger(status.connected_accounts) ? status.connected_accounts : 0;
      const disabled = state.settings.notifications === false || status.state === 'disabled';
      const accepted = status.state === 'registered' && registered > 0 && connected > 0 && registered >= connected;
      const failed = !disabled && ['retrying', 'unavailable'].includes(status.state);
      const text = disabled ? t('Las notificaciones están desactivadas en esta app.')
        : accepted ? t('Telegram ha aceptado el registro de {count} cuenta(s).', {count: registered})
        : status.state === 'retrying' ? t('La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.')
        : connected === 0 ? t('Conecta una cuenta para comprobar el registro de notificaciones.')
        : status.state === 'unavailable' ? t('No se pudo completar la activación de las notificaciones.')
        : t('Esperando a que se complete el registro de notificaciones.');
      result.replaceChildren(h('p', {}, text));
      if (failed) {
        result.append(h('p', {class: 'muted'}, t('Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.',
          {registered, connected})), ...notificationFailureDetails(status));
      }
      const privacyWarning = !disabled && typeof status.privacy_warning === 'string' && status.privacy_warning;
      if (privacyWarning) {
        result.append(h('div', {class: 'notification-warning'},
          h('p', {}, t('Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.')),
          ...notificationFailureDetails({phase: 'privacy', error: privacyWarning}, 'muted')));
      }
      const permission = status.permission || (status.error === 'permission_denied' ? 'denied'
        : status.error === 'permission_not_requested' ? 'not_requested' : 'unknown');
      result.append(h('p', {class: permission === 'denied' ? 'error' : 'muted'},
        permission === 'denied' ? t('Permiso denegado. Activa las notificaciones en Ajustes del sistema.')
        : permission === 'not_requested' ? t('Todavía no se ha concedido permiso para las notificaciones.')
        : permission === 'granted' ? t('Permiso de notificaciones concedido por el sistema.')
        : t('Permiso del sistema: sin comprobar.')));
      if (status.provider === 'APNs' && status.token_received) {
        result.append(h('p', {class: 'muted'}, status.sandbox
          ? t('Entorno de Apple: desarrollo.') : t('Entorno de Apple: distribución.')));
      }
      if (accepted && !disabled && !privacyWarning && permission !== 'denied' && permission !== 'not_requested') {
        result.append(h('p', {class: 'muted'}, t('Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema.')));
      }
    } catch (_) {
      if (current()) result.replaceChildren(h('p', {class: 'error'}, t('No se pudo consultar el estado. Vuelve a intentarlo.')));
    } finally {
      if (current()) refresh.disabled = false;
    }
  }
  load();
}

async function telegramNotifications() {
  const account = state.account;
  const revision = state.accountRevision;
  const options = await notificationOptions();
  if (!options) return;
  const {current, ringtones} = options;
  sheet(t('Telegram settings (synchronized)'), [
    [t('Telegram sounds'), toneLibrary],
    [t('Private chats'), () => notificationForm(t('Private chats'), 'private', current.private, account, ringtones)],
    [t('Groups'), () => notificationForm(t('Groups'), 'groups', current.groups, account, ringtones)],
    [t('Channels'), () => notificationForm(t('Channels'), 'channels', current.channels, account, ringtones)],
    [t('Exceptions'), () => {
      if (account === state.account && revision === state.accountRevision) tgAccountOptions.open('notify_exceptions', ringtones);
    }],
    [t('Reactions'), () => reactionNotifications(account, ringtones)],
    [t('Reset all notifications'), () => confirmThen(t('Reset every notification setting, exceptions included, to Telegram’s defaults?'),
      () => attempt(() => api('notify_reset', { account }), () => toast(t('Saved.'))))],
  ]);
}

function notificationForm(title, target, current, account, ringtones) {
  const revision = state.accountRevision;
  const isCurrent = () => state.account === account && state.accountRevision === revision && !state.locked;
  const custom = h('input', {type: 'datetime-local', 'aria-label': t('Date')});
  const customField = labelled(t('Date'), custom);
  customField.hidden = true;
  const muteOptions = [
    ['keep', current.mute_until > Date.now() / 1000 && current.mute_until < 2147483647
      ? new Date(current.mute_until * 1000).toLocaleString(state.language)
      : current.mute_until >= 2147483647 ? t('Forever') : t('Settings')],
    ['0', t('Activar sonido')], ['3600', t('For 1 hour')], ['86400', t('For 1 day')],
    ['604800', t('For 7 days')], ['forever', t('Forever')], ['date', t('Date')],
  ];
  const mute = h('select', {onchange: () => { customField.hidden = mute.value !== 'date'; }},
    muteOptions.map(([value, text]) => h('option', {value}, text)));
  const rows = [
    ['show_previews', t('Preview'), true],
    ['silent', t('Silent'), false],
    ['stories_muted', t('Mute stories'), false],
    ['stories_hide_sender', t('Hide sender'), false],
  ].map(([key, label, fallback]) => {
    const original = current[key] ?? fallback;
    const [node, input] = check(label, original);
    return {node, input, key, original};
  });
  const sounds = [['sound', t('Sound')], ['stories_sound', t('Stories') + ' · ' + t('Sound')]]
    .map(([key, label]) => {
      const select = notificationSound(current[key], ringtones);
      return {key, select, node: labelled(label, select)};
    });
  let saving = false;
  formSheet(title, [labelled(t('Mute until'), mute), customField,
    ...rows.map(row => row.node), ...sounds.map(sound => sound.node)], t('Guardar'), async () => {
    if (saving || !isCurrent()) return false;
    const changes = Object.fromEntries(rows.filter(row => row.input.checked !== row.original)
      .map(row => [row.key, row.input.checked]));
    for (const {key, select} of sounds) if (select.value) changes[key] = select.value;
    if (mute.value === 'forever') changes.mute_until = 2147483647;
    else if (mute.value === 'date') {
      const stamp = Math.floor(new Date(custom.value).getTime() / 1000);
      if (!Number.isFinite(stamp) || stamp <= Date.now() / 1000 || stamp > 2147483647) {
        toast(t('Invalid date'), 'error');
        return false;
      }
      changes.mute_until = stamp;
    } else if (mute.value !== 'keep') {
      changes.mute_until = Number(mute.value) ? Math.floor(Date.now() / 1000) + Number(mute.value) : 0;
    }
    if (!Object.keys(changes).length) return true;
    saving = true;
    try {
      const result = await attempt(() => api('save_notify_preferences', {target, changes, account}));
      if (!isCurrent()) return false;
      if (result && typeof target === 'number' && 'mute_until' in changes) {
        const chat = state.chats.find(item => item.id === target);
        if (chat) chat.muted = changes.mute_until > 0;
        if (state.open?.peer === target) state.open.chat.muted = changes.mute_until > 0;
        if (state.profile?.id === target) refreshProfile();
        drawChatList();
      }
      return Boolean(result);
    } finally {
      saving = false;
    }
  });
}

function notificationSound(current, ringtones) {
  const label = {none: t('Off'), default: t('Default'), custom: t('Custom')};
  const named = ringtones.find(item => item.id === current);
  return h('select', {},
    h('option', {value: ''}, named ? '♪ ' + named.title : label[current] || t('Settings')),
    current !== 'default' ? h('option', {value: 'default'}, t('Default')) : null,
    current !== 'none' ? h('option', {value: 'none'}, t('Off')) : null,
    // The account's saved Telegram ringtones.
    ...ringtones.filter(item => item.id !== current).map(item => h('option', {value: item.id}, '♪ ' + item.title)));
}

async function reactionNotifications(account, ringtones) {
  const revision = state.accountRevision;
  const current = await attempt(() => api('notify_reactions_and_contacts'));
  if (!current || state.account !== account || revision !== state.accountRevision || state.locked) return;
  const scopes = [['off', t('Off')], ['contacts', t('Contacts only')], ['all', t('Everyone')]];
  const rows = [['messages', t('Messages')], ['stories', t('Stories')], ['poll_votes', t('Polls')]].map(([key, label]) => {
    const select = h('select', {}, scopes.map(([value, name]) =>
      h('option', {value, selected: current.reactions[key] === value}, name)));
    return {key, select, node: labelled(label, select)};
  });
  const [previewLabel, preview] = check(t('Preview'), current.reactions.show_previews);
  const [contactsLabel, contacts] = check(t('Contact joined Telegram'), current.contacts_joining);
  const sound = notificationSound(current.reactions.sound, ringtones);
  let saving = false;
  formSheet(t('Reactions'), [...rows.map(row => row.node), previewLabel, labelled(t('Sound'), sound), contactsLabel],
    t('Guardar'), async () => {
      if (saving || state.account !== account) return false;
      saving = true;
      try {
        const changes = Object.fromEntries(rows.filter(row => row.select.value !== current.reactions[row.key])
          .map(row => [row.key, row.select.value]));
        if (preview.checked !== current.reactions.show_previews) changes.show_previews = preview.checked;
        if (sound.value) changes.sound = sound.value;
        if (Object.keys(changes).length) {
          if (!await attempt(() => api('save_notify_reactions', {changes, account}))) return false;
          Object.assign(current.reactions, changes);
        }
        return contacts.checked === current.contacts_joining ||
          Boolean(await attempt(() => api('save_notify_contacts', {enabled: contacts.checked, account})));
      } finally {
        saving = false;
      }
    });
}

function editDisplayName() {
  const account = state.account, revision = state.accountRevision;
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  promptThen(t('Nombre visible de la app'), {value: state.settings?.app_display_name || '', placeholder: 'TeleGraph', maxlength: 64}, async value => {
    if (!current()) return false;
    const result = await attempt(() => api('settings', {values: {app_display_name: value.trim()}}));
    if (!result || !current()) return false;
    state.settings = result;
    applySettings();
    render();
  });
}

async function chooseSiriChats() {
  const account = state.account;
  const chats = await attempt(() => api('siri_chats', {account}));
  if (!chats || account !== state.account) return;
  const selected = new Set(chats.filter(chat => chat.selected).map(chat => chat.id));
  const search = h('input', {type: 'search', placeholder: t('Buscar'), 'aria-label': t('Buscar')});
  const list = h('div', {});
  const draw = () => {
    const query = search.value.trim().toLocaleLowerCase();
    list.replaceChildren(...chats.filter(chat => searchText(chat.name).includes(searchText(query))).map(chat => {
      const [row, checkbox] = check(chat.name, selected.has(chat.id));
      checkbox.onchange = () => checkbox.checked ? selected.add(chat.id) : selected.delete(chat.id);
      return row;
    }));
  };
  search.oninput = draw;
  draw();
  const controls = bulkButtons(() => { chats.forEach(chat => selected.add(chat.id)); draw(); }, () => { selected.clear(); draw(); });
  formSheet(t('Nombres de chats para Siri'), [
    h('p', {}, t('Siri podrá usar los nombres de los chats que selecciones en esta cuenta.')), search, controls, list,
  ], t('Guardar'), async () => {
    if (state.account !== account || state.locked) return false;
    return Boolean(await attempt(() => api('siri_chats', {account, peers: [...selected]})));
  });
}

function openNotificationHistory() {
  const account = state.account, revision = state.accountRevision;
  const labels = {received: 'Received', duplicate: 'Duplicate suppressed', suppressed: 'Not shown',
    in_app: 'Shown in app', submitted: 'Submitted to system', failed: 'Delivery failed'};
  attempt(() => api('notification_history', {account}), rows => {
    if (state.account !== account || state.accountRevision !== revision || state.locked) return;
    historySheet({
      title: t('Historial de notificaciones'), rows, empty: t('No hay notificaciones recientes.'),
      current: () => state.account === account && state.accountRevision === revision && !state.locked,
      reopen: openNotificationHistory,
      render: r => h('div', {class: 'body'},
        h('div', {class: 'name'}, t(labels[r.phase] || r.phase) + ' · ' + (r.source || '')),
        h('div', {class: 'preview'}, [new Date((r.stamp || 0) * 1000).toLocaleString(), r.content].filter(Boolean).join(' · '))),
      remove: ids => api('notification_history_delete', {ids, account}),
      removeRange: range => api('notification_history_delete_range', {account, ...range}),
      clear: () => api('notification_history_clear', {account}),
    });
  });
}

// 3.5.1: both histories share the same tools: delete one entry, select several
// and delete them at once, delete a period (presets or two dates) or everything.
// Saved files are never touched: only the history entries go.
function historySheet({title, rows, empty, current, reopen, render, extra, remove, removeRange, clear}) {
  let selecting = false;
  const chosen = new Set();
  const list = h('div', {class: 'history-list'});
  const run = async (work) => {
    if (!current()) return;
    const done = await attempt(work);
    if (done !== undefined && current()) reopen();
  };
  const selectButton = button(t('Select'), () => { selecting = !selecting; chosen.clear(); draw(); });
  const deleteChosen = button(t('Delete selected'), () => { if (chosen.size) run(() => remove([...chosen])); }, 'danger');
  const ready = () => { deleteChosen.disabled = !chosen.size; };
  function draw() {
    selectButton.textContent = selecting ? t('Cancel') : t('Select');
    deleteChosen.hidden = !selecting;
    ready();
    list.replaceChildren(...(rows.length ? rows.map(r => {
      let box = null;
      if (selecting && r.id != null) {
        box = h('input', {type: 'checkbox', class: 'history-check', 'aria-label': t('Select'), onchange: e => {
          if (e.target.checked) chosen.add(r.id); else chosen.delete(r.id);
          ready();
        }});
        box.checked = chosen.has(r.id);
      }
      return h('div', {class: 'row history-row' + (selecting ? ' selecting' : '')}, box, render(r),
        selecting ? null : extra?.(r),
        selecting || r.id == null ? null : h('button', {class: 'btn danger', type: 'button',
          onclick: () => run(() => remove([r.id]))}, t('Delete')));
    }) : [h('div', {class: 'empty'}, empty)]));
  }
  draw();
  const tools = rows.length ? h('div', {class: 'history-tools'}, selectButton, deleteChosen,
    button(t('Delete by period…'), () => historyPeriodSheet(range => run(() => removeRange(range))))) : null;
  formSheet(title, [tools, list], t('Clear history'), () => {
    confirmThen(t('Delete the whole history?'), () => run(clear));
    return false;
  });
}

function historyPeriodSheet(apply) {
  const pad = n => String(n).padStart(2, '0');
  const now = new Date();
  const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  const from = h('input', {type: 'date', value: today, max: today});
  const to = h('input', {type: 'date', value: today, max: today});
  const dates = h('div', {class: 'history-dates'}, labelled(t('From'), from), labelled(t('To'), to));
  dates.hidden = true;
  const presets = [['hour', 'Last hour'], ['day', 'Last 24 hours'], ['week', 'Last 7 days'],
    ['month', 'Last 4 weeks'], ['all', 'All time'], ['range', 'Between two dates']];
  const choice = h('select', {onchange: () => { dates.hidden = choice.value !== 'range'; }},
    presets.map(([value, label]) => h('option', {value}, t(label))));
  // Whole local days, both included: from the first day's midnight to the
  // instant before the midnight that follows the last one.
  const day = (text, after) => {
    const [y, m, d] = (text || today).split('-').map(Number);
    return new Date(y, m - 1, d + (after ? 1 : 0)).getTime() / 1000;
  };
  formSheet(t('Delete by period'), [labelled(t('Delete by period'), choice), dates], t('Delete'), () => {
    let range = {period: choice.value};
    if (choice.value === 'range') {
      let [first, last] = [from.value || today, to.value || today];
      if (first > last) [first, last] = [last, first];
      range = {start: day(first), end: day(last, true) - 0.001};
    }
    confirmThen(t('Delete the entries of this period? Saved files are kept.'), () => apply(range));
    return false;
  });
}

// 3.5.1: from the history, reach a download wherever it is: the copy the user
// saved (gallery or a folder), the file still in the app (managed in Downloads),
// or, if neither remains, its message and a new download.
function goToDownload(r, account, revision) {
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  if (!current()) return;
  const items = [];
  if (r.located) {
    const label = r.saved === 'save_gallery' ? (PLATFORM === 'iOS' ? 'Abrir Fotos' : 'Abrir en la galería')
      : (PLATFORM === 'iOS' ? 'Abrir la app Archivos' : 'Abrir la copia guardada');
    items.push([t(label), async () => {
      if (!current()) return;
      keepUnlocked(120);
      let opened = false;
      try { opened = (await api('download_history_locate', {row: r.id, account})).opened; } catch (_) {}
      if (current() && !opened) toast(t('La copia guardada ya no está disponible.'), 'error');
    }]);
  }
  if (r.available) items.push([t('Gestionar en Descargas'), () => { if (current()) downloads.focus(r.job); }]);
  items.push([t('Ir al mensaje'), async () => {
    if (!current()) return;
    if (!state.open || state.open.peer !== r.peer) await openChat(r.peer, true);
    if (current()) jumpTo(r.message_id);
  }]);
  if (!r.available) items.push([t('Descargar de nuevo'), () => {
    if (current()) downloads.start({id: r.message_id, filename: r.name}, r.peer);
  }]);
  sheet(r.name || t('File'), items);
}

function openDownloadHistory() {
  const account = state.account, revision = state.accountRevision;
  const states = {ready: 'Descarga completada', failed: 'Descarga fallida', cancelled: 'Descarga cancelada'};
  attempt(() => api('download_history', {account}), rows => {
    if (state.account !== account || state.accountRevision !== revision || state.locked) return;
    historySheet({
      title: t('Historial de descargas'), rows, empty: t('No hay descargas.'),
      current: () => state.account === account && state.accountRevision === revision && !state.locked,
      reopen: openDownloadHistory,
      render: r => h('div', {class: 'body'},
        h('div', {class: 'name', dir: 'auto'}, r.name || t('File')),
        // Date and size of each download (3.5.1).
        h('div', {class: 'preview'}, [t(states[r.state] || r.state), r.total ? humanSize(r.total) : '',
          new Date((r.stamp || 0) * 1000).toLocaleString()].filter(Boolean).join(' · '))),
      extra: r => h('button', {class: 'btn', type: 'button', onclick: () => goToDownload(r, account, revision)}, t('Ir a la descarga')),
      remove: rows => api('download_history_delete', {rows, account}),
      removeRange: range => api('download_history_delete_range', {account, ...range}),
      clear: () => api('download_history_clear', {account}),
    });
  });
}

// 4.0 «Diseños» (designs.py): the whole interface is a design. «Web» is this page; «Clásico» and
// «Moderno» are the native interfaces (SwiftUI on iOS, Compose on Android), so they appear only
// where the app shell can show them. Later the designs people make join this list.
// The native design Settings were opened from (design_settings), or null.
function designVisit(result) {
  state.designChoices = availableDesigns(result);
  const visiting = result && result.visiting ? (result.designs || []).find(design => design.id === result.current) || null : null;
  const was = state.designVisit || null;
  state.designVisit = visiting;
  // Phase 3n: the section the native design asked for (one it does not draw yet); Personalization by default.
  if (visiting && !was) go('settings', {settingsTab: SETTINGS_SECTIONS.some(([key]) => key === result.tab) ? result.tab : 'customization'});
  else if (!!was !== !!visiting) render();
}
function designReturnButton() {
  return h('button', {class: 'btn', onclick: () => attempt(() => api('design_return'), designVisit)},
    '< ' + t(state.designVisit.name));
}
// 4.0: the first time the app opens (welcome_pending), each design with a preview drawn in the
// person's palette, and the language; «Continuar» uses the design (native ones swap the window).
function welcomeView() {
  const welcome = state.welcome;
  const designs = welcome.designs.filter(design => design.available);
  const chosen = designs.find(design => design.id === welcome.choice) || designs[0];
  const languages = h('select', {'aria-label': t('Idioma'), onchange: event => {
    const language = event.target.value;
    attempt(() => api('settings', {values: {language}}), async result => {
      state.settings = result; applySettings();
      await resync(); render();
    });
  }}, (state.languages || [[state.language, state.language]]).map(([code, name]) =>
    h('option', {value: code, selected: code === state.language}, name)));
  // «Tema»: the previews below repaint at once in the chosen palette.
  const theme = h('select', {'aria-label': t('Tema'), onchange: event => {
    const value = event.target.value;
    attempt(() => api('settings', {values: {theme: value}}), result => { state.settings = result; applySettings(); render(); });
  }}, [['dark', t('Oscuro')], ['light', t('Claro')], ['system', t('Sistema')]].map(([value, text]) =>
    h('option', {value, selected: (state.settings?.theme || 'dark') === value}, text)));
  if (!state.languages) {
    const language = state.language;
    api('languages').then(list => {
      if (language !== state.language) return;
      state.languages = list;
      if (state.welcome) render();
    }).catch(() => {});
  }
  const choices = h('div', {class: 'design-choices', role: 'radiogroup', 'aria-label': t('Diseños')}, designs.map(design =>
    h('button', {class: 'design-choice', role: 'radio', 'aria-checked': String(design === chosen), 'aria-label': t(design.name),
      onclick: () => { welcome.choice = design.id; render(); }},
      designPreview(design.id), h('span', {class: 'design-name'}, t(design.name)))));
  return [h('div', {class: 'center welcome'}, logo(),
    h('h2', {}, t('Elige tu diseño')),
    h('div', {class: 'setting welcome-language'}, h('span', {}, t('Idioma')), languages),
    h('div', {class: 'setting welcome-language'}, h('span', {}, t('Tema')), theme),
    choices,
    h('p', {class: 'muted small design-note'}, chosen.note ? t(chosen.note) : ''),
    button(t('Continuar'), () => attempt(() => api('welcome', {design: chosen.id}), () => {
      state.welcome = null; render();
    }), 'primary'),
    h('p', {class: 'muted small'}, t('Puedes cambiarlo cuando quieras en Ajustes.')))];
}
// A small phone showing a design's chat list in the current palette: placeholder lines instead of
// words, so it reads the same in every language.
function designPreview(id) {
  const lines = (...widths) => widths.map((width, index) => h('i', {class: index ? 'line' : 'line strong', style: `width:${width}%`}));
  const rows = [[62, 80, 2], [48, 70, 0], [70, 56, 14], [40, 66, 0], [56, 74, 0]].map(([name, text, count], index) =>
    h('div', {class: 'p-row'},
      h('i', {class: 'p-avatar', style: `background:linear-gradient(${avatarColors[(index * 3 + 1) % 7].join(',')})`}),
      h('div', {class: 'p-body'}, ...lines(name, text)),
      count ? h('i', {class: 'p-badge'}) : null));
  const brand = state.settings?.app_display_name || 'TeleGraph';
  const bars = {
    web: [h('div', {class: 'p-bar'}, h('b', {}, brand), h('span', {class: 'p-dot'}), h('span', {class: 'p-btn'}, '[≡]')),
      h('div', {class: 'p-search'}), h('div', {class: 'p-tabs'}, h('i', {class: 'line strong', style: 'width:28%'}), h('i', {class: 'line', style: 'width:22%'}))],
    classic: [h('div', {class: 'p-bar'}, h('span', {class: 'p-btn boxed'}, '<'), h('b', {}, brand), h('span', {class: 'p-btn boxed'}, '≡')),
      h('div', {class: 'p-search'}), h('div', {class: 'p-tabs'}, h('i', {class: 'p-tab'}), h('i', {class: 'line', style: 'width:22%'}))],
    modern: [h('div', {class: 'p-bar'}, h('span', {class: 'p-pill'}), h('span', {class: 'p-pill round'})),
      h('b', {class: 'p-title'}, brand), h('div', {class: 'p-search'}), h('div', {class: 'p-tabs'}, h('i', {class: 'line strong', style: 'width:28%'}), h('i', {class: 'line', style: 'width:22%'}))],
  };
  return h('div', {class: `design-preview p-${id}`, 'aria-hidden': 'true'}, ...(bars[id] || bars.web), h('div', {class: 'p-list'}, rows),
    id === 'web' ? null : h('span', {class: 'p-fab'}, '✎'));
}
// Personalization only the native designs can offer (native_ui.NATIVE_OPTIONS).
function nativeOptionsSection() {
  const options = (state.appearance || {}).native || {};
  const saveNative = values => saveLook({native: values});
  const choice = (key, label, choices) => h('label', {class: 'setting'}, h('span', {}, label),
    h('select', {'aria-label': label, onchange: e => saveNative({[key]: e.target.value})},
      choices.map(([value, text]) => h('option', {value, selected: (options[key] ?? choices[0][0]) === value}, text))));
  const flag = (key, label) => switchSetting(label, options[key] !== false, () => saveNative({[key]: options[key] === false}));
  return h('div', {class: 'section'}, h('h4', {}, t('Opciones de los diseños Clásico y Moderno')),
    choice('material', t('Material de barras y menús'), [['solid', t('Opaco')], ['translucent', t('Translúcido')]]),
    choice('motion', t('Velocidad de los movimientos'), [['normal', t('Normal')], ['fast', t('Rápida')], ['gentle', t('Suave')]]),
    flag('haptics', t('Vibración')), flag('floating_button', t('Botón flotante')),
    h('div', {class: 'muted small'}, t('Solo en los diseños Clásico y Moderno. Todos los demás ajustes de apariencia y personalización se aplican a todos los diseños.')));
}
function designsSection() {
  const title = h('h4', {}, t('Diseños'));
  const holder = h('div', {class: 'section'}, title, h('div', {class: 'muted small'}, t('Cargando...')));
  const draw = result => {
    state.designChoices = availableDesigns(result);
    holder.replaceChildren(title, ...state.designChoices.map(design => {
      const chosen = design.id === result.current;
      return h('div', {class: 'setting column'},
        h('button', {class: 'btn', 'aria-pressed': String(chosen),
          onclick: () => chosen && !state.designVisit || attempt(() => api('design', {design: design.id}), result => { designVisit(result); draw(result); })},
          (chosen ? '[x] ' : '[ ] ') + t(design.name)),
        design.note ? h('div', {class: 'muted small'}, t(design.note)) : null);
    }), h('div', {class: 'muted small'}, t('Pronto podrás crear, guardar, nombrar y compartir tus propios diseños.')));
  };
  attempt(() => api('designs'), draw);
  return holder;
}
function settingsView() {
  const settings = state.settings;
  const account = state.account, revision = state.accountRevision;
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  const tab = SETTINGS_SECTIONS.some(([key]) => key === state.settingsTab) ? state.settingsTab : 'appearance';
  const save = (values) => attempt(() => api('settings', { values }), async (result) => {
    if (!current()) return;
    const languageChanged = values.language && values.language !== state.language;
    state.settings = result; applySettings();
    if (languageChanged) { await resync(); go('settings'); } else render();
  });
  const toggle = (key, label) => switchSetting(label, settings[key], () => save({ [key]: !settings[key] }));
  const lookToggle = (key, label) => switchSetting(label, (state.appearance || {})[key], () => saveLook({ [key]: !(state.appearance || {})[key] }));
  const select = (key, label, options) => {
    const node = h('select', { 'aria-label': label, onchange: (event) => save({ [key]: isNaN(options[0][0]) ? event.target.value : Number(event.target.value) }) },
      options.map(([value, text]) => h('option', { value, selected: String(settings[key]) === String(value) }, text)));
    return h('div', { class: 'setting' }, h('span', {}, label), node);
  };
  const section = (title, ...children) => h('div', { class: 'section' }, title ? h('h4', {}, title) : null, ...children);
  const note = (text) => h('div', { class: 'muted small' }, text);
  const openSection = key => { state.settingsQuery = ''; state.settingsTab = key; render(); };
  const searchLinks = (key, title, labels) => section(t(title), ...labels.map(label => button(t(label), () => openSection(key))));
  const reset = (scope, label) => button(t(label), () => {
    const account = state.account, revision = state.accountRevision;
    confirmThen(
    t(scope === 'all'
      ? 'Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.'
      : 'Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.'),
    async () => {
      await appearanceWrites;
      if (state.account !== account || state.accountRevision !== revision || state.locked) return;
      await attempt(() => api('reset_settings', {scope, account}), async result => {
        if (state.account !== account || state.accountRevision !== revision) return;
        state.settings = result.settings; state.appearance = result.appearance;
        state.language = result.settings.language;
        if (scope !== 'customization') state.windows.forEach((win, index) => Object.assign(win, defaultGeometry(index)));
        await loadStrings(); applySettings(); render();
      });
    });
  });
  const pages = {
    appearance: () => {
      const languages = h('div', { class: 'setting' }, h('span', {}, t('Idioma')), h('span', { class: 'muted' }, '...'));
      api('languages').then((list) => languages.replaceWith(select('language', t('Idioma'), list)));
      const look = appearanceSection(save);
      return [section(null, languages,
        h('div', {class: 'setting display-name-setting'}, h('span', {}, t('Nombre visible de la app')),
          button(settings.app_display_name || 'TeleGraph', editDisplayName),
          button(t('Restablecer nombre'), () => save({app_display_name: ''}))),
        select('theme', t('Tema'), [['dark', t('Oscuro')], ['light', t('Claro')], ['system', t('Sistema')]]),
        h('div', {class: 'setting effect-setting'}, h('span', {}, t('Tamaño de letra')),
          numericSlider(t('Tamaño de letra'), settings.font_size || 10, settings.font_min || 8, settings.font_max || 40, value => save({font_size: value}))),
        ...look.colors, look.typeface, toggle('bubbles', t('Burbujas')), look.view, look.sections, look.reset), window.tgPresentation?.settings(),
        section(null, reset('appearance', 'Restablecer ajustes de apariencia'))];
    },
    customization: () => {
      const look = appearanceSection(save);
      return [designsSection(), actionMenuSettings(), ['Android', 'iOS'].includes(PLATFORM) ? nativeOptionsSection() : null,
        section(null, button(t('App logos'), () => { state.settingsTab = 'logos'; render(); }),
          ['Android', 'iOS'].includes(PLATFORM) ? lookToggle('native_dialogs', t('Usar más diálogos del sistema')) : null,
          toggle('reduce_animations', t('Disable all animations')),
          note(t('Animated emoji, stickers, transitions and effects stay still, so the app runs smoothly on slower devices. Off by default.'))),
        section(t('Corners'), ...look.corners), section(t('Backgrounds'), ...look.backgrounds), effectsSection(),
        section(null, reset('customization', 'Restablecer ajustes de personalización'))];
    },
    chats: () => [section(null, translationSetting(), translationScopeSetting(), button(t('Folders'), () => folderManager()), button(t('News settings'), tgNews.openNewsSettings), defaultReactionSetting(),
      toggle('bubbles', t('Burbujas')), toggle('ascii_text', t('Mostrar el texto solo en ASCII')),
      toggle('local_pins', t('Unlimited local pins (device only)')),
      toggle('show_seconds', t('Mostrar segundos en la hora')), toggle('animated_emoji', t('Animated emoji')),
      toggle('inline_media', t('Show media previews inside chats')), toggle('photo_previews', t('Previsualizar las fotos')),
      ...(TOUCH ? [h('label',{class:'setting'}, h('span',{},t('Swipe on the chat list')),
        h('select',{'data-chat-swipe':'',onchange:e => saveLook({presentation_changes:{chat_swipe_mode:e.target.value}})},
          [['actions', t('Chat actions')], ['folders', t('Switch folders')],
           ['mixed', t('Mixed') + (PLATFORM === 'Android' ? ' (iOS)' : '')],
           ...(PLATFORM === 'Android' ? [['telegram_android', 'Telegram (Android)']] : [])].map(([value,label]) =>
              h('option',{value,selected: (state.appearance?.presentation?.chat_swipe_mode || 'actions') === value},label))))] : []),
      ...[['swipe_right', 'Al deslizar un chat hacia la derecha'], ['swipe_left', 'Al deslizar un chat hacia la izquierda']]
        .map(([key, title]) => h('label', {class: 'setting'}, h('span', {}, t(title)),
          h('select', {onchange: e => saveLook({[key]: e.target.value})}, swipeOptions.map(([value, label]) =>
            h('option', {value, selected: state.appearance[key] === value}, t(label)))))),
      toggle('offline_copy', t('Guardar una copia para usar sin conexion')))],
    accessibility: () => {
      const p = state.appearance?.presentation || {};
      const change = patch => saveLook({presentation_changes:patch});
      const fields = [
        ['double_tap_ms', t('Double tap interval'), 150, 700, 350, 'ms'],
        ['long_press_ms', t('Long press duration'), 200, 1500, 500, 'ms'],
        ['drag_threshold', t('Drag detection distance'), 2, 48, 12, 'px'],
        ['swipe_threshold', t('Swipe action distance'), 30, 180, 100, '%'],
        ...(TOUCH ? [['edge_width', t('Edge gesture area'), 8, 96, 28, 'px']] : []),
      ];
      return [section(t('Gesture sensitivity'), note(t('Applies to gestures handled by TeleGraph. System controls keep their own settings.')),
        ...fields.map(([key,label,min,max,base,unit]) => h('div',{class:'setting column gesture-setting', 'data-gesture':key},
          h('span',{},label + ' (' + unit + ')'),
          numericSlider(label, p[key] > 0 ? p[key] : base, min, max, value => change({[key]:value})),
          h('button',{class:'btn', 'aria-pressed':String(!(p[key] > 0)), onclick:() => change({[key]:0})},t('App default')))),
        button(t('Reset gestures'), () => change(Object.fromEntries(fields.map(([key]) => [key,0])))))];
    },
    notifications: () => [section(null, toggle('notifications', t('Notificaciones')),
      toggle('notify_preview', t('Preview')),
      toggle('notify_sound', t('Play a sound')),
      toggle('notify_active', t('Notify for the open chat')),
      ['Android', 'iOS'].includes(PLATFORM) ? button(t('Comprobar notificaciones'), checkNotificationStatus) : null,
      button(t('Historial de notificaciones'), openNotificationHistory),
      // 3.5.1: how long the notification and download histories keep entries.
      h('label', {class: 'setting'}, h('span', {}, t('Keep histories')),
        h('select', {onchange: e => save({history_retention_days: Number(e.target.value)})},
          [[1, '1 day'], [7, '7 days'], [30, '30 days'], [90, '90 days'], [365, '1 year'], [0, 'Unlimited']]
            .map(([value, label]) => h('option', {value, selected: (settings.history_retention_days ?? 90) === value}, t(label))))),
      button(t('Telegram settings (synchronized)'), telegramNotifications),
      state.accounts.length > 1 ? button(t('Cuentas'), () => tgAccountOptions.open('account_notifications')) : null,
      ['Android', 'iOS'].includes(PLATFORM) ? lookToggle('keep_connected', t('Keep connected in the background')) : null,
      PLATFORM === 'Android' ? note(t('Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.')) : null)],
    account: (searching = false) => [
      section(t('Telegram tools'),button(t('Telegram tools'),()=>telegramTools()),
        button(t('Blocked users'),()=>telegramTools('privacy')),button(t('Connected websites'),()=>telegramTools('websites')),
        button(t('Close friends'),()=>telegramTools('friends')),button(t('Story albums'),()=>telegramTools('stories'))),
      section('Telegram Business',button(t('Telegram Business'),()=>telegramTools('business')), button(t('Business hours'),()=>businessPanel('hours')),
        button(t('Business location'),()=>businessPanel('location'))),
      searching ? searchLinks('account', 'My profile', ['First name', 'Last name', 'Username', 'Bio']) : myProfileSection(), accountsSection(toggle), lockSection(),
      section(null, button(t('Privacy'), () => tgAccountOptions.open('privacy_rules'))),
      PLATFORM === 'iOS' ? section('Siri', button(t('Nombres de chats para Siri'), chooseSiriChats)) : null],
    premium: (searching = false) => [searching ? searchLinks('premium', 'Telegram Premium', [
      'Emoji status', 'Name color', 'Profile color', 'Privacy', 'Hide read time',
      'Only contacts and Premium users can message me', 'Archive and mute new chats from non-contacts',
      'Automatic translation (Premium)', 'Transcribe audio', 'Custom emoji', 'Custom reactions', 'Read time', 'Show folder tags (Premium)']) : premiumSection()],
    logos: () => [section(null, ...logoSettings())],
    advanced: () => [complexFeatures(save), section(null, lookToggle('watch_own', t('Watch with its own connection')),
      note(t('The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives.')))],
    data: (searching = false) => {
      const cache = h('span', { class: 'muted' }, '');
      if (!searching) api('cache_size').then((size) => { if (current()) cache.textContent = size; }).catch(() => {});
      return [section(null, h('div', { class: 'setting' }, h('span', {}, t('Caché')), cache),
        button(t('Borrar caché'), () => attempt(() => api('clear_cache'), (freed) => { toast(t('Liberado: {size}', { size: freed })); render(); })),
        button(t('Historial de descargas'), openDownloadHistory),
        button(t('Automatic media download'), () => tgAccountOptions.open('auto_download')),
        button(t('Save to Photos'), () => tgAccountOptions.open('auto_save')),
        ...appLifeItems().map(([label, action, kind]) => button(label, action, kind || '')),
        reset('all', 'Restablecer todos los ajustes'),
        button(t('Borrar todos los datos'), () => confirmThen(t('¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.'), () => attempt(() => api('delete_all'))), 'danger')),
        section(t('Acerca de'), h('div', { class: 'muted' }, 'TeleGraph ' + state.version + ' · ' + PLATFORM),
          button(t('Política de privacidad'), () => openUrl('https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md')))];
    },
  };
  const tabs = h('div', {class: 'tabs settings-tabs'}, SETTINGS_SECTIONS.map(([key, label]) =>
    h('button', {class: 'tab' + (key === tab ? ' on' : ''), onclick: () => openSection(key)}, t(label))));
  const scroll = h('div', {class: 'scroll', id: 'settings-scroll'});
  const search = h('input', {type: 'search', 'data-search-scope': 'settings', placeholder: t('Buscar en ajustes'),
    'aria-label': t('Buscar en ajustes'), value: state.settingsQuery || ''});
  const sections = new Map();
  const content = (key, searching = false) => {
    // Index server-backed options by their labels. Searching local settings
    // must not request account/Premium data or recursively measure the cache.
    const indexOnly = searching && ['account', 'premium', 'data'].includes(key);
    const cacheKey = (indexOnly ? 'search:' : '') + key;
    if (!sections.has(cacheKey)) sections.set(cacheKey, pages[key](indexOnly).filter(Boolean));
    return sections.get(cacheKey);
  };
  function filter() {
    const terms = searchText(search.value).split(/\s+/).filter(Boolean);
    state.settingsQuery = search.value;
    tabs.hidden = !!terms.length;
    if (!terms.length) {
      const nodes = content(tab);
      for (const node of nodes) {
        node.hidden = false;
        for (const row of node.children) row.hidden = false;
      }
      scroll.replaceChildren(...nodes);
      return;
    }
    const matches = [];
    for (const [key, label] of SETTINGS_SECTIONS) {
      for (const section of content(key, true)) {
        let hit = false;
        const title = section.querySelector('h4')?.textContent || '';
        for (const row of section.children) {
          if (row.matches('h4')) continue;
          const text = searchText([t(label), title, row.textContent, row.getAttribute('aria-label')].join(' '));
          row.hidden = !terms.every(term => text.includes(term));
          if (!row.hidden) hit = true;
        }
        if (hit) matches.push(section);
      }
    }
    scroll.replaceChildren(...(matches.length ? matches : [h('p', {class: 'empty'}, t('Sin resultados.'))]));
  }
  search.addEventListener('input', filter);
  filter();
  requestAnimationFrame(() => {
    if (!tabs.isConnected || tabs.hidden) return;
    const selected = tabs.querySelector('.on');
    if (!selected) return;
    const item = selected.getBoundingClientRect(), strip = tabs.getBoundingClientRect();
    // Only the tab strip should move; scrollIntoView can also pan the iOS page/keyboard.
    tabs.scrollLeft += item.left - strip.left - (strip.width - item.width) / 2;
  });
  return [h('div', {class: 'bar'}, state.designVisit ? designReturnButton() : backButton(), h('div', {class: 'title'}, t('Ajustes')), statusNode()),
    h('div', {class: 'search'}, search), tabs, scroll];
}

function accountsSection(toggle) {
  return h('div', { class: 'section' }, h('h4', {}, t('Cuentas')),
    state.accounts.map((item, index) => h('div', { class: 'account' + (item.current ? ' current' : '') },
      h('span', { class: 'label' }, (item.alias ? item.alias + ' (' + item.label + ')' : item.label || '…') + (item.failure ? ' · ' + item.failure : '')),
      item.current ? null : button(t('Usar'), () => switchAccount(item.key)),
      index ? button('↑', () => { const keys = state.accounts.map((a) => a.key); keys.splice(index - 1, 0, keys.splice(index, 1)[0]);
        attempt(() => api('account.reorder', { keys }), (list) => { state.accounts = list; render(); }); }) : null,
      button(t('Alias'), () => aliasPrompt(item)),
      button(t('Cerrar sesion'), () => confirmThen(t('¿Cerrar la sesion de esta cuenta en este dispositivo?'), () => attempt(() => api('logout', { key: item.key }))), 'danger'))),
    button(t('Añadir cuenta'), async () => { if (await flushOpenDrafts()) await attempt(() => api('account.add')); }),
    button(t('Eliminar mi cuenta de Telegram'), () => sheet(t('Eliminar mi cuenta de Telegram'), [
      [t('Continuar en Telegram para confirmar la eliminación definitiva'), () => openUrl('https://my.telegram.org/auth?to=delete')],
      [t('Cancelar'), closeSheet],
    ])),
    button(t('Devices'), () => go('devices')),
    canScanQR() ? button(t('Scan QR code'), scanContactQR) : null,
    state.accounts.length > 1 ? toggle('ask_account_startup', t('Choose account at startup when several are saved')) : null);
}

// Text and control effects (desktop: Personalization › effects) plus bold, italic,
// strikethrough and capitals for message text.
function effectsSection() {
  const effects = (state.appearance || {}).effects || {};
  const saveEffects = (values) => saveLook({ effects: values });
  const size = (key, label, max) => {
    return h('div', {class: 'setting effect-setting'}, h('span', {}, label),
      numericSlider(label, effects[key] || 0, 0, max * 4, value => saveEffects({[key]: value}), max * 2),
      h('input', { type: 'color', 'aria-label': label + ' · ' + t('Color'), value: effects[key + '_color'] || '#000000', onchange: (event) => saveEffects({ [key + '_color']: event.target.value }) }),
      ['button_border','menu_border'].includes(key) && rampButton('e:'+key+'_color',label,effects[key+'_color'] || '#000000'),
      effects[key + '_color'] ? button('↺', () => saveEffects({ [key + '_color']: '' })) : null);
  };
  const flag = (key, label) => switchSetting(label, effects[key], () => saveEffects({ [key]: !effects[key] }));
  return h('div', { class: 'section' }, h('h4', {}, t('Message text')),
    flag('text_bold', t('Bold')), flag('text_italic', t('Italic')), flag('text_strike', t('Strikethrough')), flag('text_uppercase', t('Capitals')),
    size('text_underline', t('Underline') + ' (px)', 8), size('text_shadow', t('Shadow') + ' (px)', 8), size('text_border', t('Border') + ' (px)', 4),
    h('h4', {}, t('Buttons')), size('button_border', t('Border') + ' (px)', 12), size('button_shadow', t('Shadow') + ' (px)', 12),
    h('h4', {}, t('Panels and controls')), size('menu_border', t('Border') + ' (px)', 12), size('menu_shadow', t('Shadow') + ' (px)', 12),
    h('div', { class: 'muted small' }, t('Zero disables the effect. Empty colors follow the theme. Text outlines and shadows apply to messages; controls keep their native interactions.')));
}

// Telegram Premium: emoji status, name and profile colours, privacy (desktop: profile customization).
function premiumSection() {
  const account = state.account, revision = state.accountRevision;
  const box = h('div', { class: 'section' }, h('h4', {}, t('Telegram Premium')), h('div', { class: 'empty spinner' }, t('Cargando...')));
  const fill = (data) => {
    if (state.account !== account || state.accountRevision !== revision || state.locked) return;
    state.premiumInfo = data;
    const status = data.emoji_status;
    const style = (field, color) => tgAccountStyle.open('style', {field, color, onChange:saved => {
      fill({...state.premiumInfo, name_color:saved.name_style.color, profile_color:saved.profile_style.color});
    }});
    const colorRow = (field, label, options, current) => h('div', { class: 'setting column' }, h('span', {}, label),
      h('div', { class: 'swatches' },
        h('button', { class: 'swatch none' + (current === null || current === undefined ? ' on' : ''), title: t('Default'),
          onclick: () => style(field, null) }, '∅'),
        options.map((option) => h('button', { class: 'swatch' + (current === option.id ? ' on' : ''),
          style: 'background:' + (option.colors.length > 1 ? 'linear-gradient(135deg,' + option.colors.join(',') + ')' : option.colors[0] || 'transparent'),
          title:label + ' · ' + option.id, onclick: () => style(field, option.id) }))));
    const privacy = data.privacy || {};
    const privacyToggle = (key, label) => switchSetting(label, privacy[key], () => attempt(() => api('global_privacy', { changes: { [key]: !privacy[key] } }), fill));
    box.replaceChildren(...[h('h4', {}, t('Telegram Premium')),
      h('div', { class: 'setting' }, h('span', {}, t('Telegram Premium')), h('span', { class: data.premium ? 'value' : 'muted' }, data.premium ? '✓' : '—')),
      data.premium ? null : h('div', { class: 'muted small' }, t('Some of these options need Telegram Premium; Telegram decides what your account can use.')),
      h('div', { class: 'setting' }, h('span', {}, t('Emoji status')),
        status ? emojiStatusBadge(status.id) : h('span', { class: 'muted' }, '—'),
        button(t('Choose'), () => chooseEmojiStatus(fill)),
        status ? button('x', () => attempt(() => api('set_emoji_status', {}), fill)) : null),
      button(t('Diseño del perfil'), () => style()),
      colorRow('name_color', t('Name color'), data.name_colors, data.name_color),
      colorRow('profile_color', t('Profile color'), data.profile_colors, data.profile_color),
      data.privacy ? h('h4', {}, t('Privacy')) : null,
      data.privacy ? privacyToggle('hide_read_marks', t('Hide read time')) : null,
      data.privacy ? privacyToggle('new_noncontact_peers_require_premium', t('Only contacts and Premium users can message me')) : null,
      data.privacy ? privacyToggle('archive_and_mute_new_noncontact_peers', t('Archive and mute new chats from non-contacts')) : null,
      h('h4', {}, t('Included in this app')),
      h('div', { class: 'muted small' }, [t('Automatic translation (Premium)'), t('Transcribe audio'), t('Custom emoji'),
        t('Custom reactions'), t('Read time'), t('Show folder tags (Premium)')].join(' · '))].filter(Boolean));
  };
  attempt(() => api('premium_settings'), fill);
  return box;
}
function chooseEmojiStatus(done) {
  // The custom emoji picker in "choose" mode, then how long.
  stickerPicker(true, (doc) => sheet(t('Emoji status'), [
    [t('Forever'), () => attempt(() => api('set_emoji_status', { id: doc.id }), done)],
    [t('For 1 hour'), () => attempt(() => api('set_emoji_status', { id: doc.id, duration: 3600 }), done)],
    [t('For 8 hours'), () => attempt(() => api('set_emoji_status', { id: doc.id, duration: 8 * 3600 }), done)],
    [t('For 1 day'), () => attempt(() => api('set_emoji_status', { id: doc.id, duration: 86400 }), done)],
    [t('For 7 days'), () => attempt(() => api('set_emoji_status', { id: doc.id, duration: 7 * 86400 }), done)],
  ]));
}

function myProfileSection() {
  const account = state.account, revision = state.accountRevision;
  const current = () => state.account === account && state.accountRevision === revision && !state.locked;
  const section = h('div', { class: 'section' }, h('h4', {}, t('My profile')),
    button(t('QR code'), () => contactQR()), button(t('Add music'), chooseProfileSong));
  const fill = (me) => {
    if (!current()) return;
    const input = (key, label) => h('div', { class: 'field wide' }, h('label', {}, label), h('input', { type: 'text', value: me[key] || '', 'data-key': key }));
    const about = h('div', { class: 'field wide' }, h('label', {}, t('Bio')), h('textarea', { rows: 2, 'data-key': 'about' }, me.about || ''));
    section.append(input('first', t('First name')), input('last', t('Last name')), input('username', t('Username')), about,
      button(t('Save'), () => {
        const values = {};
        for (const node of section.querySelectorAll('[data-key]')) values[node.dataset.key] = node.value;
        attempt(() => api('save_my_profile', values), (saved) => { if (current()) { state.me = saved; toast(t('Saved.')); } });
      }, 'primary'),
      button(t('Edit profile'), () => tgAccountStyle.open()),
      button(t('Diseño del perfil'), () => tgAccountStyle.open('style')));
  };
  if (state.me) fill(state.me);
  else api('my_profile').then((me) => { if (current()) { state.me = me; fill(me); } }, () => {});
  return section;
}

// app lock: PIN (stored as a hash by the core), device authentication, auto-lock
const pinInput = (placeholder) => h('input', { type: 'password', autocomplete: 'new-password', placeholder });
function enableLock() {
  const first = pinInput(t('PIN o contraseña')), again = pinInput(t('Repetir'));
  formSheet(t('Enable app lock'), [first, again,
    h('div', { class: 'muted small' }, t('Remember this password. It is separate from your Telegram password and cannot be recovered.'))],
    t('Enable app lock'), async () => {
      if (first.value !== again.value) { toast(t('The passwords do not match.'), 'error'); return false; }
      const info = await attempt(() => api('lock_set', { pin: first.value }));
      if (!info) return false;
      state.lock = info; state.lock_enabled = true; render();
    });
}
function changeLock() {
  const current = pinInput(t('PIN o contraseña')), first = pinInput('••••'), again = pinInput(t('Repetir'));
  formSheet(t('Change app password'), [current, first, again], t('Save'), async () => {
    if (first.value !== again.value) { toast(t('The passwords do not match.'), 'error'); return false; }
    const info = await attempt(() => api('lock_set', { pin: first.value, current: current.value }));
    if (!info) return false;
    state.lock = info; toast(t('Saved.'));
  });
}
function disableLock() {
  const current = pinInput(t('PIN o contraseña'));
  formSheet(t('Disable app lock'), [current], t('Disable app lock'), async () => {
    const info = await attempt(() => api('lock_remove', { pin: current.value }));
    if (!info) return false;
    state.lock = info; state.lock_enabled = false; render();
  });
}
function lockSection() {
  const lock = state.lock || {};
  const options = (values) => attempt(() => api('lock_options', values), (info) => { state.lock = info; render(); });
  if (!lock.enabled) return h('div', { class: 'section' }, h('h4', {}, t('App lock')), button(t('Enable app lock'), enableLock, 'primary'));
  const delay = h('select', { onchange: (event) => options({ delay: Number(event.target.value) }) },
    [[0, t('Immediately')], [60, t('1 minute')], [300, t('5 minutes')], [3600, t('1 hour')]].map(([value, label]) =>
      h('option', { value, selected: Number(lock.delay || 0) === value }, label)));
  return h('div', { class: 'section' }, h('h4', {}, t('App lock')),
    lock.biometric_available ? switchSetting(t('Use device authentication'), lock.biometric, () => options({ biometric: !lock.biometric })) : null,
    h('div', { class: 'setting' }, h('span', {}, t('Lock after')), delay),
    button(t('Lock now'), async () => {
      await flushOpenDrafts();
      await attempt(() => api('lock_now'), (locked) => { if (locked) EVENTS.lock(true); });
    }),
    button(t('Change app password'), changeLock),
    button(t('Disable app lock'), disableLock, 'danger'));
}

function aliasPrompt(item) {
  promptThen(t('Alias'), { value: item.alias || '', note: t('Nombre visible solo en este dispositivo') }, (value) => {
    attempt(() => api('alias', { key: item.key, alias: value }), (list) => { state.accounts = list; render(); });
  });
}

// -- start ----------------------------------------------------------------------------
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    // The core locks now or after the chosen delay (never for our own pickers).
    flushOpenDrafts();
    api('app_hidden', { keep: state.keepUnlocked }).then((locked) => { if (locked) EVENTS.lock(true); }, () => {});
    return;
  }
  api('app_visible').then((result) => {
    if (result.locked) EVENTS.lock(true);
    else if (state.started) resync().then(openAndroidNotification).catch(() => {});
  }, () => {});
});

function lockView() {
  const input = h('input', { type: 'password', id: 'pin', autocomplete: 'off',
    onkeydown: (event) => { if (event.key === 'Enter') unlock(); } });
  const unlock = () => attempt(() => api('unlock', { pin: input.value }), () => { state.locked = false; resync().then(openAndroidNotification).catch(() => {}); });
  const lock = state.lock || {};
  const device = lock.biometric && lock.biometric_available;
  const useDevice = () => attempt(() => api('unlock_biometric'), () => { state.locked = false; resync().then(openAndroidNotification).catch(() => {}); });
  if (device && !state.bioTried) { state.bioTried = true; setTimeout(useDevice, 350); }
  else setTimeout(() => input.focus(), 50);
  return [h('div', { class: 'center' }, logo(), h('div', { class: 'muted' }, t('Unlock your messages')),
    h('div', { class: 'field' }, h('label', { for: 'pin' }, t('PIN o contraseña')), input),
    button(t('Unlock'), unlock, 'primary'),
    device ? button(t('Use device authentication'), useDevice) : null)];
}

// several accounts: choose which one to open (desktop: startup_accounts.py)
function chooserView() {
  let ask = state.settings.ask_account_startup !== false;
  const askNode = h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: ask, onchange: (event) => { ask = event.target.checked; } }),
    h('span', {}, t('Choose account at startup when several are saved')));
  return [h('div', { class: 'center chooser' }, logo(), h('h3', {}, t('Choose account')),
    h('div', { class: 'accounts-list' }, state.accounts.map((item) => h('button', { class: 'row account-choice', onclick: () =>
      attempt(() => api('choose_account', { key: item.key, ask }), () => { state.stage = 'loading'; render(); }) },
      avatar(item.user_id, item.alias || item.label, '', item.key), h('div', { class: 'body' }, h('div', { class: 'top' }, h('span', { class: 'name' }, item.alias || item.label || '…')),
        item.alias ? h('div', { class: 'bottom' }, h('span', { class: 'preview' }, item.label)) : null)))),
    askNode)];
}
installEdgeBack();
const connectionAlert = document.getElementById('connection-alert');
connectionAlert.onclick = reconnect;
(async function start() {
  listen();
  for (let attemptNumber = 0; attemptNumber < 50; attemptNumber++) {
    try {
      const revision = state.accountRevision;
      const snapshot = await api('state', { locale: navigator.language || '' });
      // A stage or lock event can arrive before this first snapshot.
      if (revision !== state.accountRevision) continue;
      adopt(snapshot);
      await loadStrings();
      break;
    } catch (error) { await new Promise((resolve) => setTimeout(resolve, 200)); }
  }
  history.replaceState({ view: 'chats' }, '');
  if (state.stage === 'ready' && !state.locked && !unavailableWindow()) {
    const account = state.account, revision = state.accountRevision;
    attempt(readChatList, () => {
      if (state.locked || account !== state.account || revision !== state.accountRevision) return;
      if (WINDOW_CHAT === null) restoreWindows();
    });
    if (WINDOW_CHAT === null) refreshCallState();
  }
  // The first time the app opens, the welcome screen with the designs and the language comes first.
  const designs = WINDOW_CHAT === null && ['Android', 'iOS'].includes(PLATFORM) ? await api('designs').catch(() => null) : null;
  if (designs?.welcome && !designs.visiting) state.welcome = {...designs, choice: designs.current};
  state.started = true;
  render();
  if (WINDOW_CHAT === null) api('launch_ready').catch(() => {});
  // Shown from a native design for its Settings (design_settings): open them.
  if (designs) designVisit(designs);
  openAndroidNotification().catch(() => {});
  if (WINDOW_CHAT !== null) {
    document.documentElement.classList.add('system-window');
    if (state.stage === 'ready' && !state.locked && !unavailableWindow()) openChat(WINDOW_CHAT, true);
    // The main app keeps counting this chat as open while the window lives.
    addEventListener('pagehide', () => fetch('/api/close', { method: 'POST', keepalive: true,
      headers: {'content-type': 'application/json', 'x-tg-token': TOKEN, 'x-tg-window-account': WINDOW_ACCOUNT},
      body: JSON.stringify({peer: WINDOW_CHAT, window: true}) }).catch(() => {}));
  }
})();
