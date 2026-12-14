# Android 5.0 · Menús y fluidez

14 de diciembre de 2026. La base móvil es `972278a`. La revisión `e6f950c` incluye la hoja de pestañas de Clásico y la limpieza de los menús inactivos. La revisión de código `f5030a9` cambia únicamente la precarga de carpetas en Clásico. El APK de vista previa pasó de 14.453.492 a 14.420.724 bytes. Esta compilación solo sirve para el emulador.

## Medición

Se usó el mismo AVD ARM64 de Android 16 a 60 Hz, con aceleración gráfica del Mac, pantalla de 1080 × 2400 y datos ficticios en español. Se compiló `native/android/Preview` con `assembleRelease` y se utilizó el núcleo de prueba de `tools/native_preview.py`. Se reinició la muestra con 12 chats, dos carpetas y seis pestañas para comparar los recorridos. No se usaron cuentas reales.

Antes de cada interacción se ejecutó `adb shell dumpsys gfxinfo org.tgas.nativepreview reset` y después `adb shell dumpsys gfxinfo org.tgas.nativepreview framestats`. Se agruparon los fotogramas con `Flags = 0` y se midió el tiempo de interfaz desde `Vsync` hasta `SyncQueued`. Se indica el percentil 99 en milisegundos (índice entero de 0,99 × n, contando desde cero) y cuántos fotogramas superaron 16,67 ms sobre el total medido. La última columna usa el recuento independiente de fotogramas tardíos de Android, que incluye el trabajo de renderizado y puede tener otro denominador.

## Cambios entregados

La tabla compara `972278a` con el APK final `f5030a9`. Se abrieron los menús de Chats y Ajustes manteniendo la pulsación 680 ms y se cerraron con Atrás. Se hicieron dos recorridos de ida y vuelta entre Chats y Ajustes, dos desplazamientos de ida y vuelta en la lista y otros dos dentro del chat, de 1.112 px en 140 ms. También se abrió y cerró dos veces la conversación.

En Clásico, la hoja y el desplegable anterior producen cantidades distintas de fotogramas. En Moderno, la comparación de los interiores de los desplegables de Chats y Ajustes dio cero píxeles distintos en 326.106 y 392.408 píxeles, respectivamente.

| Diseño | Recorrido | p99 de interfaz (ms) | Más de 16,67 ms | Tardíos de Android |
|---|---|---:|---:|---:|
| Clásico | Menús de pestaña | 23,64 → 7,44 | 1/31 → 0/50 | 19/41 → 13/90 |
| Clásico | Cambiar de pestaña | 69,98 → 29,76 | 5/88 → 2/88 | 8/88 → 6/88 |
| Clásico | Desplazar lista | 5,89 → 4,85 | 0/180 → 0/188 | 6/180 → 4/188 |
| Clásico | Abrir y cerrar chat | 24,62 → 16,13 | 2/134 → 1/136 | 13/133 → 13/135 |
| Clásico | Desplazar chat | 2,96 → 5,17 | 0/219 → 0/217 | 4/218 → 5/216 |
| Moderno | Menús de pestaña | 6,96 → 14,18 | 0/24 → 0/24 | 8/34 → 8/34 |
| Moderno | Cambiar de pestaña | 47,99 → 41,60 | 3/88 → 4/88 | 6/88 → 8/88 |
| Moderno | Desplazar lista | 4,95 → 6,11 | 0/155 → 0/157 | 8/155 → 8/157 |
| Moderno | Abrir y cerrar chat | 15,96 → 13,07 | 1/152 → 0/156 | 9/151 → 9/155 |
| Moderno | Desplazar chat | 9,15 → 4,70 | 1/219 → 0/221 | 4/218 → 3/220 |

## Regreso de Ajustes a Chats

**El cambio se aplica solo a Clásico.** En el primer fotograma se componen las filas de la carpeta visible. Se conserva una página precargada a cada lado y solo se aplaza la composición de las filas fuera de pantalla hasta el fotograma siguiente. Si ya hay desplazamiento, las filas se componen de inmediato.

Se repitió la secuencia Ajustes, Chats, Personal y Todos los chats. Tras una vuelta de calentamiento se conservaron seis, con un segundo de observación al volver a Chats. El pico es la mediana de los máximos de cada vuelta.

### Comprobación final en Clásico

Se compara la referencia con los menús ya cambiados (`e6f950c`) con el APK final (`f5030a9`). Los cuatro fotogramas de interfaz lentos al volver a Chats fueron los primeros de sus respectivas vueltas. La mediana de la suma de tiempos de los cuatro primeros fotogramas pasó de 38,63 a 34,33 ms. En Personal hubo un fotograma de 16,72 ms.

| Destino por toque | Pico (ms) | p99 (ms) | Más de 16,67 ms | Tardíos de Android |
|---|---:|---:|---:|---:|
| Ajustes | 10,55 → 9,42 | 17,16 → 11,93 | 2/132 → 0/132 | 7/132 → 6/132 |
| Chats | 25,25 → 19,17 | 28,47 → 22,86 | 6/132 → 4/132 | 12/132 → 11/132 |
| Personal | 10,51 → 12,47 | 12,58 → 13,93 | 0/108 → 1/108 | 12/108 → 12/108 |
| Todos los chats | 8,41 → 7,18 | 10,82 → 10,13 | 0/114 → 0/114 | 12/114 → 12/114 |

### Ensayo previo en ambos diseños

Antes de limitar la precarga nueva a Clásico se comparó `e6f950c` con una variante que la aplicaba también en Moderno. Se empezó por la referencia en Clásico y por el ensayo en Moderno.

| Diseño | Destino por toque | Pico (ms) | p99 (ms) | Más de 16,67 ms | Tardíos de Android |
|---|---|---:|---:|---:|---:|
| Clásico | Ajustes | 10,55 → 10,14 | 17,16 → 12,33 | 2/132 → 1/132 | 7/132 → 7/132 |
| Clásico | Chats | 25,25 → 17,46 | 28,47 → 19,24 | 6/132 → 3/132 | 12/132 → 10/132 |
| Clásico | Personal | 10,51 → 9,77 | 12,58 → 13,04 | 0/108 → 1/108 | 12/108 → 13/108 |
| Clásico | Todos los chats | 8,41 → 10,23 | 10,82 → 11,24 | 0/114 → 0/114 | 12/114 → 12/114 |
| Moderno | Ajustes | 11,19 → 12,96 | 13,11 → 13,94 | 0/132 → 1/131 | 0/145 → 0/148 |
| Moderno | Chats | 25,58 → 21,10 | 26,80 → 22,90 | 6/132 → 6/132 | 11/132 → 12/132 |
| Moderno | Personal | 11,66 → 10,41 | 12,21 → 11,69 | 0/136 → 0/132 | 7/219 → 7/219 |
| Moderno | Todos los chats | 6,51 → 6,59 | 6,91 → 7,20 | 0/137 → 0/134 | 1/235 → 2/233 |

En Clásico, la mediana de la suma de los cuatro primeros fotogramas al volver a Chats pasó de 38,63 a 31,00 ms. En la selección de Personal por toque hubo un fotograma lento más.

