"""5.0.1: what the top of a chat says while older messages load, and where the conversation begins."""
from collections import ChainMap


KEYS = ('Loading earlier messages…', 'Beginning of the conversation')

LABELS = {
    'es': ('Cargando mensajes anteriores…', 'Inicio de la conversación'),
    'de': ('Frühere Nachrichten werden geladen…', 'Anfang der Unterhaltung'),
    'fr': ('Chargement des messages précédents…', 'Début de la conversation'),
    'it': ('Caricamento dei messaggi precedenti…', 'Inizio della conversazione'),
    'pt': ('A carregar mensagens anteriores…', 'Início da conversa'),
    'ca': ('S’estan carregant els missatges anteriors…', 'Inici de la conversa'),
    'gl': ('Cargando mensaxes anteriores…', 'Inicio da conversa'),
    'eu': ('Aurreko mezuak kargatzen…', 'Elkarrizketaren hasiera'),
    'an': ('Cargando mensaches anteriors…', 'Inicio d’a conversación'),
    'oc-aran': ('Cargant messatges anteriors…', 'Començament dera convèrsa'),
    'cbk': ('Ta carga el maga mensaje anterior…', 'Comienzo del conversación'),
    'ru': ('Загрузка предыдущих сообщений…', 'Начало переписки'),
    'uk': ('Завантаження попередніх повідомлень…', 'Початок розмови'),
    'be': ('Загрузка папярэдніх паведамленняў…', 'Пачатак размовы'),
    'pl': ('Wczytywanie wcześniejszych wiadomości…', 'Początek rozmowy'),
    'cs': ('Načítání starších zpráv…', 'Začátek konverzace'),
    'sk': ('Načítavajú sa staršie správy…', 'Začiatok konverzácie'),
    'sl': ('Nalaganje starejših sporočil…', 'Začetek pogovora'),
    'hr': ('Učitavanje starijih poruka…', 'Početak razgovora'),
    'bs': ('Učitavanje starijih poruka…', 'Početak razgovora'),
    'sr': ('Учитавање старијих порука…', 'Почетак разговора'),
    'mk': ('Се вчитуваат претходните пораки…', 'Почеток на разговорот'),
    'bg': ('Зареждане на по-стари съобщения…', 'Начало на разговора'),
    'ro': ('Se încarcă mesajele anterioare…', 'Începutul conversației'),
    'hu': ('Korábbi üzenetek betöltése…', 'A beszélgetés kezdete'),
    'el': ('Φόρτωση προηγούμενων μηνυμάτων…', 'Αρχή της συνομιλίας'),
    'nl': ('Eerdere berichten laden…', 'Begin van het gesprek'),
    'af': ('Vroeëre boodskappe word gelaai…', 'Begin van die gesprek'),
    'da': ('Indlæser tidligere beskeder…', 'Starten på samtalen'),
    'sv': ('Läser in tidigare meddelanden…', 'Början av konversationen'),
    'nb': ('Laster inn tidligere meldinger…', 'Starten på samtalen'),
    'nn': ('Lastar inn tidlegare meldingar…', 'Starten på samtalen'),
    'is': ('Hleður eldri skilaboðum…', 'Upphaf samtalsins'),
    'fi': ('Ladataan aiempia viestejä…', 'Keskustelun alku'),
    'et': ('Varasemate sõnumite laadimine…', 'Vestluse algus'),
    'lv': ('Ielādē iepriekšējās ziņas…', 'Sarunas sākums'),
    'lt': ('Įkeliamos ankstesnės žinutės…', 'Pokalbio pradžia'),
    'ga': ('Teachtaireachtaí níos luaithe á lódáil…', 'Tús an chomhrá'),
    'cy': ('Wrthi’n llwytho negeseuon cynharach…', 'Dechrau’r sgwrs'),
    'mt': ('Qed jitgħabbew messaġġi preċedenti…', 'Bidu tal-konversazzjoni'),
    'sq': ('Po ngarkohen mesazhet e mëparshme…', 'Fillimi i bisedës'),
    'eo': ('Ŝargante pli fruajn mesaĝojn…', 'Komenco de la konversacio'),
    'tr': ('Önceki mesajlar yükleniyor…', 'Sohbetin başlangıcı'),
    'az': ('Əvvəlki mesajlar yüklənir…', 'Söhbətin başlanğıcı'),
    'kk': ('Бұрынғы хабарлар жүктелуде…', 'Әңгіменің басы'),
    'uz': ('Avvalgi xabarlar yuklanmoqda…', 'Suhbat boshlanishi'),
    'mn': ('Өмнөх зурвасуудыг ачаалж байна…', 'Харилцан ярианы эхлэл'),
    'ar': ('جارٍ تحميل الرسائل السابقة…', 'بداية المحادثة'),
    'he': ('טוען הודעות קודמות…', 'תחילת השיחה'),
    'fa': ('در حال بارگیری پیام‌های قبلی…', 'آغاز گفتگو'),
    'ur': ('پچھلے پیغامات لوڈ ہو رہے ہیں…', 'گفتگو کا آغاز'),
    'ps': ('پخواني پیغامونه پورته کېږي…', 'د خبرو پیل'),
    'sd': ('اڳيان پيغام لوڊ ٿي رهيا آهن…', 'ڳالهه ٻولهه جي شروعات'),
    'pa-Arab': ('پچھلے سنیہے لوڈ ہو رہے نیں…', 'گل بات دا شروع'),
    'hi': ('पिछले संदेश लोड हो रहे हैं…', 'बातचीत की शुरुआत'),
    'mr': ('आधीचे संदेश लोड होत आहेत…', 'संभाषणाची सुरुवात'),
    'ne': ('अघिल्ला सन्देशहरू लोड हुँदैछन्…', 'कुराकानीको सुरुवात'),
    'bn': ('আগের বার্তাগুলি লোড হচ্ছে…', 'কথোপকথনের শুরু'),
    'gu': ('અગાઉના સંદેશા લોડ થઈ રહ્યા છે…', 'વાતચીતની શરૂઆત'),
    'pa': ('ਪਿਛਲੇ ਸੁਨੇਹੇ ਲੋਡ ਹੋ ਰਹੇ ਹਨ…', 'ਗੱਲਬਾਤ ਦੀ ਸ਼ੁਰੂਆਤ'),
    'ta': ('முந்தைய செய்திகள் ஏற்றப்படுகின்றன…', 'உரையாடலின் தொடக்கம்'),
    'te': ('మునుపటి సందేశాలు లోడ్ అవుతున్నాయి…', 'సంభాషణ ప్రారంభం'),
    'kn': ('ಹಿಂದಿನ ಸಂದೇಶಗಳು ಲೋಡ್ ಆಗುತ್ತಿವೆ…', 'ಸಂಭಾಷಣೆಯ ಆರಂಭ'),
    'ml': ('മുൻ സന്ദേശങ്ങൾ ലോഡ് ചെയ്യുന്നു…', 'സംഭാഷണത്തിന്റെ തുടക്കം'),
    'si': ('පෙර පණිවිඩ පූරණය වෙමින්…', 'සංවාදයේ ආරම්භය'),
    'th': ('กำลังโหลดข้อความก่อนหน้า…', 'จุดเริ่มต้นของการสนทนา'),
    'vi': ('Đang tải tin nhắn trước đó…', 'Đầu cuộc trò chuyện'),
    'id': ('Memuat pesan sebelumnya…', 'Awal percakapan'),
    'ms': ('Memuatkan mesej terdahulu…', 'Permulaan perbualan'),
    'fil': ('Nilo-load ang mga naunang mensahe…', 'Simula ng usapan'),
    'sw': ('Inapakia ujumbe wa awali…', 'Mwanzo wa mazungumzo'),
    'zh-Hans': ('正在加载更早的消息…', '对话开始'),
    'zh-Hant': ('正在載入較早的訊息…', '對話開始'),
    'ja': ('以前のメッセージを読み込み中…', '会話の始まり'),
    'ko': ('이전 메시지를 불러오는 중…', '대화의 시작'),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
