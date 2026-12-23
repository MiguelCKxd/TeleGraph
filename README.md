# TeleGraph 5.4.1

TeleGraph es un cliente independiente de Telegram para ordenadores, teléfonos, tabletas y relojes. En Apple TV puedes leer las conversaciones y publicaciones que elijas compartir desde el iPhone. En iPhone, iPad y Android puedes elegir entre los diseños Web, Clásico y Moderno.

Noticias reúne publicaciones para las cuentas con acceso al servicio de Telegram. Al abrir una publicación puedes volver al mensaje de origen. Las historias ofrecen las reacciones y acciones que Telegram permite en cada una. El escritorio incorpora comunidades con temas y un gestor de descargas por cuenta. Las conversaciones se pueden exportar a HTML o JSON. En Apple TV se puede pedir la exportación en el iPhone y responder dentro de TeleGraph a avisos de chats autorizados.

Puedes traducir un chat completo o solo los mensajes que envías o recibes. La traducción automática requiere Telegram Premium. También puedes organizar las acciones de los menús, personalizar los gestos y ajustar los colores y la forma de las burbujas en los diseños compatibles.

Esta entrega mejora la carga de las conversaciones, el desplazamiento y la recuperación tras cortes de conexión. Usa la compilación 8 en iOS, iPadOS y Apple Watch, la 3 en Android, Wear OS y escritorio, y la 2 en Apple TV.

## Instalación e inicio de sesión

Los paquetes y versiones publicados se consultan en las [descargas del proyecto](https://github.com/MiguelCKxd/TeleGraph/releases). La disponibilidad en TestFlight depende del estado del canal de Apple. La recepción interna y la revisión externa son pasos diferentes. Las instrucciones siguientes describen la instalación de los paquetes de cada plataforma.

Abre la aplicación, introduce tu número con prefijo internacional y escribe el código que te envíe Telegram. Si tienes activada la verificación en dos pasos, introduce también tu contraseña. Cada dispositivo mantiene su propia sesión.

| Plataforma | Paquete e instalación |
| --- | --- |
| Windows x64 | Ejecuta el instalador Setup o extrae el ZIP portátil completo y abre `TeleGraph.exe`. El paquete actual carece de firma Authenticode. |
| Mac con Apple Silicon | Extrae el ZIP `darwin-arm64` y copia `TeleGraph.app` a Aplicaciones. El paquete actual lleva firma ad hoc. |
| Linux | Para Debian y Ubuntu, instala el DEB de tu arquitectura con `sudo apt install ./TeleGraph-5.4.1-linux-amd64.deb` o `sudo apt install ./TeleGraph-5.4.1-linux-arm64.deb`. El paquete `telegraph` sustituye al antiguo `tg-ascii` y conserva tus datos. También hay un ZIP portátil para cada arquitectura. |
| Android | Instala el APK de teléfono o tableta de la versión publicada. Las actualizaciones requieren conservar la firma y el identificador de la aplicación. |
| Wear OS | Instala el APK de reloj correspondiente. La edición Legacy permite actualizar una instalación anterior con el identificador `org.tgas.wear`, conservando su firma. |
| iPhone, iPad y Apple Watch | El proyecto incluye la aplicación de reloj. Usa TestFlight cuando la compilación esté habilitada en ese canal. La IPA de distribución permite conservar y verificar el paquete. No sustituye la instalación gestionada por Apple. Para una compilación propia necesitas firma y perfiles válidos. La configuración de firma y de APNs afecta a notificaciones y extensiones. |
| Apple Vision Pro | Usa la edición compatible de iPad. |
| Apple TV | La edición de tvOS requiere un iPhone con TeleGraph. Abre «Conectar con el iPhone» en el televisor y selecciona en el iPhone los chats que quieres compartir. La compilación de tvOS se firma para Apple TV. |

Si tienes TeleGraph de escritorio 3.5.1 o anterior, actualiza con el instalador, el DEB o el ZIP. El actualizador interno de esas versiones no reconoce los archivos con el nombre nuevo. En el Mac, borra el `TG-ASCII.app` antiguo después de copiar `TeleGraph.app`.

## Compilar el proyecto

Android, Wear OS y Wear OS Legacy comparten [esta revisión](https://github.com/MiguelCKxd/TeleGraph/tree/919cf594713aa215eacb1f859015f524fd5af947).

Las cuatro carpetas proceden exclusivamente de las revisiones públicas indicadas en [SOURCE-REVISIONS.json](SOURCE-REVISIONS.json). Las guías de cada plataforma explican herramientas, dependencias y configuración de compilación.

| Plataforma | Fuente y guía |
| --- | --- |
| Windows y macOS | [Escritorio](desktop/README.md) |
| Linux | [Edición Linux](linux/README.md) |
| Android y Wear OS | [Teléfono y reloj](android-wear/README.md) |
| iOS, iPadOS y watchOS | [Edición de Apple](apple/README.md) |
| tvOS | [Proyecto para Apple TV](apple/tv/) y [guía de Apple](apple/README.md#apple-tv) |

Si creas una distribución propia, registra tu aplicación en Telegram e incorpora su identidad al compilar. Guarda las credenciales, las claves de firma y la configuración del proveedor push fuera del repositorio. El estado de verificación de esta versión se resume en este README. Las guías de cada carpeta conservan también notas del momento en que se prepararon sus fuentes. Puedes compilar desde las carpetas del snapshot o desde las ramas indicadas en SOURCE-REVISIONS cuando estén disponibles en el remoto. [Registro de aplicaciones en Telegram](https://core.telegram.org/api/obtaining_api_id)

## Licencias

Consulta la [licencia del proyecto móvil](android-wear/LICENSE) y los [avisos de componentes de escritorio](desktop/third-party/). Las licencias y los avisos de las cuatro ediciones se conservan en sus carpetas.

## Privacidad y soporte

Puedes consultar cómo se tratan los datos, administrar las sesiones y solicitar la eliminación de la cuenta. [Privacidad de TeleGraph](PRIVACIDAD.md) · [Soporte del proyecto](https://github.com/MiguelCKxd/TeleGraph/issues)