Para comprobar el deslizamiento real se amplió la pantalla a 1080 × 3560, se invirtió el orden de los APK y se repitieron cuatro vueltas tras una de calentamiento. Se arrastró desde x = 831 hasta x = 154 a la altura de y = 2910 durante 235 ms y a la inversa. Se empezó bajo la última fila para que el gesto llegase al paginador. Para las series de carpetas se desactivaron las acciones laterales de fila en la cuenta ficticia.

| Clásico en pantalla alta | Pico (ms) | Más de 16,67 ms | Tardíos de Android |
|---|---:|---:|---:|
| Volver a Chats | 27,54 → 22,12 | 5/88 → 4/88 | 6/88 → 8/88 |
| Deslizar a Personal | 9,78 → 9,46 | 0/160 → 0/160 | 4/160 → 4/160 |
| Deslizar a Todos | 6,15 → 6,67 | 0/161 → 0/161 | 4/161 → 4/161 |

En este ensayo, en ambas alturas bajaron los picos del hilo de interfaz en Clásico. Los fotogramas tardíos de Android en ese regreso suman 18/220 antes y después en el conjunto de estas dos series. Los recorridos son breves, la carga del Mac varía y la prueba en emulador no demuestra una mejora general de fotogramas en teléfonos físicos.

**Moderno conserva el paginador anterior.** El ensayo dejó una caída de interfaz por vuelta y la suma de los primeros cuatro fotogramas pasó de 39,44 a 41,66 ms. Con compilaciones simultáneas de Swift en el Mac, los fotogramas lentos de interfaz en pantalla alta pasaron de 4/88 a 8/88. En la repetición con carga desigual se pasó de 4/88 a 6/88. Las diferencias de carga impiden atribuir estas variaciones solo al código.

## Otros ensayos descartados

- Sin precarga, en Clásico aumentaron de 1 a 4 sobre 6 las vueltas a Todos los chats con un pico de más de 16,67 ms.
- Cambiar el número de páginas precargadas tras el primer fotograma añadió un pico en el tercero. Los fotogramas lentos de interfaz al volver a Chats pasaron de 6/132 a 11/132 en Clásico y de 6/132 a 7/132 en Moderno.
- Reutilizar nodos de la lista mantuvo un fotograma lento por vuelta en los dos diseños. Reducir los cálculos por fila tampoco redujo las seis vueltas con caída. Esta última tanda coincidió con compilaciones en el Mac.

# Revisión de fluidez de la interfaz 5.0.0

14 de diciembre de 2026. Base móvil `485701e`. Las cifras anteriores corresponden a otra revisión. Esta comparación usa los mismos datos, dispositivo y recorridos antes y después de los cambios en `fase-50-fluidez-android`. No hubo cuentas reales ni envíos a Telegram.

## Qué se corrigió en el teléfono

- **Barra y carpetas, `8e95d4b`.** El fondo desenfocado incrementaba un estado de Compose que él mismo leía mientras dibujaba. Al cambiarlo volvía a pedir otro dibujo, incluso debajo de un chat opaco. Solo los elementos que presentan el desenfoque observan ahora el contador. El encabezado flotante se mide antes de la lista, de modo que la primera colocación ya reserva su altura.
- En Moderno el color de selección se lee al dibujar, y la posición bajo el dedo al colocar el indicador. En Clásico el marco de carpeta sigue el desplazamiento desde la fase de medida. Se conservan las formas, los colores y los tiempos de las animaciones. En una pasada instrumentada con dos cambios de pestaña y dos de carpeta, las ejecuciones del cuerpo de la barra de Moderno bajaron de 51 a 11 y las de la fila de carpetas de Clásico de 38 a 6. Estos recuentos se obtuvieron en APK separados de las mediciones de tiempos.
- Las páginas conservan las filas filtradas mientras no cambien sus datos. La selección obtiene la lista completa al ejecutar «Seleccionar todo». Deja de buscarse la posición de una fila arrastrada cuando no se está arrastrando nada. Moderno prepara las carpetas vecinas después del primer dibujo, como ya hacía Clásico. El ensayo sin precarga desplazó el coste hacia la navegación entre carpetas y se descartó.
- **Vídeo, `e1a89ea`.** La apertura de la fuente local desde el dibujo costó 6,97 y 8,43 ms en una pasada instrumentada, y liberar el reproductor 13,11 y 11,84 ms. Un hilo dedicado por sesión conserva el orden de las operaciones del reproductor. La vista solo acepta resultados de la sesión actual. La miniatura sigue visible hasta que el reproductor anuncia el primer cuadro de vídeo con dimensiones conocidas. La textura se libera al terminar tanto la vista como el decodificador.
- Se comprobó la pausa comparando dos capturas iguales de la zona de vídeo. Tras buscar otra posición, reanudar y volver desde Inicio se observaron cuadros distintos. Cinco idas y vueltas rápidas entre foto y vídeo seguidas de un último cierre dejaron cero hilos del visor. Una versión intermedia liberaba la superficie demasiado pronto y Android notificaba el abandono de la cola de imágenes. En la repetición final no aparecieron esos errores.

## Cómo se midió

AVD Pixel 6, Android 16 API 36 ARM64, 1080 × 2400 a 420 ppp, 60 Hz y aceleración gráfica del Mac. `native/android/Preview` se compiló con `assembleRelease` contra el servidor de vista previa y datos sintéticos en español, con dos carpetas, seis pestañas, una foto y un vídeo local H.264 de 720 × 1280 a 30 fps. La aplicación de prueba ejecuta la interfaz Compose. El arranque del paquete de tienda con el núcleo Python y la red real queda fuera del ensayo.

Por versión se hizo un calentamiento excluido y tres rondas por diseño, alternando Clásico y Moderno. Cada ronda comenzó con un proceso nuevo de la aplicación y un servidor nuevo, conservando el almacenamiento del AVD. Se comprobó el estado `COLD` del arranque y el estado `HOT` con el mismo proceso al volver de Inicio. Se guardaron 24 capturas por ronda para verificar las 23 acciones, incluidas dos separadas por 360 ms durante el vídeo.

Antes de cada paso se reinició `dumpsys gfxinfo org.tgas.nativepreview`. Al terminar se consultó `framestats`. En cierres de ventanas se hizo otra lectura a los 71 ms y se añadieron solo muestras ausentes en la lectura final según `IntendedVsync`. Se usaron filas con `Flags = 0`, salvo en la reanudación, que también incluye el primer dibujo con `Flags = 1`. En Moderno ese primer dibujo puede ser el único. Se excluyeron tiempos inválidos o todavía pendientes.

En las tablas, cada flecha separa antes y después. Se agruparon las tres rondas. Los tiempos se expresan en milisegundos. La primera cifra es la mediana y la segunda el percentil 99 en el índice entero de 0,99 × n desde cero, limitado al último valor. En muestras pequeñas el p99 coincide con el máximo. Las fracciones indican cuántos fotogramas superaron el límite sobre el total válido.

