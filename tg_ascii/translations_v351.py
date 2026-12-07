"""3.5.0 (11): story list and actions, and the watch chat history. No I/O at import time.

The same file ships in the desktop (``extend`` for the built-in catalogues; the on-demand JSON
packs carry these entries themselves) and in the mobile app (``install``, which also layers them
over catalogues that are read-only maps). Existing entries always win."""
KEYS = (
    '1 story',
    '{count} stories',
    '{count} new',
    '{count} views',
    '{count} min ago',
    '{count} h ago',
    'just now',
    'Your stories',
    'Seen',
    'Hidden stories',
    'No active stories.',
    'No hidden stories.',
    'Hide stories',
    'Show stories',
    'Hide stories from {name}? You can see them again under Hidden stories.',
    'Stories hidden.',
    'Stories shown again.',
    'React',
    'Remove reaction',
    'Reaction sent.',
    'Reaction removed.',
    'You reacted {emoji}',
    'Reply to {name}’s story',
    'Reply privately…',
    'Share',
    'Share story',
    'Story shared.',
    'Link copied.',
    'View',
    'Viewers',
    'Nobody has seen this story yet.',
    '{views} views · {reactions} reactions · {forwards} shares',
    'Reactions and views',
    'Posted',
    'Keep on profile',
    'Kept on your profile.',
    'Removed from your profile.',
    'Delete story',
    'Delete this story for everyone?',
    'Story deleted.',
    'Report',
    'Report sent. Thank you.',
    'Add a comment for Telegram',
    'Comment (optional)',
    'Stories need a connected Telegram account.',
    'Media unavailable.',
    'Pause',
    'Next',
    'Previous',
    'Could not load this chat.',
    'Full screen',
    'Exit full screen',
    'Download history',
    'HTML and JSON: both in the same ZIP',
    'System font',
    'No new accessible chats in this folder.',
    'Stop new people from joining through this link?',
    'Add this folder and join the checked chats?',
    'Shared folders only support explicit chats.',
    'Delete folder and leave the checked groups/channels? Unchecked chats will be kept.',
    'Only groups and channels you can invite others to can be shared.',
    'Join the checked chats and add them to the folder?',
    'No suggestions available.',
    'Telegram will convert basic groups in this link into supergroups. Continue?',
    'Pack unavailable.',
    'Telegram archived older packs to make room for this pack.',
    'Invalid folder link.',
    'Folder no longer exists. Refresh and try again.',
    'Choose chats or at least one chat type.',
    'Folder changed. Refresh and try again.',
    'Only groups and channels in this folder can be shared.',
    'Wheel / two fingers: selected mode · Shift: horizontal · Ctrl: zoom · drag: move',
    'Use + and your country calling code: +34 (Spain), +56 (Chile), +1 (US/Canada), etc.',
    'Keep histories',
    '7 days',
    '30 days',
    '90 days',
    '1 year',
    'Delete selected',
    'Delete by period…',
    'Delete by period',
    'Last hour',
    'Last 24 hours',
    'Last 7 days',
    'Last 4 weeks',
    'All time',
    'Between two dates',
    'From',
    'To',
    'Dates as YYYY-MM-DD; both days are included.',
    'Delete the entries of this period? Saved files are kept.',
    'Delete the whole history?',
)

