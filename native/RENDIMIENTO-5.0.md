# TeleGraph 5.0 · Mediciones de rendimiento

14 de diciembre de 2026. La comparación de Python y Android parte de la versión móvil `8798a51` y del núcleo `f07578a`. La revisión nueva del núcleo es `b90a146`. Las pruebas usaron directorios temporales, cuentas ficticias y respuestas controladas. Cada apartado indica qué parte del recorrido mide. Las cifras de distintos ensayos no se suman para estimar la apertura de la app.

## Noticias en el móvil y el reloj

Con dos lectores de la misma sección, la app repetía las peticiones y podía esperar a que acabasen dos lecturas de ajustes en serie. Ahora comparte las peticiones pendientes de cada sesión. La primera respuesta de ajustes espera hasta 250 ms y la actualización llega por el canal de eventos si Telegram tarda más. El editor de ajustes sí espera los datos completos. La precarga de «Añadidos» y «Para ti» se hace en paralelo, sin pedir anuncios ni impedir que una sección funcione si la otra falla.

| Operación | Antes | Después |
|---|---:|---:|
| Primera respuesta a dos lecturas de ajustes | 1.602,59 ms, 2 peticiones | 251,27 ms, 1 petición |
| Primera página para dos lectores | 903,75 ms | 473,83 ms |
| Peticiones de página y de anuncios | 2 y 2 | 1 y 1 |
| Copia guardada de 20 publicaciones | 0,190 ms | 0,246 ms |
| Precarga de las dos secciones | 245,19 ms | 124,24 ms |
| Primera página con el lector del reloj | 901,65 ms | 472,48 ms |

Medianas de cinco ejecuciones por versión con `tools/benchmark_news.py`. El cliente de prueba devuelve 2.000 canales y 20 publicaciones, con 800 ms de espera para ajustes, 120 ms para el contenido y 900 ms para anuncios. Son tiempos de respuesta de la API local. La primera respuesta de ajustes puede ser provisional y la caché sigue por debajo de un milisegundo. El contenido espera hasta 350 ms adicionales por los anuncios de primera página, tanto en el móvil como en el lector del reloj. Los anuncios que responden a tiempo conservan su posición y sus eventos.

Al actualizar manualmente se conserva el contenido visible. Si una página solo contiene mensajes ocultos o incompatibles, se avanza hasta dos veces más con cursores distintos, dentro del mismo plazo. «Para ti» conserva su primera página guardada al paginar. La copia de App Store se valida con las restricciones vigentes. Se descartan resultados atrasados de otra cuenta, sesión, edición de la página o configuración de filtrado. El cambio de cuenta y el paso a segundo plano cancelan las tareas de precarga y la consulta de preferencias.

En la JVM 21 se añadieron 20 publicaciones distintas a una página de 500 con `TGNewsPage.adding`, 200 iteraciones de calentamiento y 500 mediciones. La mediana pasó de 93,04 a 8,96 µs. La media de bytes asignados por llamada, medida con `ThreadMXBean`, pasó de 582.508 a 32.776. Se mantiene una sola copia de la lista y del conjunto de publicaciones vistas por página.

En la vista previa Swift de `8798a51`, el simulador de iPhone mostró una publicación guardada y después 20 del cliente de prueba en los dos diseños. Se usó el lector real de Python para ajustes, copia y página. En el emulador Android se revisaron las dos pestañas de ambos diseños y el cambio rápido de pestaña. Las pruebas web cubren la actualización con la respuesta retenida, el reintento sin conexión y los cambios de cuenta, con anchuras de 390, 820 y 412 puntos lógicos.

## Primera lista, reanudación y trabajo en segundo plano

| Operación del núcleo | Antes | Después |
|---|---:|---:|
| Copia con 2.000 chats y 12.000 mensajes | 7.471.317 B | 757.316 B |
| CPU para escribirla, una ejecución | 304,30 ms | 49,42 ms |
| Lectura y preparación de la copia | 194,05 ms | 24,50 ms |
| Preparación de la primera lista con red simulada | 951,87 ms | 35,64 ms |
| Inspección inicial de 4.000 archivos de medios | 7,28 ms | 3,03 ms |
| CPU en 20 inicializaciones MIME después de la primera | 11,954 ms | 0,006 ms |
| Actualizaciones solicitadas tras 20 avisos con la ventana oculta | 20 | 0 |
| Actualizaciones totales al volver | 20 | 1 |
| Desconexiones y sondas con comprobación reciente | 1 y 1 | 0 y 0 |
| Recuperaciones de actualizaciones pendientes al volver | 1 | 1 |

