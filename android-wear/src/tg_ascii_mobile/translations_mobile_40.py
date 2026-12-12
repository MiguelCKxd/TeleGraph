"""4.0: «Diseños» (designs.py), and the downloads' «Pausando…» and «Pausada», in every language of the app. No I/O at import time.

Keys are the English texts the mobile index maps its Spanish keys to (see ``strings.MOBILE``).
``install`` layers them under the existing catalogues: entries already there always win."""
KEYS = (
    'Designs',
    'Web',
    'Classic',
    'Modern',
    'The interface of every TeleGraph version, drawn as a web page.',
    'The terminal look of TeleGraph, with the controls of the system itself.',
    'A rounded interface with the movements of the system.',
    'Soon you will be able to create, save, name and share your own designs.',
    'Options of the Classic and Modern designs',
    'Bar and menu material',
    'Opaque',
    'Translucent',
    'Speed of movements',
    'Fast',
    'Gentle',
    'Vibration',
    'Floating button',
    'Only in the Classic and Modern designs. All other appearance and personalization settings apply to every design.',
    # The welcome screen, the first time the app opens.
    'Choose your design',
    'You can change it at any time in Settings.',
    # 4.0 phase 3a: the states of a download that the web did not have.
    'Pausing…',
    'Paused',
    # 4.0: the contact card says when the person joined Telegram (account_age.py).
    'Joined Telegram',
    'Has you in their contacts',
    'Does not have you in their contacts',
    # 4.0 phase 3n: Settings sections the native designs still open in the web one.
    'This section opens in the Web design.',
    # Settings > App data on Android: the catalogues never had it.
    'Quit Tg-As',
    # 4.0 phase 3q: the heading of the stories not seen yet («Seen» is in translations_v351).
    'New',
    # Phase 3u: disconnect the paired television from a chat.
    'Disconnect Apple TV',
    # Phase 3t: window controls and the maximum number of open chats.
    'Resize',
    'Close a window before opening another.',
    # Phase 3w: the button that takes an incoming call («Answer» is the noun of polls in every
    # catalogue), and an error of the core that was never translated.
    'Accept',
    'This call is no longer active',
)