- **Interfaz** mide `SyncQueued − Vsync`, incluida la espera antes de la animación.
- **Completo** mide `FrameCompleted − IntendedVsync`. Incluye esperas, sincronización y renderizado. En este AVD, incluso durante desplazamientos de bajo coste, muchos fotogramas completos quedan cerca de 17 ms. El umbral fijo de las tablas es estrictamente mayor de 16,67 ms, antes de redondear.
- **Tardíos Android** usa `Janky frames / Total frames rendered` de la última consulta de cada paso. Es el contador del sistema y su denominador puede diferir. El total agrupa pasos con duraciones distintas y no representa una tasa de refresco sostenida.

## Clásico en el teléfono

| Recorrido | Interfaz p50 / p99 | Interfaz >16,67 | Completo p50 / p99 | Completo >16,67 | Tardíos Android |
|---|---:|---:|---:|---:|---:|
| Arranque en frío | 6,04 / 95,17 → 3,38 / 47,79 | 14/61 → 11/71 | 35,82 / 121,45 → 33,76 / 69,52 | 61/61 → 71/71 | 24/64 → 16/74 |
| Vuelta desde Inicio | 5,18 / 10,73 → 4,95 / 7,38 | 0/6 → 0/6 | 17,09 / 17,30 → 17,33 / 18,64 | 6/6 → 6/6 | 6/6 → 6/6 |
| Mantener Chats | 2,34 / 14,20 → 2,33 / 14,81 | 0/72 → 0/72 | 17,52 / 37,06 → 17,29 / 20,00 | 71/72 → 71/72 | 13/75 → 11/75 |
| Cerrar menú de pestaña | 1,87 / 3,74 → 1,21 / 4,36 | 0/19 → 0/20 | 17,31 / 19,37 → 17,08 / 19,40 | 16/16 → 17/17 | 6/60 → 6/60 |
| Chats → Ajustes | 2,97 / 30,39 → 1,62 / 13,76 | 3/66 → 0/66 | 21,75 / 51,11 → 17,14 / 19,91 | 66/66 → 66/66 | 7/66 → 3/66 |
| Ajustes → Chats | 1,73 / 34,77 → 1,37 / 33,96 | 5/66 → 3/66 | 19,56 / 50,22 → 19,23 / 47,86 | 66/66 → 66/66 | 5/66 → 6/66 |
| Carpeta Personal | 2,51 / 16,37 → 1,21 / 17,93 | 0/54 → 1/54 | 17,31 / 34,36 → 17,09 / 37,19 | 54/54 → 53/54 | 7/54 → 6/54 |
| Todos los chats | 2,38 / 13,96 → 1,57 / 12,64 | 0/57 → 0/57 | 17,15 / 20,01 → 17,30 / 20,53 | 57/57 → 57/57 | 6/57 → 6/57 |
| Lista · subir el dedo | 1,25 / 4,74 → 1,19 / 5,03 | 0/120 → 0/120 | 17,16 / 20,01 → 17,51 / 33,67 | 118/120 → 120/120 | 3/120 → 4/120 |
| Lista · bajar el dedo | 1,64 / 4,35 → 1,38 / 5,25 | 0/171 → 0/170 | 17,09 / 19,14 → 17,14 / 19,86 | 166/168 → 166/167 | 3/168 → 3/167 |
| Abrir conversación | 3,09 / 29,28 → 2,71 / 26,32 | 4/80 → 4/80 | 18,14 / 77,34 → 18,04 / 74,44 | 79/80 → 80/80 | 25/80 → 23/80 |
| Mostrar teclado | 4,75 / 12,43 → 4,56 / 7,72 | 0/75 → 0/75 | 17,07 / 19,38 → 17,13 / 20,30 | 72/75 → 75/75 | 9/75 → 9/75 |
| Ocultar teclado | 4,45 / 21,55 → 3,99 / 10,22 | 3/61 → 0/60 | 17,28 / 34,95 → 17,22 / 19,17 | 61/61 → 60/60 | 5/61 → 3/60 |
| Abrir Adjuntar | 2,80 / 7,15 → 1,71 / 5,38 | 0/72 → 0/72 | 19,24 / 36,12 → 19,45 / 37,03 | 70/72 → 72/72 | 13/75 → 15/75 |
| Cerrar Adjuntar | 1,59 / 8,98 → 1,15 / 10,68 | 0/28 → 0/27 | 17,20 / 17,80 → 17,15 / 19,37 | 25/25 → 24/24 | 9/66 → 9/66 |
| Menú del mensaje | 1,86 / 17,72 → 1,42 / 16,17 | 1/64 → 0/64 | 17,28 / 33,89 → 17,27 / 34,27 | 63/64 → 64/64 | 17/64 → 18/64 |
| Cerrar menú de mensaje | 1,81 / 4,13 → 1,05 / 4,46 | 0/42 → 0/42 | 17,28 / 19,14 → 17,10 / 17,67 | 42/42 → 42/42 | 3/42 → 3/42 |
| Abrir foto | 1,90 / 5,74 → 1,48 / 4,17 | 0/71 → 0/70 | 17,20 / 19,62 → 17,28 / 20,56 | 68/71 → 70/70 | 12/74 → 14/75 |
| Pasar al vídeo | 2,24 / 26,96 → 1,52 / 11,49 | 4/134 → 0/133 | 19,32 / 50,40 → 18,14 / 33,76 | 130/133 → 128/133 | 21/133 → 16/133 |
| Cerrar visor | 1,36 / 28,24 → 1,78 / 12,39 | 3/25 → 0/23 | 17,20 / 51,14 → 17,12 / 18,30 | 21/22 → 20/20 | 11/43 → 13/40 |
| Historial · subir el dedo | 1,82 / 4,77 → 1,39 / 3,41 | 0/174 → 0/173 | 17,11 / 19,03 → 17,12 / 19,31 | 161/172 → 168/170 | 4/171 → 4/170 |
| Historial · bajar el dedo | 1,76 / 4,51 → 1,38 / 4,79 | 0/171 → 0/175 | 17,15 / 19,15 → 17,10 / 20,34 | 159/168 → 172/172 | 4/171 → 3/175 |
| Volver a la lista | 1,92 / 11,30 → 1,53 / 12,19 | 0/103 → 0/103 | 17,09 / 20,77 → 17,12 / 20,13 | 99/100 → 99/100 | 1/103 → 0/103 |
| **Todos los pasos** | 2,04 / 27,96 → 1,57 / 17,38 | 37/1792 → 19/1799 | 17,26 / 54,52 → 17,20 / 50,16 | 1731/1771 → 1767/1778 | 214/1894 → 197/1903 |

## Moderno en el teléfono

