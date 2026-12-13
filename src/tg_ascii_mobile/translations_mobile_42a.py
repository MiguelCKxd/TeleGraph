"""4.2 (Claude's points): chat folders, the QR codes of people and of the account, and the QR scanner.

One row per key, in the order of ``KEYS``. A key a desktop catalogue already translates keeps that text.
The JSON language packs (locales/) carry the same keys.
"""
from collections import ChainMap

KEYS = (
    "%d chats",
    "1 chat",
    "Add chats",
    "Add chats to exclude",
    "Add chats to folder",
    "Add emoji",
    "Add folder",
    "Add with QR code",
    "Anyone with this link can add the folder and join the chats you choose.",
    "Chat types",
    "Choose chats or types of chats that will appear in this folder.",
    "Choose chats or types of chats that will never appear in this folder.",
    "Colors",
    "Copied",
    "Create a folder",
    "Create an invite link",
    "Create folders for different groups of chats and quickly switch between them.",
    "Delete link",
    "Disable animations",
    "Display folder names for each chat in the chat list.",
    "Enable animations",
    "Explore gifts",
    "Folder color",
    "Folder name",
    "Gifts",
    "Image saved to Photos.",
    "Join chats",
    "Leave folder",
    "Leave folder and its chats",
    "Leave folder, keep the chats",
    "Link name",
    "New chats in this folder",
    "No color",
    "No gifts yet",
    "Not now",
    "QR code",
    "Remove emoji",
    "Remove gift",
    "Reorder",
    "Share access to some of this folder's groups and channels with others.",
    "Share…",
    "Show %d more chats",
    "Tap “Edit” to reorder or delete folders.",
    "The folder name must have 1 to 12 characters.",
    "This QR code does not belong to a Telegram account.",
    "This color will be used for the folder's tag in the chat list.",
    "Use any collectible gift you own to design your QR code.",
    "Flashlight",
)

