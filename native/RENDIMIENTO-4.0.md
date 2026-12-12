# Rendimiento de la interfaz nativa (fase 4c)

Medido el 11 de diciembre de 2026 sobre `desarrollo-4.0`, con la vista previa de la interfaz nativa (`tools/native_preview.py`). La vista previa es la interfaz real de SwiftUI y Compose contra un núcleo sintético; no incluye el núcleo de Python, la red ni la cuenta.

**Dispositivos:** el emulador `TeleGraph-40-Preview` (Android, 1080 × 2400, 60 Hz) y el simulador `TeleGraph-40-Bienvenida` (iPhone, 60 Hz), los dos en este Mac.

## Cómo medir

```bash
./tools/android_preview.sh installRelease
python3 tools/native_perf.py android startup --serial emulator-5554
python3 tools/native_perf.py android scroll --serial emulator-5554
python3 tools/native_perf.py android memory --serial emulator-5554
python3 tools/native_perf.py android typing --serial emulator-5554 --keys 60
python3 tools/native_perf.py ios startup --device <UDID>
python3 tools/native_perf.py ios frames --device <UDID> --seconds 20
python3 tools/native_perf.py ios memory --device <UDID>
```

- **Android:** se mide la variante *release* de la vista previa. Es la misma que compila TeleGraph para móvil: sin depuración y sin R8. Va firmada con la clave de depuración, solo para el emulador.
  - **Arranque:** `am start -W`, más el aviso de dibujo completo que `TGNativeRoot` da cuando los chats están en pantalla (`reportFullyDrawn`).
  - **Desplazamiento:** `dumpsys gfxinfo` con `framestats`.
  - **Memoria:** `dumpsys meminfo`.
- **iOS:** con `TG_PREVIEW_PERF=1`, la vista previa escribe marcas:
  - el inicio de su código;
  - el primer fotograma;
  - el primer fotograma con los chats;
  - cada segundo, cómo siguió el hilo principal a la pantalla, con un `CADisplayLink` a 120 Hz preferidos.

  La memoria es la huella (`footprint`) del proceso.
- **Desplazamiento en iOS:** hay que desplazar a mano mientras mide. En Android, la herramienta lanza los gestos sola.

## Arranque

Las cifras son medianas de cinco arranques en frío.

| | Clásico | Moderno |
|---|---|---|
| Android: primer fotograma | 167–200 ms | 226 ms |
| Android: chats en pantalla | 585–640 ms | 633 ms |
| iOS: cargador del sistema hasta el código de la app | 1055 ms | 1061 ms |
| iOS: del código al primer fotograma | 106 ms | 104 ms |
| iOS: del código a los chats | 336 ms | 367 ms |

- **Retardo de la vista previa:** las peticiones `chats` y `folders` esperan 150 ms a propósito, para imitar al núcleo real. Esos 150 ms están dentro de «chats en pantalla».
- **Emulador de Android:** de primer fotograma a chats, unos 135 ms son de compilar sombreadores en el hilo de dibujo. El emulador no los guarda entre arranques; un teléfono los guarda tras el primero. El hilo principal no es el cuello de botella: la traza (`atrace`) lo muestra esperando al hilo de dibujo (`postAndWait`).
  - Compilar la app entera por adelantado (`cmd package compile -m speed`) no acorta el arranque. Un perfil de arranque propio no ganaría aquí.
- **Variante de depuración:** su primer fotograma tarda 555 ms. Por eso se mide *release*.
- **Simulador de iOS:** el segundo largo antes del código de la app es el cargador del simulador (`dyld_sim`), según el perfilador. En un iPhone es mucho más corto.

## Desplazamiento

Los dos dispositivos van a 60 Hz, así que el margen para 120 Hz se calcula con el tiempo de cada fotograma.

**Android:** doce gestos rápidos, de unos 500 fotogramas por medida.

| | Hilo de la interfaz p50 / p90 / p99 | Fotogramas de más de 8,3 ms (120 Hz) | Fotogramas de más de 16,7 ms |
|---|---|---|---|
| Clásico, lista | 1,0 / 2,0 / 4,3 ms | 0,4 % | 0 % |
| Clásico, chat | 1,0 / 2,1 / 4,8 ms | 0 % | 0 % |
| Moderno, lista | 0,9 / 2,3 / 5,5 ms | 0,4 % | 0 % |
| Moderno, chat | 0,9–1,1 / 2,0–4,1 / 4,2–12,6 ms | 0,2–7 % | 0 % |