`tools/benchmark_mobile_start.py` mide las medianas de cinco lecturas, recorridos y primeras listas con CPython 3.12 en el Mac. Para la primera lista cuenta desde la lectura del archivo hasta obtener 2.000 filas en memoria al recibir el primer estado que permite mostrarlas. La conexión y el perfil tienen esperas simuladas de 500 y 250 ms. Se excluyen el lanzamiento del proceso, SwiftUI y Compose. La carga simultánea del Mac afecta a las cifras. En una pasada anterior la lectura de la misma muestra dio 123,13 y 17,63 ms. Al repetir solo la versión nueva con otras compilaciones activas, la lectura dio 23,67 ms y el recorrido de archivos subió a 12,13 ms. El coste del recorrido varía con la carga del equipo.

El ahorro de espacio depende del número de campos con valores predeterminados. En otra muestra con objetos TL, binarios, fechas, Unicode y carpetas, la copia pasó de 7.951.682 a 1.870.591 B. Dos procesos con lectores antiguo y nuevo intercambiaron las copias en ambos sentidos y comprobaron todos los campos en seis lecturas. El ensayo incluyó dos cuentas con un mismo identificador de chat, exclusión de secretos y mensajes efímeros y purga durante una escritura pendiente. Los tamaños de la tabla corresponden al JSON principal. El móvil vincula la copia y sus vistas previas al identificador de usuario en un archivo auxiliar con permisos 0600.

El permiso `cached_chats` solo se emite en `loading` con sesión guardada, identidad coincidente, copia habilitada y app desbloqueada. No adelanta la autenticación. La elección de chat se consume al llegar a `ready`. La apertura de un chat y el marcado como leído quedan bloqueados durante la espera. Si Telegram pide iniciar sesión, un marcador vacío impide confiar en la clave de transporte en un reintento o después de reiniciar. Se probaron un rechazo tardío tras cambiar de cuenta, otro usuario en la misma ranura, interrupción del registro, cuenta duplicada, bloqueo y denegación del permiso.

Con Swift `9a8bbfd` en un simulador de iPhone 17 Pro con iOS 27.2 se comprobaron Clásico y Moderno. La lista de 12 chats apareció tanto con permiso inicial como al recibirlo por evento, desapareció al revocarlo o bloquear y volvió al revalidar. Se probaron las funciones reales de estado y lectura del núcleo con una sesión ficticia. Esta prueba visual no mide la red ni la carga del disco.

Al volver, una conexión viva reutiliza la última comprobación durante cinco segundos. Después se comprueba antes de cerrar el transporte. La prueba de una conexión rota verifica una sola reconexión y una sola recuperación de actualizaciones. La de clave rechazada impide despertar la bandeja de salida. Los avisos de cambio de lista se agrupan hasta recuperar la visibilidad y el desbloqueo de la misma cuenta. Las llamadas, las notificaciones y las descargas en curso siguen sus propios ciclos.

Para repetir las dos mediciones de Python, usar el intérprete de Briefcase, los paquetes de `tools/run_tests.sh` y una carpeta HOME temporal. La comparación de referencia usa el mismo guion y cambia las rutas de fuentes por las extraídas con `git archive`.

```sh
PYTHONPATH="build/test-packages:src:$CORE" "$PYTHON" tools/benchmark_news.py
PYTHONPATH="build/test-packages:src:$CORE" "$PYTHON" tools/benchmark_mobile_start.py
```

## Descargas y lectura de vídeo

Comparación local del 14/12/2026 con las bases móvil `8798a51` y núcleo `f07578a`. Se usó el mismo `tools/benchmark_downloads.py` en ambas revisiones, HOME temporal, el Telethon fijado por el proyecto y respuestas simuladas de 10 ms. Se ejecutó el iterador real sin conectar con Telegram. Los tiempos sin fallos son medianas de siete repeticiones tras un calentamiento. Cada fallo se inyectó una vez.