_TEXT = {
    'es': """
%d chats
1 chat
Añadir chats
Añadir chats para excluir
Añadir chats a la carpeta
Añadir emoji
Añadir carpeta
Añadir con código QR
Cualquiera con este enlace puede añadir la carpeta y unirse a los chats que elijas.
Tipos de chats
Elige chats o tipos de chats que aparecerán en esta carpeta.
Elige chats o tipos de chats que nunca aparecerán en esta carpeta.
Colores
Copiado
Crear una carpeta
Crear un enlace de invitación
Crea carpetas para distintos grupos de chats y cambia rápidamente entre ellas.
Eliminar enlace
Desactivar animaciones
Muestra los nombres de las carpetas de cada chat en la lista de chats.
Activar animaciones
Explorar regalos
Color de la carpeta
Nombre de la carpeta
Regalos
Imagen guardada en Fotos.
Unirse a los chats
Salir de la carpeta
Salir de la carpeta y sus chats
Salir de la carpeta y conservar los chats
Nombre del enlace
Chats nuevos en esta carpeta
Sin color
Aún no hay regalos
Ahora no
Código QR
Quitar emoji
Quitar regalo
Reordenar
Comparte el acceso a algunos de los grupos y canales de esta carpeta con otras personas.
Compartir…
Mostrar %d chats más
Toca «Editar» para reordenar o eliminar carpetas.
El nombre de la carpeta debe tener entre 1 y 12 caracteres.
Este código QR no pertenece a una cuenta de Telegram.
Este color se usará para la etiqueta de la carpeta en la lista de chats.
Usa cualquier regalo coleccionable que tengas para diseñar tu código QR.
Linterna
""",
    'ca': """
%d xats
1 xat
Afegeix xats
Afegeix xats per excloure
Afegeix xats a la carpeta
Afegeix un emoji
Afegeix la carpeta
Afegeix amb un codi QR
Qualsevol persona amb aquest enllaç pot afegir la carpeta i unir-se als xats que triïs.
Tipus de xats
Tria els xats o els tipus de xats que apareixeran en aquesta carpeta.
Tria els xats o els tipus de xats que no apareixeran mai en aquesta carpeta.
Colors
Copiat
Crea una carpeta
Crea un enllaç d’invitació
Crea carpetes per a diferents grups de xats i canvia ràpidament entre elles.
Elimina l’enllaç
Desactiva les animacions
Mostra els noms de les carpetes de cada xat a la llista de xats.
Activa les animacions
Explora els regals
Color de la carpeta
Nom de la carpeta
Regals
S’ha desat la imatge a Fotos.
Uneix-te als xats
Surt de la carpeta
Surt de la carpeta i dels seus xats
Surt de la carpeta i conserva els xats
Nom de l’enllaç
Xats nous en aquesta carpeta
Sense color
Encara no hi ha regals
Ara no
Codi QR
Treu l’emoji
Treu el regal
Reordena
Comparteix l’accés a alguns dels grups i canals d’aquesta carpeta amb altres persones.
Comparteix…
Mostra %d xats més
Toca «Edita» per reordenar o eliminar carpetes.
El nom de la carpeta ha de tenir entre 1 i 12 caràcters.
Aquest codi QR no pertany a cap compte de Telegram.
Aquest color s’utilitzarà per a l’etiqueta de la carpeta a la llista de xats.
Utilitza qualsevol regal col·leccionable que tinguis per dissenyar el teu codi QR.
Llanterna
""",
    'eu': """
%d txat
1 txat
Gehitu txatak
Gehitu baztertu beharreko txatak
Gehitu txatak karpetara
Gehitu emojia
Gehitu karpeta
Gehitu QR kodearekin
Esteka hau duen edonork karpeta gehitu eta zuk aukeratutako txatetara batu daiteke.
Txat motak
Aukeratu karpeta honetan agertuko diren txatak edo txat motak.
Aukeratu karpeta honetan inoiz agertuko ez diren txatak edo txat motak.
Koloreak
Kopiatuta
Sortu karpeta bat
Sortu gonbidapen-esteka bat
Sortu karpetak txat talde desberdinetarako eta aldatu azkar haien artean.
Ezabatu esteka
Desgaitu animazioak
Erakutsi txat bakoitzaren karpeten izenak txat-zerrendan.
Gaitu animazioak
Arakatu opariak
Karpetaren kolorea
Karpetaren izena
Opariak
Irudia Argazkiak aplikazioan gorde da.
Batu txatetara
Irten karpetatik
Irten karpetatik eta haren txatetatik
Irten karpetatik, baina mantendu txatak
Estekaren izena
Txat berriak karpeta honetan
Kolorerik ez
Oraindik ez dago oparirik
Orain ez
QR kodea
Kendu emojia
Kendu oparia
Berrantolatu
Partekatu beste batzuekin karpeta honetako talde eta kanal batzuetarako sarbidea.
Partekatu…
Erakutsi beste %d txat
Sakatu «Editatu» karpetak berrantolatzeko edo ezabatzeko.
Karpetaren izenak 1 eta 12 karaktere artean izan behar ditu.
QR kode hau ez dagokio Telegram kontu bati.
Kolore hau karpetaren etiketarako erabiliko da txat-zerrendan.
Erabili duzun edozein opari bildumagarri zure QR kodea diseinatzeko.
Linterna
""",
    'gl': """
%d conversas
1 conversa
Engadir conversas
Engadir conversas para excluír
Engadir conversas ao cartafol
Engadir emoji
Engadir cartafol
Engadir con código QR
Calquera persoa con esta ligazón pode engadir o cartafol e unirse ás conversas que escollas.
Tipos de conversas
Escolle conversas ou tipos de conversas que aparecerán neste cartafol.
Escolle conversas ou tipos de conversas que nunca aparecerán neste cartafol.
Cores
Copiado
Crear un cartafol
Crear unha ligazón de convite
Crea cartafoles para distintos grupos de conversas e cambia rapidamente entre eles.
Eliminar ligazón
Desactivar animacións
Mostra os nomes dos cartafoles de cada conversa na lista de conversas.
Activar animacións
Explorar agasallos
Cor do cartafol
Nome do cartafol
Agasallos
Imaxe gardada en Fotos.
Unirse ás conversas
Saír do cartafol
Saír do cartafol e das súas conversas
Saír do cartafol e manter as conversas
Nome da ligazón
Conversas novas neste cartafol
Sen cor
Aínda non hai agasallos
Agora non
Código QR
Quitar emoji
Quitar agasallo
Reordenar
Comparte o acceso a algúns dos grupos e canles deste cartafol con outras persoas.
Compartir…
Mostrar %d conversas máis
Toca «Editar» para reordenar ou eliminar cartafoles.
O nome do cartafol debe ter entre 1 e 12 caracteres.
Este código QR non pertence a unha conta de Telegram.
Esta cor usarase para a etiqueta do cartafol na lista de conversas.
Usa calquera agasallo coleccionable que teñas para deseñar o teu código QR.
Lanterna
""",
    'oc-aran': """
%d chats
1 chat
Apondre chats
Apondre chats entà excludir
Apondre chats ara carpeta
Apondre emoji
Apondre carpeta
Apondre damb còdi QR
Qualsevolh persona damb aguest ligam pòt apondre era carpeta e jónher-se as chats que causisques.
Tipes de chats
Causís chats o tipes de chats que apareisheràn en aguesta carpeta.
Causís chats o tipes de chats que jamès apareisheràn en aguesta carpeta.
Colors
Copiat
Crear ua carpeta
Crear un ligam de convit
Crea carpetes entà diferents grops de chats e cambia rapidament entre eres.
Suprimir eth ligam
Desactivar animacions
Amuisha es noms des carpetes de cada chat ena lista de chats.
Activar animacions
Explorar presents
Color dera carpeta
Nom dera carpeta
Presents
Imatge desada en Fòtos.
Jónher-se as chats
Gésser dera carpeta
Gésser dera carpeta e des sòns chats
Gésser dera carpeta e conservar es chats
Nom deth ligam
Naui chats en aguesta carpeta
Sense color
Encara non i a cap de present
Ara non
Còdi QR
Trèir eth emoji
Trèir eth present
Reordenar
Parteja er accès a bèri grops e canaus d’aguesta carpeta damb d’autes persones.
Partejar…
Amuishar %d chats mès
Tòca «Editar» entà reordenar o suprimir carpetes.
Eth nom dera carpeta a d’auer de 1 a 12 caractèrs.
Aguest còdi QR non apertien a cap compde de Telegram.
Aguesta color s’utilizarà entara etiqueta dera carpeta ena lista de chats.
Utiliza qualsevolh present de colleccion qu’ages entà dissenhar eth tòn còdi QR.
Lantèrna
""",
    'an': """
%d chats
1 chat
Adhibir chats
Adhibir chats ta excluyir
Adhibir chats ta la carpeta
Adhibir emoji
Adhibir carpeta
Adhibir con codigo QR
Qualsequier persona con iste vinclo puede adhibir a carpeta y unir-se a os chats que trigues.
Tipos de chats
Triga chats u tipos de chats que amaneixerán en ista carpeta.
Triga chats u tipos de chats que nunca amaneixerán en ista carpeta.
Colors
Copiau
Creyar una carpeta
Creyar un vinclo de convite
Crea carpetas ta diferents grupos de chats y cambia rapidament entre ellas.
Eliminar vinclo
Desactivar animacions
Amuestra os nombres d’as carpetas de cada chat en a lista de chats.
Activar animacions
Explorar regalos
Color d’a carpeta
Nombre d’a carpeta
Regalos
Imachen alzada en Fotos.
Unir-se a os chats
Salir d’a carpeta
Salir d’a carpeta y d’os suyos chats
Salir d’a carpeta y conservar os chats
Nombre d’o vinclo
Chats nuevos en ista carpeta
Sin color
Encara no i hai regalos
Agora no
Codigo QR
Sacar emoji
Sacar regalo
Reordenar
Comparte l’acceso a bells grupos y canals d’ista carpeta con atras personas.
Compartir…
Amostrar %d chats mas
Toca «Editar» ta reordenar u eliminar carpetas.
O nombre d’a carpeta ha de tener entre 1 y 12 caracters.
Iste codigo QR no perteneix a garra cuenta de Telegram.
Iste color s’usará ta l’etiqueta d’a carpeta en a lista de chats.
Usa qualsequier regalo coleccionable que tiengas ta diseñar o tuyo codigo QR.
Linterna
""",
    'pt': """
%d conversas
1 conversa
Adicionar conversas
Adicionar conversas a excluir
Adicionar conversas à pasta
Adicionar emoji
Adicionar pasta
Adicionar com código QR
Qualquer pessoa com esta ligação pode adicionar a pasta e aderir às conversas que escolher.
Tipos de conversas
Escolha conversas ou tipos de conversas que aparecerão nesta pasta.
Escolha conversas ou tipos de conversas que nunca aparecerão nesta pasta.
Cores
Copiado
Criar uma pasta
Criar ligação de convite
Crie pastas para diferentes grupos de conversas e alterne rapidamente entre elas.
Eliminar ligação
Desativar animações
Mostrar os nomes das pastas de cada conversa na lista de conversas.
Ativar animações
Explorar presentes
Cor da pasta
Nome da pasta
Presentes
Imagem guardada em Fotografias.
Aderir às conversas
Sair da pasta
Sair da pasta e das respetivas conversas
Sair da pasta e manter as conversas
Nome da ligação
Novas conversas nesta pasta
Sem cor
Ainda sem presentes
Agora não
Código QR
Remover emoji
Remover presente
Reordenar
Partilhe o acesso a alguns grupos e canais desta pasta com outras pessoas.
Partilhar…
Mostrar mais %d conversas
Toque em «Editar» para reordenar ou eliminar pastas.
O nome da pasta deve ter entre 1 e 12 caracteres.
Este código QR não pertence a uma conta do Telegram.
Esta cor será usada na etiqueta da pasta na lista de conversas.
Use qualquer presente colecionável que tenha para criar o seu código QR.
Lanterna
""",
    'it': """
%d chat
1 chat
Aggiungi chat
Aggiungi chat da escludere
Aggiungi chat alla cartella
Aggiungi emoji
Aggiungi cartella
Aggiungi con codice QR
Chiunque abbia questo link può aggiungere la cartella e unirsi alle chat che scegli.
Tipi di chat
Scegli le chat o i tipi di chat che appariranno in questa cartella.
Scegli le chat o i tipi di chat che non appariranno mai in questa cartella.
Colori
Copiato
Crea una cartella
Crea un link d’invito
Crea cartelle per diversi gruppi di chat e passa rapidamente dall’una all’altra.
Elimina link
Disattiva animazioni
Mostra i nomi delle cartelle di ogni chat nell’elenco delle chat.
Attiva animazioni
Esplora i regali
Colore cartella
Nome cartella
Regali
Immagine salvata in Foto.
Unisciti alle chat
Esci dalla cartella
Esci dalla cartella e dalle sue chat
Esci dalla cartella, mantieni le chat
Nome link
Nuove chat in questa cartella
Nessun colore
Ancora nessun regalo
Non ora
Codice QR
Rimuovi emoji
Rimuovi regalo
Riordina
Condividi con altri l’accesso ad alcuni gruppi e canali di questa cartella.
Condividi…
Mostra altre %d chat
Tocca «Modifica» per riordinare o eliminare le cartelle.
Il nome della cartella deve avere da 1 a 12 caratteri.
Questo codice QR non appartiene a un account Telegram.
Questo colore verrà usato per l’etichetta della cartella nell’elenco delle chat.
Usa un qualsiasi regalo da collezione che possiedi per creare il tuo codice QR.
Torcia
""",
    'fr': """
%d discussions
1 discussion
Ajouter des discussions
Ajouter des discussions à exclure
Ajouter des discussions au dossier
Ajouter un emoji
Ajouter le dossier
Ajouter avec un code QR
Toute personne disposant de ce lien peut ajouter le dossier et rejoindre les discussions que vous choisissez.
Types de discussions
Choisissez les discussions ou les types de discussions qui apparaîtront dans ce dossier.
Choisissez les discussions ou les types de discussions qui n’apparaîtront jamais dans ce dossier.
Couleurs
Copié
Créer un dossier
Créer un lien d’invitation
Créez des dossiers pour différents groupes de discussions et passez rapidement de l’un à l’autre.
Supprimer le lien
Désactiver les animations
Afficher les noms des dossiers de chaque discussion dans la liste des discussions.
Activer les animations
Découvrir les cadeaux
Couleur du dossier
Nom du dossier
Cadeaux
Image enregistrée dans Photos.
Rejoindre les discussions
Quitter le dossier
Quitter le dossier et ses discussions
Quitter le dossier, garder les discussions
Nom du lien
Nouvelles discussions dans ce dossier
Aucune couleur
Aucun cadeau pour l’instant
Pas maintenant
Code QR
Retirer l’emoji
Retirer le cadeau
Réorganiser
Partagez l’accès à certains groupes et canaux de ce dossier avec d’autres personnes.
Partager…
Afficher %d discussions de plus
Touchez « Modifier » pour réorganiser ou supprimer des dossiers.
Le nom du dossier doit comporter entre 1 et 12 caractères.
Ce code QR n’appartient à aucun compte Telegram.
Cette couleur sera utilisée pour l’étiquette du dossier dans la liste des discussions.
Utilisez n’importe quel cadeau de collection que vous possédez pour créer votre code QR.
Lampe torche
""",
    'ro': """
%d chat-uri
1 chat
Adaugă chat-uri
Adaugă chat-uri de exclus
Adaugă chat-uri în dosar
Adaugă emoji
Adaugă dosarul
Adaugă cu cod QR
Oricine are acest link poate adăuga dosarul și se poate alătura chat-urilor pe care le alegi.
Tipuri de chat-uri
Alege chat-urile sau tipurile de chat-uri care vor apărea în acest dosar.
Alege chat-urile sau tipurile de chat-uri care nu vor apărea niciodată în acest dosar.
Culori
Copiat
Creează un dosar
Creează un link de invitație
Creează dosare pentru diferite grupuri de chat-uri și comută rapid între ele.
Șterge linkul
Dezactivează animațiile
Afișează numele dosarelor fiecărui chat în lista de chat-uri.
Activează animațiile
Explorează cadourile
Culoarea dosarului
Numele dosarului
Cadouri
Imaginea a fost salvată în Poze.
Alătură-te chat-urilor
Părăsește dosarul
Părăsește dosarul și chat-urile sale
Părăsește dosarul, păstrează chat-urile
Numele linkului
Chat-uri noi în acest dosar
Fără culoare
Încă nu ai cadouri
Nu acum
Cod QR
Elimină emojiul
Elimină cadoul
Reordonează
Partajează cu alții accesul la unele dintre grupurile și canalele acestui dosar.
Distribuie…
Afișează încă %d chat-uri
Atinge „Editează” pentru a reordona sau a șterge dosare.
Numele dosarului trebuie să aibă între 1 și 12 caractere.
Acest cod QR nu aparține unui cont Telegram.
Această culoare va fi folosită pentru eticheta dosarului în lista de chat-uri.
Folosește orice cadou de colecție pe care îl deții pentru a-ți crea codul QR.
Lanternă
""",
    'de': """
%d Chats
1 Chat
Chats hinzufügen
Auszuschließende Chats hinzufügen
Chats zum Ordner hinzufügen
Emoji hinzufügen
Ordner hinzufügen
Per QR-Code hinzufügen
Jeder mit diesem Link kann den Ordner hinzufügen und den von dir gewählten Chats beitreten.
Chattypen
Wähle Chats oder Chattypen, die in diesem Ordner erscheinen sollen.
Wähle Chats oder Chattypen, die nie in diesem Ordner erscheinen sollen.
Farben
Kopiert
Ordner erstellen
Einladungslink erstellen
Erstelle Ordner für verschiedene Gruppen von Chats und wechsle schnell zwischen ihnen.
Link löschen
Animationen deaktivieren
Zeigt in der Chatliste für jeden Chat die Namen seiner Ordner an.
Animationen aktivieren
Geschenke entdecken
Ordnerfarbe
Ordnername
Geschenke
Bild in Fotos gesichert.
Chats beitreten
Ordner verlassen
Ordner und seine Chats verlassen
Ordner verlassen, Chats behalten
Linkname
Neue Chats in diesem Ordner
Keine Farbe
Noch keine Geschenke
Nicht jetzt
QR-Code
Emoji entfernen
Geschenk entfernen
Neu anordnen
Teile den Zugang zu einigen Gruppen und Kanälen dieses Ordners mit anderen.
Teilen…
%d weitere Chats anzeigen
Tippe auf „Bearbeiten“, um Ordner neu anzuordnen oder zu löschen.
Der Ordnername muss 1 bis 12 Zeichen lang sein.
Dieser QR-Code gehört zu keinem Telegram-Konto.
Diese Farbe wird für das Ordner-Label in der Chatliste verwendet.
Gestalte deinen QR-Code mit einem beliebigen Sammlergeschenk, das du besitzt.
Taschenlampe
""",
    'nl': """
%d chats
1 chat
Chats toevoegen
Uit te sluiten chats toevoegen
Chats aan map toevoegen
Emoji toevoegen
Map toevoegen
Toevoegen met QR-code
Iedereen met deze link kan de map toevoegen en deelnemen aan de chats die je kiest.
Soorten chats
Kies chats of soorten chats die in deze map verschijnen.
Kies chats of soorten chats die nooit in deze map verschijnen.
Kleuren
Gekopieerd
Map aanmaken
Uitnodigingslink aanmaken
Maak mappen voor verschillende groepen chats en wissel er snel tussen.
Link verwijderen
Animaties uitschakelen
Toon de mapnamen van elke chat in de chatlijst.
Animaties inschakelen
Cadeaus ontdekken
Mapkleur
Mapnaam
Cadeaus
Afbeelding bewaard in Foto’s.
Deelnemen aan chats
Map verlaten
Map en chats verlaten
Map verlaten, chats behouden
Linknaam
Nieuwe chats in deze map
Geen kleur
Nog geen cadeaus
Niet nu
QR-code
Emoji verwijderen
Cadeau verwijderen
Herschikken
Deel de toegang tot sommige groepen en kanalen van deze map met anderen.
Delen…
Nog %d chats tonen
Tik op ‘Bewerken’ om mappen te herschikken of te verwijderen.
De mapnaam moet 1 tot 12 tekens hebben.
Deze QR-code hoort niet bij een Telegram-account.
Deze kleur wordt gebruikt voor het label van de map in de chatlijst.
Gebruik een verzamelcadeau dat je bezit om je QR-code te ontwerpen.
Zaklamp
""",
    'sv': """
%d chattar
1 chatt
Lägg till chattar
Lägg till chattar att exkludera
Lägg till chattar i mappen
Lägg till emoji
Lägg till mapp
Lägg till med QR-kod
Alla med den här länken kan lägga till mappen och gå med i de chattar du väljer.
Chattyper
Välj chattar eller typer av chattar som ska visas i den här mappen.
Välj chattar eller typer av chattar som aldrig ska visas i den här mappen.
Färger
Kopierad
Skapa en mapp
Skapa en inbjudningslänk
Skapa mappar för olika grupper av chattar och växla snabbt mellan dem.
Ta bort länk
Stäng av animationer
Visa mappnamnen för varje chatt i chattlistan.
Slå på animationer
Utforska gåvor
Mappfärg
Mappnamn
Gåvor
Bilden har sparats i Bilder.
Gå med i chattar
Lämna mapp
Lämna mappen och dess chattar
Lämna mappen, behåll chattarna
Länknamn
Nya chattar i den här mappen
Ingen färg
Inga gåvor än
Inte nu
QR-kod
Ta bort emoji
Ta bort gåva
Ändra ordning
Dela åtkomst till några av mappens grupper och kanaler med andra.
Dela…
Visa %d chattar till
Tryck på ”Redigera” för att ändra ordning på eller ta bort mappar.
Mappnamnet måste ha 1 till 12 tecken.
Den här QR-koden tillhör inte något Telegram-konto.
Den här färgen används för mappens etikett i chattlistan.
Använd valfri samlargåva som du äger för att designa din QR-kod.
Ficklampa
""",
    'nb': """
%d chatter
1 chat
Legg til chatter
Legg til chatter som skal utelates
Legg til chatter i mappen
Legg til emoji
Legg til mappe
Legg til med QR-kode
Alle med denne lenken kan legge til mappen og bli med i chattene du velger.
Chattyper
Velg chatter eller typer chatter som skal vises i denne mappen.
Velg chatter eller typer chatter som aldri skal vises i denne mappen.
Farger
Kopiert
Opprett en mappe
Opprett en invitasjonslenke
Opprett mapper for ulike grupper av chatter og bytt raskt mellom dem.
Slett lenke
Slå av animasjoner
Vis mappenavnene for hver chat i chattelisten.
Slå på animasjoner
Utforsk gaver
Mappefarge
Mappenavn
Gaver
Bildet er lagret i Bilder.
Bli med i chatter
Forlat mappe
Forlat mappen og chattene
Forlat mappen, behold chattene
Lenkenavn
Nye chatter i denne mappen
Ingen farge
Ingen gaver ennå
Ikke nå
QR-kode
Fjern emoji
Fjern gave
Endre rekkefølge
Del tilgang til noen av mappens grupper og kanaler med andre.
Del…
Vis %d chatter til
Trykk på «Rediger» for å endre rekkefølgen på eller slette mapper.
Mappenavnet må ha 1 til 12 tegn.
Denne QR-koden tilhører ikke en Telegram-konto.
Denne fargen brukes for mappens etikett i chattelisten.
Bruk en hvilken som helst samlegave du eier til å designe QR-koden din.
Lommelykt
""",
    'fi': """
%d keskustelua
1 keskustelu
Lisää keskusteluja
Lisää poissuljettavia keskusteluja
Lisää keskusteluja kansioon
Lisää emoji
Lisää kansio
Lisää QR-koodilla
Kuka tahansa, jolla on tämä linkki, voi lisätä kansion ja liittyä valitsemiisi keskusteluihin.
Keskustelutyypit
Valitse keskustelut tai keskustelutyypit, jotka näkyvät tässä kansiossa.
Valitse keskustelut tai keskustelutyypit, jotka eivät koskaan näy tässä kansiossa.
Värit
Kopioitu
Luo kansio
Luo kutsulinkki
Luo kansioita eri keskusteluryhmille ja vaihda niiden välillä nopeasti.
Poista linkki
Poista animaatiot käytöstä
Näytä kunkin keskustelun kansioiden nimet keskusteluluettelossa.
Ota animaatiot käyttöön
Selaa lahjoja
Kansion väri
Kansion nimi
Lahjat
Kuva tallennettu Kuviin.
Liity keskusteluihin
Poistu kansiosta
Poistu kansiosta ja sen keskusteluista
Poistu kansiosta, säilytä keskustelut
Linkin nimi
Uudet keskustelut tässä kansiossa
Ei väriä
Ei vielä lahjoja
Ei nyt
QR-koodi
Poista emoji
Poista lahja
Järjestä uudelleen
Jaa pääsy joihinkin tämän kansion ryhmiin ja kanaviin muiden kanssa.
Jaa…
Näytä %d keskustelua lisää
Napauta ”Muokkaa” järjestääksesi kansioita uudelleen tai poistaaksesi niitä.
Kansion nimessä on oltava 1–12 merkkiä.
Tämä QR-koodi ei kuulu Telegram-tilille.
Tätä väriä käytetään kansion tunnisteessa keskusteluluettelossa.
Käytä mitä tahansa omistamaasi keräilylahjaa QR-koodisi suunnitteluun.
Taskulamppu
""",
    'pl': """
Czaty: %d
1 czat
Dodaj czaty
Dodaj czaty do wykluczenia
Dodaj czaty do folderu
Dodaj emoji
Dodaj folder
Dodaj za pomocą kodu QR
Każdy, kto ma ten link, może dodać folder i dołączyć do wybranych przez Ciebie czatów.
Typy czatów
Wybierz czaty lub typy czatów, które pojawią się w tym folderze.
Wybierz czaty lub typy czatów, które nigdy nie pojawią się w tym folderze.
Kolory
Skopiowano
Utwórz folder
Utwórz link zaproszenia
Twórz foldery dla różnych grup czatów i szybko przełączaj się między nimi.
Usuń link
Wyłącz animacje
Wyświetlaj nazwy folderów każdego czatu na liście czatów.
Włącz animacje
Przeglądaj prezenty
Kolor folderu
Nazwa folderu
Prezenty
Obraz zapisano w Zdjęciach.
Dołącz do czatów
Opuść folder
Opuść folder i jego czaty
Opuść folder, zachowaj czaty
Nazwa linku
Nowe czaty w tym folderze
Bez koloru
Brak prezentów
Nie teraz
Kod QR
Usuń emoji
Usuń prezent
Zmień kolejność
Udostępnij innym dostęp do niektórych grup i kanałów z tego folderu.
Udostępnij…
Pokaż więcej czatów (%d)
Stuknij „Edytuj”, aby zmienić kolejność folderów lub je usunąć.
Nazwa folderu musi mieć od 1 do 12 znaków.
Ten kod QR nie należy do konta Telegram.
Ten kolor będzie używany dla etykiety folderu na liście czatów.
Użyj dowolnego posiadanego prezentu kolekcjonerskiego, aby zaprojektować swój kod QR.
Latarka
""",
    'ru': """
Чатов: %d
1 чат
Добавить чаты
Добавить исключаемые чаты
Добавить чаты в папку
Добавить эмодзи
Добавить папку
Добавить по QR-коду
Любой, у кого есть эта ссылка, сможет добавить папку и вступить в выбранные вами чаты.
Типы чатов
Выберите чаты или типы чатов, которые будут отображаться в этой папке.
Выберите чаты или типы чатов, которые никогда не будут отображаться в этой папке.
Цвета
Скопировано
Создать папку
Создать ссылку-приглашение
Создавайте папки для разных групп чатов и быстро переключайтесь между ними.
Удалить ссылку
Отключить анимацию
Показывать названия папок для каждого чата в списке чатов.
Включить анимацию
Посмотреть подарки
Цвет папки
Название папки
Подарки
Изображение сохранено в Фото.
Вступить в чаты
Покинуть папку
Покинуть папку и её чаты
Покинуть папку, оставить чаты
Название ссылки
Новые чаты в этой папке
Без цвета
Подарков пока нет
Не сейчас
QR-код
Убрать эмодзи
Убрать подарок
Изменить порядок
Откройте другим доступ к некоторым группам и каналам этой папки.
Поделиться…
Показать ещё чаты (%d)
Нажмите «Изменить», чтобы изменить порядок папок или удалить их.
Название папки должно содержать от 1 до 12 символов.
Этот QR-код не принадлежит аккаунту Telegram.
Этот цвет будет использоваться для метки папки в списке чатов.
Используйте любой коллекционный подарок, чтобы оформить свой QR-код.
Фонарик
""",
    'uk': """
Чатів: %d
1 чат
Додати чати
Додати виключені чати
Додати чати до папки
Додати емодзі
Додати папку
Додати за QR-кодом
Будь-хто з цим посиланням зможе додати папку та приєднатися до вибраних вами чатів.
Типи чатів
Виберіть чати або типи чатів, які показуватимуться в цій папці.
Виберіть чати або типи чатів, які ніколи не показуватимуться в цій папці.
Кольори
Скопійовано
Створити папку
Створити посилання-запрошення
Створюйте папки для різних груп чатів і швидко перемикайтеся між ними.
Видалити посилання
Вимкнути анімацію
Показувати назви папок для кожного чату в списку чатів.
Увімкнути анімацію
Переглянути подарунки
Колір папки
Назва папки
Подарунки
Зображення збережено у Фото.
Приєднатися до чатів
Вийти з папки
Вийти з папки та її чатів
Вийти з папки, залишити чати
Назва посилання
Нові чати в цій папці
Без кольору
Подарунків поки немає
Не зараз
QR-код
Прибрати емодзі
Прибрати подарунок
Змінити порядок
Надайте іншим доступ до деяких груп і каналів цієї папки.
Поділитися…
Показати ще чати (%d)
Торкніться «Редагувати», щоб змінити порядок папок або видалити їх.
Назва папки має містити від 1 до 12 символів.
Цей QR-код не належить обліковому запису Telegram.
Цей колір використовуватиметься для мітки папки в списку чатів.
Використайте будь-який колекційний подарунок, щоб оформити свій QR-код.
Ліхтарик
""",
    'be': """
Чатаў: %d
1 чат
Дадаць чаты
Дадаць выключаныя чаты
Дадаць чаты ў папку
Дадаць эмодзі
Дадаць папку
Дадаць па QR-кодзе
Любы, у каго ёсць гэта спасылка, зможа дадаць папку і далучыцца да выбраных вамі чатаў.
Тыпы чатаў
Выберыце чаты або тыпы чатаў, якія будуць паказвацца ў гэтай папцы.
Выберыце чаты або тыпы чатаў, якія ніколі не будуць паказвацца ў гэтай папцы.
Колеры
Скапіравана
Стварыць папку
Стварыць спасылку-запрашэнне
Стварайце папкі для розных груп чатаў і хутка пераключайцеся паміж імі.
Выдаліць спасылку
Адключыць анімацыю
Паказваць назвы папак для кожнага чата ў спісе чатаў.
Уключыць анімацыю
Паглядзець падарункі
Колер папкі
Назва папкі
Падарункі
Відарыс захаваны ў Фота.
Далучыцца да чатаў
Пакінуць папку
Пакінуць папку і яе чаты
Пакінуць папку, захаваць чаты
Назва спасылкі
Новыя чаты ў гэтай папцы
Без колеру
Падарункаў пакуль няма
Не зараз
QR-код
Прыбраць эмодзі
Прыбраць падарунак
Змяніць парадак
Дайце іншым доступ да некаторых груп і каналаў гэтай папкі.
Падзяліцца…
Паказаць яшчэ чаты (%d)
Націсніце «Рэдагаваць», каб змяніць парадак папак або выдаліць іх.
Назва папкі павінна мець ад 1 да 12 сімвалаў.
Гэты QR-код не належыць акаўнту Telegram.
Гэты колер будзе выкарыстоўвацца для меткі папкі ў спісе чатаў.
Выкарыстайце любы калекцыйны падарунак, каб аформіць свой QR-код.
Ліхтарык
""",
    'el': """
%d συνομιλίες
1 συνομιλία
Προσθήκη συνομιλιών
Προσθήκη συνομιλιών προς εξαίρεση
Προσθήκη συνομιλιών στον φάκελο
Προσθήκη emoji
Προσθήκη φακέλου
Προσθήκη με κωδικό QR
Όποιος έχει αυτόν τον σύνδεσμο μπορεί να προσθέσει τον φάκελο και να συμμετάσχει στις συνομιλίες που επιλέγετε.
Τύποι συνομιλιών
Επιλέξτε συνομιλίες ή τύπους συνομιλιών που θα εμφανίζονται σε αυτόν τον φάκελο.
Επιλέξτε συνομιλίες ή τύπους συνομιλιών που δεν θα εμφανίζονται ποτέ σε αυτόν τον φάκελο.
Χρώματα
Αντιγράφηκε
Δημιουργία φακέλου
Δημιουργία συνδέσμου πρόσκλησης
Δημιουργήστε φακέλους για διαφορετικές ομάδες συνομιλιών και μεταβείτε γρήγορα από τον έναν στον άλλον.
Διαγραφή συνδέσμου
Απενεργοποίηση κινούμενων εικόνων
Εμφάνιση των ονομάτων φακέλων κάθε συνομιλίας στη λίστα συνομιλιών.
Ενεργοποίηση κινούμενων εικόνων
Εξερεύνηση δώρων
Χρώμα φακέλου
Όνομα φακέλου
Δώρα
Η εικόνα αποθηκεύτηκε στις Φωτογραφίες.
Συμμετοχή στις συνομιλίες
Αποχώρηση από τον φάκελο
Αποχώρηση από τον φάκελο και τις συνομιλίες του
Αποχώρηση από τον φάκελο, διατήρηση των συνομιλιών
Όνομα συνδέσμου
Νέες συνομιλίες σε αυτόν τον φάκελο
Χωρίς χρώμα
Δεν υπάρχουν δώρα ακόμη
Όχι τώρα
Κωδικός QR
Αφαίρεση emoji
Αφαίρεση δώρου
Αναδιάταξη
Μοιραστείτε με άλλους την πρόσβαση σε ορισμένες ομάδες και κανάλια αυτού του φακέλου.
Κοινοποίηση…
Εμφάνιση %d ακόμη συνομιλιών
Πατήστε «Επεξεργασία» για αναδιάταξη ή διαγραφή φακέλων.
Το όνομα του φακέλου πρέπει να έχει από 1 έως 12 χαρακτήρες.
Αυτός ο κωδικός QR δεν ανήκει σε λογαριασμό Telegram.
Αυτό το χρώμα θα χρησιμοποιείται για την ετικέτα του φακέλου στη λίστα συνομιλιών.
Χρησιμοποιήστε οποιοδήποτε συλλεκτικό δώρο έχετε για να σχεδιάσετε τον κωδικό QR σας.
Φακός
""",
    'ar': """
%d دردشات
دردشة واحدة
إضافة دردشات
إضافة دردشات لاستبعادها
إضافة دردشات إلى المجلد
إضافة رمز تعبيري
إضافة المجلد
الإضافة عبر رمز QR
يمكن لأي شخص لديه هذا الرابط إضافة المجلد والانضمام إلى الدردشات التي تختارها.
أنواع الدردشات
اختر الدردشات أو أنواع الدردشات التي ستظهر في هذا المجلد.
اختر الدردشات أو أنواع الدردشات التي لن تظهر أبدًا في هذا المجلد.
الألوان
تم النسخ
إنشاء مجلد
إنشاء رابط دعوة
أنشئ مجلدات لمجموعات مختلفة من الدردشات وتنقّل بينها بسرعة.
حذف الرابط
إيقاف الرسوم المتحركة
عرض أسماء المجلدات لكل دردشة في قائمة الدردشات.
تشغيل الرسوم المتحركة
استكشاف الهدايا
لون المجلد
اسم المجلد
الهدايا
تم حفظ الصورة في الصور.
الانضمام إلى الدردشات
مغادرة المجلد
مغادرة المجلد ودردشاته
مغادرة المجلد مع الإبقاء على الدردشات
اسم الرابط
دردشات جديدة في هذا المجلد
بلا لون
لا توجد هدايا بعد
ليس الآن
رمز QR
إزالة الرمز التعبيري
إزالة الهدية
إعادة الترتيب
شارك الوصول إلى بعض مجموعات وقنوات هذا المجلد مع الآخرين.
مشاركة…
عرض %d دردشات أخرى
اضغط على «تعديل» لإعادة ترتيب المجلدات أو حذفها.
يجب أن يتكون اسم المجلد من 1 إلى 12 حرفًا.
رمز QR هذا لا يخص حساب Telegram.
سيُستخدم هذا اللون لوسم المجلد في قائمة الدردشات.
استخدم أي هدية قابلة للجمع تملكها لتصميم رمز QR الخاص بك.
المصباح
""",
    'he': """
%d צ'אטים
צ'אט אחד
הוספת צ'אטים
הוספת צ'אטים להחרגה
הוספת צ'אטים לתיקייה
הוספת אימוג'י
הוספת תיקייה
הוספה באמצעות קוד QR
כל מי שיש לו את הקישור הזה יכול להוסיף את התיקייה ולהצטרף לצ'אטים שתבחר.
סוגי צ'אטים
בחר צ'אטים או סוגי צ'אטים שיופיעו בתיקייה זו.
בחר צ'אטים או סוגי צ'אטים שלעולם לא יופיעו בתיקייה זו.
צבעים
הועתק
יצירת תיקייה
יצירת קישור הזמנה
צור תיקיות לקבוצות שונות של צ'אטים ועבור ביניהן במהירות.
מחיקת קישור
השבתת אנימציות
הצג את שמות התיקיות של כל צ'אט ברשימת הצ'אטים.
הפעלת אנימציות
גלה מתנות
צבע התיקייה
שם התיקייה
מתנות
התמונה נשמרה בתמונות.
הצטרפות לצ'אטים
יציאה מהתיקייה
יציאה מהתיקייה ומהצ'אטים שלה
יציאה מהתיקייה, שמירת הצ'אטים
שם הקישור
צ'אטים חדשים בתיקייה זו
ללא צבע
אין עדיין מתנות
לא עכשיו
קוד QR
הסרת אימוג'י
הסרת מתנה
סידור מחדש
שתף עם אחרים גישה לחלק מהקבוצות והערוצים של תיקייה זו.
שיתוף…
הצג עוד %d צ'אטים
הקש על “עריכה” כדי לסדר מחדש או למחוק תיקיות.
שם התיקייה חייב להכיל 1 עד 12 תווים.
קוד QR זה אינו שייך לחשבון Telegram.
צבע זה ישמש לתווית התיקייה ברשימת הצ'אטים.
השתמש בכל מתנה אספנית שבבעלותך כדי לעצב את קוד ה־QR שלך.
פנס
""",
    'ur': """
%d چیٹس
1 چیٹ
چیٹس شامل کریں
خارج کرنے کے لیے چیٹس شامل کریں
فولڈر میں چیٹس شامل کریں
ایموجی شامل کریں
فولڈر شامل کریں
QR کوڈ سے شامل کریں
اس لنک والا کوئی بھی شخص فولڈر شامل کر سکتا ہے اور آپ کی منتخب کردہ چیٹس میں شامل ہو سکتا ہے۔
چیٹ کی اقسام
وہ چیٹس یا چیٹس کی اقسام منتخب کریں جو اس فولڈر میں ظاہر ہوں گی۔
وہ چیٹس یا چیٹس کی اقسام منتخب کریں جو اس فولڈر میں کبھی ظاہر نہیں ہوں گی۔
رنگ
کاپی ہو گیا
فولڈر بنائیں
دعوتی لنک بنائیں
چیٹس کے مختلف گروپوں کے لیے فولڈر بنائیں اور ان کے درمیان تیزی سے سوئچ کریں۔
لنک حذف کریں
اینیمیشنز بند کریں
چیٹ فہرست میں ہر چیٹ کے لیے فولڈر کے نام دکھائیں۔
اینیمیشنز چالو کریں
تحائف دیکھیں
فولڈر کا رنگ
فولڈر کا نام
تحائف
تصویر تصاویر میں محفوظ ہو گئی۔
چیٹس میں شامل ہوں
فولڈر چھوڑیں
فولڈر اور اس کی چیٹس چھوڑیں
فولڈر چھوڑیں، چیٹس رکھیں
لنک کا نام
اس فولڈر میں نئی چیٹس
کوئی رنگ نہیں
ابھی کوئی تحفہ نہیں
ابھی نہیں
QR کوڈ
ایموجی ہٹائیں
تحفہ ہٹائیں
ترتیب بدلیں
اس فولڈر کے کچھ گروپس اور چینلز تک رسائی دوسروں کے ساتھ شیئر کریں۔
شیئر کریں…
مزید %d چیٹس دکھائیں
فولڈرز کی ترتیب بدلنے یا انہیں حذف کرنے کے لیے “ترمیم” پر ٹیپ کریں۔
فولڈر کے نام میں 1 سے 12 حروف ہونے چاہئیں۔
یہ QR کوڈ کسی Telegram اکاؤنٹ کا نہیں ہے۔
یہ رنگ چیٹ فہرست میں فولڈر کے ٹیگ کے لیے استعمال ہوگا۔
اپنا QR کوڈ ڈیزائن کرنے کے لیے اپنی ملکیت کا کوئی بھی قابلِ جمع تحفہ استعمال کریں۔
ٹارچ
""",
    'hi': """
%d चैट
1 चैट
चैट जोड़ें
बाहर रखने के लिए चैट जोड़ें
फ़ोल्डर में चैट जोड़ें
इमोजी जोड़ें
फ़ोल्डर जोड़ें
QR कोड से जोड़ें
इस लिंक वाला कोई भी व्यक्ति फ़ोल्डर जोड़ सकता है और आपकी चुनी हुई चैट में शामिल हो सकता है।
चैट के प्रकार
वे चैट या चैट के प्रकार चुनें जो इस फ़ोल्डर में दिखेंगे।
वे चैट या चैट के प्रकार चुनें जो इस फ़ोल्डर में कभी नहीं दिखेंगे।
रंग
कॉपी किया गया
फ़ोल्डर बनाएँ
आमंत्रण लिंक बनाएँ
चैट के अलग-अलग समूहों के लिए फ़ोल्डर बनाएँ और उनके बीच तेज़ी से स्विच करें।
लिंक हटाएँ
एनिमेशन बंद करें
चैट सूची में हर चैट के लिए फ़ोल्डर के नाम दिखाएँ।
एनिमेशन चालू करें
उपहार देखें
फ़ोल्डर का रंग
फ़ोल्डर का नाम
उपहार
छवि फ़ोटो में सहेजी गई।
चैट में शामिल हों
फ़ोल्डर छोड़ें
फ़ोल्डर और उसकी चैट छोड़ें
फ़ोल्डर छोड़ें, चैट रखें
लिंक का नाम
इस फ़ोल्डर में नई चैट
कोई रंग नहीं
अभी कोई उपहार नहीं
अभी नहीं
QR कोड
इमोजी हटाएँ
उपहार हटाएँ
क्रम बदलें
इस फ़ोल्डर के कुछ ग्रुप और चैनल की पहुँच दूसरों के साथ साझा करें।
शेयर करें…
%d और चैट दिखाएँ
फ़ोल्डर का क्रम बदलने या उन्हें हटाने के लिए “संपादित करें” पर टैप करें।
फ़ोल्डर के नाम में 1 से 12 अक्षर होने चाहिए।
यह QR कोड किसी Telegram खाते का नहीं है।
यह रंग चैट सूची में फ़ोल्डर के टैग के लिए इस्तेमाल होगा।
अपना QR कोड डिज़ाइन करने के लिए अपने किसी भी संग्रहणीय उपहार का उपयोग करें।
टॉर्च
""",
    'bn': """
%dটি চ্যাট
1টি চ্যাট
চ্যাট যোগ করুন
বাদ দেওয়ার জন্য চ্যাট যোগ করুন
ফোল্ডারে চ্যাট যোগ করুন
ইমোজি যোগ করুন
ফোল্ডার যোগ করুন
QR কোড দিয়ে যোগ করুন
এই লিঙ্ক থাকা যে কেউ ফোল্ডারটি যোগ করতে এবং আপনার বেছে নেওয়া চ্যাটগুলোতে যোগ দিতে পারবেন।
চ্যাটের ধরন
যে চ্যাট বা চ্যাটের ধরন এই ফোল্ডারে দেখা যাবে তা বেছে নিন।
যে চ্যাট বা চ্যাটের ধরন এই ফোল্ডারে কখনো দেখা যাবে না তা বেছে নিন।
রঙ
কপি করা হয়েছে
একটি ফোল্ডার তৈরি করুন
আমন্ত্রণ লিঙ্ক তৈরি করুন
বিভিন্ন চ্যাট গ্রুপের জন্য ফোল্ডার তৈরি করুন এবং দ্রুত সেগুলোর মধ্যে পরিবর্তন করুন।
লিঙ্ক মুছুন
অ্যানিমেশন বন্ধ করুন
চ্যাট তালিকায় প্রতিটি চ্যাটের জন্য ফোল্ডারের নাম দেখান।
অ্যানিমেশন চালু করুন
উপহার দেখুন
ফোল্ডারের রঙ
ফোল্ডারের নাম
উপহার
ছবিটি ফটোসে সংরক্ষিত হয়েছে।
চ্যাটে যোগ দিন
ফোল্ডার ছেড়ে যান
ফোল্ডার ও এর চ্যাটগুলো ছেড়ে যান
ফোল্ডার ছেড়ে যান, চ্যাটগুলো রাখুন
লিঙ্কের নাম
এই ফোল্ডারে নতুন চ্যাট
কোনো রঙ নেই
এখনো কোনো উপহার নেই
এখন নয়
QR কোড
ইমোজি সরান
উপহার সরান
পুনর্বিন্যাস করুন
এই ফোল্ডারের কিছু গ্রুপ ও চ্যানেলের অ্যাক্সেস অন্যদের সাথে শেয়ার করুন।
শেয়ার করুন…
আরও %dটি চ্যাট দেখান
ফোল্ডার পুনর্বিন্যাস বা মুছতে “সম্পাদনা” ট্যাপ করুন।
ফোল্ডারের নামে 1 থেকে 12টি অক্ষর থাকতে হবে।
এই QR কোডটি কোনো Telegram অ্যাকাউন্টের নয়।
চ্যাট তালিকায় ফোল্ডারের ট্যাগের জন্য এই রঙ ব্যবহার করা হবে।
আপনার QR কোড ডিজাইন করতে আপনার মালিকানাধীন যেকোনো সংগ্রহযোগ্য উপহার ব্যবহার করুন।
ফ্ল্যাশলাইট
""",
    'th': """
%d แชท
1 แชท
เพิ่มแชท
เพิ่มแชทที่จะไม่รวม
เพิ่มแชทลงในโฟลเดอร์
เพิ่มอิโมจิ
เพิ่มโฟลเดอร์
เพิ่มด้วย คิวอาร์โค้ด
ทุกคนที่มีลิงก์นี้สามารถเพิ่มโฟลเดอร์และเข้าร่วมแชทที่คุณเลือกได้
ประเภทแชท
เลือกแชทหรือประเภทของแชทที่จะแสดงในโฟลเดอร์นี้
เลือกแชทหรือประเภทของแชทที่จะไม่แสดงในโฟลเดอร์นี้เลย
สี
คัดลอกแล้ว
สร้างโฟลเดอร์
สร้างลิงก์เชิญ
สร้างโฟลเดอร์สำหรับกลุ่มแชทต่าง ๆ และสลับไปมาได้อย่างรวดเร็ว
ลบลิงก์
ปิดภาพเคลื่อนไหว
แสดงชื่อโฟลเดอร์ของแต่ละแชทในรายการแชท
เปิดภาพเคลื่อนไหว
สำรวจของขวัญ
สีโฟลเดอร์
ชื่อโฟลเดอร์
ของขวัญ
บันทึกภาพลงในแอปรูปภาพแล้ว
เข้าร่วมแชท
ออกจากโฟลเดอร์
ออกจากโฟลเดอร์และแชทในโฟลเดอร์
ออกจากโฟลเดอร์ แต่เก็บแชทไว้
ชื่อลิงก์
แชทใหม่ในโฟลเดอร์นี้
ไม่มีสี
ยังไม่มีของขวัญ
ไม่ใช่ตอนนี้
คิวอาร์โค้ด
ลบอิโมจิ
ลบของขวัญ
จัดลำดับใหม่
แชร์สิทธิ์เข้าถึงบางกลุ่มและช่องของโฟลเดอร์นี้กับผู้อื่น
แชร์…
แสดงอีก %d แชท
แตะ “แก้ไข” เพื่อจัดลำดับหรือลบโฟลเดอร์
ชื่อโฟลเดอร์ต้องมี 1 ถึง 12 ตัวอักษร
คิวอาร์โค้ดนี้ไม่ใช่ของบัญชี Telegram
สีนี้จะใช้กับป้ายโฟลเดอร์ในรายการแชท
ใช้ของขวัญสะสมใดก็ได้ที่คุณมีเพื่อออกแบบ คิวอาร์โค้ดของคุณ
ไฟฉาย
""",
    'vi': """
%d cuộc trò chuyện
1 cuộc trò chuyện
Thêm cuộc trò chuyện
Thêm cuộc trò chuyện để loại trừ
Thêm cuộc trò chuyện vào thư mục
Thêm biểu tượng cảm xúc
Thêm thư mục
Thêm bằng mã QR
Bất kỳ ai có liên kết này đều có thể thêm thư mục và tham gia các cuộc trò chuyện bạn chọn.
Loại cuộc trò chuyện
Chọn các cuộc trò chuyện hoặc loại cuộc trò chuyện sẽ xuất hiện trong thư mục này.
Chọn các cuộc trò chuyện hoặc loại cuộc trò chuyện sẽ không bao giờ xuất hiện trong thư mục này.
Màu sắc
Đã sao chép
Tạo thư mục
Tạo liên kết mời
Tạo thư mục cho các nhóm cuộc trò chuyện khác nhau và chuyển đổi nhanh giữa chúng.
Xóa liên kết
Tắt hiệu ứng động
Hiển thị tên thư mục của mỗi cuộc trò chuyện trong danh sách trò chuyện.
Bật hiệu ứng động
Khám phá quà tặng
Màu thư mục
Tên thư mục
Quà tặng
Đã lưu ảnh vào Ảnh.
Tham gia các cuộc trò chuyện
Rời thư mục
Rời thư mục và các cuộc trò chuyện
Rời thư mục, giữ lại các cuộc trò chuyện
Tên liên kết
Cuộc trò chuyện mới trong thư mục này
Không màu
Chưa có quà tặng
Để sau
Mã QR
Xóa biểu tượng cảm xúc
Xóa quà tặng
Sắp xếp lại
Chia sẻ quyền truy cập một số nhóm và kênh của thư mục này với người khác.
Chia sẻ…
Hiện thêm %d cuộc trò chuyện
Nhấn “Sửa” để sắp xếp lại hoặc xóa thư mục.
Tên thư mục phải có từ 1 đến 12 ký tự.
Mã QR này không thuộc về tài khoản Telegram nào.
Màu này sẽ được dùng cho nhãn thư mục trong danh sách trò chuyện.
Dùng bất kỳ món quà sưu tầm nào bạn sở hữu để thiết kế mã QR của bạn.
Đèn pin
""",
    'fil': """
%d chat
1 chat
Magdagdag ng mga chat
Magdagdag ng mga chat na ibubukod
Magdagdag ng mga chat sa folder
Magdagdag ng emoji
Idagdag ang folder
Magdagdag gamit ang QR code
Ang sinumang may link na ito ay maaaring magdagdag ng folder at sumali sa mga chat na pipiliin mo.
Mga uri ng chat
Pumili ng mga chat o uri ng chat na lalabas sa folder na ito.
Pumili ng mga chat o uri ng chat na hindi kailanman lalabas sa folder na ito.
Mga kulay
Nakopya
Gumawa ng folder
Gumawa ng link ng imbitasyon
Gumawa ng mga folder para sa iba't ibang grupo ng chat at mabilis na lumipat sa pagitan nila.
Burahin ang link
I-off ang mga animation
Ipakita ang mga pangalan ng folder ng bawat chat sa listahan ng chat.
I-on ang mga animation
Tumingin ng mga regalo
Kulay ng folder
Pangalan ng folder
Mga regalo
Nai-save ang larawan sa Photos.
Sumali sa mga chat
Umalis sa folder
Umalis sa folder at sa mga chat nito
Umalis sa folder, panatilihin ang mga chat
Pangalan ng link
Mga bagong chat sa folder na ito
Walang kulay
Wala pang regalo
Hindi ngayon
QR code
Alisin ang emoji
Alisin ang regalo
Ayusin muli
Ibahagi sa iba ang access sa ilan sa mga grupo at channel ng folder na ito.
Ibahagi…
Ipakita ang %d pang chat
I-tap ang “I-edit” para ayusin muli o burahin ang mga folder.
Ang pangalan ng folder ay dapat may 1 hanggang 12 character.
Ang QR code na ito ay hindi pag-aari ng isang Telegram account.
Gagamitin ang kulay na ito para sa tag ng folder sa listahan ng chat.
Gamitin ang alinmang collectible na regalo mo para idisenyo ang iyong QR code.
Flashlight
""",
    'zh-Hans': """
%d 个聊天
1 个聊天
添加聊天
添加要排除的聊天
将聊天添加到文件夹
添加表情
添加文件夹
通过二维码添加
任何拥有此链接的人都可以添加该文件夹并加入你选择的聊天。
聊天类型
选择将显示在此文件夹中的聊天或聊天类型。
选择永远不会显示在此文件夹中的聊天或聊天类型。
颜色
已复制
创建文件夹
创建邀请链接
为不同类别的聊天创建文件夹，并在它们之间快速切换。
删除链接
停用动画
在聊天列表中显示每个聊天所属的文件夹名称。
启用动画
探索礼物
文件夹颜色
文件夹名称
礼物
图片已保存到“照片”。
加入聊天
退出文件夹
退出文件夹及其聊天
退出文件夹，保留聊天
链接名称
此文件夹中的新聊天
无颜色
暂无礼物
暂不
二维码
移除表情
移除礼物
重新排序
与他人共享此文件夹中部分群组和频道的访问权限。
分享…
再显示 %d 个聊天
轻点“编辑”以重新排序或删除文件夹。
文件夹名称必须为 1 到 12 个字符。
此二维码不属于 Telegram 账号。
此颜色将用于聊天列表中的文件夹标签。
使用你拥有的任意收藏品礼物来设计你的二维码。
手电筒
""",
    'ja': """
%d 件のチャット
1 件のチャット
チャットを追加
除外するチャットを追加
フォルダーにチャットを追加
絵文字を追加
フォルダーを追加
QR コードで追加
このリンクを知っている人は誰でもフォルダーを追加し、あなたが選んだチャットに参加できます。
チャットの種類
このフォルダーに表示するチャットまたはチャットの種類を選択してください。
このフォルダーに表示しないチャットまたはチャットの種類を選択してください。
カラー
コピーしました
フォルダーを作成
招待リンクを作成
チャットのグループごとにフォルダーを作成し、すばやく切り替えられます。
リンクを削除
アニメーションをオフ
チャット一覧で各チャットのフォルダー名を表示します。
アニメーションをオン
ギフトを見る
フォルダーの色
フォルダー名
ギフト
画像を「写真」に保存しました。
チャットに参加
フォルダーから退出
フォルダーとそのチャットから退出
フォルダーから退出し、チャットは残す
リンク名
このフォルダーの新しいチャット
色なし
ギフトはまだありません
後で
QR コード
絵文字を削除
ギフトを削除
並べ替え
このフォルダーの一部のグループやチャンネルへのアクセスを他の人と共有します。
共有…
さらに %d 件のチャットを表示
「編集」をタップすると、フォルダーを並べ替えたり削除したりできます。
フォルダー名は 1〜12 文字にしてください。
この QR コードは Telegram アカウントのものではありません。
この色はチャット一覧のフォルダーのタグに使われます。
所有しているコレクティブルギフトを使って QR コードをデザインできます。
フラッシュライト
""",
    'ko': """
채팅 %d개
채팅 1개
채팅 추가
제외할 채팅 추가
폴더에 채팅 추가
이모지 추가
폴더 추가
QR 코드로 추가
이 링크가 있는 사람은 누구나 폴더를 추가하고 선택한 채팅에 참여할 수 있습니다.
채팅 유형
이 폴더에 표시할 채팅 또는 채팅 유형을 선택하세요.
이 폴더에 절대 표시하지 않을 채팅 또는 채팅 유형을 선택하세요.
색상
복사됨
폴더 만들기
초대 링크 만들기
채팅 그룹별로 폴더를 만들고 빠르게 전환하세요.
링크 삭제
애니메이션 끄기
채팅 목록에서 각 채팅의 폴더 이름을 표시합니다.
애니메이션 켜기
선물 둘러보기
폴더 색상
폴더 이름
선물
이미지를 사진에 저장했습니다.
채팅 참여
폴더 나가기
폴더와 채팅 나가기
폴더 나가기, 채팅 유지
링크 이름
이 폴더의 새 채팅
색상 없음
아직 선물이 없습니다
나중에
QR 코드
이모지 제거
선물 제거
순서 변경
이 폴더의 일부 그룹 및 채널에 대한 접근 권한을 다른 사람과 공유하세요.
공유…
채팅 %d개 더 보기
폴더 순서를 바꾸거나 삭제하려면 “편집”을 탭하세요.
폴더 이름은 1~12자여야 합니다.
이 QR 코드는 Telegram 계정의 것이 아닙니다.
이 색상은 채팅 목록의 폴더 태그에 사용됩니다.
보유한 수집형 선물로 QR 코드를 꾸며 보세요.
손전등
""",
}

ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = ROWS['ca']
ROWS['es-419'] = ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language


