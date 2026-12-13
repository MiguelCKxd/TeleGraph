"""4.2: Telegram chat themes, the theme editor and the emoji and sticker picker."""
from collections import ChainMap

KEYS = (
    'Telegram chat themes', 'Visible to everyone in this chat.', 'Keep the emoji and sticker picker open',
    'New theme', 'Edit theme', 'Theme name', 'Pattern', 'Accent', 'Animated', 'Colors', 'Brightness', 'Play gradient',
)

LABELS = {
    'es': (
        'Temas de chat de Telegram', 'Visible para todos los participantes del chat.',
        'Mantener abierto el selector de emoji y stickers',
        'Nuevo tema', 'Editar tema', 'Nombre del tema', 'Patrón', 'Realce', 'Animado', 'Colores', 'Brillo', 'Reproducir degradado',
    ),
    'ru': (
        'Темы чатов Telegram', 'Видно всем участникам этого чата.', 'Не закрывать панель эмодзи и стикеров',
        'Новая тема', 'Изменить тему', 'Название темы', 'Узор', 'Акцентный цвет', 'Анимация', 'Цвета', 'Яркость',
        'Запустить градиент',
    ),
    'pl': (
        'Motywy czatów Telegrama', 'Widoczne dla wszystkich na tym czacie.', 'Pozostaw panel emoji i naklejek otwarty',
        'Nowy motyw', 'Edytuj motyw', 'Nazwa motywu', 'Wzór', 'Kolor akcentu', 'Animacja', 'Kolory', 'Jasność',
        'Odtwórz gradient',
    ),
    'ca': (
        'Temes de xat del Telegram', 'Visible per a tots els participants del xat.',
        'Mantén obert el selector d’emojis i adhesius',
        'Tema nou', 'Edita el tema', 'Nom del tema', 'Patró', 'Color d’accent', 'Animat', 'Paleta de colors', 'Lluminositat',
        'Reprodueix el degradat',
    ),
    'uk': (
        'Теми чатів Telegram', 'Бачать усі учасники цього чату.', 'Залишати панель емодзі й наліпок відкритою',
        'Нова тема', 'Редагувати тему', 'Назва теми', 'Візерунок', 'Акцентний колір', 'Анімація', 'Кольори',
        'Яскравість', 'Відтворити градієнт',
    ),
    'zh-Hans': (
        'Telegram 聊天主题', '此聊天的所有成员均可见。', '保持表情符号和贴纸面板打开',
        '新建主题', '编辑主题', '主题名称', '图案', '强调色', '动画', '颜色', '亮度', '播放渐变动画',
    ),
    'ko': (
        '텔레그램 대화 테마', '이 대화의 모든 참여자에게 표시됩니다.', '이모지 및 스티커 선택 창을 열린 상태로 유지',
        '새 테마', '테마 편집', '테마 이름', '패턴', '강조색', '애니메이션', '색상', '밝기', '그라데이션 재생',
    ),
    'ja': (
        'Telegramのチャットテーマ', 'このチャットの参加者全員に表示されます。', '絵文字とステッカーの選択パネルを開いたままにする',
        '新しいテーマ', 'テーマを編集', 'テーマ名', 'パターン', 'アクセントカラー', 'アニメーション', '色', '明るさ', 'グラデーションを再生',
    ),
    'it': (
        'Temi delle chat di Telegram', 'Visibile a tutti i partecipanti di questa chat.',
        'Mantieni aperto il selettore di emoji e sticker',
        'Nuovo tema', 'Modifica tema', 'Nome del tema', 'Motivo', 'Colore in risalto', 'Animato', 'Colori',
        'Luminosità', 'Riproduci sfumatura',
    ),
    'pt': (
        'Temas de conversa do Telegram', 'Visível para todos os participantes desta conversa.',
        'Manter aberto o seletor de emojis e stickers',
        'Novo tema', 'Editar tema', 'Nome do tema', 'Padrão', 'Cor de destaque', 'Animado', 'Cores', 'Brilho',
        'Reproduzir gradiente',
    ),
    'el': (
        'Θέματα συνομιλιών του Telegram', 'Ορατό σε όλους τους συμμετέχοντες στη συνομιλία.',
        'Να παραμένει ανοιχτό το πλαίσιο επιλογής emoji και αυτοκόλλητων',
        'Νέο θέμα', 'Επεξεργασία θέματος', 'Όνομα θέματος', 'Μοτίβο', 'Χρώμα έμφασης', 'Κίνηση', 'Χρώματα',
        'Φωτεινότητα', 'Αναπαραγωγή διαβάθμισης',
    ),
    'eu': (
        'Telegrameko txat-gaiak', 'Txat honetako kide guztiek ikus dezakete.',
        'Mantendu irekita emojien eta eranskailuen hautatzailea',
        'Gai berria', 'Editatu gaia', 'Gaiaren izena', 'Eredua', 'Nabarmentzeko kolorea', 'Animatua', 'Koloreak',
        'Distira', 'Erreproduzitu gradientea',
    ),
    'gl': (
        'Temas de conversa de Telegram', 'Visible para todos os participantes nesta conversa.',
        'Manter aberto o selector de emojis e adhesivos',
        'Novo tema', 'Editar tema', 'Nome do tema', 'Patrón', 'Cor de realce', 'Animado', 'Cores', 'Brillo',
        'Reproducir degradado',
    ),
    'oc-aran': (
        'Tèmes de chat de Telegram', 'Visible entà toti es participants deth chat.',
        'Mantier dubèrt eth selector d’emojis e pegasolets',
        'Tèma nau', 'Editar eth tèma', 'Nòm deth tèma', 'Motiu', 'Color de relèu', 'Animat', 'Paleta de colors', 'Luminositat',
        'Reprodusir eth degradat',
    ),
    'an': (
        'Temas de chat de Telegram', 'Visible pa toz os participants d’iste chat.',
        'Mantener ubierto o selector d’emojis y apegatinas',
        'Nuevo tema', 'Editar tema', 'Nombre d’o tema', 'Patrón', 'Color de realce', 'Animau', 'Paleta de colors', 'Brilo',
        'Reproducir degradau',
    ),
    'ar': (
        'سمات محادثات تيليجرام', 'مرئي لجميع المشاركين في هذه المحادثة.',
        'إبقاء لوحة الرموز التعبيرية والملصقات مفتوحة',
        'سمة جديدة', 'تعديل السمة', 'اسم السمة', 'النقش', 'لون التمييز', 'متحرك', 'الألوان', 'السطوع',
        'تشغيل تدرج الألوان',
    ),
    'fr': (
        'Thèmes de discussion Telegram', 'Visible par tous les participants de cette discussion.',
        'Garder le sélecteur d’émojis et d’autocollants ouvert',
        'Nouveau thème', 'Modifier le thème', 'Nom du thème', 'Motif', 'Couleur d’accentuation', 'Animé', 'Couleurs',
        'Luminosité', 'Animer le dégradé',
    ),
    'nl': (
        'Telegram-chatthema’s', 'Zichtbaar voor iedereen in deze chat.', 'Emoji- en stickerkiezer openhouden',
        'Nieuw thema', 'Thema bewerken', 'Themanaam', 'Patroon', 'Accentkleur', 'Geanimeerd', 'Kleuren', 'Helderheid',
        'Kleurverloop afspelen',
    ),
    'fi': (
        'Telegramin keskusteluteemat', 'Näkyy kaikille tämän keskustelun osallistujille.',
        'Pidä emoji- ja tarravalitsin auki',
        'Uusi teema', 'Muokkaa teemaa', 'Teeman nimi', 'Kuvio', 'Korostusväri', 'Animoitu', 'Värit', 'Kirkkaus',
        'Toista liukuväri',
    ),
    'be': (
        'Тэмы чатаў Telegram', 'Бачна ўсім удзельнікам гэтага чата.', 'Пакідаць панэль эмодзі і стыкераў адкрытай',
        'Новая тэма', 'Рэдагаваць тэму', 'Назва тэмы', 'Узор', 'Акцэнтны колер', 'Анімацыя', 'Колеры', 'Яркасць',
        'Прайграць градыент',
    ),
    'ro': (
        'Teme pentru chaturile Telegram', 'Vizibil pentru toți participanții la acest chat.',
        'Păstrează deschis selectorul de emoji și stickere',
        'Temă nouă', 'Editează tema', 'Numele temei', 'Model', 'Culoare de accent', 'Animat', 'Culori', 'Luminozitate',
        'Redă gradientul',
    ),
    'sv': (
        'Chatteman i Telegram', 'Synligt för alla deltagare i chatten.', 'Håll emoji- och dekalväljaren öppen',
        'Nytt tema', 'Redigera tema', 'Temanamn', 'Mönster', 'Accentfärg', 'Animerad', 'Färger', 'Ljusstyrka',
        'Spela upp toning',
    ),
    'nb': (
        'Chattemaer i Telegram', 'Synlig for alle i denne chatten.', 'Hold velgeren for emojier og klistremerker åpen',
        'Nytt tema', 'Rediger tema', 'Temanavn', 'Mønster', 'Aksentfarge', 'Animert', 'Farger', 'Lysstyrke',
        'Spill av fargeovergang',
    ),
    'hi': (
        'Telegram चैट थीम', 'इस चैट में सभी को दिखाई देता है।', 'इमोजी और स्टिकर चुनने वाला पैनल खुला रखें',
        'नई थीम', 'थीम संपादित करें', 'थीम का नाम', 'पैटर्न', 'प्रमुख रंग', 'ऐनिमेटेड', 'रंग', 'चमक',
        'ग्रेडिएंट चलाएँ',
    ),
    'th': (
        'ธีมแชต Telegram', 'ทุกคนในแชตนี้จะมองเห็นได้', 'เปิดแผงเลือกอีโมจิและสติกเกอร์ค้างไว้',
        'ธีมใหม่', 'แก้ไขธีม', 'ชื่อธีม', 'ลวดลาย', 'สีเน้น', 'เคลื่อนไหว', 'สี', 'ความสว่าง', 'เล่นการไล่สี',
    ),
    'bn': (
        'Telegram চ্যাটের থিম', 'এই চ্যাটের সবাই দেখতে পাবেন।', 'ইমোজি ও স্টিকার বাছাইয়ের প্যানেল খোলা রাখুন',
        'নতুন থিম', 'থিম সম্পাদনা করুন', 'থিমের নাম', 'নকশা', 'বিশেষ রং', 'অ্যানিমেটেড', 'রং', 'উজ্জ্বলতা',
        'গ্রেডিয়েন্ট চালান',
    ),
    'fil': (
        'Mga tema ng chat sa Telegram', 'Makikita ng lahat ng kalahok sa chat na ito.',
        'Panatilihing bukas ang pagpipilian ng emoji at sticker',
        'Bagong tema', 'I-edit ang tema', 'Pangalan ng tema', 'Disenyo', 'Kulay na pantampok', 'May animation',
        'Mga kulay', 'Liwanag', 'I-play ang gradient',
    ),
    'ur': (
        'ٹیلیگرام چیٹ کے تھیم', 'اس چیٹ میں سب کو نظر آتا ہے۔', 'ایموجی اور اسٹیکر منتخب کرنے کا پینل کھلا رکھیں',
        'نیا تھیم', 'تھیم میں ترمیم کریں', 'تھیم کا نام', 'نقش', 'نمایاں رنگ', 'متحرک', 'رنگ', 'چمک',
        'گریڈیئنٹ چلائیں',
    ),
    'vi': (
        'Chủ đề trò chuyện Telegram', 'Hiển thị với mọi người trong cuộc trò chuyện này.',
        'Giữ mở bảng chọn biểu tượng cảm xúc và nhãn dán',
        'Chủ đề mới', 'Chỉnh sửa chủ đề', 'Tên chủ đề', 'Họa tiết', 'Màu nhấn', 'Chuyển động', 'Màu sắc', 'Độ sáng',
        'Phát hiệu ứng chuyển màu',
    ),
    'he': (
        'ערכות נושא לצ׳אטים בטלגרם', 'גלוי לכל המשתתפים בצ׳אט הזה.', 'השארת חלונית בחירת האימוג׳ים והמדבקות פתוחה',
        'ערכת נושא חדשה', 'עריכת ערכת הנושא', 'שם ערכת הנושא', 'דוגמה', 'צבע הדגשה', 'מונפש', 'צבעים', 'בהירות',
        'הפעלת מעבר הצבעים',
    ),
    'af': (
        'Telegram-kletstemas', 'Sigbaar vir almal in hierdie klets.', 'Hou die kieser vir emoji’s en plakkers oop',
        'Nuwe tema', 'Wysig tema', 'Temanaam', 'Patroon', 'Aksentkleur', 'Geanimeer', 'Kleure', 'Helderheid',
        'Speel kleurverloop',
    ),
    'az': (
        'Telegram söhbət mövzuları', 'Bu söhbətdə hər kəsə görünür.', 'Emoji və stiker seçim panelini açıq saxla',
        'Yeni mövzu', 'Mövzunu redaktə et', 'Mövzunun adı', 'Naxış', 'Vurğu rəngi', 'Animasiyalı', 'Rənglər',
        'Parlaqlıq', 'Qradiyenti oynat',
    ),
    'bg': (
        'Теми за чатове в Telegram', 'Вижда се от всички участници в този чат.',
        'Оставяне на панела за емоджита и стикери отворен',
        'Нова тема', 'Редактиране на темата', 'Име на темата', 'Шарка', 'Акцентен цвят', 'Анимация', 'Цветове',
        'Яркост', 'Възпроизвеждане на градиента',
    ),
    'bs': (
        'Teme za razgovore na Telegramu', 'Vidljivo svim učesnicima ovog razgovora.',
        'Ostavi otvoren panel za odabir emotikona i naljepnica',
        'Nova tema', 'Uredi temu', 'Naziv teme', 'Uzorak', 'Boja naglaska', 'Animirano', 'Boje', 'Svjetlina',
        'Pokreni gradijent',
    ),
    'cbk': (
        'Maga tema del chat de Telegram', 'Puede mira todo en este chat.',
        'Deja abierto el selector de emoji y sticker',
        'Nuevo tema', 'Edita el tema', 'Nombre del tema', 'Diseño', 'Color de realce', 'Animado', 'Maga color',
        'Brillo', 'Reproduci el degradado',
    ),
    'cs': (
        'Motivy chatů v Telegramu', 'Viditelné pro všechny v tomto chatu.', 'Ponechat výběr emoji a nálepek otevřený',
        'Nový motiv', 'Upravit motiv', 'Název motivu', 'Vzor', 'Barva zvýraznění', 'Animace', 'Barvy', 'Jas',
        'Přehrát přechod',
    ),
    'cy': (
        'Themâu sgyrsiau Telegram', 'Yn weladwy i bawb yn y sgwrs hon.', 'Cadw’r dewisydd emoji a sticeri ar agor',
        'Thema newydd', 'Golygu thema', 'Enw’r thema', 'Patrwm', 'Lliw acen', 'Wedi’i animeiddio', 'Lliwiau',
        'Disgleirdeb', 'Chwarae’r graddiant',
    ),
    'da': (
        'Chattemaer i Telegram', 'Synligt for alle i denne chat.',
        'Hold panelet til valg af emojis og klistermærker åbent',
        'Nyt tema', 'Rediger tema', 'Temanavn', 'Mønster', 'Accentfarve', 'Animeret', 'Farver', 'Lysstyrke',
        'Afspil farveovergang',
    ),
    'eo': (
        'Babilaj etosoj de Telegram', 'Videbla por ĉiuj en ĉi tiu babilejo.',
        'Teni malfermita la elektilon de emoĝioj kaj glumarkoj',
        'Nova etoso', 'Redakti etoson', 'Nomo de la etoso', 'Desegno', 'Akcenta koloro', 'Movbilda', 'Koloroj',
        'Heligi', 'Ludi kolortransiron',
    ),
    'et': (
        'Telegrami vestluste kujundused', 'Nähtav kõigile selles vestluses osalejatele.',
        'Jäta emotikonide ja kleebiste valik avatuks',
        'Uus kujundus', 'Muuda kujundust', 'Kujunduse nimi', 'Muster', 'Rõhuvärv', 'Animeeritud', 'Värvid', 'Heledus',
        'Esita värviüleminek',
    ),
    'fa': (
        'پوسته\u200cهای گفتگوی تلگرام', 'برای همهٔ افراد این گفتگو قابل مشاهده است.',
        'پنل انتخاب ایموجی و استیکر باز بماند',
        'پوستهٔ جدید', 'ویرایش پوسته', 'نام پوسته', 'طرح', 'رنگ تأکیدی', 'متحرک', 'رنگ\u200cها', 'روشنایی',
        'پخش گرادیان',
    ),
    'ga': (
        'Téamaí comhrá Telegram', 'Le feiceáil ag gach duine sa chomhrá seo.',
        'Coinnigh an roghnóir emoji agus greamán ar oscailt',
        'Téama nua', 'Cuir téama in eagar', 'Ainm an téama', 'Patrún', 'Dath aibhsithe', 'Beoite', 'Dathanna', 'Gile',
        'Seinn an grádán',
    ),
    'gu': (
        'Telegram ચૅટની થીમ', 'આ ચૅટના બધા સભ્યો જોઈ શકે છે.', 'ઇમોજી અને સ્ટિકર પસંદ કરવાની પૅનલ ખુલ્લી રાખો',
        'નવી થીમ', 'થીમમાં ફેરફાર કરો', 'થીમનું નામ', 'ભાત', 'મુખ્ય રંગ', 'ઍનિમેટેડ', 'રંગો', 'તેજસ્વીતા',
        'ગ્રેડિયન્ટ ચલાવો',
    ),
    'hr': (
        'Teme razgovora na Telegramu', 'Vidljivo svim sudionicima ovog razgovora.',
        'Ostavi otvoren izbornik emojija i naljepnica',
        'Nova tema', 'Uredi temu', 'Naziv teme', 'Uzorak', 'Boja isticanja', 'Animirano', 'Boje', 'Svjetlina',
        'Pokreni gradijent',
    ),
    'hu': (
        'Telegram-csevegéstémák', 'A csevegés minden résztvevője látja.',
        'Maradjon nyitva az emodzsi- és matricaválasztó',
        'Új téma', 'Téma szerkesztése', 'Téma neve', 'Minta', 'Kiemelőszín', 'Animált', 'Színek', 'Fényerő',
        'Színátmenet lejátszása',
    ),
    'id': (
        'Tema obrolan Telegram', 'Terlihat oleh semua peserta obrolan ini.',
        'Biarkan panel pemilih emoji dan stiker tetap terbuka',
        'Tema baru', 'Edit tema', 'Nama tema', 'Pola', 'Warna aksen', 'Beranimasi', 'Warna', 'Kecerahan',
        'Putar gradasi',
    ),
    'is': (
        'Spjallþemu Telegram', 'Sýnilegt öllum í þessu spjalli.', 'Halda valmynd fyrir tjákn og límmiða opinni',
        'Nýtt þema', 'Breyta þema', 'Heiti þema', 'Mynstur', 'Áherslulitur', 'Hreyfimynd', 'Litir', 'Birtustig',
        'Spila litstigul',
    ),
    'kk': (
        'Telegram чат тақырыптары', 'Бұл чаттағы барлық қатысушыға көрінеді.',
        'Эмодзи мен стикер таңдау тақтасын ашық қалдыру',
        'Жаңа тақырып', 'Тақырыпты өңдеу', 'Тақырып атауы', 'Өрнек', 'Екпін түсі', 'Анимациялы', 'Түстер', 'Жарықтық',
        'Градиентті ойнату',
    ),
    'kn': (
        'Telegram ಚಾಟ್ ಥೀಮ್\u200cಗಳು', 'ಈ ಚಾಟ್\u200cನಲ್ಲಿರುವ ಎಲ್ಲರಿಗೂ ಕಾಣಿಸುತ್ತದೆ.',
        'ಎಮೋಜಿ ಮತ್ತು ಸ್ಟಿಕ್ಕರ್ ಆಯ್ಕೆ ಫಲಕವನ್ನು ತೆರೆದಿಡಿ',
        'ಹೊಸ ಥೀಮ್', 'ಥೀಮ್ ಸಂಪಾದಿಸಿ', 'ಥೀಮ್ ಹೆಸರು', 'ವಿನ್ಯಾಸ', 'ಒತ್ತು ನೀಡುವ ಬಣ್ಣ', 'ಅನಿಮೇಟೆಡ್', 'ಬಣ್ಣಗಳು',
        'ಪ್ರಕಾಶಮಾನತೆ', 'ಗ್ರೇಡಿಯಂಟ್ ಪ್ಲೇ ಮಾಡಿ',
    ),
    'lt': (
        '„Telegram“ pokalbių temos', 'Matoma visiems šio pokalbio dalyviams.',
        'Palikti atvirą jaustukų ir lipdukų pasirinkimo skydelį',
        'Nauja tema', 'Redaguoti temą', 'Temos pavadinimas', 'Raštas', 'Akcento spalva', 'Animuota', 'Spalvos',
        'Ryškumas', 'Paleisti spalvų perėjimą',
    ),
    'lv': (
        'Telegram tērzēšanas motīvi', 'Redzams visiem šīs tērzēšanas dalībniekiem.',
        'Atstāt atvērtu emocijzīmju un uzlīmju izvēlni',
        'Jauns motīvs', 'Rediģēt motīvu', 'Motīva nosaukums', 'Raksts', 'Akcenta krāsa', 'Animēts', 'Krāsas',
        'Spilgtums', 'Atskaņot krāsu pāreju',
    ),
    'mk': (
        'Теми за разговори на Telegram', 'Видливо за сите учесници во разговорот.',
        'Остави го отворен панелот за избор на емотикони и налепници',
        'Нова тема', 'Уреди ја темата', 'Име на темата', 'Шара', 'Боја за нагласување', 'Анимирано', 'Бои', 'Сјајност',
        'Пушти го градиентот',
    ),
    'ml': (
        'Telegram ചാറ്റ് തീമുകൾ', 'ഈ ചാറ്റിലെ എല്ലാവർക്കും കാണാം.',
        'ഇമോജിയും സ്റ്റിക്കറും തിരഞ്ഞെടുക്കാനുള്ള പാനൽ തുറന്നുവയ്ക്കുക',
        'പുതിയ തീം', 'തീം എഡിറ്റ് ചെയ്യുക', 'തീമിന്റെ പേര്', 'പാറ്റേൺ', 'പ്രധാന നിറം', 'ആനിമേഷനുള്ളത്', 'നിറങ്ങൾ',
        'വെളിച്ചം', 'ഗ്രേഡിയന്റ് പ്ലേ ചെയ്യുക',
    ),
    'mn': (
        'Telegram чатын загварууд', 'Энэ чатад байгаа бүх хүн харах боломжтой.',
        'Эможи болон стикер сонгох самбарыг нээлттэй үлдээх',
        'Шинэ загвар', 'Загвар засах', 'Загварын нэр', 'Хээ', 'Онцлох өнгө', 'Хөдөлгөөнт', 'Өнгө', 'Гэрэлтүүлэг',
        'Өнгөний шилжилтийг тоглуулах',
    ),
    'mr': (
        'Telegram चॅटच्या थीम', 'या चॅटमधील सर्वांना दिसते.', 'इमोजी आणि स्टिकर निवडण्याचे पॅनल उघडे ठेवा',
        'नवीन थीम', 'थीम संपादित करा', 'थीमचे नाव', 'नक्षी', 'ठळक रंग', 'अ\u200dॅनिमेटेड', 'रंग', 'तेजपणा',
        'ग्रेडियंट प्ले करा',
    ),
    'ms': (
        'Tema sembang Telegram', 'Boleh dilihat oleh semua peserta sembang ini.',
        'Biarkan panel pemilihan emoji dan pelekat terbuka',
        'Tema baharu', 'Edit tema', 'Nama tema', 'Corak', 'Warna aksen', 'Beranimasi', 'Warna', 'Kecerahan',
        'Mainkan kecerunan',
    ),
    'mt': (
        'Temi taċ-chats ta’ Telegram', 'Viżibbli għal kulħadd f’din iċ-chat.',
        'Żomm il-pannell tal-għażla tal-emoji u l-istikers miftuħ',
        'Tema ġdida', 'Editja t-tema', 'Isem it-tema', 'Disinn', 'Kulur ta’ enfasi', 'Animat', 'Kuluri', 'Luminożità',
        'Ħaddem il-gradjent',
    ),
    'ne': (
        'Telegram च्याटका थिमहरू', 'यो च्याटमा भएका सबैले देख्न सक्छन्।',
        'इमोजी र स्टिकर छान्ने प्यानल खुला राख्नुहोस्',
        'नयाँ थिम', 'थिम सम्पादन गर्नुहोस्', 'थिमको नाम', 'ढाँचा', 'मुख्य रङ', 'एनिमेटेड', 'रङहरू', 'चम्किलोपन',
        'ग्रेडियन्ट चलाउनुहोस्',
    ),
    'nn': (
        'Chattema i Telegram', 'Synleg for alle i denne chatten.', 'Hald veljaren for emojiar og klistremerke open',
        'Nytt tema', 'Rediger tema', 'Temanamn', 'Mønster', 'Aksentfarge', 'Animert', 'Fargar', 'Lysstyrke',
        'Spel av fargeovergang',
    ),
    'pa': (
        'Telegram ਚੈਟ ਦੇ ਥੀਮ', 'ਇਸ ਚੈਟ ਵਿੱਚ ਹਰ ਕੋਈ ਦੇਖ ਸਕਦਾ ਹੈ।', 'ਇਮੋਜੀ ਅਤੇ ਸਟਿੱਕਰ ਚੁਣਨ ਵਾਲਾ ਪੈਨਲ ਖੁੱਲ੍ਹਾ ਰੱਖੋ',
        'ਨਵਾਂ ਥੀਮ', 'ਥੀਮ ਵਿੱਚ ਸੋਧ ਕਰੋ', 'ਥੀਮ ਦਾ ਨਾਮ', 'ਨਮੂਨਾ', 'ਉਭਾਰਨ ਵਾਲਾ ਰੰਗ', 'ਐਨੀਮੇਟਿਡ', 'ਰੰਗ', 'ਚਮਕ',
        'ਗ੍ਰੇਡੀਐਂਟ ਚਲਾਓ',
    ),
    'pa-Arab': (
        'ٹیلیگرام چیٹ دے تھیم', 'ایس چیٹ وچ سارے ویکھ سکدے نیں۔', 'ایموجی تے سٹکر چُنن والا پینل کھلّا رکھو',
        'نواں تھیم', 'تھیم وچ تبدیلی کرو', 'تھیم دا ناں', 'نمونہ', 'اُبھرویں رنگ', 'متحرک', 'رنگ', 'چمک',
        'گریڈیئنٹ چلاؤ',
    ),
    'ps': (
        'د ټیلیګرام د چټ بڼې', 'په دې چټ کې ټولو ته ښکاري.', 'د ایموجي او سټېکر ټاکلو پینل پرانیستی وساتئ',
        'نوې بڼه', 'بڼه سمه کړئ', 'د بڼې نوم', 'نقش', 'ځانګړی رنګ', 'خوځنده', 'رنګونه', 'روښانتیا',
        'د رنګونو تدریجي بدلون وچلوئ',
    ),
    'sd': (
        'ٽيليگرام چيٽ جا ٿيم', 'هن چيٽ ۾ سڀني کي نظر اچي ٿو.', 'ايموجي ۽ اسٽيڪر چونڊڻ وارو پينل کليل رکو',
        'نئون ٿيم', 'ٿيم ۾ تبديلي آڻيو', 'ٿيم جو نالو', 'نمونو', 'نمايان رنگ', 'متحرڪ', 'رنگ', 'روشني',
        'گريڊينٽ هلايو',
    ),
    'si': (
        'Telegram කතාබස් තේමා', 'මෙම කතාබසේ සියලු දෙනාට පෙනේ.', 'ඉමොජි සහ ස්ටිකර් තේරීමේ පැනලය විවෘතව තබන්න',
        'නව තේමාව', 'තේමාව සංස්කරණය කරන්න', 'තේමාවේ නම', 'රටාව', 'උද්දීපන වර්ණය', 'සජීවිකරණය කළ', 'වර්ණ', 'දීප්තිය',
        'වර්ණ අනුක්\u200dරමය ධාවනය කරන්න',
    ),
    'sk': (
        'Motívy četov v Telegrame', 'Viditeľné pre všetkých v tomto čete.', 'Ponechať výber emoji a nálepiek otvorený',
        'Nový motív', 'Upraviť motív', 'Názov motívu', 'Vzor', 'Farba zvýraznenia', 'Animácia', 'Farby', 'Jas',
        'Prehrať prechod farieb',
    ),
    'sl': (
        'Teme klepetov v Telegramu', 'Vidno vsem udeležencem tega klepeta.',
        'Pusti izbirnik čustvenčkov in nalepk odprt',
        'Nova tema', 'Uredi temo', 'Ime teme', 'Vzorec', 'Barva poudarka', 'Animirano', 'Barve', 'Svetlost',
        'Predvajaj preliv',
    ),
    'sq': (
        'Temat e bisedave në Telegram', 'E dukshme për të gjithë pjesëmarrësit në këtë bisedë.',
        'Mbaje hapur panelin e zgjedhjes së emoji-ve dhe ngjitëseve',
        'Temë e re', 'Ndrysho temën', 'Emri i temës', 'Motivi', 'Ngjyra e theksimit', 'Me animacion', 'Ngjyrat',
        'Drita', 'Luaj gradientin',
    ),
    'sr': (
        'Теме ћаскања у Телеграму', 'Видљиво свим учесницима овог ћаскања.',
        'Остави отворен панел за избор емоџија и налепница',
        'Нова тема', 'Уреди тему', 'Назив теме', 'Шара', 'Боја истицања', 'Анимирано', 'Боје', 'Сјајност',
        'Покрени прелив боја',
    ),
    'sw': (
        'Mandhari ya gumzo la Telegram', 'Inaonekana kwa kila mtu katika gumzo hili.',
        'Acha kidirisha cha kuchagua emoji na vibandiko wazi',
        'Mandhari mapya', 'Hariri mandhari', 'Jina la mandhari', 'Ruwaza', 'Rangi ya kuangazia', 'Yenye uhuishaji',
        'Rangi', 'Mwangaza', 'Cheza mpito wa rangi',
    ),
    'ta': (
        'Telegram அரட்டைத் தீம்கள்', 'இந்த அரட்டையில் உள்ள அனைவருக்கும் தெரியும்.',
        'ஈமோஜி மற்றும் ஸ்டிக்கர் தேர்வுப் பலகையைத் திறந்தே வைக்கவும்',
        'புதிய தீம்', 'தீமைத் திருத்து', 'தீமின் பெயர்', 'வடிவமைப்பு', 'முன்னிலை நிறம்', 'அசைவூட்டப்பட்டது',
        'நிறங்கள்', 'ஒளிர்மை', 'வண்ணச் சாய்வை இயக்கு',
    ),
    'te': (
        'Telegram చాట్ థీమ్\u200cలు', 'ఈ చాట్\u200cలోని అందరికీ కనిపిస్తుంది.',
        'ఎమోజీలు, స్టిక్కర్\u200cలు ఎంచుకునే ప్యానెల్\u200cను తెరిచి ఉంచండి',
        'కొత్త థీమ్', 'థీమ్\u200cను సవరించండి', 'థీమ్ పేరు', 'నమూనా', 'ప్రధాన రంగు', 'యానిమేటెడ్', 'రంగులు', 'వెలుగు',
        'గ్రేడియంట్\u200cను ప్లే చేయండి',
    ),
    'tr': (
        'Telegram sohbet temaları', 'Bu sohbetteki herkes görebilir.', 'Emoji ve çıkartma seçiciyi açık tut',
        'Yeni tema', 'Temayı düzenle', 'Tema adı', 'Desen', 'Vurgu rengi', 'Hareketli', 'Renkler', 'Parlaklık',
        'Renk geçişini oynat',
    ),
    'uz': (
        'Telegram chat mavzulari', 'Bu chatdagi barcha ishtirokchilarga koʻrinadi.',
        'Emoji va stiker tanlash panelini ochiq qoldirish',
        'Yangi mavzu', 'Mavzuni tahrirlash', 'Mavzu nomi', 'Naqsh', 'Ajratish rangi', 'Animatsiyali', 'Ranglar',
        'Yorugʻlik', 'Rang oʻtishini ijro etish',
    ),
    'zh-Hant': (
        'Telegram 聊天主題', '此聊天的所有成員都能看見。', '保持表情符號和貼圖選擇器開啟',
        '新增主題', '編輯主題', '主題名稱', '圖案', '強調色', '動畫', '顏色', '亮度', '播放漸層動畫',
    ),
}
LABELS['ca-valencia'] = LABELS['ca']
LABELS['es-419'] = LABELS['es-x-chileno'] = LABELS['es-x-andaluz'] = LABELS['es']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