| Caso | Base | Con los cambios |
|---|---:|---:|
| Documento de 8 MiB en 4 franjas de 512 KiB, incluida la comprobación de permisos antes y después | 103,38 ms | 69,60 ms |
| Peticiones de bloques para ese documento | 20 | 16 |
| Apertura en frío del índice, 24 lectores simultáneos y 2.000 archivos | 258,05 ms y 24 recorridos | 1,36 ms y 1 recorrido |
| Corte en el bloque 9, contando desde cero | Falló sin entregar archivo | Íntegro en 343,04 ms, incluida la espera de 250 ms |
| Primer bloque de vídeo solicitado con respuesta truncada | Falló tras 1 petición | Íntegro tras 2 peticiones |

Para repetirlo, desde el árbol móvil y con los paquetes de prueba instalados, usar `PYTHONPATH="build/test-packages:src:$CORE" "$PYTHON" tools/benchmark_downloads.py`. En la comparación de base se apuntaron las dos rutas de código a copias extraídas con `git archive`. La cifra de red mide el efecto de evitar cuatro peticiones fuera del archivo y solapar las comprobaciones independientes bajo una latencia controlada. La velocidad efectiva por red móvil y la suspensión real de iOS o Android quedan por medir en dispositivo.

El núcleo espera a las escrituras en curso y corta el parcial en el primer bloque pendiente. En la prueba con una franja interrumpida, el parcial antiguo medía 4.194.308 bytes aunque faltaba el bloque que empezaba en 1.572.864. Ahora solo conserva el prefijo continuo y la reanudación coincide byte por byte con el original. Una referencia caducada se renueva una vez y se comprueba la identidad del archivo. Tras dos reintentos de transporte, una descarga interrumpida en segundo plano admite una espera adicional de hasta 60 s que termina al reconectar la misma cuenta. Las esperas liberan la plaza del gestor. Se respetan la pausa manual, los límites de Telegram, el bloqueo y la caducidad. La reanudación por bloques corresponde a documentos aptos para descarga paralela durante la sesión. Al bloquear, retirar la cuenta o cerrar la app se descarta la descarga pendiente.

La escritura por franjas usa un nombre temporal distinto del parcial reanudable. Una prueba independiente interrumpió un proceso sin ejecutar la limpieza mientras faltaba el primer bloque de un archivo de 2 MiB. Al reutilizar la misma ruta desde otro proceso, el núcleo anterior aceptó el archivo incompleto sin lecturas. El nuevo pidió los cuatro bloques y entregó los bytes correctos. La app móvil además genera una ruta por trabajo y limpia el directorio al arrancar. La doble cancelación con un escritor bloqueado también esperó a terminar la escritura antes de cerrar el descriptor.

Pasaron 132 pruebas móviles específicas de descargas, historial, vídeo, cachés, galería, ciclo de vida y límites de cuenta, y 72 del núcleo de transferencias, red, caché y límites de Telegram.

## Arranque, memoria y recursos de idiomas

Durante la preparación de iOS, Android y Wear OS, `tools/pack_languages.py` aplica una vez las reglas de traducción y guarda solo las diferencias respecto al núcleo. Comparte las claves entre idiomas y la app conserva en memoria hasta tres tablas móviles. Las vistas previas sin índice siguen leyendo los catálogos editables. `tools/prune_core.py` excluye de la copia móvil otros 16 módulos de escritorio, entre ellos los lanzadores de Windows y las integraciones de escritorio de notificaciones y bandeja del sistema.

| Medida aislada | 4.3 | Cambio de la 5.0 | Reducción |
|---|---:|---:|---:|
| Importaciones de idiomas e instalación, CPU | 123,239 ms | 32,324 ms | 73,8 % |
| Desde el inicio de la medición hasta traducir 1.339 claves al español, CPU | 132,621 ms | 34,207 ms | 74,2 % |
| Repetición del mismo lote, CPU | 9,168 ms | 1,117 ms | 87,8 % |
| Lecturas de catálogos JSON bajo demanda al instalar | 119 | 0 | 100 % |
| Memoria Python retenida después del primer lote | 11.669.981 B | 6.289.975 B | 46,1 % |
| Pico de memoria Python hasta el primer lote | 13.880.970 B | 6.893.972 B | 50,3 % |
| Carpetas Python preparadas, sin bytecode | 16.141.079 B | 9.871.847 B | 38,8 % |
| Mismas carpetas en ZIP con DEFLATE | 4.867.829 B | 4.105.021 B | 15,7 % |