_TEXT = {
    'es': """
Diseños
Web
Clásico
Moderno
La interfaz de todas las versiones de TeleGraph, dibujada como una página web.
El aspecto de terminal de TeleGraph, con los controles del propio sistema.
Una interfaz redondeada con los movimientos del sistema.
Pronto podrás crear, guardar, nombrar y compartir tus propios diseños.
Opciones de los diseños Clásico y Moderno
Material de barras y menús
Opaco
Translúcido
Velocidad de los movimientos
Rápida
Suave
Vibración
Botón flotante
Solo en los diseños Clásico y Moderno. Todos los demás ajustes de apariencia y personalización se aplican a todos los diseños.
Elige tu diseño
Puedes cambiarlo cuando quieras en Ajustes.
Pausando…
Pausada
Se unió a Telegram
Te tiene en sus contactos
No te tiene en sus contactos
Esta sección se abre en el diseño Web.
Salir de Tg-As
Nuevas
Desconectar Apple TV
Cambiar tamaño
Cierra una ventana antes de abrir otra.
Contestar
Esta llamada ya no está activa
""",
    'ru': """
Дизайны
Веб
Классический
Современный
Интерфейс всех версий TeleGraph в виде веб-страницы.
Терминальный стиль TeleGraph с элементами управления самой системы.
Скруглённый интерфейс с анимациями системы.
Скоро вы сможете создавать, сохранять, называть свои дизайны и делиться ими.
Параметры дизайнов «Классический» и «Современный»
Материал панелей и меню
Непрозрачный
Полупрозрачный
Скорость движений
Быстрая
Плавная
Вибрация
Плавающая кнопка
Только в дизайнах «Классический» и «Современный». Все остальные настройки внешнего вида и персонализации применяются ко всем дизайнам.
Выберите дизайн
Его можно изменить в любой момент в настройках.
Приостановка…
Приостановлено
Регистрация в Telegram
Вы есть в контактах этого пользователя
Вас нет в контактах этого пользователя
Этот раздел открывается в дизайне «Веб».
Выйти из Tg-As
Новые
Отключить Apple TV
Изменить размер
Закройте одно окно, прежде чем открывать другое.
Ответить
Этот звонок больше не активен
""",
    'pl': """
Projekty
Web
Klasyczny
Nowoczesny
Interfejs wszystkich wersji TeleGraph, rysowany jako strona internetowa.
Terminalowy wygląd TeleGraph z kontrolkami samego systemu.
Zaokrąglony interfejs z ruchami systemu.
Wkrótce będzie można tworzyć, zapisywać, nazywać i udostępniać własne projekty.
Opcje projektów Klasyczny i Nowoczesny
Materiał pasków i menu
Nieprzezroczysty
Półprzezroczysty
Szybkość ruchów
Szybka
Łagodna
Wibracje
Pływający przycisk
Tylko w projektach Klasyczny i Nowoczesny. Wszystkie pozostałe ustawienia wyglądu i personalizacji dotyczą każdego projektu.
Wybierz swój projekt
Możesz go zmienić w dowolnej chwili w Ustawieniach.
Wstrzymywanie…
Wstrzymano
Rejestracja w Telegramie
Ma Cię w kontaktach
Nie ma Cię w kontaktach
Ta sekcja otwiera się w projekcie Web.
Zamknij Tg-As
Nowe
Odłącz Apple TV
Zmień rozmiar
Zamknij jedno okno, zanim otworzysz kolejne.
Odbierz
To połączenie nie jest już aktywne
""",
    'ca': """
Dissenys
Web
Clàssic
Modern
La interfície de totes les versions de TeleGraph, dibuixada com una pàgina web.
L'aspecte de terminal de TeleGraph, amb els controls del mateix sistema.
Una interfície arrodonida amb els moviments del sistema.
Aviat podràs crear, desar, anomenar i compartir els teus propis dissenys.
Opcions dels dissenys Clàssic i Modern
Material de barres i menús
Opac
Translúcid
Velocitat dels moviments
Ràpida
Suau
Vibració
Botó flotant
Només als dissenys Clàssic i Modern. La resta d'ajustos d'aparença i personalització s'apliquen a tots els dissenys.
Tria el teu disseny
El pots canviar quan vulguis a Configuració.
Posant en pausa…
En pausa
Es va unir a Telegram
Et té als seus contactes
No et té als seus contactes
Aquesta secció s'obre en el disseny Web.
Surt de Tg-As
Noves
Desconnecta l’Apple TV
Canvia la mida
Tanca una finestra abans d’obrir-ne una altra.
Respon
Aquesta trucada ja no està activa
""",
    'uk': """
Дизайни
Веб
Класичний
Сучасний
Інтерфейс усіх версій TeleGraph у вигляді вебсторінки.
Термінальний вигляд TeleGraph з елементами керування самої системи.
Заокруглений інтерфейс з рухами системи.
Незабаром ви зможете створювати, зберігати, називати й поширювати власні дизайни.
Параметри дизайнів «Класичний» і «Сучасний»
Матеріал панелей і меню
Непрозорий
Напівпрозорий
Швидкість рухів
Швидка
Плавна
Вібрація
Плаваюча кнопка
Лише в дизайнах «Класичний» і «Сучасний». Усі інші налаштування вигляду й персоналізації застосовуються до всіх дизайнів.
Виберіть дизайн
Його можна змінити будь-коли в налаштуваннях.
Призупинення…
Призупинено
Реєстрація в Telegram
Ви є в контактах цього користувача
Вас немає в контактах цього користувача
Цей розділ відкривається в дизайні «Веб».
Вийти з Tg-As
Нові
Від’єднати Apple TV
Змінити розмір
Закрийте одне вікно, перш ніж відкривати інше.
Відповісти
Цей дзвінок більше не активний
""",
    'zh-Hans': """
设计
网页
经典
现代
所有 TeleGraph 版本的界面，以网页形式绘制。
TeleGraph 的终端外观，使用系统自带的控件。
圆角界面，带有系统的动效。
很快你就可以创建、保存、命名并分享自己的设计。
经典和现代设计的选项
栏和菜单的材质
不透明
半透明
动作速度
快速
柔和
振动
悬浮按钮
仅适用于经典和现代设计。其他所有外观和个性化设置适用于所有设计。
选择你的设计
你可以随时在设置中更改。
正在暂停…
已暂停
加入 Telegram
对方已将你添加为联系人
对方未将你添加为联系人
此部分会在“网页”设计中打开。
退出 Tg-As
新的
断开 Apple TV 连接
调整大小
请先关闭一个窗口，再打开另一个。
接听
此通话已结束
""",
    'ko': """
디자인
웹
클래식
모던
모든 TeleGraph 버전의 인터페이스를 웹 페이지로 그립니다.
시스템 자체 컨트롤을 사용한 TeleGraph의 터미널 스타일입니다.
시스템의 움직임을 갖춘 둥근 인터페이스입니다.
곧 나만의 디자인을 만들고, 저장하고, 이름을 붙이고, 공유할 수 있습니다.
클래식 및 모던 디자인 옵션
막대와 메뉴의 재질
불투명
반투명
움직임 속도
빠르게
부드럽게
진동
플로팅 버튼
클래식 및 모던 디자인에서만 적용됩니다. 그 밖의 모든 모양 및 개인 설정은 모든 디자인에 적용됩니다.
디자인을 선택하세요
설정에서 언제든지 바꿀 수 있습니다.
일시정지 중…
일시정지됨
Telegram 가입
상대방의 연락처에 내가 있습니다
상대방의 연락처에 내가 없습니다
이 섹션은 웹 디자인에서 열립니다.
Tg-As 종료
새로운
Apple TV 연결 해제
크기 조절
다른 창을 열기 전에 창 하나를 닫으세요.
받기
이 통화는 더 이상 진행 중이 아닙니다
""",
    'ja': """
デザイン
ウェブ
クラシック
モダン
すべてのTeleGraphバージョンのインターフェースを、ウェブページとして表示します。
システム標準のコントロールを使った、TeleGraphのターミナル風の外観です。
システムの動きを持つ、角の丸いインターフェースです。
まもなく、自分のデザインを作成、保存、命名、共有できるようになります。
クラシックとモダンのデザインのオプション
バーとメニューの素材
不透明
半透明
動きの速さ
速い
ゆるやか
バイブレーション
フローティングボタン
クラシックとモダンのデザインのみ。その他の外観とカスタマイズの設定はすべてのデザインに適用されます。
デザインを選んでください
設定からいつでも変更できます。
一時停止しています…
一時停止中
Telegram 登録
相手の連絡先に登録されています
相手の連絡先に登録されていません
このセクションはウェブデザインで開きます。
Tg-As を終了
新着
Apple TVの接続を解除
サイズを変更
別のウインドウを開くには、先にウインドウを一つ閉じてください。
応答
この通話はすでに終了しています
""",
    'it': """
Design
Web
Classico
Moderno
L'interfaccia di tutte le versioni di TeleGraph, disegnata come una pagina web.
L'aspetto da terminale di TeleGraph, con i controlli del sistema stesso.
Un'interfaccia arrotondata con i movimenti del sistema.
Presto potrai creare, salvare, nominare e condividere i tuoi design.
Opzioni dei design Classico e Moderno
Materiale di barre e menu
Opaco
Traslucido
Velocità dei movimenti
Veloce
Morbida
Vibrazione
Pulsante mobile
Solo nei design Classico e Moderno. Tutte le altre impostazioni di aspetto e personalizzazione si applicano a ogni design.
Scegli il tuo design
Puoi cambiarlo quando vuoi nelle Impostazioni.
Messa in pausa…
In pausa
Su Telegram da
Ti ha tra i suoi contatti
Non ti ha tra i suoi contatti
Questa sezione si apre nel design Web.
Esci da Tg-As
Nuove
Scollega Apple TV
Ridimensiona
Chiudi una finestra prima di aprirne un’altra.
Rispondi
Questa chiamata non è più attiva
""",
    'pt': """
Designs
Web
Clássico
Moderno
A interface de todas as versões do TeleGraph, desenhada como uma página web.
O visual de terminal do TeleGraph, com os controles do próprio sistema.
Uma interface arredondada com os movimentos do sistema.
Em breve você poderá criar, salvar, nomear e compartilhar seus próprios designs.
Opções dos designs Clássico e Moderno
Material das barras e menus
Opaco
Translúcido
Velocidade dos movimentos
Rápida
Suave
Vibração
Botão flutuante
Apenas nos designs Clássico e Moderno. Todas as outras configurações de aparência e personalização se aplicam a todos os designs.
Escolha o seu design
Pode alterá-lo quando quiser nas Definições.
Pausando…
Pausado
Entrou no Telegram
Tem-te nos contactos
Não te tem nos contactos
Esta secção abre-se no design Web.
Sair do Tg-As
Novas
Desconectar a Apple TV
Redimensionar
Feche uma janela antes de abrir outra.
Atender
Esta chamada já não está ativa
""",
    'el': """
Σχέδια
Ιστός
Κλασικό
Σύγχρονο
Η διεπαφή όλων των εκδόσεων του TeleGraph, σχεδιασμένη ως ιστοσελίδα.
Η εμφάνιση τερματικού του TeleGraph, με τα στοιχεία ελέγχου του ίδιου του συστήματος.
Μια στρογγυλεμένη διεπαφή με τις κινήσεις του συστήματος.
Σύντομα θα μπορείς να δημιουργείς, να αποθηκεύεις, να ονομάζεις και να μοιράζεσαι τα δικά σου σχέδια.
Επιλογές των σχεδίων Κλασικό και Σύγχρονο
Υλικό γραμμών και μενού
Αδιαφανές
Ημιδιαφανές
Ταχύτητα κινήσεων
Γρήγορη
Ήπια
Δόνηση
Αιωρούμενο κουμπί
Μόνο στα σχέδια Κλασικό και Σύγχρονο. Όλες οι άλλες ρυθμίσεις εμφάνισης και εξατομίκευσης ισχύουν για κάθε σχέδιο.
Επιλέξτε το σχέδιό σας
Μπορείτε να το αλλάξετε όποτε θέλετε στις Ρυθμίσεις.
Παύση…
Σε παύση
Εγγραφή στο Telegram
Σε έχει στις επαφές του
Δεν σε έχει στις επαφές του
Αυτή η ενότητα ανοίγει στο σχέδιο «Ιστός».
Έξοδος από το Tg-As
Νέες
Αποσύνδεση Apple TV
Αλλαγή μεγέθους
Κλείστε ένα παράθυρο πριν ανοίξετε άλλο.
Αποδοχή
Αυτή η κλήση δεν είναι πλέον ενεργή
""",
    'eu': """
Diseinuak
Weba
Klasikoa
Modernoa
TeleGraph-en bertsio guztietako interfazea, web orri gisa marraztua.
TeleGraph-en terminal itxura, sistemaren beraren kontrolekin.
Interfaze biribildua, sistemaren mugimenduekin.
Laster zure diseinuak sortu, gorde, izendatu eta partekatu ahal izango dituzu.
Diseinu Klasiko eta Modernoaren aukerak
Barren eta menuen materiala
Opakua
Zeharrargitsua
Mugimenduen abiadura
Azkarra
Leuna
Bibrazioa
Botoi flotatzailea
Diseinu Klasiko eta Modernoan bakarrik. Itxuraren eta pertsonalizazioaren gainerako ezarpen guztiak diseinu guztiei aplikatzen zaizkie.
Aukeratu zure diseinua
Nahi duzunean alda dezakezu Ezarpenetan.
Pausatzen…
Pausatuta
Telegramera batu zen
Bere kontaktuetan zaude
Ez zaude bere kontaktuetan
Atal hau Weba diseinuan irekitzen da.
Itxi Tg-As
Berriak
Deskonektatu Apple TV
Aldatu tamaina
Itxi leiho bat beste bat ireki aurretik.
Erantzun
Dei hau ez dago aktibo jada
""",
    'gl': """
Deseños
Web
Clásico
Moderno
A interface de todas as versións de TeleGraph, debuxada como unha páxina web.
O aspecto de terminal de TeleGraph, cos controis do propio sistema.
Unha interface arredondada cos movementos do sistema.
Axiña poderás crear, gardar, nomear e compartir os teus propios deseños.
Opcións dos deseños Clásico e Moderno
Material das barras e menús
Opaco
Translúcido
Velocidade dos movementos
Rápida
Suave
Vibración
Botón flotante
Só nos deseños Clásico e Moderno. Todos os demais axustes de aparencia e personalización aplícanse a todos os deseños.
Escolle o teu deseño
Podes cambialo cando queiras en Axustes.
Pausando…
En pausa
Uniuse a Telegram
Tente nos seus contactos
Non te ten nos seus contactos
Esta sección ábrese no deseño Web.
Saír de Tg-As
Novas
Desconectar o Apple TV
Cambiar o tamaño
Pecha unha xanela antes de abrir outra.
Responder
Esta chamada xa non está activa
""",
    'oc-aran': """
Dessenhs
Web
Classic
Modèrn
Era interfàcia de totes es versions de TeleGraph, dessenhada coma ua pagina web.
Er aspècte de terminau de TeleGraph, damb es contraròtles deth madeish sistèma.
Ua interfàcia arredonida damb es movements deth sistèma.
Lèu poderàs crear, sauvar, nomentar e partejar es tòns pròpris dessenhs.
Opcions des dessenhs Classic e Modèrn
Materiau des barres e menús
Opac
Translucid
Velocitat des movements
Rapida
Doça
Vibracion
Boton flotant
Solament enes dessenhs Classic e Modèrn. Toti es auti ajustaments d'aparença e personalizacion s'apliquen a toti es dessenhs.
Causís eth tòn dessenh
Lo pòs cambiar quan volgues en Paramètres.
Pausant…
En pausa
Inscripcion en Telegram
Te ten entre es sòns contactes
Non te ten entre es sòns contactes
Aguesta seccion s'daurís en dessenh Web.
Sortir de Tg-As
Naues
Desconnectar Apple TV
Cambiar era mida
Barra ua hièstra abans de daurir-ne ua auta.
Respóner
Aguesta cridada ja non ei activa
""",
    'an': """
Disenyos
Web
Clasico
Moderno
A interficie de todas as versions de TeleGraph, dibuixada como una pachina web.
L'aspecto de terminal de TeleGraph, con os controls d'o mesmo sistema.
Una interficie redondiada con os movimientos d'o sistema.
Luego podrás creyar, alzar, nombrar y compartir os tuyos propios disenyos.
Opcions d’os disenyos Clasico y Moderno
Material d’as barras y menús
Opaco
Translucido
Velocidat d’os movimientos
Rapida
Suau
Vibración
Botón flotant
Nomás en os disenyos Clasico y Moderno. Totz os atros achustes d’aparencia y personalización s’aplican a totz os disenyos.
Tría o tuyo disenyo
Puetz cambiar-lo quan quieras en Achustes.
Pausando…
Pausada
Rechistro en Telegram
Te tien en os suyos contactos
No te tien en os suyos contactos
Ista sección s'ubre en o disenyo Web.
Salir de Tg-As
Nuevas
Desconnectar Apple TV
Cambiar a grandaria
Zarra una finestra antes d’ubrir-ne unatra.
Responder
Ista clamada ya no ye activa
""",
    'ar': """
التصاميم
الويب
كلاسيكي
حديث
واجهة جميع إصدارات TeleGraph، مرسومة كصفحة ويب.
مظهر الطرفية في TeleGraph، مع عناصر التحكم الخاصة بالنظام نفسه.
واجهة بزوايا مستديرة مع حركات النظام.
قريبًا ستتمكن من إنشاء تصاميمك الخاصة وحفظها وتسميتها ومشاركتها.
خيارات التصميمين الكلاسيكي والحديث
مادة الأشرطة والقوائم
معتم
شبه شفاف
سرعة الحركات
سريعة
هادئة
الاهتزاز
زر عائم
في التصميمين الكلاسيكي والحديث فقط. تنطبق جميع إعدادات المظهر والتخصيص الأخرى على كل التصاميم.
اختر تصميمك
يمكنك تغييره في أي وقت من الإعدادات.
جارٍ الإيقاف المؤقت…
متوقف مؤقتًا
تاريخ الانضمام إلى Telegram
أنت ضمن جهات اتصال هذا الشخص
لست ضمن جهات اتصال هذا الشخص
يُفتح هذا القسم في تصميم الويب.
الخروج من Tg-As
الجديدة
قطع الاتصال بجهاز Apple TV
تغيير الحجم
أغلق نافذة قبل فتح نافذة أخرى.
رد
لم تعد هذه المكالمة نشطة
""",
    'fr': """
Designs
Web
Classique
Moderne
L'interface de toutes les versions de TeleGraph, dessinée comme une page web.
L'aspect terminal de TeleGraph, avec les commandes du système lui-même.
Une interface arrondie avec les mouvements du système.
Bientôt, vous pourrez créer, enregistrer, nommer et partager vos propres designs.
Options des designs Classique et Moderne
Matière des barres et menus
Opaque
Translucide
Vitesse des mouvements
Rapide
Douce
Vibration
Bouton flottant
Uniquement dans les designs Classique et Moderne. Tous les autres réglages d'apparence et de personnalisation s'appliquent à tous les designs.
Choisissez votre design
Vous pouvez le changer à tout moment dans les Réglages.
Mise en pause…
En pause
Sur Telegram depuis
Vous figurez dans ses contacts
Vous ne figurez pas dans ses contacts
Cette section s'ouvre dans le design Web.
Quitter Tg-As
Nouvelles
Déconnecter l’Apple TV
Redimensionner
Fermez une fenêtre avant d’en ouvrir une autre.
Répondre
Cet appel n'est plus actif
""",
    'nl': """
Ontwerpen
Web
Klassiek
Modern
De interface van alle TeleGraph-versies, getekend als webpagina.
De terminallook van TeleGraph, met de bedieningselementen van het systeem zelf.
Een afgeronde interface met de bewegingen van het systeem.
Binnenkort kun je je eigen ontwerpen maken, opslaan, een naam geven en delen.
Opties van de ontwerpen Klassiek en Modern
Materiaal van balken en menu’s
Ondoorzichtig
Doorschijnend
Snelheid van bewegingen
Snel
Zacht
Trillen
Zwevende knop
Alleen in de ontwerpen Klassiek en Modern. Alle andere instellingen voor uiterlijk en personalisatie gelden voor elk ontwerp.
Kies je ontwerp
Je kunt het altijd wijzigen in Instellingen.
Pauzeren…
Gepauzeerd
Lid van Telegram sinds
Je staat in de contacten van deze persoon
Je staat niet in de contacten van deze persoon
Dit onderdeel opent in het ontwerp Web.
Tg-As afsluiten
Nieuw
Verbinding met Apple TV verbreken
Formaat wijzigen
Sluit een venster voordat je een ander venster opent.
Opnemen
Dit gesprek is niet meer actief
""",
    'fi': """
Ulkoasut
Verkko
Klassinen
Moderni
Kaikkien TeleGraph-versioiden käyttöliittymä verkkosivuna piirrettynä.
TeleGraphin pääteulkoasu järjestelmän omilla säätimillä.
Pyöristetty käyttöliittymä järjestelmän liikkeillä.
Pian voit luoda, tallentaa, nimetä ja jakaa omia ulkoasujasi.
Klassisen ja modernin ulkoasun asetukset
Palkkien ja valikoiden materiaali
Läpinäkymätön
Läpikuultava
Liikkeiden nopeus
Nopea
Pehmeä
Värinä
Kelluva painike
Vain klassisessa ja modernissa ulkoasussa. Kaikki muut ulkoasu- ja mukautusasetukset koskevat kaikkia ulkoasuja.
Valitse ulkoasu
Voit vaihtaa sen milloin tahansa asetuksista.
Keskeytetään…
Keskeytetty
Liittyi Telegramiin
Olet tämän henkilön yhteystiedoissa
Et ole tämän henkilön yhteystiedoissa
Tämä osio avautuu Verkko-ulkoasussa.
Sulje Tg-As
Uudet
Katkaise Apple TV:n yhteys
Muuta kokoa
Sulje yksi ikkuna ennen toisen avaamista.
Vastaa
Tämä puhelu ei ole enää käynnissä
""",
    'be': """
Дызайны
Вэб
Класічны
Сучасны
Інтэрфейс усіх версій TeleGraph у выглядзе вэб-старонкі.
Тэрмінальны выгляд TeleGraph з элементамі кіравання самой сістэмы.
Закруглены інтэрфейс з рухамі сістэмы.
Хутка вы зможаце ствараць, захоўваць, называць і абагульваць уласныя дызайны.
Параметры дызайнаў «Класічны» і «Сучасны»
Матэрыял панэляў і меню
Непразрысты
Паўпразрысты
Хуткасць рухаў
Хуткая
Плаўная
Вібрацыя
Плывучая кнопка
Толькі ў дызайнах «Класічны» і «Сучасны». Усе астатнія налады выгляду і персаналізацыі прымяняюцца да ўсіх дызайнаў.
Выберыце дызайн
Яго можна змяніць у любы час у наладах.
Прыпыненне…
Прыпынена
Рэгістрацыя ў Telegram
Вы ёсць у кантактах гэтага карыстальніка
Вас няма ў кантактах гэтага карыстальніка
Гэты раздзел адкрываецца ў дызайне «Вэб».
Выйсці з Tg-As
Новыя
Адлучыць Apple TV
Змяніць памер
Закрыйце адно акно, перш чым адкрываць іншае.
Адказаць
Гэты званок больш не актыўны
""",
    'ro': """
Designuri
Web
Clasic
Modern
Interfața tuturor versiunilor TeleGraph, desenată ca o pagină web.
Aspectul de terminal al TeleGraph, cu comenzile sistemului însuși.
O interfață rotunjită, cu mișcările sistemului.
În curând vei putea crea, salva, denumi și partaja propriile designuri.
Opțiunile designurilor Clasic și Modern
Materialul barelor și meniurilor
Opac
Translucid
Viteza mișcărilor
Rapidă
Lină
Vibrație
Buton plutitor
Doar în designurile Clasic și Modern. Toate celelalte setări de aspect și personalizare se aplică fiecărui design.
Alegeți designul
Îl puteți schimba oricând din Setări.
Se pune pe pauză…
În pauză
Pe Telegram din
Te are în lista de contacte
Nu te are în lista de contacte
Această secțiune se deschide în designul Web.
Ieșire din Tg-As
Noi
Deconectează Apple TV
Redimensionează
Închide o fereastră înainte de a deschide alta.
Răspunde
Acest apel nu mai este activ
""",
    'sv': """
Designer
Webb
Klassisk
Modern
Gränssnittet från alla TeleGraph-versioner, ritat som en webbsida.
TeleGraphs terminalutseende, med systemets egna kontroller.
Ett rundat gränssnitt med systemets rörelser.
Snart kan du skapa, spara, namnge och dela dina egna designer.
Alternativ för designerna Klassisk och Modern
Material för fält och menyer
Ogenomskinlig
Genomskinlig
Rörelsernas hastighet
Snabb
Mjuk
Vibration
Flytande knapp
Endast i designerna Klassisk och Modern. Alla andra inställningar för utseende och anpassning gäller för alla designer.
Välj din design
Du kan ändra den när du vill i Inställningar.
Pausar…
Pausad
Gick med i Telegram
Du finns i personens kontakter
Du finns inte i personens kontakter
Det här avsnittet öppnas i designen Webb.
Avsluta Tg-As
Nya
Koppla från Apple TV
Ändra storlek
Stäng ett fönster innan du öppnar ett till.
Svara
Det här samtalet är inte längre aktivt
""",
    'nb': """
Design
Nett
Klassisk
Moderne
Grensesnittet fra alle TeleGraph-versjoner, tegnet som en nettside.
TeleGraphs terminalutseende, med systemets egne kontroller.
Et avrundet grensesnitt med systemets bevegelser.
Snart kan du lage, lagre, navngi og dele dine egne design.
Alternativer for designene Klassisk og Moderne
Materiale for linjer og menyer
Ugjennomsiktig
Gjennomskinnelig
Hastighet på bevegelser
Rask
Myk
Vibrering
Flytende knapp
Bare i designene Klassisk og Moderne. Alle andre innstillinger for utseende og tilpasning gjelder for alle design.
Velg design
Du kan endre det når som helst i Innstillinger.
Setter på pause…
Satt på pause
Ble med i Telegram
Du er i personens kontaktliste
Du er ikke i personens kontaktliste
Denne delen åpnes i designet Nett.
Avslutt Tg-As
Nye
Koble fra Apple TV
Endre størrelse
Lukk et vindu før du åpner et nytt.
Svar
Denne samtalen er ikke lenger aktiv
""",
    'hi': """
डिज़ाइन
वेब
क्लासिक
मॉडर्न
TeleGraph के सभी संस्करणों का इंटरफ़ेस, वेब पेज के रूप में बनाया गया।
TeleGraph का टर्मिनल रूप, सिस्टम के अपने नियंत्रणों के साथ।
सिस्टम की गतियों वाला, गोल किनारों वाला इंटरफ़ेस।
जल्द ही आप अपने डिज़ाइन बना, सहेज, नाम दे और साझा कर सकेंगे।
क्लासिक और मॉडर्न डिज़ाइन के विकल्प
बार और मेनू की सामग्री
अपारदर्शी
पारभासी
गतियों की रफ़्तार
तेज़
धीमी
कंपन
तैरता बटन
केवल क्लासिक और मॉडर्न डिज़ाइन में। रूप और वैयक्तिकरण की बाकी सभी सेटिंग्स हर डिज़ाइन पर लागू होती हैं।
अपना डिज़ाइन चुनें
आप इसे कभी भी सेटिंग्स में बदल सकते हैं।
रोका जा रहा है…
रोका गया
Telegram पर पंजीकरण
आप इस व्यक्ति के संपर्कों में हैं
आप इस व्यक्ति के संपर्कों में नहीं हैं
यह अनुभाग वेब डिज़ाइन में खुलता है।
Tg-As से बाहर निकलें
नई
Apple TV डिस्कनेक्ट करें
आकार बदलें
दूसरी विंडो खोलने से पहले एक विंडो बंद करें।
उठाएँ
यह कॉल अब सक्रिय नहीं है
""",
    'th': """
ดีไซน์
เว็บ
คลาสสิก
ทันสมัย
อินเทอร์เฟซของ TeleGraph ทุกเวอร์ชัน วาดเป็นหน้าเว็บ
รูปลักษณ์แบบเทอร์มินัลของ TeleGraph พร้อมตัวควบคุมของระบบเอง
อินเทอร์เฟซแบบมุมโค้งพร้อมการเคลื่อนไหวของระบบ
เร็ว ๆ นี้คุณจะสร้าง บันทึก ตั้งชื่อ และแชร์ดีไซน์ของคุณเองได้
ตัวเลือกของดีไซน์คลาสสิกและทันสมัย
วัสดุของแถบและเมนู
ทึบ
โปร่งแสง
ความเร็วของการเคลื่อนไหว
เร็ว
นุ่มนวล
การสั่น
ปุ่มลอย
เฉพาะดีไซน์คลาสสิกและทันสมัย การตั้งค่ารูปลักษณ์และการปรับแต่งอื่น ๆ ทั้งหมดใช้กับทุกดีไซน์
เลือกดีไซน์ของคุณ
คุณเปลี่ยนได้ทุกเมื่อในการตั้งค่า
กำลังหยุดชั่วคราว…
หยุดชั่วคราวแล้ว
เข้าร่วม Telegram
คุณอยู่ในรายชื่อผู้ติดต่อของบุคคลนี้
คุณไม่ได้อยู่ในรายชื่อผู้ติดต่อของบุคคลนี้
ส่วนนี้จะเปิดในดีไซน์เว็บ
ออกจาก Tg-As
ใหม่
ตัดการเชื่อมต่อ Apple TV
ปรับขนาด
ปิดหน้าต่างหนึ่งก่อนเปิดหน้าต่างใหม่
รับสาย
การโทรนี้สิ้นสุดแล้ว
""",
    'bn': """
ডিজাইন
ওয়েব
ক্লাসিক
আধুনিক
TeleGraph-এর সব সংস্করণের ইন্টারফেস, ওয়েব পেজ হিসেবে আঁকা।
TeleGraph-এর টার্মিনাল চেহারা, সিস্টেমের নিজস্ব নিয়ন্ত্রণ সহ।
সিস্টেমের গতিসহ গোলাকার ইন্টারফেস।
শীঘ্রই আপনি নিজের ডিজাইন তৈরি, সংরক্ষণ, নামকরণ ও শেয়ার করতে পারবেন।
ক্লাসিক ও আধুনিক ডিজাইনের বিকল্প
বার ও মেনুর উপাদান
অস্বচ্ছ
আধা-স্বচ্ছ
গতির দ্রুততা
দ্রুত
মৃদু
কম্পন
ভাসমান বোতাম
শুধু ক্লাসিক ও আধুনিক ডিজাইনে। চেহারা ও ব্যক্তিগতকরণের বাকি সব সেটিং প্রতিটি ডিজাইনে প্রযোজ্য।
আপনার ডিজাইন বেছে নিন
আপনি যেকোনো সময় সেটিংসে এটি বদলাতে পারবেন।
বিরতি দেওয়া হচ্ছে…
বিরতিতে আছে
Telegram-এ যোগদান
আপনি এই ব্যক্তির পরিচিতির তালিকায় আছেন
আপনি এই ব্যক্তির পরিচিতির তালিকায় নেই
এই অংশটি ওয়েব ডিজাইনে খোলে।
Tg-As থেকে বের হন
নতুন
Apple TV সংযোগ বিচ্ছিন্ন করুন
আকার পরিবর্তন করুন
আরেকটি উইন্ডো খোলার আগে একটি উইন্ডো বন্ধ করুন।
ধরুন
এই কলটি আর সক্রিয় নেই
""",
    'fil': """
Mga disenyo
Web
Klasiko
Moderno
Ang interface ng lahat ng bersyon ng TeleGraph, iginuhit bilang web page.
Ang terminal na hitsura ng TeleGraph, gamit ang sariling mga kontrol ng system.
Isang bilugang interface na may mga galaw ng system.
Malapit mo nang magawa, mai-save, mapangalanan at maibahagi ang sarili mong mga disenyo.
Mga opsyon ng mga disenyong Klasiko at Moderno
Materyal ng mga bar at menu
Malabo
Medyo naaaninag
Bilis ng mga galaw
Mabilis
Banayad
Pag-vibrate
Lumulutang na button
Sa mga disenyong Klasiko at Moderno lamang. Ang lahat ng iba pang setting ng hitsura at personalization ay para sa bawat disenyo.
Piliin ang iyong disenyo
Mapapalitan mo ito kahit kailan sa Mga Setting.
Pansamantalang ihinihinto…
Nakahinto
Sumali sa Telegram
Kasama ka sa mga contact niya
Hindi ka kasama sa mga contact niya
Bubukas ang seksyong ito sa disenyong Web.
Lumabas sa Tg-As
Bago
Idiskonekta ang Apple TV
Baguhin ang laki
Isara ang isang window bago magbukas ng isa pa.
Sagutin
Hindi na aktibo ang tawag na ito
""",
    'ur': """
ڈیزائن
ویب
کلاسک
جدید
TeleGraph کے تمام ورژنز کا انٹرفیس، ویب صفحے کی صورت میں۔
TeleGraph کی ٹرمینل شکل، سسٹم کے اپنے کنٹرولز کے ساتھ۔
سسٹم کی حرکات کے ساتھ گول کناروں والا انٹرفیس۔
جلد ہی آپ اپنے ڈیزائن بنا، محفوظ کر، نام دے اور شیئر کر سکیں گے۔
کلاسک اور جدید ڈیزائن کے اختیارات
بارز اور مینیو کا مواد
غیر شفاف
نیم شفاف
حرکات کی رفتار
تیز
نرم
ارتعاش
تیرتا بٹن
صرف کلاسک اور جدید ڈیزائن میں۔ ظاہری شکل اور ذاتی ترتیب کی باقی تمام سیٹنگز ہر ڈیزائن پر لاگو ہوتی ہیں۔
اپنا ڈیزائن منتخب کریں
آپ اسے کسی بھی وقت ترتیبات میں بدل سکتے ہیں۔
روکا جا رہا ہے…
روک دیا گیا
Telegram میں شمولیت
آپ اس شخص کے رابطوں میں ہیں
آپ اس شخص کے رابطوں میں نہیں ہیں
یہ حصہ ویب ڈیزائن میں کھلتا ہے۔
Tg-As سے باہر نکلیں
نئی
Apple TV منقطع کریں
سائز تبدیل کریں
دوسری ونڈو کھولنے سے پہلے ایک ونڈو بند کریں۔
جواب دیں
یہ کال اب فعال نہیں ہے
""",
    'vi': """
Thiết kế
Web
Cổ điển
Hiện đại
Giao diện của mọi phiên bản TeleGraph, được vẽ như một trang web.
Phong cách terminal của TeleGraph, với các điều khiển của chính hệ thống.
Giao diện bo tròn với chuyển động của hệ thống.
Sắp tới bạn sẽ có thể tạo, lưu, đặt tên và chia sẻ thiết kế của riêng mình.
Tùy chọn của thiết kế Cổ điển và Hiện đại
Chất liệu thanh và menu
Mờ đục
Trong mờ
Tốc độ chuyển động
Nhanh
Nhẹ nhàng
Rung
Nút nổi
Chỉ trong thiết kế Cổ điển và Hiện đại. Mọi cài đặt giao diện và cá nhân hóa khác áp dụng cho mọi thiết kế.
Chọn thiết kế của bạn
Bạn có thể đổi bất cứ lúc nào trong Cài đặt.
Đang tạm dừng…
Đã tạm dừng
Tham gia Telegram
Bạn có trong danh bạ của người này
Bạn không có trong danh bạ của người này
Mục này mở trong thiết kế Web.
Thoát Tg-As
Mới
Ngắt kết nối Apple TV
Đổi kích thước
Đóng một cửa sổ trước khi mở cửa sổ khác.
Trả lời
Cuộc gọi này không còn hoạt động
""",
    'he': """
עיצובים
אינטרנט
קלאסי
מודרני
הממשק של כל גרסאות TeleGraph, מצויר כדף אינטרנט.
מראה המסוף של TeleGraph, עם הפקדים של המערכת עצמה.
ממשק מעוגל עם התנועות של המערכת.
בקרוב תוכל ליצור, לשמור, לתת שם ולשתף עיצובים משלך.
אפשרויות של העיצובים קלאסי ומודרני
החומר של הסרגלים והתפריטים
אטום
שקוף למחצה
מהירות התנועות
מהירה
עדינה
רטט
כפתור צף
רק בעיצובים קלאסי ומודרני. כל שאר הגדרות המראה וההתאמה האישית חלות על כל העיצובים.
בחרו את העיצוב שלכם
אפשר לשנות אותו בכל עת בהגדרות.
משהה…
מושהה
הצטרפות ל-Telegram
השם שלך מופיע באנשי הקשר של המשתמש הזה
השם שלך לא מופיע באנשי הקשר של המשתמש הזה
הקטע הזה נפתח בעיצוב אינטרנט.
יציאה מ-Tg-As
חדשות
ניתוק Apple TV
שינוי גודל
יש לסגור חלון לפני פתיחת חלון נוסף.
מענה
השיחה הזו כבר לא פעילה
""",
}
ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = tuple(row.replace('desar', 'guardar') for row in ROWS['ca'])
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
