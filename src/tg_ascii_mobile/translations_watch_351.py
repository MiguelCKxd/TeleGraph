"""3.5.1: texts of the watch apps (Apple Watch and Wear OS) that had no translation. No I/O at import time.

Keys are the English side of the Apple Watch ``L(es, en)`` texts. ``tools/generate_watch_strings.py`` builds
the Apple Watch table from the app catalogues, these entries included."""
KEYS = tuple("""
Link the watch account in Settings.
The connection changed.
Could not sign out.
Use iPhone logo
Design
Logos
Open TeleGraph on your iPhone.
From iPhone
The watch's own connection comes in a later version. For now the watch uses the iPhone's session.
Own connection
The watch connects to Telegram by itself and works with the iPhone off.
Unlink
Password
Sign-in QR code
In Telegram, open Settings, Devices, and Link Desktop Device to scan the code.
Show QR code
Link with the iPhone
The code expired. Generate another one.
Reopen the chat list.
Confirm the export on your iPhone.
Export full chat on iPhone
Linked discussion group
unread
Closed topic
No topics.
More topics
Encryption key & TTL
Earlier messages
No messages yet.
Translate
Translate messages
Show originals
This topic is read-only.
Read
No translation available.
Secret chat started. Go back to the list.
Thumbnail
Post unavailable.
Back to News
Section
For You
No new posts.
Video: watch it on the phone.
""".strip('\n').split('\n'))

