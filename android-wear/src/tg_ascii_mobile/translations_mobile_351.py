"""3.5.1: mobile texts that had no translation in any language (settings, downloads, notifications,
topics, Liquid Glass and the history sheets, with «Go to download»). No I/O at import time.

Keys are the English texts the mobile index maps its Spanish keys to (see ``strings.MOBILE``).
``install`` layers them under the existing catalogues: entries already there always win."""
KEYS = tuple("""
Picture in Picture
Picture in Picture is unavailable.
Unlimited local pins (device only)
Move pin up
Move pin down
Monochrome
Message size (px)
Header size (px)
Name size (px)
Preview size (px)
Metadata size (px)
Message line height (%)
Space between messages (px)
Horizontal message padding (px)
Vertical message padding (px)
Minimum button height (px)
Preview lines
Bubble alignment
By sender
All at the start
All at the end
Photos in the chat list
Times in the chat list
Counters in the chat list
Incoming message text
Outgoing message text
Incoming message metadata
Outgoing message metadata
Text and readability
Navigation and controls
Chat list
Messages and bubbles
Interface and message colors
Appearance preview
Example conversation
This preview lets you check the size and lines before returning to your chats.
This is how an incoming message will look with your settings.
And this is how your reply will look.
Example
Zero inherits the general size. Independent sizes do not change your selected typeface.
Bubble backgrounds are changed using the Appearance colors.
Telegram has temporarily limited downloads. Wait before trying again.
Use more system dialogs
Cancelling…
Notification privacy is awaiting confirmation. The app will retry; this does not invalidate registrations already accepted by Telegram.
Queued
Download complete
Download failed
Download cancelled
Opening…
Preparing to share…
Download progress
Retry from the beginning
No downloads.
This file is protected or the account is no longer available.
The download stopped because no response arrived. You can retry it.
The download stopped. Check your connection and try again.
There is not enough space to save the file.
The file is no longer available.
The download could not be completed. You can retry it.
The file could not be opened. You can save or share it.
You can close this panel. Downloads will continue while the app is active.
The download status could not be checked. Try again.
The download could not be started. Check your connection and try again.
This action could not be completed. Try again.
Check notifications
Notification permission granted by the system.
System permission: not checked.
This check reads the registration status. It does not send a test notification.
Notifications are turned off in this app.
Permission denied. Enable notifications in system Settings.
Notification permission has not been granted yet.
Telegram has accepted registration for {count} account(s).
Notification activation is incomplete. The app will retry automatically.
Connect an account to check notification registration.
The system could not enable notifications.
Waiting for notification registration to complete.
Apple environment: development.
Apple environment: distribution.
If alerts do not appear, check notification permission and Focus modes in system Settings.
Could not check the status. Try again.
Notification activation could not be completed.
Accounts registered with Telegram: {registered}. Connected accounts: {connected}.
Step: system notification permission.
Step: device registration with Apple.
Step: device registration with the system.
Step: notification privacy on Telegram.
Step: registration with Telegram.
Step: notification activation.
The system has not authorized notifications.
Notification permission still needs to be requested.
The system notification permission could not be checked.
Telegram did not confirm notification privacy settings.
Telegram did not confirm this device registration.
The request did not receive a response in time.
The connection failed during the request.
The app could not prepare or process the request.
Activation failed because of an unidentified error.
The notification provider configuration for this app is missing in Telegram.
Telegram returned an error while processing the request.
Telegram rejected the device notification identifier.
Telegram could not validate this account session.
Telegram has temporarily limited these requests.
Apple could not register the device for notifications.
No error code is available for this check.
Code: {code}.
Reset
Native Liquid Glass
Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.
Connect to go to the message.
Open in system player
Showing a preview. Retry to load the selected quality.
Media type
Photo quality
Reset appearance settings
Reset customization settings
Reset all settings
All settings of this app will be reset on this device. Your accounts, sessions, messages and security lock will be kept. Settings stored in Telegram will not change.
The settings in this section will be reset on this device. Your accounts, sessions, messages and security lock will be kept. Settings stored in Telegram will not change.
Control color
Title and menu decoration
Chat list title
Header action
Interface layout
Control style
Bracketed
Plain
Icons
Navigation
Menu
Bottom tabs
Main navigation
Header alignment
Left
Chat separators
Dashed
Solid
None
Title color
Secondary color
Panel color
Separator color
Counter color
Minimum chat height (px)
List photo size (px)
Separator inset (px)
Title weight
Maximum bubble width (%)
Show online connection status
Sender names in private chats
Bubble borders
Reset interface layout
Zero keeps the usual size. These options only change the appearance on this device.
Share with Apple TV
Open topic
Enable topics
Search topics
New topic
Linked discussion
Disable topics
Choose a topic
Delete topic
Delete this topic and all its messages?
You cannot write in this topic.
Topic name
Organize the group into topics
Organize this group into topics. A basic group will be upgraded to a supergroup.
This topic is closed.
All topics
Show all messages together again
Reopen topic
Close topic
Show General
Hide General
Chat menu
Audio file
Mark as read or unread
Archive or unarchive
Pin or unpin
No action
Search settings
SF Compact (when installed)
Privacy policy
Delete my Telegram account
Continue to Telegram to confirm permanent deletion
Report message
Report sent to Telegram.
Comment
Recent searches
Clear recent searches
Frequent chats
Reset app name
Edited on
Preview photos
Swipe a chat to the left
Swipe a chat to the right
Chat names for Siri
Siri can use the names of the chats you select in this account.
Deselect all
App display name
Incoming bubble color
Outgoing bubble color
Incoming
Outgoing
Album
Use Telegram chat backgrounds when available
No recent notifications.
Clear
History cleared.
Audience
Color / gradient
Restore default
Also in Telegram
Motion
Blur
Rotation
Intensity
Apply to
Save to Files
Save to gallery
Resume
Delete file
Delete the downloaded file? This cannot be undone.
Saved to the gallery.
Go to download
Manage in Downloads
Open Photos
Open in the gallery
Open the Files app
Open the saved copy
The saved copy is no longer available.
Go to message
Download again
""".strip('\n').split('\n'))