_TEXT = {
    'es': """
1 historia
{count} historias
{count} nuevas
{count} visualizaciones
hace {count} min
hace {count} h
ahora mismo
Tus historias
Visto
Historias ocultas
No hay historias activas.
No hay historias ocultas.
Ocultar historias
Mostrar historias
¿Ocultar las historias de {name}? Podrás volver a verlas en Historias ocultas.
Historias ocultadas.
Historias visibles de nuevo.
Reaccionar
Quitar reacción
Reacción enviada.
Reacción quitada.
Reaccionaste {emoji}
Responder a la historia de {name}
Responder en privado…
Compartir
Compartir historia
Historia compartida.
Enlace copiado.
Ver
Espectadores
Nadie ha visto esta historia todavía.
{views} visualizaciones · {reactions} reacciones · {forwards} compartidas
Reacciones y visualizaciones
Publicada
Mantener en el perfil
Se mantiene en tu perfil.
Quitada de tu perfil.
Eliminar historia
¿Eliminar esta historia para todos?
Historia eliminada.
Denunciar
Denuncia enviada. Gracias.
Añade un comentario para Telegram
Comentario (opcional)
Las historias necesitan una cuenta de Telegram conectada.
Contenido no disponible.
Pausa
Siguiente
Anterior
No se pudo cargar este chat.
Pantalla completa
Salir de pantalla completa
Historial de descargas
HTML y JSON: los dos en el mismo ZIP
Fuente del sistema
No hay chats nuevos accesibles en esta carpeta.
¿Impedir que entren nuevas personas mediante este enlace?
¿Añadir esta carpeta y unirte a los chats marcados?
Las carpetas compartidas solo admiten chats elegidos explícitamente.
¿Eliminar la carpeta y abandonar los grupos/canales marcados? Se conservarán los chats no marcados.
Solo se pueden compartir grupos y canales a los que puedas invitar a otros.
¿Unirte a los chats marcados y añadirlos a la carpeta?
No hay sugerencias disponibles.
Telegram convertirá los grupos básicos de este enlace en supergrupos. ¿Continuar?
Pack no disponible.
Telegram ha archivado packs antiguos para dejar espacio a este pack.
Enlace de carpeta no válido.
La carpeta ya no existe. Actualiza e inténtalo de nuevo.
Elige chats o al menos un tipo de chat.
La carpeta ha cambiado. Actualiza e inténtalo de nuevo.
Solo se pueden compartir grupos y canales de esta carpeta.
Rueda / dos dedos: modo elegido · Mayús: horizontal · Ctrl: zoom · arrastrar: mover
Usa + y el prefijo de tu país: +34 (España), +56 (Chile), +1 (EE. UU./Canadá), etc.
Conservar historiales
7 días
30 días
90 días
1 año
Eliminar seleccionados
Borrar por periodo…
Borrar por periodo
Última hora
Últimas 24 horas
Últimos 7 días
Últimas 4 semanas
Todo
Entre dos fechas
Desde
Hasta
Fechas como AAAA-MM-DD; se incluyen ambos días.
¿Borrar los registros de este periodo? Los archivos guardados se conservan.
¿Borrar todo el historial?
""",
    'ca': """
1 història
{count} històries
{count} noves
{count} visualitzacions
fa {count} min
fa {count} h
ara mateix
Les teves històries
Vist
Històries amagades
No hi ha històries actives.
No hi ha històries amagades.
Amaga les històries
Mostra les històries
Vols amagar les històries de {name}? Les podràs tornar a veure a Històries amagades.
S'han amagat les històries.
Les històries tornen a ser visibles.
Reacciona
Treu la reacció
Reacció enviada.
Reacció treta.
Has reaccionat {emoji}
Respon a la història de {name}
Respon en privat…
Comparteix
Comparteix la història
Història compartida.
Enllaç copiat.
Mostra
Espectadors
Encara no ha vist ningú aquesta història.
{views} visualitzacions · {reactions} reaccions · {forwards} compartides
Reaccions i visualitzacions
Publicada
Mantén al perfil
Es manté al teu perfil.
Treta del teu perfil.
Elimina la història
Vols eliminar aquesta història per a tothom?
Història eliminada.
Denuncia
Denúncia enviada. Gràcies.
Afegeix un comentari per a Telegram
Comentari (opcional)
Les històries necessiten un compte de Telegram connectat.
Contingut no disponible.
Pausa
Següent
Anterior
No s'ha pogut carregar aquest xat.
Pantalla completa
Surt de la pantalla completa
Historial de baixades
HTML i JSON: tots dos al mateix ZIP
Tipus de lletra del sistema
No hi ha xats nous accessibles en aquesta carpeta.
Vols impedir que entrin persones noves mitjançant aquest enllaç?
Vols afegir aquesta carpeta i unir-te als xats marcats?
Les carpetes compartides només admeten xats triats explícitament.
Vols eliminar la carpeta i abandonar els grups/canals marcats? Es conservaran els xats no marcats.
Només es poden compartir grups i canals on puguis convidar altres persones.
Vols unir-te als xats marcats i afegir-los a la carpeta?
No hi ha suggeriments disponibles.
Telegram convertirà els grups bàsics d’aquest enllaç en supergrups. Vols continuar?
Paquet no disponible.
Telegram ha arxivat paquets antics per fer lloc a aquest paquet.
Enllaç de carpeta no vàlid.
La carpeta ja no existeix. Actualitza i torna-ho a provar.
Tria xats o almenys un tipus de xat.
La carpeta ha canviat. Actualitza i torna-ho a provar.
Només es poden compartir grups i canals d’aquesta carpeta.
Roda / dos dits: mode triat · Maj: horitzontal · Ctrl: zoom · arrossega: mou
Fes servir + i el prefix del teu país: +34 (Espanya), +56 (Xile), +1 (EUA/Canadà), etc.
Conserva els historials
7 dies
30 dies
90 dies
1 any
Elimina els seleccionats
Esborra per període…
Esborra per període
Darrera hora
Darreres 24 hores
Darrers 7 dies
Darreres 4 setmanes
Tot
Entre dues dates
Des de
Fins a
Dates com AAAA-MM-DD; s’inclouen tots dos dies.
Voleu esborrar els registres d’aquest període? Els fitxers desats es conserven.
Voleu esborrar tot l’historial?
""",
    'gl': """
1 historia
{count} historias
{count} novas
{count} visualizacións
hai {count} min
hai {count} h
agora mesmo
As túas historias
Vista
Historias agochadas
Non hai historias activas.
Non hai historias agochadas.
Agochar historias
Amosar historias
Queres agochar as historias de {name}? Poderás velas de novo en Historias agochadas.
Agocháronse as historias.
As historias volven estar visibles.
Reaccionar
Quitar reacción
Reacción enviada.
Reacción quitada.
Reaccionaches {emoji}
Responder á historia de {name}
Responder en privado…
Compartir
Compartir historia
Historia compartida.
Ligazón copiada.
Ver
Espectadores
Ninguén viu aínda esta historia.
{views} visualizacións · {reactions} reaccións · {forwards} compartidas
Reaccións e visualizacións
Publicada
Manter no perfil
Mantense no teu perfil.
Quitada do teu perfil.
Eliminar historia
Queres eliminar esta historia para todos?
Historia eliminada.
Denunciar
Denuncia enviada. Grazas.
Engade un comentario para Telegram
Comentario (opcional)
As historias precisan unha conta de Telegram conectada.
Contido non dispoñible.
Pausa
Seguinte
Anterior
Non se puido cargar esta conversa.
Pantalla completa
Saír da pantalla completa
Historial de descargas
HTML e JSON: os dous no mesmo ZIP
Tipo de letra do sistema
Non hai chats novos accesibles neste cartafol.
Impedir que entre xente nova a través desta ligazón?
Engadir este cartafol e unirse aos chats marcados?
Os cartafoles compartidos só admiten chats engadidos explicitamente.
Eliminar o cartafol e saír dos grupos/canles marcados? Os chats sen marcar conservaranse.
Só se poden compartir grupos e canles aos que podes invitar a outras persoas.
Unirse aos chats marcados e engadilos ao cartafol?
Non hai suxestións dispoñibles.
Telegram converterá os grupos básicos desta ligazón en supergrupos. Continuar?
O paquete non está dispoñible.
Telegram arquivou paquetes máis antigos para facer sitio a este paquete.
Ligazón de cartafol non válida.
O cartafol xa non existe. Actualiza e téntao de novo.
Escolle chats ou polo menos un tipo de chat.
O cartafol cambiou. Actualiza e téntao de novo.
Só se poden compartir os grupos e canles deste cartafol.
Roda / dous dedos: modo escollido · Maiús: horizontal · Ctrl: zoom · arrastrar: mover
Usa + e o prefixo do teu país: +34 (España), +56 (Chile), +1 (EUA/Canadá), etc.
Conservar historiais
7 días
30 días
90 días
1 ano
Eliminar seleccionados
Borrar por período…
Borrar por período
Última hora
Últimas 24 horas
Últimos 7 días
Últimas 4 semanas
Todo
Entre dúas datas
Desde
Ata
Datas como AAAA-MM-DD; inclúense ambos os días.
Borrar os rexistros deste período? Os ficheiros gardados consérvanse.
Borrar todo o historial?
""",
    'eu': """
Istorio 1
{count} istorio
{count} berri
{count} ikustaldi
duela {count} min
duela {count} h
oraintxe
Zure istorioak
Ikusia
Ezkutatutako istorioak
Ez dago istorio aktiborik.
Ez dago ezkutatutako istoriorik.
Ezkutatu istorioak
Erakutsi istorioak
{name}(r)en istorioak ezkutatu nahi dituzu? Ezkutatutako istorioak atalean ikus ditzakezu berriro.
Istorioak ezkutatu dira.
Istorioak berriro ikusgai daude.
Erreakzionatu
Kendu erreakzioa
Erreakzioa bidali da.
Erreakzioa kendu da.
{emoji} erreakzioa egin duzu
Erantzun {name}(r)en istorioari
Erantzun pribatuan…
Partekatu
Partekatu istorioa
Istorioa partekatu da.
Esteka kopiatu da.
Ikusi
Ikusleak
Inork ez du oraindik istorio hau ikusi.
{views} ikustaldi · {reactions} erreakzio · {forwards} partekatze
Erreakzioak eta ikustaldiak
Argitaratua
Mantendu profilean
Zure profilean mantenduko da.
Zure profiletik kendu da.
Ezabatu istorioa
Istorio hau guztientzat ezabatu nahi duzu?
Istorioa ezabatu da.
Salatu
Salaketa bidali da. Eskerrik asko.
Gehitu iruzkin bat Telegramentzat
Iruzkina (aukerakoa)
Istorioek konektatutako Telegram kontu bat behar dute.
Edukia ez dago erabilgarri.
Pausatu
Hurrengoa
Aurrekoa
Ezin izan da txat hau kargatu.
Pantaila osoa
Irten pantaila osotik
Deskargen historia
HTML eta JSON: biak ZIP berean
Sistemaren letra-tipoa
Ez dago txat berri eskuragarririk karpeta honetan.
Esteka honen bidez jende berria sartzea eragotzi?
Karpeta hau gehitu eta markatutako txatetara sartu?
Karpeta partekatuek esplizituki gehitutako txatak soilik onartzen dituzte.
Karpeta ezabatu eta markatutako taldeak/kanalak utzi? Markatu gabeko txatak mantenduko dira.
Besteak gonbida ditzakezun taldeak eta kanalak soilik parteka daitezke.
Markatutako txatetara sartu eta karpetara gehitu?
Ez dago iradokizunik.
Telegram-ek esteka honetako oinarrizko taldeak supertalde bihurtuko ditu. Jarraitu?
Paketea ez dago erabilgarri.
Telegram-ek pakete zaharragoak artxibatu ditu pakete honentzat lekua egiteko.
Karpeta-esteka baliogabea.
Karpeta jada ez da existitzen. Freskatu eta saiatu berriro.
Aukeratu txatak edo gutxienez txat mota bat.
Karpeta aldatu da. Freskatu eta saiatu berriro.
Karpeta honetako taldeak eta kanalak soilik parteka daitezke.
Gurpila / bi hatz: hautatutako modua · Shift: horizontala · Ctrl: zooma · arrastatu: mugitu
Erabili + eta zure herrialdeko aurrezenbakia: +34 (Espainia), +56 (Txile), +1 (AEB/Kanada), etab.
Gorde historialak
7 egun
30 egun
90 egun
Urte 1
Ezabatu hautatuak
Ezabatu epearen arabera…
Ezabatu epearen arabera
Azken ordua
Azken 24 orduak
Azken 7 egunak
Azken 4 asteak
Dena
Bi dataren artean
Noiztik
Noiz arte
Datak UUUU-HH-EE gisa; bi egunak barne.
Epe honetako erregistroak ezabatu? Gordetako fitxategiak mantentzen dira.
Historial osoa ezabatu?
""",
    'an': """
1 historia
{count} historias
{count} nuevas
{count} visualizacions
fa {count} min
fa {count} h
agora mesmo
As tuyas historias
Vista
Historias amagadas
No i hai historias activas.
No i hai historias amagadas.
Amagar historias
Amostrar historias
Amagar as historias de {name}? Podrás veyer-las de nuevo en Historias amagadas.
S'han amagau as historias.
As historias tornan a estar visibles.
Reaccionar
Quitar reacción
Reacción ninviada.
Reacción quitada.
Has reaccionau {emoji}
Responder a la historia de {name}
Responder en privau…
Compartir
Compartir historia
Historia compartida.
Vinclo copiau.
Veyer
Espectadors
Dengún no ha visto encara esta historia.
{views} visualizacions · {reactions} reaccions · {forwards} compartidas
Reaccions y visualizacions
Publicada
Mantener en o perfil
Se mantiene en o tuyo perfil.
Quitada d'o tuyo perfil.
Eliminar historia
Eliminar esta historia ta totz?
Historia eliminada.
Denunciar
Denuncia ninviada. Gracias.
Adhibe un comentario ta Telegram
Comentario (opcional)
As historias amenesten una cuenta de Telegram connectada.
Conteniu no disponible.
Pausa
Siguient
Anterior
No s'ha puesto cargar este chat.
Pantalla completa
Salir d’a pantalla completa
Historial de descargas
HTML y JSON: os dos en o mesmo ZIP
Fuent d’o sistema
No i hai chats nuevos accesibles en esta carpeta.
Privar que chent nueva s’achunte a traviés d’este vinclo?
Adhibir esta carpeta y unir-se a los chats marcaus?
As carpetas compartidas nomás admiten chats adhibius explicitament.
Eliminar a carpeta y salir d’os grupos/canals marcaus? Os chats no marcaus se conservarán.
Nomás se pueden compartir grupos y canals a os que puetz convidar a atros.
Unir-se a los chats marcaus y adhibir-los a la carpeta?
No i hai suchestions disponibles.
Telegram convertirá os grupos basicos d’este vinclo en supergrupos. Continar?
O paquet no ye disponible.
Telegram ha archivau paquetz mas viellos pa fer puesto a este paquet.
Vinclo de carpeta no valido.
A carpeta ya no existe. Actualiza y torna a intentar-lo.
Tría chats u a lo menos un tipo de chat.
A carpeta ha cambiau. Actualiza y torna a intentar-lo.
Nomás se pueden compartir os grupos y canals d’esta carpeta.
Rueda / dos didos: modo triau · Mayus: horizontal · Ctrl: zoom · arrocegar: mover
Fe servir + y o prefixo d’o tuyo país: +34 (Espanya), +56 (Chile), +1 (EUA/Canadá), etc.
Conservar historials
7 días
30 días
90 días
1 anyo
Eliminar seleccionaus
Borrar por periodo…
Borrar por periodo
Zaguera hora
Zagueras 24 horas
Zaguers 7 días
Zagueras 4 semanas
Tot
Entre dos datas
Dende
Dica
Datas como AAAA-MM-DD; s’incluyen totz dos días.
Borrar os rechistros d’este periodo? Os fichers alzaus se conservan.
Borrar tot l’historial?
""",
    'oc-aran': """
1 istòria
{count} istòries
{count} naues
{count} visualizacions
hè {count} min
hè {count} h
ara madeish
Es tues istòries
Vista
Istòries amagades
Non i a istòries actives.
Non i a istòries amagades.
Amagar istòries
Mostrar istòries
Vòs amagar es istòries de {name}? Les poderàs tornar a veir en Istòries amagades.
S'an amagat es istòries.
Es istòries tornen a èster visibles.
Reaccionar
Trèir era reaccion
Reaccion mandada.
Reaccion trèta.
As reaccionat {emoji}
Respóner ara istòria de {name}
Respóner en privat…
Partejar
Partejar era istòria
Istòria partejada.
Ligam copiat.
Veir
Espectadors
Arrés a vist encara aguesta istòria.
{views} visualizacions · {reactions} reaccions · {forwards} partejades
Reaccions e visualizacions
Publicada
Mantier en perfil
Se manten en tòn perfil.
Trèta deth tòn perfil.
Suprimir era istòria
Vòs suprimir aguesta istòria entà toti?
Istòria suprimida.
Denonciar
Denóncia mandada. Mercés.
Ajustar un comentari entà Telegram
Comentari (opcionau)
Es istòries an de besonh un compde de Telegram connectat.
Contengut non disponible.
Pausa
Seguenta
Anteriora
Non s'a pogut cargar aguest chat.
Ecran complet
Gésser deth ecran complet
Istoric de descargues
HTML e JSON: es dus en madeish ZIP
Font deth sistèma
Non i a chats naui accessibles en aguesta carpeta.
Empedir que gent naua s’i junhe damb aguest ligam?
Apondre aguesta carpeta e jónher-se as chats marcadi?
Es carpetes partejades sonque admeten chats apondudi explicitament.
Suprimir era carpeta e quitar es grops/canaus marcadi? Es chats non marcadi se conservaràn.
Sonque se pòden partejar grops e canaus a on pòs convidar a d’autes.
Jónher-se as chats marcadi e apondre-les ara carpeta?
Non i a suggestions disponibles.
Telegram convertirà es grops basics d’aguest ligam en supergrops. Contunhar?
Eth paquet non ei disponible.
Telegram a archivat paquets mès vielhs entà hèr lòc ad aguest paquet.
Ligam de carpeta non valid.
Era carpeta ja non existís. Actualiza e torna-ac a ensajar.
Causís chats o a mens un tipe de chat.
Era carpeta a cambiat. Actualiza e torna-ac a ensajar.
Sonque se pòden partejar es grops e canaus d’aguesta carpeta.
Ròda / dus dits: mòde causit · Maj: orizontau · Ctrl: zoom · arrossegar: mòir
Emplega + e eth prefix deth tèn país: +34 (Espanha), +56 (Chile), +1 (EUA/Canadà), etc.
Conservar istorics
7 dies
30 dies
90 dies
1 an
Suprimir es seleccionats
Escafar per periòde…
Escafar per periòde
Darrèra ora
Darrères 24 ores
Darrèri 7 dies
Darrères 4 setmanes
Tot
Entre dues dates
Dempús
Enquia
Dates coma AAAA-MM-DD; s’includissen es dus dies.
Escafar es registres d’aguest periòde? Es fichèrs sauvats se conserven.
Escafar tot er istoric?
""",
    'pt': """
1 história
{count} histórias
{count} novas
{count} visualizações
há {count} min
há {count} h
agora mesmo
As suas histórias
Vista
Histórias ocultas
Não há histórias ativas.
Não há histórias ocultas.
Ocultar histórias
Mostrar histórias
Ocultar as histórias de {name}? Pode voltar a vê-las em Histórias ocultas.
Histórias ocultadas.
As histórias voltaram a estar visíveis.
Reagir
Remover reação
Reação enviada.
Reação removida.
Reagiu com {emoji}
Responder à história de {name}
Responder em privado…
Partilhar
Partilhar história
História partilhada.
Ligação copiada.
Ver
Visualizadores
Ainda ninguém viu esta história.
{views} visualizações · {reactions} reações · {forwards} partilhas
Reações e visualizações
Publicada
Manter no perfil
Mantida no seu perfil.
Removida do seu perfil.
Eliminar história
Eliminar esta história para todos?
História eliminada.
Denunciar
Denúncia enviada. Obrigado.
Adicione um comentário para o Telegram
Comentário (opcional)
As histórias precisam de uma conta do Telegram ligada.
Conteúdo indisponível.
Pausa
Seguinte
Anterior
Não foi possível carregar esta conversa.
Ecrã inteiro
Sair do ecrã inteiro
Histórico de transferências
HTML e JSON: os dois no mesmo ZIP
Tipo de letra do sistema
Não há novas conversas acessíveis nesta pasta.
Impedir que novas pessoas entrem através desta ligação?
Adicionar esta pasta e entrar nas conversas selecionadas?
As pastas partilhadas só suportam conversas específicas.
Eliminar a pasta e sair dos grupos/canais selecionados? As conversas não selecionadas mantêm-se.
Só podem ser partilhados os grupos e canais para os quais pode convidar outras pessoas.
Entrar nas conversas selecionadas e adicioná-las à pasta?
Não há sugestões disponíveis.
O Telegram vai converter os grupos básicos desta ligação em supergrupos. Continuar?
Pacote indisponível.
O Telegram arquivou pacotes mais antigos para dar espaço a este.
Ligação de pasta inválida.
A pasta já não existe. Atualize e tente novamente.
Escolha conversas ou pelo menos um tipo de conversa.
A pasta mudou. Atualize e tente novamente.
Só podem ser partilhados os grupos e canais desta pasta.
Roda / dois dedos: modo escolhido · Shift: horizontal · Ctrl: zoom · arrastar: mover
Use + e o indicativo do seu país: +34 (Espanha), +56 (Chile), +1 (EUA/Canadá), etc.
Manter históricos
7 dias
30 dias
90 dias
1 ano
Eliminar selecionados
Apagar por período…
Apagar por período
Última hora
Últimas 24 horas
Últimos 7 dias
Últimas 4 semanas
Tudo
Entre duas datas
De
Até
Datas como AAAA-MM-DD; ambos os dias são incluídos.
Apagar os registos deste período? Os ficheiros guardados são mantidos.
Apagar todo o histórico?
""",
    'it': """
1 storia
{count} storie
{count} nuove
{count} visualizzazioni
{count} min fa
{count} h fa
proprio ora
Le tue storie
Vista
Storie nascoste
Nessuna storia attiva.
Nessuna storia nascosta.
Nascondi storie
Mostra storie
Nascondere le storie di {name}? Potrai rivederle in Storie nascoste.
Storie nascoste.
Storie di nuovo visibili.
Reagisci
Rimuovi reazione
Reazione inviata.
Reazione rimossa.
Hai reagito con {emoji}
Rispondi alla storia di {name}
Rispondi in privato…
Condividi
Condividi storia
Storia condivisa.
Link copiato.
Visualizza
Spettatori
Nessuno ha ancora visto questa storia.
{views} visualizzazioni · {reactions} reazioni · {forwards} condivisioni
Reazioni e visualizzazioni
Pubblicata
Mantieni sul profilo
Mantenuta sul tuo profilo.
Rimossa dal tuo profilo.
Elimina storia
Eliminare questa storia per tutti?
Storia eliminata.
Segnala
Segnalazione inviata. Grazie.
Aggiungi un commento per Telegram
Commento (facoltativo)
Le storie richiedono un account Telegram collegato.
Contenuto non disponibile.
Pausa
Successiva
Precedente
Impossibile caricare questa chat.
Schermo intero
Esci da schermo intero
Cronologia download
HTML e JSON: entrambi nello stesso ZIP
Font di sistema
Nessuna nuova chat accessibile in questa cartella.
Impedire che altre persone si uniscano tramite questo link?
Aggiungere questa cartella e unirti alle chat selezionate?
Le cartelle condivise supportano solo chat specifiche.
Eliminare la cartella e uscire dai gruppi/canali selezionati? Le chat non selezionate restano.
Si possono condividere solo i gruppi e i canali in cui puoi invitare altri.
Unirti alle chat selezionate e aggiungerle alla cartella?
Nessun suggerimento disponibile.
Telegram convertirà in supergruppi i gruppi semplici di questo link. Continuare?
Pacchetto non disponibile.
Telegram ha archiviato i pacchetti più vecchi per fare spazio a questo.
Link della cartella non valido.
La cartella non esiste più. Aggiorna e riprova.
Scegli delle chat o almeno un tipo di chat.
La cartella è cambiata. Aggiorna e riprova.
Si possono condividere solo i gruppi e i canali di questa cartella.
Rotellina / due dita: modalità scelta · Maiusc: orizzontale · Ctrl: zoom · trascina: sposta
Usa + e il prefisso del tuo paese: +34 (Spagna), +56 (Cile), +1 (USA/Canada), ecc.
Conserva cronologie
7 giorni
30 giorni
90 giorni
1 anno
Elimina selezionati
Elimina per periodo…
Elimina per periodo
Ultima ora
Ultime 24 ore
Ultimi 7 giorni
Ultime 4 settimane
Tutto
Tra due date
Da
A
Date come AAAA-MM-GG; entrambi i giorni sono inclusi.
Eliminare le voci di questo periodo? I file salvati vengono conservati.
Eliminare tutta la cronologia?
""",
    'fr': """
1 story
{count} stories
{count} nouvelles
{count} vues
il y a {count} min
il y a {count} h
à l’instant
Vos stories
Vue
Stories masquées
Aucune story active.
Aucune story masquée.
Masquer les stories
Afficher les stories
Masquer les stories de {name} ? Vous pourrez les revoir dans Stories masquées.
Stories masquées.
Stories de nouveau visibles.
Réagir
Retirer la réaction
Réaction envoyée.
Réaction retirée.
Vous avez réagi {emoji}
Répondre à la story de {name}
Répondre en privé…
Partager
Partager la story
Story partagée.
Lien copié.
Voir
Spectateurs
Personne n’a encore vu cette story.
{views} vues · {reactions} réactions · {forwards} partages
Réactions et vues
Publiée
Garder sur le profil
Conservée sur votre profil.
Retirée de votre profil.
Supprimer la story
Supprimer cette story pour tout le monde ?
Story supprimée.
Signaler
Signalement envoyé. Merci.
Ajoutez un commentaire pour Telegram
Commentaire (facultatif)
Les stories nécessitent un compte Telegram connecté.
Contenu indisponible.
Pause
Suivante
Précédente
Impossible de charger cette discussion.
Plein écran
Quitter le plein écran
Historique des téléchargements
HTML et JSON : les deux dans le même ZIP
Police du système
Aucune nouvelle discussion accessible dans ce dossier.
Empêcher de nouvelles personnes de rejoindre via ce lien ?
Ajouter ce dossier et rejoindre les discussions cochées ?
Les dossiers partagés n’acceptent que des discussions explicitement choisies.
Supprimer le dossier et quitter les groupes/canaux cochés ? Les discussions non cochées seront conservées.
Seuls les groupes et canaux auxquels vous pouvez inviter d’autres personnes peuvent être partagés.
Rejoindre les discussions cochées et les ajouter au dossier ?
Aucune suggestion disponible.
Telegram convertira les groupes classiques de ce lien en supergroupes. Continuer ?
Pack indisponible.
Telegram a archivé d’anciens packs pour faire de la place à celui-ci.
Lien de dossier invalide.
Le dossier n’existe plus. Actualisez et réessayez.
Choisissez des discussions ou au moins un type de discussion.
Le dossier a changé. Actualisez et réessayez.
Seuls les groupes et canaux de ce dossier peuvent être partagés.
Molette / deux doigts : mode choisi · Maj : horizontal · Ctrl : zoom · glisser : déplacer
Utilisez + et l’indicatif de votre pays : +34 (Espagne), +56 (Chili), +1 (États-Unis/Canada), etc.
Conserver les historiques
7 jours
30 jours
90 jours
1 an
Supprimer la sélection
Effacer par période…
Effacer par période
Dernière heure
Dernières 24 heures
7 derniers jours
4 dernières semaines
Tout
Entre deux dates
Du
Au
Dates au format AAAA-MM-JJ ; les deux jours sont inclus.
Effacer les entrées de cette période ? Les fichiers enregistrés sont conservés.
Effacer tout l’historique ?
""",
    'de': """
1 Story
{count} Storys
{count} neu
{count} Aufrufe
vor {count} Min.
vor {count} Std.
gerade eben
Deine Storys
Gesehen
Ausgeblendete Storys
Keine aktiven Storys.
Keine ausgeblendeten Storys.
Storys ausblenden
Storys anzeigen
Storys von {name} ausblenden? Du findest sie wieder unter Ausgeblendete Storys.
Storys ausgeblendet.
Storys wieder sichtbar.
Reagieren
Reaktion entfernen
Reaktion gesendet.
Reaktion entfernt.
Du hast mit {emoji} reagiert
Auf die Story von {name} antworten
Privat antworten…
Teilen
Story teilen
Story geteilt.
Link kopiert.
Ansehen
Zuschauer
Diese Story hat noch niemand gesehen.
{views} Aufrufe · {reactions} Reaktionen · {forwards}-mal geteilt
Reaktionen und Aufrufe
Veröffentlicht
Im Profil behalten
Bleibt in deinem Profil.
Aus deinem Profil entfernt.
Story löschen
Diese Story für alle löschen?
Story gelöscht.
Melden
Meldung gesendet. Danke.
Füge einen Kommentar für Telegram hinzu
Kommentar (optional)
Storys benötigen ein verbundenes Telegram-Konto.
Inhalt nicht verfügbar.
Pause
Weiter
Zurück
Dieser Chat konnte nicht geladen werden.
Vollbild
Vollbild beenden
Download-Verlauf
HTML und JSON: beide im selben ZIP
Systemschrift
Keine neuen zugänglichen Chats in diesem Ordner.
Neuen Personen den Beitritt über diesen Link verwehren?
Diesen Ordner hinzufügen und den markierten Chats beitreten?
Geteilte Ordner unterstützen nur ausdrücklich hinzugefügte Chats.
Ordner löschen und die markierten Gruppen/Kanäle verlassen? Nicht markierte Chats bleiben erhalten.
Nur Gruppen und Kanäle, in die du andere einladen kannst, lassen sich teilen.
Den markierten Chats beitreten und sie zum Ordner hinzufügen?
Keine Vorschläge verfügbar.
Telegram wandelt einfache Gruppen in diesem Link in Supergruppen um. Fortfahren?
Paket nicht verfügbar.
Telegram hat ältere Pakete archiviert, um Platz für dieses Paket zu schaffen.
Ungültiger Ordnerlink.
Der Ordner existiert nicht mehr. Aktualisiere und versuche es erneut.
Wähle Chats oder mindestens einen Chattyp.
Der Ordner wurde geändert. Aktualisiere und versuche es erneut.
Nur Gruppen und Kanäle in diesem Ordner lassen sich teilen.
Mausrad / zwei Finger: gewählter Modus · Umschalt: horizontal · Strg: Zoom · Ziehen: verschieben
Verwende + und die Landesvorwahl: +34 (Spanien), +56 (Chile), +1 (USA/Kanada) usw.
Verläufe behalten
7 Tage
30 Tage
90 Tage
1 Jahr
Auswahl löschen
Nach Zeitraum löschen…
Nach Zeitraum löschen
Letzte Stunde
Letzte 24 Stunden
Letzte 7 Tage
Letzte 4 Wochen
Gesamter Zeitraum
Zwischen zwei Daten
Von
Bis
Daten als JJJJ-MM-TT; beide Tage sind eingeschlossen.
Einträge dieses Zeitraums löschen? Gespeicherte Dateien bleiben erhalten.
Gesamten Verlauf löschen?
""",
    'nl': """
1 verhaal
{count} verhalen
{count} nieuw
{count} weergaven
{count} min geleden
{count} u geleden
zojuist
Jouw verhalen
Gezien
Verborgen verhalen
Geen actieve verhalen.
Geen verborgen verhalen.
Verhalen verbergen
Verhalen tonen
Verhalen van {name} verbergen? Je kunt ze terugzien onder Verborgen verhalen.
Verhalen verborgen.
Verhalen weer zichtbaar.
Reageren
Reactie verwijderen
Reactie verstuurd.
Reactie verwijderd.
Je reageerde met {emoji}
Reageren op het verhaal van {name}
Privé antwoorden…
Delen
Verhaal delen
Verhaal gedeeld.
Link gekopieerd.
Bekijken
Kijkers
Nog niemand heeft dit verhaal gezien.
{views} weergaven · {reactions} reacties · {forwards} keer gedeeld
Reacties en weergaven
Geplaatst
Op profiel houden
Blijft op je profiel.
Van je profiel verwijderd.
Verhaal verwijderen
Dit verhaal voor iedereen verwijderen?
Verhaal verwijderd.
Melden
Melding verstuurd. Bedankt.
Voeg een opmerking voor Telegram toe
Opmerking (optioneel)
Voor verhalen is een verbonden Telegram-account nodig.
Inhoud niet beschikbaar.
Pauzeren
Volgende
Vorige
Kan deze chat niet laden.
Volledig scherm
Volledig scherm sluiten
Downloadgeschiedenis
HTML en JSON: allebei in dezelfde ZIP
Systeemlettertype
Geen nieuwe toegankelijke chats in deze map.
Voorkomen dat nieuwe mensen via deze link deelnemen?
Deze map toevoegen en deelnemen aan de geselecteerde chats?
Gedeelde mappen ondersteunen alleen expliciet gekozen chats.
De map verwijderen en geselecteerde groepen/kanalen verlaten? Niet-geselecteerde chats blijven behouden.
Alleen groepen en kanalen waarvoor je anderen kunt uitnodigen kunnen worden gedeeld.
Deelnemen aan geselecteerde chats en ze aan de map toevoegen?
Geen suggesties beschikbaar.
Telegram zet gewone groepen in deze link om in supergroepen. Doorgaan?
Pakket niet beschikbaar.
Telegram heeft oudere pakketten gearchiveerd om ruimte te maken voor dit pakket.
Ongeldige maplink.
De map bestaat niet meer. Vernieuw en probeer opnieuw.
Kies chats of minstens één chattype.
De map is gewijzigd. Vernieuw en probeer opnieuw.
Alleen groepen en kanalen in deze map kunnen worden gedeeld.
Wiel / twee vingers: gekozen modus · Shift: horizontaal · Ctrl: zoom · slepen: verplaatsen
Gebruik + en je landnummer: +34 (Spanje), +56 (Chili), +1 (VS/Canada), enz.
Geschiedenis bewaren
7 dagen
30 dagen
90 dagen
1 jaar
Selectie verwijderen
Verwijderen per periode…
Verwijderen per periode
Afgelopen uur
Afgelopen 24 uur
Afgelopen 7 dagen
Afgelopen 4 weken
Alles
Tussen twee datums
Van
Tot
Datums als JJJJ-MM-DD; beide dagen worden meegenomen.
Items van deze periode verwijderen? Opgeslagen bestanden blijven bewaard.
Hele geschiedenis verwijderen?
""",
    'sv': """
1 händelse
{count} händelser
{count} nya
{count} visningar
för {count} min sedan
för {count} tim sedan
nyss
Dina händelser
Sedd
Dolda händelser
Inga aktiva händelser.
Inga dolda händelser.
Dölj händelser
Visa händelser
Dölj händelser från {name}? Du kan se dem igen under Dolda händelser.
Händelserna har dolts.
Händelserna visas igen.
Reagera
Ta bort reaktion
Reaktionen har skickats.
Reaktionen har tagits bort.
Du reagerade med {emoji}
Svara på händelsen från {name}
Svara privat…
Dela
Dela händelse
Händelsen har delats.
Länken har kopierats.
Visa
Tittare
Ingen har sett den här händelsen än.
{views} visningar · {reactions} reaktioner · {forwards} delningar
Reaktioner och visningar
Publicerad
Behåll på profilen
Behålls på din profil.
Borttagen från din profil.
Radera händelse
Radera den här händelsen för alla?
Händelsen har raderats.
Rapportera
Rapporten har skickats. Tack.
Lägg till en kommentar till Telegram
Kommentar (valfritt)
Händelser kräver ett anslutet Telegram-konto.
Innehållet är inte tillgängligt.
Pausa
Nästa
Föregående
Det gick inte att läsa in chatten.
Helskärm
Avsluta helskärm
Nedladdningshistorik
HTML och JSON: båda i samma ZIP
Systemteckensnitt
Inga nya tillgängliga chattar i mappen.
Stoppa nya personer från att gå med via länken?
Lägga till mappen och gå med i markerade chattar?
Delade mappar stöder bara uttryckligen valda chattar.
Ta bort mappen och lämna markerade grupper/kanaler? Omarkerade chattar behålls.
Endast grupper och kanaler som du kan bjuda in andra till kan delas.
Gå med i markerade chattar och lägga till dem i mappen?
Inga förslag tillgängliga.
Telegram konverterar vanliga grupper i länken till supergrupper. Fortsätta?
Paketet är inte tillgängligt.
Telegram arkiverade äldre paket för att ge plats åt det här.
Ogiltig mapplänk.
Mappen finns inte längre. Uppdatera och försök igen.
Välj chattar eller minst en chattyp.
Mappen ändrades. Uppdatera och försök igen.
Endast grupper och kanaler i den här mappen kan delas.
Hjul / två fingrar: valt läge · Skift: horisontellt · Ctrl: zoom · dra: flytta
Använd + och landsnumret: +34 (Spanien), +56 (Chile), +1 (USA/Kanada) osv.
Behåll historik
7 dagar
30 dagar
90 dagar
1 år
Radera markerade
Radera per period…
Radera per period
Senaste timmen
Senaste 24 timmarna
Senaste 7 dagarna
Senaste 4 veckorna
All tid
Mellan två datum
Från
Till
Datum som ÅÅÅÅ-MM-DD; båda dagarna ingår.
Radera posterna för den här perioden? Sparade filer behålls.
Radera hela historiken?
""",
    'nb': """
1 historie
{count} historier
{count} nye
{count} visninger
for {count} min siden
for {count} t siden
akkurat nå
Historiene dine
Sett
Skjulte historier
Ingen aktive historier.
Ingen skjulte historier.
Skjul historier
Vis historier
Skjule historiene til {name}? Du kan se dem igjen under Skjulte historier.
Historiene er skjult.
Historiene vises igjen.
Reager
Fjern reaksjon
Reaksjonen er sendt.
Reaksjonen er fjernet.
Du reagerte med {emoji}
Svar på historien til {name}
Svar privat…
Del
Del historie
Historien er delt.
Lenken er kopiert.
Vis
Seere
Ingen har sett denne historien ennå.
{views} visninger · {reactions} reaksjoner · {forwards} delinger
Reaksjoner og visninger
Publisert
Behold på profilen
Beholdes på profilen din.
Fjernet fra profilen din.
Slett historie
Slette denne historien for alle?
Historien er slettet.
Rapporter
Rapporten er sendt. Takk.
Legg til en kommentar til Telegram
Kommentar (valgfritt)
Historier krever en tilkoblet Telegram-konto.
Innholdet er ikke tilgjengelig.
Pause
Neste
Forrige
Kunne ikke laste inn denne chatten.
Fullskjerm
Avslutt fullskjerm
Nedlastingslogg
HTML og JSON: begge i samme ZIP
Systemskrift
Ingen nye tilgjengelige chatter i denne mappen.
Hindre nye personer i å bli med via denne lenken?
Legge til denne mappen og bli med i valgte chatter?
Delte mapper støtter bare eksplisitt valgte chatter.
Slette mappen og forlate valgte grupper/kanaler? Uvalgte chatter beholdes.
Bare grupper og kanaler du kan invitere andre til, kan deles.
Bli med i valgte chatter og legge dem til i mappen?
Ingen forslag tilgjengelig.
Telegram konverterer vanlige grupper i lenken til supergrupper. Fortsette?
Pakken er utilgjengelig.
Telegram arkiverte eldre pakker for å gi plass til denne.
Ugyldig mappelenke.
Mappen finnes ikke lenger. Oppdater og prøv igjen.
Velg chatter eller minst én chattype.
Mappen er endret. Oppdater og prøv igjen.
Bare grupper og kanaler i denne mappen kan deles.
Hjul / to fingre: valgt modus · Shift: vannrett · Ctrl: zoom · dra: flytt
Bruk + og landskoden: +34 (Spania), +56 (Chile), +1 (USA/Canada) osv.
Behold historikk
7 dager
30 dager
90 dager
1 år
Slett valgte
Slett etter periode…
Slett etter periode
Siste time
Siste 24 timer
Siste 7 dager
Siste 4 uker
All tid
Mellom to datoer
Fra
Til
Datoer som ÅÅÅÅ-MM-DD; begge dagene er med.
Slette oppføringene i denne perioden? Lagrede filer beholdes.
Slette hele historikken?
""",
    'fi': """
1 tarina
{count} tarinaa
{count} uutta
{count} katselukertaa
{count} min sitten
{count} t sitten
juuri nyt
Omat tarinasi
Nähty
Piilotetut tarinat
Ei aktiivisia tarinoita.
Ei piilotettuja tarinoita.
Piilota tarinat
Näytä tarinat
Piilotetaanko käyttäjän {name} tarinat? Näet ne taas kohdassa Piilotetut tarinat.
Tarinat piilotettu.
Tarinat näkyvät taas.
Reagoi
Poista reaktio
Reaktio lähetetty.
Reaktio poistettu.
Reagoit: {emoji}
Vastaa käyttäjän {name} tarinaan
Vastaa yksityisesti…
Jaa
Jaa tarina
Tarina jaettu.
Linkki kopioitu.
Näytä
Katsojat
Kukaan ei ole vielä nähnyt tätä tarinaa.
{views} katselukertaa · {reactions} reaktiota · {forwards} jakoa
Reaktiot ja katselukerrat
Julkaistu
Pidä profiilissa
Pidetään profiilissasi.
Poistettu profiilistasi.
Poista tarina
Poistetaanko tämä tarina kaikilta?
Tarina poistettu.
Ilmoita
Ilmoitus lähetetty. Kiitos.
Lisää kommentti Telegramille
Kommentti (valinnainen)
Tarinat vaativat yhdistetyn Telegram-tilin.
Sisältö ei ole saatavilla.
Tauko
Seuraava
Edellinen
Keskustelua ei voitu ladata.
Koko näyttö
Poistu koko näytöstä
Lataushistoria
HTML ja JSON: molemmat samassa ZIP-tiedostossa
Järjestelmän fontti
Tässä kansiossa ei ole uusia käytettävissä olevia keskusteluja.
Estetäänkö uusien henkilöiden liittyminen tästä linkistä?
Lisätäänkö kansio ja liitytäänkö valittuihin keskusteluihin?
Jaetut kansiot tukevat vain erikseen valittuja keskusteluja.
Poistetaanko kansio ja poistutaanko valituista ryhmistä/kanavista? Valitsemattomat keskustelut säilyvät.
Vain ryhmiä ja kanavia, joihin voit kutsua muita, voi jakaa.
Liitytäänkö valittuihin keskusteluihin ja lisätäänkö ne kansioon?
Ehdotuksia ei ole saatavilla.
Telegram muuntaa tämän linkin tavalliset ryhmät superryhmiksi. Jatketaanko?
Paketti ei ole saatavilla.
Telegram arkistoi vanhoja paketteja tehdäkseen tilaa tälle paketille.
Virheellinen kansiolinkki.
Kansiota ei enää ole. Päivitä ja yritä uudelleen.
Valitse keskusteluja tai vähintään yksi keskustelutyyppi.
Kansio muuttui. Päivitä ja yritä uudelleen.
Vain tämän kansion ryhmiä ja kanavia voi jakaa.
Rulla / kaksi sormea: valittu tila · Shift: vaaka · Ctrl: zoomaus · vedä: siirrä
Käytä +-merkkiä ja maatunnusta: +34 (Espanja), +56 (Chile), +1 (Yhdysvallat/Kanada) jne.
Säilytä historiat
7 päivää
30 päivää
90 päivää
1 vuosi
Poista valitut
Poista ajanjakson mukaan…
Poista ajanjakson mukaan
Viimeinen tunti
Viimeiset 24 tuntia
Viimeiset 7 päivää
Viimeiset 4 viikkoa
Kaikki
Kahden päivämäärän välillä
Alkaen
Asti
Päivämäärät muodossa VVVV-KK-PP; molemmat päivät sisältyvät.
Poistetaanko tämän ajanjakson merkinnät? Tallennetut tiedostot säilyvät.
Poistetaanko koko historia?
""",
    'pl': """
1 relacja
Relacje: {count}
Nowe: {count}
Wyświetlenia: {count}
{count} min temu
{count} godz. temu
przed chwilą
Twoje relacje
Wyświetlono
Ukryte relacje
Brak aktywnych relacji.
Brak ukrytych relacji.
Ukryj relacje
Pokaż relacje
Ukryć relacje użytkownika {name}? Możesz je znowu zobaczyć w sekcji Ukryte relacje.
Relacje ukryte.
Relacje znów są widoczne.
Zareaguj
Usuń reakcję
Reakcja wysłana.
Reakcja usunięta.
Twoja reakcja: {emoji}
Odpowiedz na relację użytkownika {name}
Odpowiedz prywatnie…
Udostępnij
Udostępnij relację
Relacja udostępniona.
Link skopiowany.
Wyświetl
Widzowie
Nikt jeszcze nie widział tej relacji.
Wyświetlenia: {views} · reakcje: {reactions} · udostępnienia: {forwards}
Reakcje i wyświetlenia
Opublikowano
Zachowaj w profilu
Zachowano w Twoim profilu.
Usunięto z Twojego profilu.
Usuń relację
Usunąć tę relację dla wszystkich?
Relacja usunięta.
Zgłoś
Zgłoszenie wysłane. Dziękujemy.
Dodaj komentarz dla Telegrama
Komentarz (opcjonalnie)
Relacje wymagają połączonego konta Telegram.
Treść niedostępna.
Wstrzymaj
Dalej
Wstecz
Nie udało się wczytać tego czatu.
Pełny ekran
Zamknij pełny ekran
Historia pobierania
HTML i JSON: oba w tym samym pliku ZIP
Czcionka systemowa
Brak nowych dostępnych czatów w tym folderze.
Uniemożliwić nowym osobom dołączanie przez ten link?
Dodać folder i dołączyć do zaznaczonych czatów?
Udostępnione foldery obsługują tylko wybrane czaty.
Usunąć folder i opuścić zaznaczone grupy/kanały? Niezaznaczone czaty zostaną zachowane.
Można udostępniać tylko grupy i kanały, do których możesz zapraszać innych.
Dołączyć do zaznaczonych czatów i dodać je do folderu?
Brak dostępnych sugestii.
Telegram zamieni zwykłe grupy z tego linku w supergrupy. Kontynuować?
Zestaw niedostępny.
Telegram zarchiwizował starsze zestawy, aby zwolnić miejsce na ten zestaw.
Nieprawidłowy link folderu.
Folder już nie istnieje. Odśwież i spróbuj ponownie.
Wybierz czaty lub co najmniej jeden typ czatu.
Folder się zmienił. Odśwież i spróbuj ponownie.
Można udostępniać tylko grupy i kanały z tego folderu.
Kółko / dwa palce: wybrany tryb · Shift: poziomo · Ctrl: zoom · przeciąganie: przesuwanie
Użyj + i numeru kierunkowego kraju: +34 (Hiszpania), +56 (Chile), +1 (USA/Kanada) itd.
Przechowuj historie
7 dni
30 dni
90 dni
1 rok
Usuń zaznaczone
Usuń według okresu…
Usuń według okresu
Ostatnia godzina
Ostatnie 24 godziny
Ostatnie 7 dni
Ostatnie 4 tygodnie
Cały okres
Między dwiema datami
Od
Do
Daty w formacie RRRR-MM-DD; oba dni są uwzględnione.
Usunąć wpisy z tego okresu? Zapisane pliki zostaną zachowane.
Usunąć całą historię?
""",
    'ru': """
1 история
Историй: {count}
Новых: {count}
Просмотров: {count}
{count} мин назад
{count} ч назад
только что
Ваши истории
Просмотрено
Скрытые истории
Нет активных историй.
Нет скрытых историй.
Скрыть истории
Показать истории
Скрыть истории {name}? Их можно снова увидеть в разделе «Скрытые истории».
Истории скрыты.
Истории снова видны.
Реакция
Убрать реакцию
Реакция отправлена.
Реакция убрана.
Ваша реакция: {emoji}
Ответить на историю {name}
Ответить лично…
Поделиться
Поделиться историей
История отправлена.
Ссылка скопирована.
Открыть
Зрители
Эту историю ещё никто не видел.
Просмотры: {views} · реакции: {reactions} · репосты: {forwards}
Реакции и просмотры
Опубликовано
Оставить в профиле
Оставлено в вашем профиле.
Убрано из вашего профиля.
Удалить историю
Удалить эту историю для всех?
История удалена.
Пожаловаться
Жалоба отправлена. Спасибо.
Добавьте комментарий для Telegram
Комментарий (необязательно)
Для историй нужна подключённая учётная запись Telegram.
Материал недоступен.
Пауза
Далее
Назад
Не удалось загрузить этот чат.
Во весь экран
Выйти из полноэкранного режима
История загрузок
HTML и JSON: оба в одном ZIP
Системный шрифт
В этой папке нет новых доступных чатов.
Запретить новым участникам присоединяться по этой ссылке?
Добавить папку и присоединиться к отмеченным чатам?
Общие папки поддерживают только явно выбранные чаты.
Удалить папку и покинуть отмеченные группы/каналы? Неотмеченные чаты сохранятся.
Можно поделиться только группами и каналами, в которые вы можете приглашать людей.
Присоединиться к отмеченным чатам и добавить их в папку?
Нет доступных рекомендаций.
Telegram преобразует обычные группы в этой ссылке в супергруппы. Продолжить?
Набор недоступен.
Telegram архивировал старые наборы, чтобы освободить место для этого набора.
Недопустимая ссылка на папку.
Папка больше не существует. Обновите и повторите попытку.
Выберите чаты или хотя бы один тип чатов.
Папка изменилась. Обновите и повторите попытку.
Можно поделиться только группами и каналами из этой папки.
Колёсико / два пальца: выбранный режим · Shift: горизонтально · Ctrl: масштаб · перетаскивание: перемещение
Укажите + и код страны: +34 (Испания), +56 (Чили), +1 (США/Канада) и т. д.
Хранить историю
7 дней
30 дней
90 дней
1 год
Удалить выбранные
Удалить за период…
Удалить за период
Последний час
Последние 24 часа
Последние 7 дней
Последние 4 недели
За всё время
Между двумя датами
С
По
Даты в формате ГГГГ-ММ-ДД; оба дня включаются.
Удалить записи за этот период? Сохранённые файлы останутся.
Удалить всю историю?
""",
    'uk': """
1 історія
Історій: {count}
Нових: {count}
Переглядів: {count}
{count} хв тому
{count} год тому
щойно
Ваші історії
Переглянуто
Приховані історії
Немає активних історій.
Немає прихованих історій.
Приховати історії
Показати історії
Приховати історії {name}? Їх можна знову побачити в розділі «Приховані історії».
Історії приховано.
Історії знову видимі.
Реакція
Прибрати реакцію
Реакцію надіслано.
Реакцію прибрано.
Ваша реакція: {emoji}
Відповісти на історію {name}
Відповісти особисто…
Поділитися
Поділитися історією
Історію надіслано.
Посилання скопійовано.
Відкрити
Глядачі
Цю історію ще ніхто не бачив.
Перегляди: {views} · реакції: {reactions} · поширення: {forwards}
Реакції та перегляди
Опубліковано
Залишити в профілі
Залишено у вашому профілі.
Прибрано з вашого профілю.
Видалити історію
Видалити цю історію для всіх?
Історію видалено.
Поскаржитися
Скаргу надіслано. Дякуємо.
Додайте коментар для Telegram
Коментар (необов’язково)
Для історій потрібен підключений обліковий запис Telegram.
Матеріал недоступний.
Пауза
Далі
Назад
Не вдалося завантажити цей чат.
На весь екран
Вийти з повноекранного режиму
Історія завантажень
HTML і JSON: обидва в одному ZIP
Системний шрифт
У цій папці немає нових доступних чатів.
Заборонити новим людям приєднуватися за цим посиланням?
Додати папку та приєднатися до позначених чатів?
Спільні папки підтримують лише явно вибрані чати.
Видалити папку та залишити позначені групи/канали? Непозначені чати буде збережено.
Можна ділитися лише групами й каналами, до яких ви можете запрошувати інших.
Приєднатися до позначених чатів і додати їх до папки?
Немає доступних рекомендацій.
Telegram перетворить звичайні групи в цьому посиланні на супергрупи. Продовжити?
Набір недоступний.
Telegram архівував старі набори, щоб звільнити місце для цього набору.
Недійсне посилання на папку.
Папки більше немає. Оновіть і спробуйте знову.
Виберіть чати або хоча б один тип чатів.
Папка змінилася. Оновіть і спробуйте знову.
Можна ділитися лише групами й каналами з цієї папки.
Коліщатко / два пальці: вибраний режим · Shift: горизонтально · Ctrl: масштаб · перетягування: переміщення
Вкажіть + і код країни: +34 (Іспанія), +56 (Чилі), +1 (США/Канада) тощо.
Зберігати історію
7 днів
30 днів
90 днів
1 рік
Видалити вибрані
Видалити за період…
Видалити за період
Остання година
Останні 24 години
Останні 7 днів
Останні 4 тижні
За весь час
Між двома датами
З
По
Дати у форматі РРРР-ММ-ДД; обидва дні включено.
Видалити записи за цей період? Збережені файли залишаться.
Видалити всю історію?
""",
    'be': """
1 гісторыя
Гісторый: {count}
Новых: {count}
Праглядаў: {count}
{count} хв таму
{count} гадз таму
толькі што
Вашы гісторыі
Прагледжана
Схаваныя гісторыі
Няма актыўных гісторый.
Няма схаваных гісторый.
Схаваць гісторыі
Паказаць гісторыі
Схаваць гісторыі {name}? Іх можна зноў убачыць у раздзеле «Схаваныя гісторыі».
Гісторыі схаваны.
Гісторыі зноў бачныя.
Рэакцыя
Прыбраць рэакцыю
Рэакцыя адпраўлена.
Рэакцыя прыбрана.
Ваша рэакцыя: {emoji}
Адказаць на гісторыю {name}
Адказаць асабіста…
Падзяліцца
Падзяліцца гісторыяй
Гісторыя адпраўлена.
Спасылка скапіравана.
Адкрыць
Гледачы
Гэту гісторыю яшчэ ніхто не бачыў.
Прагляды: {views} · рэакцыі: {reactions} · перасылкі: {forwards}
Рэакцыі і прагляды
Апублікавана
Пакінуць у профілі
Пакінута ў вашым профілі.
Прыбрана з вашага профілю.
Выдаліць гісторыю
Выдаліць гэту гісторыю для ўсіх?
Гісторыя выдалена.
Паскардзіцца
Скарга адпраўлена. Дзякуй.
Дадайце каментарый для Telegram
Каментарый (неабавязкова)
Для гісторый патрэбны падключаны ўліковы запіс Telegram.
Матэрыял недаступны.
Паўза
Далей
Назад
Не ўдалося загрузіць гэты чат.
На ўвесь экран
Выйсці з поўнаэкраннага рэжыму
Гісторыя спамповак
HTML і JSON: абодва ў адным ZIP
Сістэмны шрыфт
У гэтай папцы няма новых даступных чатаў.
Забараніць новым людзям далучацца па гэтай спасылцы?
Дадаць гэту тэчку і далучыцца да адзначаных чатаў?
Агульныя папкі падтрымліваюць толькі адкрытыя чаты.
Выдаліць тэчку і пакінуць пазначаныя групы/каналы? Неправераныя чаты будуць захаваны.
Абагульваць можна толькі групы і каналы, куды вы можаце запрасіць іншых.
Далучацца да адзначаных чатаў і дадаць іх у тэчку?
Няма прапаноў.
Telegram пераўтворыць асноўныя групы ў гэтай спасылцы ў супергрупы. Працягнуць?
Пакет недаступны.
Telegram заархіваваў старыя пакеты, каб вызваліць месца для гэтага пакета.
Няправільная спасылка на тэчку.
Тэчка больш не існуе. Абнавіце і паўтарыце спробу.
Выберыце чаты або хаця б адзін тып чатаў.
Тэчка зменена. Абнавіце і паўтарыце спробу.
Толькі групы і каналы ў гэтай папцы могуць быць агульнымі.
Кола / два пальцы: выбраны рэжым · Shift: гарызантальна · Ctrl: маштабаванне · перацягванне: перасоўванне
Пазначце + і код краіны: +34 (Іспанія), +56 (Чылі), +1 (ЗША/Канада) і г. д.
Захоўваць гісторыю
7 дзён
30 дзён
90 дзён
1 год
Выдаліць выбраныя
Выдаліць за перыяд…
Выдаліць за перыяд
Апошняя гадзіна
Апошнія 24 гадзіны
Апошнія 7 дзён
Апошнія 4 тыдні
За ўвесь час
Паміж дзвюма датамі
З
Па
Даты ў фармаце ГГГГ-ММ-ДД; абодва дні ўключаюцца.
Выдаліць запісы за гэты перыяд? Захаваныя файлы застануцца.
Выдаліць усю гісторыю?
""",
    'ro': """
1 poveste
{count} povești
{count} noi
{count} vizualizări
acum {count} min
acum {count} h
chiar acum
Poveștile tale
Văzută
Povești ascunse
Nicio poveste activă.
Nicio poveste ascunsă.
Ascunde poveștile
Arată poveștile
Ascunzi poveștile lui {name}? Le poți vedea din nou în Povești ascunse.
Poveștile au fost ascunse.
Poveștile sunt din nou vizibile.
Reacționează
Elimină reacția
Reacție trimisă.
Reacție eliminată.
Ai reacționat cu {emoji}
Răspunde la povestea lui {name}
Răspunde în privat…
Distribuie
Distribuie povestea
Poveste distribuită.
Link copiat.
Vezi
Spectatori
Nimeni nu a văzut încă această poveste.
{views} vizualizări · {reactions} reacții · {forwards} distribuiri
Reacții și vizualizări
Publicată
Păstrează în profil
Păstrată în profilul tău.
Eliminată din profilul tău.
Șterge povestea
Ștergi această poveste pentru toți?
Poveste ștearsă.
Raportează
Raport trimis. Mulțumim.
Adaugă un comentariu pentru Telegram
Comentariu (opțional)
Poveștile necesită un cont Telegram conectat.
Conținut indisponibil.
Pauză
Următoarea
Anterioara
Conversația nu a putut fi încărcată.
Ecran complet
Ieșire din ecran complet
Istoricul descărcărilor
HTML și JSON: ambele în același ZIP
Fontul sistemului
Nu există discuții noi accesibile în acest dosar.
Opriți alăturarea persoanelor noi prin acest link?
Adăugați acest dosar și participați la chat-urile verificate?
Dosarele partajate acceptă doar chat-uri explicite.
Ștergeți folderul și părăsiți grupurile/canalele bifate? Chaturile nebifate vor fi păstrate.
Pot fi partajate numai grupurile și canalele la care îi puteți invita pe alții.
Alăturați-vă chat-urilor verificate și adăugați-le în dosar?
Nu există sugestii disponibile.
Telegram va converti grupurile de bază din această legătură în supergrupuri. Continua?
Pachetul nu este disponibil.
Telegram a arhivat pachete mai vechi pentru a face loc acestui pachet.
Link pentru folder nevalid.
Folderul nu mai există. Actualizați și încercați din nou.
Alegeți chat-uri sau cel puțin un tip de chat.
Folder schimbat. Actualizați și încercați din nou.
Numai grupurile și canalele din acest dosar pot fi partajate.
Roată / două degete: modul selectat · Shift: orizontal · Ctrl: zoom · trage: mutare
Folosește + și prefixul țării: +34 (Spania), +56 (Chile), +1 (SUA/Canada) etc.
Păstrează istoricele
7 zile
30 de zile
90 de zile
1 an
Șterge selectate
Șterge după perioadă…
Șterge după perioadă
Ultima oră
Ultimele 24 de ore
Ultimele 7 zile
Ultimele 4 săptămâni
Tot timpul
Între două date
De la
Până la
Date ca AAAA-LL-ZZ; ambele zile sunt incluse.
Ștergi intrările din această perioadă? Fișierele salvate se păstrează.
Ștergi tot istoricul?
""",
    'el': """
1 ιστορία
{count} ιστορίες
{count} νέες
{count} προβολές
πριν από {count} λεπ.
πριν από {count} ώρ.
μόλις τώρα
Οι ιστορίες σας
Προβλήθηκε
Κρυφές ιστορίες
Δεν υπάρχουν ενεργές ιστορίες.
Δεν υπάρχουν κρυφές ιστορίες.
Απόκρυψη ιστοριών
Εμφάνιση ιστοριών
Απόκρυψη των ιστοριών του χρήστη {name}; Μπορείτε να τις δείτε ξανά στις Κρυφές ιστορίες.
Οι ιστορίες αποκρύφτηκαν.
Οι ιστορίες εμφανίζονται ξανά.
Αντίδραση
Αφαίρεση αντίδρασης
Η αντίδραση στάλθηκε.
Η αντίδραση αφαιρέθηκε.
Αντιδράσατε με {emoji}
Απάντηση στην ιστορία του χρήστη {name}
Ιδιωτική απάντηση…
Κοινοποίηση
Κοινοποίηση ιστορίας
Η ιστορία κοινοποιήθηκε.
Ο σύνδεσμος αντιγράφηκε.
Προβολή
Θεατές
Κανείς δεν έχει δει ακόμη αυτή την ιστορία.
{views} προβολές · {reactions} αντιδράσεις · {forwards} κοινοποιήσεις
Αντιδράσεις και προβολές
Δημοσιεύτηκε
Διατήρηση στο προφίλ
Διατηρείται στο προφίλ σας.
Αφαιρέθηκε από το προφίλ σας.
Διαγραφή ιστορίας
Διαγραφή αυτής της ιστορίας για όλους;
Η ιστορία διαγράφηκε.
Αναφορά
Η αναφορά στάλθηκε. Ευχαριστούμε.
Προσθέστε ένα σχόλιο για το Telegram
Σχόλιο (προαιρετικό)
Οι ιστορίες χρειάζονται συνδεδεμένο λογαριασμό Telegram.
Το περιεχόμενο δεν είναι διαθέσιμο.
Παύση
Επόμενη
Προηγούμενη
Δεν ήταν δυνατή η φόρτωση αυτής της συνομιλίας.
Πλήρης οθόνη
Έξοδος από πλήρη οθόνη
Ιστορικό λήψεων
HTML και JSON: και τα δύο στο ίδιο ZIP
Γραμματοσειρά συστήματος
Δεν υπάρχουν νέες προσβάσιμες συνομιλίες σε αυτόν τον φάκελο.
Να μην μπορούν πλέον νέα άτομα να συμμετέχουν μέσω αυτού του συνδέσμου;
Προσθήκη αυτού του φακέλου και συμμετοχή στις επιλεγμένες συνομιλίες;
Οι κοινόχρηστοι φάκελοι υποστηρίζουν μόνο συνομιλίες που έχουν προστεθεί ρητά.
Διαγραφή του φακέλου και αποχώρηση από τις επιλεγμένες ομάδες/κανάλια; Οι μη επιλεγμένες συνομιλίες θα διατηρηθούν.
Μπορείτε να κοινοποιήσετε μόνο ομάδες και κανάλια στα οποία μπορείτε να προσκαλέσετε άλλους.
Συμμετοχή στις επιλεγμένες συνομιλίες και προσθήκη τους στον φάκελο;
Δεν υπάρχουν διαθέσιμες προτάσεις.
Το Telegram θα μετατρέψει τις βασικές ομάδες αυτού του συνδέσμου σε υπερομάδες. Συνέχεια;
Το πακέτο δεν είναι διαθέσιμο.
Το Telegram αρχειοθέτησε παλαιότερα πακέτα για να κάνει χώρο σε αυτό το πακέτο.
Μη έγκυρος σύνδεσμος φακέλου.
Ο φάκελος δεν υπάρχει πλέον. Ανανεώστε και δοκιμάστε ξανά.
Επιλέξτε συνομιλίες ή τουλάχιστον έναν τύπο συνομιλίας.
Ο φάκελος άλλαξε. Ανανεώστε και δοκιμάστε ξανά.
Μπορούν να κοινοποιηθούν μόνο ομάδες και κανάλια αυτού του φακέλου.
Τροχός / δύο δάχτυλα: επιλεγμένη λειτουργία · Shift: οριζόντια · Ctrl: ζουμ · σύρσιμο: μετακίνηση
Χρησιμοποιήστε + και τον κωδικό χώρας: +34 (Ισπανία), +56 (Χιλή), +1 (ΗΠΑ/Καναδάς) κ.λπ.
Διατήρηση ιστορικών
7 ημέρες
30 ημέρες
90 ημέρες
1 έτος
Διαγραφή επιλεγμένων
Διαγραφή ανά περίοδο…
Διαγραφή ανά περίοδο
Τελευταία ώρα
Τελευταίες 24 ώρες
Τελευταίες 7 ημέρες
Τελευταίες 4 εβδομάδες
Όλα
Μεταξύ δύο ημερομηνιών
Από
Έως
Ημερομηνίες ως ΕΕΕΕ-ΜΜ-ΗΗ· περιλαμβάνονται και οι δύο ημέρες.
Διαγραφή των εγγραφών αυτής της περιόδου; Τα αποθηκευμένα αρχεία διατηρούνται.
Διαγραφή όλου του ιστορικού;
""",
    'he': """
סיפור אחד
{count} סיפורים
{count} חדשים
{count} צפיות
לפני {count} דק׳
לפני {count} שע׳
עכשיו
הסיפורים שלך
נצפה
סיפורים מוסתרים
אין סיפורים פעילים.
אין סיפורים מוסתרים.
הסתרת סיפורים
הצגת סיפורים
להסתיר את הסיפורים של {name}? אפשר לראות אותם שוב בסיפורים מוסתרים.
הסיפורים הוסתרו.
הסיפורים מוצגים שוב.
הגבה
הסרת הגבה
ההגבה נשלחה.
ההגבה הוסרה.
הגבת {emoji}
תשובה לסיפור של {name}
תשובה פרטית…
שיתוף
שיתוף סיפור
הסיפור שותף.
הקישור הועתק.
הצגה
צופים
עדיין אף אחד לא צפה בסיפור הזה.
{views} צפיות · {reactions} הגבות · {forwards} שיתופים
הגבות וצפיות
פורסם
שמירה בפרופיל
נשמר בפרופיל שלך.
הוסר מהפרופיל שלך.
מחיקת סיפור
למחוק את הסיפור הזה לכולם?
הסיפור נמחק.
דיווח
הדיווח נשלח. תודה.
הוספת הערה ל-Telegram
הערה (לא חובה)
סיפורים דורשים חשבון Telegram מחובר.
התוכן אינו זמין.
השהיה
הבא
הקודם
לא ניתן לטעון את הצ׳אט הזה.
מסך מלא
יציאה ממסך מלא
היסטוריית הורדות
HTML ו-JSON: שניהם באותו ZIP
גופן המערכת
אין בתיקייה זו צ'אטים נגישים חדשים.
למנוע מאנשים חדשים להצטרף דרך הקישור הזה?
להוסיף תיקייה זו ולהצטרף לצ'אטים המסומנים?
תיקיות משותפות תומכות בצ'אטים מפורשים בלבד.
למחוק את התיקיה ולעזוב את הקבוצות/ערוצים המסומנים? צ'אטים לא מסומנים יישמרו.
ניתן לשתף רק קבוצות וערוצים שאתה יכול להזמין אחרים אליהם.
להצטרף לצ'אטים שנבדקו ולהוסיף אותם לתיקיה?
אין הצעות זמינות.
Telegram ימיר קבוצות בסיסיות בקישור הזה לקבוצות על. לְהַמשִׁיך?
חבילה לא זמינה.
Telegram ארכיון חבילות ישנות יותר כדי לפנות מקום לחבילה הזו.
קישור תיקיה לא חוקי.
התיקיה כבר לא קיימת. רענן ונסה שוב.
בחר צ'אטים או סוג צ'אט אחד לפחות.
התיקייה השתנתה. רענן ונסה שוב.
ניתן לשתף רק קבוצות וערוצים בתיקייה זו.
גלגל / שתי אצבעות: מצב נבחר · Shift: אופקי · Ctrl: זום · גרירה: הזז
יש להשתמש ב־+ ובקידומת המדינה: ‎+34 (ספרד), ‎+56 (צ׳ילה), ‎+1 (ארה״ב/קנדה) וכו׳.
שמירת היסטוריות
7 ימים
30 ימים
90 ימים
שנה
מחיקת הנבחרים
מחיקה לפי תקופה…
מחיקה לפי תקופה
השעה האחרונה
24 השעות האחרונות
7 הימים האחרונים
4 השבועות האחרונים
כל הזמן
בין שני תאריכים
מ־
עד
תאריכים בתבנית YYYY-MM-DD; שני הימים כלולים.
למחוק את הרשומות של תקופה זו? קבצים שנשמרו יישארו.
למחוק את כל ההיסטוריה?
""",
    'ar': """
قصة واحدة
القصص: {count}
جديدة: {count}
المشاهدات: {count}
منذ {count} د
منذ {count} س
الآن
قصصك
شوهدت
القصص المخفية
لا توجد قصص نشطة.
لا توجد قصص مخفية.
إخفاء القصص
إظهار القصص
هل تريد إخفاء قصص {name}؟ يمكنك رؤيتها مجددًا في القصص المخفية.
تم إخفاء القصص.
أصبحت القصص ظاهرة مجددًا.
تفاعل
إزالة التفاعل
تم إرسال التفاعل.
تمت إزالة التفاعل.
تفاعلت بـ {emoji}
الرد على قصة {name}
رد خاص…
مشاركة
مشاركة القصة
تمت مشاركة القصة.
تم نسخ الرابط.
عرض
المشاهدون
لم يشاهد أحد هذه القصة بعد.
المشاهدات: {views} · التفاعلات: {reactions} · المشاركات: {forwards}
التفاعلات والمشاهدات
تاريخ النشر
الإبقاء في الملف الشخصي
ستبقى في ملفك الشخصي.
أُزيلت من ملفك الشخصي.
حذف القصة
هل تريد حذف هذه القصة للجميع؟
تم حذف القصة.
إبلاغ
تم إرسال البلاغ. شكرًا لك.
أضف تعليقًا إلى تيليجرام
تعليق (اختياري)
تحتاج القصص إلى حساب تيليجرام متصل.
المحتوى غير متاح.
إيقاف مؤقت
التالي
السابق
تعذّر تحميل هذه المحادثة.
ملء الشاشة
الخروج من ملء الشاشة
سجل التنزيلات
HTML وJSON: كلاهما في ملف ZIP نفسه
خط النظام
لا توجد محادثات جديدة يمكن الوصول إليها في هذا المجلد.
هل تريد منع الأشخاص الجدد من الانضمام عبر هذا الرابط؟
إضافة هذا المجلد والانضمام إلى الدردشات المحددة؟
تدعم المجلدات المشتركة الدردشات الصريحة فقط.
هل تريد حذف المجلد وترك المجموعات/القنوات المحددة؟ سيتم الاحتفاظ بالمحادثات التي لم يتم التحقق منها.
يمكن فقط مشاركة المجموعات والقنوات التي يمكنك دعوة الآخرين إليها.
الانضمام إلى الدردشات المحددة وإضافتها إلى المجلد؟
لا توجد اقتراحات متاحة.
سيقوم Telegram بتحويل المجموعات الأساسية في هذا الارتباط إلى مجموعات فائقة. يكمل؟
الحزمة غير متوفرة.
قام Telegram بأرشفة الحزم القديمة لإفساح المجال لهذه الحزمة.
رابط المجلد غير صالح.
المجلد لم يعد موجودا. قم بالتحديث وحاول مرة أخرى.
اختر الدردشات أو نوع دردشة واحد على الأقل.
تم تغيير المجلد. قم بالتحديث وحاول مرة أخرى.
يمكن مشاركة المجموعات والقنوات الموجودة في هذا المجلد فقط.
العجلة / إصبعين: الوضع المحدد · Shift: أفقي · Ctrl: تكبير · السحب: تحرك
استخدم + ورمز الاتصال لبلدك: ‎+34 (إسبانيا)، ‎+56 (تشيلي)، ‎+1 (الولايات المتحدة/كندا)، إلخ.
الاحتفاظ بالسجلات
7 أيام
30 يومًا
90 يومًا
سنة واحدة
حذف المحدد
حذف حسب الفترة…
حذف حسب الفترة
آخر ساعة
آخر 24 ساعة
آخر 7 أيام
آخر 4 أسابيع
كل الوقت
بين تاريخين
من
إلى
التواريخ بصيغة YYYY-MM-DD؛ يُضمَّن اليومان.
حذف إدخالات هذه الفترة؟ تُحفظ الملفات المحفوظة.
حذف السجل بالكامل؟
""",
    'ur': """
1 کہانی
{count} کہانیاں
{count} نئی
{count} مناظر
{count} منٹ پہلے
{count} گھنٹے پہلے
ابھی
آپ کی کہانیاں
دیکھی گئی
چھپی ہوئی کہانیاں
کوئی فعال کہانی نہیں۔
کوئی چھپی ہوئی کہانی نہیں۔
کہانیاں چھپائیں
کہانیاں دکھائیں
{name} کی کہانیاں چھپائیں؟ آپ انہیں چھپی ہوئی کہانیوں میں دوبارہ دیکھ سکتے ہیں۔
کہانیاں چھپا دی گئیں۔
کہانیاں دوبارہ دکھائی دے رہی ہیں۔
ردعمل دیں
ردعمل ہٹائیں
ردعمل بھیج دیا گیا۔
ردعمل ہٹا دیا گیا۔
آپ نے {emoji} سے ردعمل دیا
{name} کی کہانی کا جواب دیں
نجی جواب دیں…
شیئر کریں
کہانی شیئر کریں
کہانی شیئر ہو گئی۔
لنک کاپی ہو گیا۔
دیکھیں
دیکھنے والے
ابھی تک کسی نے یہ کہانی نہیں دیکھی۔
{views} مناظر · {reactions} ردعمل · {forwards} شیئر
ردعمل اور مناظر
شائع شدہ
پروفائل پر رکھیں
آپ کی پروفائل پر رکھی گئی۔
آپ کی پروفائل سے ہٹا دی گئی۔
کہانی حذف کریں
یہ کہانی سب کے لیے حذف کریں؟
کہانی حذف ہو گئی۔
رپورٹ کریں
رپورٹ بھیج دی گئی۔ شکریہ۔
ٹیلی گرام کے لیے تبصرہ شامل کریں
تبصرہ (اختیاری)
کہانیوں کے لیے منسلک ٹیلی گرام اکاؤنٹ درکار ہے۔
مواد دستیاب نہیں۔
روکیں
اگلی
پچھلی
یہ چیٹ لوڈ نہیں ہو سکی۔
پوری اسکرین
پوری اسکرین سے باہر نکلیں
ڈاؤن لوڈ کی تاریخ
HTML اور JSON: دونوں ایک ہی ZIP میں
سسٹم فونٹ
اس فولڈر میں کوئی نئی قابل رسائی چیٹس نہیں۔
اس لنک کے ذریعے نئے لوگوں کو شامل ہونے سے روکیں؟
اس فولڈر کو شامل کریں اور چیک شدہ چیٹس میں شامل ہوں؟
مشترکہ فولڈرز صرف واضح چیٹس کو سپورٹ کرتے ہیں۔
فولڈر کو حذف کریں اور چیک شدہ گروپس/چینلز کو چھوڑ دیں؟ غیر چیک شدہ چیٹس رکھے جائیں گے۔
صرف ان گروپس اور چینلز کا اشتراک کیا جا سکتا ہے جن میں آپ دوسروں کو مدعو کر سکتے ہیں۔
چیک شدہ چیٹس میں شامل ہوں اور انہیں فولڈر میں شامل کریں؟
کوئی تجاویز دستیاب نہیں ہیں۔
Telegram اس لنک میں بنیادی گروپس کو سپر گروپس میں تبدیل کر دے گا۔ جاری رکھیں؟
پیک دستیاب نہیں ہے۔
اس پیک کے لیے جگہ بنانے کے لیے Telegram نے پرانے پیک کو محفوظ کیا۔
فولڈر کا غلط لنک۔
فولڈر اب موجود نہیں ہے۔ ریفریش کریں اور دوبارہ کوشش کریں۔
چیٹس یا کم از کم ایک چیٹ کی قسم کا انتخاب کریں۔
فولڈر بدل گیا۔ ریفریش کریں اور دوبارہ کوشش کریں۔
اس فولڈر میں صرف گروپس اور چینلز کا اشتراک کیا جا سکتا ہے۔
وہیل / دو انگلیاں: منتخب موڈ · شفٹ: افقی · Ctrl: زوم · گھسیٹیں: منتقل
+ اور اپنے ملک کا کوڈ لکھیں: ‎+34 (اسپین)، ‎+56 (چلی)، ‎+1 (امریکا/کینیڈا) وغیرہ۔
ہسٹریاں محفوظ رکھیں
7 دن
30 دن
90 دن
1 سال
منتخب حذف کریں
مدت کے لحاظ سے حذف کریں…
مدت کے لحاظ سے حذف کریں
پچھلا گھنٹہ
پچھلے 24 گھنٹے
پچھلے 7 دن
پچھلے 4 ہفتے
تمام وقت
دو تاریخوں کے درمیان
سے
تک
تاریخیں YYYY-MM-DD کی شکل میں؛ دونوں دن شامل ہیں۔
اس مدت کے اندراجات حذف کریں؟ محفوظ فائلیں برقرار رہیں گی۔
پوری ہسٹری حذف کریں؟
""",
    'hi': """
1 कहानी
{count} कहानियाँ
{count} नई
{count} व्यू
{count} मिनट पहले
{count} घंटे पहले
अभी
आपकी कहानियाँ
देखी गई
छिपी कहानियाँ
कोई सक्रिय कहानी नहीं।
कोई छिपी कहानी नहीं।
कहानियाँ छिपाएँ
कहानियाँ दिखाएँ
{name} की कहानियाँ छिपाएँ? आप उन्हें छिपी कहानियों में फिर से देख सकते हैं।
कहानियाँ छिपा दी गईं।
कहानियाँ फिर से दिख रही हैं।
प्रतिक्रिया दें
प्रतिक्रिया हटाएँ
प्रतिक्रिया भेजी गई।
प्रतिक्रिया हटाई गई।
आपने {emoji} से प्रतिक्रिया दी
{name} की कहानी का जवाब दें
निजी जवाब दें…
शेयर करें
कहानी शेयर करें
कहानी शेयर की गई।
लिंक कॉपी किया गया।
देखें
दर्शक
अभी तक किसी ने यह कहानी नहीं देखी।
{views} व्यू · {reactions} प्रतिक्रियाएँ · {forwards} शेयर
प्रतिक्रियाएँ और व्यू
प्रकाशित
प्रोफ़ाइल पर रखें
आपकी प्रोफ़ाइल पर रखी गई।
आपकी प्रोफ़ाइल से हटाई गई।
कहानी हटाएँ
यह कहानी सभी के लिए हटाएँ?
कहानी हटा दी गई।
रिपोर्ट करें
रिपोर्ट भेजी गई। धन्यवाद।
Telegram के लिए टिप्पणी जोड़ें
टिप्पणी (वैकल्पिक)
कहानियों के लिए जुड़ा हुआ Telegram खाता चाहिए।
सामग्री उपलब्ध नहीं है।
रोकें
अगली
पिछली
यह चैट लोड नहीं हो सकी।
पूर्ण स्क्रीन
पूर्ण स्क्रीन से बाहर निकलें
डाउनलोड इतिहास
HTML और JSON: दोनों एक ही ZIP में
सिस्टम फ़ॉन्ट
इस फ़ोल्डर में कोई नई पहुंच योग्य चैट नहीं है।
इस लिंक के माध्यम से नए लोगों को जुड़ने से रोकें?
इस फ़ोल्डर को जोड़ें और चेक की गई चैट में शामिल हों?
साझा फ़ोल्डर केवल स्पष्ट चैट का समर्थन करते हैं।
फ़ोल्डर हटाएं और चेक किए गए समूहों/चैनलों को छोड़ दें? अनियंत्रित चैट रखी जाएंगी.
केवल वे समूह और चैनल ही साझा किए जा सकते हैं जिनमें आप दूसरों को आमंत्रित कर सकते हैं।
चेक की गई चैट से जुड़ें और उन्हें फ़ोल्डर में जोड़ें?
कोई सुझाव उपलब्ध नहीं है।
Telegram इस लिंक में बुनियादी समूहों को सुपरग्रुप में बदल देगा। जारी रखना?
पैक अनुपलब्ध है।
Telegram ने इस पैक के लिए जगह बनाने के लिए पुराने पैक को संग्रहीत किया।
अमान्य फ़ोल्डर लिंक।
फ़ोल्डर अब मौजूद नहीं है। ताज़ा करें और पुनः प्रयास करें.
चैट या कम से कम एक चैट प्रकार चुनें।
फ़ोल्डर बदल गया। ताज़ा करें और पुनः प्रयास करें.
इस फ़ोल्डर में केवल समूह और चैनल ही साझा किए जा सकते हैं।
पहिया / दो उंगलियां: चयनित मोड · शिफ्ट: क्षैतिज · Ctrl: ज़ूम · खींचें: स्थानांतरित करें
+ और अपने देश का कोड लिखें: +34 (स्पेन), +56 (चिली), +1 (अमेरिका/कनाडा) आदि।
इतिहास रखें
7 दिन
30 दिन
90 दिन
1 वर्ष
चयनित हटाएँ
अवधि के अनुसार हटाएँ…
अवधि के अनुसार हटाएँ
पिछला घंटा
पिछले 24 घंटे
पिछले 7 दिन
पिछले 4 सप्ताह
पूरा समय
दो तारीखों के बीच
से
तक
तारीखें YYYY-MM-DD रूप में; दोनों दिन शामिल हैं।
इस अवधि की प्रविष्टियाँ हटाएँ? सहेजी गई फ़ाइलें बनी रहेंगी।
पूरा इतिहास हटाएँ?
""",
    'bn': """
১টি গল্প
{count}টি গল্প
{count}টি নতুন
{count} বার দেখা হয়েছে
{count} মিনিট আগে
{count} ঘণ্টা আগে
এইমাত্র
আপনার গল্প
দেখা হয়েছে
লুকানো গল্প
কোনো সক্রিয় গল্প নেই।
কোনো লুকানো গল্প নেই।
গল্প লুকান
গল্প দেখান
{name}-এর গল্প লুকাবেন? লুকানো গল্পে আবার দেখতে পারবেন।
গল্প লুকানো হয়েছে।
গল্প আবার দেখা যাচ্ছে।
প্রতিক্রিয়া দিন
প্রতিক্রিয়া সরান
প্রতিক্রিয়া পাঠানো হয়েছে।
প্রতিক্রিয়া সরানো হয়েছে।
আপনি {emoji} দিয়ে প্রতিক্রিয়া দিয়েছেন
{name}-এর গল্পের উত্তর দিন
ব্যক্তিগতভাবে উত্তর দিন…
শেয়ার করুন
গল্প শেয়ার করুন
গল্প শেয়ার করা হয়েছে।
লিঙ্ক কপি করা হয়েছে।
দেখুন
দর্শক
এখনও কেউ এই গল্প দেখেনি।
{views} বার দেখা · {reactions}টি প্রতিক্রিয়া · {forwards} বার শেয়ার
প্রতিক্রিয়া ও দেখা
প্রকাশিত
প্রোফাইলে রাখুন
আপনার প্রোফাইলে রাখা হয়েছে।
আপনার প্রোফাইল থেকে সরানো হয়েছে।
গল্প মুছুন
সবার জন্য এই গল্প মুছবেন?
গল্প মুছে ফেলা হয়েছে।
রিপোর্ট করুন
রিপোর্ট পাঠানো হয়েছে। ধন্যবাদ।
Telegram-এর জন্য একটি মন্তব্য যোগ করুন
মন্তব্য (ঐচ্ছিক)
গল্পের জন্য সংযুক্ত Telegram অ্যাকাউন্ট প্রয়োজন।
বিষয়বস্তু উপলভ্য নয়।
থামান
পরবর্তী
পূর্ববর্তী
এই চ্যাট লোড করা যায়নি।
পূর্ণ স্ক্রিন
পূর্ণ স্ক্রিন থেকে বেরিয়ে আসুন
ডাউনলোডের ইতিহাস
HTML ও JSON: দুটোই একই ZIP-এ
সিস্টেম ফন্ট
এই ফোল্ডারে কোন নতুন অ্যাক্সেসযোগ্য চ্যাট নেই।
এই লিঙ্কের মাধ্যমে নতুন লোকেদের যোগদান করা বন্ধ করবেন?
এই ফোল্ডারটি যোগ করুন এবং চেক করা চ্যাটে যোগদান করবেন?
ভাগ করা ফোল্ডার শুধুমাত্র স্পষ্ট চ্যাট সমর্থন করে.
ফোল্ডার মুছুন এবং চেক করা গ্রুপ/চ্যানেল ত্যাগ করবেন? আনচেক করা চ্যাট রাখা হবে.
আপনি অন্যদের আমন্ত্রণ জানাতে পারেন শুধুমাত্র গ্রুপ এবং চ্যানেল শেয়ার করা যাবে.
চেক করা চ্যাটে যোগ দিন এবং সেগুলিকে ফোল্ডারে যুক্ত করবেন?
কোন পরামর্শ উপলব্ধ.
Telegram এই লিঙ্কের মৌলিক গ্রুপগুলোকে সুপারগ্রুপে রূপান্তর করবে। চালিয়ে যান?
প্যাক অনুপলব্ধ.
Telegram এই প্যাকের জন্য জায়গা তৈরি করতে পুরানো প্যাকগুলি সংরক্ষণাগারভুক্ত করেছে।
অবৈধ ফোল্ডার লিঙ্ক.
ফোল্ডার আর নেই। রিফ্রেশ করে আবার চেষ্টা করুন।
চ্যাট বা অন্তত একটি চ্যাট প্রকার চয়ন করুন.
ফোল্ডার পরিবর্তিত হয়েছে। রিফ্রেশ করে আবার চেষ্টা করুন।
এই ফোল্ডারে শুধুমাত্র গ্রুপ এবং চ্যানেল শেয়ার করা যাবে.
চাকা / দুই আঙ্গুল: নির্বাচিত মোড · শিফট: অনুভূমিক · Ctrl: জুম · টেনে আনুন: সরান
+ ও আপনার দেশের কোড ব্যবহার করুন: +34 (স্পেন), +56 (চিলি), +1 (যুক্তরাষ্ট্র/কানাডা) ইত্যাদি।
ইতিহাস রাখুন
৭ দিন
৩০ দিন
৯০ দিন
১ বছর
নির্বাচিতগুলো মুছুন
সময়কাল অনুযায়ী মুছুন…
সময়কাল অনুযায়ী মুছুন
শেষ এক ঘণ্টা
শেষ ২৪ ঘণ্টা
শেষ ৭ দিন
শেষ ৪ সপ্তাহ
সব সময়
দুটি তারিখের মধ্যে
থেকে
পর্যন্ত
তারিখ YYYY-MM-DD আকারে; দুটি দিনই অন্তর্ভুক্ত।
এই সময়কালের এন্ট্রিগুলো মুছবেন? সংরক্ষিত ফাইল থেকে যাবে।
পুরো ইতিহাস মুছবেন?
""",
    'th': """
1 เรื่องราว
{count} เรื่องราว
ใหม่ {count}
ดู {count} ครั้ง
{count} นาทีที่แล้ว
{count} ชม. ที่แล้ว
เมื่อสักครู่
เรื่องราวของคุณ
ดูแล้ว
เรื่องราวที่ซ่อนไว้
ไม่มีเรื่องราวที่ใช้งานอยู่
ไม่มีเรื่องราวที่ซ่อนไว้
ซ่อนเรื่องราว
แสดงเรื่องราว
ซ่อนเรื่องราวของ {name} หรือไม่ คุณดูได้อีกครั้งในเรื่องราวที่ซ่อนไว้
ซ่อนเรื่องราวแล้ว
แสดงเรื่องราวอีกครั้งแล้ว
แสดงความรู้สึก
ลบความรู้สึก
ส่งความรู้สึกแล้ว
ลบความรู้สึกแล้ว
คุณแสดงความรู้สึก {emoji}
ตอบกลับเรื่องราวของ {name}
ตอบกลับแบบส่วนตัว…
แชร์
แชร์เรื่องราว
แชร์เรื่องราวแล้ว
คัดลอกลิงก์แล้ว
ดู
ผู้ชม
ยังไม่มีใครดูเรื่องราวนี้
ดู {views} ครั้ง · ความรู้สึก {reactions} · แชร์ {forwards} ครั้ง
ความรู้สึกและการดู
โพสต์เมื่อ
เก็บไว้ในโปรไฟล์
เก็บไว้ในโปรไฟล์ของคุณแล้ว
นำออกจากโปรไฟล์ของคุณแล้ว
ลบเรื่องราว
ลบเรื่องราวนี้สำหรับทุกคนหรือไม่
ลบเรื่องราวแล้ว
รายงาน
ส่งรายงานแล้ว ขอบคุณ
เพิ่มความคิดเห็นสำหรับ Telegram
ความคิดเห็น (ไม่บังคับ)
เรื่องราวต้องใช้บัญชี Telegram ที่เชื่อมต่ออยู่
เนื้อหาไม่พร้อมใช้งาน
หยุดชั่วคราว
ถัดไป
ก่อนหน้า
โหลดแชตนี้ไม่ได้
เต็มหน้าจอ
ออกจากโหมดเต็มหน้าจอ
ประวัติการดาวน์โหลด
HTML และ JSON: ทั้งสองแบบใน ZIP เดียวกัน
แบบอักษรของระบบ
ไม่มีการสนทนาใหม่ที่สามารถเข้าถึงได้ในโฟลเดอร์นี้
หยุดคนใหม่ไม่ให้เข้าร่วมผ่านลิงก์นี้ใช่ไหม
เพิ่มโฟลเดอร์นี้และเข้าร่วมการแชทที่เลือกไว้?
โฟลเดอร์ที่ใช้ร่วมกันรองรับเฉพาะการแชทที่ชัดเจนเท่านั้น
ลบโฟลเดอร์และปล่อยกลุ่ม/ช่องที่เลือกไว้ไว้ใช่หรือไม่ แชทที่ไม่ได้เลือกจะถูกเก็บไว้
เฉพาะกลุ่มและช่องที่คุณสามารถเชิญผู้อื่นให้แชร์ได้
เข้าร่วมแชทที่เลือกและเพิ่มลงในโฟลเดอร์?
ไม่มีข้อเสนอแนะ
Telegram จะแปลงกลุ่มพื้นฐานในลิงก์นี้เป็นกลุ่มซุปเปอร์ ดำเนินการต่อ?
แพ็กไม่พร้อมใช้งาน
Telegram เก็บถาวรแพ็กเก่าเพื่อให้มีที่ว่างสำหรับแพ็กนี้
ลิงก์โฟลเดอร์ไม่ถูกต้อง
ไม่มีโฟลเดอร์อีกต่อไป รีเฟรชแล้วลองอีกครั้ง
เลือกแชทหรืออย่างน้อยหนึ่งประเภทแชท
โฟลเดอร์ถูกเปลี่ยน รีเฟรชแล้วลองอีกครั้ง
สามารถแชร์ได้เฉพาะกลุ่มและช่องในโฟลเดอร์นี้
วงล้อ / สองนิ้ว: โหมดที่เลือก · Shift: แนวนอน · Ctrl: ซูม · ลาก: ย้าย
ใส่ + และรหัสประเทศ: +34 (สเปน), +56 (ชิลี), +1 (สหรัฐฯ/แคนาดา) เป็นต้น
เก็บประวัติ
7 วัน
30 วัน
90 วัน
1 ปี
ลบรายการที่เลือก
ลบตามช่วงเวลา…
ลบตามช่วงเวลา
ชั่วโมงที่ผ่านมา
24 ชั่วโมงที่ผ่านมา
7 วันที่ผ่านมา
4 สัปดาห์ที่ผ่านมา
ทั้งหมด
ระหว่างสองวันที่
ตั้งแต่
ถึง
วันที่ในรูปแบบ YYYY-MM-DD; รวมทั้งสองวัน
ลบรายการในช่วงเวลานี้หรือไม่? ไฟล์ที่บันทึกไว้จะยังอยู่
ลบประวัติทั้งหมดหรือไม่?
""",
    'vi': """
1 truyện
{count} truyện
{count} mới
{count} lượt xem
{count} phút trước
{count} giờ trước
vừa xong
Truyện của bạn
Đã xem
Truyện đã ẩn
Không có truyện nào đang hoạt động.
Không có truyện nào bị ẩn.
Ẩn truyện
Hiện truyện
Ẩn truyện của {name}? Bạn có thể xem lại trong Truyện đã ẩn.
Đã ẩn truyện.
Truyện đã hiện lại.
Bày tỏ cảm xúc
Gỡ cảm xúc
Đã gửi cảm xúc.
Đã gỡ cảm xúc.
Bạn đã bày tỏ {emoji}
Trả lời truyện của {name}
Trả lời riêng…
Chia sẻ
Chia sẻ truyện
Đã chia sẻ truyện.
Đã sao chép liên kết.
Xem
Người xem
Chưa có ai xem truyện này.
{views} lượt xem · {reactions} cảm xúc · {forwards} lượt chia sẻ
Cảm xúc và lượt xem
Đã đăng
Giữ trên hồ sơ
Đã giữ trên hồ sơ của bạn.
Đã gỡ khỏi hồ sơ của bạn.
Xóa truyện
Xóa truyện này với mọi người?
Đã xóa truyện.
Báo cáo
Đã gửi báo cáo. Cảm ơn bạn.
Thêm nhận xét cho Telegram
Nhận xét (không bắt buộc)
Truyện cần một tài khoản Telegram đã kết nối.
Nội dung không khả dụng.
Tạm dừng
Tiếp
Trước
Không thể tải cuộc trò chuyện này.
Toàn màn hình
Thoát toàn màn hình
Lịch sử tải xuống
HTML và JSON: cả hai trong cùng một tệp ZIP
Phông chữ hệ thống
Không có cuộc trò chuyện mới nào có thể truy cập được trong thư mục này.
Ngăn người mới tham gia qua liên kết này?
Thêm thư mục này và tham gia các cuộc trò chuyện đã kiểm tra?
Thư mục được chia sẻ chỉ hỗ trợ các cuộc trò chuyện rõ ràng.
Xóa thư mục và rời khỏi các nhóm/kênh đã chọn? Các cuộc trò chuyện không được kiểm tra sẽ được giữ lại.
Chỉ các nhóm và kênh bạn có thể mời người khác tham gia mới có thể được chia sẻ.
Tham gia các cuộc trò chuyện đã chọn và thêm chúng vào thư mục?
Không có đề xuất nào.
Telegram sẽ chuyển đổi các nhóm cơ bản trong liên kết này thành siêu nhóm. Tiếp tục?
Gói không có sẵn.
Telegram đã lưu trữ các gói cũ hơn để nhường chỗ cho gói này.
Liên kết thư mục không hợp lệ.
Thư mục không còn tồn tại. Hãy làm mới và thử lại.
Chọn cuộc trò chuyện hoặc ít nhất một loại trò chuyện.
Thư mục đã thay đổi. Hãy làm mới và thử lại.
Chỉ có thể chia sẻ các nhóm và kênh trong thư mục này.
Bánh xe/hai ngón tay: chế độ đã chọn · Shift: ngang · Ctrl: zoom · kéo: di chuyển
Dùng + và mã quốc gia: +34 (Tây Ban Nha), +56 (Chile), +1 (Mỹ/Canada), v.v.
Giữ lịch sử
7 ngày
30 ngày
90 ngày
1 năm
Xóa mục đã chọn
Xóa theo khoảng thời gian…
Xóa theo khoảng thời gian
Giờ qua
24 giờ qua
7 ngày qua
4 tuần qua
Toàn bộ
Giữa hai ngày
Từ
Đến
Ngày theo dạng YYYY-MM-DD; bao gồm cả hai ngày.
Xóa các mục trong khoảng thời gian này? Các tệp đã lưu vẫn được giữ.
Xóa toàn bộ lịch sử?
""",
    'fil': """
1 kwento
{count} na kwento
{count} bago
{count} view
{count} min ang nakalipas
{count} oras ang nakalipas
ngayon lang
Mga kwento mo
Nakita
Mga nakatagong kwento
Walang aktibong kwento.
Walang nakatagong kwento.
Itago ang mga kwento
Ipakita ang mga kwento
Itago ang mga kwento ni {name}? Makikita mo ulit ang mga ito sa Mga nakatagong kwento.
Naitago ang mga kwento.
Ipinapakita ulit ang mga kwento.
Mag-react
Alisin ang reaction
Naipadala ang reaction.
Naalis ang reaction.
Nag-react ka ng {emoji}
Sumagot sa kwento ni {name}
Sumagot nang pribado…
Ibahagi
Ibahagi ang kwento
Naibahagi ang kwento.
Nakopya ang link.
Tingnan
Mga nanood
Wala pang nakakita sa kwentong ito.
{views} view · {reactions} reaction · {forwards} pagbabahagi
Mga reaction at view
Na-post
Panatilihin sa profile
Pinanatili sa iyong profile.
Inalis sa iyong profile.
Burahin ang kwento
Burahin ang kwentong ito para sa lahat?
Nabura ang kwento.
Iulat
Naipadala ang ulat. Salamat.
Magdagdag ng komento para sa Telegram
Komento (opsyonal)
Kailangan ng mga kwento ng nakakonektang Telegram account.
Hindi available ang nilalaman.
I-pause
Susunod
Nakaraan
Hindi ma-load ang chat na ito.
Buong screen
Lumabas sa buong screen
Kasaysayan ng mga download
HTML at JSON: pareho sa iisang ZIP
Font ng system
Walang bagong naa-access na mga chat sa folder na ito.
Pigilan ang mga bagong tao sa pagsali sa pamamagitan ng link na ito?
Idagdag ang folder na ito at sumali sa mga naka-check na chat?
Sinusuportahan lamang ng mga nakabahaging folder ang mga tahasang pakikipag-chat.
Tanggalin ang folder at iwanan ang mga naka-check na grupo/channel? Ang mga walang check na chat ay pananatilihin.
Tanging mga grupo at channel na maaari mong imbitahan ang iba ang maaaring ibahagi.
Sumali sa mga naka-check na chat at idagdag ang mga ito sa folder?
Walang available na mga mungkahi.
Iko-convert ng Telegram ang mga pangunahing grupo sa link na ito sa mga supergroup. Magpatuloy?
Hindi available ang pack.
Nag-archive ang Telegram ng mga mas lumang pack para magbigay ng puwang para sa pack na ito.
Di-wastong link ng folder.
Wala na ang folder. I-refresh at subukang muli.
Pumili ng mga chat o kahit isang uri ng chat.
Nabago ang folder. I-refresh at subukang muli.
Tanging mga grupo at channel sa folder na ito ang maaaring ibahagi.
Gulong / dalawang daliri: napiling mode · Shift: pahalang · Ctrl: zoom · i-drag: ilipat
Gamitin ang + at ang country code mo: +34 (Spain), +56 (Chile), +1 (US/Canada), atbp.
Itago ang mga history
7 araw
30 araw
90 araw
1 taon
Burahin ang mga napili
Burahin ayon sa panahon…
Burahin ayon sa panahon
Huling oras
Huling 24 oras
Huling 7 araw
Huling 4 na linggo
Lahat ng panahon
Sa pagitan ng dalawang petsa
Mula
Hanggang
Mga petsa bilang YYYY-MM-DD; kasama ang dalawang araw.
Burahin ang mga entry sa panahong ito? Mananatili ang mga naka-save na file.
Burahin ang buong history?
""",
    'zh-Hans': """
1 条动态
{count} 条动态
{count} 条新动态
{count} 次观看
{count} 分钟前
{count} 小时前
刚刚
你的动态
观看时间
已隐藏的动态
没有正在显示的动态。
没有已隐藏的动态。
隐藏动态
显示动态
要隐藏 {name} 的动态吗？你可以在“已隐藏的动态”中再次查看。
已隐藏动态。
动态已重新显示。
回应
移除回应
回应已发送。
回应已移除。
你的回应：{emoji}
回复 {name} 的动态
私下回复…
分享
分享动态
动态已分享。
链接已复制。
查看
观看者
还没有人看过这条动态。
{views} 次观看 · {reactions} 个回应 · {forwards} 次分享
回应和观看
发布时间
保留在个人资料中
已保留在你的个人资料中。
已从你的个人资料中移除。
删除动态
要为所有人删除这条动态吗？
动态已删除。
举报
举报已发送。谢谢。
为 Telegram 添加备注
备注（可选）
动态需要已连接的 Telegram 账号。
内容不可用。
暂停
下一个
上一个
无法加载此聊天。
全屏
退出全屏
下载历史
HTML 和 JSON：两者放在同一个 ZIP 中
系统字体
此文件夹中没有可访问的新聊天。
阻止新用户通过此链接加入？
添加此文件夹并加入已勾选的聊天？
共享文件夹仅支持明确添加的聊天。
删除文件夹并退出已勾选的群组/频道？未勾选的聊天将保留。
只能分享你可以邀请他人的群组和频道。
加入已勾选的聊天并将其添加到文件夹？
没有可用的建议。
Telegram 会将此链接中的普通群组转换为超级群组。是否继续？
贴纸包不可用。
Telegram 已归档较旧的贴纸包，为此贴纸包腾出空间。
文件夹链接无效。
文件夹已不存在。请刷新后重试。
请选择聊天或至少一种聊天类型。
文件夹已更改。请刷新后重试。
只能分享此文件夹中的群组和频道。
滚轮/双指：所选模式 · Shift：水平 · Ctrl：缩放 · 拖动：移动
请输入 + 和国家/地区代码：+34（西班牙）、+56（智利）、+1（美国/加拿大）等。
保留历史记录
7 天
30 天
90 天
1 年
删除所选
按时间段删除…
按时间段删除
过去 1 小时
过去 24 小时
过去 7 天
过去 4 周
全部时间
两个日期之间
从
至
日期格式为 YYYY-MM-DD；包含这两天。
删除此时间段的记录？已保存的文件会保留。
删除全部历史记录？
""",
    'ja': """
ストーリー1件
ストーリー{count}件
新着{count}件
{count}回表示
{count}分前
{count}時間前
たった今
自分のストーリー
閲覧日時
非表示のストーリー
公開中のストーリーはありません。
非表示のストーリーはありません。
ストーリーを非表示
ストーリーを表示
{name}のストーリーを非表示にしますか？「非表示のストーリー」で再び見られます。
ストーリーを非表示にしました。
ストーリーを再表示しました。
リアクション
リアクションを取り消す
リアクションを送信しました。
リアクションを取り消しました。
{emoji}でリアクションしました
{name}のストーリーに返信
非公開で返信…
共有
ストーリーを共有
ストーリーを共有しました。
リンクをコピーしました。
表示
閲覧者
このストーリーはまだ誰も見ていません。
{views}回表示 · リアクション{reactions}件 · 共有{forwards}回
リアクションと表示回数
投稿日時
プロフィールに残す
プロフィールに残しました。
プロフィールから外しました。
ストーリーを削除
このストーリーを全員に対して削除しますか？
ストーリーを削除しました。
報告
報告を送信しました。ありがとうございます。
Telegram へのコメントを追加
コメント（任意）
ストーリーには接続済みの Telegram アカウントが必要です。
コンテンツを利用できません。
一時停止
次へ
前へ
このチャットを読み込めませんでした。
全画面表示
全画面表示を終了
ダウンロード履歴
HTML と JSON：両方を同じ ZIP に
システムフォント
このフォルダにアクセスできる新しいチャットはありません。
このリンクから新しい人が参加できないようにしますか？
このフォルダを追加し、チェックしたチャットに参加しますか？
共有フォルダは個別に追加したチャットのみ対応しています。
フォルダを削除し、チェックしたグループ／チャンネルから退出しますか？チェックしていないチャットは残ります。
共有できるのは、他の人を招待できるグループとチャンネルだけです。
チェックしたチャットに参加してフォルダに追加しますか？
利用できる候補はありません。
Telegram はこのリンク内の通常のグループをスーパーグループに変換します。続けますか？
パックは利用できません。
このパックの空きを作るため、Telegram が古いパックをアーカイブしました。
フォルダのリンクが無効です。
フォルダは存在しません。更新して再試行してください。
チャットか、少なくとも1つのチャットの種類を選んでください。
フォルダが変更されました。更新して再試行してください。
共有できるのはこのフォルダ内のグループとチャンネルだけです。
ホイール／2本指：選択したモード · Shift：横方向 · Ctrl：ズーム · ドラッグ：移動
+ と国番号を付けてください：+34（スペイン）、+56（チリ）、+1（米国／カナダ）など。
履歴の保存期間
7 日
30 日
90 日
1 年
選択項目を削除
期間を指定して削除…
期間を指定して削除
過去 1 時間
過去 24 時間
過去 7 日間
過去 4 週間
全期間
2 つの日付の間
開始
終了
日付は YYYY-MM-DD 形式。両日を含みます。
この期間の記録を削除しますか？保存したファイルは残ります。
履歴をすべて削除しますか？
""",
    'ko': """
스토리 1개
스토리 {count}개
새 스토리 {count}개
조회 {count}회
{count}분 전
{count}시간 전
방금
내 스토리
본 시간
숨긴 스토리
활성 스토리가 없습니다.
숨긴 스토리가 없습니다.
스토리 숨기기
스토리 보이기
{name}님의 스토리를 숨길까요? 숨긴 스토리에서 다시 볼 수 있습니다.
스토리를 숨겼습니다.
스토리가 다시 표시됩니다.
반응
반응 취소
반응을 보냈습니다.
반응을 취소했습니다.
{emoji}(으)로 반응함
{name}님의 스토리에 답장
비공개로 답장…
공유
스토리 공유
스토리를 공유했습니다.
링크를 복사했습니다.
보기
본 사람
아직 아무도 이 스토리를 보지 않았습니다.
조회 {views}회 · 반응 {reactions}개 · 공유 {forwards}회
반응 및 조회수
게시 시간
프로필에 유지
프로필에 유지됩니다.
프로필에서 제거했습니다.
스토리 삭제
모든 사람에게서 이 스토리를 삭제할까요?
스토리를 삭제했습니다.
신고
신고를 보냈습니다. 감사합니다.
Telegram에 보낼 의견 추가
의견(선택 사항)
스토리를 사용하려면 연결된 Telegram 계정이 필요합니다.
콘텐츠를 사용할 수 없습니다.
일시정지
다음
이전
이 채팅을 불러올 수 없습니다.
전체 화면
전체 화면 종료
다운로드 기록
HTML 및 JSON: 둘 다 같은 ZIP에
시스템 글꼴
이 폴더에 새로 접근할 수 있는 채팅이 없습니다.
이 링크로 새 사람이 참여하지 못하게 할까요?
이 폴더를 추가하고 선택한 채팅에 참여할까요?
공유 폴더는 직접 추가한 채팅만 지원합니다.
폴더를 삭제하고 선택한 그룹/채널에서 나갈까요? 선택하지 않은 채팅은 유지됩니다.
다른 사람을 초대할 수 있는 그룹과 채널만 공유할 수 있습니다.
선택한 채팅에 참여하고 폴더에 추가할까요?
사용할 수 있는 제안이 없습니다.
Telegram이 이 링크의 기본 그룹을 슈퍼그룹으로 전환합니다. 계속할까요?
팩을 사용할 수 없습니다.
Telegram이 이 팩을 위한 공간을 만들기 위해 오래된 팩을 보관했습니다.
잘못된 폴더 링크입니다.
폴더가 더 이상 없습니다. 새로 고친 후 다시 시도하세요.
채팅이나 채팅 유형을 하나 이상 선택하세요.
폴더가 변경되었습니다. 새로 고친 후 다시 시도하세요.
이 폴더의 그룹과 채널만 공유할 수 있습니다.
휠/두 손가락: 선택한 모드 · Shift: 가로 · Ctrl: 확대/축소 · 드래그: 이동
+와 국가 번호를 입력하세요: +34(스페인), +56(칠레), +1(미국/캐나다) 등.
기록 보관
7일
30일
90일
1년
선택 항목 삭제
기간별 삭제…
기간별 삭제
지난 1시간
지난 24시간
지난 7일
지난 4주
전체 기간
두 날짜 사이
시작
끝
날짜는 YYYY-MM-DD 형식이며 두 날짜 모두 포함됩니다.
이 기간의 기록을 삭제할까요? 저장한 파일은 유지됩니다.
전체 기록을 삭제할까요?
""",
}

ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = tuple(row.replace('aquesta', 'esta').replace('aquest', 'este').replace('teves', 'teues')
                            .replace('Comparteix', 'Compartix') for row in ROWS['ca'])
ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language

# Languages whose desktop catalogue is an on-demand JSON pack (tg_ascii/locales/<code>.json).
PACK_LANGUAGES = ('ar', 'be', 'bn', 'es-x-andaluz', 'es-x-chileno', 'fi', 'fil', 'fr', 'he', 'hi', 'nb', 'nl',
                  'ro', 'sv', 'th', 'ur', 'vi')


def values(language):
    return dict(zip(KEYS, ROWS[language], strict=True))


def pack_values():
    return {code: values(code) for code in PACK_LANGUAGES}


def extend(catalogues):
    """Desktop: add the entries to the built-in catalogues (plain dicts).

    An existing translation wins, but a placeholder that only repeats the English key is replaced."""
    for language, catalogue in catalogues.items():
        if isinstance(catalogue, dict) and language in ROWS:
            for key, value in values(language).items():
                if catalogue.get(key, key) == key:
                    catalogue[key] = value


def install(catalogues):
    """Mobile: like ``extend``, layering a map over catalogues that are read-only."""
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