| Recorrido | Interfaz p50 / p99 | Interfaz >16,67 | Completo p50 / p99 | Completo >16,67 | Tardíos Android |
|---|---:|---:|---:|---:|---:|
| Arranque en frío | 8,50 / 141,75 → 5,33 / 57,08 | 15/51 → 17/67 | 37,09 / 150,79 → 35,87 / 69,53 | 49/50 → 66/66 | 27/53 → 25/69 |
| Vuelta desde Inicio | 10,14 / 15,66 → 7,64 / 7,92 | 0/3 → 0/3 | 17,27 / 34,29 → 17,34 / 17,89 | 3/3 → 3/3 | 3/3 → 3/3 |
| Mantener Chats | 3,01 / 15,75 → 2,37 / 13,93 | 0/33 → 0/33 | 19,72 / 35,02 → 17,45 / 34,02 | 30/33 → 32/33 | 7/36 → 6/36 |
| Cerrar menú de pestaña | 1,52 / 9,45 → 1,23 / 5,78 | 0/15 → 0/13 | 17,01 / 18,35 → 17,16 / 19,26 | 8/12 → 10/10 | 4/15 → 6/15 |
| Chats → Ajustes | 3,55 / 41,09 → 1,73 / 20,73 | 5/66 → 3/66 | 22,03 / 55,37 → 19,38 / 37,61 | 66/66 → 66/66 | 5/66 → 5/66 |
| Ajustes → Chats | 3,17 / 120,15 → 1,86 / 33,29 | 3/66 → 5/66 | 21,81 / 127,94 → 19,80 / 50,32 | 66/66 → 66/66 | 6/66 → 6/66 |
| Carpeta Personal | 4,02 / 83,41 → 2,67 / 20,27 | 3/57 → 3/62 | 17,42 / 109,62 → 17,26 / 36,31 | 56/57 → 62/62 | 4/95 → 5/98 |
| Todos los chats | 2,83 / 15,91 → 2,23 / 8,46 | 0/65 → 0/66 | 17,18 / 34,53 → 17,13 / 19,74 | 64/65 → 66/66 | 1/108 → 3/105 |
| Lista · subir el dedo | 1,34 / 5,49 → 1,02 / 4,21 | 0/120 → 0/119 | 17,28 / 22,37 → 17,15 / 20,29 | 117/120 → 119/119 | 1/132 → 0/130 |
| Lista · bajar el dedo | 1,43 / 7,72 → 1,37 / 4,23 | 0/134 → 0/135 | 17,18 / 21,78 → 17,13 / 19,90 | 131/134 → 134/135 | 9/134 → 9/135 |
| Abrir conversación | 2,74 / 29,13 → 2,03 / 26,08 | 5/116 → 3/125 | 17,61 / 99,94 → 17,34 / 50,19 | 111/114 → 122/122 | 19/113 → 18/122 |
| Mostrar teclado | 4,85 / 10,97 → 4,28 / 7,12 | 0/75 → 0/75 | 17,10 / 20,47 → 17,16 / 20,07 | 69/75 → 75/75 | 9/75 → 9/75 |
| Ocultar teclado | 4,14 / 11,29 → 3,90 / 8,73 | 0/60 → 0/60 | 17,12 / 19,15 → 17,14 / 19,52 | 58/60 → 60/60 | 3/60 → 3/60 |
| Abrir Adjuntar | 5,71 / 21,44 → 2,31 / 25,29 | 15/53 → 2/56 | 33,77 / 51,28 → 17,78 / 35,78 | 53/53 → 54/56 | 14/121 → 13/122 |
| Cerrar Adjuntar | 1,40 / 7,87 → 0,99 / 5,45 | 0/24 → 0/28 | 17,12 / 19,32 → 17,05 / 20,03 | 20/24 → 26/26 | 6/47 → 3/53 |
| Menú del mensaje | 1,85 / 21,27 → 1,76 / 17,60 | 1/58 → 1/57 | 17,59 / 33,97 → 17,28 / 33,68 | 58/58 → 57/57 | 16/58 → 17/58 |
| Cerrar menú de mensaje | 1,28 / 3,59 → 1,14 / 4,48 | 0/45 → 0/46 | 17,10 / 19,06 → 17,10 / 20,38 | 44/45 → 46/46 | 5/45 → 7/46 |
| Abrir foto | 1,63 / 5,38 → 1,23 / 5,40 | 0/69 → 0/69 | 17,16 / 20,41 → 17,17 / 20,69 | 67/69 → 69/69 | 12/72 → 12/72 |
| Pasar al vídeo | 1,65 / 24,29 → 1,50 / 10,33 | 3/135 → 0/134 | 19,01 / 34,26 → 18,15 / 33,64 | 133/135 → 130/134 | 21/135 → 18/134 |
| Cerrar visor | 1,67 / 3,78 → 1,59 / 3,21 | 0/20 → 0/21 | 17,16 / 19,64 → 17,10 / 19,24 | 17/17 → 18/18 | 9/37 → 10/37 |
| Historial · subir el dedo | 1,83 / 6,43 → 1,42 / 4,25 | 0/172 → 0/172 | 17,12 / 19,38 → 17,09 / 20,24 | 164/169 → 169/169 | 4/170 → 3/169 |
| Historial · bajar el dedo | 1,75 / 5,20 → 1,30 / 3,98 | 0/175 → 0/172 | 17,14 / 18,96 → 17,07 / 19,29 | 167/173 → 170/170 | 2/175 → 3/172 |
| Volver a la lista | 2,04 / 10,69 → 1,44 / 10,44 | 1/104 → 0/103 | 17,22 / 21,20 → 17,04 / 20,28 | 94/101 → 100/100 | 0/104 → 0/103 |
| **Todos los pasos** | 2,17 / 28,56 → 1,72 / 22,80 | 51/1716 → 34/1748 | 17,30 / 93,62 → 17,19 / 52,49 | 1645/1699 → 1720/1728 | 187/1920 → 184/1946 |

## Resultados y límites del teléfono

En los 23 pasos de los dos diseños, los fotogramas de interfaz por encima de 16,67 ms pasaron de **88/3508 a 53/3547**. Android registró **401/3814 y 381/3849** tardíos. El recuento de fotogramas completos por encima del umbral fijo subió de **3376/3470 a 3487/3506**. Las medianas de duración completa quedaron por encima de los 16,67 ms en ambos diseños. No queda acreditada una tasa constante de 60 fps.

| Moderno en reposo durante tres segundos | Lista, fotogramas antes → después | Conversación, fotogramas antes → después |
|---|---:|---:|
| Predeterminado | 0 → 0 | 0 → 0 |
| Transparente | 183 → 0 | 182 → 0 |
| Transparente y translúcido | 180 → 0 | 182 → 0 |

Se esperaron 2,1 s de estabilización sin teclado y se usó el contador global para evitar el límite de 120 registros de la traza detallada. El desenfoque siguió actualizándose al desplazar los mensajes y volver. También se compararon las capturas de las rondas para detectar vistas vacías, desajustes de tamaño y cambios de controles. Las diferencias de hora, posición de desplazamiento y fotograma de vídeo impiden exigir igualdad de todos los píxeles.

| Medianas de tres procesos, en ms | Clásico | Moderno |
|---|---:|---:|
| Inicio de la actividad en frío | 94 → 64 | 92 → 72 |
| Pantalla declarada completamente dibujada | 336 → 284 | 410 → 306 |
| Regreso desde Inicio | 27 → 31 | 32 → 32 |

