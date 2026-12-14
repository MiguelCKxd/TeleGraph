"""Telegram AI editor, per-chat preferences and custom styles."""
from collections import ChainMap


KEYS = (
    'Style', 'Prompt', 'Emojify', 'Always use in this chat',
    'Every message you send in this chat will be rewritten with these settings.', 'Generate', 'Regenerate',
    'New style', 'Add a link to my account', 'Style name', 'Enter a prompt', 'Neutral', 'AI editor',
)

LABELS = {
    'es': (
        'Estilo', 'Prompt', 'Emojify', 'Usar siempre en este chat',
        'Todos los mensajes que envíes en este chat se reescribirán según estos ajustes.', 'Generar', 'Regenerar',
        'Nuevo estilo', 'Añadir un enlace a mi cuenta', 'Nombre del estilo', 'Genera texto, fórmulas o tablas…',
        'Neutro', 'Editor con IA',
    ),
    'ru': (
        'Стиль', 'Запрос', 'Добавить эмодзи', 'Всегда использовать в этом чате',
        'Каждое сообщение, которое вы отправляете в этом чате, будет переписано с учётом этих настроек.', 'Создать',
        'Создать заново', 'Новый стиль', 'Добавить ссылку на мой аккаунт', 'Название стиля', 'Введите запрос',
        'Нейтральный', 'ИИ-редактор',
    ),
    'pl': (
        'Styl', 'Polecenie', 'Dodaj emoji', 'Zawsze używaj w tym czacie',
        'Każda wiadomość wysłana na tym czacie zostanie przeredagowana zgodnie z tymi ustawieniami.', 'Wygeneruj',
        'Wygeneruj ponownie', 'Nowy styl', 'Dodaj link do mojego konta', 'Nazwa stylu', 'Wpisz polecenie',
        'Neutralny', 'Edytor AI',
    ),
    'ca': (
        'Estil', 'Instrucció', 'Afegeix emojis', 'Fes-ho servir sempre en aquest xat',
        'Tots els missatges que enviïs en aquest xat es reescriuran amb aquests ajustos.', 'Genera',
        'Torna a generar', 'Estil nou', 'Afegeix un enllaç al meu compte', 'Nom de l’estil',
        'Escriu una instrucció', 'Neutre', 'Editor amb IA',
    ),
    'uk': (
        'Стиль', 'Запит', 'Додати емодзі', 'Завжди використовувати в цьому чаті',
        'Кожне повідомлення, яке ви надсилаєте в цьому чаті, буде переписано відповідно до цих налаштувань.',
        'Згенерувати', 'Згенерувати знову', 'Новий стиль', 'Додати посилання на мій обліковий запис', 'Назва стилю',
        'Введіть запит', 'Нейтральний', 'Редактор ШІ',
    ),
    'zh-Hans': (
        '语气', '提示词', '添加表情符号', '在此聊天中始终使用', '你在此聊天中发送的每条消息都会按这些设置改写。', '生成', '重新生成', '新建语气', '添加我的账号链接', '语气名称',
        '输入提示词', '中性', 'AI 编辑器',
    ),
    'ko': (
        '문체', '프롬프트', '이모지 추가', '이 채팅에서 항상 사용', '이 채팅에서 보내는 모든 메시지는 이 설정에 따라 다시 작성됩니다.', '생성', '다시 생성', '새 문체',
        '내 계정 링크 추가', '문체 이름', '프롬프트를 입력하세요', '중립', 'AI 편집기',
    ),
    'ja': (
        '文体', 'プロンプト', '絵文字を追加', 'このチャットで常に使用', 'このチャットで送信するすべてのメッセージが、この設定に従って書き換えられます。', '生成', '再生成', '新しい文体',
        '自分のアカウントへのリンクを追加', '文体名', 'プロンプトを入力', '標準', 'AIエディター',
    ),
    'it': (
        'Stile', 'Richiesta', 'Aggiungi emoji', 'Usa sempre in questa chat',
        'Tutti i messaggi che invii in questa chat verranno riscritti con queste impostazioni.', 'Genera',
        'Rigenera', 'Nuovo stile', 'Aggiungi un link al mio account', 'Nome dello stile', 'Scrivi una richiesta',
        'Neutro', 'Editor con IA',
    ),
    'pt': (
        'Estilo', 'Instrução', 'Adicionar emojis', 'Usar sempre nesta conversa',
        'Todas as mensagens que enviares nesta conversa serão reescritas com estas definições.', 'Gerar',
        'Gerar novamente', 'Novo estilo', 'Adicionar uma ligação à minha conta', 'Nome do estilo',
        'Introduz uma instrução', 'Neutro', 'Editor com IA',
    ),
    'el': (
        'Ύφος', 'Οδηγία', 'Προσθήκη emoji', 'Πάντα σε αυτή τη συνομιλία',
        'Κάθε μήνυμα που στέλνετε σε αυτή τη συνομιλία θα ξαναγράφεται με αυτές τις ρυθμίσεις.', 'Δημιουργία',
        'Νέα δημιουργία', 'Νέο ύφος', 'Προσθήκη συνδέσμου στον λογαριασμό μου', 'Όνομα ύφους', 'Γράψτε μια οδηγία',
        'Ουδέτερο', 'Επεξεργαστής ΤΝ',
    ),
    'eu': (
        'Estiloa', 'Agindua', 'Gehitu emojiak', 'Erabili beti txat honetan',
        'Txat honetan bidaltzen dituzun mezu guztiak ezarpen hauen arabera berridatziko dira.', 'Sortu',
        'Sortu berriro', 'Estilo berria', 'Gehitu nire konturako esteka', 'Estiloaren izena', 'Idatzi agindu bat',
        'Neutroa', 'AA editorea',
    ),
    'gl': (
        'Estilo', 'Instrución', 'Engadir emojis', 'Usar sempre nesta conversa',
        'Todas as mensaxes que envíes nesta conversa reescribiranse con estes axustes.', 'Xerar', 'Xerar de novo',
        'Novo estilo', 'Engadir unha ligazón á miña conta', 'Nome do estilo', 'Escribe unha instrución', 'Neutro',
        'Editor con IA',
    ),
    'oc-aran': (
        'Estil', 'Instruccion', 'Ahíger emojis', 'Usar tostemp en aguest chat',
        'Toti es messatges qu’envies en aguest chat se reescriueràn damb aguesti ajustaments.', 'Generar',
        'Tornar a generar', 'Nau estil', 'Ahíger un ligam ath mèn compde', 'Nòm der estil', 'Escriu ua instruccion',
        'Neutre', 'Editor damb IA',
    ),
    'an': (
        'Estilo', 'Instrucción', 'Anyadir emojis', 'Usar siempre en iste chat',
        'Totz os mensaches que ninvies en iste chat se reescribirán con istes achustes.', 'Chenerar',
        'Tornar a chenerar', 'Nuevo estilo', 'Anyadir un vinclo a la mía cuenta', 'Nombre de l’estilo',
        'Escribe una instrucción', 'Neutro', 'Editor con IA',
    ),
    'ar': (
        'الأسلوب', 'توجيه', 'إضافة رموز تعبيرية', 'استخدام دائم في هذه المحادثة',
        'ستُعاد صياغة كل رسالة ترسلها في هذه المحادثة وفقًا لهذه الإعدادات.', 'توليد', 'إعادة التوليد',
        'أسلوب جديد', 'إضافة رابط إلى حسابي', 'اسم الأسلوب', 'أدخل توجيهًا', 'محايد', 'محرر الذكاء الاصطناعي',
    ),
    'fr': (
        'Style', 'Consigne', 'Ajouter des emojis', 'Toujours utiliser dans cette discussion',
        'Chaque message que vous enverrez dans cette discussion sera réécrit selon ces paramètres.', 'Générer',
        'Régénérer', 'Nouveau style', 'Ajouter un lien vers mon compte', 'Nom du style', 'Saisissez une consigne',
        'Neutre', 'Éditeur IA',
    ),
    'nl': (
        'Stijl', 'Opdracht', 'Emoji toevoegen', 'Altijd gebruiken in deze chat',
        'Elk bericht dat je in deze chat verstuurt, wordt herschreven met deze instellingen.', 'Genereren',
        'Opnieuw genereren', 'Nieuwe stijl', 'Een link naar mijn account toevoegen', 'Stijlnaam',
        'Voer een opdracht in', 'Neutraal', 'AI-editor',
    ),
    'fi': (
        'Tyyli', 'Ohje', 'Lisää emojeita', 'Käytä aina tässä keskustelussa',
        'Jokainen tähän keskusteluun lähettämäsi viesti kirjoitetaan uudelleen näillä asetuksilla.', 'Luo',
        'Luo uudelleen', 'Uusi tyyli', 'Lisää linkki tiliini', 'Tyylin nimi', 'Kirjoita ohje', 'Neutraali',
        'Tekoälyeditori',
    ),
    'be': (
        'Стыль', 'Запыт', 'Дадаць эмодзі', 'Заўсёды выкарыстоўваць у гэтым чаце',
        'Кожнае паведамленне, якое вы адправіце ў гэты чат, будзе перапісана паводле гэтых налад.', 'Стварыць',
        'Стварыць нанова', 'Новы стыль', 'Дадаць спасылку на мой акаўнт', 'Назва стылю', 'Увядзіце запыт',
        'Нейтральны', 'Рэдактар ШІ',
    ),
    'ro': (
        'Stil', 'Instrucțiune', 'Adaugă emoji', 'Folosește mereu în acest chat',
        'Fiecare mesaj pe care îl trimiți în acest chat va fi rescris conform acestor setări.', 'Generează',
        'Generează din nou', 'Stil nou', 'Adaugă un link către contul meu', 'Numele stilului',
        'Introdu o instrucțiune', 'Neutru', 'Editor cu IA',
    ),
    'sv': (
        'Stil', 'Instruktion', 'Lägg till emojier', 'Använd alltid i den här chatten',
        'Varje meddelande du skickar i den här chatten skrivs om med de här inställningarna.', 'Generera',
        'Generera igen', 'Ny stil', 'Lägg till en länk till mitt konto', 'Stilens namn', 'Ange en instruktion',
        'Neutral', 'AI-redigerare',
    ),
    'nb': (
        'Stil', 'Instruksjon', 'Legg til emojier', 'Bruk alltid i denne chatten',
        'Alle meldinger du sender i denne chatten, blir skrevet om med disse innstillingene.', 'Generer',
        'Generer på nytt', 'Ny stil', 'Legg til en lenke til kontoen min', 'Navn på stil',
        'Skriv inn en instruksjon', 'Nøytral', 'KI-redigering',
    ),
    'hi': (
        'शैली', 'निर्देश', 'इमोजी जोड़ें', 'इस चैट में हमेशा इस्तेमाल करें',
        'इस चैट में भेजा गया आपका हर संदेश इन सेटिंग के अनुसार दोबारा लिखा जाएगा।', 'बनाएँ', 'दोबारा बनाएँ',
        'नई शैली', 'मेरे खाते का लिंक जोड़ें', 'शैली का नाम', 'निर्देश लिखें', 'तटस्थ', 'एआई संपादक',
    ),
    'th': (
        'สไตล์', 'คำสั่ง', 'เพิ่มอีโมจิ', 'ใช้เสมอในแชทนี้',
        'ทุกข้อความที่คุณส่งในแชทนี้จะถูกเขียนใหม่ตามการตั้งค่าเหล่านี้', 'สร้าง', 'สร้างใหม่อีกครั้ง', 'สไตล์ใหม่',
        'เพิ่มลิงก์ไปยังบัญชีของฉัน', 'ชื่อสไตล์', 'ป้อนคำสั่ง', 'เป็นกลาง', 'ตัวแก้ไข AI',
    ),
    'bn': (
        'শৈলী', 'নির্দেশনা', 'ইমোজি যোগ করুন', 'এই চ্যাটে সবসময় ব্যবহার করুন',
        'এই চ্যাটে আপনার পাঠানো প্রতিটি বার্তা এই সেটিংস অনুযায়ী নতুন করে লেখা হবে।', 'তৈরি করুন',
        'আবার তৈরি করুন', 'নতুন শৈলী', 'আমার অ্যাকাউন্টের লিঙ্ক যোগ করুন', 'শৈলীর নাম', 'নির্দেশনা লিখুন',
        'নিরপেক্ষ', 'এআই সম্পাদক',
    ),
    'fil': (
        'Estilo', 'Panuto', 'Magdagdag ng emoji', 'Palaging gamitin sa chat na ito',
        'Isusulat muli ang bawat mensaheng ipapadala mo sa chat na ito ayon sa mga setting na ito.', 'Bumuo',
        'Bumuo ulit', 'Bagong estilo', 'Magdagdag ng link sa account ko', 'Pangalan ng estilo',
        'Maglagay ng panuto', 'Neutral', 'Patnugot na AI',
    ),
    'ur': (
        'انداز', 'ہدایت', 'ایموجی شامل کریں', 'اس چیٹ میں ہمیشہ استعمال کریں',
        'اس چیٹ میں آپ کا بھیجا ہوا ہر پیغام ان ترتیبات کے مطابق دوبارہ لکھا جائے گا۔', 'بنائیں', 'دوبارہ بنائیں',
        'نیا انداز', 'میرے اکاؤنٹ کا لنک شامل کریں', 'انداز کا نام', 'ہدایت لکھیں', 'غیر جانب دار', 'اے آئی ایڈیٹر',
    ),
    'vi': (
        'Phong cách', 'Yêu cầu', 'Thêm emoji', 'Luôn dùng trong cuộc trò chuyện này',
        'Mỗi tin nhắn bạn gửi trong cuộc trò chuyện này sẽ được viết lại theo các cài đặt này.', 'Tạo', 'Tạo lại',
        'Phong cách mới', 'Thêm liên kết đến tài khoản của tôi', 'Tên phong cách', 'Nhập yêu cầu', 'Trung tính',
        'Trình soạn thảo AI',
    ),
    'he': (
        'סגנון', 'הנחיה', 'הוספת אימוג׳ים', 'להשתמש תמיד בצ׳אט הזה',
        'כל הודעה שתישלח על ידך בצ׳אט הזה תנוסח מחדש לפי ההגדרות האלה.', 'יצירה', 'יצירה מחדש', 'סגנון חדש',
        'הוספת קישור לחשבון שלי', 'שם הסגנון', 'נא להזין הנחיה', 'ניטרלי', 'עורך בינה מלאכותית',
    ),
    'af': (
        'Styl', 'Opdrag', 'Voeg emoji’s by', 'Gebruik altyd in hierdie klets',
        'Elke boodskap wat jy in hierdie klets stuur, sal met hierdie instellings herskryf word.', 'Genereer',
        'Genereer weer', 'Nuwe styl', 'Voeg ’n skakel na my rekening by', 'Stylnaam', 'Voer ’n opdrag in',
        'Neutraal', 'KI-redigeerder',
    ),
    'az': (
        'Üslub', 'Təlimat', 'Emoji əlavə et', 'Bu çatda həmişə istifadə et',
        'Bu çatda göndərdiyiniz hər mesaj bu parametrlərə uyğun yenidən yazılacaq.', 'Yarat', 'Yenidən yarat',
        'Yeni üslub', 'Hesabıma keçid əlavə et', 'Üslubun adı', 'Təlimat daxil edin', 'Neytral',
        'Süni intellekt redaktoru',
    ),
    'bg': (
        'Стил', 'Указание', 'Добави емоджита', 'Използвай винаги в този чат',
        'Всяко съобщение, което изпратите в този чат, ще бъде пренаписано според тези настройки.', 'Генерирай',
        'Генерирай отново', 'Нов стил', 'Добавяне на връзка към профила ми', 'Име на стила', 'Въведете указание',
        'Неутрален', 'Редактор с ИИ',
    ),
    'bs': (
        'Stil', 'Uputa', 'Dodaj emodžije', 'Uvijek koristi u ovom razgovoru',
        'Svaka poruka koju pošaljete u ovom razgovoru bit će preoblikovana prema ovim postavkama.', 'Generiši',
        'Generiši ponovo', 'Novi stil', 'Dodaj link do mog računa', 'Naziv stila', 'Unesite uputu', 'Neutralan',
        'AI uređivač',
    ),
    'cbk': (
        'Estilo', 'Instrucción', 'Añadi emoji', 'Usa siempre na este chat',
        'Cada mensaje que tu manda na este chat ay escribi otra vez segun con este mga ajuste.', 'Genera',
        'Genera otra vez', 'Nuevo estilo', 'Añadi un enlace para na mi cuenta', 'Nombre del estilo',
        'Escribi un instrucción', 'Neutral', 'Editor con IA',
    ),
    'cs': (
        'Styl', 'Pokyn', 'Přidat emoji', 'Vždy používat v tomto chatu',
        'Každá zpráva, kterou v tomto chatu odešlete, bude přepsána podle těchto nastavení.', 'Vygenerovat',
        'Vygenerovat znovu', 'Nový styl', 'Přidat odkaz na můj účet', 'Název stylu', 'Zadejte pokyn', 'Neutrální',
        'Editor s AI',
    ),
    'cy': (
        'Arddull', 'Cyfarwyddyd', 'Ychwanegu emoji', 'Defnyddio bob amser yn y sgwrs hon',
        'Bydd pob neges a anfonwch yn y sgwrs hon yn cael ei hailysgrifennu yn ôl y gosodiadau hyn.', 'Cynhyrchu',
        'Cynhyrchu eto', 'Arddull newydd', 'Ychwanegu dolen at fy nghyfrif', "Enw'r arddull", 'Rhowch gyfarwyddyd',
        'Niwtral', 'Golygydd DA',
    ),
    'da': (
        'Stil', 'Instruktion', 'Tilføj emojis', 'Brug altid i denne chat',
        'Hver besked, du sender i denne chat, bliver omskrevet med disse indstillinger.', 'Generér', 'Generér igen',
        'Ny stil', 'Tilføj et link til min konto', 'Stilens navn', 'Indtast en instruktion', 'Neutral',
        'AI-redigering',
    ),
    'eo': (
        'Stilo', 'Instrukcio', 'Aldoni emoĝiojn', 'Ĉiam uzi en ĉi tiu babilejo',
        'Ĉiu mesaĝo, kiun vi sendas en ĉi tiu babilejo, estos reskribita laŭ ĉi tiuj agordoj.', 'Generi',
        'Generi denove', 'Nova stilo', 'Aldoni ligilon al mia konto', 'Nomo de la stilo', 'Enigu instrukcion',
        'Neŭtrala', 'Redaktilo kun IA',
    ),
    'et': (
        'Stiil', 'Juhis', 'Lisa emotikone', 'Kasuta selles vestluses alati',
        'Kõik selles vestluses saadetud sõnumid kirjutatakse nende seadete järgi ümber.', 'Loo', 'Loo uuesti',
        'Uus stiil', 'Lisa link minu kontole', 'Stiili nimi', 'Sisesta juhis', 'Neutraalne', 'Tehisarutoimeti',
    ),
    'fa': (
        'سبک', 'دستور', 'افزودن ایموجی', 'همیشه در این گفتگو استفاده شود',
        'هر پیامی که در این گفتگو بفرستید با این تنظیمات بازنویسی می\u200cشود.', 'تولید', 'تولید دوباره',
        'سبک جدید', 'افزودن پیوند به حساب من', 'نام سبک', 'دستوری وارد کنید', 'خنثی', 'ویرایشگر هوش مصنوعی',
    ),
    'ga': (
        'Stíl', 'Leid', 'Cuir emoji leis', 'Úsáid i gcónaí sa chomhrá seo',
        'Déanfar gach teachtaireacht a sheolann tú sa chomhrá seo a athscríobh leis na socruithe seo.', 'Gin',
        'Gin arís', 'Stíl nua', 'Cuir nasc le mo chuntas leis', 'Ainm na stíle', 'Cuir leid isteach', 'Neodrach',
        'Eagarthóir IS',
    ),
    'gu': (
        'શૈલી', 'સૂચના', 'ઇમોજી ઉમેરો', 'આ ચેટમાં હંમેશાં વાપરો',
        'તમે આ ચેટમાં મોકલો તે દરેક સંદેશ આ સેટિંગ્સ પ્રમાણે ફરી લખાશે.', 'બનાવો', 'ફરી બનાવો', 'નવી શૈલી',
        'મારા એકાઉન્ટની લિંક ઉમેરો', 'શૈલીનું નામ', 'સૂચના દાખલ કરો', 'તટસ્થ', 'એઆઈ સંપાદક',
    ),
    'hr': (
        'Stil', 'Uputa', 'Dodaj emojije', 'Uvijek koristi u ovom razgovoru',
        'Svaka poruka koju pošaljete u ovom razgovoru bit će preoblikovana prema ovim postavkama.', 'Generiraj',
        'Ponovno generiraj', 'Novi stil', 'Dodaj poveznicu na moj račun', 'Naziv stila', 'Unesite uputu',
        'Neutralno', 'Uređivač s UI-jem',
    ),
    'hu': (
        'Stílus', 'Utasítás', 'Emojik hozzáadása', 'Mindig használd ebben a csevegésben',
        'Az ebben a csevegésben küldött összes üzeneted át lesz írva ezekkel a beállításokkal.', 'Létrehozás',
        'Újragenerálás', 'Új stílus', 'Hivatkozás hozzáadása a fiókomhoz', 'Stílus neve', 'Adj meg egy utasítást',
        'Semleges', 'MI-szerkesztő',
    ),
    'id': (
        'Gaya', 'Perintah', 'Tambahkan emoji', 'Selalu gunakan di obrolan ini',
        'Setiap pesan yang Anda kirim di obrolan ini akan ditulis ulang dengan pengaturan ini.', 'Buat',
        'Buat ulang', 'Gaya baru', 'Tambahkan tautan ke akun saya', 'Nama gaya', 'Masukkan perintah', 'Netral',
        'Penyunting AI',
    ),
    'is': (
        'Stíll', 'Fyrirmæli', 'Bæta við tjámyndum', 'Nota alltaf í þessu spjalli',
        'Öll skilaboð sem þú sendir í þessu spjalli verða endurskrifuð með þessum stillingum.', 'Búa til',
        'Búa til aftur', 'Nýr stíll', 'Bæta við tengli á reikninginn minn', 'Heiti stíls', 'Sláðu inn fyrirmæli',
        'Hlutlaus', 'Gervigreindarritill',
    ),
    'kk': (
        'Стиль', 'Нұсқау', 'Эмодзи қосу', 'Осы чатта әрдайым қолдану',
        'Осы чатқа жіберген әр хабарыңыз осы параметрлерге сай қайта жазылады.', 'Жасау', 'Қайта жасау',
        'Жаңа стиль', 'Аккаунтыма сілтеме қосу', 'Стиль атауы', 'Нұсқау енгізіңіз', 'Бейтарап', 'ЖИ редакторы',
    ),
    'kn': (
        'ಶೈಲಿ', 'ಸೂಚನೆ', 'ಎಮೋಜಿ ಸೇರಿಸಿ', 'ಈ ಚಾಟ್\u200cನಲ್ಲಿ ಯಾವಾಗಲೂ ಬಳಸಿ',
        'ಈ ಚಾಟ್\u200cನಲ್ಲಿ ನೀವು ಕಳುಹಿಸುವ ಪ್ರತಿಯೊಂದು ಸಂದೇಶವನ್ನು ಈ ಸೆಟ್ಟಿಂಗ್\u200cಗಳ ಪ್ರಕಾರ ಮತ್ತೆ ಬರೆಯಲಾಗುತ್ತದೆ.',
        'ರಚಿಸಿ', 'ಮತ್ತೆ ರಚಿಸಿ', 'ಹೊಸ ಶೈಲಿ', 'ನನ್ನ ಖಾತೆಗೆ ಲಿಂಕ್ ಸೇರಿಸಿ', 'ಶೈಲಿಯ ಹೆಸರು', 'ಸೂಚನೆ ನಮೂದಿಸಿ', 'ತಟಸ್ಥ',
        'ಎಐ ಸಂಪಾದಕ',
    ),
    'lt': (
        'Stilius', 'Nurodymas', 'Pridėti jaustukų', 'Visada naudoti šiame pokalbyje',
        'Kiekviena šiame pokalbyje siunčiama žinutė bus perrašyta pagal šiuos nustatymus.', 'Generuoti',
        'Generuoti iš naujo', 'Naujas stilius', 'Pridėti nuorodą į mano paskyrą', 'Stiliaus pavadinimas',
        'Įveskite nurodymą', 'Neutralus', 'DI redaktorius',
    ),
    'lv': (
        'Stils', 'Norāde', 'Pievienot emocijzīmes', 'Vienmēr izmantot šajā tērzēšanā',
        'Katra šajā tērzēšanā nosūtītā ziņa tiks pārrakstīta atbilstoši šiem iestatījumiem.', 'Ģenerēt',
        'Ģenerēt vēlreiz', 'Jauns stils', 'Pievienot saiti uz manu kontu', 'Stila nosaukums', 'Ievadiet norādi',
        'Neitrāls', 'MI redaktors',
    ),
    'mk': (
        'Стил', 'Упатство', 'Додај емоџи', 'Секогаш користи во овој разговор',
        'Секоја порака што ќе ја испратите во овој разговор ќе биде преформулирана според овие поставки.',
        'Генерирај', 'Генерирај повторно', 'Нов стил', 'Додај врска до мојата сметка', 'Име на стилот',
        'Внесете упатство', 'Неутрален', 'Уредник со ВИ',
    ),
    'ml': (
        'ശൈലി', 'നിർദേശം', 'ഇമോജി ചേർക്കുക', 'ഈ ചാറ്റിൽ എപ്പോഴും ഉപയോഗിക്കുക',
        'ഈ ചാറ്റിൽ നിങ്ങൾ അയയ്ക്കുന്ന ഓരോ സന്ദേശവും ഈ ക്രമീകരണങ്ങൾ അനുസരിച്ച് മാറ്റിയെഴുതും.', 'സൃഷ്ടിക്കുക',
        'വീണ്ടും സൃഷ്ടിക്കുക', 'പുതിയ ശൈലി', 'എന്റെ അക്കൗണ്ടിലേക്കുള്ള ലിങ്ക് ചേർക്കുക', 'ശൈലിയുടെ പേര്',
        'ഒരു നിർദേശം നൽകുക', 'നിഷ്പക്ഷം', 'എഐ എഡിറ്റർ',
    ),
    'mn': (
        'Хэв маяг', 'Заавар', 'Эможи нэмэх', 'Энэ чатад үргэлж ашиглах',
        'Энэ чатад таны илгээсэн зурвас бүрийг эдгээр тохиргооны дагуу дахин бичнэ.', 'Үүсгэх', 'Дахин үүсгэх',
        'Шинэ хэв маяг', 'Миний бүртгэлийн холбоосыг нэмэх', 'Хэв маягийн нэр', 'Заавар оруулна уу',
        'Төвийг сахисан', 'ХОУ засварлагч',
    ),
    'mr': (
        'शैली', 'सूचना', 'इमोजी जोडा', 'या चॅटमध्ये नेहमी वापरा',
        'तुम्ही या चॅटमध्ये पाठवलेला प्रत्येक संदेश या सेटिंग्जनुसार पुन्हा लिहिला जाईल.', 'तयार करा',
        'पुन्हा तयार करा', 'नवीन शैली', 'माझ्या खात्याची लिंक जोडा', 'शैलीचे नाव', 'सूचना लिहा', 'तटस्थ',
        'एआय संपादक',
    ),
    'ms': (
        'Gaya', 'Arahan', 'Tambah emoji', 'Sentiasa gunakan dalam sembang ini',
        'Setiap mesej yang anda hantar dalam sembang ini akan ditulis semula mengikut tetapan ini.', 'Jana',
        'Jana semula', 'Gaya baharu', 'Tambah pautan ke akaun saya', 'Nama gaya', 'Masukkan arahan', 'Neutral',
        'Penyunting AI',
    ),
    'mt': (
        'Stil', 'Istruzzjoni', 'Żid l-emojis', 'Dejjem uża f’din it-taħdita',
        'Kull messaġġ li tibgħat f’din it-taħdita se jinkiteb mill-ġdid skont dawn is-settings.', 'Iġġenera',
        'Iġġenera mill-ġdid', 'Stil ġdid', 'Żid link għall-kont tiegħi', 'Isem l-istil', 'Daħħal istruzzjoni',
        'Newtrali', 'Editur bl-IA',
    ),
    'ne': (
        'शैली', 'निर्देशन', 'इमोजी थप्नुहोस्', 'यो च्याटमा सधैँ प्रयोग गर्नुहोस्',
        'तपाईंले यो च्याटमा पठाउने हरेक सन्देश यी सेटिङअनुसार पुनः लेखिनेछ।', 'सिर्जना गर्नुहोस्',
        'फेरि सिर्जना गर्नुहोस्', 'नयाँ शैली', 'मेरो खाताको लिङ्क थप्नुहोस्', 'शैलीको नाम', 'निर्देशन लेख्नुहोस्',
        'तटस्थ', 'एआई सम्पादक',
    ),
    'nn': (
        'Stil', 'Instruks', 'Legg til emojiar', 'Bruk alltid i denne samtalen',
        'Kvar melding du sender i denne samtalen, blir skriven om med desse innstillingane.', 'Generer',
        'Generer på nytt', 'Ny stil', 'Legg til ei lenkje til kontoen min', 'Stilnamn', 'Skriv inn ein instruks',
        'Nøytral', 'KI-redigering',
    ),
    'pa': (
        'ਸ਼ੈਲੀ', 'ਹਿਦਾਇਤ', 'ਇਮੋਜੀ ਜੋੜੋ', 'ਇਸ ਚੈਟ ਵਿੱਚ ਹਮੇਸ਼ਾ ਵਰਤੋ',
        'ਇਸ ਚੈਟ ਵਿੱਚ ਤੁਹਾਡੇ ਵੱਲੋਂ ਭੇਜਿਆ ਹਰ ਸੁਨੇਹਾ ਇਹਨਾਂ ਸੈਟਿੰਗਾਂ ਅਨੁਸਾਰ ਦੁਬਾਰਾ ਲਿਖਿਆ ਜਾਵੇਗਾ।', 'ਬਣਾਓ',
        'ਦੁਬਾਰਾ ਬਣਾਓ', 'ਨਵੀਂ ਸ਼ੈਲੀ', 'ਮੇਰੇ ਖਾਤੇ ਦਾ ਲਿੰਕ ਜੋੜੋ', 'ਸ਼ੈਲੀ ਦਾ ਨਾਮ', 'ਹਿਦਾਇਤ ਲਿਖੋ', 'ਨਿਰਪੱਖ',
        'ਏਆਈ ਸੰਪਾਦਕ',
    ),
    'pa-Arab': (
        'انداز', 'ہدایت', 'ایموجی پاؤ', 'ایس چیٹ وچ ہمیشہ ورتو',
        'تسی ایس چیٹ وچ جو وی سنیہا بھیجو گے اوہ ایہناں سیٹنگاں مطابق فیر لکھیا جاوے گا۔', 'بناؤ', 'فیر بناؤ',
        'نواں انداز', 'میرے کھاتے دا لنک پاؤ', 'انداز دا ناں', 'ہدایت لکھو', 'غیر جانبدار', 'اے آئی ایڈیٹر',
    ),
    'ps': (
        'سبک', 'لارښوونه', 'ایموجي ورزیات کړئ', 'په دې چټ کې تل وکاروئ',
        'هر پیغام چې تاسو یې په دې چټ کې لېږئ د دې امستنو له مخې به بیا ولیکل شي.', 'جوړ کړئ', 'بیا جوړ کړئ',
        'نوی سبک', 'زما د ګڼون تړونی ورزیات کړئ', 'د سبک نوم', 'لارښوونه ولیکئ', 'بې\u200cطرفه',
        'د مصنوعي ځیرکتیا سمونګر',
    ),
    'sd': (
        'انداز', 'هدايت', 'ايموجي شامل ڪريو', 'هن چيٽ ۾ هميشه استعمال ڪريو',
        'هن چيٽ ۾ توهان جو موڪليل هر پيغام هنن سيٽنگن موجب ٻيهر لکيو ويندو.', 'ٺاهيو', 'ٻيهر ٺاهيو', 'نئون انداز',
        'منهنجي اڪائونٽ جي لنڪ شامل ڪريو', 'انداز جو نالو', 'هدايت لکو', 'غير جانبدار', 'اي آءِ ايڊيٽر',
    ),
    'si': (
        'ශෛලිය', 'උපදෙස', 'ඉමෝජි එක් කරන්න', 'මෙම කතාබහේ සැමවිටම භාවිත කරන්න',
        'මෙම කතාබහේ ඔබ යවන සෑම පණිවිඩයක්ම මෙම සැකසීම් අනුව නැවත ලියනු ඇත.', 'ජනනය කරන්න', 'නැවත ජනනය කරන්න',
        'නව ශෛලිය', 'මගේ ගිණුමට සබැඳියක් එක් කරන්න', 'ශෛලියේ නම', 'උපදෙසක් ඇතුළත් කරන්න', 'මධ්\u200dයස්ථ',
        'කෘත්\u200dරිම බුද්ධි සංස්කාරකය',
    ),
    'sk': (
        'Štýl', 'Zadanie', 'Pridať emoji', 'Vždy používať v tomto čete',
        'Každá správa, ktorú odošlete v tomto čete, sa prepíše podľa týchto nastavení.', 'Vygenerovať',
        'Vygenerovať znova', 'Nový štýl', 'Pridať odkaz na môj účet', 'Názov štýlu', 'Zadajte pokyn', 'Neutrálny',
        'Editor s AI',
    ),
    'sl': (
        'Slog', 'Poziv', 'Dodaj emodžije', 'Vedno uporabi v tem klepetu',
        'Vsako sporočilo, ki ga pošljete v ta klepet, bo preoblikovano glede na te nastavitve.', 'Ustvari',
        'Ustvari znova', 'Nov slog', 'Dodaj povezavo do mojega računa', 'Ime sloga', 'Vnesite navodilo',
        'Nevtralen', 'Urejevalnik z UI',
    ),
    'sq': (
        'Stili', 'Udhëzim', 'Shto emoji', 'Përdore gjithmonë në këtë bisedë',
        'Çdo mesazh që dërgon në këtë bisedë do të rishkruhet sipas këtyre cilësimeve.', 'Gjenero', 'Rigjenero',
        'Stil i ri', 'Shto një lidhje te llogaria ime', 'Emri i stilit', 'Shkruaj një udhëzim', 'Neutral',
        'Redaktues me IA',
    ),
    'sr': (
        'Стил', 'Упутство', 'Додај емоџије', 'Увек користи у овом ћаскању',
        'Свака порука коју пошаљете у овом ћаскању биће преформулисана у складу са овим подешавањима.', 'Генериши',
        'Генериши поново', 'Нови стил', 'Додај линк до мог налога', 'Назив стила', 'Унесите упутство', 'Неутралан',
        'Уређивач са ВИ',
    ),
    'sw': (
        'Mtindo', 'Agizo', 'Ongeza emoji', 'Tumia kila wakati kwenye gumzo hili',
        'Kila ujumbe unaotuma kwenye gumzo hili utaandikwa upya kulingana na mipangilio hii.', 'Tengeneza',
        'Tengeneza tena', 'Mtindo mpya', 'Ongeza kiungo cha akaunti yangu', 'Jina la mtindo', 'Andika agizo',
        'Wastani', 'Kihariri cha AI',
    ),
    'ta': (
        'நடை', 'அறிவுறுத்தல்', 'எமோஜிகளைச் சேர்', 'இந்த அரட்டையில் எப்போதும் பயன்படுத்து',
        'இந்த அரட்டையில் நீங்கள் அனுப்பும் ஒவ்வொரு செய்தியும் இந்த அமைப்புகளின்படி மாற்றி எழுதப்படும்.',
        'உருவாக்கு', 'மீண்டும் உருவாக்கு', 'புதிய நடை', 'என் கணக்குக்கான இணைப்பைச் சேர்', 'நடையின் பெயர்',
        'அறிவுறுத்தலை உள்ளிடவும்', 'நடுநிலை', 'AI திருத்தி',
    ),
    'te': (
        'శైలి', 'సూచన', 'ఎమోజీలను జోడించు', 'ఈ చాట్\u200cలో ఎల్లప్పుడూ ఉపయోగించు',
        'ఈ చాట్\u200cలో మీరు పంపే ప్రతి సందేశం ఈ సెట్టింగ్\u200cల ప్రకారం తిరిగి రాయబడుతుంది.', 'రూపొందించు',
        'మళ్లీ రూపొందించు', 'కొత్త శైలి', 'నా ఖాతాకు లింక్\u200cను జోడించు', 'శైలి పేరు', 'సూచనను నమోదు చేయండి',
        'తటస్థం', 'ఏఐ ఎడిటర్',
    ),
    'tr': (
        'Tarz', 'İstem', 'Emoji ekle', 'Bu sohbette her zaman kullan',
        'Bu sohbette gönderdiğiniz her mesaj bu ayarlara göre yeniden yazılacak.', 'Oluştur', 'Yeniden oluştur',
        'Yeni tarz', 'Hesabıma bağlantı ekle', 'Tarz adı', 'Bir istem girin', 'Nötr', 'Yapay zekâ editörü',
    ),
    'uz': (
        'Uslub', 'Koʻrsatma', 'Emoji qoʻshish', 'Bu chatda doim ishlatish',
        'Bu chatda yuborgan har bir xabaringiz shu sozlamalar asosida qayta yoziladi.', 'Yaratish',
        'Qayta yaratish', 'Yangi uslub', 'Hisobimga havola qoʻshish', 'Uslub nomi', 'Koʻrsatma kiriting', 'Betaraf',
        'Sun’iy intellekt muharriri',
    ),
    'zh-Hant': (
        '語氣', '提示詞', '加入表情符號', '在此聊天中一律使用', '你在此聊天中傳送的每則訊息都會依照這些設定改寫。', '生成', '重新生成', '新增語氣', '加入我的帳號連結', '語氣名稱',
        '輸入提示詞', '中性', 'AI 編輯器',
    ),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