Se compararon copias locales de `tg_ascii_mobile` en `8798a51` y `tg_ascii` en `f07578a`, cambiando solo la carga de textos, su empaquetado y la selección de módulos. Sobre cada copia, `python tools/benchmark_languages.py <carpeta-con-ambos-paquetes>` ejecuta nueve procesos nuevos para la mediana de CPU y tres más con `tracemalloc`. Se usó CPython 3.12.16 en el Mac, HOME temporal, sin cachés de bytecode, cuentas ni red. Se sumó el tamaño de las dos carpetas y el de sus dos ZIP por separado. Estas medidas aíslan el trabajo de Python. El tiempo hasta el primer chat, la memoria total de la app y el tamaño firmado requieren medir la integración final.

Se compararon las 176.252 entradas de los catálogos y los metadatos de los 80 idiomas en copias con las rutas de Briefcase de iOS, Android y Wear OS. La comparación coincidió en las tres. Se comprobó el límite de caché, la recuperación ante un idioma dañado, la validación de recursos en contenedores APK/AAB de prueba y la ausencia de importaciones móviles de los 16 módulos excluidos. Pasaron 45 pruebas dirigidas y se repitieron 19 de ellas contra la copia empaquetada. No se generaron binarios de distribución en esta comprobación.

## Android y Wear OS

### Android Compose

AVD ARM64 aislado, Android 16, 1080 × 2400 a 60 Hz, GPU del Mac. Vista previa `assembleRelease`, núcleo sintético en español sin cuenta real. Comparación de `8798a51` con la primera tanda de cambios de Compose en 5.0. La fila de autorización retrasada se midió después de incorporar el permiso de caché al contrato del núcleo. Arranques en frío con `am start -S -W`, 6 s entre muestras, `reportFullyDrawn` para la primera lista y `gfxinfo framestats` para el trabajo del hilo de interfaz. Vuelta al primer plano tras 2 s en Inicio, con el mismo proceso y puerto. Esta prueba no incluye el arranque de Python embebido ni una conexión a Telegram.

| Medida, antes → después | Clásico | Moderno |
| --- | ---: | ---: |
| Primer fotograma, mediana de 5 (ms) | 116 → 90 | 96 → 82 |
| Lista con sesión ya lista, mediana de 5 (ms) | 549 → 346 | 438 → 342 |
| Lista, esperando unos 3 s a la autorización, 1 caso (ms) | 3503 → 219 | 3491 → 242 |
| Regreso al chat, 1 caso en caliente (ms) | 27 → 25 | 45 → 29 |
| PSS al inicio (MiB) | 61,6 → 61,1 | 62,5 → 62,2 |
| PSS tras abrir y cerrar un chat 10 veces (MiB) | 112,1 → 108,5 | 112,0 → 109,7 |
| Transiciones, fotogramas medidos | 689 → 710 | 911 → 902 |
| Transiciones, hilo de interfaz p50 / p90 / p99 (ms) | 2,1 / 4,3 / 14,6 → 1,6 / 4,6 / 13,1 | 1,6 / 3,2 / 12,6 → 1,7 / 4,1 / 13,1 |
| Transiciones, hilo de interfaz por encima de 16,7 ms | 0,6 % → 0,3 % | 0,3 % → 0,7 % |
| Desplazamiento en chat, 12 gestos, hilo de interfaz p99 (ms) | 4,4 → 5,4 | 5,4 → 5,2 |
| Desplazamiento, fotogramas tardíos en Android | 5 / 735 → 9 / 730 | 4 / 739 → 9 / 728 |

El arranque pide la lista y los catálogos en paralelo. Con autorización pendiente solo se muestra la copia local si el núcleo la permite expresamente para esa cuenta y está desbloqueada. La prueba retrasada compara la espera por la primera lista en la versión anterior con la lista local de solo lectura en la nueva. En ambos diseños se seleccionó un chat durante la espera, se registraron cero llamadas a abrir durante `loading`, una al llegar `ready` y se comprobó que la conversación seguía en pantalla al volver. Las capturas muestran la selección, el chat, el regreso y la lista. El bloqueo, el cambio de cuenta, el error o la retirada del permiso borran la selección.