- **Visor.** Al pasar al vídeo se pasó de 7/269 a 0/267 fotogramas lentos de interfaz. En el cierre de Clásico el p99 de interfaz bajó de 28,24 a 12,39 ms, aunque Android señaló 13/40 tardíos frente a 11/43. Tampoco se eliminaron los tardíos del sistema al reproducir.
- **Chats.** En el regreso desde Ajustes, el pico del hilo de interfaz en Moderno bajó de 120,15 a 33,29 ms. El trabajo repartido entre fotogramas dejó 5/66 por encima del umbral de interfaz frente a 3/66 y el contador de Android se mantuvo en 6/66. En Clásico, entrar en Personal añadió una muestra lenta de interfaz entre las tres rondas. En el arranque de Moderno hubo dos muestras lentas de interfaz más con un total de fotogramas mayor. Se conservó la precarga diferida por el descenso del pico y para evitar reconstruir la carpeta al primer gesto.
- **Navegación.** En las seis aperturas finales de conversación, el peor fotograma sigue siendo el undécimo. Consume de 25,58 a 26,32 ms de interfaz, repartidos principalmente entre animación y dibujo. No se ocultó el pico retrasando el contenido o acortando la transición. En los desplazamientos de lista e historial no hubo fotogramas lentos de interfaz en ninguna de las dos versiones. Persisten tardíos de Android. Se mantuvieron el desplazamiento del teclado y la reserva de espacio de las imágenes mediante proporción o tamaño fijo.
- **Adjuntar.** En Moderno, 14 de las 15 muestras lentas iniciales correspondían a la ventana de la actividad y una al menú. Al cruzar las dos ventanas por identificador de fotograma, en 12 de las 15 la espera de sincronización del menú se solapaba con más del 90 % del tramo de medida de la actividad. En la ronda final quedaron dos muestras lentas de la actividad. El p99 de interfaz subió de 21,44 a 25,29 ms. El desplegable conserva la implementación de Material 3.
- **Carga del Mac.** En la serie inicial hubo 21 muestras de CPU agregada de compiladores y JVM superiores al 200 %, con un máximo de 554,2 %. En la final el máximo fue 78,6 %. La carga y las muestras pequeñas limitan la atribución de los tiempos a los cambios. La desaparición del dibujo continuo en reposo y las pruebas de posición y foco son comprobaciones independientes.
- **Control adicional.** Se repitió el recorrido final con ambos diseños sin recompilar. Al pasar al vídeo, el máximo de interfaz fue 10,15 ms en Clásico y 9,38 ms en Moderno, con 0/44 fotogramas por encima del umbral en cada diseño. El pico al volver a Chats fue 28,66 y 39,87 ms respectivamente. La repetición de la base en orden inverso no llegó a iniciarse tras 90 s sin tres segundos consecutivos de carga de compiladores inferior al 20 %. Este control queda fuera de las tablas.

## Wear OS

Se midió la interfaz Toga de `485701e` y de `cc090f3` en un AVD redondo de Wear OS API 34 ARM64, 454 × 454 a 320 ppp y 60 Hz. Se utilizó el contenedor local de depuración Legacy 4.3.0 (1) con la interfaz Python de cada revisión, núcleo y textos de prueba, sin red ni cuentas. La muestra contiene 40 chats y 24 mensajes. Se usaron gestos para desplazar y las funciones de la interfaz para cambiar de pantalla. El reloj tiene un único diseño en esta prueba.

La lista aplicaba cada aviso reconstruyendo la pantalla. Ahora se procesan todos los eventos, se agrupan los cambios visibles de cada tanda y se actualizan el encabezado y los botones afectados en el contenedor existente. Se comprueban cuenta, navegación y bloqueo antes de actualizar la vista. En segundo plano el redibujado espera a la reanudación. Si cambian las identidades o el orden de los chats se conserva la reconstrucción para que los botones sigan abriendo el destino correcto. En ese caso aún puede perderse la posición.

| Evento | Trabajo en la interfaz (ms) | Reconstrucciones | Posición antes (px) | Posición después (px) |
|---|---:|---:|---:|---:|
| Un contador | 49,41 → 4,04 | 1 → 0 | 337 → 0 | 330 → 330 |
| Cambio de conexión | 50,10 → 2,26 | 1 → 0 | 108 → 0 | 443 → 443 |
| 12 avisos visibles | 1158,62 → 3,76 | 12 → 0 | 109 → 0 | 558 → 558 |
| 12 avisos en segundo plano | 1108,61 → 0,29 | 12 → 0 | 108 → 0 | 108 → 108 |

La posición de partida varía según la inercia del gesto. Cada pareja muestra dónde estaba la lista al llegar el evento y dónde terminó en esa misma ejecución. Los tiempos de trabajo miden `Events.drain`. En cinco ráfagas adicionales de doce avisos visibles se pasó de una mediana de 555,94 a 4,47 ms y de 60 a 0 reconstrucciones. Se excluyó una prueba piloto cuyo doble de voz estaba incompleto.

Los tiempos siguientes son del fotograma completo, en ms, con `Flags = 0`. Se usa la mediana y el rango de orden superior de 0,99 × n desde uno. Se hizo una pasada por versión, salvo la última fila.

| Recorrido | p50 antes → después | p99 antes → después | >16,67 ms | Tardíos Android |
|---|---:|---:|---:|---:|
| Arranque | 17,32 → 17,78 | 50,61 → 35,50 | 23/26 → 23/27 | 5/27 → 5/28 |
| Noticias y vuelta | 17,31 → 16,92 | 50,70 → 20,41 | 14/16 → 11/16 | 2/16 → 2/16 |
| Desplazar lista | 17,38 → 17,09 | 35,91 → 20,23 | 192/212 → 157/189 | 12/211 → 10/189 |
| Contador | 17,08 → 17,04 | 18,94 → 17,04 | 7/7 → 1/1 | 1/7 → 1/1 |
| Conexión | 21,61 → 16,94 | 34,08 → 16,94 | 6/7 → 1/1 | 2/7 → 1/1 |
| Doce avisos | 23,94 → 17,80 | 1071,21 → 17,80 | 7/7 → 1/1 | 2/7 → 1/1 |
| Abrir chat | 17,28 → 16,97 | 174,12 → 83,83 | 25/34 → 18/27 | 5/35 → 2/27 |
| Desplazar historial | 17,57 → 17,01 | 34,07 → 20,09 | 50/58 → 46/58 | 2/59 → 2/59 |
| Volver a la lista | 17,09 → 17,11 | 18,59 → 18,30 | 6/7 → 7/7 | 1/7 → 1/7 |
| Segundo plano | 17,34 → 17,02 | 17,69 → 17,07 | 6/7 → 5/7 | 1/7 → 1/7 |
| Regresar | 17,23 → 17,21 | 17,41 → 17,93 | 9/9 → 7/8 | 1/10 → 2/9 |
| Cinco ráfagas de doce | 19,75 → 17,47 | 554,06 → 18,48 | 33/35 → 5/5 | 9/35 → 6/6 |

Hay menos trabajo y desaparecieron los saltos medidos con la misma lista. En las ráfagas, Android clasificó como tardíos los seis fotogramas finales y en la reanudación pasó de uno a dos. Con tan pocos fotogramas no puede inferirse una mejora global de la frecuencia de dibujo. Las dos capturas de arranque coinciden. El arranque, la autorización y la apertura de contenido antes de que la cuenta esté lista se mantienen sin cambios.

