"""List, patterns, greetings, news and profile controls introduced in 5.2."""
from collections import ChainMap

ALIASES = {
    'Incluir archivados': 'Include archived chats',
    'Vista ampliada': 'Expanded view',
    'Intereses': 'Interests',
    'Añadir al perfil': 'Add to profile',
    'Música del perfil': 'Profile music',
}
KEYS = (
    'Gray background for pinned chats', 'Show peer colors', 'Colored silhouettes', 'Intensity', 'Rotation',
    'Business introduction', 'No messages yet', 'Send a message or tap the sticker', 'Restore default',
    *ALIASES.values(),
)

ROWS = {
    'es': (
        'Fondo gris para los chats fijados', 'Mostrar los colores elegidos por otros usuarios', 'Siluetas de colores', 'Intensidad', 'Rotación',
        'Presentación de Telegram Business', 'Aún no hay mensajes', 'Envía un mensaje o toca el sticker', 'Restaurar valores predeterminados',
        'Incluir archivados', 'Vista ampliada', 'Intereses', 'Añadir al perfil', 'Música del perfil',
    ),
    'ca': (
        'Fons gris per als xats fixats', 'Mostra els colors dels altres usuaris', 'Siluetes de colors', 'Intensitat', 'Rotació',
        'Presentació de Telegram Business', 'Encara no hi ha missatges', 'Envia un missatge o toca l’adhesiu', 'Restaura els valors predeterminats',
        'Inclou els arxivats', 'Vista ampliada', 'Interessos', 'Afegeix al perfil', 'Música del perfil',
    ),
    'fr': (
        'Fond gris pour les échanges épinglés', 'Afficher les couleurs des autres utilisateurs', 'Silhouettes colorées', 'Intensité', 'Rotation',
        'Présentation Telegram Business', 'Aucun message', 'Envoyez un message ou touchez l’autocollant', 'Rétablir les paramètres par défaut',
        'Inclure les discussions archivées', 'Vue agrandie', 'Centres d’intérêt', 'Ajouter au profil', 'Musique du profil',
    ),
    'it': (
        'Sfondo grigio per le chat fissate', 'Mostra i colori degli altri utenti', 'Sagome colorate', 'Intensità', 'Rotazione',
        'Presentazione Telegram Business', 'Ancora nessun messaggio', 'Invia un messaggio o tocca lo sticker', 'Ripristina predefiniti',
        'Includi chat archiviate', 'Vista espansa', 'Interessi', 'Aggiungi al profilo', 'Musica del profilo',
    ),
    'pt': (
        'Fundo cinzento nas conversas fixadas', 'Mostrar as cores dos outros utilizadores', 'Silhuetas coloridas', 'Intensidade', 'Rotação',
        'Apresentação do Telegram Business', 'Ainda não há mensagens', 'Envie uma mensagem ou toque no sticker', 'Restaurar predefinições',
        'Incluir conversas arquivadas', 'Vista expandida', 'Interesses', 'Adicionar ao perfil', 'Música do perfil',
    ),
    'de': (
        'Grauer Hintergrund für angeheftete Chats', 'Farben anderer Nutzer anzeigen', 'Farbige Silhouetten', 'Intensität', 'Drehung',
        'Telegram Business Begrüßung', 'Noch keine Nachrichten', 'Schreibe eine Nachricht oder tippe auf den Sticker', 'Standard wiederherstellen',
        'Archivierte Chats einbeziehen', 'Erweiterte Ansicht', 'Interessen', 'Zum Profil hinzufügen', 'Profilmusik',
    ),
    'ru': (
        'Серый фон закреплённых чатов', 'Показывать цвета других пользователей', 'Цветные силуэты', 'Интенсивность', 'Поворот',
        'Приветствие Telegram Business', 'Сообщений пока нет', 'Напишите сообщение или нажмите на стикер', 'Восстановить по умолчанию',
        'Включить архивные чаты', 'Расширенный вид', 'Интересы', 'Добавить в профиль', 'Музыка профиля',
    ),
    'pl': (
        'Szare tło przypiętych czatów', 'Pokaż kolory innych użytkowników', 'Kolorowe sylwetki', 'Intensywność', 'Obrót',
        'Prezentacja Telegram Business', 'Nie ma jeszcze wiadomości', 'Wyślij wiadomość lub dotknij naklejki', 'Przywróć ustawienia domyślne',
        'Uwzględnij zarchiwizowane czaty', 'Widok rozszerzony', 'Zainteresowania', 'Dodaj do profilu', 'Muzyka profilu',
    ),
    'uk': (
        'Сіре тло закріплених чатів', 'Показувати кольори інших користувачів', 'Кольорові силуети', 'Інтенсивність', 'Обертання',
        'Привітання Telegram Business', 'Поки немає повідомлень', 'Надішліть повідомлення або натисніть на наліпку', 'Відновити типові налаштування',
        'Включати архівовані чати', 'Розгорнутий вигляд', 'Інтереси', 'Додати до профілю', 'Музика профілю',
    ),
    'zh-Hans': (
        '置顶聊天使用灰色背景', '显示其他用户的颜色', '彩色剪影', '强度', '旋转',
        'Telegram 商业版介绍', '暂无消息', '发送消息或点击贴纸', '恢复默认设置',
        '包括已归档的聊天', '展开视图', '兴趣', '添加到个人资料', '个人资料音乐',
    ),
    'ko': (
        '고정한 대화에 회색 배경 사용', '다른 사용자의 색상 표시', '컬러 실루엣', '강도', '회전',
        '텔레그램 비즈니스 소개', '아직 메시지가 없습니다', '메시지를 보내거나 스티커를 누르세요', '기본값 복원',
        '보관된 대화 포함', '확장 보기', '관심사', '프로필에 추가', '프로필 음악',
    ),
    'ja': (
        '固定したチャットの背景をグレーにする', '他のユーザーの色を表示', 'カラーシルエット', '強度', '回転',
        'Telegram Business の紹介', 'まだメッセージはありません', 'メッセージを送信するかスタンプをタップしてください', '初期設定に戻す',
        'アーカイブ済みのチャットを含める', '拡大表示', '興味・関心', 'プロフィールに追加', 'プロフィールの音楽',
    ),
    'el': (
        'Γκρι φόντο για καρφιτσωμένες συνομιλίες', 'Εμφάνιση χρωμάτων άλλων χρηστών', 'Έγχρωμες σιλουέτες', 'Ένταση', 'Περιστροφή',
        'Παρουσίαση Telegram Business', 'Δεν υπάρχουν ακόμα μηνύματα', 'Στείλτε μήνυμα ή πατήστε το αυτοκόλλητο', 'Επαναφορά προεπιλογών',
        'Συμπερίληψη αρχειοθετημένων συνομιλιών', 'Εκτεταμένη προβολή', 'Ενδιαφέροντα', 'Προσθήκη στο προφίλ', 'Μουσική προφίλ',
    ),
    'eu': (
        'Atzeko plano grisa ainguratutako txatetan', 'Erakutsi beste erabiltzaileen koloreak', 'Koloretako siluetak', 'Intentsitatea', 'Biraketa',
        'Telegram Business aurkezpena', 'Oraindik ez dago mezurik', 'Bidali mezu bat edo sakatu eranskailua', 'Leheneratu balio lehenetsiak',
        'Sartu artxibatutako txatak', 'Ikuspegi zabaldua', 'Interesak', 'Gehitu profilean', 'Profileko musika',
    ),
    'gl': (
        'Fondo gris para os chats fixados', 'Amosar as cores doutros usuarios', 'Siluetas de cores', 'Intensidade', 'Rotación',
        'Presentación de Telegram Business', 'Aínda non hai mensaxes', 'Envía unha mensaxe ou toca o adhesivo', 'Restaurar os valores predeterminados',
        'Incluír os arquivados', 'Vista ampliada', 'Intereses', 'Engadir ao perfil', 'Música do perfil',
    ),
    'oc-aran': (
        'Hons gris entàs chats fixadi', 'Mostra es colors des auti usatgèrs', 'Siluetes de colors', 'Intensitat', 'Rotacion',
        'Presentacion de Telegram Business', 'Encara non i a messatges', 'Envia un messatge o toca er adhesiu', 'Restablís es valors predeterminadi',
        'Includís es arxivadi', 'Vista ampliada', 'Interèssi', 'Hig ath perfil', 'Musica deth perfil',
    ),
    'an': (
        'Fundo griso pa los chats fixaus', 'Amostrar as colors d’atros usuarios', 'Siluetas de colors', 'Intensidat', 'Rotación',
        'Presentación de Telegram Business', 'Encara no bi ha mensaches', 'Ninvia un mensache u toca l’apegatina', 'Restablir as valors predeterminadas',
        'Incluyir os archivaus', 'Vista ampliada', 'Intereses', 'Anyadir a lo perfil', 'Mosica d’o perfil',
    ),
    'ar': (
        'خلفية رمادية للمحادثات المثبتة', 'إظهار ألوان المستخدمين الآخرين', 'أشكال ملونة', 'الشدة', 'الدوران',
        'مقدمة تيليجرام للأعمال', 'لا توجد رسائل بعد', 'أرسل رسالة أو اضغط على الملصق', 'استعادة الإعدادات الافتراضية',
        'تضمين المحادثات المؤرشفة', 'عرض موسع', 'الاهتمامات', 'إضافة إلى الملف الشخصي', 'موسيقى الملف الشخصي',
    ),
    'nl': (
        'Grijze achtergrond voor vastgezette chats', 'Kleuren van andere gebruikers tonen', 'Gekleurde silhouetten', 'Intensiteit', 'Rotatie',
        'Introductie voor Telegram Business', 'Nog geen berichten', 'Stuur een bericht of tik op de sticker', 'Standaardwaarden herstellen',
        'Gearchiveerde chats opnemen', 'Uitgebreide weergave', 'Interesses', 'Toevoegen aan profiel', 'Profielmuziek',
    ),
    'fi': (
        'Harmaa tausta kiinnitetyille keskusteluille', 'Näytä muiden käyttäjien värit', 'Värilliset siluetit', 'Voimakkuus', 'Kierto',
        'Telegram Business -esittely', 'Ei vielä viestejä', 'Lähetä viesti tai napauta tarraa', 'Palauta oletukset',
        'Sisällytä arkistoidut keskustelut', 'Laajennettu näkymä', 'Kiinnostuksen kohteet', 'Lisää profiiliin', 'Profiilin musiikki',
    ),
    'be': (
        'Шэры фон замацаваных чатаў', 'Паказваць колеры іншых карыстальнікаў', 'Каляровыя сілуэты', 'Інтэнсіўнасць', 'Паварот',
        'Прывітанне Telegram Business', 'Паведамленняў яшчэ няма', 'Адпраўце паведамленне або націсніце на стыкер', 'Аднавіць стандартныя налады',
        'Уключаць архіўныя чаты', 'Разгорнуты выгляд', 'Інтарэсы', 'Дадаць у профіль', 'Музыка профілю',
    ),
    'ro': (
        'Fundal gri pentru conversațiile fixate', 'Arată culorile altor utilizatori', 'Siluete colorate', 'Intensitate', 'Rotire',
        'Prezentare Telegram Business', 'Încă nu există mesaje', 'Trimite un mesaj sau atinge autocolantul', 'Restabilește setările implicite',
        'Include conversațiile arhivate', 'Vizualizare extinsă', 'Interese', 'Adaugă la profil', 'Muzica profilului',
    ),
    'sv': (
        'Grå bakgrund för fästa chattar', 'Visa andra användares färger', 'Färgade silhuetter', 'Intensitet', 'Rotation',
        'Presentation för Telegram Business', 'Inga meddelanden än', 'Skicka ett meddelande eller tryck på dekalen', 'Återställ standardvärden',
        'Inkludera arkiverade chattar', 'Utökad vy', 'Intressen', 'Lägg till i profilen', 'Profilmusik',
    ),
    'nb': (
        'Grå bakgrunn for festede chatter', 'Vis fargene til andre brukere', 'Fargede silhuetter', 'Intensitet', 'Rotasjon',
        'Presentasjon for Telegram Business', 'Ingen meldinger ennå', 'Send en melding eller trykk på klistremerket', 'Gjenopprett standardverdiene',
        'Inkluder arkiverte chatter', 'Utvidet visning', 'Interesser', 'Legg til i profilen', 'Profilmusikk',
    ),
    'hi': (
        'पिन की गई चैट के लिए धूसर पृष्ठभूमि', 'अन्य उपयोगकर्ताओं के रंग दिखाएँ', 'रंगीन आकृतियाँ', 'तीव्रता', 'घुमाव',
        'Telegram Business का परिचय', 'अभी कोई संदेश नहीं है', 'संदेश भेजें या स्टिकर पर टैप करें', 'डिफ़ॉल्ट सेटिंग बहाल करें',
        'संग्रहीत चैट शामिल करें', 'विस्तृत दृश्य', 'रुचियाँ', 'प्रोफ़ाइल में जोड़ें', 'प्रोफ़ाइल संगीत',
    ),
    'th': (
        'พื้นหลังสีเทาสำหรับแชตที่ปักหมุด', 'แสดงสีของผู้ใช้คนอื่น', 'ภาพเงาสี', 'ความเข้ม', 'การหมุน',
        'แนะนำ Telegram Business', 'ยังไม่มีข้อความ', 'ส่งข้อความหรือแตะสติกเกอร์', 'คืนค่าเริ่มต้น',
        'รวมแชตที่เก็บถาวร', 'มุมมองแบบขยาย', 'ความสนใจ', 'เพิ่มไปยังโปรไฟล์', 'เพลงในโปรไฟล์',
    ),
    'bn': (
        'পিন করা চ্যাটের জন্য ধূসর পটভূমি', 'অন্য ব্যবহারকারীদের রং দেখান', 'রঙিন অবয়ব', 'তীব্রতা', 'ঘূর্ণন',
        'Telegram Business পরিচিতি', 'এখনও কোনো বার্তা নেই', 'বার্তা পাঠান বা স্টিকারে ট্যাপ করুন', 'ডিফল্ট সেটিংস ফিরিয়ে আনুন',
        'আর্কাইভ করা চ্যাট অন্তর্ভুক্ত করুন', 'বর্ধিত দৃশ্য', 'আগ্রহ', 'প্রোফাইলে যোগ করুন', 'প্রোফাইল সংগীত',
    ),
    'fil': (
        'Abong background para sa mga naka-pin na chat', 'Ipakita ang mga kulay ng ibang user', 'Makukulay na silweta', 'Tindi', 'Pag-ikot',
        'Pagpapakilala sa Telegram Business', 'Wala pang mensahe', 'Magpadala ng mensahe o i-tap ang sticker', 'Ibalik sa default',
        'Isama ang mga naka-archive na chat', 'Pinalawak na view', 'Mga interes', 'Idagdag sa profile', 'Musika ng profile',
    ),
    'ur': (
        'پن کی گئی چیٹس کے لیے سرمئی پس منظر', 'دوسرے صارفین کے رنگ دکھائیں', 'رنگین خاکے', 'شدت', 'گردش',
        'ٹیلیگرام بزنس کا تعارف', 'ابھی کوئی پیغام نہیں', 'پیغام بھیجیں یا اسٹیکر پر ٹیپ کریں', 'طے شدہ ترتیبات بحال کریں',
        'محفوظ شدہ چیٹس شامل کریں', 'توسیع شدہ منظر', 'دلچسپیاں', 'پروفائل میں شامل کریں', 'پروفائل موسیقی',
    ),
    'vi': (
        'Nền xám cho các cuộc trò chuyện đã ghim', 'Hiện màu của người dùng khác', 'Hình bóng có màu', 'Cường độ', 'Góc xoay',
        'Giới thiệu Telegram Business', 'Chưa có tin nhắn', 'Gửi tin nhắn hoặc chạm vào nhãn dán', 'Khôi phục mặc định',
        'Bao gồm cuộc trò chuyện đã lưu trữ', 'Chế độ xem mở rộng', 'Sở thích', 'Thêm vào hồ sơ', 'Nhạc hồ sơ',
    ),
    'he': (
        'רקע אפור לצ׳אטים נעוצים', 'הצגת הצבעים של משתמשים אחרים', 'צלליות צבעוניות', 'עוצמה', 'סיבוב',
        'היכרות עם Telegram Business', 'עדיין אין הודעות', 'שלחו הודעה או הקישו על המדבקה', 'שחזור ברירות המחדל',
        'הכללת צ׳אטים בארכיון', 'תצוגה מורחבת', 'תחומי עניין', 'הוספה לפרופיל', 'מוזיקת פרופיל',
    ),
}


def install(catalogues):
    for language, catalog in catalogues.items():
        labels = ROWS.get(language) or ROWS.get(language.split('-')[0])
        if labels is None:
            continue
        values = dict(zip(KEYS, labels))
        if language == 'es-x-andaluz':
            values['Profile music'] = 'Música der perfí'
        if isinstance(catalog, dict):
            catalog.update(values)
        else:
            catalogues[language] = ChainMap(values, catalog)