_TEXT = {
    'es': """
Imagen dentro de imagen
El sistema no pudo abrir la ventana de vídeo.
Fijados ilimitados solo en este dispositivo
Subir chat fijado
Bajar chat fijado
Monocromo
Tamaño de mensajes (px)
Tamaño de cabecera (px)
Tamaño de nombres (px)
Tamaño de previsualización (px)
Tamaño de metadatos (px)
Interlineado de mensajes (%)
Separación entre mensajes (px)
Relleno horizontal de mensajes (px)
Relleno vertical de mensajes (px)
Altura mínima de botones (px)
Líneas de previsualización
Alineación de burbujas
Según remitente
Todas al inicio
Todas al final
Fotos en la lista de chats
Horas en la lista de chats
Contadores en la lista de chats
Texto de mensajes recibidos
Texto de mensajes enviados
Metadatos de mensajes recibidos
Metadatos de mensajes enviados
Texto y legibilidad
Navegación y controles
Lista de chats
Mensajes y burbujas
Colores de interfaz y mensajes
Vista previa del aspecto
Conversación de ejemplo
Esta previsualización permite comprobar el tamaño y las líneas antes de volver a tus chats.
Así se verá un mensaje recibido con tus ajustes.
Y así se verá tu respuesta.
Ejemplo
Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.
Los fondos de las burbujas se cambian con los colores de Apariencia.
Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.
Usar más diálogos del sistema
Cancelando…
Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.
En cola
Descarga completada
Descarga fallida
Descarga cancelada
Abriendo…
Preparando para compartir…
Progreso de descarga
Reintentar desde el principio
No hay descargas.
Este archivo está protegido o la cuenta ya no está disponible.
La descarga se interrumpió por falta de respuesta. Puedes reintentarla.
La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.
No hay espacio suficiente para guardar el archivo.
El archivo ya no está disponible.
No se pudo completar la descarga. Puedes reintentarla.
No se pudo abrir el archivo. Puedes guardarlo o compartirlo.
Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa.
No se pudo consultar la descarga. Vuelve a intentarlo.
No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.
No se pudo completar esta acción. Vuelve a intentarlo.
Comprobar notificaciones
Permiso de notificaciones concedido por el sistema.
Permiso del sistema: sin comprobar.
Esta comprobación consulta el registro. No envía una notificación de prueba.
Las notificaciones están desactivadas en esta app.
Permiso denegado. Activa las notificaciones en Ajustes del sistema.
Todavía no se ha concedido permiso para las notificaciones.
Telegram ha aceptado el registro de {count} cuenta(s).
La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.
Conecta una cuenta para comprobar el registro de notificaciones.
El sistema no ha podido activar las notificaciones.
Esperando a que se complete el registro de notificaciones.
Entorno de Apple: desarrollo.
Entorno de Apple: distribución.
Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema.
No se pudo consultar el estado. Vuelve a intentarlo.
No se pudo completar la activación de las notificaciones.
Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.
Paso: permiso de notificaciones del sistema.
Paso: registro del dispositivo con Apple.
Paso: registro del dispositivo con el sistema.
Paso: privacidad de los avisos en Telegram.
Paso: registro con Telegram.
Paso: activación de las notificaciones.
El sistema no ha autorizado los avisos.
Falta solicitar el permiso de notificaciones.
No se pudo consultar el permiso de notificaciones del sistema.
Telegram no confirmó los ajustes de privacidad de los avisos.
Telegram no confirmó el registro de este dispositivo.
No se recibió a tiempo una respuesta a la solicitud.
La conexión falló durante la solicitud.
La app no pudo preparar o procesar la solicitud.
La activación falló por un error no identificado.
Falta la configuración del proveedor de notificaciones de esta app en Telegram.
Telegram devolvió un error al procesar la solicitud.
Telegram rechazó el identificador de notificaciones del dispositivo.
Telegram no pudo validar la sesión de esta cuenta.
Telegram ha limitado temporalmente estas solicitudes.
Apple no pudo registrar el dispositivo para recibir avisos.
No hay un código de error disponible para esta comprobación.
Código: {code}.
Restablecer
Liquid Glass nativo
Usar controles de cristal nativos de Apple en iOS 26 o posterior. Respeta Reducir transparencia y Reducir movimiento. Desactivado por defecto.
Conéctate para ir al mensaje.
Abrir en el reproductor del sistema
Se muestra una vista previa. Reintenta para cargar la calidad seleccionada.
Tipo de contenido
Calidad de las fotos
Restablecer ajustes de apariencia
Restablecer ajustes de personalización
Restablecer todos los ajustes
Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.
Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.
Color de controles
Decoración de títulos y menús
Título de la lista de chats
Acción de cabecera
Composición de la interfaz
Estilo de controles
Entre corchetes
Sin corchetes
Iconos
Navegación
Menú
Pestañas inferiores
Navegación principal
Alineación de cabecera
Izquierda
Separadores de chats
Discontinuos
Continuos
Ninguno
Color de títulos
Color secundario
Color de paneles
Color de separadores
Color de contadores
Altura mínima de chats (px)
Tamaño de fotos en la lista (px)
Margen de separadores (px)
Grosor de títulos
Ancho máximo de burbujas (%)
Mostrar estado en línea de la conexión
Nombres de remitentes en chats privados
Bordes de burbujas
Restablecer composición
Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.
Compartir con Apple TV
Abrir tema
Activar temas
Buscar temas
Crear tema
Debate vinculado
Desactivar temas
Elegir tema
Eliminar tema
Eliminar tema y todos sus mensajes
No puedes enviar mensajes a este tema
Nombre del tema
Organizar el grupo por temas
Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo.
Tema cerrado
Todos los temas
Volver a mostrar todos los mensajes juntos
Reabrir tema
Cerrar tema
Mostrar tema
Ocultar tema
Menú del chat
Archivo de audio
Marcar como leído o no leído
Archivar o desarchivar
Fijar o desfijar
Sin acción
Buscar en ajustes
SF Compact (si está instalada)
Política de privacidad
Eliminar mi cuenta de Telegram
Continuar en Telegram para confirmar la eliminación definitiva
Denunciar mensaje
Denuncia enviada a Telegram.
Comentario
Búsquedas recientes
Borrar búsquedas recientes
Chats frecuentes
Restablecer nombre
Editado el
Previsualizar las fotos
Al deslizar un chat hacia la izquierda
Al deslizar un chat hacia la derecha
Nombres de chats para Siri
Siri podrá usar los nombres de los chats que selecciones en esta cuenta.
Desmarcar todos
Nombre visible de la app
Color de burbujas recibidas
Color de burbujas enviadas
Entrante
Saliente
Álbum
Usar los fondos de los chats de Telegram cuando estén disponibles
No hay notificaciones recientes.
Limpiar
Historial borrado.
Audiencia
Color o degradado
Restaurar el fondo predeterminado
También en Telegram
Movimiento
Desenfoque
Rotación
Intensidad
Aplicar en
Guardar en archivos
Guardar en galería
Reanudar
Eliminar archivo
¿Eliminar el archivo descargado? No se puede deshacer.
Guardado en la galería.
Ir a la descarga
Gestionar en Descargas
Abrir Fotos
Abrir en la galería
Abrir la app Archivos
Abrir la copia guardada
La copia guardada ya no está disponible.
Ir al mensaje
Descargar de nuevo
""",
    'ru': """
Картинка в картинке
Режим «Картинка в картинке» недоступен.
Неограниченные локальные закрепления (только на этом устройстве)
Переместить закрепление выше
Переместить закрепление ниже
Монохромный
Размер сообщений (px)
Размер заголовка (px)
Размер имён (px)
Размер превью (px)
Размер метаданных (px)
Межстрочный интервал сообщений (%)
Расстояние между сообщениями (px)
Горизонтальный отступ сообщений (px)
Вертикальный отступ сообщений (px)
Минимальная высота кнопок (px)
Строки превью
Выравнивание пузырей
По отправителю
Все в начале
Все в конце
Фото в списке чатов
Время в списке чатов
Счётчики в списке чатов
Текст входящих сообщений
Текст исходящих сообщений
Метаданные входящих сообщений
Метаданные исходящих сообщений
Текст и удобочитаемость
Навигация и элементы управления
Список чатов
Сообщения и пузыри
Цвета интерфейса и сообщений
Предпросмотр оформления
Пример переписки
Этот предпросмотр позволяет проверить размер и строки, прежде чем вернуться к чатам.
Так будет выглядеть входящее сообщение с вашими настройками.
А так будет выглядеть ваш ответ.
Пример
Ноль наследует общий размер. Независимые размеры не меняют выбранный шрифт.
Фон пузырей меняется цветами в разделе «Оформление».
Telegram временно ограничил загрузки. Подождите, прежде чем пробовать снова.
Использовать больше системных диалогов
Отмена…
Конфиденциальность уведомлений ожидает подтверждения. Приложение повторит попытку; это не отменяет регистрации, уже принятые Telegram.
В очереди
Загрузка завершена
Ошибка загрузки
Загрузка отменена
Открытие…
Подготовка к отправке…
Ход загрузки
Повторить с начала
Загрузок нет.
Файл защищён или аккаунт больше недоступен.
Загрузка прервалась из-за отсутствия ответа. Можно повторить её.
Загрузка прервалась. Проверьте подключение и повторите попытку.
Недостаточно места для сохранения файла.
Файл больше недоступен.
Не удалось завершить загрузку. Можно повторить её.
Не удалось открыть файл. Его можно сохранить или отправить.
Эту панель можно закрыть. Загрузки продолжатся, пока приложение активно.
Не удалось проверить загрузку. Повторите попытку.
Не удалось начать загрузку. Проверьте подключение и повторите попытку.
Не удалось выполнить это действие. Повторите попытку.
Проверить уведомления
Система предоставила разрешение на уведомления.
Системное разрешение: не проверено.
Эта проверка смотрит состояние регистрации. Тестовое уведомление не отправляется.
Уведомления отключены в этом приложении.
Разрешение отклонено. Включите уведомления в системных настройках.
Разрешение на уведомления ещё не предоставлено.
Telegram принял регистрацию аккаунтов: {count}.
Включение уведомлений не завершено. Приложение повторит попытку автоматически.
Подключите аккаунт, чтобы проверить регистрацию уведомлений.
Системе не удалось включить уведомления.
Ожидание завершения регистрации уведомлений.
Среда Apple: разработка.
Среда Apple: распространение.
Если оповещения не появляются, проверьте разрешение на уведомления и режимы фокусирования в системных настройках.
Не удалось проверить состояние. Повторите попытку.
Не удалось завершить включение уведомлений.
Аккаунтов зарегистрировано в Telegram: {registered}. Подключено аккаунтов: {connected}.
Шаг: системное разрешение на уведомления.
Шаг: регистрация устройства в Apple.
Шаг: регистрация устройства в системе.
Шаг: конфиденциальность уведомлений в Telegram.
Шаг: регистрация в Telegram.
Шаг: включение уведомлений.
Система не разрешила оповещения.
Нужно запросить разрешение на уведомления.
Не удалось проверить системное разрешение на уведомления.
Telegram не подтвердил настройки конфиденциальности уведомлений.
Telegram не подтвердил регистрацию этого устройства.
Ответ на запрос не получен вовремя.
Во время запроса произошёл сбой подключения.
Приложению не удалось подготовить или обработать запрос.
Включение не удалось из-за неизвестной ошибки.
В Telegram отсутствует настройка поставщика уведомлений для этого приложения.
Telegram вернул ошибку при обработке запроса.
Telegram отклонил идентификатор уведомлений устройства.
Telegram не смог проверить сеанс этого аккаунта.
Telegram временно ограничил эти запросы.
Apple не удалось зарегистрировать устройство для уведомлений.
Код ошибки для этой проверки недоступен.
Код: {code}.
Сбросить
Нативный Liquid Glass
Использовать нативные стеклянные элементы Apple в iOS 26 и новее. Учитывает «Понижение прозрачности» и «Уменьшение движения». По умолчанию выключено.
Подключитесь, чтобы перейти к сообщению.
Открыть в системном плеере
Показано превью. Повторите попытку, чтобы загрузить выбранное качество.
Тип содержимого
Качество фото
Сбросить настройки оформления
Сбросить настройки персонализации
Сбросить все настройки
Все настройки этого приложения на этом устройстве будут сброшены. Аккаунты, сеансы, сообщения и блокировка сохранятся. Настройки, сохранённые в Telegram, не изменятся.
Настройки этого раздела на этом устройстве будут сброшены. Аккаунты, сеансы, сообщения и блокировка сохранятся. Настройки, сохранённые в Telegram, не изменятся.
Цвет элементов управления
Оформление заголовков и меню
Заголовок списка чатов
Действие в заголовке
Компоновка интерфейса
Стиль элементов управления
В квадратных скобках
Без скобок
Значки
Навигация
Меню
Нижние вкладки
Основная навигация
Выравнивание заголовка
Слева
Разделители чатов
Пунктирные
Сплошные
Нет
Цвет заголовков
Дополнительный цвет
Цвет панелей
Цвет разделителей
Цвет счётчиков
Минимальная высота чатов (px)
Размер фото в списке (px)
Отступ разделителей (px)
Насыщенность заголовков
Максимальная ширина пузырей (%)
Показывать состояние подключения
Имена отправителей в личных чатах
Границы пузырей
Сбросить компоновку
Ноль сохраняет обычный размер. Эти параметры меняют вид только на этом устройстве.
Поделиться с Apple TV
Открыть тему
Включить темы
Искать темы
Новая тема
Связанное обсуждение
Отключить темы
Выберите тему
Удалить тему
Удалить эту тему и все её сообщения?
Вы не можете писать в этой теме.
Название темы
Разделить группу на темы
Разделить эту группу на темы. Обычная группа станет супергруппой.
Эта тема закрыта.
Все темы
Снова показывать все сообщения вместе
Открыть тему снова
Закрыть тему
Показать «Общее»
Скрыть «Общее»
Меню чата
Аудиофайл
Отметить как прочитанное или непрочитанное
Архивировать или разархивировать
Закрепить или открепить
Без действия
Поиск в настройках
SF Compact (если установлен)
Политика конфиденциальности
Удалить мой аккаунт Telegram
Перейти в Telegram, чтобы подтвердить окончательное удаление
Пожаловаться на сообщение
Жалоба отправлена в Telegram.
Комментарий
Недавние поиски
Очистить недавние поиски
Частые чаты
Сбросить название приложения
Изменено
Предпросмотр фото
Смахивание чата влево
Смахивание чата вправо
Названия чатов для Siri
Siri сможет использовать названия чатов, которые вы выберете в этом аккаунте.
Снять все отметки
Отображаемое название приложения
Цвет входящих пузырей
Цвет исходящих пузырей
Входящее
Исходящее
Альбом
Использовать фоны чатов Telegram, когда они доступны
Нет недавних уведомлений.
Очистить
История очищена.
Аудитория
Цвет / градиент
Восстановить по умолчанию
Также в Telegram
Движение
Размытие
Поворот
Интенсивность
Применить к
Сохранить в «Файлы»
Сохранить в галерею
Продолжить
Удалить файл
Удалить загруженный файл? Это действие нельзя отменить.
Сохранено в галерею.
Перейти к загрузке
Управлять в «Загрузках»
Открыть «Фото»
Открыть в галерее
Открыть «Файлы»
Открыть сохранённую копию
Сохранённая копия больше недоступна.
Перейти к сообщению
Скачать снова
""",
    'pl': """
Obraz w obrazie
Obraz w obrazie jest niedostępny.
Nieograniczone przypięcia lokalne (tylko na tym urządzeniu)
Przesuń przypięcie w górę
Przesuń przypięcie w dół
Monochromatyczny
Rozmiar wiadomości (px)
Rozmiar nagłówka (px)
Rozmiar nazw (px)
Rozmiar podglądu (px)
Rozmiar metadanych (px)
Interlinia wiadomości (%)
Odstęp między wiadomościami (px)
Poziomy margines wiadomości (px)
Pionowy margines wiadomości (px)
Minimalna wysokość przycisków (px)
Wiersze podglądu
Wyrównanie dymków
Według nadawcy
Wszystkie na początku
Wszystkie na końcu
Zdjęcia na liście czatów
Godziny na liście czatów
Liczniki na liście czatów
Tekst wiadomości przychodzących
Tekst wiadomości wychodzących
Metadane wiadomości przychodzących
Metadane wiadomości wychodzących
Tekst i czytelność
Nawigacja i elementy sterujące
Lista czatów
Wiadomości i dymki
Kolory interfejsu i wiadomości
Podgląd wyglądu
Przykładowa rozmowa
Ten podgląd pozwala sprawdzić rozmiar i wiersze przed powrotem do czatów.
Tak będzie wyglądać wiadomość przychodząca z Twoimi ustawieniami.
A tak będzie wyglądać Twoja odpowiedź.
Przykład
Zero przejmuje rozmiar ogólny. Niezależne rozmiary nie zmieniają wybranej czcionki.
Tła dymków zmienia się kolorami w sekcji Wygląd.
Telegram tymczasowo ograniczył pobieranie. Odczekaj chwilę przed ponowną próbą.
Używaj więcej okien dialogowych systemu
Anulowanie…
Prywatność powiadomień czeka na potwierdzenie. Aplikacja spróbuje ponownie; nie unieważnia to rejestracji już zaakceptowanych przez Telegram.
W kolejce
Pobieranie zakończone
Pobieranie nie powiodło się
Pobieranie anulowane
Otwieranie…
Przygotowywanie do udostępnienia…
Postęp pobierania
Spróbuj od początku
Brak pobrań.
Ten plik jest chroniony lub konto nie jest już dostępne.
Pobieranie przerwano z powodu braku odpowiedzi. Możesz spróbować ponownie.
Pobieranie przerwano. Sprawdź połączenie i spróbuj ponownie.
Za mało miejsca, aby zapisać plik.
Plik nie jest już dostępny.
Nie udało się dokończyć pobierania. Możesz spróbować ponownie.
Nie udało się otworzyć pliku. Możesz go zapisać lub udostępnić.
Możesz zamknąć ten panel. Pobieranie będzie trwać, dopóki aplikacja jest aktywna.
Nie udało się sprawdzić pobierania. Spróbuj ponownie.
Nie udało się rozpocząć pobierania. Sprawdź połączenie i spróbuj ponownie.
Nie udało się wykonać tej czynności. Spróbuj ponownie.
Sprawdź powiadomienia
System przyznał uprawnienie do powiadomień.
Uprawnienie systemowe: niesprawdzone.
To sprawdzenie odczytuje stan rejestracji. Nie wysyła powiadomienia testowego.
Powiadomienia są wyłączone w tej aplikacji.
Odmowa uprawnienia. Włącz powiadomienia w Ustawieniach systemu.
Uprawnienie do powiadomień nie zostało jeszcze przyznane.
Telegram zaakceptował rejestrację kont: {count}.
Włączanie powiadomień nie zostało ukończone. Aplikacja spróbuje ponownie automatycznie.
Połącz konto, aby sprawdzić rejestrację powiadomień.
System nie mógł włączyć powiadomień.
Oczekiwanie na zakończenie rejestracji powiadomień.
Środowisko Apple: deweloperskie.
Środowisko Apple: dystrybucyjne.
Jeśli alerty się nie pojawiają, sprawdź uprawnienie do powiadomień i tryby skupienia w Ustawieniach systemu.
Nie udało się sprawdzić stanu. Spróbuj ponownie.
Nie udało się ukończyć włączania powiadomień.
Konta zarejestrowane w Telegramie: {registered}. Połączone konta: {connected}.
Krok: systemowe uprawnienie do powiadomień.
Krok: rejestracja urządzenia w Apple.
Krok: rejestracja urządzenia w systemie.
Krok: prywatność powiadomień w Telegramie.
Krok: rejestracja w Telegramie.
Krok: włączanie powiadomień.
System nie zezwolił na powiadomienia.
Trzeba jeszcze poprosić o uprawnienie do powiadomień.
Nie udało się sprawdzić systemowego uprawnienia do powiadomień.
Telegram nie potwierdził ustawień prywatności powiadomień.
Telegram nie potwierdził rejestracji tego urządzenia.
Żądanie nie otrzymało odpowiedzi na czas.
Połączenie nie powiodło się podczas żądania.
Aplikacja nie mogła przygotować ani przetworzyć żądania.
Włączanie nie powiodło się z powodu nieznanego błędu.
W Telegramie brakuje konfiguracji dostawcy powiadomień tej aplikacji.
Telegram zwrócił błąd podczas przetwarzania żądania.
Telegram odrzucił identyfikator powiadomień urządzenia.
Telegram nie mógł zweryfikować sesji tego konta.
Telegram tymczasowo ograniczył te żądania.
Apple nie mogło zarejestrować urządzenia do powiadomień.
Brak kodu błędu dla tego sprawdzenia.
Kod: {code}.
Resetuj
Natywne Liquid Glass
Używaj natywnych szklanych elementów Apple w iOS 26 lub nowszym. Uwzględnia Zmniejsz przezroczystość i Zmniejsz ruch. Domyślnie wyłączone.
Połącz się, aby przejść do wiadomości.
Otwórz w systemowym odtwarzaczu
Wyświetlany jest podgląd. Spróbuj ponownie, aby wczytać wybraną jakość.
Typ zawartości
Jakość zdjęć
Resetuj ustawienia wyglądu
Resetuj ustawienia personalizacji
Resetuj wszystkie ustawienia
Wszystkie ustawienia tej aplikacji zostaną zresetowane na tym urządzeniu. Konta, sesje, wiadomości i blokada zabezpieczeń zostaną zachowane. Ustawienia zapisane w Telegramie się nie zmienią.
Ustawienia tej sekcji zostaną zresetowane na tym urządzeniu. Konta, sesje, wiadomości i blokada zabezpieczeń zostaną zachowane. Ustawienia zapisane w Telegramie się nie zmienią.
Kolor elementów sterujących
Dekoracja tytułów i menu
Tytuł listy czatów
Akcja nagłówka
Układ interfejsu
Styl elementów sterujących
W nawiasach kwadratowych
Bez nawiasów
Ikony
Nawigacja
Menu
Dolne karty
Główna nawigacja
Wyrównanie nagłówka
Do lewej
Separatory czatów
Przerywane
Ciągłe
Brak
Kolor tytułów
Kolor dodatkowy
Kolor paneli
Kolor separatorów
Kolor liczników
Minimalna wysokość czatów (px)
Rozmiar zdjęć na liście (px)
Wcięcie separatorów (px)
Grubość tytułów
Maksymalna szerokość dymków (%)
Pokazuj stan połączenia online
Nazwy nadawców w czatach prywatnych
Obramowania dymków
Resetuj układ
Zero zachowuje zwykły rozmiar. Te opcje zmieniają wygląd tylko na tym urządzeniu.
Udostępnij na Apple TV
Otwórz temat
Włącz tematy
Szukaj tematów
Nowy temat
Powiązana dyskusja
Wyłącz tematy
Wybierz temat
Usuń temat
Usunąć ten temat i wszystkie jego wiadomości?
Nie możesz pisać w tym temacie.
Nazwa tematu
Podziel grupę na tematy
Podziel tę grupę na tematy. Zwykła grupa zostanie przekształcona w supergrupę.
Ten temat jest zamknięty.
Wszystkie tematy
Znów pokazuj wszystkie wiadomości razem
Otwórz temat ponownie
Zamknij temat
Pokaż Ogólne
Ukryj Ogólne
Menu czatu
Plik audio
Oznacz jako przeczytane lub nieprzeczytane
Archiwizuj lub przywróć z archiwum
Przypnij lub odepnij
Brak akcji
Szukaj w ustawieniach
SF Compact (jeśli zainstalowana)
Polityka prywatności
Usuń moje konto Telegram
Przejdź do Telegrama, aby potwierdzić trwałe usunięcie
Zgłoś wiadomość
Zgłoszenie wysłane do Telegrama.
Komentarz
Ostatnie wyszukiwania
Wyczyść ostatnie wyszukiwania
Częste czaty
Przywróć nazwę aplikacji
Edytowano
Podgląd zdjęć
Przesunięcie czatu w lewo
Przesunięcie czatu w prawo
Nazwy czatów dla Siri
Siri będzie mogła używać nazw czatów wybranych na tym koncie.
Odznacz wszystkie
Wyświetlana nazwa aplikacji
Kolor dymków przychodzących
Kolor dymków wychodzących
Przychodzące
Wychodzące
Album
Używaj teł czatów Telegrama, gdy są dostępne
Brak ostatnich powiadomień.
Wyczyść
Historia wyczyszczona.
Odbiorcy
Kolor / gradient
Przywróć domyślne
Także w Telegramie
Ruch
Rozmycie
Obrót
Intensywność
Zastosuj do
Zapisz w Plikach
Zapisz w galerii
Wznów
Usuń plik
Usunąć pobrany plik? Tej operacji nie można cofnąć.
Zapisano w galerii.
Przejdź do pobranego pliku
Zarządzaj w Pobranych
Otwórz Zdjęcia
Otwórz w galerii
Otwórz aplikację Pliki
Otwórz zapisaną kopię
Zapisana kopia nie jest już dostępna.
Przejdź do wiadomości
Pobierz ponownie
""",
    'ca': """
Imatge sobre imatge
La imatge sobre imatge no està disponible.
Fixacions locals il·limitades (només en aquest dispositiu)
Mou la fixació amunt
Mou la fixació avall
Monocrom
Mida dels missatges (px)
Mida de la capçalera (px)
Mida dels noms (px)
Mida de la previsualització (px)
Mida de les metadades (px)
Interlineat dels missatges (%)
Separació entre missatges (px)
Farciment horitzontal dels missatges (px)
Farciment vertical dels missatges (px)
Alçada mínima dels botons (px)
Línies de previsualització
Alineació de les bombolles
Segons el remitent
Totes al principi
Totes al final
Fotos a la llista de xats
Hores a la llista de xats
Comptadors a la llista de xats
Text dels missatges rebuts
Text dels missatges enviats
Metadades dels missatges rebuts
Metadades dels missatges enviats
Text i llegibilitat
Navegació i controls
Llista de xats
Missatges i bombolles
Colors de la interfície i dels missatges
Previsualització de l’aspecte
Conversa d’exemple
Aquesta previsualització permet comprovar la mida i les línies abans de tornar als xats.
Així es veurà un missatge rebut amb la teva configuració.
I així es veurà la teva resposta.
Exemple
Zero hereta la mida general. Les mides independents no canvien la font triada.
Els fons de les bombolles es canvien amb els colors d’Aparença.
Telegram ha limitat temporalment les baixades. Espera abans de tornar-ho a provar.
Fes servir més diàlegs del sistema
S’està cancel·lant…
La privadesa dels avisos està pendent de confirmació. L’app ho tornarà a provar; això no anul·la els registres que Telegram ja ha acceptat.
A la cua
Baixada completada
Ha fallat la baixada
Baixada cancel·lada
S’està obrint…
S’està preparant per compartir…
Progrés de la baixada
Torna-ho a provar des del principi
No hi ha baixades.
Aquest fitxer està protegit o el compte ja no està disponible.
La baixada s’ha interromput per falta de resposta. Pots tornar-ho a provar.
La baixada s’ha interromput. Comprova la connexió i torna-ho a provar.
No hi ha prou espai per desar el fitxer.
El fitxer ja no està disponible.
No s’ha pogut completar la baixada. Pots tornar-ho a provar.
No s’ha pogut obrir el fitxer. Pots desar-lo o compartir-lo.
Pots tancar aquest tauler. Les baixades continuaran mentre l’app estigui activa.
No s’ha pogut consultar la baixada. Torna-ho a provar.
No s’ha pogut iniciar la baixada. Comprova la connexió i torna-ho a provar.
No s’ha pogut completar aquesta acció. Torna-ho a provar.
Comprova les notificacions
El sistema ha concedit el permís de notificacions.
Permís del sistema: sense comprovar.
Aquesta comprovació consulta el registre. No envia cap notificació de prova.
Les notificacions estan desactivades en aquesta app.
Permís denegat. Activa les notificacions a la Configuració del sistema.
Encara no s’ha concedit el permís per a les notificacions.
Telegram ha acceptat el registre de {count} compte(s).
L’activació de les notificacions no s’ha completat. L’app ho tornarà a provar automàticament.
Connecta un compte per comprovar el registre de notificacions.
El sistema no ha pogut activar les notificacions.
S’està esperant que es completi el registre de notificacions.
Entorn d’Apple: desenvolupament.
Entorn d’Apple: distribució.
Si no apareixen avisos, revisa el permís de notificacions i els modes de concentració a la Configuració del sistema.
No s’ha pogut consultar l’estat. Torna-ho a provar.
No s’ha pogut completar l’activació de les notificacions.
Comptes registrats a Telegram: {registered}. Comptes connectats: {connected}.
Pas: permís de notificacions del sistema.
Pas: registre del dispositiu amb Apple.
Pas: registre del dispositiu amb el sistema.
Pas: privadesa dels avisos a Telegram.
Pas: registre amb Telegram.
Pas: activació de les notificacions.
El sistema no ha autoritzat els avisos.
Falta sol·licitar el permís de notificacions.
No s’ha pogut consultar el permís de notificacions del sistema.
Telegram no ha confirmat la configuració de privadesa dels avisos.
Telegram no ha confirmat el registre d’aquest dispositiu.
La sol·licitud no ha rebut resposta a temps.
La connexió ha fallat durant la sol·licitud.
L’app no ha pogut preparar o processar la sol·licitud.
L’activació ha fallat per un error no identificat.
Falta a Telegram la configuració del proveïdor de notificacions d’aquesta app.
Telegram ha retornat un error en processar la sol·licitud.
Telegram ha rebutjat l’identificador de notificacions del dispositiu.
Telegram no ha pogut validar la sessió d’aquest compte.
Telegram ha limitat temporalment aquestes sol·licituds.
Apple no ha pogut registrar el dispositiu per rebre avisos.
No hi ha cap codi d’error disponible per a aquesta comprovació.
Codi: {code}.
Restableix
Liquid Glass natiu
Fes servir els controls de vidre natius d’Apple a l’iOS 26 o posterior. Respecta Reduir la transparència i Reduir el moviment. Desactivat per defecte.
Connecta’t per anar al missatge.
Obre al reproductor del sistema
Es mostra una previsualització. Torna-ho a provar per carregar la qualitat triada.
Tipus de contingut
Qualitat de les fotos
Restableix la configuració de l’aspecte
Restableix la configuració de personalització
Restableix tota la configuració
Es restablirà tota la configuració d’aquesta app en aquest dispositiu. Els teus comptes, sessions, missatges i bloqueig de seguretat es conservaran. La configuració desada a Telegram no canviarà.
Es restablirà la configuració d’aquesta secció en aquest dispositiu. Els teus comptes, sessions, missatges i bloqueig de seguretat es conservaran. La configuració desada a Telegram no canviarà.
Color dels controls
Decoració de títols i menús
Títol de la llista de xats
Acció de la capçalera
Composició de la interfície
Estil dels controls
Entre claudàtors
Sense claudàtors
Icones
Navegació
Menú
Pestanyes inferiors
Navegació principal
Alineació de la capçalera
Esquerra
Separadors de xats
Discontinus
Continus
Cap
Color dels títols
Color secundari
Color dels taulers
Color dels separadors
Color dels comptadors
Alçada mínima dels xats (px)
Mida de les fotos de la llista (px)
Marge dels separadors (px)
Gruix dels títols
Amplada màxima de les bombolles (%)
Mostra l’estat de connexió en línia
Noms dels remitents als xats privats
Vores de les bombolles
Restableix la composició
Zero manté la mida habitual. Aquestes opcions només canvien l’aspecte en aquest dispositiu.
Comparteix amb l’Apple TV
Obre el tema
Activa els temes
Cerca temes
Tema nou
Debat vinculat
Desactiva els temes
Tria un tema
Elimina el tema
Vols eliminar aquest tema i tots els seus missatges?
No pots escriure en aquest tema.
Nom del tema
Organitza el grup per temes
Organitza aquest grup per temes. Un grup bàsic es convertirà en supergrup.
Aquest tema està tancat.
Tots els temes
Torna a mostrar tots els missatges junts
Torna a obrir el tema
Tanca el tema
Mostra General
Amaga General
Menú del xat
Fitxer d’àudio
Marca com a llegit o no llegit
Arxiva o desarxiva
Fixa o deixa de fixar
Cap acció
Cerca a la configuració
SF Compact (si està instal·lada)
Política de privadesa
Elimina el meu compte de Telegram
Continua a Telegram per confirmar l’eliminació definitiva
Denuncia el missatge
Denúncia enviada a Telegram.
Comentari
Cerques recents
Esborra les cerques recents
Xats freqüents
Restableix el nom de l’app
Editat el
Previsualitza les fotos
En lliscar un xat cap a l’esquerra
En lliscar un xat cap a la dreta
Noms de xats per a Siri
Siri podrà fer servir els noms dels xats que seleccionis en aquest compte.
Desmarca-ho tot
Nom visible de l’app
Color de les bombolles rebudes
Color de les bombolles enviades
Entrant
Sortint
Àlbum
Fes servir els fons de xat de Telegram quan estiguin disponibles
No hi ha notificacions recents.
Neteja
Historial esborrat.
Audiència
Color o degradat
Restaura el valor per defecte
També a Telegram
Moviment
Desenfocament
Rotació
Intensitat
Aplica a
Desa a Fitxers
Desa a la galeria
Reprèn
Elimina el fitxer
Vols eliminar el fitxer baixat? No es pot desfer.
Desat a la galeria.
Ves a la baixada
Gestiona a Baixades
Obre Fotos
Obre a la galeria
Obre l'app Fitxers
Obre la còpia desada
La còpia desada ja no està disponible.
Ves al missatge
Torna a baixar
""",
    'uk': """
Картинка в картинці
Режим «Картинка в картинці» недоступний.
Необмежені локальні закріплення (лише на цьому пристрої)
Перемістити закріплення вище
Перемістити закріплення нижче
Монохромний
Розмір повідомлень (px)
Розмір заголовка (px)
Розмір імен (px)
Розмір попереднього перегляду (px)
Розмір метаданих (px)
Міжрядковий інтервал повідомлень (%)
Відстань між повідомленнями (px)
Горизонтальний відступ повідомлень (px)
Вертикальний відступ повідомлень (px)
Мінімальна висота кнопок (px)
Рядки попереднього перегляду
Вирівнювання бульбашок
За відправником
Усі на початку
Усі в кінці
Фото у списку чатів
Час у списку чатів
Лічильники у списку чатів
Текст вхідних повідомлень
Текст вихідних повідомлень
Метадані вхідних повідомлень
Метадані вихідних повідомлень
Текст і читабельність
Навігація й елементи керування
Список чатів
Повідомлення й бульбашки
Кольори інтерфейсу й повідомлень
Попередній перегляд вигляду
Приклад розмови
Цей попередній перегляд дає змогу перевірити розмір і рядки, перш ніж повернутися до чатів.
Так виглядатиме вхідне повідомлення з вашими налаштуваннями.
А так виглядатиме ваша відповідь.
Приклад
Нуль успадковує загальний розмір. Незалежні розміри не змінюють вибраний шрифт.
Фон бульбашок змінюється кольорами в розділі «Вигляд».
Telegram тимчасово обмежив завантаження. Зачекайте, перш ніж спробувати знову.
Використовувати більше системних діалогів
Скасування…
Конфіденційність сповіщень очікує підтвердження. Застосунок спробує ще раз; це не скасовує реєстрацій, які Telegram уже прийняв.
У черзі
Завантаження завершено
Помилка завантаження
Завантаження скасовано
Відкриття…
Підготовка до поширення…
Перебіг завантаження
Повторити з початку
Завантажень немає.
Файл захищений або обліковий запис більше недоступний.
Завантаження перервалося через відсутність відповіді. Його можна повторити.
Завантаження перервалося. Перевірте з’єднання та спробуйте знову.
Недостатньо місця, щоб зберегти файл.
Файл більше недоступний.
Не вдалося завершити завантаження. Його можна повторити.
Не вдалося відкрити файл. Його можна зберегти або поширити.
Цю панель можна закрити. Завантаження триватимуть, поки застосунок активний.
Не вдалося перевірити завантаження. Спробуйте знову.
Не вдалося почати завантаження. Перевірте з’єднання та спробуйте знову.
Не вдалося виконати цю дію. Спробуйте знову.
Перевірити сповіщення
Система надала дозвіл на сповіщення.
Системний дозвіл: не перевірено.
Ця перевірка переглядає стан реєстрації. Тестове сповіщення не надсилається.
Сповіщення вимкнені в цьому застосунку.
Дозвіл відхилено. Увімкніть сповіщення в системних налаштуваннях.
Дозвіл на сповіщення ще не надано.
Telegram прийняв реєстрацію облікових записів: {count}.
Увімкнення сповіщень не завершено. Застосунок автоматично спробує ще раз.
Під’єднайте обліковий запис, щоб перевірити реєстрацію сповіщень.
Системі не вдалося увімкнути сповіщення.
Очікування завершення реєстрації сповіщень.
Середовище Apple: розробка.
Середовище Apple: розповсюдження.
Якщо сповіщення не з’являються, перевірте дозвіл на сповіщення та режими зосередження в системних налаштуваннях.
Не вдалося перевірити стан. Спробуйте знову.
Не вдалося завершити увімкнення сповіщень.
Облікових записів зареєстровано в Telegram: {registered}. Під’єднано облікових записів: {connected}.
Крок: системний дозвіл на сповіщення.
Крок: реєстрація пристрою в Apple.
Крок: реєстрація пристрою в системі.
Крок: конфіденційність сповіщень у Telegram.
Крок: реєстрація в Telegram.
Крок: увімкнення сповіщень.
Система не дозволила сповіщення.
Потрібно запросити дозвіл на сповіщення.
Не вдалося перевірити системний дозвіл на сповіщення.
Telegram не підтвердив налаштування конфіденційності сповіщень.
Telegram не підтвердив реєстрацію цього пристрою.
Відповідь на запит не надійшла вчасно.
Під час запиту стався збій з’єднання.
Застосунку не вдалося підготувати або обробити запит.
Увімкнення не вдалося через невідому помилку.
У Telegram немає налаштування постачальника сповіщень для цього застосунку.
Telegram повернув помилку під час обробки запиту.
Telegram відхилив ідентифікатор сповіщень пристрою.
Telegram не зміг перевірити сеанс цього облікового запису.
Telegram тимчасово обмежив ці запити.
Apple не вдалося зареєструвати пристрій для сповіщень.
Код помилки для цієї перевірки недоступний.
Код: {code}.
Скинути
Нативний Liquid Glass
Використовувати нативні скляні елементи Apple в iOS 26 і новіших. Враховує «Зменшення прозорості» та «Зменшення руху». Типово вимкнено.
Під’єднайтеся, щоб перейти до повідомлення.
Відкрити в системному програвачі
Показано попередній перегляд. Спробуйте знову, щоб завантажити вибрану якість.
Тип вмісту
Якість фото
Скинути налаштування вигляду
Скинути налаштування персоналізації
Скинути всі налаштування
Усі налаштування цього застосунку на цьому пристрої буде скинуто. Облікові записи, сеанси, повідомлення та блокування збережуться. Налаштування, збережені в Telegram, не зміняться.
Налаштування цього розділу на цьому пристрої буде скинуто. Облікові записи, сеанси, повідомлення та блокування збережуться. Налаштування, збережені в Telegram, не зміняться.
Колір елементів керування
Оформлення заголовків і меню
Заголовок списку чатів
Дія в заголовку
Компонування інтерфейсу
Стиль елементів керування
У квадратних дужках
Без дужок
Значки
Навігація
Меню
Нижні вкладки
Основна навігація
Вирівнювання заголовка
Ліворуч
Роздільники чатів
Пунктирні
Суцільні
Немає
Колір заголовків
Додатковий колір
Колір панелей
Колір роздільників
Колір лічильників
Мінімальна висота чатів (px)
Розмір фото у списку (px)
Відступ роздільників (px)
Насиченість заголовків
Максимальна ширина бульбашок (%)
Показувати стан з’єднання
Імена відправників в особистих чатах
Межі бульбашок
Скинути компонування
Нуль зберігає звичайний розмір. Ці параметри змінюють вигляд лише на цьому пристрої.
Поширити на Apple TV
Відкрити тему
Увімкнути теми
Шукати теми
Нова тема
Пов’язане обговорення
Вимкнути теми
Виберіть тему
Видалити тему
Видалити цю тему та всі її повідомлення?
Ви не можете писати в цій темі.
Назва теми
Розділити групу на теми
Розділити цю групу на теми. Звичайна група стане супергрупою.
Ця тема закрита.
Усі теми
Знову показувати всі повідомлення разом
Відкрити тему знову
Закрити тему
Показати «Загальне»
Сховати «Загальне»
Меню чату
Аудіофайл
Позначити як прочитане чи непрочитане
Архівувати чи розархівувати
Закріпити чи відкріпити
Без дії
Пошук у налаштуваннях
SF Compact (якщо встановлено)
Політика конфіденційності
Видалити мій обліковий запис Telegram
Перейти в Telegram, щоб підтвердити остаточне видалення
Поскаржитися на повідомлення
Скаргу надіслано в Telegram.
Коментар
Нещодавні пошуки
Очистити нещодавні пошуки
Часті чати
Скинути назву застосунку
Змінено
Попередній перегляд фото
Гортання чату ліворуч
Гортання чату праворуч
Назви чатів для Siri
Siri зможе використовувати назви чатів, які ви виберете в цьому обліковому записі.
Зняти всі позначки
Відображувана назва застосунку
Колір вхідних бульбашок
Колір вихідних бульбашок
Вхідне
Вихідне
Альбом
Використовувати фони чатів Telegram, коли вони доступні
Немає нещодавніх сповіщень.
Очистити
Історію очищено.
Аудиторія
Колір / градієнт
Відновити типове
Також у Telegram
Рух
Розмиття
Поворот
Інтенсивність
Застосувати до
Зберегти у «Файли»
Зберегти в галерею
Продовжити
Видалити файл
Видалити завантажений файл? Цю дію не можна скасувати.
Збережено в галерею.
Перейти до завантаження
Керувати в «Завантаженнях»
Відкрити «Фото»
Відкрити в галереї
Відкрити «Файли»
Відкрити збережену копію
Збережена копія більше недоступна.
Перейти до повідомлення
Завантажити знову
""",
    'zh-Hans': """
画中画
画中画不可用。
无限本地置顶（仅限此设备）
上移置顶
下移置顶
单色
消息大小 (px)
标题栏大小 (px)
名称大小 (px)
预览大小 (px)
元数据大小 (px)
消息行高 (%)
消息间距 (px)
消息水平内边距 (px)
消息垂直内边距 (px)
按钮最小高度 (px)
预览行数
气泡对齐
按发送者
全部靠前
全部靠后
聊天列表中的照片
聊天列表中的时间
聊天列表中的计数
收到消息的文字
发送消息的文字
收到消息的元数据
发送消息的元数据
文字与可读性
导航与控件
聊天列表
消息与气泡
界面与消息颜色
外观预览
示例对话
通过此预览，你可以在返回聊天前检查大小和行数。
使用你的设置时，收到的消息将如此显示。
你的回复将如此显示。
示例
0 表示沿用总体大小。单独的大小不会更改所选字体。
气泡背景可在“外观”的颜色中更改。
Telegram 暂时限制了下载。请稍候再试。
使用更多系统对话框
正在取消…
通知隐私正在等待确认。应用将重试；这不会使 Telegram 已接受的注册失效。
排队中
下载完成
下载失败
下载已取消
正在打开…
正在准备分享…
下载进度
从头重试
没有下载。
此文件受保护，或该账户已不可用。
下载因未收到响应而中断。你可以重试。
下载已中断。请检查网络连接后重试。
空间不足，无法保存文件。
文件已不可用。
无法完成下载。你可以重试。
无法打开文件。你可以保存或分享它。
你可以关闭此面板。应用处于活动状态时下载会继续。
无法查询下载。请重试。
无法开始下载。请检查网络连接后重试。
无法完成此操作。请重试。
检查通知
系统已授予通知权限。
系统权限：未检查。
此检查仅读取注册状态，不会发送测试通知。
此应用已关闭通知。
权限被拒绝。请在系统设置中开启通知。
尚未授予通知权限。
Telegram 已接受 {count} 个账户的注册。
通知启用尚未完成。应用将自动重试。
请连接一个账户以检查通知注册。
系统无法启用通知。
正在等待通知注册完成。
Apple 环境：开发。
Apple 环境：分发。
如果没有出现提醒，请在系统设置中检查通知权限和专注模式。
无法查询状态。请重试。
无法完成通知启用。
已在 Telegram 注册的账户：{registered}。已连接的账户：{connected}。
步骤：系统通知权限。
步骤：向 Apple 注册设备。
步骤：向系统注册设备。
步骤：Telegram 中的通知隐私。
步骤：向 Telegram 注册。
步骤：启用通知。
系统未授权通知。
仍需请求通知权限。
无法查询系统通知权限。
Telegram 未确认通知隐私设置。
Telegram 未确认此设备的注册。
请求未及时收到响应。
请求过程中连接失败。
应用无法准备或处理该请求。
因未知错误，启用失败。
Telegram 中缺少此应用的通知提供方配置。
Telegram 在处理请求时返回了错误。
Telegram 拒绝了设备的通知标识符。
Telegram 无法验证此账户的会话。
Telegram 暂时限制了这些请求。
Apple 无法为设备注册通知。
此检查没有可用的错误代码。
代码：{code}。
重置
原生 Liquid Glass
在 iOS 26 或更高版本上使用 Apple 原生玻璃控件。遵循“降低透明度”和“减弱动态效果”。默认关闭。
请连接以前往该消息。
在系统播放器中打开
正在显示预览。重试以加载所选画质。
内容类型
照片质量
重置外观设置
重置个性化设置
重置所有设置
将在此设备上重置此应用的所有设置。你的账户、会话、消息和安全锁将被保留。保存在 Telegram 中的设置不会改变。
将在此设备上重置此部分的设置。你的账户、会话、消息和安全锁将被保留。保存在 Telegram 中的设置不会改变。
控件颜色
标题和菜单装饰
聊天列表标题
标题栏操作
界面布局
控件样式
带方括号
无括号
图标
导航
菜单
底部标签页
主导航
标题栏对齐
左对齐
聊天分隔线
虚线
实线
无
标题颜色
次要颜色
面板颜色
分隔线颜色
计数颜色
聊天最小高度 (px)
列表照片大小 (px)
分隔线缩进 (px)
标题字重
气泡最大宽度 (%)
显示连接在线状态
私聊中的发送者名称
气泡边框
重置布局
0 表示保持常规大小。这些选项只会更改此设备上的外观。
分享到 Apple TV
打开话题
启用话题
搜索话题
新建话题
关联讨论
停用话题
选择话题
删除话题
删除此话题及其所有消息？
你无法在此话题中发言。
话题名称
按话题组织群组
按话题组织此群组。普通群组将升级为超级群组。
此话题已关闭。
所有话题
重新将所有消息一起显示
重新打开话题
关闭话题
显示“综合”
隐藏“综合”
聊天菜单
音频文件
标为已读或未读
归档或取消归档
置顶或取消置顶
无操作
搜索设置
SF Compact（如已安装）
隐私政策
删除我的 Telegram 账户
前往 Telegram 确认永久删除
举报消息
举报已发送至 Telegram。
评论
最近搜索
清除最近搜索
常用聊天
重置应用名称
编辑于
预览照片
向左滑动聊天
向右滑动聊天
供 Siri 使用的聊天名称
Siri 可以使用你在此账户中选择的聊天名称。
全部取消选择
应用显示名称
收到气泡颜色
发送气泡颜色
收到
发出
相册
可用时使用 Telegram 聊天背景
没有最近的通知。
清除
历史已清除。
受众
颜色 / 渐变
恢复默认
同时在 Telegram 中
动态
模糊
旋转
强度
应用到
存储到“文件”
保存到相册
继续
删除文件
删除已下载的文件？此操作无法撤销。
已保存到相册。
前往下载项
在“下载”中管理
打开“照片”
在相册中打开
打开“文件”App
打开已保存的副本
已保存的副本不再可用。
前往消息
重新下载
""",
    'ko': """
PIP 모드
PIP 모드를 사용할 수 없습니다.
무제한 로컬 고정(이 기기만)
고정 위로 이동
고정 아래로 이동
흑백
메시지 크기 (px)
헤더 크기 (px)
이름 크기 (px)
미리보기 크기 (px)
메타데이터 크기 (px)
메시지 줄 높이 (%)
메시지 간격 (px)
메시지 가로 여백 (px)
메시지 세로 여백 (px)
버튼 최소 높이 (px)
미리보기 줄 수
말풍선 정렬
보낸 사람에 따라
모두 시작 쪽
모두 끝 쪽
채팅 목록의 사진
채팅 목록의 시간
채팅 목록의 카운터
받은 메시지 텍스트
보낸 메시지 텍스트
받은 메시지 메타데이터
보낸 메시지 메타데이터
텍스트 및 가독성
탐색 및 컨트롤
채팅 목록
메시지 및 말풍선
인터페이스 및 메시지 색상
모양 미리보기
예시 대화
이 미리보기로 채팅으로 돌아가기 전에 크기와 줄 수를 확인할 수 있습니다.
받은 메시지는 현재 설정으로 이렇게 보입니다.
답장은 이렇게 보입니다.
예시
0은 전체 크기를 따릅니다. 개별 크기는 선택한 서체를 바꾸지 않습니다.
말풍선 배경은 모양의 색상에서 바꿉니다.
Telegram이 다운로드를 일시적으로 제한했습니다. 잠시 후 다시 시도하세요.
시스템 대화상자 더 많이 사용
취소하는 중…
알림 개인정보 보호 설정이 확인을 기다리고 있습니다. 앱이 다시 시도하며, Telegram이 이미 승인한 등록은 무효화되지 않습니다.
대기 중
다운로드 완료
다운로드 실패
다운로드 취소됨
여는 중…
공유 준비 중…
다운로드 진행률
처음부터 다시 시도
다운로드가 없습니다.
이 파일은 보호되어 있거나 계정을 더 이상 사용할 수 없습니다.
응답이 없어 다운로드가 중단되었습니다. 다시 시도할 수 있습니다.
다운로드가 중단되었습니다. 연결을 확인하고 다시 시도하세요.
파일을 저장할 공간이 부족합니다.
파일을 더 이상 사용할 수 없습니다.
다운로드를 완료할 수 없습니다. 다시 시도할 수 있습니다.
파일을 열 수 없습니다. 저장하거나 공유할 수 있습니다.
이 패널을 닫아도 됩니다. 앱이 활성 상태인 동안 다운로드는 계속됩니다.
다운로드를 확인할 수 없습니다. 다시 시도하세요.
다운로드를 시작할 수 없습니다. 연결을 확인하고 다시 시도하세요.
이 작업을 완료할 수 없습니다. 다시 시도하세요.
알림 확인
시스템에서 알림 권한을 허용했습니다.
시스템 권한: 확인 안 됨.
이 확인은 등록 상태만 읽습니다. 테스트 알림을 보내지 않습니다.
이 앱의 알림이 꺼져 있습니다.
권한이 거부되었습니다. 시스템 설정에서 알림을 켜세요.
아직 알림 권한이 허용되지 않았습니다.
Telegram이 계정 {count}개의 등록을 승인했습니다.
알림 활성화가 완료되지 않았습니다. 앱이 자동으로 다시 시도합니다.
알림 등록을 확인하려면 계정을 연결하세요.
시스템이 알림을 켤 수 없습니다.
알림 등록이 완료되기를 기다리는 중입니다.
Apple 환경: 개발.
Apple 환경: 배포.
알림이 나타나지 않으면 시스템 설정에서 알림 권한과 집중 모드를 확인하세요.
상태를 확인할 수 없습니다. 다시 시도하세요.
알림 활성화를 완료할 수 없습니다.
Telegram에 등록된 계정: {registered}. 연결된 계정: {connected}.
단계: 시스템 알림 권한.
단계: Apple에 기기 등록.
단계: 시스템에 기기 등록.
단계: Telegram 알림 개인정보 보호.
단계: Telegram에 등록.
단계: 알림 활성화.
시스템이 알림을 허용하지 않았습니다.
아직 알림 권한을 요청해야 합니다.
시스템 알림 권한을 확인할 수 없습니다.
Telegram이 알림 개인정보 보호 설정을 확인하지 않았습니다.
Telegram이 이 기기의 등록을 확인하지 않았습니다.
요청에 대한 응답을 제시간에 받지 못했습니다.
요청 중 연결에 실패했습니다.
앱이 요청을 준비하거나 처리할 수 없습니다.
알 수 없는 오류로 활성화에 실패했습니다.
Telegram에 이 앱의 알림 제공자 구성이 없습니다.
Telegram이 요청을 처리하는 중 오류를 반환했습니다.
Telegram이 기기의 알림 식별자를 거부했습니다.
Telegram이 이 계정의 세션을 검증할 수 없습니다.
Telegram이 이 요청들을 일시적으로 제한했습니다.
Apple이 알림을 위해 기기를 등록할 수 없습니다.
이 확인에 사용할 수 있는 오류 코드가 없습니다.
코드: {code}.
재설정
기본 Liquid Glass
iOS 26 이상에서 Apple의 기본 유리 컨트롤을 사용합니다. 투명도 줄이기와 동작 줄이기 설정을 따릅니다. 기본값은 꺼짐입니다.
메시지로 이동하려면 연결하세요.
시스템 플레이어에서 열기
미리보기를 표시하고 있습니다. 선택한 화질을 불러오려면 다시 시도하세요.
콘텐츠 유형
사진 화질
모양 설정 재설정
사용자화 설정 재설정
모든 설정 재설정
이 기기에서 이 앱의 모든 설정이 재설정됩니다. 계정, 세션, 메시지 및 보안 잠금은 유지됩니다. Telegram에 저장된 설정은 바뀌지 않습니다.
이 기기에서 이 섹션의 설정이 재설정됩니다. 계정, 세션, 메시지 및 보안 잠금은 유지됩니다. Telegram에 저장된 설정은 바뀌지 않습니다.
컨트롤 색상
제목 및 메뉴 장식
채팅 목록 제목
헤더 동작
인터페이스 레이아웃
컨트롤 스타일
대괄호 사용
괄호 없음
아이콘
탐색
메뉴
하단 탭
기본 탐색
헤더 정렬
왼쪽
채팅 구분선
점선
실선
없음
제목 색상
보조 색상
패널 색상
구분선 색상
카운터 색상
채팅 최소 높이 (px)
목록 사진 크기 (px)
구분선 들여쓰기 (px)
제목 굵기
말풍선 최대 너비 (%)
연결 온라인 상태 표시
개인 채팅에서 보낸 사람 이름
말풍선 테두리
레이아웃 재설정
0은 평소 크기를 유지합니다. 이 옵션은 이 기기에서의 모양만 바꿉니다.
Apple TV와 공유
주제 열기
주제 사용
주제 검색
새 주제
연결된 토론
주제 사용 안 함
주제 선택
주제 삭제
이 주제와 모든 메시지를 삭제할까요?
이 주제에는 글을 쓸 수 없습니다.
주제 이름
그룹을 주제별로 정리
이 그룹을 주제별로 정리합니다. 기본 그룹은 슈퍼그룹으로 전환됩니다.
이 주제는 닫혀 있습니다.
모든 주제
모든 메시지를 다시 함께 표시
주제 다시 열기
주제 닫기
일반 보기
일반 숨기기
채팅 메뉴
오디오 파일
읽음 또는 읽지 않음으로 표시
보관 또는 보관 해제
고정 또는 고정 해제
동작 없음
설정 검색
SF Compact(설치된 경우)
개인정보 처리방침
내 Telegram 계정 삭제
Telegram에서 영구 삭제 확인하기
메시지 신고
신고를 Telegram에 보냈습니다.
댓글
최근 검색
최근 검색 지우기
자주 쓰는 채팅
앱 이름 재설정
수정한 날짜
사진 미리보기
채팅을 왼쪽으로 쓸었을 때
채팅을 오른쪽으로 쓸었을 때
Siri용 채팅 이름
Siri가 이 계정에서 선택한 채팅 이름을 사용할 수 있습니다.
모두 선택 해제
앱 표시 이름
받은 말풍선 색상
보낸 말풍선 색상
받음
보냄
앨범
가능하면 Telegram 채팅 배경 사용
최근 알림이 없습니다.
지우기
기록을 지웠습니다.
공개 대상
색상 / 그라데이션
기본값 복원
Telegram에도
움직임
흐림
회전
강도
적용 대상
파일 앱에 저장
갤러리에 저장
재개
파일 삭제
다운로드한 파일을 삭제할까요? 되돌릴 수 없습니다.
갤러리에 저장했습니다.
다운로드로 이동
다운로드에서 관리
사진 열기
갤러리에서 열기
파일 앱 열기
저장된 사본 열기
저장된 사본을 더 이상 사용할 수 없습니다.
메시지로 이동
다시 다운로드
""",
    'ja': """
ピクチャ・イン・ピクチャ
ピクチャ・イン・ピクチャは利用できません。
無制限のローカルピン留め（このデバイスのみ）
ピン留めを上へ移動
ピン留めを下へ移動
モノクロ
メッセージのサイズ (px)
ヘッダーのサイズ (px)
名前のサイズ (px)
プレビューのサイズ (px)
メタデータのサイズ (px)
メッセージの行の高さ (%)
メッセージの間隔 (px)
メッセージの左右の余白 (px)
メッセージの上下の余白 (px)
ボタンの最小の高さ (px)
プレビューの行数
吹き出しの配置
送信者に合わせる
すべて先頭
すべて末尾
チャットリストの写真
チャットリストの時刻
チャットリストのカウンター
受信メッセージのテキスト
送信メッセージのテキスト
受信メッセージのメタデータ
送信メッセージのメタデータ
テキストと読みやすさ
ナビゲーションとコントロール
チャットリスト
メッセージと吹き出し
インターフェイスとメッセージの色
外観のプレビュー
会話の例
このプレビューで、チャットに戻る前にサイズと行数を確認できます。
受信メッセージはこの設定でこのように表示されます。
あなたの返信はこのように表示されます。
例
0 は全体のサイズを引き継ぎます。個別のサイズは選択したフォントを変更しません。
吹き出しの背景は「外観」の色で変更します。
Telegram がダウンロードを一時的に制限しました。しばらく待ってから再試行してください。
システムのダイアログをより多く使う
キャンセル中…
通知のプライバシーは確認待ちです。アプリは再試行します。Telegram が既に受け付けた登録は無効になりません。
待機中
ダウンロード完了
ダウンロード失敗
ダウンロードをキャンセルしました
開いています…
共有の準備中…
ダウンロードの進行状況
最初から再試行
ダウンロードはありません。
このファイルは保護されているか、アカウントが利用できなくなっています。
応答がなかったためダウンロードが中断しました。再試行できます。
ダウンロードが中断しました。接続を確認して再試行してください。
ファイルを保存する空き容量が足りません。
ファイルは利用できなくなっています。
ダウンロードを完了できませんでした。再試行できます。
ファイルを開けませんでした。保存または共有できます。
このパネルは閉じても大丈夫です。アプリが動作している間、ダウンロードは続きます。
ダウンロードを確認できませんでした。再試行してください。
ダウンロードを開始できませんでした。接続を確認して再試行してください。
この操作を完了できませんでした。再試行してください。
通知を確認
システムが通知を許可しています。
システムの許可：未確認。
この確認は登録状況を読み取るだけです。テスト通知は送信しません。
このアプリの通知はオフです。
許可されていません。システムの設定で通知をオンにしてください。
通知はまだ許可されていません。
Telegram が {count} 件のアカウントの登録を受け付けました。
通知の有効化が完了していません。アプリが自動で再試行します。
通知の登録を確認するにはアカウントを接続してください。
システムが通知を有効にできませんでした。
通知の登録が完了するのを待っています。
Apple の環境：開発。
Apple の環境：配布。
通知が表示されない場合は、システムの設定で通知の許可と集中モードを確認してください。
状態を確認できませんでした。再試行してください。
通知の有効化を完了できませんでした。
Telegram に登録済みのアカウント：{registered}。接続中のアカウント：{connected}。
手順：システムの通知許可。
手順：Apple へのデバイス登録。
手順：システムへのデバイス登録。
手順：Telegram での通知のプライバシー。
手順：Telegram への登録。
手順：通知の有効化。
システムが通知を許可していません。
通知の許可をまだリクエストする必要があります。
システムの通知許可を確認できませんでした。
Telegram が通知のプライバシー設定を確認しませんでした。
Telegram がこのデバイスの登録を確認しませんでした。
リクエストへの応答が時間内にありませんでした。
リクエスト中に接続が失敗しました。
アプリがリクエストを準備または処理できませんでした。
不明なエラーにより有効化に失敗しました。
このアプリの通知プロバイダの設定が Telegram にありません。
Telegram がリクエストの処理中にエラーを返しました。
Telegram がデバイスの通知識別子を拒否しました。
Telegram がこのアカウントのセッションを検証できませんでした。
Telegram がこれらのリクエストを一時的に制限しました。
Apple が通知用にデバイスを登録できませんでした。
この確認に使えるエラーコードはありません。
コード：{code}。
リセット
ネイティブの Liquid Glass
iOS 26 以降で Apple のネイティブなガラスのコントロールを使います。「透明度を下げる」と「視差効果を減らす」に従います。デフォルトはオフです。
メッセージに移動するには接続してください。
システムのプレーヤーで開く
プレビューを表示しています。再試行すると選択した画質を読み込みます。
コンテンツの種類
写真の画質
外観の設定をリセット
カスタマイズの設定をリセット
すべての設定をリセット
このデバイス上のこのアプリの設定がすべてリセットされます。アカウント、セッション、メッセージ、セキュリティロックは保持されます。Telegram に保存された設定は変わりません。
このデバイス上のこのセクションの設定がリセットされます。アカウント、セッション、メッセージ、セキュリティロックは保持されます。Telegram に保存された設定は変わりません。
コントロールの色
タイトルとメニューの装飾
チャットリストのタイトル
ヘッダーのアクション
インターフェイスのレイアウト
コントロールのスタイル
角かっこ付き
かっこなし
アイコン
ナビゲーション
メニュー
下部のタブ
メインナビゲーション
ヘッダーの配置
左
チャットの区切り線
破線
実線
なし
タイトルの色
サブカラー
パネルの色
区切り線の色
カウンターの色
チャットの最小の高さ (px)
リストの写真のサイズ (px)
区切り線のインセット (px)
タイトルの太さ
吹き出しの最大幅 (%)
接続のオンライン状態を表示
個人チャットで送信者名を表示
吹き出しの枠線
レイアウトをリセット
0 は通常のサイズのままです。これらのオプションはこのデバイスでの見た目だけを変更します。
Apple TV と共有
トピックを開く
トピックを有効にする
トピックを検索
新しいトピック
リンクされたディスカッション
トピックを無効にする
トピックを選択
トピックを削除
このトピックとすべてのメッセージを削除しますか？
このトピックには書き込めません。
トピック名
グループをトピックで整理
このグループをトピックで整理します。通常のグループはスーパーグループになります。
このトピックは閉じられています。
すべてのトピック
すべてのメッセージを再びまとめて表示
トピックを再開
トピックを閉じる
「一般」を表示
「一般」を非表示
チャットのメニュー
オーディオファイル
既読または未読にする
アーカイブまたはアーカイブ解除
ピン留めまたは解除
アクションなし
設定を検索
SF Compact（インストールされている場合）
プライバシーポリシー
Telegram アカウントを削除
Telegram で完全な削除を確認する
メッセージを報告
報告を Telegram に送信しました。
コメント
最近の検索
最近の検索を消去
よく使うチャット
アプリ名をリセット
編集日時
写真をプレビュー
チャットを左にスワイプしたとき
チャットを右にスワイプしたとき
Siri 用のチャット名
Siri はこのアカウントで選択したチャットの名前を使えます。
すべての選択を解除
アプリの表示名
受信した吹き出しの色
送信した吹き出しの色
受信
送信
アルバム
利用できる場合は Telegram のチャット背景を使う
最近の通知はありません。
消去
履歴を消去しました。
公開範囲
カラー / グラデーション
デフォルトに戻す
Telegram でも
モーション
ぼかし
回転
強さ
適用先
「ファイル」に保存
ギャラリーに保存
再開
ファイルを削除
ダウンロードしたファイルを削除しますか？元に戻せません。
ギャラリーに保存しました。
ダウンロードへ移動
「ダウンロード」で管理
「写真」を開く
ギャラリーで開く
「ファイル」App を開く
保存したコピーを開く
保存したコピーは利用できなくなりました。
メッセージへ移動
再ダウンロード
""",
    'it': """
Picture in Picture
Picture in Picture non disponibile.
Fissaggi locali illimitati (solo questo dispositivo)
Sposta in alto
Sposta in basso
Monocromatico
Dimensione dei messaggi (px)
Dimensione dell’intestazione (px)
Dimensione dei nomi (px)
Dimensione dell’anteprima (px)
Dimensione dei metadati (px)
Interlinea dei messaggi (%)
Spazio tra i messaggi (px)
Margine orizzontale dei messaggi (px)
Margine verticale dei messaggi (px)
Altezza minima dei pulsanti (px)
Righe di anteprima
Allineamento dei fumetti
In base al mittente
Tutti all’inizio
Tutti alla fine
Foto nell’elenco delle chat
Orari nell’elenco delle chat
Contatori nell’elenco delle chat
Testo dei messaggi ricevuti
Testo dei messaggi inviati
Metadati dei messaggi ricevuti
Metadati dei messaggi inviati
Testo e leggibilità
Navigazione e controlli
Elenco delle chat
Messaggi e fumetti
Colori dell’interfaccia e dei messaggi
Anteprima dell’aspetto
Conversazione di esempio
Questa anteprima ti permette di controllare dimensione e righe prima di tornare alle chat.
Ecco come apparirà un messaggio ricevuto con le tue impostazioni.
Ed ecco come apparirà la tua risposta.
Esempio
Zero eredita la dimensione generale. Le dimensioni indipendenti non cambiano il carattere scelto.
Gli sfondi dei fumetti si cambiano con i colori di Aspetto.
Telegram ha limitato temporaneamente i download. Attendi prima di riprovare.
Usa più finestre di dialogo del sistema
Annullamento…
La privacy delle notifiche è in attesa di conferma. L’app riproverà; ciò non annulla le registrazioni già accettate da Telegram.
In coda
Download completato
Download non riuscito
Download annullato
Apertura…
Preparazione per la condivisione…
Avanzamento del download
Riprova dall’inizio
Nessun download.
Questo file è protetto o l’account non è più disponibile.
Il download si è interrotto per mancanza di risposta. Puoi riprovare.
Il download si è interrotto. Controlla la connessione e riprova.
Non c’è spazio sufficiente per salvare il file.
Il file non è più disponibile.
Impossibile completare il download. Puoi riprovare.
Impossibile aprire il file. Puoi salvarlo o condividerlo.
Puoi chiudere questo pannello. I download continueranno finché l’app è attiva.
Impossibile verificare il download. Riprova.
Impossibile avviare il download. Controlla la connessione e riprova.
Impossibile completare questa azione. Riprova.
Controlla notifiche
Permesso di notifica concesso dal sistema.
Permesso di sistema: non verificato.
Questo controllo legge lo stato della registrazione. Non invia una notifica di prova.
Le notifiche sono disattivate in questa app.
Permesso negato. Attiva le notifiche nelle Impostazioni di sistema.
Il permesso per le notifiche non è ancora stato concesso.
Telegram ha accettato la registrazione di {count} account.
L’attivazione delle notifiche non è completa. L’app riproverà automaticamente.
Connetti un account per controllare la registrazione delle notifiche.
Il sistema non è riuscito ad attivare le notifiche.
In attesa che la registrazione delle notifiche venga completata.
Ambiente Apple: sviluppo.
Ambiente Apple: distribuzione.
Se gli avvisi non compaiono, controlla il permesso di notifica e le modalità Full immersion nelle Impostazioni di sistema.
Impossibile verificare lo stato. Riprova.
Impossibile completare l’attivazione delle notifiche.
Account registrati su Telegram: {registered}. Account connessi: {connected}.
Passaggio: permesso di notifica del sistema.
Passaggio: registrazione del dispositivo con Apple.
Passaggio: registrazione del dispositivo con il sistema.
Passaggio: privacy delle notifiche su Telegram.
Passaggio: registrazione con Telegram.
Passaggio: attivazione delle notifiche.
Il sistema non ha autorizzato le notifiche.
Il permesso di notifica deve ancora essere richiesto.
Impossibile verificare il permesso di notifica del sistema.
Telegram non ha confermato le impostazioni di privacy delle notifiche.
Telegram non ha confermato la registrazione di questo dispositivo.
La richiesta non ha ricevuto risposta in tempo.
La connessione non è riuscita durante la richiesta.
L’app non è riuscita a preparare o elaborare la richiesta.
L’attivazione non è riuscita per un errore non identificato.
Manca in Telegram la configurazione del fornitore di notifiche di questa app.
Telegram ha restituito un errore durante l’elaborazione della richiesta.
Telegram ha rifiutato l’identificativo di notifica del dispositivo.
Telegram non è riuscito a convalidare la sessione di questo account.
Telegram ha limitato temporaneamente queste richieste.
Apple non è riuscita a registrare il dispositivo per le notifiche.
Nessun codice di errore disponibile per questo controllo.
Codice: {code}.
Ripristina
Liquid Glass nativo
Usa i controlli in vetro nativi di Apple su iOS 26 o versioni successive. Rispetta Riduci trasparenza e Riduci movimento. Disattivato per impostazione predefinita.
Connettiti per andare al messaggio.
Apri nel lettore di sistema
È visualizzata un’anteprima. Riprova per caricare la qualità selezionata.
Tipo di contenuto
Qualità delle foto
Ripristina impostazioni dell’aspetto
Ripristina impostazioni di personalizzazione
Ripristina tutte le impostazioni
Tutte le impostazioni di questa app verranno ripristinate su questo dispositivo. Account, sessioni, messaggi e blocco di sicurezza verranno mantenuti. Le impostazioni salvate su Telegram non cambieranno.
Le impostazioni di questa sezione verranno ripristinate su questo dispositivo. Account, sessioni, messaggi e blocco di sicurezza verranno mantenuti. Le impostazioni salvate su Telegram non cambieranno.
Colore dei controlli
Decorazione di titoli e menu
Titolo dell’elenco delle chat
Azione dell’intestazione
Disposizione dell’interfaccia
Stile dei controlli
Tra parentesi quadre
Senza parentesi
Icone
Navigazione
Menu
Schede in basso
Navigazione principale
Allineamento dell’intestazione
Sinistra
Separatori delle chat
Tratteggiati
Continui
Nessuno
Colore dei titoli
Colore secondario
Colore dei pannelli
Colore dei separatori
Colore dei contatori
Altezza minima delle chat (px)
Dimensione delle foto nell’elenco (px)
Rientro dei separatori (px)
Spessore dei titoli
Larghezza massima dei fumetti (%)
Mostra lo stato di connessione online
Nomi dei mittenti nelle chat private
Bordi dei fumetti
Ripristina disposizione
Zero mantiene la dimensione abituale. Queste opzioni cambiano l’aspetto solo su questo dispositivo.
Condividi con Apple TV
Apri argomento
Attiva argomenti
Cerca argomenti
Nuovo argomento
Discussione collegata
Disattiva argomenti
Scegli un argomento
Elimina argomento
Eliminare questo argomento e tutti i suoi messaggi?
Non puoi scrivere in questo argomento.
Nome dell’argomento
Organizza il gruppo in argomenti
Organizza questo gruppo in argomenti. Un gruppo base diventerà un supergruppo.
Questo argomento è chiuso.
Tutti gli argomenti
Mostra di nuovo tutti i messaggi insieme
Riapri argomento
Chiudi argomento
Mostra Generale
Nascondi Generale
Menu della chat
File audio
Segna come letto o non letto
Archivia o rimuovi dall’archivio
Fissa o rimuovi
Nessuna azione
Cerca nelle impostazioni
SF Compact (se installato)
Informativa sulla privacy
Elimina il mio account Telegram
Continua su Telegram per confermare l’eliminazione definitiva
Segnala messaggio
Segnalazione inviata a Telegram.
Commento
Ricerche recenti
Cancella ricerche recenti
Chat frequenti
Ripristina nome dell’app
Modificato il
Anteprima delle foto
Scorri una chat verso sinistra
Scorri una chat verso destra
Nomi delle chat per Siri
Siri potrà usare i nomi delle chat che selezioni in questo account.
Deseleziona tutto
Nome visualizzato dell’app
Colore dei fumetti ricevuti
Colore dei fumetti inviati
In arrivo
In uscita
Album
Usa gli sfondi delle chat di Telegram quando disponibili
Nessuna notifica recente.
Cancella
Cronologia cancellata.
Pubblico
Colore / sfumatura
Ripristina predefinito
Anche su Telegram
Movimento
Sfocatura
Rotazione
Intensità
Applica a
Salva in File
Salva nella galleria
Riprendi
Elimina file
Eliminare il file scaricato? L’azione non può essere annullata.
Salvato nella galleria.
Vai al download
Gestisci in Download
Apri Foto
Apri nella galleria
Apri l'app File
Apri la copia salvata
La copia salvata non è più disponibile.
Vai al messaggio
Scarica di nuovo
""",
    'pt': """
Picture in Picture
Picture in Picture não está disponível.
Fixações locais ilimitadas (só neste dispositivo)
Mover fixação para cima
Mover fixação para baixo
Monocromático
Tamanho das mensagens (px)
Tamanho do cabeçalho (px)
Tamanho dos nomes (px)
Tamanho da pré-visualização (px)
Tamanho dos metadados (px)
Entrelinha das mensagens (%)
Espaço entre mensagens (px)
Margem horizontal das mensagens (px)
Margem vertical das mensagens (px)
Altura mínima dos botões (px)
Linhas de pré-visualização
Alinhamento dos balões
Conforme o remetente
Todos no início
Todos no fim
Fotos na lista de conversas
Horas na lista de conversas
Contadores na lista de conversas
Texto das mensagens recebidas
Texto das mensagens enviadas
Metadados das mensagens recebidas
Metadados das mensagens enviadas
Texto e legibilidade
Navegação e controlos
Lista de conversas
Mensagens e balões
Cores da interface e das mensagens
Pré-visualização do aspeto
Conversa de exemplo
Esta pré-visualização permite verificar o tamanho e as linhas antes de voltar às conversas.
É assim que uma mensagem recebida ficará com as suas definições.
E é assim que a sua resposta ficará.
Exemplo
Zero herda o tamanho geral. Os tamanhos independentes não alteram o tipo de letra escolhido.
Os fundos dos balões mudam-se com as cores de Aspeto.
O Telegram limitou temporariamente as transferências. Aguarde antes de tentar novamente.
Usar mais diálogos do sistema
A cancelar…
A privacidade das notificações aguarda confirmação. A app tentará novamente; isto não anula os registos já aceites pelo Telegram.
Em fila
Transferência concluída
Falha na transferência
Transferência cancelada
A abrir…
A preparar para partilhar…
Progresso da transferência
Repetir desde o início
Sem transferências.
Este ficheiro está protegido ou a conta já não está disponível.
A transferência parou por falta de resposta. Pode tentar novamente.
A transferência parou. Verifique a ligação e tente novamente.
Não há espaço suficiente para guardar o ficheiro.
O ficheiro já não está disponível.
Não foi possível concluir a transferência. Pode tentar novamente.
Não foi possível abrir o ficheiro. Pode guardá-lo ou partilhá-lo.
Pode fechar este painel. As transferências continuam enquanto a app estiver ativa.
Não foi possível consultar a transferência. Tente novamente.
Não foi possível iniciar a transferência. Verifique a ligação e tente novamente.
Não foi possível concluir esta ação. Tente novamente.
Verificar notificações
Permissão de notificações concedida pelo sistema.
Permissão do sistema: não verificada.
Esta verificação consulta o registo. Não envia uma notificação de teste.
As notificações estão desativadas nesta app.
Permissão negada. Ative as notificações nas Definições do sistema.
A permissão de notificações ainda não foi concedida.
O Telegram aceitou o registo de {count} conta(s).
A ativação das notificações não está concluída. A app tentará novamente de forma automática.
Ligue uma conta para verificar o registo das notificações.
O sistema não conseguiu ativar as notificações.
A aguardar a conclusão do registo das notificações.
Ambiente da Apple: desenvolvimento.
Ambiente da Apple: distribuição.
Se os avisos não aparecerem, verifique a permissão de notificações e os modos de foco nas Definições do sistema.
Não foi possível consultar o estado. Tente novamente.
Não foi possível concluir a ativação das notificações.
Contas registadas no Telegram: {registered}. Contas ligadas: {connected}.
Passo: permissão de notificações do sistema.
Passo: registo do dispositivo na Apple.
Passo: registo do dispositivo no sistema.
Passo: privacidade das notificações no Telegram.
Passo: registo no Telegram.
Passo: ativação das notificações.
O sistema não autorizou as notificações.
Ainda falta pedir a permissão de notificações.
Não foi possível consultar a permissão de notificações do sistema.
O Telegram não confirmou as definições de privacidade das notificações.
O Telegram não confirmou o registo deste dispositivo.
O pedido não recebeu resposta a tempo.
A ligação falhou durante o pedido.
A app não conseguiu preparar ou processar o pedido.
A ativação falhou devido a um erro não identificado.
Falta no Telegram a configuração do fornecedor de notificações desta app.
O Telegram devolveu um erro ao processar o pedido.
O Telegram rejeitou o identificador de notificações do dispositivo.
O Telegram não conseguiu validar a sessão desta conta.
O Telegram limitou temporariamente estes pedidos.
A Apple não conseguiu registar o dispositivo para notificações.
Não há código de erro disponível para esta verificação.
Código: {code}.
Repor
Liquid Glass nativo
Usar os controlos de vidro nativos da Apple no iOS 26 ou posterior. Respeita Reduzir transparência e Reduzir movimento. Desativado por predefinição.
Ligue-se para ir para a mensagem.
Abrir no leitor do sistema
A mostrar uma pré-visualização. Tente novamente para carregar a qualidade selecionada.
Tipo de conteúdo
Qualidade das fotos
Repor definições de aspeto
Repor definições de personalização
Repor todas as definições
Todas as definições desta app serão repostas neste dispositivo. As suas contas, sessões, mensagens e bloqueio de segurança serão mantidos. As definições guardadas no Telegram não mudam.
As definições desta secção serão repostas neste dispositivo. As suas contas, sessões, mensagens e bloqueio de segurança serão mantidos. As definições guardadas no Telegram não mudam.
Cor dos controlos
Decoração de títulos e menus
Título da lista de conversas
Ação do cabeçalho
Disposição da interface
Estilo dos controlos
Entre parênteses retos
Sem parênteses
Ícones
Navegação
Menu
Separadores inferiores
Navegação principal
Alinhamento do cabeçalho
Esquerda
Separadores de conversas
Tracejados
Contínuos
Nenhum
Cor dos títulos
Cor secundária
Cor dos painéis
Cor dos separadores
Cor dos contadores
Altura mínima das conversas (px)
Tamanho das fotos na lista (px)
Recuo dos separadores (px)
Espessura dos títulos
Largura máxima dos balões (%)
Mostrar estado da ligação online
Nomes dos remetentes em conversas privadas
Contornos dos balões
Repor disposição
Zero mantém o tamanho habitual. Estas opções só mudam o aspeto neste dispositivo.
Partilhar com a Apple TV
Abrir tópico
Ativar tópicos
Pesquisar tópicos
Novo tópico
Discussão associada
Desativar tópicos
Escolher um tópico
Eliminar tópico
Eliminar este tópico e todas as suas mensagens?
Não pode escrever neste tópico.
Nome do tópico
Organizar o grupo em tópicos
Organizar este grupo em tópicos. Um grupo básico passará a supergrupo.
Este tópico está fechado.
Todos os tópicos
Voltar a mostrar todas as mensagens juntas
Reabrir tópico
Fechar tópico
Mostrar Geral
Ocultar Geral
Menu da conversa
Ficheiro de áudio
Marcar como lida ou não lida
Arquivar ou desarquivar
Fixar ou desafixar
Sem ação
Pesquisar nas definições
SF Compact (se estiver instalada)
Política de privacidade
Eliminar a minha conta do Telegram
Continuar no Telegram para confirmar a eliminação definitiva
Denunciar mensagem
Denúncia enviada ao Telegram.
Comentário
Pesquisas recentes
Limpar pesquisas recentes
Conversas frequentes
Repor nome da app
Editada em
Pré-visualizar fotos
Deslizar uma conversa para a esquerda
Deslizar uma conversa para a direita
Nomes de conversas para a Siri
A Siri poderá usar os nomes das conversas que selecionar nesta conta.
Desmarcar todas
Nome visível da app
Cor dos balões recebidos
Cor dos balões enviados
Recebida
Enviada
Álbum
Usar os fundos de conversa do Telegram quando disponíveis
Sem notificações recentes.
Limpar
Histórico limpo.
Público
Cor / gradiente
Repor predefinição
Também no Telegram
Movimento
Desfoque
Rotação
Intensidade
Aplicar a
Guardar em Ficheiros
Guardar na galeria
Retomar
Eliminar ficheiro
Eliminar o ficheiro transferido? Não é possível anular.
Guardado na galeria.
Ir para a transferência
Gerir em Transferências
Abrir Fotografias
Abrir na galeria
Abrir a app Ficheiros
Abrir a cópia guardada
A cópia guardada já não está disponível.
Ir para a mensagem
Transferir novamente
""",
    'el': """
Εικόνα εντός εικόνας
Η λειτουργία «Εικόνα εντός εικόνας» δεν είναι διαθέσιμη.
Απεριόριστα τοπικά καρφιτσώματα (μόνο σε αυτή τη συσκευή)
Μετακίνηση καρφιτσώματος πάνω
Μετακίνηση καρφιτσώματος κάτω
Μονόχρωμο
Μέγεθος μηνυμάτων (px)
Μέγεθος κεφαλίδας (px)
Μέγεθος ονομάτων (px)
Μέγεθος προεπισκόπησης (px)
Μέγεθος μεταδεδομένων (px)
Διάστιχο μηνυμάτων (%)
Απόσταση μεταξύ μηνυμάτων (px)
Οριζόντιο περιθώριο μηνυμάτων (px)
Κατακόρυφο περιθώριο μηνυμάτων (px)
Ελάχιστο ύψος κουμπιών (px)
Γραμμές προεπισκόπησης
Στοίχιση συννεφακίων
Ανάλογα με τον αποστολέα
Όλα στην αρχή
Όλα στο τέλος
Φωτογραφίες στη λίστα συνομιλιών
Ώρες στη λίστα συνομιλιών
Μετρητές στη λίστα συνομιλιών
Κείμενο εισερχόμενων μηνυμάτων
Κείμενο εξερχόμενων μηνυμάτων
Μεταδεδομένα εισερχόμενων μηνυμάτων
Μεταδεδομένα εξερχόμενων μηνυμάτων
Κείμενο και αναγνωσιμότητα
Πλοήγηση και χειριστήρια
Λίστα συνομιλιών
Μηνύματα και συννεφάκια
Χρώματα διεπαφής και μηνυμάτων
Προεπισκόπηση εμφάνισης
Παράδειγμα συνομιλίας
Αυτή η προεπισκόπηση σάς επιτρέπει να ελέγξετε το μέγεθος και τις γραμμές πριν επιστρέψετε στις συνομιλίες.
Έτσι θα φαίνεται ένα εισερχόμενο μήνυμα με τις ρυθμίσεις σας.
Και έτσι θα φαίνεται η απάντησή σας.
Παράδειγμα
Το μηδέν κληρονομεί το γενικό μέγεθος. Τα ανεξάρτητα μεγέθη δεν αλλάζουν τη γραμματοσειρά που επιλέξατε.
Τα φόντα των συννεφακίων αλλάζουν με τα χρώματα της Εμφάνισης.
Το Telegram περιόρισε προσωρινά τις λήψεις. Περιμένετε πριν δοκιμάσετε ξανά.
Χρήση περισσότερων διαλόγων συστήματος
Ακύρωση…
Το απόρρητο των ειδοποιήσεων περιμένει επιβεβαίωση. Η εφαρμογή θα δοκιμάσει ξανά· αυτό δεν ακυρώνει εγγραφές που έχει ήδη αποδεχτεί το Telegram.
Σε αναμονή
Η λήψη ολοκληρώθηκε
Η λήψη απέτυχε
Η λήψη ακυρώθηκε
Άνοιγμα…
Προετοιμασία για κοινοποίηση…
Πρόοδος λήψης
Επανάληψη από την αρχή
Δεν υπάρχουν λήψεις.
Αυτό το αρχείο προστατεύεται ή ο λογαριασμός δεν είναι πλέον διαθέσιμος.
Η λήψη διακόπηκε επειδή δεν υπήρξε απόκριση. Μπορείτε να τη δοκιμάσετε ξανά.
Η λήψη διακόπηκε. Ελέγξτε τη σύνδεση και δοκιμάστε ξανά.
Δεν υπάρχει αρκετός χώρος για την αποθήκευση του αρχείου.
Το αρχείο δεν είναι πλέον διαθέσιμο.
Η λήψη δεν ολοκληρώθηκε. Μπορείτε να τη δοκιμάσετε ξανά.
Το αρχείο δεν άνοιξε. Μπορείτε να το αποθηκεύσετε ή να το κοινοποιήσετε.
Μπορείτε να κλείσετε αυτό το πλαίσιο. Οι λήψεις συνεχίζονται όσο η εφαρμογή είναι ενεργή.
Δεν ήταν δυνατός ο έλεγχος της λήψης. Δοκιμάστε ξανά.
Δεν ήταν δυνατή η έναρξη της λήψης. Ελέγξτε τη σύνδεση και δοκιμάστε ξανά.
Δεν ήταν δυνατή η ολοκλήρωση αυτής της ενέργειας. Δοκιμάστε ξανά.
Έλεγχος ειδοποιήσεων
Το σύστημα έδωσε άδεια για ειδοποιήσεις.
Άδεια συστήματος: δεν ελέγχθηκε.
Αυτός ο έλεγχος διαβάζει την κατάσταση εγγραφής. Δεν στέλνει δοκιμαστική ειδοποίηση.
Οι ειδοποιήσεις είναι απενεργοποιημένες σε αυτή την εφαρμογή.
Η άδεια απορρίφθηκε. Ενεργοποιήστε τις ειδοποιήσεις στις Ρυθμίσεις συστήματος.
Δεν έχει δοθεί ακόμη άδεια για ειδοποιήσεις.
Το Telegram αποδέχτηκε την εγγραφή {count} λογαριασμού(ών).
Η ενεργοποίηση των ειδοποιήσεων δεν ολοκληρώθηκε. Η εφαρμογή θα δοκιμάσει ξανά αυτόματα.
Συνδέστε έναν λογαριασμό για να ελέγξετε την εγγραφή ειδοποιήσεων.
Το σύστημα δεν μπόρεσε να ενεργοποιήσει τις ειδοποιήσεις.
Αναμονή για την ολοκλήρωση της εγγραφής ειδοποιήσεων.
Περιβάλλον Apple: ανάπτυξη.
Περιβάλλον Apple: διανομή.
Αν δεν εμφανίζονται ειδοποιήσεις, ελέγξτε την άδεια ειδοποιήσεων και τις λειτουργίες Εστίασης στις Ρυθμίσεις συστήματος.
Δεν ήταν δυνατός ο έλεγχος της κατάστασης. Δοκιμάστε ξανά.
Δεν ήταν δυνατή η ολοκλήρωση της ενεργοποίησης των ειδοποιήσεων.
Λογαριασμοί εγγεγραμμένοι στο Telegram: {registered}. Συνδεδεμένοι λογαριασμοί: {connected}.
Βήμα: άδεια ειδοποιήσεων συστήματος.
Βήμα: εγγραφή συσκευής στην Apple.
Βήμα: εγγραφή συσκευής στο σύστημα.
Βήμα: απόρρητο ειδοποιήσεων στο Telegram.
Βήμα: εγγραφή στο Telegram.
Βήμα: ενεργοποίηση ειδοποιήσεων.
Το σύστημα δεν έχει επιτρέψει τις ειδοποιήσεις.
Πρέπει ακόμη να ζητηθεί άδεια για ειδοποιήσεις.
Δεν ήταν δυνατός ο έλεγχος της άδειας ειδοποιήσεων του συστήματος.
Το Telegram δεν επιβεβαίωσε τις ρυθμίσεις απορρήτου των ειδοποιήσεων.
Το Telegram δεν επιβεβαίωσε την εγγραφή αυτής της συσκευής.
Το αίτημα δεν έλαβε απάντηση εγκαίρως.
Η σύνδεση απέτυχε κατά τη διάρκεια του αιτήματος.
Η εφαρμογή δεν μπόρεσε να προετοιμάσει ή να επεξεργαστεί το αίτημα.
Η ενεργοποίηση απέτυχε λόγω άγνωστου σφάλματος.
Λείπει στο Telegram η ρύθμιση του παρόχου ειδοποιήσεων αυτής της εφαρμογής.
Το Telegram επέστρεψε σφάλμα κατά την επεξεργασία του αιτήματος.
Το Telegram απέρριψε το αναγνωριστικό ειδοποιήσεων της συσκευής.
Το Telegram δεν μπόρεσε να επικυρώσει τη συνεδρία αυτού του λογαριασμού.
Το Telegram περιόρισε προσωρινά αυτά τα αιτήματα.
Η Apple δεν μπόρεσε να εγγράψει τη συσκευή για ειδοποιήσεις.
Δεν υπάρχει διαθέσιμος κωδικός σφάλματος για αυτόν τον έλεγχο.
Κωδικός: {code}.
Επαναφορά
Εγγενές Liquid Glass
Χρήση των εγγενών γυάλινων χειριστηρίων της Apple σε iOS 26 ή νεότερο. Σέβεται τις ρυθμίσεις Μείωση διαφάνειας και Μείωση κίνησης. Απενεργοποιημένο από προεπιλογή.
Συνδεθείτε για να μεταβείτε στο μήνυμα.
Άνοιγμα στο πρόγραμμα αναπαραγωγής του συστήματος
Εμφανίζεται προεπισκόπηση. Δοκιμάστε ξανά για να φορτώσετε την επιλεγμένη ποιότητα.
Τύπος περιεχομένου
Ποιότητα φωτογραφιών
Επαναφορά ρυθμίσεων εμφάνισης
Επαναφορά ρυθμίσεων εξατομίκευσης
Επαναφορά όλων των ρυθμίσεων
Όλες οι ρυθμίσεις αυτής της εφαρμογής θα επανέλθουν σε αυτή τη συσκευή. Οι λογαριασμοί, οι συνεδρίες, τα μηνύματα και το κλείδωμα ασφαλείας θα διατηρηθούν. Οι ρυθμίσεις που είναι αποθηκευμένες στο Telegram δεν θα αλλάξουν.
Οι ρυθμίσεις αυτής της ενότητας θα επανέλθουν σε αυτή τη συσκευή. Οι λογαριασμοί, οι συνεδρίες, τα μηνύματα και το κλείδωμα ασφαλείας θα διατηρηθούν. Οι ρυθμίσεις που είναι αποθηκευμένες στο Telegram δεν θα αλλάξουν.
Χρώμα χειριστηρίων
Διακόσμηση τίτλων και μενού
Τίτλος λίστας συνομιλιών
Ενέργεια κεφαλίδας
Διάταξη διεπαφής
Στυλ χειριστηρίων
Σε αγκύλες
Χωρίς αγκύλες
Εικονίδια
Πλοήγηση
Μενού
Καρτέλες στο κάτω μέρος
Κύρια πλοήγηση
Στοίχιση κεφαλίδας
Αριστερά
Διαχωριστικά συνομιλιών
Διακεκομμένα
Συνεχή
Κανένα
Χρώμα τίτλων
Δευτερεύον χρώμα
Χρώμα πλαισίων
Χρώμα διαχωριστικών
Χρώμα μετρητών
Ελάχιστο ύψος συνομιλιών (px)
Μέγεθος φωτογραφιών στη λίστα (px)
Εσοχή διαχωριστικών (px)
Πάχος τίτλων
Μέγιστο πλάτος συννεφακίων (%)
Εμφάνιση κατάστασης σύνδεσης
Ονόματα αποστολέων σε ιδιωτικές συνομιλίες
Περιγράμματα συννεφακίων
Επαναφορά διάταξης
Το μηδέν διατηρεί το συνηθισμένο μέγεθος. Αυτές οι επιλογές αλλάζουν την εμφάνιση μόνο σε αυτή τη συσκευή.
Κοινοποίηση στο Apple TV
Άνοιγμα θέματος
Ενεργοποίηση θεμάτων
Αναζήτηση θεμάτων
Νέο θέμα
Συνδεδεμένη συζήτηση
Απενεργοποίηση θεμάτων
Επιλέξτε θέμα
Διαγραφή θέματος
Διαγραφή αυτού του θέματος και όλων των μηνυμάτων του;
Δεν μπορείτε να γράψετε σε αυτό το θέμα.
Όνομα θέματος
Οργάνωση της ομάδας σε θέματα
Οργάνωση αυτής της ομάδας σε θέματα. Μια βασική ομάδα θα γίνει υπερομάδα.
Αυτό το θέμα είναι κλειστό.
Όλα τα θέματα
Εμφάνιση ξανά όλων των μηνυμάτων μαζί
Επανάνοιγμα θέματος
Κλείσιμο θέματος
Εμφάνιση του «Γενικά»
Απόκρυψη του «Γενικά»
Μενού συνομιλίας
Αρχείο ήχου
Σήμανση ως αναγνωσμένο ή μη αναγνωσμένο
Αρχειοθέτηση ή κατάργηση αρχειοθέτησης
Καρφίτσωμα ή ξεκαρφίτσωμα
Καμία ενέργεια
Αναζήτηση στις ρυθμίσεις
SF Compact (αν είναι εγκατεστημένη)
Πολιτική απορρήτου
Διαγραφή του λογαριασμού μου στο Telegram
Συνέχεια στο Telegram για επιβεβαίωση της οριστικής διαγραφής
Αναφορά μηνύματος
Η αναφορά στάλθηκε στο Telegram.
Σχόλιο
Πρόσφατες αναζητήσεις
Διαγραφή πρόσφατων αναζητήσεων
Συχνές συνομιλίες
Επαναφορά ονόματος εφαρμογής
Επεξεργάστηκε στις
Προεπισκόπηση φωτογραφιών
Σάρωση συνομιλίας προς τα αριστερά
Σάρωση συνομιλίας προς τα δεξιά
Ονόματα συνομιλιών για τη Siri
Η Siri θα μπορεί να χρησιμοποιεί τα ονόματα των συνομιλιών που επιλέγετε σε αυτόν τον λογαριασμό.
Αποεπιλογή όλων
Εμφανιζόμενο όνομα εφαρμογής
Χρώμα εισερχόμενων συννεφακίων
Χρώμα εξερχόμενων συννεφακίων
Εισερχόμενο
Εξερχόμενο
Άλμπουμ
Χρήση φόντων συνομιλίας του Telegram όταν είναι διαθέσιμα
Δεν υπάρχουν πρόσφατες ειδοποιήσεις.
Εκκαθάριση
Το ιστορικό διαγράφηκε.
Κοινό
Χρώμα / διαβάθμιση
Επαναφορά προεπιλογής
Και στο Telegram
Κίνηση
Θόλωση
Περιστροφή
Ένταση
Εφαρμογή σε
Αποθήκευση στα Αρχεία
Αποθήκευση στη συλλογή
Συνέχιση
Διαγραφή αρχείου
Διαγραφή του αρχείου που λήφθηκε; Δεν μπορεί να αναιρεθεί.
Αποθηκεύτηκε στη συλλογή.
Μετάβαση στη λήψη
Διαχείριση στις Λήψεις
Άνοιγμα Φωτογραφιών
Άνοιγμα στη συλλογή
Άνοιγμα της εφαρμογής Αρχεία
Άνοιγμα του αποθηκευμένου αντιγράφου
Το αποθηκευμένο αντίγραφο δεν είναι πλέον διαθέσιμο.
Μετάβαση στο μήνυμα
Νέα λήψη
""",
    'eu': """
Irudia irudian
Irudia irudian ez dago erabilgarri.
Tokiko ainguratze mugagabeak (gailu honetan soilik)
Igo ainguratzea
Jaitsi ainguratzea
Monokromoa
Mezuen tamaina (px)
Goiburuaren tamaina (px)
Izenen tamaina (px)
Aurrebistaren tamaina (px)
Metadatuen tamaina (px)
Mezuen lerroartea (%)
Mezuen arteko tartea (px)
Mezuen barne-marjina horizontala (px)
Mezuen barne-marjina bertikala (px)
Botoien gutxieneko altuera (px)
Aurrebistaren lerroak
Burbuilen lerrokatzea
Igorlearen arabera
Denak hasieran
Denak amaieran
Argazkiak txaten zerrendan
Orduak txaten zerrendan
Kontagailuak txaten zerrendan
Jasotako mezuen testua
Bidalitako mezuen testua
Jasotako mezuen metadatuak
Bidalitako mezuen metadatuak
Testua eta irakurgarritasuna
Nabigazioa eta kontrolak
Txaten zerrenda
Mezuak eta burbuilak
Interfazearen eta mezuen koloreak
Itxuraren aurrebista
Adibide-elkarrizketa
Aurrebista honekin tamaina eta lerroak egiaztatu ditzakezu txatetara itzuli aurretik.
Horrela ikusiko da jasotako mezu bat zure ezarpenekin.
Eta horrela ikusiko da zure erantzuna.
Adibidea
Zeroak tamaina orokorra hartzen du. Tamaina independenteek ez dute aldatzen aukeratutako letra-tipoa.
Burbuilen atzeko planoak Itxura ataleko koloreekin aldatzen dira.
Telegram-ek deskargak aldi baterako mugatu ditu. Itxaron berriro saiatu aurretik.
Erabili sistemaren elkarrizketa-koadro gehiago
Bertan behera uzten…
Jakinarazpenen pribatutasuna berrespenaren zain dago. Aplikazioa berriro saiatuko da; horrek ez ditu baliogabetzen Telegram-ek onartutako erregistroak.
Ilaran
Deskarga osatu da
Deskargak huts egin du
Deskarga bertan behera utzi da
Irekitzen…
Partekatzeko prestatzen…
Deskargaren aurrerapena
Saiatu berriro hasieratik
Ez dago deskargarik.
Fitxategi hau babestuta dago edo kontua ez dago erabilgarri.
Deskarga eten egin da erantzunik jaso ez delako. Berriro saia zaitezke.
Deskarga eten egin da. Egiaztatu konexioa eta saiatu berriro.
Ez dago leku nahikorik fitxategia gordetzeko.
Fitxategia ez dago erabilgarri.
Ezin izan da deskarga osatu. Berriro saia zaitezke.
Ezin izan da fitxategia ireki. Gorde edo parteka dezakezu.
Panel hau itxi dezakezu. Deskargek jarraituko dute aplikazioa aktibo dagoen bitartean.
Ezin izan da deskarga kontsultatu. Saiatu berriro.
Ezin izan da deskarga hasi. Egiaztatu konexioa eta saiatu berriro.
Ezin izan da ekintza hau osatu. Saiatu berriro.
Egiaztatu jakinarazpenak
Sistemak jakinarazpenen baimena eman du.
Sistemaren baimena: egiaztatu gabe.
Egiaztapen honek erregistroa kontsultatzen du. Ez du proba-jakinarazpenik bidaltzen.
Jakinarazpenak desaktibatuta daude aplikazio honetan.
Baimena ukatu da. Aktibatu jakinarazpenak sistemaren Ezarpenetan.
Oraindik ez da jakinarazpenetarako baimenik eman.
Telegram-ek {count} konturen erregistroa onartu du.
Jakinarazpenen aktibazioa ez da osatu. Aplikazioa automatikoki saiatuko da berriro.
Konektatu kontu bat jakinarazpenen erregistroa egiaztatzeko.
Sistemak ezin izan ditu jakinarazpenak aktibatu.
Jakinarazpenen erregistroa osatu arte itxaroten.
Apple ingurunea: garapena.
Apple ingurunea: banaketa.
Abisurik agertzen ez bada, berrikusi jakinarazpenen baimena eta kontzentrazio-moduak sistemaren Ezarpenetan.
Ezin izan da egoera kontsultatu. Saiatu berriro.
Ezin izan da jakinarazpenen aktibazioa osatu.
Telegram-en erregistratutako kontuak: {registered}. Konektatutako kontuak: {connected}.
Urratsa: sistemaren jakinarazpen-baimena.
Urratsa: gailua Apple-n erregistratzea.
Urratsa: gailua sisteman erregistratzea.
Urratsa: abisuen pribatutasuna Telegram-en.
Urratsa: Telegram-en erregistratzea.
Urratsa: jakinarazpenak aktibatzea.
Sistemak ez ditu abisuak baimendu.
Jakinarazpenen baimena eskatzea falta da.
Ezin izan da sistemaren jakinarazpen-baimena kontsultatu.
Telegram-ek ez ditu abisuen pribatutasun-ezarpenak berretsi.
Telegram-ek ez du gailu honen erregistroa berretsi.
Eskaerak ez du erantzunik jaso garaiz.
Konexioak huts egin du eskaeran zehar.
Aplikazioak ezin izan du eskaera prestatu edo prozesatu.
Aktibazioak huts egin du errore ezezagun baten ondorioz.
Aplikazio honen jakinarazpen-hornitzailearen konfigurazioa falta da Telegram-en.
Telegram-ek errore bat itzuli du eskaera prozesatzean.
Telegram-ek gailuaren jakinarazpen-identifikatzailea baztertu du.
Telegram-ek ezin izan du kontu honen saioa baliozkotu.
Telegram-ek eskaera hauek aldi baterako mugatu ditu.
Apple-k ezin izan du gailua erregistratu abisuak jasotzeko.
Ez dago errore-koderik egiaztapen honetarako.
Kodea: {code}.
Berrezarri
Liquid Glass natiboa
Erabili Apple-ren beira-kontrol natiboak iOS 26 edo berriagoan. Gardentasuna murriztu eta Mugimendua murriztu errespetatzen ditu. Desaktibatuta dago lehenespenez.
Konektatu mezura joateko.
Ireki sistemaren erreproduzigailuan
Aurrebista bat erakusten da. Saiatu berriro hautatutako kalitatea kargatzeko.
Eduki mota
Argazkien kalitatea
Berrezarri itxuraren ezarpenak
Berrezarri pertsonalizazio-ezarpenak
Berrezarri ezarpen guztiak
Aplikazio honen ezarpen guztiak berrezarriko dira gailu honetan. Zure kontuak, saioak, mezuak eta segurtasun-blokeoa mantenduko dira. Telegram-en gordetako ezarpenak ez dira aldatuko.
Atal honetako ezarpenak berrezarriko dira gailu honetan. Zure kontuak, saioak, mezuak eta segurtasun-blokeoa mantenduko dira. Telegram-en gordetako ezarpenak ez dira aldatuko.
Kontrolen kolorea
Izenburuen eta menuen apaingarria
Txaten zerrendaren izenburua
Goiburuko ekintza
Interfazearen antolaketa
Kontrolen estiloa
Kortxete artean
Kortxeterik gabe
Ikonoak
Nabigazioa
Menua
Beheko fitxak
Nabigazio nagusia
Goiburuaren lerrokatzea
Ezkerrean
Txaten bereizleak
Etenak
Jarraituak
Bat ere ez
Izenburuen kolorea
Bigarren mailako kolorea
Panelen kolorea
Bereizleen kolorea
Kontagailuen kolorea
Txaten gutxieneko altuera (px)
Zerrendako argazkien tamaina (px)
Bereizleen koska (px)
Izenburuen lodiera
Burbuilen gehieneko zabalera (%)
Erakutsi konexioaren linean egoera
Igorleen izenak txat pribatuetan
Burbuilen ertzak
Berrezarri antolaketa
Zeroak ohiko tamaina mantentzen du. Aukera hauek gailu honetako itxura soilik aldatzen dute.
Partekatu Apple TV-rekin
Ireki gaia
Aktibatu gaiak
Bilatu gaiak
Gai berria
Lotutako eztabaida
Desaktibatu gaiak
Aukeratu gai bat
Ezabatu gaia
Gai hau eta bere mezu guztiak ezabatu?
Ezin duzu gai honetan idatzi.
Gaiaren izena
Antolatu taldea gaika
Antolatu talde hau gaika. Oinarrizko talde bat supertalde bihurtuko da.
Gai hau itxita dago.
Gai guztiak
Erakutsi berriro mezu guztiak elkarrekin
Ireki berriro gaia
Itxi gaia
Erakutsi Orokorra
Ezkutatu Orokorra
Txataren menua
Audio-fitxategia
Markatu irakurritako edo irakurri gabeko gisa
Artxibatu edo desartxibatu
Ainguratu edo askatu
Ekintzarik ez
Bilatu ezarpenetan
SF Compact (instalatuta badago)
Pribatutasun-politika
Ezabatu nire Telegram kontua
Jarraitu Telegram-en behin betiko ezabatzea berresteko
Salatu mezua
Salaketa Telegram-era bidali da.
Iruzkina
Azken bilaketak
Garbitu azken bilaketak
Txat ohikoenak
Berrezarri aplikazioaren izena
Noiz editatua
Aurreikusi argazkiak
Txat bat ezkerrera irristatzean
Txat bat eskuinera irristatzean
Txaten izenak Sirirentzat
Sirik kontu honetan hautatzen dituzun txaten izenak erabili ahal izango ditu.
Desautatu denak
Aplikazioaren izen ikusgaia
Jasotako burbuilen kolorea
Bidalitako burbuilen kolorea
Sarrerakoa
Irteerakoa
Albuma
Erabili Telegram-en txat-atzeko planoak erabilgarri daudenean
Ez dago azken jakinarazpenik.
Garbitu
Historia ezabatu da.
Publikoa
Kolorea / gradientea
Leheneratu lehenetsia
Telegram-en ere bai
Mugimendua
Lausotzea
Biraketa
Intentsitatea
Aplikatu hemen
Gorde Fitxategiak aplikazioan
Gorde galerian
Berrekin
Ezabatu fitxategia
Deskargatutako fitxategia ezabatu? Ezin da desegin.
Galerian gorde da.
Joan deskargara
Kudeatu Deskargetan
Ireki Argazkiak
Ireki galerian
Ireki Fitxategiak aplikazioa
Ireki gordetako kopia
Gordetako kopia ez dago erabilgarri jada.
Joan mezura
Deskargatu berriro
""",
    'gl': """
Imaxe sobre imaxe
A imaxe sobre imaxe non está dispoñible.
Fixacións locais ilimitadas (só neste dispositivo)
Subir a fixación
Baixar a fixación
Monocromo
Tamaño das mensaxes (px)
Tamaño da cabeceira (px)
Tamaño dos nomes (px)
Tamaño da vista previa (px)
Tamaño dos metadatos (px)
Entreliñado das mensaxes (%)
Separación entre mensaxes (px)
Recheo horizontal das mensaxes (px)
Recheo vertical das mensaxes (px)
Altura mínima dos botóns (px)
Liñas de vista previa
Aliñación das burbullas
Segundo o remitente
Todas ao principio
Todas ao final
Fotos na lista de chats
Horas na lista de chats
Contadores na lista de chats
Texto das mensaxes recibidas
Texto das mensaxes enviadas
Metadatos das mensaxes recibidas
Metadatos das mensaxes enviadas
Texto e lexibilidade
Navegación e controis
Lista de chats
Mensaxes e burbullas
Cores da interface e das mensaxes
Vista previa do aspecto
Conversa de exemplo
Esta vista previa permite comprobar o tamaño e as liñas antes de volver aos chats.
Así se verá unha mensaxe recibida coa túa configuración.
E así se verá a túa resposta.
Exemplo
Cero herda o tamaño xeral. Os tamaños independentes non cambian a fonte escollida.
Os fondos das burbullas cámbianse coas cores de Aparencia.
Telegram limitou temporalmente as descargas. Agarda antes de tentalo de novo.
Usar máis diálogos do sistema
Cancelando…
A privacidade dos avisos está pendente de confirmación. A app volverá tentalo; isto non anula os rexistros que Telegram xa aceptou.
Na cola
Descarga completada
Descarga fallida
Descarga cancelada
Abrindo…
Preparando para compartir…
Progreso da descarga
Tentar de novo desde o principio
Non hai descargas.
Este ficheiro está protexido ou a conta xa non está dispoñible.
A descarga interrompeuse por falta de resposta. Podes tentala de novo.
A descarga interrompeuse. Comproba a conexión e téntao de novo.
Non hai espazo suficiente para gardar o ficheiro.
O ficheiro xa non está dispoñible.
Non se puido completar a descarga. Podes tentala de novo.
Non se puido abrir o ficheiro. Podes gardalo ou compartilo.
Podes pechar este panel. As descargas continuarán mentres a app estea activa.
Non se puido consultar a descarga. Téntao de novo.
Non se puido iniciar a descarga. Comproba a conexión e téntao de novo.
Non se puido completar esta acción. Téntao de novo.
Comprobar notificacións
O sistema concedeu o permiso de notificacións.
Permiso do sistema: sen comprobar.
Esta comprobación consulta o rexistro. Non envía unha notificación de proba.
As notificacións están desactivadas nesta app.
Permiso denegado. Activa as notificacións nos Axustes do sistema.
Aínda non se concedeu permiso para as notificacións.
Telegram aceptou o rexistro de {count} conta(s).
A activación das notificacións non se completou. A app volverá tentalo automaticamente.
Conecta unha conta para comprobar o rexistro de notificacións.
O sistema non puido activar as notificacións.
Agardando a que se complete o rexistro de notificacións.
Contorno de Apple: desenvolvemento.
Contorno de Apple: distribución.
Se non aparecen avisos, revisa o permiso de notificacións e os modos de concentración nos Axustes do sistema.
Non se puido consultar o estado. Téntao de novo.
Non se puido completar a activación das notificacións.
Contas rexistradas en Telegram: {registered}. Contas conectadas: {connected}.
Paso: permiso de notificacións do sistema.
Paso: rexistro do dispositivo con Apple.
Paso: rexistro do dispositivo co sistema.
Paso: privacidade dos avisos en Telegram.
Paso: rexistro con Telegram.
Paso: activación das notificacións.
O sistema non autorizou os avisos.
Falta solicitar o permiso de notificacións.
Non se puido consultar o permiso de notificacións do sistema.
Telegram non confirmou a configuración de privacidade dos avisos.
Telegram non confirmou o rexistro deste dispositivo.
A solicitude non recibiu resposta a tempo.
A conexión fallou durante a solicitude.
A app non puido preparar nin procesar a solicitude.
A activación fallou por un erro non identificado.
Falta en Telegram a configuración do provedor de notificacións desta app.
Telegram devolveu un erro ao procesar a solicitude.
Telegram rexeitou o identificador de notificacións do dispositivo.
Telegram non puido validar a sesión desta conta.
Telegram limitou temporalmente estas solicitudes.
Apple non puido rexistrar o dispositivo para recibir avisos.
Non hai ningún código de erro dispoñible para esta comprobación.
Código: {code}.
Restablecer
Liquid Glass nativo
Usar os controis de cristal nativos de Apple en iOS 26 ou posterior. Respecta Reducir transparencia e Reducir movemento. Desactivado por defecto.
Conéctate para ir á mensaxe.
Abrir no reprodutor do sistema
Móstrase unha vista previa. Téntao de novo para cargar a calidade escollida.
Tipo de contido
Calidade das fotos
Restablecer a configuración do aspecto
Restablecer a configuración de personalización
Restablecer toda a configuración
Restablecerase toda a configuración desta app neste dispositivo. As túas contas, sesións, mensaxes e bloqueo de seguridade conservaranse. A configuración gardada en Telegram non cambiará.
Restablecerase a configuración desta sección neste dispositivo. As túas contas, sesións, mensaxes e bloqueo de seguridade conservaranse. A configuración gardada en Telegram non cambiará.
Cor dos controis
Decoración de títulos e menús
Título da lista de chats
Acción da cabeceira
Composición da interface
Estilo dos controis
Entre corchetes
Sen corchetes
Iconas
Navegación
Menú
Lapelas inferiores
Navegación principal
Aliñación da cabeceira
Esquerda
Separadores de chats
Descontinuos
Continuos
Ningún
Cor dos títulos
Cor secundaria
Cor dos paneis
Cor dos separadores
Cor dos contadores
Altura mínima dos chats (px)
Tamaño das fotos da lista (px)
Marxe dos separadores (px)
Grosor dos títulos
Largura máxima das burbullas (%)
Amosar o estado da conexión en liña
Nomes dos remitentes nos chats privados
Bordos das burbullas
Restablecer a composición
Cero mantén o tamaño habitual. Estas opcións só cambian o aspecto neste dispositivo.
Compartir coa Apple TV
Abrir tema
Activar temas
Buscar temas
Novo tema
Debate vinculado
Desactivar temas
Escoller un tema
Eliminar tema
Queres eliminar este tema e todas as súas mensaxes?
Non podes escribir neste tema.
Nome do tema
Organizar o grupo por temas
Organizar este grupo por temas. Un grupo básico converterase en supergrupo.
Este tema está pechado.
Todos os temas
Volver amosar todas as mensaxes xuntas
Reabrir tema
Pechar tema
Amosar Xeral
Agochar Xeral
Menú do chat
Ficheiro de audio
Marcar como lido ou non lido
Arquivar ou desarquivar
Fixar ou desfixar
Sen acción
Buscar nos axustes
SF Compact (se está instalada)
Política de privacidade
Eliminar a miña conta de Telegram
Continuar en Telegram para confirmar a eliminación definitiva
Denunciar mensaxe
Denuncia enviada a Telegram.
Comentario
Buscas recentes
Borrar as buscas recentes
Chats frecuentes
Restablecer o nome da app
Editada o
Vista previa das fotos
Ao esvarar un chat cara á esquerda
Ao esvarar un chat cara á dereita
Nomes de chats para Siri
Siri poderá usar os nomes dos chats que selecciones nesta conta.
Desmarcar todos
Nome visible da app
Cor das burbullas recibidas
Cor das burbullas enviadas
Entrante
Saínte
Álbum
Usar os fondos de chat de Telegram cando estean dispoñibles
Non hai notificacións recentes.
Limpar
Historial borrado.
Audiencia
Cor ou degradado
Restaurar o predeterminado
Tamén en Telegram
Movemento
Desenfoque
Rotación
Intensidade
Aplicar en
Gardar en Ficheiros
Gardar na galería
Continuar
Eliminar ficheiro
Queres eliminar o ficheiro descargado? Non se pode desfacer.
Gardado na galería.
Ir á descarga
Xestionar en Descargas
Abrir Fotos
Abrir na galería
Abrir a app Ficheiros
Abrir a copia gardada
A copia gardada xa non está dispoñible.
Ir á mensaxe
Descargar de novo
""",
    'oc-aran': """
Imatge en imatge
Er imatge en imatge non ei disponibla.
Fixacions locaus illimitades (sonque en aguest dispositiu)
Pujar era fixacion
Baishar era fixacion
Monocròm
Talha des messatges (px)
Talha dera capçalera (px)
Talha des noms (px)
Talha dera previsualizacion (px)
Talha des metadades (px)
Interlinha des messatges (%)
Separacion entre messatges (px)
Emplenatge orizontau des messatges (px)
Emplenatge verticau des messatges (px)
Nautada minima des botons (px)
Linhes de previsualizacion
Alinhament des bodorles
Segontes eth remetent
Totes ath començament
Totes ara fin
Fotos ena lista de chats
Ores ena lista de chats
Comptadors ena lista de chats
Tèxte des messatges recebudi
Tèxte des messatges mandadi
Metadades des messatges recebudi
Metadades des messatges mandadi
Tèxte e legibilitat
Navegacion e contraròtles
Lista de chats
Messatges e bodorles
Colors dera interfàcia e des messatges
Previsualizacion der aspècte
Convèrsa d’exemple
Aguesta previsualizacion permet verificar era talha e es linhes abans de tornar as tons chats.
Atau se veirà un messatge recebut damb es tons ajustaments.
E atau se veirà era tua responsa.
Exemple
Zèro eretge era talha generau. Es talhes independentes non cambien era font causida.
Es hons des bodorles se cambien damb es colors d’Aspècte.
Telegram a limitat temporaument es descargues. Demore abans de tornar a ensajar-ac.
Emplegar mès dialògs deth sistèma
Anullant…
Era privacitat des avisi ei pendenta de confirmacion. Era app ac tornarà a ensajar; açò non anulla es registres que Telegram ja a acceptat.
En coa
Descarga completada
Descarga fracassada
Descarga anullada
Daurint…
Preparant entà partejar…
Progrès dera descarga
Tornar a ensajar dempús eth començament
Non i a descargues.
Aguest fichèr ei protegit o eth compde ja non ei disponible.
Era descarga s’a interromput per manca de responsa. La pòs tornar a ensajar.
Era descarga s’a interromput. Verifica era connexion e torna-ac a ensajar.
Non i a pro de lòc entà sauvar eth fichèr.
Eth fichèr ja non ei disponible.
Non s’a pogut completar era descarga. La pòs tornar a ensajar.
Non s’a pogut daurir eth fichèr. Lo pòs sauvar o partejar.
Pòs barrar aguest panèu. Es descargues continuaràn mentre era app sigue activa.
Non s’a pogut consultar era descarga. Torna-ac a ensajar.
Non s’a pogut iniciar era descarga. Verifica era connexion e torna-ac a ensajar.
Non s’a pogut completar aguesta accion. Torna-ac a ensajar.
Verificar es notificacions
Eth sistèma a autrejat eth permís de notificacions.
Permís deth sistèma: sense verificar.
Aguesta verificacion consulte eth registre. Non manda cap de notificacion de pròva.
Es notificacions son desactivades en aguesta app.
Permís refusat. Activa es notificacions enes Ajustaments deth sistèma.
Encara non s’a autrejat eth permís entàs notificacions.
Telegram a acceptat eth registre de {count} compde(s).
Era activacion des notificacions non s’a completat. Era app ac tornarà a ensajar automaticament.
Connècta un compde entà verificar eth registre de notificacions.
Eth sistèma non a pogut activar es notificacions.
Demorant que se complete eth registre de notificacions.
Entorn d’Apple: desvolopament.
Entorn d’Apple: distribucion.
Se non apareishen avisi, revisa eth permís de notificacions e es mòdes de concentracion enes Ajustaments deth sistèma.
Non s’a pogut consultar er estat. Torna-ac a ensajar.
Non s’a pogut completar era activacion des notificacions.
Compdes registradi en Telegram: {registered}. Compdes connectadi: {connected}.
Pas: permís de notificacions deth sistèma.
Pas: registre deth dispositiu damb Apple.
Pas: registre deth dispositiu damb eth sistèma.
Pas: privacitat des avisi en Telegram.
Pas: registre damb Telegram.
Pas: activacion des notificacions.
Eth sistèma non a autorizat es avisi.
Manque demanar eth permís de notificacions.
Non s’a pogut consultar eth permís de notificacions deth sistèma.
Telegram non a confirmat es ajustaments de privacitat des avisi.
Telegram non a confirmat eth registre d’aguest dispositiu.
Era demanda non a recebut responsa a temps.
Era connexion a fracassat pendent era demanda.
Era app non a pogut preparar o tractar era demanda.
Era activacion a fracassat per ua error non identificada.
Manque en Telegram era configuracion deth provedor de notificacions d’aguesta app.
Telegram a tornat ua error en tractar era demanda.
Telegram a refusat er identificador de notificacions deth dispositiu.
Telegram non a pogut validar era session d’aguest compde.
Telegram a limitat temporaument aguestes demandes.
Apple non a pogut registrar eth dispositiu entà recéber avisi.
Non i a cap de còdi d’error disponible entà aguesta verificacion.
Còdi: {code}.
Restablir
Liquid Glass natiu
Emplegar es contraròtles de veire natius d’Apple en iOS 26 o posterior. Respècte Redusir transparéncia e Redusir moviment. Desactivat per defaut.
Connècta-te entà anar ath messatge.
Daurir en lector deth sistèma
Se mòstre ua previsualizacion. Torna-ac a ensajar entà cargar era qualitat causida.
Tipe de contengut
Qualitat des fotos
Restablir es ajustaments d’aspècte
Restablir es ajustaments de personalizacion
Restablir toti es ajustaments
Se restabliràn toti es ajustaments d’aguesta app en aguest dispositiu. Es tons compdes, sessions, messatges e blocatge de seguretat se conservaràn. Es ajustaments sauvadi en Telegram non cambiaràn.
Se restabliràn es ajustaments d’aguesta seccion en aguest dispositiu. Es tons compdes, sessions, messatges e blocatge de seguretat se conservaràn. Es ajustaments sauvadi en Telegram non cambiaràn.
Color des contraròtles
Decoracion de títols e menús
Títol dera lista de chats
Accion dera capçalera
Composicion dera interfàcia
Estil des contraròtles
Entre claudàtors
Sense claudàtors
Icònes
Navegacion
Menú
Onglets inferiors
Navegacion principau
Alinhament dera capçalera
Quèrra
Separadors de chats
Discontinus
Continus
Cap
Color des títols
Color segondària
Color des panèus
Color des separadors
Color des comptadors
Nautada minima des chats (px)
Talha des fotos ena lista (px)
Marge des separadors (px)
Gruish des títols
Amplada maxima des bodorles (%)
Mostrar er estat en linha dera connexion
Noms des remetents enes chats privadi
Bòrds des bodorles
Restablir era composicion
Zèro mantie era talha abituau. Aguestes opcions sonque cambien er aspècte en aguest dispositiu.
Partejar damb Apple TV
Daurir tèma
Activar tèmes
Cercar tèmes
Tèma nau
Debat ligat
Desactivar tèmes
Causir un tèma
Suprimir tèma
Vòs suprimir aguest tèma e toti es sòns messatges?
Non pòs escríuer en aguest tèma.
Nom deth tèma
Organizar eth grop per tèmes
Organizar aguest grop per tèmes. Un grop basic se convertirà en supergrop.
Aguest tèma ei barrat.
Toti es tèmes
Tornar a mostrar toti es messatges amassa
Tornar a daurir tèma
Barrar tèma
Mostrar Generau
Amagar Generau
Menú deth chat
Fichèr d’àudio
Marcar coma legit o non legit
Archivar o desarchivar
Fixar o desfixar
Sense accion
Cercar enes ajustaments
SF Compact (s’ei installada)
Politica de privacitat
Suprimir eth mèn compde de Telegram
Contunhar en Telegram entà confirmar era supression definitiva
Denonciar messatge
Denóncia mandada a Telegram.
Comentari
Cèrques recentes
Esborrar es cèrques recentes
Chats frequents
Restablir eth nom dera app
Editat eth
Previsualizar es fotos
En esguitlar un chat cap ara quèrra
En esguitlar un chat cap ara dreta
Noms de chats entà Siri
Siri poderà emplegar es noms des chats que seleccionnes en aguest compde.
Desmarcar-les totes
Nom visible dera app
Color des bodorles recebudes
Color des bodorles mandades
Entrant
Sortint
Album
Emplegar es hons de chat de Telegram quan siguen disponibles
Non i a notificacions recentes.
Netejar
Istoric esborrat.
Audiéncia
Color o degradat
Restaurar eth predeterminat
Tanben en Telegram
Moviment
Desenfocament
Rotacion
Intensitat
Aplicar en
Sauvar en Fichèrs
Sauvar ena galeria
Reprénher
Suprimir fichèr
Vòs suprimir eth fichèr descargat? Non se pòt desfer.
Sauvat ena galeria.
Anar ath descargament
Gestionar en Descargaments
Daurir Fòtos
Daurir ena galeria
Daurir era aplicacion Fichèrs
Daurir era còpia sauvada
Era còpia sauvada ja non ei disponibla.
Anar ath messatge
Tornar a descargar
""",
    'an': """
Imachen sobre imachen
A imachen sobre imachen no ye disponible.
Fixacions locals ilimitadas (nomás en este dispositivo)
Puyar a fixación
Baixar a fixación
Monocromo
Grandaria d’os mensaches (px)
Grandaria d’a capeza (px)
Grandaria d’os nombres (px)
Grandaria d’a vista previa (px)
Grandaria d’os metadatos (px)
Interlinia d’os mensaches (%)
Separación entre mensaches (px)
Replen horizontal d’os mensaches (px)
Replen vertical d’os mensaches (px)
Altura minima d’os botons (px)
Linias de vista previa
Aliniación d’as bambollas
Seguntes o remitent
Todas a l’inicio
Todas a la fin
Fotos en a lista de chats
Horas en a lista de chats
Contadors en a lista de chats
Texto d’os mensaches recibius
Texto d’os mensaches ninviaus
Metadatos d’os mensaches recibius
Metadatos d’os mensaches ninviaus
Texto y lechibilidat
Navegación y controls
Lista de chats
Mensaches y bambollas
Colors d’a interfaz y d’os mensaches
Vista previa de l’aspecto
Conversa d’eixemplo
Esta vista previa permite comprebar a grandaria y as linias antes de tornar a los tuyos chats.
Asinas se veyerá un mensache recibiu con a tuya configuración.
Y asinas se veyerá a tuya respuesta.
Eixemplo
Zero hereda a grandaria cheneral. As grandarias independients no cambean a fuent triada.
Os fondos d’as bambollas se cambean con as colors d’Aspecto.
Telegram ha limitau temporalment as descargas. Aspera antes de tornar a intentar-lo.
Fer servir mas dialogos d’o sistema
Cancelando…
A privacidat d’os avisos ye pendient de confirmación. L’app tornará a intentar-lo; isto no anula os rechistros que Telegram ya ha acceptau.
En cola
Descarga completada
Descarga fallida
Descarga cancelada
Ubrindo…
Preparando pa compartir…
Progreso d’a descarga
Tornar a intentar dende o comienzo
No i hai descargas.
Este fichero ye protechiu u a cuenta ya no ye disponible.
A descarga s’ha interrumpiu por falta de respuesta. Puetz tornar a intentar-la.
A descarga s’ha interrumpiu. Comprueba a connexión y torna a intentar-lo.
No i hai espacio suficient pa alzar o fichero.
O fichero ya no ye disponible.
No s’ha puesto completar a descarga. Puetz tornar a intentar-la.
No s’ha puesto ubrir o fichero. Puetz alzar-lo u compartir-lo.
Puetz zarrar este panel. As descargas continarán mientres l’app sía activa.
No s’ha puesto consultar a descarga. Torna a intentar-lo.
No s’ha puesto empecipiar a descarga. Comprueba a connexión y torna a intentar-lo.
No s’ha puesto completar esta acción. Torna a intentar-lo.
Comprebar notificacions
O sistema ha concediu o permiso de notificacions.
Permiso d’o sistema: sin comprebar.
Esta comprebación consulta o rechistro. No ninvia garra notificación de prueba.
As notificacions son desactivadas en esta app.
Permiso denegau. Activa as notificacions en os Achustes d’o sistema.
Encara no s’ha concediu permiso pa las notificacions.
Telegram ha acceptau o rechistro de {count} cuenta(s).
L’activación d’as notificacions no s’ha completau. L’app tornará a intentar-lo automaticament.
Connecta una cuenta pa comprebar o rechistro de notificacions.
O sistema no ha puesto activar as notificacions.
Asperando que se complete o rechistro de notificacions.
Entorno d’Apple: desembolique.
Entorno d’Apple: distribución.
Si no amaneixen avisos, revisa o permiso de notificacions y os modos de concentración en os Achustes d’o sistema.
No s’ha puesto consultar o estau. Torna a intentar-lo.
No s’ha puesto completar l’activación d’as notificacions.
Cuentas rechistradas en Telegram: {registered}. Cuentas connectadas: {connected}.
Paso: permiso de notificacions d’o sistema.
Paso: rechistro d’o dispositivo con Apple.
Paso: rechistro d’o dispositivo con o sistema.
Paso: privacidat d’os avisos en Telegram.
Paso: rechistro con Telegram.
Paso: activación d’as notificacions.
O sistema no ha autorizau os avisos.
Falta solicitar o permiso de notificacions.
No s’ha puesto consultar o permiso de notificacions d’o sistema.
Telegram no ha confirmau a configuración de privacidat d’os avisos.
Telegram no ha confirmau o rechistro d’este dispositivo.
A solicitut no ha recibiu respuesta a tiempo.
A connexión ha fallau entre a solicitut.
L’app no ha puesto preparar u procesar a solicitut.
L’activación ha fallau por una error no identificada.
Falta en Telegram a configuración d’o proveyedor de notificacions d’esta app.
Telegram ha tornau una error en procesar a solicitut.
Telegram ha refusau l’identificador de notificacions d’o dispositivo.
Telegram no ha puesto validar a sesión d’esta cuenta.
Telegram ha limitau temporalment estas solicitutz.
Apple no ha puesto rechistrar o dispositivo pa recibir avisos.
No i hai garra codigo d’error disponible pa esta comprebación.
Codigo: {code}.
Restablir
Liquid Glass nativo
Fer servir os controls de cristal nativos d’Apple en iOS 26 u posterior. Respecta Reducir transparencia y Reducir movimiento. Desactivau por defecto.
Connecta-te pa ir ta o mensache.
Ubrir en o reproductor d’o sistema
Se amuestra una vista previa. Torna a intentar-lo pa cargar a calidat triada.
Tipo de conteniu
Calidat d’as fotos
Restablir a configuración de l’aspecto
Restablir a configuración de personalización
Restablir toda a configuración
Se restablirá toda a configuración d’esta app en este dispositivo. As tuyas cuentas, sesions, mensaches y bloqueyo de seguranza se conservarán. A configuración alzada en Telegram no cambiará.
Se restablirá a configuración d’esta sección en este dispositivo. As tuyas cuentas, sesions, mensaches y bloqueyo de seguranza se conservarán. A configuración alzada en Telegram no cambiará.
Color d’os controls
Decoración de titols y menús
Titol d’a lista de chats
Acción d’a capeza
Composición d’a interfaz
Estilo d’os controls
Entre gafetz
Sin gafetz
Iconos
Navegación
Menú
Pestanyas inferiors
Navegación principal
Aliniación d’a capeza
Cucha
Separadors de chats
Discontinos
Continos
Garra
Color d’os titols
Color secundaria
Color d’os panels
Color d’os separadors
Color d’os contadors
Altura minima d’os chats (px)
Grandaria d’as fotos en a lista (px)
Marguin d’os separadors (px)
Gruixo d’os titols
Amplaria maxima d’as bambollas (%)
Amostrar l’estau en linia d’a connexión
Nombres d’os remitents en chats privaus
Bordes d’as bambollas
Restablir a composición
Zero mantiene a grandaria habitual. Estas opcions nomás cambean l’aspecto en este dispositivo.
Compartir con l’Apple TV
Ubrir tema
Activar temas
Buscar temas
Nuevo tema
Debat vinculau
Desactivar temas
Triar un tema
Eliminar tema
Quiers eliminar este tema y totz os suyos mensaches?
No puetz escribir en este tema.
Nombre d’o tema
Organizar o grupo por temas
Organizar este grupo por temas. Un grupo basico se convertirá en supergrupo.
Este tema ye zarrau.
Totz os temas
Tornar a amostrar totz os mensaches chuntos
Reubrir tema
Zarrar tema
Amostrar Cheneral
Amagar Cheneral
Menú d’o chat
Fichero d’audio
Marcar como leyiu u no leyiu
Archivar u desarchivar
Fixar u desfixar
Sin acción
Buscar en os achustes
SF Compact (si ye instalada)
Politica de privacidat
Eliminar a mía cuenta de Telegram
Continar en Telegram pa confirmar a eliminación definitiva
Denunciar mensache
Denuncia ninviada a Telegram.
Comentario
Busquedas recients
Borrar as busquedas recients
Chats freqüents
Restablir o nombre de l’app
Editau o
Vista previa d’as fotos
En esbarrar un chat enta la cucha
En esbarrar un chat enta la dreita
Nombres de chats pa Siri
Siri podrá fer servir os nombres d’os chats que triyes en esta cuenta.
Desmarcar totz
Nombre visible de l’app
Color d’as bambollas recibidas
Color d’as bambollas ninviadas
Dentrant
Salient
Album
Fer servir os fondos de chat de Telegram quan sían disponibles
No i hai notificacions recients.
Limpiar
Historial borrau.
Audiencia
Color u degradau
Restaurar o predeterminau
Tamién en Telegram
Movimiento
Desenfoque
Rotación
Intensidat
Aplicar en
Alzar en Fichers
Alzar en a galería
Reprener
Eliminar fichero
Quiers eliminar o fichero descargau? No se puede desfer.
Alzau en a galería.
Ir a la descarga
Chestionar en Descargas
Ubrir Fotos
Ubrir en a galería
Ubrir l'app Fichers
Ubrir a copia alzada
A copia alzada ya no ye disponible.
Ir a lo mensache
Descargar de nuevas
""",
    'ar': """
صورة داخل صورة
وضع صورة داخل صورة غير متاح.
تثبيتات محلية غير محدودة (على هذا الجهاز فقط)
نقل التثبيت للأعلى
نقل التثبيت للأسفل
أحادي اللون
حجم الرسائل (px)
حجم الترويسة (px)
حجم الأسماء (px)
حجم المعاينة (px)
حجم البيانات الوصفية (px)
تباعد أسطر الرسائل (%)
المسافة بين الرسائل (px)
الحشو الأفقي للرسائل (px)
الحشو العمودي للرسائل (px)
الحد الأدنى لارتفاع الأزرار (px)
أسطر المعاينة
محاذاة الفقاعات
حسب المرسل
الكل في البداية
الكل في النهاية
الصور في قائمة الدردشات
الأوقات في قائمة الدردشات
العدادات في قائمة الدردشات
نص الرسائل الواردة
نص الرسائل الصادرة
البيانات الوصفية للرسائل الواردة
البيانات الوصفية للرسائل الصادرة
النص وسهولة القراءة
التنقل وعناصر التحكم
قائمة الدردشات
الرسائل والفقاعات
ألوان الواجهة والرسائل
معاينة المظهر
محادثة نموذجية
تتيح لك هذه المعاينة التحقق من الحجم والأسطر قبل العودة إلى دردشاتك.
هكذا ستبدو الرسالة الواردة بإعداداتك.
وهكذا سيبدو ردك.
مثال
الصفر يأخذ الحجم العام. الأحجام المستقلة لا تغيّر الخط الذي اخترته.
تُغيَّر خلفيات الفقاعات من ألوان المظهر.
قيّد Telegram التنزيلات مؤقتًا. انتظر قبل المحاولة مجددًا.
استخدام المزيد من مربعات حوار النظام
جارٍ الإلغاء…
خصوصية الإشعارات بانتظار التأكيد. سيعيد التطبيق المحاولة؛ ولا يُلغي ذلك التسجيلات التي قبلها Telegram بالفعل.
في قائمة الانتظار
اكتمل التنزيل
فشل التنزيل
أُلغي التنزيل
جارٍ الفتح…
جارٍ التحضير للمشاركة…
تقدّم التنزيل
إعادة المحاولة من البداية
لا توجد تنزيلات.
هذا الملف محمي أو لم يعد الحساب متاحًا.
توقف التنزيل لعدم وصول رد. يمكنك إعادة المحاولة.
توقف التنزيل. تحقق من الاتصال وحاول مجددًا.
لا توجد مساحة كافية لحفظ الملف.
لم يعد الملف متاحًا.
تعذّر إكمال التنزيل. يمكنك إعادة المحاولة.
تعذّر فتح الملف. يمكنك حفظه أو مشاركته.
يمكنك إغلاق هذه اللوحة. ستستمر التنزيلات ما دام التطبيق نشطًا.
تعذّر التحقق من التنزيل. حاول مجددًا.
تعذّر بدء التنزيل. تحقق من الاتصال وحاول مجددًا.
تعذّر إكمال هذا الإجراء. حاول مجددًا.
التحقق من الإشعارات
منح النظام إذن الإشعارات.
إذن النظام: لم يُتحقق منه.
يقرأ هذا الفحص حالة التسجيل فقط. ولا يرسل إشعارًا تجريبيًا.
الإشعارات متوقفة في هذا التطبيق.
رُفض الإذن. فعّل الإشعارات من إعدادات النظام.
لم يُمنح إذن الإشعارات بعد.
قبل Telegram تسجيل {count} حساب.
لم يكتمل تفعيل الإشعارات. سيعيد التطبيق المحاولة تلقائيًا.
اربط حسابًا للتحقق من تسجيل الإشعارات.
تعذّر على النظام تفعيل الإشعارات.
بانتظار اكتمال تسجيل الإشعارات.
بيئة Apple: التطوير.
بيئة Apple: التوزيع.
إذا لم تظهر التنبيهات، فتحقق من إذن الإشعارات وأوضاع التركيز في إعدادات النظام.
تعذّر التحقق من الحالة. حاول مجددًا.
تعذّر إكمال تفعيل الإشعارات.
الحسابات المسجلة في Telegram: {registered}. الحسابات المتصلة: {connected}.
الخطوة: إذن إشعارات النظام.
الخطوة: تسجيل الجهاز لدى Apple.
الخطوة: تسجيل الجهاز لدى النظام.
الخطوة: خصوصية الإشعارات في Telegram.
الخطوة: التسجيل في Telegram.
الخطوة: تفعيل الإشعارات.
لم يسمح النظام بالإشعارات.
ما زال يلزم طلب إذن الإشعارات.
تعذّر التحقق من إذن إشعارات النظام.
لم يؤكد Telegram إعدادات خصوصية الإشعارات.
لم يؤكد Telegram تسجيل هذا الجهاز.
لم يصل رد على الطلب في الوقت المحدد.
فشل الاتصال أثناء الطلب.
تعذّر على التطبيق تحضير الطلب أو معالجته.
فشل التفعيل بسبب خطأ غير معروف.
إعداد مزوّد الإشعارات لهذا التطبيق غير موجود في Telegram.
أعاد Telegram خطأً أثناء معالجة الطلب.
رفض Telegram معرّف إشعارات الجهاز.
تعذّر على Telegram التحقق من جلسة هذا الحساب.
قيّد Telegram هذه الطلبات مؤقتًا.
تعذّر على Apple تسجيل الجهاز للإشعارات.
لا يتوفر رمز خطأ لهذا الفحص.
الرمز: {code}.
إعادة تعيين
Liquid Glass الأصلي
استخدام عناصر التحكم الزجاجية الأصلية من Apple في iOS 26 أو أحدث. يراعي «تقليل الشفافية» و«تقليل الحركة». متوقف افتراضيًا.
اتصل للانتقال إلى الرسالة.
فتح في مشغّل النظام
تُعرض معاينة. أعد المحاولة لتحميل الجودة المحددة.
نوع المحتوى
جودة الصور
إعادة تعيين إعدادات المظهر
إعادة تعيين إعدادات التخصيص
إعادة تعيين كل الإعدادات
ستُعاد كل إعدادات هذا التطبيق على هذا الجهاز إلى وضعها الافتراضي. ستُحفظ حساباتك وجلساتك ورسائلك وقفل الأمان. لن تتغير الإعدادات المحفوظة في Telegram.
ستُعاد إعدادات هذا القسم على هذا الجهاز إلى وضعها الافتراضي. ستُحفظ حساباتك وجلساتك ورسائلك وقفل الأمان. لن تتغير الإعدادات المحفوظة في Telegram.
لون عناصر التحكم
زخرفة العناوين والقوائم
عنوان قائمة الدردشات
إجراء الترويسة
تخطيط الواجهة
نمط عناصر التحكم
بين أقواس مربعة
بلا أقواس
الأيقونات
التنقل
القائمة
علامات تبويب سفلية
التنقل الرئيسي
محاذاة الترويسة
اليسار
فواصل الدردشات
متقطعة
متصلة
لا شيء
لون العناوين
اللون الثانوي
لون اللوحات
لون الفواصل
لون العدادات
الحد الأدنى لارتفاع الدردشات (px)
حجم الصور في القائمة (px)
إزاحة الفواصل (px)
سماكة العناوين
أقصى عرض للفقاعات (%)
إظهار حالة الاتصال
أسماء المرسلين في الدردشات الخاصة
حدود الفقاعات
إعادة تعيين التخطيط
الصفر يُبقي الحجم المعتاد. هذه الخيارات تغيّر المظهر على هذا الجهاز فقط.
مشاركة مع Apple TV
فتح الموضوع
تفعيل المواضيع
البحث في المواضيع
موضوع جديد
نقاش مرتبط
إيقاف المواضيع
اختر موضوعًا
حذف الموضوع
هل تريد حذف هذا الموضوع وكل رسائله؟
لا يمكنك الكتابة في هذا الموضوع.
اسم الموضوع
تنظيم المجموعة في مواضيع
تنظيم هذه المجموعة في مواضيع. ستُرقّى المجموعة العادية إلى مجموعة خارقة.
هذا الموضوع مغلق.
كل المواضيع
إظهار كل الرسائل معًا من جديد
إعادة فتح الموضوع
إغلاق الموضوع
إظهار «عام»
إخفاء «عام»
قائمة الدردشة
ملف صوتي
وضع علامة مقروءة أو غير مقروءة
أرشفة أو إلغاء الأرشفة
تثبيت أو إلغاء التثبيت
بلا إجراء
البحث في الإعدادات
SF Compact (إن كان مثبتًا)
سياسة الخصوصية
حذف حسابي على Telegram
المتابعة إلى Telegram لتأكيد الحذف النهائي
الإبلاغ عن الرسالة
أُرسل البلاغ إلى Telegram.
تعليق
عمليات البحث الأخيرة
مسح عمليات البحث الأخيرة
الدردشات المتكررة
إعادة تعيين اسم التطبيق
عُدّلت في
معاينة الصور
عند سحب دردشة إلى اليسار
عند سحب دردشة إلى اليمين
أسماء الدردشات لـ Siri
يمكن لـ Siri استخدام أسماء الدردشات التي تختارها في هذا الحساب.
إلغاء تحديد الكل
اسم التطبيق الظاهر
لون الفقاعات الواردة
لون الفقاعات الصادرة
واردة
صادرة
ألبوم
استخدام خلفيات دردشات Telegram عند توفرها
لا توجد إشعارات حديثة.
مسح
مُسح السجل.
الجمهور
لون / تدرج
استعادة الافتراضي
في Telegram أيضًا
الحركة
التمويه
التدوير
الشدة
تطبيق على
الحفظ في الملفات
الحفظ في المعرض
استئناف
حذف الملف
هل تريد حذف الملف الذي نُزِّل؟ لا يمكن التراجع عن ذلك.
حُفظ في المعرض.
الانتقال إلى التنزيل
الإدارة في التنزيلات
فتح الصور
فتح في المعرض
فتح تطبيق الملفات
فتح النسخة المحفوظة
لم تعد النسخة المحفوظة متاحة.
الانتقال إلى الرسالة
التنزيل مرة أخرى
""",
    'fr': """
Image dans l’image
L’image dans l’image n’est pas disponible.
Épingles locales illimitées (cet appareil uniquement)
Monter l’épingle
Descendre l’épingle
Monochrome
Taille des messages (px)
Taille de l’en-tête (px)
Taille des noms (px)
Taille de l’aperçu (px)
Taille des métadonnées (px)
Interligne des messages (%)
Espace entre les messages (px)
Marge horizontale des messages (px)
Marge verticale des messages (px)
Hauteur minimale des boutons (px)
Lignes d’aperçu
Alignement des bulles
Selon l’expéditeur
Toutes au début
Toutes à la fin
Photos dans la liste des chats
Heures dans la liste des chats
Compteurs dans la liste des chats
Texte des messages reçus
Texte des messages envoyés
Métadonnées des messages reçus
Métadonnées des messages envoyés
Texte et lisibilité
Navigation et commandes
Liste des chats
Messages et bulles
Couleurs de l’interface et des messages
Aperçu de l’apparence
Conversation d’exemple
Cet aperçu permet de vérifier la taille et les lignes avant de revenir à vos chats.
Voici à quoi ressemblera un message reçu avec vos réglages.
Et voici à quoi ressemblera votre réponse.
Exemple
Zéro reprend la taille générale. Les tailles indépendantes ne changent pas la police choisie.
Les fonds des bulles se changent avec les couleurs d’Apparence.
Telegram a temporairement limité les téléchargements. Attendez avant de réessayer.
Utiliser davantage les boîtes de dialogue du système
Annulation…
La confidentialité des notifications attend une confirmation. L’app réessaiera ; cela n’annule pas les enregistrements déjà acceptés par Telegram.
En attente
Téléchargement terminé
Échec du téléchargement
Téléchargement annulé
Ouverture…
Préparation du partage…
Progression du téléchargement
Réessayer depuis le début
Aucun téléchargement.
Ce fichier est protégé ou le compte n’est plus disponible.
Le téléchargement s’est interrompu faute de réponse. Vous pouvez le relancer.
Le téléchargement s’est interrompu. Vérifiez la connexion et réessayez.
Il n’y a pas assez d’espace pour enregistrer le fichier.
Le fichier n’est plus disponible.
Le téléchargement n’a pas pu aboutir. Vous pouvez le relancer.
Le fichier n’a pas pu être ouvert. Vous pouvez l’enregistrer ou le partager.
Vous pouvez fermer ce panneau. Les téléchargements continueront tant que l’app est active.
Impossible de consulter le téléchargement. Réessayez.
Impossible de lancer le téléchargement. Vérifiez la connexion et réessayez.
Cette action n’a pas pu aboutir. Réessayez.
Vérifier les notifications
Autorisation des notifications accordée par le système.
Autorisation du système : non vérifiée.
Cette vérification consulte l’enregistrement. Elle n’envoie pas de notification de test.
Les notifications sont désactivées dans cette app.
Autorisation refusée. Activez les notifications dans les Réglages du système.
L’autorisation des notifications n’a pas encore été accordée.
Telegram a accepté l’enregistrement de {count} compte(s).
L’activation des notifications n’est pas terminée. L’app réessaiera automatiquement.
Connectez un compte pour vérifier l’enregistrement des notifications.
Le système n’a pas pu activer les notifications.
En attente de la fin de l’enregistrement des notifications.
Environnement Apple : développement.
Environnement Apple : distribution.
Si aucune alerte n’apparaît, vérifiez l’autorisation des notifications et les modes de concentration dans les Réglages du système.
Impossible de consulter l’état. Réessayez.
L’activation des notifications n’a pas pu aboutir.
Comptes enregistrés auprès de Telegram : {registered}. Comptes connectés : {connected}.
Étape : autorisation des notifications du système.
Étape : enregistrement de l’appareil auprès d’Apple.
Étape : enregistrement de l’appareil auprès du système.
Étape : confidentialité des notifications sur Telegram.
Étape : enregistrement auprès de Telegram.
Étape : activation des notifications.
Le système n’a pas autorisé les notifications.
L’autorisation des notifications reste à demander.
Impossible de consulter l’autorisation des notifications du système.
Telegram n’a pas confirmé les réglages de confidentialité des notifications.
Telegram n’a pas confirmé l’enregistrement de cet appareil.
La demande n’a pas reçu de réponse à temps.
La connexion a échoué pendant la demande.
L’app n’a pas pu préparer ou traiter la demande.
L’activation a échoué à cause d’une erreur non identifiée.
La configuration du fournisseur de notifications de cette app manque dans Telegram.
Telegram a renvoyé une erreur en traitant la demande.
Telegram a refusé l’identifiant de notifications de l’appareil.
Telegram n’a pas pu valider la session de ce compte.
Telegram a temporairement limité ces demandes.
Apple n’a pas pu enregistrer l’appareil pour les notifications.
Aucun code d’erreur n’est disponible pour cette vérification.
Code : {code}.
Réinitialiser
Liquid Glass natif
Utiliser les commandes en verre natives d’Apple sous iOS 26 ou version ultérieure. Respecte Réduire la transparence et Réduire les animations. Désactivé par défaut.
Connectez-vous pour aller au message.
Ouvrir dans le lecteur du système
Un aperçu est affiché. Réessayez pour charger la qualité choisie.
Type de contenu
Qualité des photos
Réinitialiser les réglages d’apparence
Réinitialiser les réglages de personnalisation
Réinitialiser tous les réglages
Tous les réglages de cette app seront réinitialisés sur cet appareil. Vos comptes, sessions, messages et verrouillage de sécurité seront conservés. Les réglages enregistrés dans Telegram ne changeront pas.
Les réglages de cette section seront réinitialisés sur cet appareil. Vos comptes, sessions, messages et verrouillage de sécurité seront conservés. Les réglages enregistrés dans Telegram ne changeront pas.
Couleur des commandes
Décoration des titres et des menus
Titre de la liste des chats
Action de l’en-tête
Disposition de l’interface
Style des commandes
Entre crochets
Sans crochets
Icônes
Navigation
Menu
Onglets du bas
Navigation principale
Alignement de l’en-tête
Gauche
Séparateurs des chats
Pointillés
Continus
Aucun
Couleur des titres
Couleur secondaire
Couleur des panneaux
Couleur des séparateurs
Couleur des compteurs
Hauteur minimale des chats (px)
Taille des photos de la liste (px)
Retrait des séparateurs (px)
Graisse des titres
Largeur maximale des bulles (%)
Afficher l’état de la connexion en ligne
Noms des expéditeurs dans les chats privés
Bordures des bulles
Réinitialiser la disposition
Zéro garde la taille habituelle. Ces options ne changent l’apparence que sur cet appareil.
Partager avec Apple TV
Ouvrir le sujet
Activer les sujets
Rechercher des sujets
Nouveau sujet
Discussion liée
Désactiver les sujets
Choisir un sujet
Supprimer le sujet
Supprimer ce sujet et tous ses messages ?
Vous ne pouvez pas écrire dans ce sujet.
Nom du sujet
Organiser le groupe en sujets
Organiser ce groupe en sujets. Un groupe simple deviendra un supergroupe.
Ce sujet est fermé.
Tous les sujets
Afficher à nouveau tous les messages ensemble
Rouvrir le sujet
Fermer le sujet
Afficher Général
Masquer Général
Menu du chat
Fichier audio
Marquer comme lu ou non lu
Archiver ou désarchiver
Épingler ou désépingler
Aucune action
Rechercher dans les réglages
SF Compact (si installée)
Politique de confidentialité
Supprimer mon compte Telegram
Continuer dans Telegram pour confirmer la suppression définitive
Signaler le message
Signalement envoyé à Telegram.
Commentaire
Recherches récentes
Effacer les recherches récentes
Chats fréquents
Rétablir le nom de l’app
Modifié le
Aperçu des photos
Glisser un chat vers la gauche
Glisser un chat vers la droite
Noms des chats pour Siri
Siri pourra utiliser les noms des chats que vous sélectionnez dans ce compte.
Tout désélectionner
Nom affiché de l’app
Couleur des bulles reçues
Couleur des bulles envoyées
Reçu
Envoyé
Album
Utiliser les fonds de chat de Telegram lorsqu’ils sont disponibles
Aucune notification récente.
Effacer
Historique effacé.
Audience
Couleur / dégradé
Rétablir par défaut
Aussi dans Telegram
Mouvement
Flou
Rotation
Intensité
Appliquer à
Enregistrer dans Fichiers
Enregistrer dans la galerie
Reprendre
Supprimer le fichier
Supprimer le fichier téléchargé ? Cette action est irréversible.
Enregistré dans la galerie.
Aller au téléchargement
Gérer dans Téléchargements
Ouvrir Photos
Ouvrir dans la galerie
Ouvrir l'app Fichiers
Ouvrir la copie enregistrée
La copie enregistrée n'est plus disponible.
Aller au message
Télécharger à nouveau
""",
    'nl': """
Beeld-in-beeld
Beeld-in-beeld is niet beschikbaar.
Onbeperkte lokale vastgezette items (alleen dit apparaat)
Vastgezet item omhoog
Vastgezet item omlaag
Monochroom
Grootte van berichten (px)
Grootte van koptekst (px)
Grootte van namen (px)
Grootte van voorvertoning (px)
Grootte van metagegevens (px)
Regelhoogte van berichten (%)
Ruimte tussen berichten (px)
Horizontale opvulling van berichten (px)
Verticale opvulling van berichten (px)
Minimale knophoogte (px)
Regels in voorvertoning
Uitlijning van ballonnen
Per afzender
Allemaal aan het begin
Allemaal aan het eind
Foto’s in de chatlijst
Tijden in de chatlijst
Tellers in de chatlijst
Tekst van ontvangen berichten
Tekst van verzonden berichten
Metagegevens van ontvangen berichten
Metagegevens van verzonden berichten
Tekst en leesbaarheid
Navigatie en bediening
Chatlijst
Berichten en ballonnen
Kleuren van interface en berichten
Voorvertoning van weergave
Voorbeeldgesprek
Met deze voorvertoning controleer je grootte en regels voordat je teruggaat naar je chats.
Zo ziet een ontvangen bericht eruit met je instellingen.
En zo ziet je antwoord eruit.
Voorbeeld
Nul neemt de algemene grootte over. Losse groottes veranderen het gekozen lettertype niet.
Ballonachtergronden wijzig je met de kleuren bij Weergave.
Telegram heeft downloads tijdelijk beperkt. Wacht even voordat je het opnieuw probeert.
Meer systeemdialogen gebruiken
Annuleren…
Privacy van meldingen wacht op bevestiging. De app probeert het opnieuw; dit maakt registraties die Telegram al heeft geaccepteerd niet ongeldig.
In wachtrij
Download voltooid
Download mislukt
Download geannuleerd
Openen…
Voorbereiden om te delen…
Downloadvoortgang
Opnieuw vanaf het begin
Geen downloads.
Dit bestand is beveiligd of het account is niet meer beschikbaar.
De download is gestopt omdat er geen antwoord kwam. Je kunt het opnieuw proberen.
De download is gestopt. Controleer je verbinding en probeer het opnieuw.
Er is niet genoeg ruimte om het bestand op te slaan.
Het bestand is niet meer beschikbaar.
De download kon niet worden voltooid. Je kunt het opnieuw proberen.
Het bestand kon niet worden geopend. Je kunt het bewaren of delen.
Je kunt dit paneel sluiten. Downloads gaan door zolang de app actief is.
De download kon niet worden gecontroleerd. Probeer het opnieuw.
De download kon niet worden gestart. Controleer je verbinding en probeer het opnieuw.
Deze actie kon niet worden voltooid. Probeer het opnieuw.
Meldingen controleren
Meldingstoestemming verleend door het systeem.
Systeemtoestemming: niet gecontroleerd.
Deze controle leest de registratiestatus. Er wordt geen testmelding verstuurd.
Meldingen staan uit in deze app.
Toestemming geweigerd. Zet meldingen aan in de systeeminstellingen.
Er is nog geen toestemming voor meldingen verleend.
Telegram heeft de registratie van {count} account(s) geaccepteerd.
Het activeren van meldingen is niet voltooid. De app probeert het automatisch opnieuw.
Koppel een account om de meldingsregistratie te controleren.
Het systeem kon meldingen niet inschakelen.
Wachten tot de meldingsregistratie is voltooid.
Apple-omgeving: ontwikkeling.
Apple-omgeving: distributie.
Als er geen meldingen verschijnen, controleer dan de meldingstoestemming en de focusmodi in de systeeminstellingen.
De status kon niet worden gecontroleerd. Probeer het opnieuw.
Het activeren van meldingen kon niet worden voltooid.
Accounts geregistreerd bij Telegram: {registered}. Verbonden accounts: {connected}.
Stap: meldingstoestemming van het systeem.
Stap: apparaatregistratie bij Apple.
Stap: apparaatregistratie bij het systeem.
Stap: privacy van meldingen in Telegram.
Stap: registratie bij Telegram.
Stap: meldingen activeren.
Het systeem heeft geen meldingen toegestaan.
Meldingstoestemming moet nog worden aangevraagd.
De meldingstoestemming van het systeem kon niet worden gecontroleerd.
Telegram heeft de privacyinstellingen voor meldingen niet bevestigd.
Telegram heeft de registratie van dit apparaat niet bevestigd.
Het verzoek kreeg niet op tijd antwoord.
De verbinding is tijdens het verzoek mislukt.
De app kon het verzoek niet voorbereiden of verwerken.
Activeren is mislukt door een onbekende fout.
De configuratie van de meldingsprovider van deze app ontbreekt in Telegram.
Telegram gaf een fout bij het verwerken van het verzoek.
Telegram heeft de meldings-ID van het apparaat geweigerd.
Telegram kon de sessie van dit account niet valideren.
Telegram heeft deze verzoeken tijdelijk beperkt.
Apple kon het apparaat niet registreren voor meldingen.
Er is geen foutcode beschikbaar voor deze controle.
Code: {code}.
Herstellen
Native Liquid Glass
Native glazen bedieningselementen van Apple gebruiken op iOS 26 of nieuwer. Houdt rekening met Verminder transparantie en Verminder beweging. Standaard uit.
Maak verbinding om naar het bericht te gaan.
Openen in systeemspeler
Er wordt een voorvertoning getoond. Probeer opnieuw om de gekozen kwaliteit te laden.
Type inhoud
Fotokwaliteit
Weergave-instellingen herstellen
Personalisatie-instellingen herstellen
Alle instellingen herstellen
Alle instellingen van deze app worden op dit apparaat hersteld. Je accounts, sessies, berichten en beveiligingsvergrendeling blijven behouden. Instellingen die in Telegram zijn opgeslagen, veranderen niet.
De instellingen van dit onderdeel worden op dit apparaat hersteld. Je accounts, sessies, berichten en beveiligingsvergrendeling blijven behouden. Instellingen die in Telegram zijn opgeslagen, veranderen niet.
Kleur van bediening
Decoratie van titels en menu’s
Titel van chatlijst
Actie in koptekst
Indeling van interface
Stijl van bediening
Tussen haken
Zonder haken
Pictogrammen
Navigatie
Menu
Tabbladen onderaan
Hoofdnavigatie
Uitlijning van koptekst
Links
Scheidingslijnen in chats
Gestreept
Doorlopend
Geen
Kleur van titels
Secundaire kleur
Kleur van panelen
Kleur van scheidingslijnen
Kleur van tellers
Minimale chathoogte (px)
Fotogrootte in lijst (px)
Inspringing van scheidingslijnen (px)
Dikte van titels
Maximale ballonbreedte (%)
Onlinestatus van verbinding tonen
Namen van afzenders in privéchats
Randen van ballonnen
Indeling herstellen
Nul houdt de gebruikelijke grootte. Deze opties wijzigen alleen de weergave op dit apparaat.
Delen met Apple TV
Onderwerp openen
Onderwerpen inschakelen
Onderwerpen zoeken
Nieuw onderwerp
Gekoppelde discussie
Onderwerpen uitschakelen
Kies een onderwerp
Onderwerp verwijderen
Dit onderwerp en alle berichten erin verwijderen?
Je kunt niet schrijven in dit onderwerp.
Naam van onderwerp
Groep in onderwerpen indelen
Deze groep in onderwerpen indelen. Een basisgroep wordt een supergroep.
Dit onderwerp is gesloten.
Alle onderwerpen
Alle berichten weer samen tonen
Onderwerp heropenen
Onderwerp sluiten
Algemeen tonen
Algemeen verbergen
Chatmenu
Audiobestand
Markeren als gelezen of ongelezen
Archiveren of uit archief halen
Vastzetten of losmaken
Geen actie
Instellingen doorzoeken
SF Compact (indien geïnstalleerd)
Privacybeleid
Mijn Telegram-account verwijderen
Doorgaan naar Telegram om definitief verwijderen te bevestigen
Bericht melden
Melding verstuurd naar Telegram.
Opmerking
Recente zoekopdrachten
Recente zoekopdrachten wissen
Vaak gebruikte chats
App-naam herstellen
Bewerkt op
Voorvertoning van foto’s
Een chat naar links vegen
Een chat naar rechts vegen
Chatnamen voor Siri
Siri kan de namen gebruiken van de chats die je in dit account selecteert.
Alles deselecteren
Weergavenaam van app
Kleur van ontvangen ballonnen
Kleur van verzonden ballonnen
Inkomend
Uitgaand
Album
Chatachtergronden van Telegram gebruiken indien beschikbaar
Geen recente meldingen.
Wissen
Geschiedenis gewist.
Publiek
Kleur / verloop
Standaard herstellen
Ook in Telegram
Beweging
Vervaging
Rotatie
Intensiteit
Toepassen op
Bewaar in Bestanden
Bewaar in galerij
Hervatten
Bestand verwijderen
Het gedownloade bestand verwijderen? Dit kan niet ongedaan worden gemaakt.
Bewaard in de galerij.
Naar download gaan
Beheren in Downloads
Foto's openen
Openen in galerij
Bestanden-app openen
Opgeslagen kopie openen
De opgeslagen kopie is niet meer beschikbaar.
Naar bericht gaan
Opnieuw downloaden
""",
    'fi': """
Kuva kuvassa
Kuva kuvassa ei ole käytettävissä.
Rajattomat paikalliset kiinnitykset (vain tällä laitteella)
Siirrä kiinnitystä ylös
Siirrä kiinnitystä alas
Yksivärinen
Viestien koko (px)
Otsikon koko (px)
Nimien koko (px)
Esikatselun koko (px)
Metatietojen koko (px)
Viestien riviväli (%)
Viestien välinen tila (px)
Viestien vaakasuora täyte (px)
Viestien pystysuora täyte (px)
Painikkeiden vähimmäiskorkeus (px)
Esikatselurivit
Kuplien tasaus
Lähettäjän mukaan
Kaikki alkuun
Kaikki loppuun
Kuvat keskusteluluettelossa
Ajat keskusteluluettelossa
Laskurit keskusteluluettelossa
Saapuvien viestien teksti
Lähtevien viestien teksti
Saapuvien viestien metatiedot
Lähtevien viestien metatiedot
Teksti ja luettavuus
Navigointi ja säätimet
Keskusteluluettelo
Viestit ja kuplat
Käyttöliittymän ja viestien värit
Ulkoasun esikatselu
Esimerkkikeskustelu
Tällä esikatselulla voit tarkistaa koon ja rivit ennen kuin palaat keskusteluihin.
Tältä saapuva viesti näyttää asetuksillasi.
Ja tältä vastauksesi näyttää.
Esimerkki
Nolla perii yleisen koon. Erilliset koot eivät muuta valittua fonttia.
Kuplien taustat vaihdetaan Ulkoasu-kohdan väreillä.
Telegram on rajoittanut latauksia tilapäisesti. Odota ennen kuin yrität uudelleen.
Käytä enemmän järjestelmän valintaikkunoita
Peruutetaan…
Ilmoitusten yksityisyys odottaa vahvistusta. Sovellus yrittää uudelleen; tämä ei mitätöi Telegramin jo hyväksymiä rekisteröintejä.
Jonossa
Lataus valmis
Lataus epäonnistui
Lataus peruttu
Avataan…
Valmistellaan jakamista…
Latauksen edistyminen
Yritä uudelleen alusta
Ei latauksia.
Tiedosto on suojattu tai tili ei ole enää käytettävissä.
Lataus keskeytyi, koska vastausta ei tullut. Voit yrittää uudelleen.
Lataus keskeytyi. Tarkista yhteys ja yritä uudelleen.
Tila ei riitä tiedoston tallentamiseen.
Tiedosto ei ole enää käytettävissä.
Latausta ei voitu viedä loppuun. Voit yrittää uudelleen.
Tiedostoa ei voitu avata. Voit tallentaa tai jakaa sen.
Voit sulkea tämän paneelin. Lataukset jatkuvat, kun sovellus on aktiivinen.
Latauksen tilaa ei voitu tarkistaa. Yritä uudelleen.
Latausta ei voitu aloittaa. Tarkista yhteys ja yritä uudelleen.
Toimintoa ei voitu suorittaa. Yritä uudelleen.
Tarkista ilmoitukset
Järjestelmä on myöntänyt ilmoitusluvan.
Järjestelmän lupa: tarkistamatta.
Tämä tarkistus lukee rekisteröinnin tilan. Se ei lähetä testi-ilmoitusta.
Ilmoitukset ovat pois päältä tässä sovelluksessa.
Lupa evätty. Ota ilmoitukset käyttöön järjestelmän asetuksissa.
Ilmoituslupaa ei ole vielä myönnetty.
Telegram on hyväksynyt {count} tilin rekisteröinnin.
Ilmoitusten käyttöönotto on kesken. Sovellus yrittää automaattisesti uudelleen.
Yhdistä tili tarkistaaksesi ilmoitusten rekisteröinnin.
Järjestelmä ei voinut ottaa ilmoituksia käyttöön.
Odotetaan ilmoitusten rekisteröinnin valmistumista.
Apple-ympäristö: kehitys.
Apple-ympäristö: jakelu.
Jos ilmoituksia ei näy, tarkista ilmoituslupa ja keskittymistilat järjestelmän asetuksista.
Tilaa ei voitu tarkistaa. Yritä uudelleen.
Ilmoitusten käyttöönottoa ei voitu viedä loppuun.
Telegramiin rekisteröidyt tilit: {registered}. Yhdistetyt tilit: {connected}.
Vaihe: järjestelmän ilmoituslupa.
Vaihe: laitteen rekisteröinti Applelle.
Vaihe: laitteen rekisteröinti järjestelmään.
Vaihe: ilmoitusten yksityisyys Telegramissa.
Vaihe: rekisteröinti Telegramiin.
Vaihe: ilmoitusten käyttöönotto.
Järjestelmä ei ole sallinut ilmoituksia.
Ilmoituslupaa ei ole vielä pyydetty.
Järjestelmän ilmoituslupaa ei voitu tarkistaa.
Telegram ei vahvistanut ilmoitusten yksityisyysasetuksia.
Telegram ei vahvistanut tämän laitteen rekisteröintiä.
Pyyntöön ei saatu vastausta ajoissa.
Yhteys katkesi pyynnön aikana.
Sovellus ei voinut valmistella tai käsitellä pyyntöä.
Käyttöönotto epäonnistui tuntemattoman virheen vuoksi.
Telegramista puuttuu tämän sovelluksen ilmoituspalvelun määritys.
Telegram palautti virheen pyyntöä käsitellessään.
Telegram hylkäsi laitteen ilmoitustunnisteen.
Telegram ei voinut vahvistaa tämän tilin istuntoa.
Telegram on rajoittanut näitä pyyntöjä tilapäisesti.
Apple ei voinut rekisteröidä laitetta ilmoituksia varten.
Tälle tarkistukselle ei ole virhekoodia.
Koodi: {code}.
Palauta
Natiivi Liquid Glass
Käytä Applen natiiveja lasisäätimiä iOS 26:ssa ja uudemmissa. Noudattaa Vähennä läpinäkyvyyttä- ja Vähennä liikettä -asetuksia. Oletuksena pois päältä.
Muodosta yhteys siirtyäksesi viestiin.
Avaa järjestelmän soittimessa
Näytetään esikatselu. Yritä uudelleen ladataksesi valitun laadun.
Sisältötyyppi
Kuvien laatu
Palauta ulkoasuasetukset
Palauta mukautusasetukset
Palauta kaikki asetukset
Kaikki tämän sovelluksen asetukset palautetaan tällä laitteella. Tilit, istunnot, viestit ja suojauslukitus säilyvät. Telegramiin tallennetut asetukset eivät muutu.
Tämän osion asetukset palautetaan tällä laitteella. Tilit, istunnot, viestit ja suojauslukitus säilyvät. Telegramiin tallennetut asetukset eivät muutu.
Säätimien väri
Otsikoiden ja valikoiden koristelu
Keskusteluluettelon otsikko
Otsikon toiminto
Käyttöliittymän asettelu
Säätimien tyyli
Hakasulkeissa
Ilman sulkeita
Kuvakkeet
Navigointi
Valikko
Alavälilehdet
Päänavigointi
Otsikon tasaus
Vasen
Keskustelujen erottimet
Katkoviiva
Yhtenäinen
Ei mitään
Otsikoiden väri
Toissijainen väri
Paneelien väri
Erottimien väri
Laskurien väri
Keskustelujen vähimmäiskorkeus (px)
Luettelon kuvien koko (px)
Erottimien sisennys (px)
Otsikoiden paksuus
Kuplien enimmäisleveys (%)
Näytä yhteyden online-tila
Lähettäjien nimet yksityisissä keskusteluissa
Kuplien reunat
Palauta asettelu
Nolla säilyttää tavallisen koon. Nämä valinnat muuttavat ulkoasua vain tällä laitteella.
Jaa Apple TV:hen
Avaa aihe
Ota aiheet käyttöön
Hae aiheita
Uusi aihe
Linkitetty keskustelu
Poista aiheet käytöstä
Valitse aihe
Poista aihe
Poistetaanko tämä aihe ja kaikki sen viestit?
Et voi kirjoittaa tähän aiheeseen.
Aiheen nimi
Jaa ryhmä aiheisiin
Jaa tämä ryhmä aiheisiin. Perusryhmä muutetaan superryhmäksi.
Tämä aihe on suljettu.
Kaikki aiheet
Näytä kaikki viestit taas yhdessä
Avaa aihe uudelleen
Sulje aihe
Näytä Yleinen
Piilota Yleinen
Keskusteluvalikko
Äänitiedosto
Merkitse luetuksi tai lukemattomaksi
Arkistoi tai palauta arkistosta
Kiinnitä tai irrota
Ei toimintoa
Hae asetuksista
SF Compact (jos asennettu)
Tietosuojakäytäntö
Poista Telegram-tilini
Jatka Telegramiin vahvistaaksesi pysyvän poiston
Ilmoita viestistä
Ilmoitus lähetetty Telegramille.
Kommentti
Viimeisimmät haut
Tyhjennä viimeisimmät haut
Usein käytetyt keskustelut
Palauta sovelluksen nimi
Muokattu
Esikatsele kuvia
Keskustelun pyyhkäisy vasemmalle
Keskustelun pyyhkäisy oikealle
Keskustelujen nimet Sirille
Siri voi käyttää tässä tilissä valitsemiesi keskustelujen nimiä.
Poista kaikki valinnat
Sovelluksen näyttönimi
Saapuvien kuplien väri
Lähtevien kuplien väri
Saapuva
Lähtevä
Albumi
Käytä Telegramin keskustelutaustoja, kun niitä on saatavilla
Ei viimeaikaisia ilmoituksia.
Tyhjennä
Historia tyhjennetty.
Yleisö
Väri / liukuväri
Palauta oletus
Myös Telegramissa
Liike
Sumennus
Kierto
Voimakkuus
Käytä kohteeseen
Tallenna Tiedostot-appiin
Tallenna galleriaan
Jatka
Poista tiedosto
Poistetaanko ladattu tiedosto? Tätä ei voi kumota.
Tallennettu galleriaan.
Siirry lataukseen
Hallitse Latauksissa
Avaa Kuvat
Avaa galleriassa
Avaa Tiedostot-appi
Avaa tallennettu kopio
Tallennettu kopio ei ole enää saatavilla.
Siirry viestiin
Lataa uudelleen
""",
    'be': """
Відарыс у відарысе
Рэжым «Відарыс у відарысе» недаступны.
Неабмежаваныя лакальныя замацаванні (толькі на гэтай прыладзе)
Перамясціць замацаванне вышэй
Перамясціць замацаванне ніжэй
Монахромны
Памер паведамленняў (px)
Памер загалоўка (px)
Памер імёнаў (px)
Памер папярэдняга прагляду (px)
Памер метаданых (px)
Міжрадковы інтэрвал паведамленняў (%)
Адлегласць паміж паведамленнямі (px)
Гарызантальны адступ паведамленняў (px)
Вертыкальны адступ паведамленняў (px)
Мінімальная вышыня кнопак (px)
Радкі папярэдняга прагляду
Выраўноўванне бурбалак
Па адпраўніку
Усе ў пачатку
Усе ў канцы
Фота ў спісе чатаў
Час у спісе чатаў
Лічыльнікі ў спісе чатаў
Тэкст уваходных паведамленняў
Тэкст выходных паведамленняў
Метаданыя ўваходных паведамленняў
Метаданыя выходных паведамленняў
Тэкст і чытальнасць
Навігацыя і элементы кіравання
Спіс чатаў
Паведамленні і бурбалкі
Колеры інтэрфейсу і паведамленняў
Папярэдні прагляд выгляду
Прыклад размовы
Гэты папярэдні прагляд дазваляе праверыць памер і радкі, перш чым вярнуцца да чатаў.
Так будзе выглядаць уваходнае паведамленне з вашымі наладамі.
А так будзе выглядаць ваш адказ.
Прыклад
Нуль пераймае агульны памер. Незалежныя памеры не мяняюць выбраны шрыфт.
Фон бурбалак мяняецца колерамі ў раздзеле «Выгляд».
Telegram часова абмежаваў спампоўкі. Пачакайце, перш чым паспрабаваць зноў.
Выкарыстоўваць больш сістэмных дыялогаў
Скасаванне…
Канфідэнцыяльнасць апавяшчэнняў чакае пацвярджэння. Праграма паспрабуе зноў; гэта не адмяняе рэгістрацый, ужо прынятых Telegram.
У чарзе
Спампоўка завершана
Памылка спампоўкі
Спампоўка скасавана
Адкрыццё…
Падрыхтоўка да абагульвання…
Ход спампоўкі
Паўтарыць з пачатку
Спамповак няма.
Файл абаронены, або ўліковы запіс больш недаступны.
Спампоўка перапынілася з-за адсутнасці адказу. Яе можна паўтарыць.
Спампоўка перапынілася. Праверце злучэнне і паспрабуйце зноў.
Недастаткова месца, каб захаваць файл.
Файл больш недаступны.
Не ўдалося завяршыць спампоўку. Яе можна паўтарыць.
Не ўдалося адкрыць файл. Яго можна захаваць або абагуліць.
Гэту панэль можна закрыць. Спампоўкі працягнуцца, пакуль праграма актыўная.
Не ўдалося праверыць спампоўку. Паспрабуйце зноў.
Не ўдалося пачаць спампоўку. Праверце злучэнне і паспрабуйце зноў.
Не ўдалося выканаць гэта дзеянне. Паспрабуйце зноў.
Праверыць апавяшчэнні
Сістэма дала дазвол на апавяшчэнні.
Сістэмны дазвол: не правераны.
Гэта праверка глядзіць стан рэгістрацыі. Тэставае апавяшчэнне не адпраўляецца.
Апавяшчэнні адключаны ў гэтай праграме.
Дазвол адхілены. Уключыце апавяшчэнні ў сістэмных наладах.
Дазвол на апавяшчэнні яшчэ не дадзены.
Telegram прыняў рэгістрацыю ўліковых запісаў: {count}.
Уключэнне апавяшчэнняў не завершана. Праграма аўтаматычна паспрабуе зноў.
Падключыце ўліковы запіс, каб праверыць рэгістрацыю апавяшчэнняў.
Сістэме не ўдалося ўключыць апавяшчэнні.
Чаканне завяршэння рэгістрацыі апавяшчэнняў.
Асяроддзе Apple: распрацоўка.
Асяроддзе Apple: распаўсюджванне.
Калі апавяшчэнні не з’яўляюцца, праверце дазвол на апавяшчэнні і рэжымы засяроджання ў сістэмных наладах.
Не ўдалося праверыць стан. Паспрабуйце зноў.
Не ўдалося завяршыць уключэнне апавяшчэнняў.
Уліковых запісаў зарэгістравана ў Telegram: {registered}. Падключана ўліковых запісаў: {connected}.
Крок: сістэмны дазвол на апавяшчэнні.
Крок: рэгістрацыя прылады ў Apple.
Крок: рэгістрацыя прылады ў сістэме.
Крок: канфідэнцыяльнасць апавяшчэнняў у Telegram.
Крок: рэгістрацыя ў Telegram.
Крок: уключэнне апавяшчэнняў.
Сістэма не дазволіла апавяшчэнні.
Трэба запытаць дазвол на апавяшчэнні.
Не ўдалося праверыць сістэмны дазвол на апавяшчэнні.
Telegram не пацвердзіў налады канфідэнцыяльнасці апавяшчэнняў.
Telegram не пацвердзіў рэгістрацыю гэтай прылады.
Адказ на запыт не атрыманы своечасова.
Падчас запыту адбыўся збой злучэння.
Праграме не ўдалося падрыхтаваць або апрацаваць запыт.
Уключэнне не ўдалося з-за невядомай памылкі.
У Telegram няма налады пастаўшчыка апавяшчэнняў для гэтай праграмы.
Telegram вярнуў памылку пры апрацоўцы запыту.
Telegram адхіліў ідэнтыфікатар апавяшчэнняў прылады.
Telegram не змог праверыць сеанс гэтага ўліковага запісу.
Telegram часова абмежаваў гэтыя запыты.
Apple не ўдалося зарэгістраваць прыладу для апавяшчэнняў.
Код памылкі для гэтай праверкі недаступны.
Код: {code}.
Скінуць
Натыўны Liquid Glass
Выкарыстоўваць натыўныя шкляныя элементы Apple у iOS 26 і навейшых. Улічвае «Памяншэнне празрыстасці» і «Памяншэнне руху». Па змаўчанні выключана.
Падключыцеся, каб перайсці да паведамлення.
Адкрыць у сістэмным прайгравальніку
Паказаны папярэдні прагляд. Паспрабуйце зноў, каб загрузіць выбраную якасць.
Тып змесціва
Якасць фота
Скінуць налады выгляду
Скінуць налады персаналізацыі
Скінуць усе налады
Усе налады гэтай праграмы на гэтай прыладзе будуць скінуты. Уліковыя запісы, сеансы, паведамленні і блакіроўка захаваюцца. Налады, захаваныя ў Telegram, не зменяцца.
Налады гэтага раздзела на гэтай прыладзе будуць скінуты. Уліковыя запісы, сеансы, паведамленні і блакіроўка захаваюцца. Налады, захаваныя ў Telegram, не зменяцца.
Колер элементаў кіравання
Афармленне загалоўкаў і меню
Загаловак спісу чатаў
Дзеянне ў загалоўку
Кампаноўка інтэрфейсу
Стыль элементаў кіравання
У квадратных дужках
Без дужак
Значкі
Навігацыя
Меню
Ніжнія ўкладкі
Асноўная навігацыя
Выраўноўванне загалоўка
Злева
Падзяляльнікі чатаў
Пункцірныя
Суцэльныя
Няма
Колер загалоўкаў
Дадатковы колер
Колер панэляў
Колер падзяляльнікаў
Колер лічыльнікаў
Мінімальная вышыня чатаў (px)
Памер фота ў спісе (px)
Адступ падзяляльнікаў (px)
Таўшчыня загалоўкаў
Максімальная шырыня бурбалак (%)
Паказваць стан злучэння
Імёны адпраўнікоў у асабістых чатах
Межы бурбалак
Скінуць кампаноўку
Нуль захоўвае звычайны памер. Гэтыя параметры мяняюць выгляд толькі на гэтай прыладзе.
Абагуліць з Apple TV
Адкрыць тэму
Уключыць тэмы
Шукаць тэмы
Новая тэма
Звязанае абмеркаванне
Адключыць тэмы
Выберыце тэму
Выдаліць тэму
Выдаліць гэту тэму і ўсе яе паведамленні?
Вы не можаце пісаць у гэтай тэме.
Назва тэмы
Падзяліць групу на тэмы
Падзяліць гэту групу на тэмы. Звычайная група стане супергрупай.
Гэта тэма закрыта.
Усе тэмы
Зноў паказваць усе паведамленні разам
Адкрыць тэму зноў
Закрыць тэму
Паказаць «Агульнае»
Схаваць «Агульнае»
Меню чата
Аўдыяфайл
Пазначыць як прачытанае або непрачытанае
Архіваваць або разархіваваць
Замацаваць або адмацаваць
Без дзеяння
Пошук у наладах
SF Compact (калі ўсталяваны)
Палітыка прыватнасці
Выдаліць мой уліковы запіс Telegram
Перайсці ў Telegram, каб пацвердзіць канчатковае выдаленне
Паскардзіцца на паведамленне
Скарга адпраўлена ў Telegram.
Каментарый
Нядаўнія пошукі
Ачысціць нядаўнія пошукі
Частыя чаты
Скінуць назву праграмы
Зменена
Папярэдні прагляд фота
Пры змахванні чата ўлева
Пры змахванні чата ўправа
Назвы чатаў для Siri
Siri зможа выкарыстоўваць назвы чатаў, якія вы выберыце ў гэтым уліковым запісе.
Зняць усе адзнакі
Бачная назва праграмы
Колер уваходных бурбалак
Колер выходных бурбалак
Уваходнае
Выходнае
Альбом
Выкарыстоўваць фоны чатаў Telegram, калі яны даступныя
Няма нядаўніх апавяшчэнняў.
Ачысціць
Гісторыя ачышчана.
Аўдыторыя
Колер / градыент
Аднавіць па змаўчанні
Таксама ў Telegram
Рух
Размыццё
Паварот
Інтэнсіўнасць
Ужыць да
Захаваць у «Файлы»
Захаваць у галерэю
Працягнуць
Выдаліць файл
Выдаліць спампаваны файл? Гэта дзеянне нельга адмяніць.
Захавана ў галерэю.
Перайсці да спампоўкі
Кіраваць у «Спампоўках»
Адкрыць «Фота»
Адкрыць у галерэі
Адкрыць «Файлы»
Адкрыць захаваную копію
Захаваная копія больш недаступная.
Перайсці да паведамлення
Спампаваць зноў
""",
    'ro': """
Imagine în imagine
Imagine în imagine nu este disponibilă.
Fixări locale nelimitate (doar pe acest dispozitiv)
Mută fixarea în sus
Mută fixarea în jos
Monocrom
Dimensiunea mesajelor (px)
Dimensiunea antetului (px)
Dimensiunea numelor (px)
Dimensiunea previzualizării (px)
Dimensiunea metadatelor (px)
Spațierea rândurilor în mesaje (%)
Spațiu între mesaje (px)
Spațiere orizontală în mesaje (px)
Spațiere verticală în mesaje (px)
Înălțimea minimă a butoanelor (px)
Rânduri de previzualizare
Alinierea bulelor
După expeditor
Toate la început
Toate la sfârșit
Fotografii în lista de chaturi
Ore în lista de chaturi
Contoare în lista de chaturi
Textul mesajelor primite
Textul mesajelor trimise
Metadatele mesajelor primite
Metadatele mesajelor trimise
Text și lizibilitate
Navigare și comenzi
Lista de chaturi
Mesaje și bule
Culorile interfeței și ale mesajelor
Previzualizarea aspectului
Conversație de exemplu
Această previzualizare îți permite să verifici dimensiunea și rândurile înainte de a reveni la chaturi.
Așa va arăta un mesaj primit cu setările tale.
Și așa va arăta răspunsul tău.
Exemplu
Zero preia dimensiunea generală. Dimensiunile independente nu schimbă fontul ales.
Fundalurile bulelor se schimbă din culorile de la Aspect.
Telegram a limitat temporar descărcările. Așteaptă înainte de a încerca din nou.
Folosește mai multe dialoguri de sistem
Se anulează…
Confidențialitatea notificărilor așteaptă confirmarea. Aplicația va încerca din nou; acest lucru nu anulează înregistrările deja acceptate de Telegram.
În coadă
Descărcare finalizată
Descărcare eșuată
Descărcare anulată
Se deschide…
Se pregătește pentru partajare…
Progresul descărcării
Reîncearcă de la început
Nicio descărcare.
Acest fișier este protejat sau contul nu mai este disponibil.
Descărcarea s-a oprit deoarece nu a sosit niciun răspuns. Poți încerca din nou.
Descărcarea s-a oprit. Verifică conexiunea și încearcă din nou.
Nu există suficient spațiu pentru a salva fișierul.
Fișierul nu mai este disponibil.
Descărcarea nu a putut fi finalizată. Poți încerca din nou.
Fișierul nu a putut fi deschis. Îl poți salva sau partaja.
Poți închide acest panou. Descărcările continuă cât timp aplicația este activă.
Descărcarea nu a putut fi verificată. Încearcă din nou.
Descărcarea nu a putut porni. Verifică conexiunea și încearcă din nou.
Această acțiune nu a putut fi finalizată. Încearcă din nou.
Verifică notificările
Permisiunea pentru notificări a fost acordată de sistem.
Permisiunea sistemului: neverificată.
Această verificare citește starea înregistrării. Nu trimite o notificare de test.
Notificările sunt dezactivate în această aplicație.
Permisiune refuzată. Activează notificările în Setările sistemului.
Permisiunea pentru notificări nu a fost încă acordată.
Telegram a acceptat înregistrarea pentru {count} cont(uri).
Activarea notificărilor nu este finalizată. Aplicația va încerca din nou automat.
Conectează un cont pentru a verifica înregistrarea notificărilor.
Sistemul nu a putut activa notificările.
Se așteaptă finalizarea înregistrării notificărilor.
Mediu Apple: dezvoltare.
Mediu Apple: distribuție.
Dacă alertele nu apar, verifică permisiunea pentru notificări și modurile Concentrare din Setările sistemului.
Starea nu a putut fi verificată. Încearcă din nou.
Activarea notificărilor nu a putut fi finalizată.
Conturi înregistrate la Telegram: {registered}. Conturi conectate: {connected}.
Pas: permisiunea de notificări a sistemului.
Pas: înregistrarea dispozitivului la Apple.
Pas: înregistrarea dispozitivului în sistem.
Pas: confidențialitatea notificărilor în Telegram.
Pas: înregistrarea la Telegram.
Pas: activarea notificărilor.
Sistemul nu a autorizat notificările.
Permisiunea pentru notificări trebuie încă solicitată.
Permisiunea de notificări a sistemului nu a putut fi verificată.
Telegram nu a confirmat setările de confidențialitate ale notificărilor.
Telegram nu a confirmat înregistrarea acestui dispozitiv.
Solicitarea nu a primit răspuns la timp.
Conexiunea a eșuat în timpul solicitării.
Aplicația nu a putut pregăti sau procesa solicitarea.
Activarea a eșuat din cauza unei erori neidentificate.
Lipsește din Telegram configurarea furnizorului de notificări pentru această aplicație.
Telegram a returnat o eroare la procesarea solicitării.
Telegram a respins identificatorul de notificări al dispozitivului.
Telegram nu a putut valida sesiunea acestui cont.
Telegram a limitat temporar aceste solicitări.
Apple nu a putut înregistra dispozitivul pentru notificări.
Niciun cod de eroare nu este disponibil pentru această verificare.
Cod: {code}.
Resetează
Liquid Glass nativ
Folosește comenzile din sticlă native Apple pe iOS 26 sau mai nou. Respectă Redu transparența și Redu mișcarea. Dezactivat implicit.
Conectează-te pentru a merge la mesaj.
Deschide în playerul sistemului
Se afișează o previzualizare. Reîncearcă pentru a încărca calitatea selectată.
Tip de conținut
Calitatea fotografiilor
Resetează setările de aspect
Resetează setările de personalizare
Resetează toate setările
Toate setările acestei aplicații vor fi resetate pe acest dispozitiv. Conturile, sesiunile, mesajele și blocarea de securitate se păstrează. Setările salvate în Telegram nu se schimbă.
Setările din această secțiune vor fi resetate pe acest dispozitiv. Conturile, sesiunile, mesajele și blocarea de securitate se păstrează. Setările salvate în Telegram nu se schimbă.
Culoarea comenzilor
Decorarea titlurilor și meniurilor
Titlul listei de chaturi
Acțiunea antetului
Aranjarea interfeței
Stilul comenzilor
Între paranteze drepte
Fără paranteze
Pictograme
Navigare
Meniu
File în partea de jos
Navigare principală
Alinierea antetului
Stânga
Separatoare de chaturi
Întrerupte
Continue
Niciunul
Culoarea titlurilor
Culoare secundară
Culoarea panourilor
Culoarea separatoarelor
Culoarea contoarelor
Înălțimea minimă a chaturilor (px)
Dimensiunea fotografiilor din listă (px)
Retragerea separatoarelor (px)
Grosimea titlurilor
Lățimea maximă a bulelor (%)
Afișează starea online a conexiunii
Numele expeditorilor în chaturile private
Marginile bulelor
Resetează aranjarea
Zero păstrează dimensiunea obișnuită. Aceste opțiuni schimbă aspectul doar pe acest dispozitiv.
Partajează cu Apple TV
Deschide subiectul
Activează subiectele
Caută subiecte
Subiect nou
Discuție asociată
Dezactivează subiectele
Alege un subiect
Șterge subiectul
Ștergi acest subiect și toate mesajele lui?
Nu poți scrie în acest subiect.
Numele subiectului
Organizează grupul pe subiecte
Organizează acest grup pe subiecte. Un grup de bază va deveni supergrup.
Acest subiect este închis.
Toate subiectele
Afișează din nou toate mesajele împreună
Redeschide subiectul
Închide subiectul
Afișează General
Ascunde General
Meniul chatului
Fișier audio
Marchează ca citit sau necitit
Arhivează sau dezarhivează
Fixează sau anulează fixarea
Nicio acțiune
Caută în setări
SF Compact (dacă este instalat)
Politica de confidențialitate
Șterge contul meu Telegram
Continuă în Telegram pentru a confirma ștergerea definitivă
Raportează mesajul
Raport trimis către Telegram.
Comentariu
Căutări recente
Șterge căutările recente
Chaturi frecvente
Resetează numele aplicației
Editat la
Previzualizează fotografiile
Glisarea unui chat spre stânga
Glisarea unui chat spre dreapta
Nume de chaturi pentru Siri
Siri va putea folosi numele chaturilor pe care le selectezi în acest cont.
Debifează tot
Numele afișat al aplicației
Culoarea bulelor primite
Culoarea bulelor trimise
Primit
Trimis
Album
Folosește fundalurile de chat Telegram când sunt disponibile
Nicio notificare recentă.
Golește
Istoric golit.
Public
Culoare / gradient
Restabilește implicitul
Și în Telegram
Mișcare
Estompare
Rotire
Intensitate
Aplică la
Salvează în Fișiere
Salvează în galerie
Reia
Șterge fișierul
Ștergi fișierul descărcat? Acțiunea nu poate fi anulată.
Salvat în galerie.
Mergi la descărcare
Gestionează în Descărcări
Deschide Poze
Deschide în galerie
Deschide aplicația Fișiere
Deschide copia salvată
Copia salvată nu mai este disponibilă.
Mergi la mesaj
Descarcă din nou
""",
    'sv': """
Bild-i-bild
Bild-i-bild är inte tillgängligt.
Obegränsade lokala fästen (endast den här enheten)
Flytta fäste uppåt
Flytta fäste nedåt
Monokrom
Meddelandestorlek (px)
Rubrikstorlek (px)
Namnstorlek (px)
Förhandsvisningsstorlek (px)
Metadatastorlek (px)
Radavstånd i meddelanden (%)
Avstånd mellan meddelanden (px)
Vågrät utfyllnad i meddelanden (px)
Lodrät utfyllnad i meddelanden (px)
Minsta knapphöjd (px)
Förhandsvisningsrader
Bubbeljustering
Efter avsändare
Alla i början
Alla i slutet
Bilder i chattlistan
Tider i chattlistan
Räknare i chattlistan
Text i inkommande meddelanden
Text i utgående meddelanden
Metadata i inkommande meddelanden
Metadata i utgående meddelanden
Text och läsbarhet
Navigering och kontroller
Chattlista
Meddelanden och bubblor
Färger för gränssnitt och meddelanden
Förhandsvisning av utseende
Exempelkonversation
Med den här förhandsvisningen kan du kontrollera storlek och rader innan du går tillbaka till chattarna.
Så här ser ett inkommande meddelande ut med dina inställningar.
Och så här ser ditt svar ut.
Exempel
Noll ärver den allmänna storleken. Separata storlekar ändrar inte det valda typsnittet.
Bubblornas bakgrunder ändras med färgerna under Utseende.
Telegram har tillfälligt begränsat nedladdningar. Vänta innan du försöker igen.
Använd fler systemdialoger
Avbryter…
Aviseringarnas integritet väntar på bekräftelse. Appen försöker igen; det ogiltigförklarar inte registreringar som Telegram redan har godkänt.
I kö
Nedladdningen är klar
Nedladdningen misslyckades
Nedladdningen avbröts
Öppnar…
Förbereder delning…
Nedladdningsförlopp
Försök igen från början
Inga nedladdningar.
Filen är skyddad eller kontot är inte längre tillgängligt.
Nedladdningen avbröts eftersom inget svar kom. Du kan försöka igen.
Nedladdningen avbröts. Kontrollera anslutningen och försök igen.
Det finns inte tillräckligt med utrymme för att spara filen.
Filen är inte längre tillgänglig.
Nedladdningen kunde inte slutföras. Du kan försöka igen.
Filen kunde inte öppnas. Du kan spara eller dela den.
Du kan stänga panelen. Nedladdningarna fortsätter medan appen är aktiv.
Nedladdningen kunde inte kontrolleras. Försök igen.
Nedladdningen kunde inte startas. Kontrollera anslutningen och försök igen.
Åtgärden kunde inte slutföras. Försök igen.
Kontrollera aviseringar
Systemet har gett behörighet för aviseringar.
Systembehörighet: inte kontrollerad.
Kontrollen läser registreringsstatus. Ingen testavisering skickas.
Aviseringar är avstängda i den här appen.
Behörighet nekad. Aktivera aviseringar i systeminställningarna.
Behörighet för aviseringar har inte getts ännu.
Telegram har godkänt registreringen av {count} konto/konton.
Aktiveringen av aviseringar är inte klar. Appen försöker igen automatiskt.
Anslut ett konto för att kontrollera aviseringsregistreringen.
Systemet kunde inte aktivera aviseringar.
Väntar på att aviseringsregistreringen ska slutföras.
Apple-miljö: utveckling.
Apple-miljö: distribution.
Om inga notiser visas kontrollerar du aviseringsbehörigheten och fokuslägena i systeminställningarna.
Statusen kunde inte kontrolleras. Försök igen.
Aktiveringen av aviseringar kunde inte slutföras.
Konton registrerade hos Telegram: {registered}. Anslutna konton: {connected}.
Steg: systemets aviseringsbehörighet.
Steg: enhetsregistrering hos Apple.
Steg: enhetsregistrering i systemet.
Steg: aviseringarnas integritet i Telegram.
Steg: registrering hos Telegram.
Steg: aktivering av aviseringar.
Systemet har inte tillåtit aviseringar.
Behörighet för aviseringar behöver fortfarande begäras.
Systemets aviseringsbehörighet kunde inte kontrolleras.
Telegram bekräftade inte integritetsinställningarna för aviseringar.
Telegram bekräftade inte registreringen av den här enheten.
Begäran fick inget svar i tid.
Anslutningen misslyckades under begäran.
Appen kunde inte förbereda eller behandla begäran.
Aktiveringen misslyckades på grund av ett okänt fel.
Konfigurationen av aviseringsleverantören för den här appen saknas i Telegram.
Telegram returnerade ett fel när begäran behandlades.
Telegram avvisade enhetens aviseringsidentifierare.
Telegram kunde inte validera kontots session.
Telegram har tillfälligt begränsat dessa förfrågningar.
Apple kunde inte registrera enheten för aviseringar.
Ingen felkod finns för den här kontrollen.
Kod: {code}.
Återställ
Inbyggt Liquid Glass
Använd Apples inbyggda glaskontroller i iOS 26 eller senare. Respekterar Minska genomskinlighet och Minska rörelse. Av som standard.
Anslut för att gå till meddelandet.
Öppna i systemets spelare
En förhandsvisning visas. Försök igen för att läsa in den valda kvaliteten.
Innehållstyp
Bildkvalitet
Återställ utseendeinställningar
Återställ anpassningsinställningar
Återställ alla inställningar
Alla inställningar i appen återställs på den här enheten. Dina konton, sessioner, meddelanden och säkerhetslås behålls. Inställningar som sparats i Telegram ändras inte.
Inställningarna i det här avsnittet återställs på den här enheten. Dina konton, sessioner, meddelanden och säkerhetslås behålls. Inställningar som sparats i Telegram ändras inte.
Kontrollfärg
Dekoration av rubriker och menyer
Chattlistans rubrik
Rubrikåtgärd
Gränssnittslayout
Kontrollstil
Inom hakparentes
Utan parentes
Symboler
Navigering
Meny
Flikar längst ned
Huvudnavigering
Rubrikjustering
Vänster
Avgränsare i chattar
Streckade
Heldragna
Ingen
Rubrikfärg
Sekundär färg
Panelfärg
Avgränsarfärg
Räknarfärg
Minsta chatthöjd (px)
Bildstorlek i listan (px)
Avgränsarnas indrag (px)
Rubrikvikt
Största bubbelbredd (%)
Visa anslutningens onlinestatus
Avsändarnamn i privata chattar
Bubbelkanter
Återställ layout
Noll behåller den vanliga storleken. Alternativen ändrar bara utseendet på den här enheten.
Dela med Apple TV
Öppna ämne
Aktivera ämnen
Sök ämnen
Nytt ämne
Länkad diskussion
Inaktivera ämnen
Välj ett ämne
Radera ämne
Radera ämnet och alla dess meddelanden?
Du kan inte skriva i det här ämnet.
Ämnets namn
Dela in gruppen i ämnen
Dela in gruppen i ämnen. En vanlig grupp uppgraderas till supergrupp.
Ämnet är stängt.
Alla ämnen
Visa alla meddelanden tillsammans igen
Öppna ämnet igen
Stäng ämne
Visa Allmänt
Dölj Allmänt
Chattmeny
Ljudfil
Markera som läst eller oläst
Arkivera eller avarkivera
Fäst eller lossa
Ingen åtgärd
Sök i inställningar
SF Compact (om installerat)
Integritetspolicy
Radera mitt Telegram-konto
Fortsätt till Telegram för att bekräfta permanent radering
Rapportera meddelande
Rapporten har skickats till Telegram.
Kommentar
Senaste sökningar
Rensa senaste sökningar
Vanliga chattar
Återställ appnamn
Redigerat
Förhandsvisa bilder
Svep en chatt åt vänster
Svep en chatt åt höger
Chattnamn för Siri
Siri kan använda namnen på de chattar du väljer i det här kontot.
Avmarkera alla
Appens visningsnamn
Färg för inkommande bubblor
Färg för utgående bubblor
Inkommande
Utgående
Album
Använd Telegrams chattbakgrunder när de finns
Inga senaste aviseringar.
Rensa
Historiken har rensats.
Publik
Färg / övertoning
Återställ standard
Även i Telegram
Rörelse
Oskärpa
Rotation
Intensitet
Tillämpa på
Spara i Filer
Spara i galleriet
Återuppta
Radera fil
Radera den nedladdade filen? Det går inte att ångra.
Sparad i galleriet.
Gå till hämtningen
Hantera i Hämtningar
Öppna Bilder
Öppna i galleriet
Öppna appen Filer
Öppna den sparade kopian
Den sparade kopian är inte längre tillgänglig.
Gå till meddelandet
Hämta igen
""",
    'nb': """
Bilde-i-bilde
Bilde-i-bilde er ikke tilgjengelig.
Ubegrensede lokale festinger (bare denne enheten)
Flytt festing opp
Flytt festing ned
Monokrom
Meldingsstørrelse (px)
Topptekststørrelse (px)
Navnestørrelse (px)
Forhåndsvisningsstørrelse (px)
Metadatastørrelse (px)
Linjeavstand i meldinger (%)
Avstand mellom meldinger (px)
Vannrett utfylling i meldinger (px)
Loddrett utfylling i meldinger (px)
Minste knapphøyde (px)
Forhåndsvisningslinjer
Justering av bobler
Etter avsender
Alle i starten
Alle på slutten
Bilder i chattelisten
Tidspunkter i chattelisten
Tellere i chattelisten
Tekst i innkommende meldinger
Tekst i utgående meldinger
Metadata i innkommende meldinger
Metadata i utgående meldinger
Tekst og lesbarhet
Navigasjon og kontroller
Chatteliste
Meldinger og bobler
Farger for grensesnitt og meldinger
Forhåndsvisning av utseende
Eksempelsamtale
Med denne forhåndsvisningen kan du sjekke størrelse og linjer før du går tilbake til chattene.
Slik ser en innkommende melding ut med innstillingene dine.
Og slik ser svaret ditt ut.
Eksempel
Null arver den generelle størrelsen. Egne størrelser endrer ikke valgt skrift.
Boblenes bakgrunn endres med fargene under Utseende.
Telegram har midlertidig begrenset nedlastinger. Vent før du prøver igjen.
Bruk flere systemdialoger
Avbryter…
Personvern for varsler venter på bekreftelse. Appen prøver igjen; dette ugyldiggjør ikke registreringer Telegram allerede har godtatt.
I kø
Nedlastingen er fullført
Nedlastingen mislyktes
Nedlastingen ble avbrutt
Åpner…
Forbereder deling…
Nedlastingsfremdrift
Prøv igjen fra starten
Ingen nedlastinger.
Filen er beskyttet, eller kontoen er ikke lenger tilgjengelig.
Nedlastingen stoppet fordi det ikke kom noe svar. Du kan prøve igjen.
Nedlastingen stoppet. Sjekk tilkoblingen og prøv igjen.
Det er ikke nok plass til å lagre filen.
Filen er ikke lenger tilgjengelig.
Nedlastingen kunne ikke fullføres. Du kan prøve igjen.
Filen kunne ikke åpnes. Du kan lagre eller dele den.
Du kan lukke dette panelet. Nedlastingene fortsetter mens appen er aktiv.
Nedlastingen kunne ikke sjekkes. Prøv igjen.
Nedlastingen kunne ikke startes. Sjekk tilkoblingen og prøv igjen.
Handlingen kunne ikke fullføres. Prøv igjen.
Sjekk varsler
Systemet har gitt tillatelse til varsler.
Systemtillatelse: ikke sjekket.
Denne sjekken leser registreringsstatusen. Den sender ikke et testvarsel.
Varsler er slått av i denne appen.
Tillatelse avslått. Slå på varsler i systeminnstillingene.
Tillatelse til varsler er ikke gitt ennå.
Telegram har godtatt registreringen av {count} konto(er).
Aktiveringen av varsler er ikke fullført. Appen prøver igjen automatisk.
Koble til en konto for å sjekke varselregistreringen.
Systemet kunne ikke slå på varsler.
Venter på at varselregistreringen skal fullføres.
Apple-miljø: utvikling.
Apple-miljø: distribusjon.
Hvis varsler ikke vises, sjekk varseltillatelsen og fokusmodusene i systeminnstillingene.
Statusen kunne ikke sjekkes. Prøv igjen.
Aktiveringen av varsler kunne ikke fullføres.
Kontoer registrert hos Telegram: {registered}. Tilkoblede kontoer: {connected}.
Trinn: systemets varseltillatelse.
Trinn: enhetsregistrering hos Apple.
Trinn: enhetsregistrering i systemet.
Trinn: personvern for varsler i Telegram.
Trinn: registrering hos Telegram.
Trinn: aktivering av varsler.
Systemet har ikke tillatt varsler.
Det må fortsatt bes om tillatelse til varsler.
Systemets varseltillatelse kunne ikke sjekkes.
Telegram bekreftet ikke personverninnstillingene for varsler.
Telegram bekreftet ikke registreringen av denne enheten.
Forespørselen fikk ikke svar i tide.
Tilkoblingen mislyktes under forespørselen.
Appen kunne ikke forberede eller behandle forespørselen.
Aktiveringen mislyktes på grunn av en ukjent feil.
Konfigurasjonen av varselleverandøren for denne appen mangler i Telegram.
Telegram returnerte en feil under behandlingen av forespørselen.
Telegram avviste enhetens varsel-ID.
Telegram kunne ikke validere økten for denne kontoen.
Telegram har midlertidig begrenset disse forespørslene.
Apple kunne ikke registrere enheten for varsler.
Ingen feilkode er tilgjengelig for denne sjekken.
Kode: {code}.
Tilbakestill
Innebygd Liquid Glass
Bruk Apples innebygde glasskontroller på iOS 26 eller nyere. Følger Reduser gjennomsiktighet og Reduser bevegelse. Av som standard.
Koble til for å gå til meldingen.
Åpne i systemets spiller
Viser en forhåndsvisning. Prøv igjen for å laste inn valgt kvalitet.
Innholdstype
Bildekvalitet
Tilbakestill utseendeinnstillinger
Tilbakestill tilpasningsinnstillinger
Tilbakestill alle innstillinger
Alle innstillingene i denne appen tilbakestilles på denne enheten. Kontoer, økter, meldinger og sikkerhetslås beholdes. Innstillinger lagret i Telegram endres ikke.
Innstillingene i denne delen tilbakestilles på denne enheten. Kontoer, økter, meldinger og sikkerhetslås beholdes. Innstillinger lagret i Telegram endres ikke.
Kontrollfarge
Dekor for titler og menyer
Tittel på chattelisten
Toppteksthandling
Grensesnittoppsett
Kontrollstil
I hakeparentes
Uten parentes
Ikoner
Navigasjon
Meny
Faner nederst
Hovednavigasjon
Justering av topptekst
Venstre
Skillelinjer i chatter
Stiplet
Heltrukket
Ingen
Tittelfarge
Sekundærfarge
Panelfarge
Skillelinjefarge
Tellerfarge
Minste chattehøyde (px)
Bildestørrelse i listen (px)
Innrykk for skillelinjer (px)
Tittelvekt
Største boblebredde (%)
Vis tilkoblingens nettstatus
Avsendernavn i private chatter
Boblekanter
Tilbakestill oppsett
Null beholder vanlig størrelse. Disse valgene endrer bare utseendet på denne enheten.
Del med Apple TV
Åpne emne
Slå på emner
Søk i emner
Nytt emne
Tilknyttet diskusjon
Slå av emner
Velg et emne
Slett emne
Slette dette emnet og alle meldingene i det?
Du kan ikke skrive i dette emnet.
Emnenavn
Del gruppen inn i emner
Del denne gruppen inn i emner. En vanlig gruppe blir oppgradert til supergruppe.
Dette emnet er lukket.
Alle emner
Vis alle meldinger samlet igjen
Åpne emnet igjen
Lukk emne
Vis Generelt
Skjul Generelt
Chattemeny
Lydfil
Merk som lest eller ulest
Arkiver eller fjern fra arkiv
Fest eller løsne
Ingen handling
Søk i innstillinger
SF Compact (hvis installert)
Personvernerklæring
Slett Telegram-kontoen min
Fortsett i Telegram for å bekrefte permanent sletting
Rapporter melding
Rapporten er sendt til Telegram.
Kommentar
Nylige søk
Tøm nylige søk
Hyppige chatter
Tilbakestill appnavn
Redigert
Forhåndsvis bilder
Sveip en chat til venstre
Sveip en chat til høyre
Chattenavn for Siri
Siri kan bruke navnene på chattene du velger i denne kontoen.
Fjern alle markeringer
Appens visningsnavn
Farge på innkommende bobler
Farge på utgående bobler
Innkommende
Utgående
Album
Bruk Telegrams chattebakgrunner når de er tilgjengelige
Ingen nylige varsler.
Tøm
Historikken er tømt.
Publikum
Farge / gradering
Gjenopprett standard
Også i Telegram
Bevegelse
Uskarphet
Rotasjon
Intensitet
Bruk på
Lagre i Filer
Lagre i galleriet
Gjenoppta
Slett fil
Slette den nedlastede filen? Dette kan ikke angres.
Lagret i galleriet.
Gå til nedlastingen
Administrer i Nedlastinger
Åpne Bilder
Åpne i galleriet
Åpne Filer-appen
Åpne den lagrede kopien
Den lagrede kopien er ikke lenger tilgjengelig.
Gå til meldingen
Last ned på nytt
""",
    'hi': """
पिक्चर इन पिक्चर
पिक्चर इन पिक्चर उपलब्ध नहीं है।
असीमित स्थानीय पिन (केवल इस डिवाइस पर)
पिन ऊपर ले जाएँ
पिन नीचे ले जाएँ
एकवर्णी
संदेशों का आकार (px)
हेडर का आकार (px)
नामों का आकार (px)
पूर्वावलोकन का आकार (px)
मेटाडेटा का आकार (px)
संदेशों की पंक्ति ऊँचाई (%)
संदेशों के बीच दूरी (px)
संदेशों की क्षैतिज पैडिंग (px)
संदेशों की लंबवत पैडिंग (px)
बटनों की न्यूनतम ऊँचाई (px)
पूर्वावलोकन की पंक्तियाँ
बबल का संरेखण
भेजने वाले के अनुसार
सभी शुरुआत में
सभी अंत में
चैट सूची में फ़ोटो
चैट सूची में समय
चैट सूची में काउंटर
आने वाले संदेशों का टेक्स्ट
भेजे गए संदेशों का टेक्स्ट
आने वाले संदेशों का मेटाडेटा
भेजे गए संदेशों का मेटाडेटा
टेक्स्ट और पठनीयता
नेविगेशन और नियंत्रण
चैट सूची
संदेश और बबल
इंटरफ़ेस और संदेशों के रंग
रूप का पूर्वावलोकन
उदाहरण बातचीत
इस पूर्वावलोकन से आप चैट पर लौटने से पहले आकार और पंक्तियाँ जाँच सकते हैं।
आपकी सेटिंग्स के साथ आने वाला संदेश ऐसा दिखेगा।
और आपका जवाब ऐसा दिखेगा।
उदाहरण
शून्य सामान्य आकार अपनाता है। अलग आकार चुना गया फ़ॉन्ट नहीं बदलते।
बबल की पृष्ठभूमि रूप के रंगों से बदली जाती है।
Telegram ने डाउनलोड अस्थायी रूप से सीमित कर दिए हैं। फिर से कोशिश करने से पहले प्रतीक्षा करें।
सिस्टम के अधिक डायलॉग का उपयोग करें
रद्द किया जा रहा है…
सूचनाओं की गोपनीयता पुष्टि की प्रतीक्षा में है। ऐप फिर से कोशिश करेगा; इससे Telegram द्वारा पहले स्वीकार किए गए पंजीकरण रद्द नहीं होते।
कतार में
डाउनलोड पूरा हुआ
डाउनलोड विफल
डाउनलोड रद्द किया गया
खोला जा रहा है…
साझा करने की तैयारी…
डाउनलोड की प्रगति
शुरुआत से फिर कोशिश करें
कोई डाउनलोड नहीं।
यह फ़ाइल सुरक्षित है या खाता अब उपलब्ध नहीं है।
जवाब न मिलने से डाउनलोड रुक गया। आप फिर से कोशिश कर सकते हैं।
डाउनलोड रुक गया। कनेक्शन जाँचें और फिर से कोशिश करें।
फ़ाइल सहेजने के लिए पर्याप्त जगह नहीं है।
फ़ाइल अब उपलब्ध नहीं है।
डाउनलोड पूरा नहीं हो सका। आप फिर से कोशिश कर सकते हैं।
फ़ाइल नहीं खुल सकी। आप इसे सहेज या साझा कर सकते हैं।
आप यह पैनल बंद कर सकते हैं। ऐप सक्रिय रहने तक डाउनलोड जारी रहेंगे।
डाउनलोड की जाँच नहीं हो सकी। फिर से कोशिश करें।
डाउनलोड शुरू नहीं हो सका। कनेक्शन जाँचें और फिर से कोशिश करें।
यह कार्रवाई पूरी नहीं हो सकी। फिर से कोशिश करें।
सूचनाएँ जाँचें
सिस्टम ने सूचनाओं की अनुमति दी है।
सिस्टम अनुमति: जाँची नहीं गई।
यह जाँच पंजीकरण की स्थिति पढ़ती है। यह परीक्षण सूचना नहीं भेजती।
इस ऐप में सूचनाएँ बंद हैं।
अनुमति अस्वीकार। सिस्टम सेटिंग्स में सूचनाएँ चालू करें।
सूचनाओं की अनुमति अभी नहीं दी गई है।
Telegram ने {count} खाते का पंजीकरण स्वीकार किया है।
सूचनाओं का सक्रियण पूरा नहीं हुआ। ऐप अपने-आप फिर से कोशिश करेगा।
सूचना पंजीकरण जाँचने के लिए कोई खाता कनेक्ट करें।
सिस्टम सूचनाएँ चालू नहीं कर सका।
सूचना पंजीकरण पूरा होने की प्रतीक्षा है।
Apple परिवेश: विकास।
Apple परिवेश: वितरण।
अगर अलर्ट नहीं दिखते, तो सिस्टम सेटिंग्स में सूचना की अनुमति और फ़ोकस मोड जाँचें।
स्थिति जाँची नहीं जा सकी। फिर से कोशिश करें।
सूचनाओं का सक्रियण पूरा नहीं हो सका।
Telegram में पंजीकृत खाते: {registered}। कनेक्ट किए गए खाते: {connected}।
चरण: सिस्टम की सूचना अनुमति।
चरण: Apple के साथ डिवाइस पंजीकरण।
चरण: सिस्टम के साथ डिवाइस पंजीकरण।
चरण: Telegram में सूचनाओं की गोपनीयता।
चरण: Telegram के साथ पंजीकरण।
चरण: सूचनाओं का सक्रियण।
सिस्टम ने सूचनाओं की अनुमति नहीं दी है।
सूचनाओं की अनुमति अभी माँगनी है।
सिस्टम की सूचना अनुमति जाँची नहीं जा सकी।
Telegram ने सूचनाओं की गोपनीयता सेटिंग्स की पुष्टि नहीं की।
Telegram ने इस डिवाइस के पंजीकरण की पुष्टि नहीं की।
अनुरोध का जवाब समय पर नहीं मिला।
अनुरोध के दौरान कनेक्शन विफल हो गया।
ऐप अनुरोध तैयार या संसाधित नहीं कर सका।
अज्ञात त्रुटि के कारण सक्रियण विफल हुआ।
Telegram में इस ऐप के सूचना प्रदाता का कॉन्फ़िगरेशन नहीं है।
अनुरोध संसाधित करते समय Telegram ने त्रुटि लौटाई।
Telegram ने डिवाइस का सूचना पहचानकर्ता अस्वीकार कर दिया।
Telegram इस खाते के सत्र को मान्य नहीं कर सका।
Telegram ने इन अनुरोधों को अस्थायी रूप से सीमित कर दिया है।
Apple सूचनाओं के लिए डिवाइस पंजीकृत नहीं कर सका।
इस जाँच के लिए कोई त्रुटि कोड उपलब्ध नहीं है।
कोड: {code}।
रीसेट करें
नेटिव Liquid Glass
iOS 26 या बाद के संस्करण पर Apple के नेटिव ग्लास नियंत्रण इस्तेमाल करें। पारदर्शिता कम करें और गति कम करें का पालन करता है। डिफ़ॉल्ट रूप से बंद।
संदेश पर जाने के लिए कनेक्ट करें।
सिस्टम प्लेयर में खोलें
पूर्वावलोकन दिखाया जा रहा है। चुनी गई गुणवत्ता लोड करने के लिए फिर से कोशिश करें।
सामग्री का प्रकार
फ़ोटो की गुणवत्ता
रूप सेटिंग्स रीसेट करें
अनुकूलन सेटिंग्स रीसेट करें
सभी सेटिंग्स रीसेट करें
इस डिवाइस पर इस ऐप की सभी सेटिंग्स रीसेट हो जाएँगी। आपके खाते, सत्र, संदेश और सुरक्षा लॉक बने रहेंगे। Telegram में सहेजी गई सेटिंग्स नहीं बदलेंगी।
इस डिवाइस पर इस अनुभाग की सेटिंग्स रीसेट हो जाएँगी। आपके खाते, सत्र, संदेश और सुरक्षा लॉक बने रहेंगे। Telegram में सहेजी गई सेटिंग्स नहीं बदलेंगी।
नियंत्रणों का रंग
शीर्षकों और मेनू की सजावट
चैट सूची का शीर्षक
हेडर की कार्रवाई
इंटरफ़ेस लेआउट
नियंत्रणों की शैली
वर्ग कोष्ठक में
कोष्ठक के बिना
आइकन
नेविगेशन
मेनू
नीचे के टैब
मुख्य नेविगेशन
हेडर का संरेखण
बाएँ
चैट विभाजक
डैश वाले
ठोस
कोई नहीं
शीर्षकों का रंग
द्वितीयक रंग
पैनलों का रंग
विभाजकों का रंग
काउंटरों का रंग
चैट की न्यूनतम ऊँचाई (px)
सूची में फ़ोटो का आकार (px)
विभाजकों का इनसेट (px)
शीर्षकों की मोटाई
बबल की अधिकतम चौड़ाई (%)
कनेक्शन की ऑनलाइन स्थिति दिखाएँ
निजी चैट में भेजने वालों के नाम
बबल की किनारी
लेआउट रीसेट करें
शून्य सामान्य आकार रखता है। ये विकल्प केवल इस डिवाइस पर रूप बदलते हैं।
Apple TV के साथ साझा करें
विषय खोलें
विषय चालू करें
विषय खोजें
नया विषय
जुड़ी हुई चर्चा
विषय बंद करें
कोई विषय चुनें
विषय हटाएँ
यह विषय और इसके सभी संदेश हटाएँ?
आप इस विषय में नहीं लिख सकते।
विषय का नाम
समूह को विषयों में व्यवस्थित करें
इस समूह को विषयों में व्यवस्थित करें। साधारण समूह सुपरग्रुप में बदल जाएगा।
यह विषय बंद है।
सभी विषय
सभी संदेश फिर से एक साथ दिखाएँ
विषय फिर से खोलें
विषय बंद करें
“सामान्य” दिखाएँ
“सामान्य” छिपाएँ
चैट मेनू
ऑडियो फ़ाइल
पढ़ा या अपठित चिह्नित करें
संग्रहित करें या संग्रह से निकालें
पिन करें या अनपिन करें
कोई कार्रवाई नहीं
सेटिंग्स में खोजें
SF Compact (यदि इंस्टॉल हो)
गोपनीयता नीति
मेरा Telegram खाता हटाएँ
स्थायी हटाने की पुष्टि के लिए Telegram में जारी रखें
संदेश की रिपोर्ट करें
रिपोर्ट Telegram को भेजी गई।
टिप्पणी
हाल की खोजें
हाल की खोजें साफ़ करें
अक्सर उपयोग की गई चैट
ऐप का नाम रीसेट करें
संपादित किया गया
फ़ोटो का पूर्वावलोकन
चैट को बाईं ओर स्वाइप करने पर
चैट को दाईं ओर स्वाइप करने पर
Siri के लिए चैट के नाम
Siri इस खाते में आपकी चुनी गई चैट के नाम इस्तेमाल कर सकेगी।
सभी का चयन हटाएँ
ऐप का प्रदर्शित नाम
आने वाले बबल का रंग
भेजे गए बबल का रंग
आने वाला
जाने वाला
एल्बम
उपलब्ध होने पर Telegram की चैट पृष्ठभूमियाँ इस्तेमाल करें
कोई हालिया सूचना नहीं।
साफ़ करें
इतिहास साफ़ किया गया।
दर्शक
रंग / ग्रेडिएंट
डिफ़ॉल्ट पुनर्स्थापित करें
Telegram में भी
गति
धुंधलापन
घुमाव
तीव्रता
इस पर लागू करें
Files में सहेजें
गैलरी में सहेजें
फिर से शुरू करें
फ़ाइल हटाएँ
डाउनलोड की गई फ़ाइल हटाएँ? इसे पूर्ववत नहीं किया जा सकता।
गैलरी में सहेजा गया।
डाउनलोड पर जाएँ
डाउनलोड में प्रबंधित करें
फ़ोटो खोलें
गैलरी में खोलें
फ़ाइलें ऐप खोलें
सहेजी गई प्रति खोलें
सहेजी गई प्रति अब उपलब्ध नहीं है।
संदेश पर जाएँ
फिर से डाउनलोड करें
""",
    'th': """
ภาพซ้อนภาพ
ภาพซ้อนภาพใช้ไม่ได้
ปักหมุดในเครื่องได้ไม่จำกัด (เฉพาะอุปกรณ์นี้)
ย้ายหมุดขึ้น
ย้ายหมุดลง
ขาวดำ
ขนาดข้อความ (px)
ขนาดส่วนหัว (px)
ขนาดชื่อ (px)
ขนาดตัวอย่าง (px)
ขนาดข้อมูลเมตา (px)
ระยะบรรทัดของข้อความ (%)
ระยะห่างระหว่างข้อความ (px)
ระยะขอบแนวนอนของข้อความ (px)
ระยะขอบแนวตั้งของข้อความ (px)
ความสูงต่ำสุดของปุ่ม (px)
จำนวนบรรทัดตัวอย่าง
การจัดแนวบับเบิล
ตามผู้ส่ง
ทั้งหมดที่ต้น
ทั้งหมดที่ท้าย
รูปภาพในรายการแชท
เวลาในรายการแชท
ตัวนับในรายการแชท
ข้อความของข้อความขาเข้า
ข้อความของข้อความขาออก
ข้อมูลเมตาของข้อความขาเข้า
ข้อมูลเมตาของข้อความขาออก
ข้อความและการอ่านง่าย
การนำทางและตัวควบคุม
รายการแชท
ข้อความและบับเบิล
สีของอินเทอร์เฟซและข้อความ
ตัวอย่างรูปลักษณ์
บทสนทนาตัวอย่าง
ตัวอย่างนี้ช่วยให้คุณตรวจขนาดและจำนวนบรรทัดก่อนกลับไปที่แชท
ข้อความขาเข้าจะแสดงแบบนี้ตามการตั้งค่าของคุณ
และคำตอบของคุณจะแสดงแบบนี้
ตัวอย่าง
ศูนย์ใช้ขนาดทั่วไป ขนาดแยกไม่เปลี่ยนแบบอักษรที่เลือก
พื้นหลังบับเบิลเปลี่ยนได้จากสีในรูปลักษณ์
Telegram จำกัดการดาวน์โหลดชั่วคราว โปรดรอก่อนลองอีกครั้ง
ใช้กล่องโต้ตอบของระบบมากขึ้น
กำลังยกเลิก…
ความเป็นส่วนตัวของการแจ้งเตือนกำลังรอการยืนยัน แอปจะลองอีกครั้ง และไม่ทำให้การลงทะเบียนที่ Telegram ยอมรับแล้วเป็นโมฆะ
อยู่ในคิว
ดาวน์โหลดเสร็จแล้ว
ดาวน์โหลดล้มเหลว
ยกเลิกการดาวน์โหลดแล้ว
กำลังเปิด…
กำลังเตรียมแชร์…
ความคืบหน้าการดาวน์โหลด
ลองใหม่ตั้งแต่ต้น
ไม่มีการดาวน์โหลด
ไฟล์นี้ได้รับการป้องกันหรือบัญชีไม่พร้อมใช้งานแล้ว
การดาวน์โหลดหยุดเพราะไม่มีการตอบกลับ คุณลองใหม่ได้
การดาวน์โหลดหยุดลง ตรวจสอบการเชื่อมต่อแล้วลองอีกครั้ง
พื้นที่ไม่พอสำหรับบันทึกไฟล์
ไฟล์ไม่พร้อมใช้งานแล้ว
ดาวน์โหลดไม่สำเร็จ คุณลองใหม่ได้
เปิดไฟล์ไม่ได้ คุณบันทึกหรือแชร์ไฟล์ได้
คุณปิดแผงนี้ได้ การดาวน์โหลดจะดำเนินต่อขณะที่แอปทำงานอยู่
ตรวจสอบการดาวน์โหลดไม่ได้ โปรดลองอีกครั้ง
เริ่มการดาวน์โหลดไม่ได้ ตรวจสอบการเชื่อมต่อแล้วลองอีกครั้ง
ดำเนินการนี้ไม่สำเร็จ โปรดลองอีกครั้ง
ตรวจสอบการแจ้งเตือน
ระบบอนุญาตการแจ้งเตือนแล้ว
สิทธิ์ของระบบ: ยังไม่ได้ตรวจสอบ
การตรวจนี้อ่านสถานะการลงทะเบียนเท่านั้น ไม่ส่งการแจ้งเตือนทดสอบ
การแจ้งเตือนปิดอยู่ในแอปนี้
สิทธิ์ถูกปฏิเสธ เปิดการแจ้งเตือนในการตั้งค่าระบบ
ยังไม่ได้ให้สิทธิ์การแจ้งเตือน
Telegram ยอมรับการลงทะเบียน {count} บัญชีแล้ว
การเปิดใช้การแจ้งเตือนยังไม่เสร็จ แอปจะลองอีกครั้งโดยอัตโนมัติ
เชื่อมต่อบัญชีเพื่อตรวจสอบการลงทะเบียนการแจ้งเตือน
ระบบเปิดการแจ้งเตือนไม่ได้
กำลังรอให้การลงทะเบียนการแจ้งเตือนเสร็จสิ้น
สภาพแวดล้อม Apple: การพัฒนา
สภาพแวดล้อม Apple: การเผยแพร่
หากไม่มีการแจ้งเตือนปรากฏ ให้ตรวจสอบสิทธิ์การแจ้งเตือนและโหมดโฟกัสในการตั้งค่าระบบ
ตรวจสอบสถานะไม่ได้ โปรดลองอีกครั้ง
เปิดใช้การแจ้งเตือนไม่สำเร็จ
บัญชีที่ลงทะเบียนกับ Telegram: {registered} บัญชีที่เชื่อมต่อ: {connected}
ขั้นตอน: สิทธิ์การแจ้งเตือนของระบบ
ขั้นตอน: ลงทะเบียนอุปกรณ์กับ Apple
ขั้นตอน: ลงทะเบียนอุปกรณ์กับระบบ
ขั้นตอน: ความเป็นส่วนตัวของการแจ้งเตือนใน Telegram
ขั้นตอน: ลงทะเบียนกับ Telegram
ขั้นตอน: เปิดใช้การแจ้งเตือน
ระบบยังไม่อนุญาตการแจ้งเตือน
ยังต้องขอสิทธิ์การแจ้งเตือน
ตรวจสอบสิทธิ์การแจ้งเตือนของระบบไม่ได้
Telegram ไม่ได้ยืนยันการตั้งค่าความเป็นส่วนตัวของการแจ้งเตือน
Telegram ไม่ได้ยืนยันการลงทะเบียนของอุปกรณ์นี้
คำขอไม่ได้รับการตอบกลับทันเวลา
การเชื่อมต่อล้มเหลวระหว่างคำขอ
แอปเตรียมหรือประมวลผลคำขอไม่ได้
การเปิดใช้ล้มเหลวเพราะข้อผิดพลาดที่ไม่ทราบสาเหตุ
Telegram ไม่มีการกำหนดค่าผู้ให้บริการแจ้งเตือนของแอปนี้
Telegram ส่งข้อผิดพลาดกลับมาขณะประมวลผลคำขอ
Telegram ปฏิเสธตัวระบุการแจ้งเตือนของอุปกรณ์
Telegram ตรวจสอบเซสชันของบัญชีนี้ไม่ได้
Telegram จำกัดคำขอเหล่านี้ชั่วคราว
Apple ลงทะเบียนอุปกรณ์สำหรับการแจ้งเตือนไม่ได้
ไม่มีรหัสข้อผิดพลาดสำหรับการตรวจนี้
รหัส: {code}
รีเซ็ต
Liquid Glass แบบเนทีฟ
ใช้ตัวควบคุมกระจกแบบเนทีฟของ Apple บน iOS 26 ขึ้นไป เคารพการลดความโปร่งใสและการลดการเคลื่อนไหว ปิดอยู่เป็นค่าเริ่มต้น
เชื่อมต่อเพื่อไปยังข้อความ
เปิดในเครื่องเล่นของระบบ
กำลังแสดงตัวอย่าง ลองอีกครั้งเพื่อโหลดคุณภาพที่เลือก
ประเภทเนื้อหา
คุณภาพรูปภาพ
รีเซ็ตการตั้งค่ารูปลักษณ์
รีเซ็ตการตั้งค่าการปรับแต่ง
รีเซ็ตการตั้งค่าทั้งหมด
การตั้งค่าทั้งหมดของแอปนี้จะถูกรีเซ็ตบนอุปกรณ์นี้ บัญชี เซสชัน ข้อความ และการล็อกความปลอดภัยจะยังอยู่ การตั้งค่าที่บันทึกไว้ใน Telegram จะไม่เปลี่ยน
การตั้งค่าของส่วนนี้จะถูกรีเซ็ตบนอุปกรณ์นี้ บัญชี เซสชัน ข้อความ และการล็อกความปลอดภัยจะยังอยู่ การตั้งค่าที่บันทึกไว้ใน Telegram จะไม่เปลี่ยน
สีตัวควบคุม
การตกแต่งหัวข้อและเมนู
หัวข้อรายการแชท
การทำงานของส่วนหัว
เลย์เอาต์อินเทอร์เฟซ
สไตล์ตัวควบคุม
ในวงเล็บเหลี่ยม
ไม่มีวงเล็บ
ไอคอน
การนำทาง
เมนู
แท็บด้านล่าง
การนำทางหลัก
การจัดแนวส่วนหัว
ซ้าย
เส้นคั่นแชท
เส้นประ
เส้นทึบ
ไม่มี
สีหัวข้อ
สีรอง
สีแผง
สีเส้นคั่น
สีตัวนับ
ความสูงต่ำสุดของแชท (px)
ขนาดรูปในรายการ (px)
ระยะเยื้องเส้นคั่น (px)
ความหนาของหัวข้อ
ความกว้างสูงสุดของบับเบิล (%)
แสดงสถานะออนไลน์ของการเชื่อมต่อ
ชื่อผู้ส่งในแชทส่วนตัว
เส้นขอบบับเบิล
รีเซ็ตเลย์เอาต์
ศูนย์คงขนาดปกติไว้ ตัวเลือกเหล่านี้เปลี่ยนรูปลักษณ์บนอุปกรณ์นี้เท่านั้น
แชร์กับ Apple TV
เปิดหัวข้อ
เปิดใช้หัวข้อ
ค้นหาหัวข้อ
หัวข้อใหม่
การสนทนาที่ลิงก์
ปิดใช้หัวข้อ
เลือกหัวข้อ
ลบหัวข้อ
ลบหัวข้อนี้และข้อความทั้งหมดหรือไม่
คุณเขียนในหัวข้อนี้ไม่ได้
ชื่อหัวข้อ
จัดกลุ่มเป็นหัวข้อ
จัดกลุ่มนี้เป็นหัวข้อ กลุ่มพื้นฐานจะถูกอัปเกรดเป็นซูเปอร์กรุ๊ป
หัวข้อนี้ปิดแล้ว
หัวข้อทั้งหมด
แสดงข้อความทั้งหมดรวมกันอีกครั้ง
เปิดหัวข้ออีกครั้ง
ปิดหัวข้อ
แสดง “ทั่วไป”
ซ่อน “ทั่วไป”
เมนูแชท
ไฟล์เสียง
ทำเครื่องหมายว่าอ่านแล้วหรือยังไม่อ่าน
เก็บถาวรหรือเลิกเก็บถาวร
ปักหมุดหรือเลิกปักหมุด
ไม่มีการทำงาน
ค้นหาในการตั้งค่า
SF Compact (หากติดตั้งไว้)
นโยบายความเป็นส่วนตัว
ลบบัญชี Telegram ของฉัน
ไปที่ Telegram เพื่อยืนยันการลบถาวร
รายงานข้อความ
ส่งรายงานถึง Telegram แล้ว
ความคิดเห็น
การค้นหาล่าสุด
ล้างการค้นหาล่าสุด
แชทที่ใช้บ่อย
รีเซ็ตชื่อแอป
แก้ไขเมื่อ
ดูตัวอย่างรูปภาพ
เมื่อปัดแชทไปทางซ้าย
เมื่อปัดแชทไปทางขวา
ชื่อแชทสำหรับ Siri
Siri จะใช้ชื่อแชทที่คุณเลือกในบัญชีนี้ได้
ยกเลิกการเลือกทั้งหมด
ชื่อที่แสดงของแอป
สีบับเบิลขาเข้า
สีบับเบิลขาออก
ขาเข้า
ขาออก
อัลบั้ม
ใช้พื้นหลังแชทของ Telegram เมื่อมี
ไม่มีการแจ้งเตือนล่าสุด
ล้าง
ล้างประวัติแล้ว
ผู้ชม
สี / ไล่ระดับสี
คืนค่าเริ่มต้น
ใน Telegram ด้วย
การเคลื่อนไหว
เบลอ
การหมุน
ความเข้ม
นำไปใช้กับ
บันทึกลงในไฟล์
บันทึกลงในแกลเลอรี
ทำต่อ
ลบไฟล์
ลบไฟล์ที่ดาวน์โหลดหรือไม่ การกระทำนี้ย้อนกลับไม่ได้
บันทึกลงในแกลเลอรีแล้ว
ไปที่การดาวน์โหลด
จัดการในการดาวน์โหลด
เปิดรูปภาพ
เปิดในแกลเลอรี
เปิดแอปไฟล์
เปิดสำเนาที่บันทึกไว้
สำเนาที่บันทึกไว้ไม่พร้อมใช้งานแล้ว
ไปที่ข้อความ
ดาวน์โหลดอีกครั้ง
""",
    'bn': """
ছবির ভিতরে ছবি
ছবির ভিতরে ছবি উপলব্ধ নয়।
সীমাহীন স্থানীয় পিন (শুধু এই ডিভাইসে)
পিন উপরে সরান
পিন নিচে সরান
একরঙা
বার্তার আকার (px)
হেডারের আকার (px)
নামের আকার (px)
প্রিভিউয়ের আকার (px)
মেটাডেটার আকার (px)
বার্তার লাইনের উচ্চতা (%)
বার্তাগুলোর মধ্যে দূরত্ব (px)
বার্তার অনুভূমিক প্যাডিং (px)
বার্তার উল্লম্ব প্যাডিং (px)
বোতামের ন্যূনতম উচ্চতা (px)
প্রিভিউয়ের লাইন
বাবলের সারিবদ্ধতা
প্রেরক অনুযায়ী
সবগুলো শুরুতে
সবগুলো শেষে
চ্যাট তালিকায় ছবি
চ্যাট তালিকায় সময়
চ্যাট তালিকায় কাউন্টার
আগত বার্তার লেখা
পাঠানো বার্তার লেখা
আগত বার্তার মেটাডেটা
পাঠানো বার্তার মেটাডেটা
লেখা ও পাঠযোগ্যতা
নেভিগেশন ও নিয়ন্ত্রণ
চ্যাট তালিকা
বার্তা ও বাবল
ইন্টারফেস ও বার্তার রং
চেহারার প্রিভিউ
উদাহরণ কথোপকথন
এই প্রিভিউ দিয়ে চ্যাটে ফেরার আগে আকার ও লাইন যাচাই করতে পারেন।
আপনার সেটিংসে আগত বার্তা এভাবে দেখাবে।
আর আপনার উত্তর এভাবে দেখাবে।
উদাহরণ
শূন্য সাধারণ আকার অনুসরণ করে। আলাদা আকার বেছে নেওয়া ফন্ট বদলায় না।
বাবলের পটভূমি চেহারার রং দিয়ে বদলানো হয়।
Telegram সাময়িকভাবে ডাউনলোড সীমিত করেছে। আবার চেষ্টার আগে অপেক্ষা করুন।
সিস্টেমের আরও ডায়ালগ ব্যবহার করুন
বাতিল করা হচ্ছে…
বিজ্ঞপ্তির গোপনীয়তা নিশ্চিতকরণের অপেক্ষায় আছে। অ্যাপ আবার চেষ্টা করবে; এতে Telegram-এর আগে গ্রহণ করা নিবন্ধন বাতিল হয় না।
সারিতে
ডাউনলোড সম্পূর্ণ
ডাউনলোড ব্যর্থ
ডাউনলোড বাতিল
খোলা হচ্ছে…
শেয়ারের জন্য প্রস্তুত হচ্ছে…
ডাউনলোডের অগ্রগতি
শুরু থেকে আবার চেষ্টা করুন
কোনো ডাউনলোড নেই।
এই ফাইলটি সুরক্ষিত বা অ্যাকাউন্টটি আর উপলব্ধ নয়।
কোনো উত্তর না আসায় ডাউনলোড থেমে গেছে। আপনি আবার চেষ্টা করতে পারেন।
ডাউনলোড থেমে গেছে। সংযোগ যাচাই করে আবার চেষ্টা করুন।
ফাইল সংরক্ষণের জন্য যথেষ্ট জায়গা নেই।
ফাইলটি আর উপলব্ধ নয়।
ডাউনলোড সম্পূর্ণ করা যায়নি। আপনি আবার চেষ্টা করতে পারেন।
ফাইলটি খোলা যায়নি। আপনি এটি সংরক্ষণ বা শেয়ার করতে পারেন।
আপনি এই প্যানেল বন্ধ করতে পারেন। অ্যাপ সক্রিয় থাকা পর্যন্ত ডাউনলোড চলবে।
ডাউনলোড যাচাই করা যায়নি। আবার চেষ্টা করুন।
ডাউনলোড শুরু করা যায়নি। সংযোগ যাচাই করে আবার চেষ্টা করুন।
এই কাজটি সম্পূর্ণ করা যায়নি। আবার চেষ্টা করুন।
বিজ্ঞপ্তি যাচাই করুন
সিস্টেম বিজ্ঞপ্তির অনুমতি দিয়েছে।
সিস্টেমের অনুমতি: যাচাই করা হয়নি।
এই যাচাই নিবন্ধনের অবস্থা পড়ে। এটি কোনো পরীক্ষামূলক বিজ্ঞপ্তি পাঠায় না।
এই অ্যাপে বিজ্ঞপ্তি বন্ধ আছে।
অনুমতি প্রত্যাখ্যাত। সিস্টেম সেটিংসে বিজ্ঞপ্তি চালু করুন।
বিজ্ঞপ্তির অনুমতি এখনও দেওয়া হয়নি।
Telegram {count}টি অ্যাকাউন্টের নিবন্ধন গ্রহণ করেছে।
বিজ্ঞপ্তি চালু করা সম্পূর্ণ হয়নি। অ্যাপ স্বয়ংক্রিয়ভাবে আবার চেষ্টা করবে।
বিজ্ঞপ্তির নিবন্ধন যাচাই করতে একটি অ্যাকাউন্ট সংযুক্ত করুন।
সিস্টেম বিজ্ঞপ্তি চালু করতে পারেনি।
বিজ্ঞপ্তির নিবন্ধন সম্পূর্ণ হওয়ার অপেক্ষা চলছে।
Apple পরিবেশ: ডেভেলপমেন্ট।
Apple পরিবেশ: বিতরণ।
সতর্কতা না দেখালে সিস্টেম সেটিংসে বিজ্ঞপ্তির অনুমতি ও ফোকাস মোড যাচাই করুন।
অবস্থা যাচাই করা যায়নি। আবার চেষ্টা করুন।
বিজ্ঞপ্তি চালু করা সম্পূর্ণ করা যায়নি।
Telegram-এ নিবন্ধিত অ্যাকাউন্ট: {registered}। সংযুক্ত অ্যাকাউন্ট: {connected}।
ধাপ: সিস্টেমের বিজ্ঞপ্তি অনুমতি।
ধাপ: Apple-এ ডিভাইস নিবন্ধন।
ধাপ: সিস্টেমে ডিভাইস নিবন্ধন।
ধাপ: Telegram-এ বিজ্ঞপ্তির গোপনীয়তা।
ধাপ: Telegram-এ নিবন্ধন।
ধাপ: বিজ্ঞপ্তি চালু করা।
সিস্টেম বিজ্ঞপ্তির অনুমতি দেয়নি।
বিজ্ঞপ্তির অনুমতি এখনও চাইতে হবে।
সিস্টেমের বিজ্ঞপ্তি অনুমতি যাচাই করা যায়নি।
Telegram বিজ্ঞপ্তির গোপনীয়তা সেটিংস নিশ্চিত করেনি।
Telegram এই ডিভাইসের নিবন্ধন নিশ্চিত করেনি।
অনুরোধের উত্তর সময়মতো আসেনি।
অনুরোধের সময় সংযোগ ব্যর্থ হয়েছে।
অ্যাপ অনুরোধটি প্রস্তুত বা প্রক্রিয়া করতে পারেনি।
অজানা ত্রুটির কারণে চালু করা ব্যর্থ হয়েছে।
Telegram-এ এই অ্যাপের বিজ্ঞপ্তি প্রদানকারীর কনফিগারেশন নেই।
অনুরোধ প্রক্রিয়া করার সময় Telegram ত্রুটি ফেরত দিয়েছে।
Telegram ডিভাইসের বিজ্ঞপ্তি শনাক্তকারী প্রত্যাখ্যান করেছে।
Telegram এই অ্যাকাউন্টের সেশন যাচাই করতে পারেনি।
Telegram সাময়িকভাবে এই অনুরোধগুলো সীমিত করেছে।
Apple বিজ্ঞপ্তির জন্য ডিভাইস নিবন্ধন করতে পারেনি।
এই যাচাইয়ের জন্য কোনো ত্রুটি কোড নেই।
কোড: {code}।
রিসেট করুন
নেটিভ Liquid Glass
iOS 26 বা পরবর্তী সংস্করণে Apple-এর নেটিভ কাচের নিয়ন্ত্রণ ব্যবহার করুন। স্বচ্ছতা কমান ও গতি কমান মেনে চলে। ডিফল্টভাবে বন্ধ।
বার্তায় যেতে সংযুক্ত হন।
সিস্টেম প্লেয়ারে খুলুন
প্রিভিউ দেখানো হচ্ছে। বেছে নেওয়া মান লোড করতে আবার চেষ্টা করুন।
বিষয়বস্তুর ধরন
ছবির মান
চেহারার সেটিংস রিসেট করুন
কাস্টমাইজেশন সেটিংস রিসেট করুন
সব সেটিংস রিসেট করুন
এই ডিভাইসে এই অ্যাপের সব সেটিংস রিসেট হবে। আপনার অ্যাকাউন্ট, সেশন, বার্তা ও নিরাপত্তা লক থাকবে। Telegram-এ সংরক্ষিত সেটিংস বদলাবে না।
এই ডিভাইসে এই অংশের সেটিংস রিসেট হবে। আপনার অ্যাকাউন্ট, সেশন, বার্তা ও নিরাপত্তা লক থাকবে। Telegram-এ সংরক্ষিত সেটিংস বদলাবে না।
নিয়ন্ত্রণের রং
শিরোনাম ও মেনুর সাজসজ্জা
চ্যাট তালিকার শিরোনাম
হেডারের কাজ
ইন্টারফেসের বিন্যাস
নিয়ন্ত্রণের শৈলী
বর্গ বন্ধনীতে
বন্ধনী ছাড়া
আইকন
নেভিগেশন
মেনু
নিচের ট্যাব
প্রধান নেভিগেশন
হেডারের সারিবদ্ধতা
বাম
চ্যাট বিভাজক
ড্যাশযুক্ত
নিরবচ্ছিন্ন
কোনোটিই নয়
শিরোনামের রং
গৌণ রং
প্যানেলের রং
বিভাজকের রং
কাউন্টারের রং
চ্যাটের ন্যূনতম উচ্চতা (px)
তালিকায় ছবির আকার (px)
বিভাজকের ইনসেট (px)
শিরোনামের পুরুত্ব
বাবলের সর্বোচ্চ প্রস্থ (%)
সংযোগের অনলাইন অবস্থা দেখান
ব্যক্তিগত চ্যাটে প্রেরকের নাম
বাবলের সীমানা
বিন্যাস রিসেট করুন
শূন্য স্বাভাবিক আকার রাখে। এই বিকল্পগুলো শুধু এই ডিভাইসে চেহারা বদলায়।
Apple TV-তে শেয়ার করুন
বিষয় খুলুন
বিষয় চালু করুন
বিষয় খুঁজুন
নতুন বিষয়
সংযুক্ত আলোচনা
বিষয় বন্ধ করুন
একটি বিষয় বেছে নিন
বিষয় মুছুন
এই বিষয় ও এর সব বার্তা মুছবেন?
আপনি এই বিষয়ে লিখতে পারবেন না।
বিষয়ের নাম
গ্রুপটি বিষয় অনুযায়ী সাজান
এই গ্রুপটি বিষয় অনুযায়ী সাজান। সাধারণ গ্রুপ সুপারগ্রুপে রূপান্তরিত হবে।
এই বিষয়টি বন্ধ।
সব বিষয়
সব বার্তা আবার একসাথে দেখান
বিষয় আবার খুলুন
বিষয় বন্ধ করুন
“সাধারণ” দেখান
“সাধারণ” লুকান
চ্যাট মেনু
অডিও ফাইল
পঠিত বা অপঠিত চিহ্নিত করুন
আর্কাইভ বা আনআর্কাইভ করুন
পিন বা আনপিন করুন
কোনো কাজ নয়
সেটিংসে খুঁজুন
SF Compact (ইনস্টল থাকলে)
গোপনীয়তা নীতি
আমার Telegram অ্যাকাউন্ট মুছুন
স্থায়ীভাবে মোছা নিশ্চিত করতে Telegram-এ চালিয়ে যান
বার্তা রিপোর্ট করুন
রিপোর্ট Telegram-এ পাঠানো হয়েছে।
মন্তব্য
সাম্প্রতিক অনুসন্ধান
সাম্প্রতিক অনুসন্ধান মুছুন
ঘন ঘন ব্যবহৃত চ্যাট
অ্যাপের নাম রিসেট করুন
সম্পাদনার সময়
ছবির প্রিভিউ
চ্যাট বাঁদিকে সোয়াইপ করলে
চ্যাট ডানদিকে সোয়াইপ করলে
Siri-র জন্য চ্যাটের নাম
এই অ্যাকাউন্টে আপনার বেছে নেওয়া চ্যাটের নাম Siri ব্যবহার করতে পারবে।
সব নির্বাচন বাতিল করুন
অ্যাপের প্রদর্শিত নাম
আগত বাবলের রং
পাঠানো বাবলের রং
আগত
বহির্গামী
অ্যালবাম
উপলব্ধ হলে Telegram-এর চ্যাট পটভূমি ব্যবহার করুন
সাম্প্রতিক কোনো বিজ্ঞপ্তি নেই।
মুছুন
ইতিহাস মোছা হয়েছে।
দর্শক
রং / গ্রেডিয়েন্ট
ডিফল্ট ফিরিয়ে আনুন
Telegram-এও
গতি
ঝাপসা
ঘূর্ণন
তীব্রতা
প্রয়োগ করুন
Files-এ সংরক্ষণ করুন
গ্যালারিতে সংরক্ষণ করুন
আবার শুরু করুন
ফাইল মুছুন
ডাউনলোড করা ফাইলটি মুছবেন? এটি আর ফেরানো যাবে না।
গ্যালারিতে সংরক্ষিত হয়েছে।
ডাউনলোডে যান
ডাউনলোডে পরিচালনা করুন
ফটো খুলুন
গ্যালারিতে খুলুন
ফাইলস অ্যাপ খুলুন
সংরক্ষিত কপি খুলুন
সংরক্ষিত কপিটি আর উপলব্ধ নেই।
বার্তায় যান
আবার ডাউনলোড করুন
""",
    'fil': """
Picture in Picture
Hindi available ang Picture in Picture.
Walang limitasyong lokal na pin (sa device na ito lang)
Ilipat pataas ang pin
Ilipat pababa ang pin
Monochrome
Laki ng mga mensahe (px)
Laki ng header (px)
Laki ng mga pangalan (px)
Laki ng preview (px)
Laki ng metadata (px)
Taas ng linya ng mga mensahe (%)
Pagitan ng mga mensahe (px)
Pahalang na padding ng mensahe (px)
Patayong padding ng mensahe (px)
Pinakamababang taas ng button (px)
Mga linya ng preview
Pagkakahanay ng mga bubble
Ayon sa nagpadala
Lahat sa simula
Lahat sa dulo
Mga larawan sa listahan ng chat
Mga oras sa listahan ng chat
Mga bilang sa listahan ng chat
Teksto ng mga natanggap na mensahe
Teksto ng mga ipinadalang mensahe
Metadata ng mga natanggap na mensahe
Metadata ng mga ipinadalang mensahe
Teksto at pagiging nababasa
Nabigasyon at mga kontrol
Listahan ng chat
Mga mensahe at bubble
Mga kulay ng interface at mensahe
Preview ng hitsura
Halimbawang usapan
Hinahayaan ka ng preview na ito na suriin ang laki at mga linya bago bumalik sa iyong mga chat.
Ganito ang magiging hitsura ng natanggap na mensahe sa iyong mga setting.
At ganito ang magiging hitsura ng iyong sagot.
Halimbawa
Ang zero ay sumusunod sa pangkalahatang laki. Hindi binabago ng hiwalay na laki ang napiling typeface.
Binabago ang background ng mga bubble gamit ang mga kulay sa Hitsura.
Pansamantalang nilimitahan ng Telegram ang mga download. Maghintay bago subukang muli.
Gumamit ng mas maraming dialog ng system
Kinakansela…
Naghihintay ng kumpirmasyon ang privacy ng notification. Susubukan muli ng app; hindi nito pinawawalang-bisa ang mga rehistrong tinanggap na ng Telegram.
Nakapila
Tapos na ang download
Nabigo ang download
Kinansela ang download
Binubuksan…
Inihahanda para ibahagi…
Progreso ng download
Subukang muli mula sa simula
Walang download.
Protektado ang file na ito o hindi na available ang account.
Huminto ang download dahil walang dumating na tugon. Maaari mo itong subukang muli.
Huminto ang download. Suriin ang koneksyon at subukang muli.
Walang sapat na espasyo para i-save ang file.
Hindi na available ang file.
Hindi natapos ang download. Maaari mo itong subukang muli.
Hindi mabuksan ang file. Maaari mo itong i-save o ibahagi.
Maaari mong isara ang panel na ito. Magpapatuloy ang mga download habang aktibo ang app.
Hindi masuri ang download. Subukang muli.
Hindi masimulan ang download. Suriin ang koneksyon at subukang muli.
Hindi natapos ang aksyong ito. Subukang muli.
Suriin ang mga notification
Ibinigay ng system ang pahintulot sa notification.
Pahintulot ng system: hindi pa nasusuri.
Binabasa ng pagsusuring ito ang status ng rehistro. Hindi ito nagpapadala ng test notification.
Naka-off ang mga notification sa app na ito.
Tinanggihan ang pahintulot. I-on ang mga notification sa Settings ng system.
Hindi pa naibibigay ang pahintulot para sa mga notification.
Tinanggap ng Telegram ang rehistro ng {count} account.
Hindi pa tapos ang pag-activate ng mga notification. Awtomatikong susubukan muli ng app.
Magkonekta ng account para suriin ang rehistro ng notification.
Hindi ma-on ng system ang mga notification.
Hinihintay na matapos ang rehistro ng notification.
Apple environment: development.
Apple environment: distribution.
Kung hindi lumalabas ang mga alerto, suriin ang pahintulot sa notification at mga Focus mode sa Settings ng system.
Hindi masuri ang status. Subukang muli.
Hindi natapos ang pag-activate ng mga notification.
Mga account na nakarehistro sa Telegram: {registered}. Mga nakakonektang account: {connected}.
Hakbang: pahintulot sa notification ng system.
Hakbang: pagrehistro ng device sa Apple.
Hakbang: pagrehistro ng device sa system.
Hakbang: privacy ng notification sa Telegram.
Hakbang: pagrehistro sa Telegram.
Hakbang: pag-activate ng mga notification.
Hindi pinahintulutan ng system ang mga notification.
Kailangan pang humingi ng pahintulot sa notification.
Hindi masuri ang pahintulot sa notification ng system.
Hindi kinumpirma ng Telegram ang mga setting ng privacy ng notification.
Hindi kinumpirma ng Telegram ang rehistro ng device na ito.
Hindi nakatanggap ng tugon sa oras ang request.
Nabigo ang koneksyon habang ginagawa ang request.
Hindi naihanda o naproseso ng app ang request.
Nabigo ang pag-activate dahil sa hindi matukoy na error.
Wala sa Telegram ang configuration ng notification provider ng app na ito.
Nagbalik ang Telegram ng error habang pinoproseso ang request.
Tinanggihan ng Telegram ang notification identifier ng device.
Hindi ma-validate ng Telegram ang session ng account na ito.
Pansamantalang nilimitahan ng Telegram ang mga request na ito.
Hindi mairehistro ng Apple ang device para sa mga notification.
Walang available na error code para sa pagsusuring ito.
Code: {code}.
I-reset
Native na Liquid Glass
Gamitin ang native na glass control ng Apple sa iOS 26 o mas bago. Sinusunod ang Reduce Transparency at Reduce Motion. Naka-off bilang default.
Kumonekta para pumunta sa mensahe.
Buksan sa player ng system
Preview ang ipinapakita. Subukang muli para i-load ang napiling kalidad.
Uri ng nilalaman
Kalidad ng larawan
I-reset ang mga setting ng hitsura
I-reset ang mga setting ng pag-customize
I-reset ang lahat ng setting
Ire-reset ang lahat ng setting ng app na ito sa device na ito. Mananatili ang iyong mga account, session, mensahe at security lock. Hindi magbabago ang mga setting na naka-save sa Telegram.
Ire-reset ang mga setting ng seksyong ito sa device na ito. Mananatili ang iyong mga account, session, mensahe at security lock. Hindi magbabago ang mga setting na naka-save sa Telegram.
Kulay ng mga kontrol
Dekorasyon ng mga pamagat at menu
Pamagat ng listahan ng chat
Aksyon sa header
Layout ng interface
Istilo ng mga kontrol
Nasa bracket
Walang bracket
Mga icon
Nabigasyon
Menu
Mga tab sa ibaba
Pangunahing nabigasyon
Pagkakahanay ng header
Kaliwa
Mga separator ng chat
Putol-putol
Tuloy-tuloy
Wala
Kulay ng mga pamagat
Pangalawang kulay
Kulay ng mga panel
Kulay ng mga separator
Kulay ng mga bilang
Pinakamababang taas ng chat (px)
Laki ng larawan sa listahan (px)
Inset ng separator (px)
Kapal ng pamagat
Pinakamalaking lapad ng bubble (%)
Ipakita ang online na status ng koneksyon
Mga pangalan ng nagpadala sa mga pribadong chat
Mga border ng bubble
I-reset ang layout
Pinapanatili ng zero ang karaniwang laki. Binabago lang ng mga opsyong ito ang hitsura sa device na ito.
Ibahagi sa Apple TV
Buksan ang paksa
I-on ang mga paksa
Maghanap ng mga paksa
Bagong paksa
Naka-link na talakayan
I-off ang mga paksa
Pumili ng paksa
Burahin ang paksa
Burahin ang paksang ito at lahat ng mensahe nito?
Hindi ka makakasulat sa paksang ito.
Pangalan ng paksa
Ayusin ang grupo ayon sa mga paksa
Ayusin ang grupong ito ayon sa mga paksa. Gagawing supergroup ang basic group.
Sarado ang paksang ito.
Lahat ng paksa
Ipakitang muli nang magkakasama ang lahat ng mensahe
Buksang muli ang paksa
Isara ang paksa
Ipakita ang General
Itago ang General
Menu ng chat
Audio file
Markahan bilang nabasa o hindi pa nabasa
I-archive o i-unarchive
I-pin o i-unpin
Walang aksyon
Maghanap sa mga setting
SF Compact (kung naka-install)
Patakaran sa privacy
Burahin ang aking Telegram account
Magpatuloy sa Telegram para kumpirmahin ang permanenteng pagbura
I-report ang mensahe
Naipadala ang report sa Telegram.
Komento
Mga kamakailang paghahanap
I-clear ang mga kamakailang paghahanap
Mga madalas na chat
I-reset ang pangalan ng app
Na-edit noong
I-preview ang mga larawan
Pag-swipe ng chat pakaliwa
Pag-swipe ng chat pakanan
Mga pangalan ng chat para sa Siri
Magagamit ni Siri ang mga pangalan ng mga chat na pipiliin mo sa account na ito.
Alisin ang lahat ng check
Ipinapakitang pangalan ng app
Kulay ng mga natanggap na bubble
Kulay ng mga ipinadalang bubble
Papasok
Palabas
Album
Gamitin ang mga background ng chat ng Telegram kapag available
Walang kamakailang notification.
I-clear
Na-clear ang history.
Audience
Kulay / gradient
Ibalik ang default
Pati sa Telegram
Galaw
Blur
Pag-ikot
Tindi
Ilapat sa
I-save sa Files
I-save sa gallery
Ituloy
Burahin ang file
Burahin ang na-download na file? Hindi na ito maibabalik.
Na-save sa gallery.
Pumunta sa download
Pamahalaan sa Mga Download
Buksan ang Photos
Buksan sa gallery
Buksan ang Files app
Buksan ang naka-save na kopya
Hindi na available ang naka-save na kopya.
Pumunta sa mensahe
I-download muli
""",
    'ur': """
تصویر میں تصویر
تصویر میں تصویر دستیاب نہیں ہے۔
لامحدود مقامی پن (صرف اس آلے پر)
پن اوپر لے جائیں
پن نیچے لے جائیں
یک رنگ
پیغامات کا سائز (px)
ہیڈر کا سائز (px)
ناموں کا سائز (px)
پیش منظر کا سائز (px)
میٹا ڈیٹا کا سائز (px)
پیغامات کی سطری اونچائی (%)
پیغامات کے درمیان فاصلہ (px)
پیغامات کی افقی پیڈنگ (px)
پیغامات کی عمودی پیڈنگ (px)
بٹنوں کی کم از کم اونچائی (px)
پیش منظر کی سطریں
بلبلوں کی ترتیب
بھیجنے والے کے مطابق
سب شروع میں
سب آخر میں
چیٹ فہرست میں تصاویر
چیٹ فہرست میں اوقات
چیٹ فہرست میں کاؤنٹر
موصولہ پیغامات کا متن
بھیجے گئے پیغامات کا متن
موصولہ پیغامات کا میٹا ڈیٹا
بھیجے گئے پیغامات کا میٹا ڈیٹا
متن اور پڑھنے میں آسانی
نیویگیشن اور کنٹرولز
چیٹ فہرست
پیغامات اور بلبلے
انٹرفیس اور پیغامات کے رنگ
ظاہری شکل کا پیش منظر
مثالی گفتگو
اس پیش منظر سے آپ اپنی چیٹس پر واپس جانے سے پہلے سائز اور سطریں دیکھ سکتے ہیں۔
آپ کی ترتیبات کے ساتھ موصولہ پیغام ایسا دکھائی دے گا۔
اور آپ کا جواب ایسا دکھائی دے گا۔
مثال
صفر عمومی سائز اپناتا ہے۔ الگ سائز منتخب فونٹ نہیں بدلتے۔
بلبلوں کے پس منظر ظاہری شکل کے رنگوں سے بدلے جاتے ہیں۔
Telegram نے ڈاؤن لوڈز کو عارضی طور پر محدود کر دیا ہے۔ دوبارہ کوشش سے پہلے انتظار کریں۔
سسٹم کے مزید ڈائیلاگ استعمال کریں
منسوخ ہو رہا ہے…
اطلاعات کی رازداری تصدیق کی منتظر ہے۔ ایپ دوبارہ کوشش کرے گی؛ اس سے Telegram کی پہلے سے قبول کردہ رجسٹریشنز منسوخ نہیں ہوتیں۔
قطار میں
ڈاؤن لوڈ مکمل
ڈاؤن لوڈ ناکام
ڈاؤن لوڈ منسوخ
کھل رہا ہے…
شیئر کرنے کی تیاری…
ڈاؤن لوڈ کی پیش رفت
شروع سے دوبارہ کوشش کریں
کوئی ڈاؤن لوڈ نہیں۔
یہ فائل محفوظ ہے یا اکاؤنٹ اب دستیاب نہیں۔
جواب نہ ملنے کی وجہ سے ڈاؤن لوڈ رک گیا۔ آپ دوبارہ کوشش کر سکتے ہیں۔
ڈاؤن لوڈ رک گیا۔ کنکشن چیک کریں اور دوبارہ کوشش کریں۔
فائل محفوظ کرنے کے لیے کافی جگہ نہیں ہے۔
فائل اب دستیاب نہیں۔
ڈاؤن لوڈ مکمل نہیں ہو سکا۔ آپ دوبارہ کوشش کر سکتے ہیں۔
فائل نہیں کھل سکی۔ آپ اسے محفوظ یا شیئر کر سکتے ہیں۔
آپ یہ پینل بند کر سکتے ہیں۔ ایپ فعال رہنے تک ڈاؤن لوڈز جاری رہیں گے۔
ڈاؤن لوڈ کی جانچ نہیں ہو سکی۔ دوبارہ کوشش کریں۔
ڈاؤن لوڈ شروع نہیں ہو سکا۔ کنکشن چیک کریں اور دوبارہ کوشش کریں۔
یہ عمل مکمل نہیں ہو سکا۔ دوبارہ کوشش کریں۔
اطلاعات چیک کریں
سسٹم نے اطلاعات کی اجازت دے دی ہے۔
سسٹم کی اجازت: چیک نہیں کی گئی۔
یہ جانچ رجسٹریشن کی حالت پڑھتی ہے۔ یہ آزمائشی اطلاع نہیں بھیجتی۔
اس ایپ میں اطلاعات بند ہیں۔
اجازت مسترد۔ سسٹم کی ترتیبات میں اطلاعات آن کریں۔
اطلاعات کی اجازت ابھی نہیں دی گئی۔
Telegram نے {count} اکاؤنٹ کی رجسٹریشن قبول کر لی ہے۔
اطلاعات کی فعال کاری مکمل نہیں ہوئی۔ ایپ خود بخود دوبارہ کوشش کرے گی۔
اطلاعات کی رجسٹریشن چیک کرنے کے لیے کوئی اکاؤنٹ جوڑیں۔
سسٹم اطلاعات آن نہیں کر سکا۔
اطلاعات کی رجسٹریشن مکمل ہونے کا انتظار ہے۔
Apple ماحول: ڈویلپمنٹ۔
Apple ماحول: تقسیم۔
اگر الرٹس ظاہر نہ ہوں تو سسٹم کی ترتیبات میں اطلاعات کی اجازت اور فوکس موڈز چیک کریں۔
حالت چیک نہیں ہو سکی۔ دوبارہ کوشش کریں۔
اطلاعات کی فعال کاری مکمل نہیں ہو سکی۔
Telegram میں رجسٹرڈ اکاؤنٹس: {registered}۔ جڑے ہوئے اکاؤنٹس: {connected}۔
مرحلہ: سسٹم کی اطلاعات کی اجازت۔
مرحلہ: Apple کے ساتھ آلے کی رجسٹریشن۔
مرحلہ: سسٹم کے ساتھ آلے کی رجسٹریشن۔
مرحلہ: Telegram میں اطلاعات کی رازداری۔
مرحلہ: Telegram کے ساتھ رجسٹریشن۔
مرحلہ: اطلاعات کی فعال کاری۔
سسٹم نے اطلاعات کی اجازت نہیں دی۔
اطلاعات کی اجازت ابھی مانگنی ہے۔
سسٹم کی اطلاعات کی اجازت چیک نہیں ہو سکی۔
Telegram نے اطلاعات کی رازداری کی ترتیبات کی تصدیق نہیں کی۔
Telegram نے اس آلے کی رجسٹریشن کی تصدیق نہیں کی۔
درخواست کا جواب وقت پر نہیں ملا۔
درخواست کے دوران کنکشن ناکام ہو گیا۔
ایپ درخواست تیار یا پروسیس نہیں کر سکی۔
نامعلوم خرابی کی وجہ سے فعال کاری ناکام ہو گئی۔
Telegram میں اس ایپ کے اطلاعاتی فراہم کنندہ کی ترتیب موجود نہیں۔
Telegram نے درخواست پروسیس کرتے ہوئے خرابی لوٹائی۔
Telegram نے آلے کا اطلاعاتی شناخت کنندہ مسترد کر دیا۔
Telegram اس اکاؤنٹ کے سیشن کی توثیق نہیں کر سکا۔
Telegram نے ان درخواستوں کو عارضی طور پر محدود کر دیا ہے۔
Apple اطلاعات کے لیے آلہ رجسٹر نہیں کر سکا۔
اس جانچ کے لیے کوئی خرابی کوڈ دستیاب نہیں۔
کوڈ: {code}۔
ری سیٹ
مقامی Liquid Glass
iOS 26 یا جدید تر پر Apple کے مقامی شیشے والے کنٹرولز استعمال کریں۔ شفافیت کم کریں اور حرکت کم کریں کی پابندی کرتا ہے۔ بطور ڈیفالٹ بند۔
پیغام تک جانے کے لیے جڑیں۔
سسٹم پلیئر میں کھولیں
پیش منظر دکھایا جا رہا ہے۔ منتخب معیار لوڈ کرنے کے لیے دوبارہ کوشش کریں۔
مواد کی قسم
تصاویر کا معیار
ظاہری شکل کی ترتیبات ری سیٹ کریں
حسب ضرورت ترتیبات ری سیٹ کریں
تمام ترتیبات ری سیٹ کریں
اس آلے پر اس ایپ کی تمام ترتیبات ری سیٹ ہو جائیں گی۔ آپ کے اکاؤنٹس، سیشنز، پیغامات اور سیکیورٹی لاک برقرار رہیں گے۔ Telegram میں محفوظ ترتیبات نہیں بدلیں گی۔
اس آلے پر اس حصے کی ترتیبات ری سیٹ ہو جائیں گی۔ آپ کے اکاؤنٹس، سیشنز، پیغامات اور سیکیورٹی لاک برقرار رہیں گے۔ Telegram میں محفوظ ترتیبات نہیں بدلیں گی۔
کنٹرولز کا رنگ
عنوانات اور مینوز کی سجاوٹ
چیٹ فہرست کا عنوان
ہیڈر کا عمل
انٹرفیس کی ترتیب
کنٹرولز کا انداز
مربع قوسین میں
قوسین کے بغیر
آئیکنز
نیویگیشن
مینو
نیچے والے ٹیبز
مرکزی نیویگیشن
ہیڈر کی ترتیب
بائیں
چیٹس کے جداکار
ٹوٹی لکیر
مسلسل لکیر
کوئی نہیں
عنوانات کا رنگ
ثانوی رنگ
پینلز کا رنگ
جداکاروں کا رنگ
کاؤنٹرز کا رنگ
چیٹس کی کم از کم اونچائی (px)
فہرست میں تصاویر کا سائز (px)
جداکاروں کا حاشیہ (px)
عنوانات کی موٹائی
بلبلوں کی زیادہ سے زیادہ چوڑائی (%)
کنکشن کی آن لائن حالت دکھائیں
نجی چیٹس میں بھیجنے والوں کے نام
بلبلوں کے کنارے
ترتیب ری سیٹ کریں
صفر معمول کا سائز برقرار رکھتا ہے۔ یہ اختیارات صرف اس آلے پر ظاہری شکل بدلتے ہیں۔
Apple TV کے ساتھ شیئر کریں
موضوع کھولیں
موضوعات فعال کریں
موضوعات تلاش کریں
نیا موضوع
منسلک گفتگو
موضوعات غیر فعال کریں
کوئی موضوع منتخب کریں
موضوع حذف کریں
کیا یہ موضوع اور اس کے تمام پیغامات حذف کریں؟
آپ اس موضوع میں نہیں لکھ سکتے۔
موضوع کا نام
گروپ کو موضوعات میں منظم کریں
اس گروپ کو موضوعات میں منظم کریں۔ بنیادی گروپ سپر گروپ میں بدل جائے گا۔
یہ موضوع بند ہے۔
تمام موضوعات
تمام پیغامات دوبارہ ایک ساتھ دکھائیں
موضوع دوبارہ کھولیں
موضوع بند کریں
«عمومی» دکھائیں
«عمومی» چھپائیں
چیٹ مینو
آڈیو فائل
پڑھا یا نہ پڑھا نشان زد کریں
آرکائیو یا ان آرکائیو کریں
پن یا ان پن کریں
کوئی عمل نہیں
ترتیبات میں تلاش کریں
SF Compact (اگر انسٹال ہو)
رازداری کی پالیسی
میرا Telegram اکاؤنٹ حذف کریں
مستقل حذف کی تصدیق کے لیے Telegram میں جاری رکھیں
پیغام کی رپورٹ کریں
رپورٹ Telegram کو بھیج دی گئی۔
تبصرہ
حالیہ تلاشیں
حالیہ تلاشیں صاف کریں
اکثر استعمال ہونے والی چیٹس
ایپ کا نام ری سیٹ کریں
ترمیم کی تاریخ
تصاویر کا پیش منظر
چیٹ کو بائیں سوائپ کرنے پر
چیٹ کو دائیں سوائپ کرنے پر
Siri کے لیے چیٹس کے نام
Siri اس اکاؤنٹ میں آپ کی منتخب کردہ چیٹس کے نام استعمال کر سکے گا۔
سب کا انتخاب ہٹائیں
ایپ کا ظاہری نام
موصولہ بلبلوں کا رنگ
بھیجے گئے بلبلوں کا رنگ
موصولہ
بھیجا گیا
البم
دستیاب ہونے پر Telegram کے چیٹ پس منظر استعمال کریں
کوئی حالیہ اطلاع نہیں۔
صاف کریں
تاریخچہ صاف کر دیا گیا۔
سامعین
رنگ / گریڈینٹ
ڈیفالٹ بحال کریں
Telegram میں بھی
حرکت
دھندلاہٹ
گردش
شدت
اس پر لاگو کریں
Files میں محفوظ کریں
گیلری میں محفوظ کریں
دوبارہ شروع کریں
فائل حذف کریں
کیا ڈاؤن لوڈ شدہ فائل حذف کریں؟ اسے واپس نہیں کیا جا سکتا۔
گیلری میں محفوظ ہو گیا۔
ڈاؤن لوڈ پر جائیں
ڈاؤن لوڈز میں منظم کریں
فوٹوز کھولیں
گیلری میں کھولیں
فائلز ایپ کھولیں
محفوظ کردہ کاپی کھولیں
محفوظ کردہ کاپی اب دستیاب نہیں ہے۔
پیغام پر جائیں
دوبارہ ڈاؤن لوڈ کریں
""",
    'vi': """
Hình trong hình
Hình trong hình không khả dụng.
Ghim cục bộ không giới hạn (chỉ trên thiết bị này)
Di chuyển ghim lên
Di chuyển ghim xuống
Đơn sắc
Cỡ tin nhắn (px)
Cỡ tiêu đề (px)
Cỡ tên (px)
Cỡ xem trước (px)
Cỡ siêu dữ liệu (px)
Giãn dòng tin nhắn (%)
Khoảng cách giữa tin nhắn (px)
Đệm ngang tin nhắn (px)
Đệm dọc tin nhắn (px)
Chiều cao nút tối thiểu (px)
Số dòng xem trước
Căn chỉnh bong bóng
Theo người gửi
Tất cả ở đầu
Tất cả ở cuối
Ảnh trong danh sách chat
Giờ trong danh sách chat
Bộ đếm trong danh sách chat
Chữ tin nhắn nhận được
Chữ tin nhắn đã gửi
Siêu dữ liệu tin nhắn nhận được
Siêu dữ liệu tin nhắn đã gửi
Chữ và độ dễ đọc
Điều hướng và điều khiển
Danh sách chat
Tin nhắn và bong bóng
Màu giao diện và tin nhắn
Xem trước giao diện
Cuộc trò chuyện mẫu
Bản xem trước này giúp bạn kiểm tra cỡ chữ và số dòng trước khi quay lại các cuộc chat.
Tin nhắn nhận được sẽ trông như thế này với cài đặt của bạn.
Và câu trả lời của bạn sẽ trông như thế này.
Ví dụ
Số 0 dùng cỡ chung. Các cỡ riêng không thay đổi phông chữ đã chọn.
Nền bong bóng được đổi bằng các màu trong Giao diện.
Telegram tạm thời giới hạn tải xuống. Hãy chờ trước khi thử lại.
Dùng thêm hộp thoại hệ thống
Đang hủy…
Quyền riêng tư của thông báo đang chờ xác nhận. Ứng dụng sẽ thử lại; điều này không làm mất hiệu lực các đăng ký Telegram đã chấp nhận.
Đang chờ
Đã tải xuống xong
Tải xuống thất bại
Đã hủy tải xuống
Đang mở…
Đang chuẩn bị chia sẻ…
Tiến trình tải xuống
Thử lại từ đầu
Không có tải xuống.
Tệp này được bảo vệ hoặc tài khoản không còn khả dụng.
Tải xuống đã dừng vì không có phản hồi. Bạn có thể thử lại.
Tải xuống đã dừng. Hãy kiểm tra kết nối và thử lại.
Không đủ dung lượng để lưu tệp.
Tệp không còn khả dụng.
Không thể hoàn tất tải xuống. Bạn có thể thử lại.
Không thể mở tệp. Bạn có thể lưu hoặc chia sẻ tệp.
Bạn có thể đóng bảng này. Tải xuống sẽ tiếp tục khi ứng dụng đang hoạt động.
Không thể kiểm tra tải xuống. Hãy thử lại.
Không thể bắt đầu tải xuống. Hãy kiểm tra kết nối và thử lại.
Không thể hoàn tất thao tác này. Hãy thử lại.
Kiểm tra thông báo
Hệ thống đã cấp quyền thông báo.
Quyền hệ thống: chưa kiểm tra.
Lần kiểm tra này đọc trạng thái đăng ký. Không gửi thông báo thử.
Thông báo đang tắt trong ứng dụng này.
Quyền bị từ chối. Hãy bật thông báo trong Cài đặt hệ thống.
Chưa cấp quyền thông báo.
Telegram đã chấp nhận đăng ký cho {count} tài khoản.
Chưa hoàn tất kích hoạt thông báo. Ứng dụng sẽ tự động thử lại.
Kết nối một tài khoản để kiểm tra đăng ký thông báo.
Hệ thống không thể bật thông báo.
Đang chờ hoàn tất đăng ký thông báo.
Môi trường Apple: phát triển.
Môi trường Apple: phân phối.
Nếu không thấy cảnh báo, hãy kiểm tra quyền thông báo và các chế độ Tập trung trong Cài đặt hệ thống.
Không thể kiểm tra trạng thái. Hãy thử lại.
Không thể hoàn tất kích hoạt thông báo.
Tài khoản đã đăng ký với Telegram: {registered}. Tài khoản đã kết nối: {connected}.
Bước: quyền thông báo của hệ thống.
Bước: đăng ký thiết bị với Apple.
Bước: đăng ký thiết bị với hệ thống.
Bước: quyền riêng tư thông báo trên Telegram.
Bước: đăng ký với Telegram.
Bước: kích hoạt thông báo.
Hệ thống chưa cho phép thông báo.
Vẫn cần yêu cầu quyền thông báo.
Không thể kiểm tra quyền thông báo của hệ thống.
Telegram chưa xác nhận cài đặt quyền riêng tư của thông báo.
Telegram chưa xác nhận đăng ký của thiết bị này.
Yêu cầu không nhận được phản hồi kịp thời.
Kết nối bị lỗi trong khi gửi yêu cầu.
Ứng dụng không thể chuẩn bị hoặc xử lý yêu cầu.
Kích hoạt thất bại do lỗi không xác định.
Telegram thiếu cấu hình nhà cung cấp thông báo của ứng dụng này.
Telegram trả về lỗi khi xử lý yêu cầu.
Telegram đã từ chối mã định danh thông báo của thiết bị.
Telegram không thể xác thực phiên của tài khoản này.
Telegram tạm thời giới hạn các yêu cầu này.
Apple không thể đăng ký thiết bị để nhận thông báo.
Không có mã lỗi cho lần kiểm tra này.
Mã: {code}.
Đặt lại
Liquid Glass gốc
Dùng các điều khiển kính gốc của Apple trên iOS 26 trở lên. Tuân theo Giảm độ trong suốt và Giảm chuyển động. Mặc định tắt.
Hãy kết nối để đi tới tin nhắn.
Mở trong trình phát của hệ thống
Đang hiển thị bản xem trước. Thử lại để tải chất lượng đã chọn.
Loại nội dung
Chất lượng ảnh
Đặt lại cài đặt giao diện
Đặt lại cài đặt tùy chỉnh
Đặt lại tất cả cài đặt
Mọi cài đặt của ứng dụng này sẽ được đặt lại trên thiết bị này. Tài khoản, phiên, tin nhắn và khóa bảo mật của bạn sẽ được giữ lại. Cài đặt lưu trên Telegram sẽ không thay đổi.
Cài đặt của mục này sẽ được đặt lại trên thiết bị này. Tài khoản, phiên, tin nhắn và khóa bảo mật của bạn sẽ được giữ lại. Cài đặt lưu trên Telegram sẽ không thay đổi.
Màu điều khiển
Trang trí tiêu đề và menu
Tiêu đề danh sách chat
Thao tác ở tiêu đề
Bố cục giao diện
Kiểu điều khiển
Trong ngoặc vuông
Không có ngoặc
Biểu tượng
Điều hướng
Menu
Thẻ ở dưới
Điều hướng chính
Căn chỉnh tiêu đề
Trái
Đường phân cách chat
Nét đứt
Nét liền
Không có
Màu tiêu đề
Màu phụ
Màu bảng
Màu đường phân cách
Màu bộ đếm
Chiều cao chat tối thiểu (px)
Cỡ ảnh trong danh sách (px)
Thụt lề đường phân cách (px)
Độ đậm tiêu đề
Chiều rộng bong bóng tối đa (%)
Hiện trạng thái kết nối trực tuyến
Tên người gửi trong chat riêng
Viền bong bóng
Đặt lại bố cục
Số 0 giữ cỡ thông thường. Các tùy chọn này chỉ thay đổi giao diện trên thiết bị này.
Chia sẻ với Apple TV
Mở chủ đề
Bật chủ đề
Tìm chủ đề
Chủ đề mới
Thảo luận liên kết
Tắt chủ đề
Chọn một chủ đề
Xóa chủ đề
Xóa chủ đề này và mọi tin nhắn trong đó?
Bạn không thể viết trong chủ đề này.
Tên chủ đề
Sắp xếp nhóm theo chủ đề
Sắp xếp nhóm này theo chủ đề. Nhóm cơ bản sẽ được nâng cấp thành siêu nhóm.
Chủ đề này đã đóng.
Tất cả chủ đề
Hiện lại tất cả tin nhắn cùng nhau
Mở lại chủ đề
Đóng chủ đề
Hiện Chung
Ẩn Chung
Menu chat
Tệp âm thanh
Đánh dấu đã đọc hoặc chưa đọc
Lưu trữ hoặc bỏ lưu trữ
Ghim hoặc bỏ ghim
Không có thao tác
Tìm trong cài đặt
SF Compact (nếu đã cài)
Chính sách quyền riêng tư
Xóa tài khoản Telegram của tôi
Tiếp tục trên Telegram để xác nhận xóa vĩnh viễn
Báo cáo tin nhắn
Đã gửi báo cáo tới Telegram.
Bình luận
Tìm kiếm gần đây
Xóa tìm kiếm gần đây
Chat thường dùng
Đặt lại tên ứng dụng
Đã sửa lúc
Xem trước ảnh
Vuốt chat sang trái
Vuốt chat sang phải
Tên chat cho Siri
Siri có thể dùng tên của các chat bạn chọn trong tài khoản này.
Bỏ chọn tất cả
Tên hiển thị của ứng dụng
Màu bong bóng nhận
Màu bong bóng gửi
Đến
Đi
Album
Dùng nền chat của Telegram khi có
Không có thông báo gần đây.
Xóa
Đã xóa lịch sử.
Người xem
Màu / chuyển sắc
Khôi phục mặc định
Cũng trên Telegram
Chuyển động
Làm mờ
Xoay
Cường độ
Áp dụng cho
Lưu vào Tệp
Lưu vào thư viện ảnh
Tiếp tục
Xóa tệp
Xóa tệp đã tải xuống? Không thể hoàn tác.
Đã lưu vào thư viện ảnh.
Đi tới bản tải xuống
Quản lý trong Tải xuống
Mở Ảnh
Mở trong thư viện
Mở ứng dụng Tệp
Mở bản sao đã lưu
Bản sao đã lưu không còn khả dụng.
Đi tới tin nhắn
Tải xuống lại
""",
    'he': """
תמונה בתוך תמונה
תמונה בתוך תמונה אינה זמינה.
הצמדות מקומיות ללא הגבלה (במכשיר זה בלבד)
הזזת ההצמדה למעלה
הזזת ההצמדה למטה
מונוכרום
גודל ההודעות (px)
גודל הכותרת העליונה (px)
גודל השמות (px)
גודל התצוגה המקדימה (px)
גודל המטא־נתונים (px)
מרווח שורות בהודעות (%)
מרווח בין הודעות (px)
ריפוד אופקי של הודעות (px)
ריפוד אנכי של הודעות (px)
גובה מינימלי של כפתורים (px)
שורות בתצוגה מקדימה
יישור הבועות
לפי השולח
כולן בהתחלה
כולן בסוף
תמונות ברשימת הצ׳אטים
שעות ברשימת הצ׳אטים
מונים ברשימת הצ׳אטים
טקסט של הודעות נכנסות
טקסט של הודעות יוצאות
מטא־נתונים של הודעות נכנסות
מטא־נתונים של הודעות יוצאות
טקסט וקריאות
ניווט ופקדים
רשימת צ׳אטים
הודעות ובועות
צבעי הממשק וההודעות
תצוגה מקדימה של המראה
שיחה לדוגמה
תצוגה מקדימה זו מאפשרת לבדוק את הגודל ואת השורות לפני החזרה לצ׳אטים.
כך תיראה הודעה נכנסת עם ההגדרות שלך.
וכך תיראה התשובה שלך.
דוגמה
אפס יורש את הגודל הכללי. גדלים נפרדים אינם משנים את הגופן שנבחר.
את רקע הבועות משנים בצבעים של מראה.
Telegram הגבילה זמנית את ההורדות. יש להמתין לפני ניסיון נוסף.
שימוש ביותר חלונות דו־שיח של המערכת
מבטל…
פרטיות ההתראות ממתינה לאישור. האפליקציה תנסה שוב; הדבר אינו מבטל רישומים ש־Telegram כבר אישרה.
בתור
ההורדה הושלמה
ההורדה נכשלה
ההורדה בוטלה
פותח…
מכין לשיתוף…
התקדמות ההורדה
ניסיון חוזר מההתחלה
אין הורדות.
הקובץ מוגן או שהחשבון אינו זמין עוד.
ההורדה נעצרה כי לא התקבלה תגובה. אפשר לנסות שוב.
ההורדה נעצרה. יש לבדוק את החיבור ולנסות שוב.
אין מספיק מקום לשמירת הקובץ.
הקובץ אינו זמין עוד.
לא ניתן היה להשלים את ההורדה. אפשר לנסות שוב.
לא ניתן היה לפתוח את הקובץ. אפשר לשמור או לשתף אותו.
אפשר לסגור את החלונית. ההורדות יימשכו כל עוד האפליקציה פעילה.
לא ניתן היה לבדוק את ההורדה. יש לנסות שוב.
לא ניתן היה להתחיל את ההורדה. יש לבדוק את החיבור ולנסות שוב.
לא ניתן היה להשלים פעולה זו. יש לנסות שוב.
בדיקת התראות
המערכת העניקה הרשאה להתראות.
הרשאת המערכת: לא נבדקה.
בדיקה זו קוראת את מצב הרישום. היא אינה שולחת התראת ניסיון.
ההתראות כבויות באפליקציה זו.
ההרשאה נדחתה. יש להפעיל התראות בהגדרות המערכת.
עדיין לא ניתנה הרשאה להתראות.
Telegram אישרה את הרישום של {count} חשבונות.
הפעלת ההתראות לא הושלמה. האפליקציה תנסה שוב באופן אוטומטי.
יש לחבר חשבון כדי לבדוק את רישום ההתראות.
המערכת לא הצליחה להפעיל התראות.
ממתין להשלמת רישום ההתראות.
סביבת Apple: פיתוח.
סביבת Apple: הפצה.
אם התראות אינן מופיעות, יש לבדוק את הרשאת ההתראות ואת מצבי הריכוז בהגדרות המערכת.
לא ניתן היה לבדוק את המצב. יש לנסות שוב.
לא ניתן היה להשלים את הפעלת ההתראות.
חשבונות רשומים ב־Telegram: {registered}. חשבונות מחוברים: {connected}.
שלב: הרשאת ההתראות של המערכת.
שלב: רישום המכשיר מול Apple.
שלב: רישום המכשיר במערכת.
שלב: פרטיות ההתראות ב־Telegram.
שלב: רישום ב־Telegram.
שלב: הפעלת ההתראות.
המערכת לא אישרה התראות.
עדיין יש לבקש הרשאה להתראות.
לא ניתן היה לבדוק את הרשאת ההתראות של המערכת.
Telegram לא אישרה את הגדרות הפרטיות של ההתראות.
Telegram לא אישרה את רישום המכשיר הזה.
הבקשה לא קיבלה תגובה בזמן.
החיבור נכשל במהלך הבקשה.
האפליקציה לא הצליחה להכין או לעבד את הבקשה.
ההפעלה נכשלה בגלל שגיאה לא מזוהה.
ב־Telegram חסרה הגדרת ספק ההתראות של אפליקציה זו.
Telegram החזירה שגיאה בעיבוד הבקשה.
Telegram דחתה את מזהה ההתראות של המכשיר.
Telegram לא הצליחה לאמת את ההפעלה של חשבון זה.
Telegram הגבילה זמנית בקשות אלה.
Apple לא הצליחה לרשום את המכשיר לקבלת התראות.
אין קוד שגיאה זמין לבדיקה זו.
קוד: {code}.
איפוס
Liquid Glass מקורי
שימוש בפקדי הזכוכית המקוריים של Apple ב־iOS 26 ואילך. מכבד את הפחתת השקיפות והפחתת התנועה. כבוי כברירת מחדל.
יש להתחבר כדי לעבור להודעה.
פתיחה בנגן המערכת
מוצגת תצוגה מקדימה. יש לנסות שוב כדי לטעון את האיכות שנבחרה.
סוג התוכן
איכות התמונות
איפוס הגדרות המראה
איפוס הגדרות ההתאמה האישית
איפוס כל ההגדרות
כל ההגדרות של אפליקציה זו יאופסו במכשיר זה. החשבונות, ההפעלות, ההודעות ונעילת האבטחה יישמרו. הגדרות השמורות ב־Telegram לא ישתנו.
ההגדרות של מקטע זה יאופסו במכשיר זה. החשבונות, ההפעלות, ההודעות ונעילת האבטחה יישמרו. הגדרות השמורות ב־Telegram לא ישתנו.
צבע הפקדים
עיטור כותרות ותפריטים
כותרת רשימת הצ׳אטים
פעולת הכותרת העליונה
פריסת הממשק
סגנון הפקדים
בסוגריים מרובעים
ללא סוגריים
סמלים
ניווט
תפריט
לשוניות תחתונות
ניווט ראשי
יישור הכותרת העליונה
שמאל
מפרידי צ׳אטים
מקווקווים
רציפים
ללא
צבע הכותרות
צבע משני
צבע החלוניות
צבע המפרידים
צבע המונים
גובה מינימלי של צ׳אטים (px)
גודל התמונות ברשימה (px)
הזחת המפרידים (px)
עובי הכותרות
רוחב מרבי של בועות (%)
הצגת מצב החיבור המקוון
שמות שולחים בצ׳אטים פרטיים
גבולות הבועות
איפוס הפריסה
אפס שומר על הגודל הרגיל. אפשרויות אלה משנות את המראה במכשיר זה בלבד.
שיתוף ל־Apple TV
פתיחת נושא
הפעלת נושאים
חיפוש נושאים
נושא חדש
דיון מקושר
השבתת נושאים
בחירת נושא
מחיקת נושא
למחוק את הנושא הזה ואת כל ההודעות שבו?
אין באפשרותך לכתוב בנושא זה.
שם הנושא
ארגון הקבוצה לפי נושאים
ארגון קבוצה זו לפי נושאים. קבוצה בסיסית תשודרג לקבוצת־על.
נושא זה סגור.
כל הנושאים
הצגת כל ההודעות יחד שוב
פתיחת הנושא מחדש
סגירת הנושא
הצגת „כללי”
הסתרת „כללי”
תפריט הצ׳אט
קובץ שמע
סימון כנקרא או כלא נקרא
העברה לארכיון או הוצאה ממנו
הצמדה או ביטול הצמדה
ללא פעולה
חיפוש בהגדרות
SF Compact (אם מותקן)
מדיניות פרטיות
מחיקת חשבון Telegram שלי
המשך ב־Telegram לאישור מחיקה לצמיתות
דיווח על הודעה
הדיווח נשלח ל־Telegram.
תגובה
חיפושים אחרונים
ניקוי החיפושים האחרונים
צ׳אטים תכופים
איפוס שם האפליקציה
נערך ב־
תצוגה מקדימה של תמונות
החלקת צ׳אט שמאלה
החלקת צ׳אט ימינה
שמות צ׳אטים עבור Siri
Siri תוכל להשתמש בשמות הצ׳אטים שבחרת בחשבון זה.
ביטול כל הבחירות
שם התצוגה של האפליקציה
צבע הבועות הנכנסות
צבע הבועות היוצאות
נכנסת
יוצאת
אלבום
שימוש ברקעי הצ׳אט של Telegram כשהם זמינים
אין התראות אחרונות.
ניקוי
ההיסטוריה נוקתה.
קהל
צבע / מעבר צבע
שחזור ברירת המחדל
גם ב־Telegram
תנועה
טשטוש
סיבוב
עוצמה
החלה על
שמירה ב״קבצים״
שמירה בגלריה
המשך
מחיקת הקובץ
למחוק את הקובץ שהורד? לא ניתן לבטל פעולה זו.
נשמר בגלריה.
מעבר להורדה
ניהול בהורדות
פתיחת תמונות
פתיחה בגלריה
פתיחת אפליקציית קבצים
פתיחת העותק השמור
העותק השמור כבר אינו זמין.
מעבר להודעה
הורדה מחדש
""",
}
ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = tuple(row.replace('aquesta', 'esta').replace('aquest', 'este').replace('teves', 'teues')
                            .replace('teva', 'teua').replace('Comparteix', 'Compartix') for row in ROWS['ca'])
ROWS['es-419'] = ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language


def values(language):
    return dict(zip(KEYS, ROWS[language], strict=True))


def install(catalogues):
    """Add the entries to the catalogues, layering a map over the ones that are read-only."""
    from collections import ChainMap
    for language in ROWS:
        existing = catalogues.get(language)
        if isinstance(existing, dict):
            for key, value in values(language).items():
                existing.setdefault(key, value)
        elif existing is None:
            catalogues[language] = values(language)
        else:
            catalogues[language] = ChainMap(existing, values(language))