_TEXT = {
    'es': """
Vincula la cuenta del reloj en Ajustes.
La conexión ha cambiado.
No se pudo cerrar la sesión.
Usar logo del iPhone
Diseño
Logos
Abre TeleGraph en el iPhone.
Del iPhone
La conexión propia del reloj llegará en una próxima versión. Ahora el reloj usa la sesión del iPhone.
Conexión propia
El reloj se conecta a Telegram por su cuenta y funciona con el iPhone apagado.
Desvincular
Contraseña
Código QR de inicio de sesión
En Telegram, abre Ajustes, Dispositivos y Vincular dispositivo para escanear el código.
Mostrar código QR
Vincular con el iPhone
El código ha caducado. Genera otro.
Vuelve a abrir la lista de chats.
Confirma la exportación en el iPhone.
Exportar chat completo en iPhone
Grupo de debate vinculado
sin leer
Tema cerrado
No hay temas.
Más temas
Clave y autodestrucción
Mensajes anteriores
No hay mensajes.
Traducir
Traducir mensajes
Mostrar originales
Este tema es de solo lectura.
Leído
No hay traducción disponible.
Chat secreto iniciado. Vuelve a la lista.
Miniatura
Publicación no disponible.
Volver a Noticias
Sección
Para ti
Sin publicaciones nuevas.
Vídeo: míralo en el teléfono.
""",
    'fr': """
Associez le compte de la montre dans Réglages.
La connexion a changé.
Impossible de se déconnecter.
Utiliser le logo de l’iPhone
Design
Logos
Ouvrez TeleGraph sur votre iPhone.
Depuis l’iPhone
La connexion propre de la montre arrivera dans une version ultérieure. Pour l’instant, la montre utilise la session de l’iPhone.
Connexion propre
La montre se connecte seule à Telegram et fonctionne iPhone éteint.
Dissocier
Mot de passe
Code QR de connexion
Dans Telegram, ouvrez Réglages, Appareils, puis Associer un ordinateur pour scanner le code.
Afficher le code QR
Associer à l’iPhone
Le code a expiré. Générez-en un autre.
Rouvrez la liste des chats.
Confirmez l’exportation sur votre iPhone.
Exporter tout le chat sur l’iPhone
Groupe de discussion lié
non lus
Sujet fermé
Aucun sujet.
Plus de sujets
Clé et autodestruction
Messages précédents
Aucun message.
Traduire
Traduire les messages
Afficher les originaux
Ce sujet est en lecture seule.
Lu
Aucune traduction disponible.
Chat secret lancé. Revenez à la liste.
Miniature
Publication indisponible.
Retour aux actualités
Section
Pour vous
Aucune nouvelle publication.
Vidéo : regardez-la sur le téléphone.
""",
    'it': """
Collega l’account dell’orologio in Impostazioni.
La connessione è cambiata.
Impossibile disconnettersi.
Usa il logo dell’iPhone
Design
Loghi
Apri TeleGraph sull’iPhone.
Dall’iPhone
La connessione propria dell’orologio arriverà in una versione successiva. Per ora l’orologio usa la sessione dell’iPhone.
Connessione propria
L’orologio si connette da solo a Telegram e funziona con l’iPhone spento.
Scollega
Password
Codice QR di accesso
In Telegram apri Impostazioni, Dispositivi e Collega dispositivo desktop per scansionare il codice.
Mostra codice QR
Collega all’iPhone
Il codice è scaduto. Generane un altro.
Riapri l’elenco delle chat.
Conferma l’esportazione sull’iPhone.
Esporta la chat completa sull’iPhone
Gruppo di discussione collegato
non letti
Argomento chiuso
Nessun argomento.
Altri argomenti
Chiave e autodistruzione
Messaggi precedenti
Nessun messaggio.
Traduci
Traduci messaggi
Mostra originali
Questo argomento è di sola lettura.
Letto
Nessuna traduzione disponibile.
Chat segreta avviata. Torna all’elenco.
Miniatura
Post non disponibile.
Torna alle notizie
Sezione
Per te
Nessun nuovo post.
Video: guardalo sul telefono.
""",
    'pt': """
Associe a conta do relógio nas Definições.
A ligação mudou.
Não foi possível terminar sessão.
Usar o logótipo do iPhone
Design
Logótipos
Abra o TeleGraph no iPhone.
Do iPhone
A ligação própria do relógio chega numa versão posterior. Por agora, o relógio usa a sessão do iPhone.
Ligação própria
O relógio liga-se sozinho ao Telegram e funciona com o iPhone desligado.
Desassociar
Palavra-passe
Código QR de início de sessão
No Telegram, abra Definições, Dispositivos e Associar dispositivo de secretária para ler o código.
Mostrar código QR
Associar ao iPhone
O código expirou. Gere outro.
Volte a abrir a lista de conversas.
Confirme a exportação no iPhone.
Exportar conversa completa no iPhone
Grupo de discussão associado
por ler
Tópico fechado
Sem tópicos.
Mais tópicos
Chave e autodestruição
Mensagens anteriores
Ainda sem mensagens.
Traduzir
Traduzir mensagens
Mostrar originais
Este tópico é só de leitura.
Lida
Sem tradução disponível.
Conversa secreta iniciada. Volte à lista.
Miniatura
Publicação indisponível.
Voltar às notícias
Secção
Para si
Sem publicações novas.
Vídeo: veja-o no telemóvel.
""",
    'ca': """
Vincula el compte del rellotge a Configuració.
La connexió ha canviat.
No s’ha pogut tancar la sessió.
Fes servir el logo de l’iPhone
Disseny
Logos
Obre TeleGraph a l’iPhone.
De l’iPhone
La connexió pròpia del rellotge arribarà en una versió posterior. De moment, el rellotge fa servir la sessió de l’iPhone.
Connexió pròpia
El rellotge es connecta sol a Telegram i funciona amb l’iPhone apagat.
Desvincula
Contrasenya
Codi QR d’inici de sessió
A Telegram, obre Configuració, Dispositius i Vincula un dispositiu d’escriptori per escanejar el codi.
Mostra el codi QR
Vincula amb l’iPhone
El codi ha caducat. Genera’n un altre.
Torna a obrir la llista de xats.
Confirma l’exportació a l’iPhone.
Exporta el xat complet a l’iPhone
Grup de debat vinculat
sense llegir
Tema tancat
No hi ha temes.
Més temes
Clau i autodestrucció
Missatges anteriors
Encara no hi ha missatges.
Tradueix
Tradueix els missatges
Mostra els originals
Aquest tema és només de lectura.
Llegit
No hi ha cap traducció disponible.
Xat secret iniciat. Torna a la llista.
Miniatura
Publicació no disponible.
Torna a Notícies
Secció
Per a tu
No hi ha publicacions noves.
Vídeo: mira’l al telèfon.
""",
    'gl': """
Vincula a conta do reloxo en Axustes.
A conexión cambiou.
Non se puido pechar a sesión.
Usar o logo do iPhone
Deseño
Logos
Abre TeleGraph no iPhone.
Do iPhone
A conexión propia do reloxo chegará nunha versión posterior. Polo de agora, o reloxo usa a sesión do iPhone.
Conexión propia
O reloxo conéctase só a Telegram e funciona co iPhone apagado.
Desvincular
Contrasinal
Código QR de inicio de sesión
En Telegram, abre Axustes, Dispositivos e Vincular dispositivo de escritorio para escanear o código.
Amosar código QR
Vincular co iPhone
O código caducou. Xera outro.
Volve abrir a lista de chats.
Confirma a exportación no iPhone.
Exportar o chat completo no iPhone
Grupo de debate vinculado
sen ler
Tema pechado
Non hai temas.
Máis temas
Clave e autodestrución
Mensaxes anteriores
Aínda non hai mensaxes.
Traducir
Traducir mensaxes
Amosar orixinais
Este tema é só de lectura.
Lido
Non hai tradución dispoñible.
Chat secreto iniciado. Volve á lista.
Miniatura
Publicación non dispoñible.
Volver a Novas
Sección
Para ti
Non hai publicacións novas.
Vídeo: mírao no teléfono.
""",
    'eu': """
Lotu erlojuaren kontua Ezarpenetan.
Konexioa aldatu da.
Ezin izan da saioa itxi.
Erabili iPhone-aren logoa
Diseinua
Logoak
Ireki TeleGraph iPhone-an.
iPhone-tik
Erlojuaren konexio propioa geroko bertsio batean iritsiko da. Oraingoz, erlojuak iPhone-aren saioa erabiltzen du.
Konexio propioa
Erlojua bera konektatzen da Telegram-era eta iPhone itzalita dagoela ere badabil.
Deslotu
Pasahitza
Saioa hasteko QR kodea
Telegram-en, ireki Ezarpenak, Gailuak eta Lotu mahaigaineko gailua kodea eskaneatzeko.
Erakutsi QR kodea
Lotu iPhone-arekin
Kodea iraungi da. Sortu beste bat.
Ireki berriro txaten zerrenda.
Berretsi esportazioa iPhone-an.
Esportatu txat osoa iPhone-an
Lotutako eztabaida-taldea
irakurri gabe
Gai itxia
Ez dago gairik.
Gai gehiago
Gakoa eta autosuntsitzea
Aurreko mezuak
Ez dago mezurik oraindik.
Itzuli
Itzuli mezuak
Erakutsi jatorrizkoak
Gai hau irakurtzeko soilik da.
Irakurrita
Ez dago itzulpenik.
Txat sekretua hasi da. Itzuli zerrendara.
Koadro txikia
Argitalpena ez dago erabilgarri.
Itzuli Albisteetara
Atala
Zuretzat
Ez dago argitalpen berririk.
Bideoa: ikusi telefonoan.
""",
    'an': """
Vincula a cuenta d’o reloch en Achustes.
A connexión ha cambiau.
No s’ha puesto zarrar a sesión.
Fer servir o logo de l’iPhone
Diseño
Logos
Ubre TeleGraph en l’iPhone.
De l’iPhone
A connexión propia d’o reloch arribará en una versión posterior. Por agora, o reloch fa servir a sesión de l’iPhone.
Connexión propia
O reloch se connecta solo a Telegram y funciona con l’iPhone apagau.
Desvincular
Clau
Codigo QR d’inicio de sesión
En Telegram, ubre Achustes, Dispositivos y Vincular dispositivo d’escritorio pa escaniar o codigo.
Amostrar codigo QR
Vincular con l’iPhone
O codigo ha caducau. Chenera-ne unatro.
Torna a ubrir a lista de chats.
Confirma la exportación en l’iPhone.
Exportar o chat completo en l’iPhone
Grupo de debat vinculau
sin leyer
Tema zarrau
No i hai temas.
Mas temas
Clau y autodestrucción
Mensaches anteriors
Encara no i hai mensaches.
Traducir
Traducir mensaches
Amostrar orichinals
Este tema ye nomás de lectura.
Leyiu
No i hai garra traducción disponible.
Chat secreto empecipiau. Torna a la lista.
Miniatura
Publicación no disponible.
Tornar ta Noticias
Sección
Ta tu
No i hai publicacions nuevas.
Video: mira-lo en o telefono.
""",
    'oc-aran': """
Liga eth compde deth relòtge enes Ajustaments.
Era connexion a cambiat.
Non s’a pogut barrar era session.
Emplegar eth lògo der iPhone
Design
Lògos
Daurís TeleGraph en iPhone.
Der iPhone
Era connexion pròpria deth relòtge arribarà en ua version posteriora. Per ara, eth relòtge emplegue era session der iPhone.
Connexion pròpria
Eth relòtge se connècte solet a Telegram e fonciona damb er iPhone atudat.
Desligar
Senha
Còdi QR d’inici de session
En Telegram, daurís Ajustaments, Dispositius e Ligar dispositiu d’escriptòri entà escanejar eth còdi.
Mostrar eth còdi QR
Ligar damb er iPhone
Eth còdi a caducat. Genère-ne un aute.
Torna a daurir era lista de chats.
Confirma era exportacion en iPhone.
Exportar eth chat complet en iPhone
Grop de debat ligat
sense léger
Tèma barrat
Non i a tèmes.
Mès tèmes
Clau e autodestruccion
Messatges anteriors
Encara non i a messatges.
Tradusir
Tradusir es messatges
Mostrar es originaus
Aguest tèma ei sonque de lectura.
Legit
Non i a cap de traduccion disponibla.
Chat secret iniciat. Torna ara lista.
Miniatura
Publicacion non disponibla.
Tornar a Notícies
Seccion
Entà tu
Non i a publicacions naues.
Vidèo: guarda-la en telefòn.
""",
    'de': """
Verknüpfe das Uhr-Konto in den Einstellungen.
Die Verbindung hat sich geändert.
Abmelden nicht möglich.
iPhone-Logo verwenden
Design
Logos
Öffne TeleGraph auf deinem iPhone.
Vom iPhone
Die eigene Verbindung der Uhr kommt in einer späteren Version. Bis dahin nutzt die Uhr die Sitzung des iPhone.
Eigene Verbindung
Die Uhr verbindet sich selbst mit Telegram und funktioniert auch bei ausgeschaltetem iPhone.
Trennen
Passwort
QR-Code zur Anmeldung
Öffne in Telegram Einstellungen, Geräte und Desktop-Gerät verknüpfen, um den Code zu scannen.
QR-Code anzeigen
Mit dem iPhone verknüpfen
Der Code ist abgelaufen. Erzeuge einen neuen.
Öffne die Chatliste erneut.
Bestätige den Export auf deinem iPhone.
Ganzen Chat auf dem iPhone exportieren
Verknüpfte Diskussionsgruppe
ungelesen
Geschlossenes Thema
Keine Themen.
Weitere Themen
Schlüssel und Selbstzerstörung
Frühere Nachrichten
Noch keine Nachrichten.
Übersetzen
Nachrichten übersetzen
Originale anzeigen
Dieses Thema ist schreibgeschützt.
Gelesen
Keine Übersetzung verfügbar.
Geheimer Chat gestartet. Zurück zur Liste.
Miniatur
Beitrag nicht verfügbar.
Zurück zu Neuigkeiten
Rubrik
Für dich
Keine neuen Beiträge.
Video: Sieh es dir auf dem Telefon an.
""",
    'ru': """
Привяжите аккаунт часов в настройках.
Подключение изменилось.
Не удалось выйти.
Логотип iPhone
Дизайн
Логотипы
Откройте TeleGraph на iPhone.
С iPhone
Собственное подключение часов появится в следующей версии. Пока часы используют сеанс iPhone.
Своё подключение
Часы сами подключаются к Telegram и работают при выключенном iPhone.
Отвязать
Пароль
QR-код для входа
В Telegram откройте Настройки › Устройства › Подключить устройство, чтобы отсканировать код.
Показать QR-код
Привязать к iPhone
Срок действия кода истёк. Создайте новый.
Снова откройте список чатов.
Подтвердите экспорт на iPhone.
Экспорт всего чата на iPhone
Связанная группа обсуждения
непрочитанных
Тема закрыта
Тем нет.
Ещё темы
Ключ и самоуничтожение
Предыдущие сообщения
Сообщений пока нет.
Перевести
Переводить сообщения
Показать оригиналы
Эта тема только для чтения.
Прочитано
Перевод недоступен.
Секретный чат начат. Вернитесь к списку.
Миниатюра
Публикация недоступна.
Назад к новостям
Раздел
Для вас
Новых публикаций нет.
Видео: посмотрите на телефоне.
""",
    'uk': """
Прив’яжіть обліковий запис годинника в налаштуваннях.
З’єднання змінилося.
Не вдалося вийти.
Логотип iPhone
Дизайн
Логотипи
Відкрийте TeleGraph на iPhone.
З iPhone
Власне з’єднання годинника з’явиться в наступній версії. Поки що годинник використовує сеанс iPhone.
Власне з’єднання
Годинник сам під’єднується до Telegram і працює з вимкненим iPhone.
Відв’язати
Пароль
QR-код для входу
У Telegram відкрийте Налаштування › Пристрої › Під’єднати пристрій, щоб відсканувати код.
Показати QR-код
Прив’язати до iPhone
Термін дії коду минув. Створіть новий.
Знову відкрийте список чатів.
Підтвердьте експорт на iPhone.
Експорт усього чату на iPhone
Пов’язана група обговорення
непрочитаних
Тему закрито
Тем немає.
Ще теми
Ключ і самознищення
Попередні повідомлення
Повідомлень поки немає.
Перекласти
Перекладати повідомлення
Показати оригінали
Ця тема лише для читання.
Прочитано
Переклад недоступний.
Секретний чат розпочато. Поверніться до списку.
Мініатюра
Публікація недоступна.
Назад до новин
Розділ
Для вас
Нових публікацій немає.
Відео: перегляньте на телефоні.
""",
    'be': """
Прывяжыце ўліковы запіс гадзінніка ў наладах.
Злучэнне змянілася.
Не ўдалося выйсці.
Лагатып iPhone
Дызайн
Лагатыпы
Адкрыйце TeleGraph на iPhone.
З iPhone
Уласнае злучэнне гадзінніка з’явіцца ў наступнай версіі. Пакуль гадзіннік выкарыстоўвае сеанс iPhone.
Уласнае злучэнне
Гадзіннік сам падключаецца да Telegram і працуе з выключаным iPhone.
Адвязаць
Пароль
QR-код для ўваходу
У Telegram адкрыйце Налады › Прылады › Падключыць прыладу, каб адсканаваць код.
Паказаць QR-код
Прывязаць да iPhone
Тэрмін дзеяння кода скончыўся. Стварыце новы.
Зноў адкрыйце спіс чатаў.
Пацвердзіце экспарт на iPhone.
Экспарт усяго чата на iPhone
Звязаная група абмеркавання
непрачытаных
Тэма закрыта
Тэм няма.
Яшчэ тэмы
Ключ і самазнішчэнне
Папярэднія паведамленні
Паведамленняў пакуль няма.
Перакласці
Перакладаць паведамленні
Паказаць арыгіналы
Гэта тэма толькі для чытання.
Прачытана
Пераклад недаступны.
Сакрэтны чат пачаты. Вярніцеся да спісу.
Мініяцюра
Публікацыя недаступная.
Назад да навін
Раздзел
Для вас
Новых публікацый няма.
Відэа: глядзіце на тэлефоне.
""",
    'pl': """
Połącz konto zegarka w Ustawieniach.
Połączenie się zmieniło.
Nie udało się wylogować.
Użyj logo iPhone’a
Wygląd
Loga
Otwórz TeleGraph na iPhonie.
Z iPhone’a
Własne połączenie zegarka pojawi się w późniejszej wersji. Na razie zegarek korzysta z sesji iPhone’a.
Własne połączenie
Zegarek sam łączy się z Telegramem i działa przy wyłączonym iPhonie.
Odłącz
Hasło
Kod QR logowania
W Telegramie otwórz Ustawienia, Urządzenia i Połącz urządzenie, aby zeskanować kod.
Pokaż kod QR
Połącz z iPhone’em
Kod wygasł. Wygeneruj nowy.
Otwórz ponownie listę czatów.
Potwierdź eksport na iPhonie.
Eksportuj cały czat na iPhonie
Powiązana grupa dyskusyjna
nieprzeczytane
Zamknięty temat
Brak tematów.
Więcej tematów
Klucz i samozniszczenie
Wcześniejsze wiadomości
Brak wiadomości.
Przetłumacz
Tłumacz wiadomości
Pokaż oryginały
Ten temat jest tylko do odczytu.
Przeczytane
Brak dostępnego tłumaczenia.
Rozpoczęto czat tajny. Wróć do listy.
Miniatura
Post niedostępny.
Wróć do wiadomości
Sekcja
Dla Ciebie
Brak nowych postów.
Wideo: obejrzyj na telefonie.
""",
    'nl': """
Koppel het account van het horloge in Instellingen.
De verbinding is gewijzigd.
Afmelden is mislukt.
iPhone-logo gebruiken
Ontwerp
Logo’s
Open TeleGraph op je iPhone.
Van iPhone
De eigen verbinding van het horloge komt in een latere versie. Voorlopig gebruikt het horloge de sessie van de iPhone.
Eigen verbinding
Het horloge maakt zelf verbinding met Telegram en werkt met de iPhone uit.
Ontkoppelen
Wachtwoord
QR-code om in te loggen
Open in Telegram Instellingen, Apparaten en Desktop-apparaat koppelen om de code te scannen.
QR-code tonen
Koppelen met iPhone
De code is verlopen. Maak een nieuwe aan.
Open de chatlijst opnieuw.
Bevestig de export op je iPhone.
Hele chat exporteren op iPhone
Gekoppelde discussiegroep
ongelezen
Gesloten onderwerp
Geen onderwerpen.
Meer onderwerpen
Sleutel en zelfvernietiging
Eerdere berichten
Nog geen berichten.
Vertalen
Berichten vertalen
Originelen tonen
Dit onderwerp is alleen-lezen.
Gelezen
Geen vertaling beschikbaar.
Geheime chat gestart. Ga terug naar de lijst.
Miniatuur
Bericht niet beschikbaar.
Terug naar Nieuws
Rubriek
Voor jou
Geen nieuwe berichten.
Video: bekijk hem op de telefoon.
""",
    'sv': """
Länka klockans konto i Inställningar.
Anslutningen har ändrats.
Det gick inte att logga ut.
Använd iPhones logotyp
Design
Logotyper
Öppna TeleGraph på din iPhone.
Från iPhone
Klockans egen anslutning kommer i en senare version. Tills vidare använder klockan iPhones session.
Egen anslutning
Klockan ansluter själv till Telegram och fungerar med iPhone avstängd.
Koppla från
Lösenord
QR-kod för inloggning
Öppna Inställningar, Enheter och Länka datorenhet i Telegram för att skanna koden.
Visa QR-kod
Länka med iPhone
Koden har gått ut. Skapa en ny.
Öppna chattlistan igen.
Bekräfta exporten på din iPhone.
Exportera hela chatten på iPhone
Länkad diskussionsgrupp
olästa
Stängt ämne
Inga ämnen.
Fler ämnen
Nyckel och självförstöring
Tidigare meddelanden
Inga meddelanden ännu.
Översätt
Översätt meddelanden
Visa original
Ämnet är skrivskyddat.
Läst
Ingen översättning tillgänglig.
Hemlig chatt startad. Gå tillbaka till listan.
Miniatyr
Inlägget är inte tillgängligt.
Tillbaka till Nyheter
Avsnitt
För dig
Inga nya inlägg.
Video: titta på den i telefonen.
""",
    'nb': """
Koble til klokkekontoen i Innstillinger.
Tilkoblingen er endret.
Kunne ikke logge ut.
Bruk iPhone-logoen
Design
Logoer
Åpne TeleGraph på iPhonen.
Fra iPhone
Klokkens egen tilkobling kommer i en senere versjon. Inntil videre bruker klokken iPhonens økt.
Egen tilkobling
Klokken kobler seg selv til Telegram og virker med iPhonen av.
Koble fra
Passord
QR-kode for pålogging
Åpne Innstillinger, Enheter og Koble til datamaskin i Telegram for å skanne koden.
Vis QR-kode
Koble til iPhone
Koden er utløpt. Lag en ny.
Åpne chattelisten på nytt.
Bekreft eksporten på iPhonen.
Eksporter hele chatten på iPhone
Tilknyttet diskusjonsgruppe
uleste
Lukket emne
Ingen emner.
Flere emner
Nøkkel og selvdestruksjon
Tidligere meldinger
Ingen meldinger ennå.
Oversett
Oversett meldinger
Vis originaler
Dette emnet er skrivebeskyttet.
Lest
Ingen oversettelse tilgjengelig.
Hemmelig chat startet. Gå tilbake til listen.
Miniatyr
Innlegget er ikke tilgjengelig.
Tilbake til Nyheter
Seksjon
For deg
Ingen nye innlegg.
Video: se den på telefonen.
""",
    'fi': """
Yhdistä kellon tili Asetuksissa.
Yhteys on muuttunut.
Uloskirjautuminen epäonnistui.
Käytä iPhonen logoa
Muotoilu
Logot
Avaa TeleGraph iPhonessa.
iPhonesta
Kellon oma yhteys tulee myöhemmässä versiossa. Toistaiseksi kello käyttää iPhonen istuntoa.
Oma yhteys
Kello yhdistää itse Telegramiin ja toimii, vaikka iPhone olisi pois päältä.
Poista yhteys
Salasana
Kirjautumisen QR-koodi
Avaa Telegramissa Asetukset, Laitteet ja Yhdistä tietokone skannataksesi koodin.
Näytä QR-koodi
Yhdistä iPhoneen
Koodi vanheni. Luo uusi.
Avaa keskusteluluettelo uudelleen.
Vahvista vienti iPhonessa.
Vie koko keskustelu iPhonessa
Linkitetty keskusteluryhmä
lukematta
Suljettu aihe
Ei aiheita.
Lisää aiheita
Avain ja itsetuho
Aiemmat viestit
Ei vielä viestejä.
Käännä
Käännä viestit
Näytä alkuperäiset
Tämä aihe on vain luku -tilassa.
Luettu
Käännöstä ei ole saatavilla.
Salainen keskustelu aloitettu. Palaa luetteloon.
Pikkukuva
Julkaisu ei ole saatavilla.
Takaisin uutisiin
Osio
Sinulle
Ei uusia julkaisuja.
Video: katso se puhelimella.
""",
    'ro': """
Leagă contul ceasului din Setări.
Conexiunea s-a schimbat.
Deconectarea nu a reușit.
Folosește logoul iPhone
Design
Logouri
Deschide TeleGraph pe iPhone.
De pe iPhone
Conexiunea proprie a ceasului vine într-o versiune ulterioară. Deocamdată ceasul folosește sesiunea iPhone-ului.
Conexiune proprie
Ceasul se conectează singur la Telegram și funcționează cu iPhone-ul oprit.
Deconectează
Parolă
Cod QR de autentificare
În Telegram, deschide Setări, Dispozitive și Conectează un dispozitiv desktop pentru a scana codul.
Afișează codul QR
Leagă cu iPhone-ul
Codul a expirat. Generează altul.
Redeschide lista de chaturi.
Confirmă exportul pe iPhone.
Exportă tot chatul pe iPhone
Grup de discuții asociat
necitite
Subiect închis
Niciun subiect.
Mai multe subiecte
Cheie și autodistrugere
Mesaje anterioare
Încă nu sunt mesaje.
Tradu
Tradu mesajele
Afișează originalele
Acest subiect este doar pentru citire.
Citit
Nicio traducere disponibilă.
Chat secret început. Revino la listă.
Miniatură
Postare indisponibilă.
Înapoi la Știri
Secțiune
Pentru tine
Nicio postare nouă.
Video: vizionează-l pe telefon.
""",
    'el': """
Συνδέστε τον λογαριασμό του ρολογιού στις Ρυθμίσεις.
Η σύνδεση άλλαξε.
Η αποσύνδεση απέτυχε.
Λογότυπο του iPhone
Σχέδιο
Λογότυπα
Ανοίξτε το TeleGraph στο iPhone.
Από το iPhone
Η δική σύνδεση του ρολογιού θα έρθει σε επόμενη έκδοση. Προς το παρόν το ρολόι χρησιμοποιεί τη συνεδρία του iPhone.
Δική σύνδεση
Το ρολόι συνδέεται μόνο του στο Telegram και λειτουργεί με το iPhone κλειστό.
Αποσύνδεση
Κωδικός
Κωδικός QR σύνδεσης
Στο Telegram ανοίξτε Ρυθμίσεις, Συσκευές και Σύνδεση συσκευής υπολογιστή για να σαρώσετε τον κωδικό.
Εμφάνιση κωδικού QR
Σύνδεση με το iPhone
Ο κωδικός έληξε. Δημιουργήστε άλλον.
Ανοίξτε ξανά τη λίστα συνομιλιών.
Επιβεβαιώστε την εξαγωγή στο iPhone.
Εξαγωγή όλης της συνομιλίας στο iPhone
Συνδεδεμένη ομάδα συζήτησης
μη αναγνωσμένα
Κλειστό θέμα
Δεν υπάρχουν θέματα.
Περισσότερα θέματα
Κλειδί και αυτοκαταστροφή
Προηγούμενα μηνύματα
Δεν υπάρχουν μηνύματα ακόμη.
Μετάφραση
Μετάφραση μηνυμάτων
Εμφάνιση πρωτοτύπων
Αυτό το θέμα είναι μόνο για ανάγνωση.
Αναγνώστηκε
Δεν υπάρχει διαθέσιμη μετάφραση.
Η μυστική συνομιλία ξεκίνησε. Επιστρέψτε στη λίστα.
Μικρογραφία
Η δημοσίευση δεν είναι διαθέσιμη.
Πίσω στα Νέα
Ενότητα
Για εσάς
Δεν υπάρχουν νέες δημοσιεύσεις.
Βίντεο: δείτε το στο τηλέφωνο.
""",
    'zh-Hans': """
请在设置中关联手表账户。
连接已更改。
无法退出登录。
使用 iPhone 标志
设计
标志
请在 iPhone 上打开 TeleGraph。
来自 iPhone
手表的独立连接将在以后的版本中提供。目前手表使用 iPhone 的会话。
独立连接
手表可自行连接 Telegram，iPhone 关机时也能使用。
取消关联
密码
登录二维码
在 Telegram 中打开设置 › 设备 › 关联桌面设备，扫描此二维码。
显示二维码
与 iPhone 关联
代码已过期。请重新生成。
请重新打开聊天列表。
请在 iPhone 上确认导出。
在 iPhone 上导出完整聊天
关联的讨论组
未读
已关闭的话题
没有话题。
更多话题
密钥与自毁
较早的消息
还没有消息。
翻译
翻译消息
显示原文
此话题为只读。
已读
没有可用的翻译。
秘密聊天已开始。请返回列表。
缩略图
帖子不可用。
返回新闻
栏目
为你推荐
没有新帖子。
视频：请在手机上观看。
""",
    'ja': """
設定で時計のアカウントをリンクしてください。
接続が変わりました。
ログアウトできませんでした。
iPhone のロゴを使う
デザイン
ロゴ
iPhone で TeleGraph を開いてください。
iPhone から
時計の独自接続は今後のバージョンで対応します。現在は iPhone のセッションを使います。
独自の接続
時計が自分で Telegram に接続し、iPhone の電源が切れていても使えます。
リンク解除
パスワード
ログイン用 QR コード
Telegram で 設定 › デバイス › デスクトップ端末をリンク を開き、コードを読み取ってください。
QR コードを表示
iPhone とリンク
コードの有効期限が切れました。新しく作成してください。
チャットリストを開き直してください。
iPhone でエクスポートを確認してください。
チャット全体を iPhone でエクスポート
リンクされたディスカッショングループ
未読
クローズしたトピック
トピックはありません。
その他のトピック
鍵と自動削除
以前のメッセージ
まだメッセージはありません。
翻訳
メッセージを翻訳
原文を表示
このトピックは読み取り専用です。
既読
利用できる翻訳はありません。
シークレットチャットを開始しました。リストに戻ってください。
サムネイル
投稿は利用できません。
ニュースに戻る
セクション
おすすめ
新しい投稿はありません。
動画：電話で見てください。
""",
    'ko': """
설정에서 워치 계정을 연결하세요.
연결이 변경되었습니다.
로그아웃할 수 없습니다.
iPhone 로고 사용
디자인
로고
iPhone에서 TeleGraph를 여세요.
iPhone에서
워치 자체 연결은 이후 버전에서 제공됩니다. 지금은 iPhone의 세션을 사용합니다.
자체 연결
워치가 직접 Telegram에 연결되어 iPhone이 꺼져 있어도 작동합니다.
연결 해제
비밀번호
로그인 QR 코드
Telegram에서 설정 › 기기 › 데스크톱 기기 연결을 열고 코드를 스캔하세요.
QR 코드 보기
iPhone과 연결
코드가 만료되었습니다. 새로 만드세요.
채팅 목록을 다시 여세요.
iPhone에서 내보내기를 확인하세요.
iPhone에서 전체 채팅 내보내기
연결된 토론 그룹
읽지 않음
닫힌 주제
주제가 없습니다.
주제 더 보기
키 및 자동 삭제
이전 메시지
아직 메시지가 없습니다.
번역
메시지 번역
원문 보기
이 주제는 읽기 전용입니다.
읽음
사용할 수 있는 번역이 없습니다.
비밀 채팅을 시작했습니다. 목록으로 돌아가세요.
썸네일
게시물을 사용할 수 없습니다.
뉴스로 돌아가기
섹션
추천
새 게시물이 없습니다.
동영상: 휴대폰에서 보세요.
""",
    'ar': """
اربط حساب الساعة من الإعدادات.
تغيّر الاتصال.
تعذّر تسجيل الخروج.
استخدام شعار iPhone
التصميم
الشعارات
افتح TeleGraph على iPhone.
من iPhone
سيأتي الاتصال المستقل للساعة في إصدار لاحق. حاليًا تستخدم الساعة جلسة iPhone.
اتصال مستقل
تتصل الساعة بـ Telegram بنفسها وتعمل وجهاز iPhone مطفأ.
إلغاء الربط
كلمة المرور
رمز QR لتسجيل الدخول
في Telegram افتح الإعدادات ثم الأجهزة ثم ربط جهاز مكتبي لمسح الرمز.
إظهار رمز QR
الربط مع iPhone
انتهت صلاحية الرمز. أنشئ رمزًا آخر.
أعد فتح قائمة الدردشات.
أكّد التصدير على iPhone.
تصدير الدردشة كاملة على iPhone
مجموعة نقاش مرتبطة
غير مقروءة
موضوع مغلق
لا توجد مواضيع.
مزيد من المواضيع
المفتاح والتدمير الذاتي
رسائل سابقة
لا توجد رسائل بعد.
ترجمة
ترجمة الرسائل
إظهار النصوص الأصلية
هذا الموضوع للقراءة فقط.
مقروءة
لا تتوفر ترجمة.
بدأت الدردشة السرية. عد إلى القائمة.
صورة مصغرة
المنشور غير متاح.
العودة إلى الأخبار
القسم
لك
لا توجد منشورات جديدة.
فيديو: شاهده على الهاتف.
""",
    'he': """
יש לקשר את חשבון השעון בהגדרות.
החיבור השתנה.
לא ניתן היה להתנתק.
שימוש בלוגו של ה־iPhone
עיצוב
לוגואים
יש לפתוח את TeleGraph ב־iPhone.
מה־iPhone
החיבור העצמאי של השעון יגיע בגרסה מאוחרת יותר. בינתיים השעון משתמש בהפעלה של ה־iPhone.
חיבור עצמאי
השעון מתחבר ל־Telegram בעצמו ופועל גם כשה־iPhone כבוי.
ביטול קישור
סיסמה
קוד QR להתחברות
ב־Telegram יש לפתוח הגדרות › מכשירים › קישור מכשיר שולחני כדי לסרוק את הקוד.
הצגת קוד QR
קישור ל־iPhone
פג תוקף הקוד. יש ליצור קוד חדש.
יש לפתוח שוב את רשימת הצ׳אטים.
יש לאשר את הייצוא ב־iPhone.
ייצוא הצ׳אט המלא ב־iPhone
קבוצת דיון מקושרת
לא נקראו
נושא סגור
אין נושאים.
נושאים נוספים
מפתח והשמדה עצמית
הודעות קודמות
אין הודעות עדיין.
תרגום
תרגום הודעות
הצגת המקור
נושא זה לקריאה בלבד.
נקראה
אין תרגום זמין.
הצ׳אט הסודי התחיל. יש לחזור לרשימה.
תמונה ממוזערת
הפוסט אינו זמין.
חזרה לחדשות
מדור
בשבילך
אין פוסטים חדשים.
וידאו: יש לצפות בו בטלפון.
""",
    'ur': """
ترتیبات میں گھڑی کا اکاؤنٹ جوڑیں۔
کنکشن بدل گیا۔
سائن آؤٹ نہیں ہو سکا۔
iPhone کا لوگو استعمال کریں
ڈیزائن
لوگوز
iPhone پر TeleGraph کھولیں۔
iPhone سے
گھڑی کا اپنا کنکشن بعد کے ورژن میں آئے گا۔ فی الحال گھڑی iPhone کا سیشن استعمال کرتی ہے۔
اپنا کنکشن
گھڑی خود Telegram سے جڑتی ہے اور iPhone بند ہونے پر بھی کام کرتی ہے۔
الگ کریں
پاس ورڈ
سائن ان کا QR کوڈ
Telegram میں ترتیبات، آلات اور ڈیسک ٹاپ آلہ جوڑیں کھول کر کوڈ اسکین کریں۔
QR کوڈ دکھائیں
iPhone سے جوڑیں
کوڈ کی میعاد ختم ہو گئی۔ نیا بنائیں۔
چیٹ فہرست دوبارہ کھولیں۔
iPhone پر ایکسپورٹ کی تصدیق کریں۔
iPhone پر پوری چیٹ ایکسپورٹ کریں
منسلک مباحثہ گروپ
بغیر پڑھے
بند موضوع
کوئی موضوع نہیں۔
مزید موضوعات
کلید اور خود تباہی
پچھلے پیغامات
ابھی کوئی پیغام نہیں۔
ترجمہ کریں
پیغامات کا ترجمہ کریں
اصل دکھائیں
یہ موضوع صرف پڑھنے کے لیے ہے۔
پڑھا گیا
کوئی ترجمہ دستیاب نہیں۔
خفیہ چیٹ شروع ہو گئی۔ فہرست پر واپس جائیں۔
تھمب نیل
پوسٹ دستیاب نہیں۔
خبروں پر واپس
حصہ
آپ کے لیے
کوئی نئی پوسٹ نہیں۔
ویڈیو: اسے فون پر دیکھیں۔
""",
    'hi': """
सेटिंग्स में घड़ी का खाता जोड़ें।
कनेक्शन बदल गया।
साइन आउट नहीं हो सका।
iPhone का लोगो इस्तेमाल करें
डिज़ाइन
लोगो
iPhone पर TeleGraph खोलें।
iPhone से
घड़ी का अपना कनेक्शन बाद के संस्करण में आएगा। अभी घड़ी iPhone का सत्र इस्तेमाल करती है।
अपना कनेक्शन
घड़ी खुद Telegram से जुड़ती है और iPhone बंद होने पर भी काम करती है।
अलग करें
पासवर्ड
साइन-इन QR कोड
Telegram में सेटिंग्स, डिवाइस और डेस्कटॉप डिवाइस जोड़ें खोलकर कोड स्कैन करें।
QR कोड दिखाएँ
iPhone से जोड़ें
कोड की समय-सीमा खत्म हो गई। नया बनाएँ।
चैट सूची फिर से खोलें।
iPhone पर एक्सपोर्ट की पुष्टि करें।
iPhone पर पूरी चैट एक्सपोर्ट करें
जुड़ा हुआ चर्चा समूह
अपठित
बंद विषय
कोई विषय नहीं।
और विषय
कुंजी और स्वतः नष्ट
पिछले संदेश
अभी कोई संदेश नहीं।
अनुवाद करें
संदेशों का अनुवाद करें
मूल दिखाएँ
यह विषय केवल पढ़ने के लिए है।
पढ़ा गया
कोई अनुवाद उपलब्ध नहीं।
गुप्त चैट शुरू हुई। सूची पर लौटें।
थंबनेल
पोस्ट उपलब्ध नहीं है।
समाचार पर लौटें
अनुभाग
आपके लिए
कोई नई पोस्ट नहीं।
वीडियो: इसे फ़ोन पर देखें।
""",
    'bn': """
সেটিংসে ঘড়ির অ্যাকাউন্ট যুক্ত করুন।
সংযোগ বদলে গেছে।
সাইন আউট করা যায়নি।
iPhone-এর লোগো ব্যবহার করুন
ডিজাইন
লোগো
iPhone-এ TeleGraph খুলুন।
iPhone থেকে
ঘড়ির নিজস্ব সংযোগ পরের সংস্করণে আসবে। আপাতত ঘড়ি iPhone-এর সেশন ব্যবহার করে।
নিজস্ব সংযোগ
ঘড়ি নিজেই Telegram-এ সংযুক্ত হয় এবং iPhone বন্ধ থাকলেও চলে।
সংযোগ বিচ্ছিন্ন করুন
পাসওয়ার্ড
সাইন-ইন QR কোড
Telegram-এ সেটিংস, ডিভাইস ও ডেস্কটপ ডিভাইস যুক্ত করুন খুলে কোডটি স্ক্যান করুন।
QR কোড দেখান
iPhone-এর সাথে যুক্ত করুন
কোডের মেয়াদ শেষ। আরেকটি তৈরি করুন।
চ্যাট তালিকা আবার খুলুন।
iPhone-এ এক্সপোর্ট নিশ্চিত করুন।
iPhone-এ পুরো চ্যাট এক্সপোর্ট করুন
সংযুক্ত আলোচনা গ্রুপ
অপঠিত
বন্ধ বিষয়
কোনো বিষয় নেই।
আরও বিষয়
কী ও স্বয়ংক্রিয় মোছা
আগের বার্তা
এখনও কোনো বার্তা নেই।
অনুবাদ করুন
বার্তা অনুবাদ করুন
মূল দেখান
এই বিষয়টি শুধু পড়ার জন্য।
পঠিত
কোনো অনুবাদ নেই।
গোপন চ্যাট শুরু হয়েছে। তালিকায় ফিরে যান।
থাম্বনেইল
পোস্ট উপলব্ধ নয়।
খবরে ফিরুন
বিভাগ
আপনার জন্য
নতুন কোনো পোস্ট নেই।
ভিডিও: ফোনে দেখুন।
""",
    'th': """
ลิงก์บัญชีนาฬิกาในการตั้งค่า
การเชื่อมต่อเปลี่ยนไป
ออกจากระบบไม่ได้
ใช้โลโก้ของ iPhone
การออกแบบ
โลโก้
เปิด TeleGraph บน iPhone
จาก iPhone
การเชื่อมต่อของนาฬิกาเองจะมาในเวอร์ชันถัดไป ตอนนี้นาฬิกาใช้เซสชันของ iPhone
การเชื่อมต่อของตัวเอง
นาฬิกาเชื่อมต่อ Telegram ได้เองและใช้งานได้แม้ปิด iPhone
เลิกลิงก์
รหัสผ่าน
QR โค้ดสำหรับลงชื่อเข้าใช้
ใน Telegram ให้เปิดการตั้งค่า อุปกรณ์ และลิงก์อุปกรณ์เดสก์ท็อปเพื่อสแกนโค้ด
แสดง QR โค้ด
ลิงก์กับ iPhone
โค้ดหมดอายุแล้ว สร้างใหม่
เปิดรายการแชทอีกครั้ง
ยืนยันการส่งออกบน iPhone
ส่งออกแชททั้งหมดบน iPhone
กลุ่มสนทนาที่ลิงก์
ยังไม่อ่าน
หัวข้อที่ปิดแล้ว
ไม่มีหัวข้อ
หัวข้อเพิ่มเติม
คีย์และการทำลายตัวเอง
ข้อความก่อนหน้า
ยังไม่มีข้อความ
แปล
แปลข้อความ
แสดงต้นฉบับ
หัวข้อนี้อ่านได้อย่างเดียว
อ่านแล้ว
ไม่มีคำแปล
เริ่มแชทลับแล้ว กลับไปที่รายการ
ภาพย่อ
โพสต์ไม่พร้อมใช้งาน
กลับไปที่ข่าว
ส่วน
สำหรับคุณ
ไม่มีโพสต์ใหม่
วิดีโอ: ดูบนโทรศัพท์
""",
    'vi': """
Liên kết tài khoản đồng hồ trong Cài đặt.
Kết nối đã thay đổi.
Không thể đăng xuất.
Dùng logo của iPhone
Thiết kế
Logo
Mở TeleGraph trên iPhone.
Từ iPhone
Kết nối riêng của đồng hồ sẽ có trong phiên bản sau. Hiện đồng hồ dùng phiên của iPhone.
Kết nối riêng
Đồng hồ tự kết nối Telegram và hoạt động khi iPhone tắt.
Hủy liên kết
Mật khẩu
Mã QR đăng nhập
Trong Telegram, mở Cài đặt, Thiết bị và Liên kết thiết bị máy tính để quét mã.
Hiện mã QR
Liên kết với iPhone
Mã đã hết hạn. Hãy tạo mã khác.
Mở lại danh sách chat.
Xác nhận xuất trên iPhone.
Xuất toàn bộ chat trên iPhone
Nhóm thảo luận liên kết
chưa đọc
Chủ đề đã đóng
Không có chủ đề.
Thêm chủ đề
Khóa và tự hủy
Tin nhắn trước
Chưa có tin nhắn.
Dịch
Dịch tin nhắn
Hiện bản gốc
Chủ đề này chỉ đọc.
Đã đọc
Không có bản dịch.
Đã bắt đầu chat bí mật. Quay lại danh sách.
Hình thu nhỏ
Bài đăng không khả dụng.
Quay lại Tin tức
Mục
Dành cho bạn
Không có bài đăng mới.
Video: xem trên điện thoại.
""",
    'fil': """
I-link ang account ng relo sa Settings.
Nagbago ang koneksyon.
Hindi maka-sign out.
Gamitin ang logo ng iPhone
Disenyo
Mga logo
Buksan ang TeleGraph sa iPhone mo.
Mula sa iPhone
Darating sa susunod na bersyon ang sariling koneksyon ng relo. Sa ngayon, ginagamit ng relo ang session ng iPhone.
Sariling koneksyon
Kusang kumokonekta sa Telegram ang relo at gumagana kahit nakapatay ang iPhone.
I-unlink
Password
QR code para mag-sign in
Sa Telegram, buksan ang Settings, Devices, at Link Desktop Device para i-scan ang code.
Ipakita ang QR code
I-link sa iPhone
Nag-expire ang code. Gumawa ng bago.
Buksan muli ang listahan ng chat.
Kumpirmahin ang export sa iPhone mo.
I-export ang buong chat sa iPhone
Naka-link na discussion group
hindi pa nababasa
Saradong paksa
Walang paksa.
Iba pang paksa
Key at self-destruct
Mga naunang mensahe
Wala pang mensahe.
Isalin
Isalin ang mga mensahe
Ipakita ang orihinal
Read-only ang paksang ito.
Nabasa
Walang available na salin.
Nagsimula ang secret chat. Bumalik sa listahan.
Thumbnail
Hindi available ang post.
Bumalik sa Balita
Seksyon
Para sa iyo
Walang bagong post.
Video: panoorin sa telepono.
""",
}
ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = tuple(row.replace('aquest', 'este').replace('Tradueix', 'Traduïx').replace('Fes servir', 'Usa')
                            for row in ROWS['ca'])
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