## Interfaz web

En `db69a20` se llena la lista al montarla, se restablece la posición dentro de la misma cuenta, vista, carpeta y búsqueda, y se conservan los nodos que sobreviven a un borrado. La conversación mantiene la posición del primer mensaje visible que siga en ella. Se mantiene la llegada al final cuando corresponde. La hoja de carpetas cuenta los chats sin leer usando conjuntos y se actualiza una sola vez al elegir carpeta. El dibujo reutiliza formateadores de fechas. Se revisó `app.css`, que ya reserva la proporción de las imágenes con dimensiones conocidas, desactiva el anclaje automático del navegador en el chat y limita el desplazamiento de fondo. No se cambiaron estilos.

Prueba local en Chrome 159.0.8154.59 con Playwright, origen interceptado, datos sintéticos y tres pares alternados por tamaño. Los tiempos de DOM incluyen el cálculo de geometría en la lista. Son medianas de 24 muestras por tamaño. La columna ancha usa escritura de derecha a izquierda y movimiento reducido.

| Operación | 390 × 844 | 1040 × 850 |
|---|---:|---:|
| Crear 180 filas (ms) | 8,15 → 3,95 | 8,45 → 4,10 |
| Hoja de Chats con 2.200 chats y 12 carpetas (ms) | 3,10 → 1,05 | 3,00 → 1,25 |
| Quitar la primera fila (ms) | 0,60 → 0,20 | 0,70 → 0,20 |
| Mutaciones de hijos al quitar la primera fila | 359 → 1 | 359 → 1 |
| Pruebas que conservan el foco de otro botón | 0/24 → 24/24 | 0/24 → 24/24 |
| Filas al terminar el montaje inicial y al volver desde Ajustes | 0 → 180 | 0 → 180 |
| Posición recuperada al redibujar desde 850 px | 0 → 850 | 0 → 850 |
| Salto al llegar cuatro mensajes al final de un grupo (px) | 404 → 0 | 404 → 0 |
| Salto al borrar cuatro mensajes posteriores (px) | 516 → 0 | 404 → 0 |
| Salto al ampliar un mensaje posterior del grupo (px) | 420 → 0 | 168 → 0 |
| Salto al ampliar un mensaje anterior en chat individual (px) | 588 → 0 | 280 → 0 |
| Salto al actualizar el historial durante la lectura (px) | 100 → 0 | 100 → 0 |

Se recuperaron los 850 px en las 36 repeticiones. Los doce pares de capturas de lista y conversación coincidieron byte por byte. Estos tiempos describen trabajo local en el navegador. Quedan fuera WebKit, un WebView físico y la latencia real del servicio.

## Verificación y alcance

- Los tres archivos de contratos de menús pasaron sus 11 controles. Se actualizaron los ocho contratos indicados y la comprobación JVM del mismo modelo que solo se ejecuta con el compilador Kotlin disponible. Se conservaron las aserciones de iOS. La prueba JVM valida orden, divisores, estados de selección, opciones desactivadas y acciones con los modelos reales de Compose.
- El inventario se regeneró con `tools/web_inventory.py`. Se verificó que solo cambiaron 137 referencias de línea. Pasaron los cinco controles de esquema e inventario.
- Las 67 pruebas de reloj y siete comprobaciones adicionales de eventos pasaron. También pasaron los nueve guiones de navegador de lista, preferencias, cabecera, ciclo de vida, anclados, presentación, área visible, controles nativos y comunicación con el servidor de prueba.
- Dos guiones web adicionales agotaron la espera tanto en `485701e` como en la revisión final. En `mobile_navigation.cjs:211` el doble devuelve `null` en la respuesta del diálogo nativo y espera la hoja alternativa. En `gallery_jump.cjs:235` espera «Confirm» en un formulario que muestra «Compartir». Los dos recorridos se comprobaron por separado en ambas revisiones con la respuesta `{handled:false}` y el botón actual. Los guiones originales permanecen intactos.
- La batería de 1297 pruebas de móvil sobre una copia aislada de `e1a89ea`, con Playwright, Chrome y la copia local de PyTgCalls, dio 1296 correctas y un fallo, sin omisiones. La prueba JVM `test_native_store_40.AndroidStore.test_store_signs_in_against_the_server` agotó los diez segundos en `test_native_store_40.py:826`, al reabrir el chat ficticio tras guardar un borrador con emoji. El mismo caso pasó y falló en pruebas aisladas de ambas revisiones. La última repetición sin limitar los procesadores de Java volvió a fallar en esa línea. Las entradas Kotlin del ensayo son idénticas entre ambas versiones. El fallo es intermitente y no se ha determinado su causa. No se modificaron el almacén, la persistencia ni el tiempo de espera del test. La prueba usa `Dispatchers.Default` y la aplicación usa `MainScope`. No se ha reproducido la pérdida de un borrador en un dispositivo.
- Las dos compilaciones de vista previa se construyeron correctamente con `assembleRelease`. Los controles cubren los recorridos descritos con datos sintéticos. No se validaron dispositivos físicos, transmisión real de Telegram ni binarios de las tiendas. La recreación de una superficie de vídeo sin abandonar la misma vista no se forzó en el ensayo.

## Revisión de picos desde `1581119`

Se aislaron los cambios de composición en `TGChatList.kt` y `TGModernChatList.kt`. Las dos compilaciones de `native/android/Preview` se hicieron con `assembleRelease` desde la misma base, sin los cambios paralelos de conexión, pruebas ni hojas de acciones.

### Diagnóstico

Al llegar las carpetas después de los chats se desmontaba la lista de Todos para componerla otra vez dentro del paginador. En una pasada con sondas de composición y medida, en Clásico se crearon 12 filas, se repitieron 12 y se precargaron 6 de Personal. En Moderno fueron 10, 9 y 6. La candidata mantiene la primera página desde el principio. En el mismo control se crearon 12 + 6 y 10 + 6 filas. Cuando solo existe Todos, se desactivan el gesto horizontal del paginador y la precarga. No se espera la respuesta de carpetas para mostrar los chats.

También se intentó aislar el contenido de cada fila al cambiar sus gestos. Aunque se recompusieron menos elementos al abrir una conversación, en dos comparaciones de cuatro rondas los fotogramas de interfaz por encima de 16,67 ms al regresar desde Ajustes en Moderno pasaron de 4/88 a 8/88. Se descartaron ambas variantes. Se conservaron los gestos, los textos y las animaciones de las filas.

### Control sin sondas

AVD Pixel 6, API 36 ARM64, 1080 × 2400 a 420 ppp, 60 Hz y gráficos acelerados por el Mac. Cada vuelta abrió en frío un proceso de la aplicación y un servidor de previsualización nuevos con los mismos datos ficticios en español. Se midió en orden el arranque, el regreso a Chats desde Ajustes, la apertura de Ana García y la vuelta a la lista con Atrás. Se excluyó una vuelta de calentamiento por diseño y APK. Las cuatro vueltas medidas por diseño y APK alternaron Clásico y Moderno en bloques de dos, con el orden base, candidata, candidata y base.

