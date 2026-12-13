"""4.1 (Claude's points 15 and 16): «Edit profile», «Change photo» and «Use an emoji", as Telegram's.

One row per key, in the order of ``KEYS``. A key a desktop catalogue already translates keeps that text.
"""
from collections import ChainMap

KEYS = (
    'Edit profile',
    'Enter your name and add an optional profile photo.',
    'Bio',
    'Birthday',
    'Number',
    'Username',
    'Chat automation',
    'Off',
    'Add a bot to reply to messages on your behalf.',
    'Add another account',
    'Change photo',
    'Choose photo',
    'Take photo',
    'Use an emoji',
    'Remove photo',
    'You have no public channels',
    'Remove',
    'Personal channel',
    'Add',
    'Everyone can see your bio.',
    'Only your contacts can see your bio.',
    'Nobody can see your bio.',
    'Everyone can see your birthday.',
    'Only your contacts can see your birthday.',
    'Nobody can see your birthday.',
    '(with exceptions)',
    'Change',
    'Everyone',
    'Contacts only',
    'Nobody',
    'Show the year',
    'Remove birthday',
    'Remove bot',
    'Bot username',
    'More emoji',
    'Set',
    'Saved.',
    'You can choose a username on Telegram. People will be able to find you by it and contact you without knowing your phone number. You can use a–z, 0–9 and underscores; minimum length is 5 characters.',
)