# The desktop catalogues translate the folder link questions in most languages; these lack them.
_FOLDER_LINKS = (
    'Add this folder and join the checked chats?',
    'Join the checked chats and add them to the folder?',
    'No new accessible chats in this folder.',
    'Only groups and channels you can invite others to can be shared.',
)
_FOLDER_LINK_TEXT = {
    'zh-Hans': ('添加此文件夹并加入勾选的聊天？', '加入勾选的聊天并将其添加到文件夹？', '此文件夹中没有新的可访问聊天。',
                '只能分享你可以邀请他人加入的群组和频道。'),
    'ja': ('このフォルダを追加して、チェックしたチャットに参加しますか？', 'チェックしたチャットに参加して、フォルダに追加しますか？',
           'このフォルダには新しく参加できるチャットはありません。', '共有できるのは、他の人を招待できるグループとチャンネルだけです。'),
    'ko': ('이 폴더를 추가하고 선택한 채팅에 참여할까요?', '선택한 채팅에 참여하고 폴더에 추가할까요?',
           '이 폴더에 새로 참여할 수 있는 채팅이 없습니다.', '다른 사람을 초대할 수 있는 그룹과 채널만 공유할 수 있습니다.'),
    'el': ('Προσθήκη αυτού του φακέλου και συμμετοχή στις επιλεγμένες συνομιλίες;',
           'Συμμετοχή στις επιλεγμένες συνομιλίες και προσθήκη τους στον φάκελο;',
           'Δεν υπάρχουν νέες προσβάσιμες συνομιλίες σε αυτόν τον φάκελο.',
           'Μπορούν να κοινοποιηθούν μόνο ομάδες και κανάλια στα οποία μπορείτε να προσκαλέσετε άλλους.'),
    'eu': ('Karpeta hau gehitu eta markatutako txatetara batu?', 'Markatutako txatetara batu eta karpetara gehitu?',
           'Karpeta honetan ez dago txat berri eskuragarririk.', 'Besteak gonbida ditzakezun taldeak eta kanalak bakarrik parteka daitezke.'),
    'gl': ('Engadir este cartafol e unirse ás conversas marcadas?', 'Unirse ás conversas marcadas e engadilas ao cartafol?',
           'Non hai conversas novas accesibles neste cartafol.',
           'Só se poden compartir os grupos e canles aos que podes convidar a outras persoas.'),
    'oc-aran': ('Apondre aguesta carpeta e entrar enes chats marcadi?', 'Entrar enes chats marcadi e apondre-les ara carpeta?',
                'Non i a naui chats accessibles en aguesta carpeta.',
                "Solament se pòden compartir es grops e canals que i podes convidar a d'auti."),
    'an': ('Adhibir ista carpeta y unir-te a los chats marcaus?', 'Unir-te a los chats marcaus y adhibir-los a la carpeta?',
           'No i hai chats nuevos accesibles en ista carpeta.',
           'Nomás se pueden compartir os grupos y canals a os que puetz convidar a atros.'),
}


def values(language):
    texts = dict(zip(KEYS, ROWS[language], strict=True))
    if language in _FOLDER_LINK_TEXT:
        texts.update(zip(_FOLDER_LINKS, _FOLDER_LINK_TEXT[language], strict=True))
    return texts


def install(catalogues):
    """Adds the texts a catalogue lacks, or keeps only in English (the desktop's placeholder for some folder link
    questions); one it already translates stays."""
    for language in ROWS:
        if language in catalogues:
            current = catalogues[language]
            missing = {key: text for key, text in values(language).items() if current.get(key, key) == key}
            if missing:
                catalogues[language] = ChainMap(missing, current)