En `gfxinfo framestats` se tomaron los fotogramas normales (`Flags = 0`). La interfaz (UI) va de `Vsync` a `SyncQueued` y el fotograma completo de `IntendedVsync` a `FrameCompleted`. Se excluyen del segundo cálculo los finales ausentes. La tabla da p50 y p99 en ms con las cuatro muestras agrupadas por acción, y los fotogramas de más de 1/60 s sobre el total. La columna de tardíos corresponde a los contadores de Android, que usan su propio plazo y pueden incluir el primer dibujo.

| Diseño y paso | UI p50 / p99 | UI > 16,67 ms | Completo p50 / p99 | Completo > 16,67 ms | Tardíos Android |
|---|---:|---:|---:|---:|---:|
| Clásico · Arranque | 7,35 / 116,52 → 4,52 / 65,06 | 22/85 → 13/95 | 41,04 / 146,96 → 36,43 / 89,16 | 84/85 → 94/94 | 33/89 → 26/98 |
| Clásico · Ajustes → Chats | 1,82 / 37,90 → 1,69 / 46,11 | 6/88 → 4/88 | 19,57 / 50,54 → 19,50 / 50,35 | 88/88 → 88/88 | 7/88 → 8/88 |
| Clásico · Abrir chat | 2,79 / 34,92 → 2,71 / 28,50 | 10/105 → 7/108 | 18,18 / 67,08 → 17,29 / 67,04 | 103/103 → 107/108 | 27/103 → 31/108 |
| Clásico · Cerrar chat | 1,83 / 12,77 → 1,83 / 10,52 | 0/131 → 0/132 | 17,17 / 20,97 → 17,09 / 18,97 | 124/127 → 127/128 | 4/127 → 4/128 |
| Moderno · Arranque | 6,81 / 115,18 → 8,67 / 114,17 | 24/82 → 18/81 | 35,70 / 137,92 → 37,85 / 146,72 | 81/82 → 81/81 | 34/86 → 30/85 |
| Moderno · Ajustes → Chats | 2,16 / 79,12 → 1,57 / 46,60 | 10/86 → 9/88 | 21,05 / 85,22 → 19,51 / 51,83 | 86/86 → 88/88 | 8/86 → 7/88 |
| Moderno · Abrir chat | 2,69 / 34,97 → 2,65 / 39,20 | 13/157 → 10/154 | 17,81 / 82,50 → 17,41 / 80,95 | 152/153 → 148/150 | 26/153 → 27/150 |
| Moderno · Cerrar chat | 1,95 / 12,73 → 1,60 / 11,71 | 1/136 → 0/134 | 17,11 / 39,42 → 17,04 / 19,60 | 129/133 → 130/130 | 2/135 → 1/133 |

La mediana de la suma de tiempos de interfaz del arranque bajó de 262,1 a 238,3 ms en Clásico y de 297,0 a 282,1 ms en Moderno. La actividad arrancó en 91,5 → 75,0 ms y 77,5 → 80,5 ms de mediana, respectivamente. Android dio la pantalla por dibujada en 343,5 → 339,5 ms y 336,5 → 380,5 ms. Moderno sigue teniendo un arranque lento y el p99 de fotograma completo subió en esa prueba. En las ocho aperturas de conversación por versión, Android marcó 53/256 → 58/258 tardíos aunque la interfaz superó el umbral en menos ocasiones. En Clásico el p99 de interfaz al volver desde Ajustes también subió, de 37,90 a 46,11 ms.

El muestreo de CPU del Mac durante los bloques medidos dio medianas agregadas de 453,1 % y 467,9 % para la base y la candidata. Las JVM y compiladores alcanzaron máximos de 11,6 % y 3,0 %. Hubo picos de carga de otros procesos. El recuento de composiciones eliminadas se verificó aparte. Con muestras pequeñas y tiempos variables, los cambios de p99 y los de pasos posteriores al arranque no permiten atribuir una mejora general de fluidez al paginador.

Con y sin carpetas, en ambos diseños, se contrastaron los textos, etiquetas y nodos interactivos del árbol de accesibilidad y 16 pares de capturas de la lista. Solo variaron las horas. Se pudo elegir Personal, regresar desde Ajustes en esa carpeta, arrastrar a Todos, marcar como leído deslizando una fila y desplazar la lista. Con una página cambió la jerarquía interna de elementos sin foco. Se verificó el indicador de actualización al tirar de la lista. No se probó la locución de TalkBack ni un teléfono físico.

### Control del regreso desde Ajustes

Se repitieron tres regresos por diseño y condición en cada APK. Se probó la respuesta habitual, una cuenta sin carpetas y un servidor que retrasaba 600 ms la respuesta de las carpetas. El servidor registró una sola respuesta por sesión, entre 569 y 1241 ms antes de tocar Ajustes. Se descartó así que otra petición de carpetas coincidiera con el regreso en estos recorridos.

| Carpetas | Mediana de los seis picos de UI (ms) | UI > 16,67 ms | Tardíos Android |
|---|---:|---:|---:|
| Respuesta habitual | 41,02 → 37,02 | 11/132 → 12/132 | 11/132 → 11/132 |
| Sin carpetas | 35,68 → 30,87 | 6/132 → 7/132 | 12/132 → 10/132 |
| Respuesta retrasada | 29,34 → 29,31 | 8/132 → 7/132 | 11/132 → 10/132 |

El control separado, con la base primero, dejó un fotograma lento más de interfaz en 396 y tres tardíos menos según Android. La muestra no permite concluir que el paginador con una sola página o el retraso expliquen el pico. El regreso sigue componiendo las filas visibles y la carpeta vecina. Se conserva la continuidad de Todos por la reducción comprobada del trabajo de arranque y se deja abierto el pico de regreso.

En la copia de prueba pasaron los 30 controles dirigidos de accesibilidad y texto grande, fichas de contacto, carpetas compartidas, pestañas y vista previa del chat, incluido el recuento en JVM.

## Borradores, reconexión y hoja de chat de Android desde `1581119`

### Borrador con emoji en la JVM

El servidor ficticio devuelve «👍Hola 😀!» (10 unidades UTF-16), incluidos los datos del emoji. La prueba ejecutaba el cierre en el hilo de `runBlocking` y los eventos en `Dispatchers.Default`. Un eco podía llegar dentro de `close()`, después de restablecer `receivedDraft` y antes de vaciar los ecos. El receptor marcaba el borrador como recibido y descartaba el eco propio. La siguiente apertura omitía así el borrador devuelto por el servidor.

Se controló la entrega en una copia de diagnóstico, con una pausa de 100 ms en el mismo sitio en ambas variantes. Pasaron 0/3 procesos con la prueba original y 3/3 con el hilo compartido. Sin la barrera pasaron 12/12 reaperturas por variante. La prueba usa ahora el contexto del llamante, como las acciones de Compose y los eventos en `MainScope`. Se mantienen la red en `Dispatchers.IO`, la espera de 10 s, el formato y las comprobaciones del texto y el emoji.