_TEXT = {
    'es': """
Editar perfil
Pon tu nombre y añade una foto del perfil opcional.
Biografía
Cumpleaños
Número
Nombre de usuario
Automatización de chats
No
Añade un bot para que responda mensajes en tu nombre.
Añadir otra cuenta
Cambiar foto
Elegir foto
Hacer foto
Usar un emoji
Eliminar foto
No tienes canales públicos
Eliminar
Canal personal
Añadir
Todos pueden ver tu biografía.
Solo tus contactos pueden ver tu biografía.
Nadie puede ver tu biografía.
Todos pueden ver tu cumpleaños.
Solo tus contactos pueden ver tu cumpleaños.
Nadie puede ver tu cumpleaños.
(con excepciones)
Cambiar
Todos
Mis contactos
Nadie
Mostrar el año
Eliminar cumpleaños
Quitar bot
Usuario del bot
Más emoji
Establecer
Guardado.
Puedes elegir un nombre de usuario en Telegram. Otras personas podrán encontrarte por ese nombre y contactarte sin saber tu número de teléfono. Puedes usar a–z, 0–9 y guiones bajos. La longitud mínima es de 5 caracteres.
""",
    'ca': """
Edita el perfil
Escriu el teu nom i afegeix una foto de perfil opcional.
Biografia
Aniversari
Número
Nom d’usuari
Automatització de xats
No
Afegeix un bot perquè respongui missatges en nom teu.
Afegeix un altre compte
Canvia la foto
Tria una foto
Fes una foto
Fes servir un emoji
Elimina la foto
No tens canals públics
Elimina
Canal personal
Afegeix
Tothom pot veure la teva biografia.
Només els teus contactes poden veure la teva biografia.
Ningú no pot veure la teva biografia.
Tothom pot veure el teu aniversari.
Només els teus contactes poden veure el teu aniversari.
Ningú no pot veure el teu aniversari.
(amb excepcions)
Canvia
Tothom
Els meus contactes
Ningú
Mostra l’any
Elimina l’aniversari
Treu el bot
Nom d’usuari del bot
Més emojis
Estableix
Desat.
Pots triar un nom d’usuari a Telegram. Altres persones et podran trobar per aquest nom i contactar-te sense saber el teu número de telèfon. Pots fer servir a–z, 0–9 i guions baixos. La longitud mínima és de 5 caràcters.
""",
    'eu': """
Editatu profila
Idatzi zure izena eta gehitu profileko argazki bat, nahi baduzu.
Biografia
Urtebetetzea
Zenbakia
Erabiltzaile-izena
Txat-automatizazioa
Ez
Gehitu bot bat zure izenean mezuei erantzuteko.
Gehitu beste kontu bat
Aldatu argazkia
Aukeratu argazkia
Atera argazkia
Erabili emoji bat
Kendu argazkia
Ez duzu kanal publikorik
Kendu
Kanal pertsonala
Gehitu
Denek ikus dezakete zure biografia.
Zure kontaktuek bakarrik ikus dezakete zure biografia.
Inork ezin du ikusi zure biografia.
Denek ikus dezakete zure urtebetetzea.
Zure kontaktuek bakarrik ikus dezakete zure urtebetetzea.
Inork ezin du ikusi zure urtebetetzea.
(salbuespenekin)
Aldatu
Denak
Nire kontaktuak
Inor ez
Erakutsi urtea
Kendu urtebetetzea
Kendu bota
Botaren erabiltzaile-izena
Emoji gehiago
Ezarri
Gordeta.
Telegramen erabiltzaile-izen bat aukera dezakezu. Jendeak izen horren bidez aurkitu ahal izango zaitu eta zurekin harremanetan jarri zure telefono-zenbakia jakin gabe. a–z, 0–9 eta azpimarrak erabil ditzakezu. Gutxieneko luzera 5 karaktere da.
""",
    'gl': """
Editar perfil
Escribe o teu nome e engade unha foto de perfil opcional.
Biografía
Aniversario
Número
Nome de usuario
Automatización de conversas
Non
Engade un bot para que responda mensaxes no teu nome.
Engadir outra conta
Cambiar foto
Escoller foto
Facer foto
Usar un emoji
Eliminar foto
Non tes canles públicas
Eliminar
Canle persoal
Engadir
Todos poden ver a túa biografía.
Só os teus contactos poden ver a túa biografía.
Ninguén pode ver a túa biografía.
Todos poden ver o teu aniversario.
Só os teus contactos poden ver o teu aniversario.
Ninguén pode ver o teu aniversario.
(con excepcións)
Cambiar
Todos
Os meus contactos
Ninguén
Mostrar o ano
Eliminar aniversario
Quitar bot
Usuario do bot
Máis emoji
Establecer
Gardado.
Podes escoller un nome de usuario en Telegram. Outras persoas poderán atoparte por ese nome e contactar contigo sen saber o teu número de teléfono. Podes usar a–z, 0–9 e guións baixos. A lonxitude mínima é de 5 caracteres.
""",
    'oc-aran': """
Editar eth perfil
Escriu eth tòn nòm e apon ua fòto de perfil opcionau.
Biografia
Aniversari
Numèro
Nòm d’usuari
Automatizacion de convèrses
Non
Apon un bot entà que responi es messatges en tòn nòm.
Apondre un aute compte
Cambiar fòto
Causir fòto
Hèr ua fòto
Utilizar un emoji
Suprimir fòto
Non as canals publics
Suprimir
Canau personau
Apondre
Toti pòden veir era tua biografia.
Solament es tòns contactes pòden veir era tua biografia.
Arrés pòt veir era tua biografia.
Toti pòden veir eth tòn aniversari.
Solament es tòns contactes pòden veir eth tòn aniversari.
Arrés pòt veir eth tòn aniversari.
(damb excepcions)
Cambiar
Toti
Es mèns contactes
Arrés
Amuishar er an
Suprimir aniversari
Treir eth bot
Nòm d’usuari deth bot
Mès emoji
Establir
Guardat.
Pòs causir un nòm d’usuari en Telegram. Es auti te poderàn trapar damb aguest nòm e contactar-te sense saber eth tòn numèro de telefòn. Pòs utilizar a–z, 0–9 e barres baishes. Era longitud minima ei de 5 caractèrs.
""",
    'an': """
Editar perfil
Escribe o tuyo nombre y adhibe una foto de perfil opcional.
Biografía
Cumpleanyos
Numero
Nombre d’usuario
Automatización de chats
No
Adhibe un bot pa que responda mensaches en o tuyo nombre.
Adhibir unatra cuenta
Cambiar foto
Trigar foto
Fer foto
Usar un emoji
Borrar foto
No tiens canals publicos
Borrar
Canal personal
Adhibir
Totz pueden veyer a tuya biografía.
Nomás os tuyos contactos pueden veyer a tuya biografía.
Dengún no puede veyer a tuya biografía.
Totz pueden veyer o tuyo cumpleanyos.
Nomás os tuyos contactos pueden veyer o tuyo cumpleanyos.
Dengún no puede veyer o tuyo cumpleanyos.
(con excepcions)
Cambiar
Totz
Os míos contactos
Dengún
Amostrar l’anyo
Borrar cumpleanyos
Quitar bot
Usuario d’o bot
Más emoji
Establir
Alzau.
Puetz trigar un nombre d’usuario en Telegram. A chent te podrá trobar por ixe nombre y contactar-te sin saber o tuyo numero de telefono. Puetz usar a–z, 0–9 y guions baixos. A longaria minima ye de 5 caracters.
""",
    'pt': """
Editar perfil
Introduza o seu nome e adicione uma foto de perfil opcional.
Biografia
Aniversário
Número
Nome de utilizador
Automatização de conversas
Desligado
Adicione um bot que responda a mensagens em seu nome.
Adicionar outra conta
Alterar foto
Escolher foto
Tirar foto
Usar um emoji
Remover foto
Não tem canais públicos
Remover
Canal pessoal
Adicionar
Todos podem ver a sua biografia.
Apenas os seus contactos podem ver a sua biografia.
Ninguém pode ver a sua biografia.
Todos podem ver o seu aniversário.
Apenas os seus contactos podem ver o seu aniversário.
Ninguém pode ver o seu aniversário.
(com exceções)
Alterar
Todos
Os meus contactos
Ninguém
Mostrar o ano
Remover aniversário
Remover bot
Nome de utilizador do bot
Mais emojis
Definir
Guardado.
Pode escolher um nome de utilizador no Telegram. As pessoas poderão encontrá-lo por esse nome e contactá-lo sem saber o seu número de telefone. Pode usar a–z, 0–9 e sublinhados. O comprimento mínimo é de 5 caracteres.
""",
    'it': """
Modifica profilo
Inserisci il tuo nome e aggiungi una foto profilo facoltativa.
Bio
Compleanno
Numero
Nome utente
Automazione chat
No
Aggiungi un bot che risponda ai messaggi al posto tuo.
Aggiungi un altro account
Cambia foto
Scegli foto
Scatta foto
Usa un’emoji
Rimuovi foto
Non hai canali pubblici
Rimuovi
Canale personale
Aggiungi
Tutti possono vedere la tua bio.
Solo i tuoi contatti possono vedere la tua bio.
Nessuno può vedere la tua bio.
Tutti possono vedere il tuo compleanno.
Solo i tuoi contatti possono vedere il tuo compleanno.
Nessuno può vedere il tuo compleanno.
(con eccezioni)
Cambia
Tutti
I miei contatti
Nessuno
Mostra l’anno
Rimuovi compleanno
Rimuovi bot
Nome utente del bot
Altre emoji
Imposta
Salvato.
Puoi scegliere un nome utente su Telegram. Le persone potranno trovarti con questo nome e contattarti senza conoscere il tuo numero di telefono. Puoi usare a–z, 0–9 e trattini bassi. La lunghezza minima è di 5 caratteri.
""",
    'fr': """
Modifier le profil
Saisissez votre nom et ajoutez une photo de profil si vous le souhaitez.
Bio
Anniversaire
Numéro
Nom d’utilisateur
Automatisation des discussions
Désactivé
Ajoutez un bot qui répond aux messages en votre nom.
Ajouter un autre compte
Changer de photo
Choisir une photo
Prendre une photo
Utiliser un émoji
Supprimer la photo
Vous n’avez aucun canal public
Supprimer
Canal personnel
Ajouter
Tout le monde peut voir votre bio.
Seuls vos contacts peuvent voir votre bio.
Personne ne peut voir votre bio.
Tout le monde peut voir votre anniversaire.
Seuls vos contacts peuvent voir votre anniversaire.
Personne ne peut voir votre anniversaire.
(avec exceptions)
Modifier
Tout le monde
Mes contacts
Personne
Afficher l’année
Supprimer l’anniversaire
Retirer le bot
Nom d’utilisateur du bot
Plus d’émojis
Définir
Enregistré.
Vous pouvez choisir un nom d’utilisateur sur Telegram. Les autres pourront vous trouver grâce à ce nom et vous contacter sans connaître votre numéro de téléphone. Vous pouvez utiliser a–z, 0–9 et des tirets bas. La longueur minimale est de 5 caractères.
""",
    'ro': """
Editează profilul
Introdu numele și adaugă o fotografie de profil opțională.
Biografie
Zi de naștere
Număr
Nume de utilizator
Automatizarea conversațiilor
Dezactivat
Adaugă un bot care să răspundă la mesaje în numele tău.
Adaugă alt cont
Schimbă fotografia
Alege fotografia
Fă o fotografie
Folosește un emoji
Elimină fotografia
Nu ai canale publice
Elimină
Canal personal
Adaugă
Toată lumea îți poate vedea biografia.
Doar contactele tale îți pot vedea biografia.
Nimeni nu îți poate vedea biografia.
Toată lumea îți poate vedea ziua de naștere.
Doar contactele tale îți pot vedea ziua de naștere.
Nimeni nu îți poate vedea ziua de naștere.
(cu excepții)
Schimbă
Toată lumea
Contactele mele
Nimeni
Afișează anul
Elimină ziua de naștere
Elimină botul
Numele de utilizator al botului
Mai multe emoji
Setează
Salvat.
Poți alege un nume de utilizator pe Telegram. Oamenii te vor putea găsi după acest nume și te vor putea contacta fără să-ți știe numărul de telefon. Poți folosi a–z, 0–9 și caractere de subliniere. Lungimea minimă este de 5 caractere.
""",
    'de': """
Profil bearbeiten
Gib deinen Namen ein und füge optional ein Profilbild hinzu.
Bio
Geburtstag
Nummer
Benutzername
Chat-Automatisierung
Aus
Füge einen Bot hinzu, der in deinem Namen auf Nachrichten antwortet.
Weiteres Konto hinzufügen
Bild ändern
Bild auswählen
Foto aufnehmen
Emoji verwenden
Bild entfernen
Du hast keine öffentlichen Kanäle
Entfernen
Persönlicher Kanal
Hinzufügen
Alle können deine Bio sehen.
Nur deine Kontakte können deine Bio sehen.
Niemand kann deine Bio sehen.
Alle können deinen Geburtstag sehen.
Nur deine Kontakte können deinen Geburtstag sehen.
Niemand kann deinen Geburtstag sehen.
(mit Ausnahmen)
Ändern
Alle
Meine Kontakte
Niemand
Jahr anzeigen
Geburtstag entfernen
Bot entfernen
Benutzername des Bots
Mehr Emoji
Festlegen
Gespeichert.
Du kannst auf Telegram einen Benutzernamen wählen. Andere können dich damit finden und dich kontaktieren, ohne deine Telefonnummer zu kennen. Du kannst a–z, 0–9 und Unterstriche verwenden. Die Mindestlänge beträgt 5 Zeichen.
""",
    'nl': """
Profiel bewerken
Voer je naam in en voeg eventueel een profielfoto toe.
Bio
Verjaardag
Nummer
Gebruikersnaam
Chatautomatisering
Uit
Voeg een bot toe die namens jou berichten beantwoordt.
Ander account toevoegen
Foto wijzigen
Foto kiezen
Foto maken
Emoji gebruiken
Foto verwijderen
Je hebt geen openbare kanalen
Verwijderen
Persoonlijk kanaal
Toevoegen
Iedereen kan je bio zien.
Alleen je contacten kunnen je bio zien.
Niemand kan je bio zien.
Iedereen kan je verjaardag zien.
Alleen je contacten kunnen je verjaardag zien.
Niemand kan je verjaardag zien.
(met uitzonderingen)
Wijzigen
Iedereen
Mijn contacten
Niemand
Jaar tonen
Verjaardag verwijderen
Bot verwijderen
Gebruikersnaam van bot
Meer emoji
Instellen
Opgeslagen.
Je kunt een gebruikersnaam kiezen op Telegram. Anderen kunnen je daarmee vinden en contact met je opnemen zonder je telefoonnummer te kennen. Je kunt a–z, 0–9 en underscores gebruiken. De minimale lengte is 5 tekens.
""",
    'sv': """
Redigera profil
Ange ditt namn och lägg till en profilbild om du vill.
Bio
Födelsedag
Nummer
Användarnamn
Chattautomatisering
Av
Lägg till en bot som svarar på meddelanden åt dig.
Lägg till ett annat konto
Byt bild
Välj bild
Ta bild
Använd en emoji
Ta bort bild
Du har inga offentliga kanaler
Ta bort
Personlig kanal
Lägg till
Alla kan se din bio.
Bara dina kontakter kan se din bio.
Ingen kan se din bio.
Alla kan se din födelsedag.
Bara dina kontakter kan se din födelsedag.
Ingen kan se din födelsedag.
(med undantag)
Ändra
Alla
Mina kontakter
Ingen
Visa året
Ta bort födelsedag
Ta bort bot
Botens användarnamn
Fler emoji
Ange
Sparat.
Du kan välja ett användarnamn på Telegram. Andra kan hitta dig med det och kontakta dig utan att känna till ditt telefonnummer. Du kan använda a–z, 0–9 och understreck. Minsta längd är 5 tecken.
""",
    'nb': """
Rediger profil
Skriv inn navnet ditt og legg til et profilbilde om du vil.
Bio
Bursdag
Nummer
Brukernavn
Chatteautomatisering
Av
Legg til en bot som svarer på meldinger på dine vegne.
Legg til en annen konto
Endre bilde
Velg bilde
Ta bilde
Bruk en emoji
Fjern bilde
Du har ingen offentlige kanaler
Fjern
Personlig kanal
Legg til
Alle kan se bioen din.
Bare kontaktene dine kan se bioen din.
Ingen kan se bioen din.
Alle kan se bursdagen din.
Bare kontaktene dine kan se bursdagen din.
Ingen kan se bursdagen din.
(med unntak)
Endre
Alle
Mine kontakter
Ingen
Vis året
Fjern bursdag
Fjern bot
Botens brukernavn
Flere emojier
Angi
Lagret.
Du kan velge et brukernavn på Telegram. Andre kan finne deg med det og kontakte deg uten å kjenne telefonnummeret ditt. Du kan bruke a–z, 0–9 og understreker. Minste lengde er 5 tegn.
""",
    'fi': """
Muokkaa profiilia
Kirjoita nimesi ja lisää halutessasi profiilikuva.
Bio
Syntymäpäivä
Numero
Käyttäjänimi
Keskustelujen automaatio
Pois
Lisää botti, joka vastaa viesteihin puolestasi.
Lisää toinen tili
Vaihda kuva
Valitse kuva
Ota kuva
Käytä emojia
Poista kuva
Sinulla ei ole julkisia kanavia
Poista
Henkilökohtainen kanava
Lisää
Kaikki näkevät biosi.
Vain yhteystietosi näkevät biosi.
Kukaan ei näe biotasi.
Kaikki näkevät syntymäpäiväsi.
Vain yhteystietosi näkevät syntymäpäiväsi.
Kukaan ei näe syntymäpäivääsi.
(poikkeuksin)
Vaihda
Kaikki
Yhteystietoni
Ei kukaan
Näytä vuosi
Poista syntymäpäivä
Poista botti
Botin käyttäjänimi
Lisää emojeja
Aseta
Tallennettu.
Voit valita Telegramissa käyttäjänimen. Muut voivat löytää sinut sen avulla ja ottaa sinuun yhteyttä tietämättä puhelinnumeroasi. Voit käyttää merkkejä a–z, 0–9 ja alaviivoja. Vähimmäispituus on 5 merkkiä.
""",
    'pl': """
Edytuj profil
Wpisz swoje imię i opcjonalnie dodaj zdjęcie profilowe.
Bio
Urodziny
Numer
Nazwa użytkownika
Automatyzacja czatów
Wyłączone
Dodaj bota, który będzie odpowiadał na wiadomości w Twoim imieniu.
Dodaj inne konto
Zmień zdjęcie
Wybierz zdjęcie
Zrób zdjęcie
Użyj emoji
Usuń zdjęcie
Nie masz kanałów publicznych
Usuń
Kanał osobisty
Dodaj
Wszyscy widzą Twoje bio.
Tylko Twoje kontakty widzą Twoje bio.
Nikt nie widzi Twojego bio.
Wszyscy widzą Twoje urodziny.
Tylko Twoje kontakty widzą Twoje urodziny.
Nikt nie widzi Twoich urodzin.
(z wyjątkami)
Zmień
Wszyscy
Moje kontakty
Nikt
Pokaż rok
Usuń urodziny
Usuń bota
Nazwa użytkownika bota
Więcej emoji
Ustaw
Zapisano.
Możesz wybrać nazwę użytkownika w Telegramie. Inni będą mogli Cię po niej znaleźć i skontaktować się z Tobą bez znajomości Twojego numeru telefonu. Możesz używać znaków a–z, 0–9 i podkreśleń. Minimalna długość to 5 znaków.
""",
    'ru': """
Изменить профиль
Введите имя и при желании добавьте фотографию профиля.
О себе
День рождения
Номер
Имя пользователя
Автоматизация чатов
Выкл.
Добавьте бота, который будет отвечать на сообщения от вашего имени.
Добавить ещё один аккаунт
Изменить фото
Выбрать фото
Сделать фото
Использовать эмодзи
Удалить фото
У вас нет публичных каналов
Удалить
Личный канал
Добавить
Все видят раздел «О себе».
Только ваши контакты видят раздел «О себе».
Никто не видит раздел «О себе».
Все видят ваш день рождения.
Только ваши контакты видят ваш день рождения.
Никто не видит ваш день рождения.
(с исключениями)
Изменить
Все
Мои контакты
Никто
Показывать год
Удалить день рождения
Удалить бота
Имя пользователя бота
Больше эмодзи
Установить
Сохранено.
Вы можете выбрать имя пользователя в Telegram. По нему вас смогут найти и связаться с вами, не зная вашего номера телефона. Можно использовать a–z, 0–9 и подчёркивания. Минимальная длина — 5 символов.
""",
    'uk': """
Редагувати профіль
Введіть ім’я та за бажанням додайте фото профілю.
Про себе
День народження
Номер
Ім’я користувача
Автоматизація чатів
Вимк.
Додайте бота, який відповідатиме на повідомлення від вашого імені.
Додати ще один акаунт
Змінити фото
Вибрати фото
Зробити фото
Використати емодзі
Видалити фото
У вас немає публічних каналів
Видалити
Особистий канал
Додати
Усі бачать розділ «Про себе».
Лише ваші контакти бачать розділ «Про себе».
Ніхто не бачить розділу «Про себе».
Усі бачать ваш день народження.
Лише ваші контакти бачать ваш день народження.
Ніхто не бачить вашого дня народження.
(з винятками)
Змінити
Усі
Мої контакти
Ніхто
Показувати рік
Видалити день народження
Видалити бота
Ім’я користувача бота
Більше емодзі
Встановити
Збережено.
Ви можете вибрати ім’я користувача в Telegram. За ним вас зможуть знайти й зв’язатися з вами, не знаючи вашого номера телефону. Можна використовувати a–z, 0–9 і підкреслення. Мінімальна довжина — 5 символів.
""",
    'be': """
Рэдагаваць профіль
Увядзіце імя і пры жаданні дадайце фота профілю.
Пра сябе
Дзень нараджэння
Нумар
Імя карыстальніка
Аўтаматызацыя чатаў
Выкл.
Дадайце бота, які будзе адказваць на паведамленні ад вашага імя.
Дадаць яшчэ адзін акаўнт
Змяніць фота
Выбраць фота
Зрабіць фота
Выкарыстаць эмодзі
Выдаліць фота
У вас няма публічных каналаў
Выдаліць
Асабісты канал
Дадаць
Усе бачаць раздзел «Пра сябе».
Толькі вашы кантакты бачаць раздзел «Пра сябе».
Ніхто не бачыць раздзела «Пра сябе».
Усе бачаць ваш дзень нараджэння.
Толькі вашы кантакты бачаць ваш дзень нараджэння.
Ніхто не бачыць вашага дня нараджэння.
(з выключэннямі)
Змяніць
Усе
Мае кантакты
Ніхто
Паказваць год
Выдаліць дзень нараджэння
Выдаліць бота
Імя карыстальніка бота
Больш эмодзі
Усталяваць
Захавана.
Вы можаце выбраць імя карыстальніка ў Telegram. Па ім вас змогуць знайсці і звязацца з вамі, не ведаючы вашага нумара тэлефона. Можна выкарыстоўваць a–z, 0–9 і падкрэсліванні. Мінімальная даўжыня — 5 сімвалаў.
""",
    'el': """
Επεξεργασία προφίλ
Εισαγάγετε το όνομά σας και προσθέστε προαιρετικά μια φωτογραφία προφίλ.
Βιογραφικό
Γενέθλια
Αριθμός
Όνομα χρήστη
Αυτοματοποίηση συνομιλιών
Ανενεργό
Προσθέστε ένα bot που απαντά στα μηνύματα εκ μέρους σας.
Προσθήκη άλλου λογαριασμού
Αλλαγή φωτογραφίας
Επιλογή φωτογραφίας
Λήψη φωτογραφίας
Χρήση emoji
Αφαίρεση φωτογραφίας
Δεν έχετε δημόσια κανάλια
Αφαίρεση
Προσωπικό κανάλι
Προσθήκη
Όλοι μπορούν να δουν το βιογραφικό σας.
Μόνο οι επαφές σας μπορούν να δουν το βιογραφικό σας.
Κανείς δεν μπορεί να δει το βιογραφικό σας.
Όλοι μπορούν να δουν τα γενέθλιά σας.
Μόνο οι επαφές σας μπορούν να δουν τα γενέθλιά σας.
Κανείς δεν μπορεί να δει τα γενέθλιά σας.
(με εξαιρέσεις)
Αλλαγή
Όλοι
Οι επαφές μου
Κανείς
Εμφάνιση έτους
Αφαίρεση γενεθλίων
Αφαίρεση bot
Όνομα χρήστη του bot
Περισσότερα emoji
Ορισμός
Αποθηκεύτηκε.
Μπορείτε να επιλέξετε ένα όνομα χρήστη στο Telegram. Οι άλλοι θα μπορούν να σας βρίσκουν με αυτό και να επικοινωνούν μαζί σας χωρίς να γνωρίζουν τον αριθμό τηλεφώνου σας. Μπορείτε να χρησιμοποιήσετε a–z, 0–9 και κάτω παύλες. Το ελάχιστο μήκος είναι 5 χαρακτήρες.
""",
    'ar': """
تعديل الملف الشخصي
أدخل اسمك وأضف صورة للملف الشخصي إن أردت.
نبذة
عيد الميلاد
الرقم
اسم المستخدم
أتمتة المحادثات
متوقف
أضف بوتًا يرد على الرسائل نيابةً عنك.
إضافة حساب آخر
تغيير الصورة
اختيار صورة
التقاط صورة
استخدام رمز تعبيري
إزالة الصورة
ليست لديك قنوات عامة
إزالة
القناة الشخصية
إضافة
يمكن للجميع رؤية نبذتك.
جهات اتصالك فقط يمكنها رؤية نبذتك.
لا أحد يمكنه رؤية نبذتك.
يمكن للجميع رؤية عيد ميلادك.
جهات اتصالك فقط يمكنها رؤية عيد ميلادك.
لا أحد يمكنه رؤية عيد ميلادك.
(مع استثناءات)
تغيير
الجميع
جهات اتصالي
لا أحد
إظهار السنة
إزالة عيد الميلاد
إزالة البوت
اسم مستخدم البوت
المزيد من الرموز التعبيرية
تعيين
تم الحفظ.
يمكنك اختيار اسم مستخدم في تيليجرام. سيتمكن الآخرون من العثور عليك من خلاله والتواصل معك دون معرفة رقم هاتفك. يمكنك استخدام a–z و0–9 والشرطات السفلية. الحد الأدنى للطول 5 أحرف.
""",
    'he': """
עריכת פרופיל
יש להזין שם, ואפשר להוסיף תמונת פרופיל.
ביוגרפיה
יום הולדת
מספר
שם משתמש
אוטומציה של צ׳אטים
כבוי
אפשר להוסיף בוט שיענה להודעות בשמך.
הוספת חשבון נוסף
שינוי תמונה
בחירת תמונה
צילום תמונה
שימוש באמוג׳י
הסרת תמונה
אין לך ערוצים ציבוריים
הסרה
ערוץ אישי
הוספה
כולם יכולים לראות את הביוגרפיה שלך.
רק אנשי הקשר שלך יכולים לראות את הביוגרפיה שלך.
אף אחד לא יכול לראות את הביוגרפיה שלך.
כולם יכולים לראות את יום ההולדת שלך.
רק אנשי הקשר שלך יכולים לראות את יום ההולדת שלך.
אף אחד לא יכול לראות את יום ההולדת שלך.
(עם חריגים)
שינוי
כולם
אנשי הקשר שלי
אף אחד
הצגת השנה
הסרת יום ההולדת
הסרת הבוט
שם המשתמש של הבוט
עוד אמוג׳י
הגדרה
נשמר.
אפשר לבחור שם משתמש בטלגרם. אחרים יוכלו למצוא אותך לפיו וליצור איתך קשר בלי לדעת את מספר הטלפון שלך. אפשר להשתמש ב־a–z, ב־0–9 ובקווים תחתונים. האורך המינימלי הוא 5 תווים.
""",
    'ur': """
پروفائل میں ترمیم کریں
اپنا نام درج کریں اور چاہیں تو پروفائل تصویر شامل کریں۔
تعارف
سالگرہ
نمبر
صارف نام
چیٹ آٹومیشن
بند
ایک بوٹ شامل کریں جو آپ کی جانب سے پیغامات کا جواب دے۔
دوسرا اکاؤنٹ شامل کریں
تصویر تبدیل کریں
تصویر منتخب کریں
تصویر کھینچیں
ایموجی استعمال کریں
تصویر ہٹائیں
آپ کا کوئی عوامی چینل نہیں ہے
ہٹائیں
ذاتی چینل
شامل کریں
سب آپ کا تعارف دیکھ سکتے ہیں۔
صرف آپ کے روابط آپ کا تعارف دیکھ سکتے ہیں۔
کوئی بھی آپ کا تعارف نہیں دیکھ سکتا۔
سب آپ کی سالگرہ دیکھ سکتے ہیں۔
صرف آپ کے روابط آپ کی سالگرہ دیکھ سکتے ہیں۔
کوئی بھی آپ کی سالگرہ نہیں دیکھ سکتا۔
(استثنا کے ساتھ)
تبدیل کریں
سب
میرے روابط
کوئی نہیں
سال دکھائیں
سالگرہ ہٹائیں
بوٹ ہٹائیں
بوٹ کا صارف نام
مزید ایموجی
سیٹ کریں
محفوظ ہو گیا۔
آپ ٹیلی گرام پر ایک صارف نام منتخب کر سکتے ہیں۔ لوگ اس کے ذریعے آپ کو تلاش کر سکیں گے اور آپ کا فون نمبر جانے بغیر آپ سے رابطہ کر سکیں گے۔ آپ a–z، 0–9 اور انڈر اسکور استعمال کر سکتے ہیں۔ کم از کم لمبائی 5 حروف ہے۔
""",
    'hi': """
प्रोफ़ाइल संपादित करें
अपना नाम डालें और चाहें तो प्रोफ़ाइल फ़ोटो जोड़ें।
बायो
जन्मदिन
नंबर
यूज़रनेम
चैट ऑटोमेशन
बंद
एक बॉट जोड़ें जो आपकी ओर से संदेशों का जवाब दे।
दूसरा खाता जोड़ें
फ़ोटो बदलें
फ़ोटो चुनें
फ़ोटो लें
इमोजी का उपयोग करें
फ़ोटो हटाएँ
आपका कोई सार्वजनिक चैनल नहीं है
हटाएँ
निजी चैनल
जोड़ें
सभी आपका बायो देख सकते हैं।
केवल आपके संपर्क आपका बायो देख सकते हैं।
कोई भी आपका बायो नहीं देख सकता।
सभी आपका जन्मदिन देख सकते हैं।
केवल आपके संपर्क आपका जन्मदिन देख सकते हैं।
कोई भी आपका जन्मदिन नहीं देख सकता।
(अपवादों के साथ)
बदलें
सभी
मेरे संपर्क
कोई नहीं
वर्ष दिखाएँ
जन्मदिन हटाएँ
बॉट हटाएँ
बॉट का यूज़रनेम
और इमोजी
सेट करें
सहेजा गया।
आप Telegram पर एक यूज़रनेम चुन सकते हैं। लोग इसके ज़रिए आपको ढूँढ सकेंगे और आपका फ़ोन नंबर जाने बिना आपसे संपर्क कर सकेंगे। आप a–z, 0–9 और अंडरस्कोर का उपयोग कर सकते हैं। न्यूनतम लंबाई 5 वर्ण है।
""",
    'bn': """
প্রোফাইল সম্পাদনা
আপনার নাম লিখুন এবং চাইলে একটি প্রোফাইল ছবি যোগ করুন।
বায়ো
জন্মদিন
নম্বর
ইউজারনেম
চ্যাট অটোমেশন
বন্ধ
আপনার হয়ে বার্তার উত্তর দিতে একটি বট যোগ করুন।
আরেকটি অ্যাকাউন্ট যোগ করুন
ছবি পরিবর্তন করুন
ছবি বেছে নিন
ছবি তুলুন
ইমোজি ব্যবহার করুন
ছবি সরান
আপনার কোনো পাবলিক চ্যানেল নেই
সরান
ব্যক্তিগত চ্যানেল
যোগ করুন
সবাই আপনার বায়ো দেখতে পারবেন।
শুধু আপনার পরিচিতিরা আপনার বায়ো দেখতে পারবেন।
কেউ আপনার বায়ো দেখতে পারবেন না।
সবাই আপনার জন্মদিন দেখতে পারবেন।
শুধু আপনার পরিচিতিরা আপনার জন্মদিন দেখতে পারবেন।
কেউ আপনার জন্মদিন দেখতে পারবেন না।
(ব্যতিক্রমসহ)
পরিবর্তন করুন
সবাই
আমার পরিচিতিরা
কেউ না
বছর দেখান
জন্মদিন সরান
বট সরান
বটের ইউজারনেম
আরও ইমোজি
সেট করুন
সংরক্ষিত হয়েছে।
আপনি Telegram-এ একটি ইউজারনেম বেছে নিতে পারেন। লোকেরা এটি দিয়ে আপনাকে খুঁজে পাবে এবং আপনার ফোন নম্বর না জেনেই আপনার সঙ্গে যোগাযোগ করতে পারবে। আপনি a–z, 0–9 এবং আন্ডারস্কোর ব্যবহার করতে পারেন। সর্বনিম্ন দৈর্ঘ্য ৫টি অক্ষর।
""",
    'th': """
แก้ไขโปรไฟล์
ใส่ชื่อของคุณและเพิ่มรูปโปรไฟล์ได้ตามต้องการ
ไบโอ
วันเกิด
หมายเลข
ชื่อผู้ใช้
ระบบตอบแชทอัตโนมัติ
ปิด
เพิ่มบอตเพื่อตอบข้อความแทนคุณ
เพิ่มบัญชีอื่น
เปลี่ยนรูป
เลือกรูป
ถ่ายรูป
ใช้อีโมจิ
ลบรูป
คุณไม่มีช่องสาธารณะ
ลบ
ช่องส่วนตัว
เพิ่ม
ทุกคนเห็นไบโอของคุณได้
เฉพาะผู้ติดต่อของคุณเท่านั้นที่เห็นไบโอของคุณได้
ไม่มีใครเห็นไบโอของคุณได้
ทุกคนเห็นวันเกิดของคุณได้
เฉพาะผู้ติดต่อของคุณเท่านั้นที่เห็นวันเกิดของคุณได้
ไม่มีใครเห็นวันเกิดของคุณได้
(มีข้อยกเว้น)
เปลี่ยน
ทุกคน
ผู้ติดต่อของฉัน
ไม่มีใคร
แสดงปี
ลบวันเกิด
ลบบอต
ชื่อผู้ใช้ของบอต
อีโมจิเพิ่มเติม
ตั้งค่า
บันทึกแล้ว
คุณสามารถเลือกชื่อผู้ใช้บน Telegram ได้ ผู้อื่นจะค้นหาคุณด้วยชื่อนี้และติดต่อคุณได้โดยไม่ต้องรู้หมายเลขโทรศัพท์ของคุณ คุณใช้ a–z, 0–9 และขีดล่างได้ ความยาวขั้นต่ำคือ 5 ตัวอักษร
""",
    'vi': """
Sửa hồ sơ
Nhập tên của bạn và thêm ảnh hồ sơ nếu muốn.
Tiểu sử
Sinh nhật
Số điện thoại
Tên người dùng
Tự động hóa trò chuyện
Tắt
Thêm bot để trả lời tin nhắn thay cho bạn.
Thêm tài khoản khác
Đổi ảnh
Chọn ảnh
Chụp ảnh
Dùng emoji
Xóa ảnh
Bạn không có kênh công khai nào
Xóa
Kênh cá nhân
Thêm
Mọi người đều xem được tiểu sử của bạn.
Chỉ danh bạ của bạn mới xem được tiểu sử của bạn.
Không ai xem được tiểu sử của bạn.
Mọi người đều xem được sinh nhật của bạn.
Chỉ danh bạ của bạn mới xem được sinh nhật của bạn.
Không ai xem được sinh nhật của bạn.
(có ngoại lệ)
Thay đổi
Mọi người
Danh bạ của tôi
Không ai
Hiện năm sinh
Xóa sinh nhật
Gỡ bot
Tên người dùng của bot
Emoji khác
Đặt
Đã lưu.
Bạn có thể chọn tên người dùng trên Telegram. Mọi người có thể tìm bạn bằng tên này và liên hệ với bạn mà không cần biết số điện thoại của bạn. Bạn có thể dùng a–z, 0–9 và dấu gạch dưới. Độ dài tối thiểu là 5 ký tự.
""",
    'fil': """
I-edit ang profile
Ilagay ang pangalan mo at magdagdag ng profile photo kung gusto mo.
Bio
Kaarawan
Numero
Username
Awtomasyon ng chat
Naka-off
Magdagdag ng bot na sasagot sa mga mensahe para sa iyo.
Magdagdag ng ibang account
Palitan ang larawan
Pumili ng larawan
Kumuha ng larawan
Gumamit ng emoji
Alisin ang larawan
Wala kang mga pampublikong channel
Alisin
Personal na channel
Idagdag
Makikita ng lahat ang iyong bio.
Ang mga contact mo lang ang makakakita ng iyong bio.
Walang makakakita ng iyong bio.
Makikita ng lahat ang iyong kaarawan.
Ang mga contact mo lang ang makakakita ng iyong kaarawan.
Walang makakakita ng iyong kaarawan.
(may mga eksepsiyon)
Palitan
Lahat
Mga contact ko
Walang sinuman
Ipakita ang taon
Alisin ang kaarawan
Alisin ang bot
Username ng bot
Higit pang emoji
Itakda
Nai-save.
Maaari kang pumili ng username sa Telegram. Mahahanap ka ng ibang tao gamit ito at makakausap ka nila nang hindi alam ang numero ng telepono mo. Maaari mong gamitin ang a–z, 0–9 at underscore. Ang pinakamaikling haba ay 5 character.
""",
    'zh-Hans': """
编辑资料
输入你的名字，并可添加一张头像。
个人简介
生日
号码
用户名
聊天自动化
关闭
添加一个机器人，代你回复消息。
添加其他账号
更换照片
选择照片
拍照
使用表情符号
删除照片
你没有公开频道
移除
个人频道
添加
所有人都可以看到你的个人简介。
只有你的联系人可以看到你的个人简介。
没有人可以看到你的个人简介。
所有人都可以看到你的生日。
只有你的联系人可以看到你的生日。
没有人可以看到你的生日。
（有例外）
更改
所有人
我的联系人
没有人
显示年份
删除生日
移除机器人
机器人用户名
更多表情
设置
已保存。
你可以在 Telegram 上设置用户名。设置后，别人无需知道你的手机号码，也能通过用户名找到你并联系你。可使用 a–z、0–9 和下划线，长度至少为 5 个字符。
""",
    'ja': """
プロフィールを編集
名前を入力し、必要に応じてプロフィール写真を追加してください。
自己紹介
誕生日
電話番号
ユーザー名
チャットの自動化
オフ
あなたの代わりにメッセージに返信するボットを追加します。
別のアカウントを追加
写真を変更
写真を選択
写真を撮る
絵文字を使う
写真を削除
公開チャンネルはありません
削除
パーソナルチャンネル
追加
自己紹介は全員に表示されます。
自己紹介は連絡先のみに表示されます。
自己紹介は誰にも表示されません。
誕生日は全員に表示されます。
誕生日は連絡先のみに表示されます。
誕生日は誰にも表示されません。
（例外あり）
変更
全員
連絡先
なし
年を表示
誕生日を削除
ボットを削除
ボットのユーザー名
その他の絵文字
設定
保存しました。
Telegramでユーザー名を設定できます。ほかの人はユーザー名であなたを検索し、電話番号を知らなくても連絡できるようになります。a–z、0–9、アンダースコアを使用でき、5文字以上で設定してください。
""",
    'ko': """
프로필 편집
이름을 입력하고 원하면 프로필 사진을 추가하세요.
소개
생일
전화번호
사용자명
채팅 자동화
끔
나 대신 메시지에 답장할 봇을 추가하세요.
다른 계정 추가
사진 변경
사진 선택
사진 촬영
이모지 사용
사진 삭제
공개 채널이 없습니다
삭제
개인 채널
추가
모든 사람이 내 소개를 볼 수 있습니다.
내 연락처만 내 소개를 볼 수 있습니다.
아무도 내 소개를 볼 수 없습니다.
모든 사람이 내 생일을 볼 수 있습니다.
내 연락처만 내 생일을 볼 수 있습니다.
아무도 내 생일을 볼 수 없습니다.
(예외 있음)
변경
모든 사람
내 연락처
아무도 없음
연도 표시
생일 삭제
봇 삭제
봇 사용자명
이모지 더 보기
설정
저장되었습니다.
Telegram에서 사용자명을 정할 수 있습니다. 다른 사람들이 사용자명으로 나를 찾고 전화번호를 몰라도 연락할 수 있습니다. a–z, 0–9, 밑줄을 사용할 수 있으며 최소 5자 이상이어야 합니다.
""",
}

ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = ROWS['ca']
ROWS['es-419'] = ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language


def values(language):
    return dict(zip(KEYS, ROWS[language], strict=True))


def install(catalogues):
    """Adds the texts a catalogue lacks; one it already has stays."""
    for language in ROWS:
        if language in catalogues:
            current = catalogues[language]
            missing = {key: text for key, text in values(language).items() if key not in current}
            if missing:
                catalogues[language] = ChainMap(missing, current)