- **Hilo de dibujo, hasta pasar el fotograma a la GPU:** la mediana es de unos 7,5 ms. En el emulador, cada llamada de OpenGL se traduce a la GPU del Mac, varias veces más lenta que en un teléfono, así que esta cifra no vale para un dispositivo.
- **Fotogramas lentos:** el 3–6 % que marca `gfxinfo` como lentos se debe a esa GPU emulada. El hilo de la interfaz no tarda nunca más de 16,7 ms.
- **Chat de Moderno:** los picos de 10–12 ms aparecen al entrar filas nuevas, sobre todo al cargar mensajes antiguos. En un teléfono de 120 Hz conviene volver a medir el chat de Moderno. Si los picos siguen, el primer paso es dar a cada tipo de fila su `contentType` en la `LazyColumn`, para que Compose reutilice las filas del mismo tipo.

**iOS:** desplazando a mano durante 15–30 s.

| | Fotogramas | Perdidos | Fotograma más largo |
|---|---|---|---|
| Clásico, lista | 899 en 15 s | 1 | 33 ms |
| Clásico, chat | 1788 en 30 s | 12, todos al abrir el chat | 147 ms al abrirlo |
| Moderno, lista | 960 en 16 s | 0 | 16 ms |
| Moderno, chat | 60 por segundo | 0 desplazando | 159 ms al abrirlo |

**Abrir un chat en iOS es el único tirón visible.**

| | Clásico | Moderno |
|---|---|---|
| Primera vez | 118–147 ms | 159 ms |
| Las siguientes | 39–85 ms | 76–96 ms |

- **Qué hace en ese tiempo:** el perfilador lo atribuye a SwiftUI, al construir la conversación. La lista de mensajes es una `LazyVStack` que empieza abajo (`defaultScrollAnchor(.bottom)` y `scrollTo("bottom")`), así que SwiftUI mide las filas hasta el final.
- **Qué falta:** medirlo en un iPhone antes de cambiar nada. Si se confirma, la salida es una lista que empiece por el mensaje más nuevo sin medir las anteriores. Es un cambio delicado para la accesibilidad, porque cambia el orden de lectura de VoiceOver.

## Escribir (4.0.1)

Con la 4.0.0, cada tecla en la barra de escribir publicaba el texto entero como estado. Con ello se redibujaba la conversación completa, no solo el campo.

**Cambio de la 4.0.1:**
- El texto vive en un búfer propio (`typedText` en iOS, `typed` en Android).
- La pantalla solo se entera cuando cambia algo que dibuja: el campo pasa de vacío a escrito o al revés, cambian los formatos o cambian los emojis.
- El borrador se guarda a los 800 ms sin teclear.

**Medida en Android:** `android typing`, 60 teclas en un chat abierto, tres tandas. Es el tiempo mediano del hilo de la interfaz por fotograma (p50):

| | 4.0.0 | 4.0.1 |
|---|---|---|
| Clásico | 4,4 / 3,4 / 3,4 ms | 2,7 / 2,2 / 2,1 ms |
| Moderno | 4,0 / 3,4 / 3,2 ms | 3,2 / 3,2 / 2,3 ms |

**iOS:** el simulador no tiene una medida equivalente por tecla. El cambio es el mismo, y no hay prueba en un iPhone.

## Memoria

| | Android, PSS total | iOS, huella |
|---|---|---|
| Clásico, lista recién abierta | 72 MB (heap Java 15, nativo 14) | 32–34 MB |
| Clásico, tras abrir chats | 75–80 MB | 41 MB con 4 chats |
| Moderno, lista recién abierta | 67 MB | 39 MB |
| Moderno, tras abrir chats | 84 MB | 51 MB |

**Fugas:** no hay.
- **Android:** 240 aperturas y cierres de seis chats. La memoria sube en la primera tanda (código y cachés de las pantallas de chat) y luego se queda plana en 94–97 MB, con la app compilada entera por adelantado; el heap de Java está entre 10 y 12 MB.
- **iOS:** la huella baja de 41 a 38 MB tras 16 aperturas más y se queda ahí.

## Límites

- **Simulador y emulador:** van en un Mac. La CPU de Apple se parece a la de un iPhone reciente; la del emulador va virtualizada y su GPU, traducida. Ninguno pasa de 60 Hz, así que no se han visto 120 Hz de verdad, solo el margen de cada fotograma.
- **Solo la interfaz:** no se mide el núcleo de Python. En la app real, el arranque incluye arrancar Python, que es lo que más tarda, y el núcleo atiende las peticiones con su propio ritmo.
- **Hilo principal de iOS:** el `CADisplayLink` solo ve el hilo principal; los tirones del servidor de render (`backboardd`) no salen.
- **Siguiente paso:** repetir estas medidas en un iPhone con ProMotion y en un Android de 120 Hz, con los mismos comandos, en cuanto haya dispositivos de prueba autorizados.