El mismo recorrido simulaba la confirmación de un enlace publicitario antes de que el servidor hubiera recibido la visualización. Al retrasar la vista en la prueba de diagnóstico llegaron 4/4 pares invertidos. Tras esperar el acuse del servidor sintético llegaron 0/4 invertidos. Se mantienen los dos avisos de vista y la comprobación exacta de cantidad y orden.

### Cambio de puerto al volver de Inicio

En una copia temporal de Preview, `onNewIntent` llama a `TGNativeRoot.setPort` y compara la identidad del almacén antes y después. Se usaron dos servidores de prueba locales con distintos puertos y tokens, sin cuenta real. Se abrió el chat de Ana, se escribió `Recuperar50` sin enviarlo, se pulsó Inicio y se volvió con el segundo servidor. Se mantuvo el proceso en los dos diseños y en las dos versiones.

En la base se sustituyó el almacén y apareció la lista en los dos diseños. Tras el cambio se conservan el almacén, la conversación, el teclado y el texto. En la primera comparación con el teclado abierto, el único cambio entre las capturas del contenido antes y después fue el cursor de 5 × 44 píxeles. Bloquear el servidor anterior dejó el chat abierto. Bloquear el nuevo mostró el desbloqueo en los dos diseños. Un cambio directo de cuenta con la hoja abierta retiró la hoja anterior.

| Vuelta con teclado, una muestra por diseño | Interfaz p50 / p99 (ms) | Interfaz >16,67 ms | Completo p50 / p99 (ms) | Completo >16,67 ms | Tardíos Android |
|---|---:|---:|---:|---:|---:|
| Clásico | 2,62 / 23,43 → 5,95 / 28,08 | 2/33 → 3/28 | 20,26 / 33,92 → 24,09 / 34,00 | 33/33 → 28/28 | 3/33 → 6/28 |
| Moderno | 2,50 / 26,41 → 4,81 / 18,83 | 3/32 → 2/29 | 20,40 / 33,69 → 22,25 / 34,23 | 32/32 → 29/29 | 1/32 → 5/29 |

Estos datos de `gfxinfo` corresponden a la base y a la última comprobación funcional de `560d5b2`, con otras pruebas en marcha. En esta última comprobación se obtuvieron capturas idénticas del contenido en Clásico y solo cambió el cursor en Moderno. La base acaba en la lista y la revisión en el chat con teclado. La diferencia de pantalla y el tamaño de muestra impiden atribuir una mejora de rendimiento a esta comparación. El sistema contabilizó más tardíos al conservar el chat. La aplicación de prueba reproduce la llamada del puente a Kotlin. Quedan fuera el reinicio real del servidor por el sistema operativo y la actividad independiente de ventanas del sistema.

### Hoja de acciones de un chat desde la lista

Al mantener pulsado el chat fijado de Ana, la hoja anterior llegaba al borde superior en ambos diseños. En el AVD de 1080 × 2400 el árbol de accesibilidad ahora da al área exterior el rectángulo `[0,0][1080,1200]` tanto en Clásico como en Moderno. Se desplazó hasta «Cancelar» en Clásico y «Borrar chat» en Moderno. Se abrió «Silenciar», se canceló y se tocó fuera. La comparación de la lista en el área de contenido antes y después dio cero píxeles distintos en ambos diseños. No se ejecutó el borrado.

### Validación de la reconexión

El almacén conserva la identidad al cambiar el puerto o el token. Una respuesta del servidor anterior ya no modifica la conversación. Los clientes de las ventanas comparten la dirección actual y siguen vinculados a su cuenta. Al reanudar, el almacén vuelve a escuchar eventos y obtiene el estado del servidor. Una cuenta distinta o el bloqueo retiran la conversación y las ventanas anteriores. Si la suscripción tarda más de 500 ms se pide el estado en paralelo. Si al cabo de un segundo el servidor aún no ha confirmado la cuenta, se oculta el contenido anterior con la pantalla de inicio existente. Los reintentos de sincronización se espacian hasta 15 s.

Se reprodujeron en la JVM cuatro casos con servidores de prueba locales. Cada espera indicada se agotó antes de la corrección correspondiente. Se conservaron las mismas condiciones al repetir el ensayo.

| Caso forzado | Resultado previo | Comprobación tras el ajuste |
|---|---|---|
| El servidor aceptó el mensaje de la conversación y se perdieron la salida de la cola y la entrega | Seguía pendiente tras 10 s | Una sola petición de envío, una copia entregada y cola vacía |
| Una ventana aún esperaba la respuesta del envío cuando se sincronizó el nuevo servidor | Tras 10 s faltaba la confirmación | Una petición, el mismo identificador de ventana, una copia y el borrador vacío |
| Se perdió también el primer aviso de salida, antes de que apareciera la burbuja | Faltaba el mensaje tras 10 s | Una sola petición y una copia recuperada del historial |
| El servidor aceptó la conexión y retuvo el estado hasta que se ocultara la cuenta | La cuenta anterior seguía visible a los 3 s | Se ocultó el contenido antes de liberar la respuesta y se conservó el chat en el almacén |

Los mensajes de estas pruebas son ficticios. El cliente consulta el historial y la cola cuando queda un envío pendiente, sin repetir la escritura. Al recuperar una apertura interrumpida se mantiene el modo de vista previa y el texto escrito durante la espera. También se comprobaron una respuesta tardía del servidor anterior, una ventana cuya lectura quedó a medias, una rotación solo de token, un cambio directo de cuenta, el bloqueo y tres fallos consecutivos al consultar el estado con el flujo de eventos detenido.

En el AVD, un servidor devolvió un error para una imagen de fondo y el siguiente sirvió el mismo nombre de archivo. Antes de renovar las direcciones memorizadas, en ambos diseños hubo cero peticiones al servidor nuevo. Después se registró una petición correcta por diseño y la imagen apareció en la lista sin cambiar de pantalla. Se revisaron las referencias a avatares, logotipos, emojis, adhesivos, multimedia y editores. La prueba visual de recuperación de recurso se hizo con el fondo.

### Verificación de la rama conjunta

La prueba de reconexión de `tests/test_native_store_40.py` pasó en ocho procesos JVM consecutivos con los cuatro casos anteriores, en 70,806 s incluida la compilación compartida. También pasó por separado el recorrido largo que reabre el borrador. El contrato de imágenes de `tests/test_android_light_50.py` verifica la identidad del recurso por cliente, cuenta, chat y foto, además del cambio de dirección para recursos pendientes.

Se compiló `native/android/Preview` con `assembleRelease` en la copia instrumentada y en otra con los archivos Kotlin, Java y Gradle de `560d5b2` sin instrumentar. Los archivos Kotlin, Java y Gradle de esta última coincidieron byte a byte con los de la rama. El ensayo se limita al emulador y a servidores locales con datos ficticios. Quedan fuera un teléfono físico, el envío a Telegram y los paquetes de las tiendas.

Pasaron las 91 pruebas dirigidas sin omisiones. El grupo de almacén, cliente Kotlin y módulos de Android dio 69/69 en 179,796 s. Los controles adicionales de Android dieron 18/18 en 1,884 s y los de rendimiento 4/4 en 0,006 s. Las ocho repeticiones anteriores se cuentan aparte.