Cada pantalla conserva su propio progreso de retroceso y se desplaza en la capa gráfica. Se cancelan las recuperaciones anteriores al comenzar otro gesto. Los dos diseños comparten los avatares, antes hasta 160 imágenes por diseño sin límite en bytes. Las cachés de avatares, fondos de interfaz y logotipos quedan acotadas a 12, 16 y 2 MiB respectivamente. Se recortan al ocultarse la interfaz y se vacían bajo presión de memoria. El indicador de carga se detiene al perder el foco y las animaciones de pegatinas esperan el foco sin sondearlo cada 250 ms.

En el desplazamiento no hubo fotogramas por encima de 16,7 ms de hilo de interfaz en ninguna de las cuatro series. Los percentiles de las transiciones y los fotogramas tardíos del sistema son mixtos. Una pasada en un emulador a 60 Hz no demuestra una mejora general de fluidez, del consumo de batería ni del rendimiento a 120 Hz. Falta validar en dispositivo físico.

En una repetición con el permiso de caché ya incorporado y pruebas JVM simultáneas, las medianas de arranque hasta la lista con sesión lista fueron 472 y 483 ms. Las transiciones dieron p99 de 31,0 y 27,7 ms y el desplazamiento p99 de 7,9 y 23,1 ms, respectivamente. El PSS tras 10 aperturas fue de 102,5 y 108,7 MiB. Se deja esta segunda tanda separada por la carga concurrente del equipo.

### Reconexión al núcleo y entrega de eventos en Android

Con el cliente Kotlin real en JVM, `tests/test_native_client_40.py` simula un flujo de 180 mensajes y un bloqueo final, con el consumidor ocupado los primeros 150 ms y un corte del servidor local. En tres repeticiones por versión, la cola llena descartaba 115 mensajes y el bloqueo en las tres. Ahora el productor espera espacio en la cola y entrega los 180 mensajes y el bloqueo en las tres. Entre las conexiones al servidor de prueba transcurrieron 1023, 1030 y 1024 ms antes, y 174, 175 y 168 ms después. Las medianas fueron **1024 → 174 ms**, incluida la pausa del consumidor. Tras perder una conexión estable se intenta recuperar inmediatamente. Si continúan los cortes, se mantiene un segundo entre los intentos.

### Tamaño de los iconos de Android

Con AAPT2 36 se compiló y enlazó el catálogo completo por separado en ambos formatos. Se mantiene una sola geometría de texto por modelo y se evita copiar los dos PNG del icono predeterminado que ningún alias usa. Los 618 alias se resuelven. Comparación de mapas de bits en el emulador con `Bitmap.sameAs` para 309 iconos en dos formas y a 48, 126 y 192 px, **1854 de 1854 idénticos**.

| Recursos de iconos | Antes (bytes) | Después (bytes) | Ahorro (bytes) |
| --- | ---: | ---: | ---: |
| APK de recursos | 1 329 155 | 1 114 233 | 214 922 |
| Recursos proto para AAB | 1 222 659 | 1 027 314 | 195 345 |

La vista previa de Compose, que no incorpora el catálogo del lanzador, ocupa 14 453 492 bytes en las dos versiones. No se midió el tamaño final descargado desde Google Play.

### Wear OS

Prueba sintética reproducible con la cola de eventos de la aplicación y dobles de Toga en macOS, en `tests/test_android_light_50.py`. Se cuentan operaciones de la interfaz. Quedan fuera los fotogramas, la memoria residente y el tiempo de CPU de un reloj.

| Trabajo del chat | Antes | Después |
| --- | ---: | ---: |
| 120 mensajes en una ráfaga, reconstrucciones | 120 | 6 |
| Filas construidas en esa ráfaga | 7260 | 420 |
| 20 historiales idénticos de 120 mensajes, reconstrucciones | 20 | 0 |
| Solicitudes de imágenes para 120 filas de 3 autores | 120 | 3 |
| Imágenes de iniciales para esas filas | 120 | 3 |

Se conservan los 120 mensajes y se agrupan como máximo 20 eventos por turno. El chat oculto recibe los datos sin reconstruir la página. Al volver se redibuja una vez si sigue abierto el mismo chat y no hay bloqueo. La corrección diferida de posición respeta el gesto del usuario y se cancela al cambiar de pantalla. Falta la medición sobre un reloj con Wear OS.
