"""5.1: the mini app menu («Recargar») and the retry after a failed launch («Reintentar»)."""
from collections import ChainMap


KEYS = ('Reload',)

LABELS = {
    'es': ('Recargar',), 'de': ('Neu laden',), 'fr': ('Recharger',), 'it': ('Ricarica',), 'pt': ('Recarregar',),
    'ca': ('Torna a carregar',), 'gl': ('Recargar',), 'eu': ('Birkargatu',), 'an': ('Recargar',),
    'oc-aran': ('Recargar',), 'cbk': ('Recarga',), 'ru': ('Перезагрузить',), 'uk': ('Перезавантажити',),
    'be': ('Перазагрузіць',), 'pl': ('Załaduj ponownie',), 'cs': ('Znovu načíst',), 'sk': ('Znova načítať',),
    'sl': ('Znova naloži',), 'hr': ('Ponovno učitaj',), 'bs': ('Ponovo učitaj',), 'sr': ('Поново учитај',),
    'mk': ('Вчитај повторно',), 'bg': ('Презареди',), 'ro': ('Reîncarcă',), 'hu': ('Újratöltés',),
    'el': ('Επαναφόρτωση',), 'nl': ('Opnieuw laden',), 'af': ('Herlaai',), 'da': ('Genindlæs',),
    'sv': ('Läs in igen',), 'nb': ('Last inn på nytt',), 'nn': ('Last inn på nytt',), 'is': ('Endurhlaða',),
    'fi': ('Lataa uudelleen',), 'et': ('Laadi uuesti',), 'lv': ('Pārlādēt',), 'lt': ('Įkelti iš naujo',),
    'ga': ('Athlódáil',), 'cy': ('Ail-lwytho',), 'mt': ('Erġa’ għabbi',), 'sq': ('Ringarko',),
    'eo': ('Reŝargi',), 'tr': ('Yeniden yükle',), 'az': ('Yenidən yüklə',), 'kk': ('Қайта жүктеу',),
    'uz': ('Qayta yuklash',), 'mn': ('Дахин ачаалах',), 'ar': ('إعادة التحميل',), 'he': ('טעינה מחדש',),
    'fa': ('بارگذاری دوباره',), 'ur': ('دوبارہ لوڈ کریں',), 'ps': ('بیا پورته کول',), 'sd': ('ٻيهر لوڊ ڪريو',),
    'pa-Arab': ('مڑ لوڈ کرو',), 'hi': ('फिर से लोड करें',), 'mr': ('पुन्हा लोड करा',), 'ne': ('पुनः लोड गर्नुहोस्',),
    'bn': ('আবার লোড করুন',), 'gu': ('ફરી લોડ કરો',), 'pa': ('ਮੁੜ ਲੋਡ ਕਰੋ',), 'ta': ('மீண்டும் ஏற்று',),
    'te': ('మళ్లీ లోడ్ చేయి',), 'kn': ('ಮರುಲೋಡ್ ಮಾಡಿ',), 'ml': ('വീണ്ടും ലോഡ് ചെയ്യുക',), 'si': ('නැවත පූරණය කරන්න',),
    'th': ('โหลดใหม่',), 'vi': ('Tải lại',), 'id': ('Muat ulang',), 'ms': ('Muat semula',), 'fil': ('I-reload',),
    'sw': ('Pakia upya',), 'zh-Hans': ('重新加载',), 'zh-Hant': ('重新載入',), 'ja': ('再読み込み',), 'ko': ('새로고침',),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']
# «Retry» already exists in the other languages: only these lacked it.
RETRY = {'es': 'Reintentar', 'es-419': 'Reintentar', 'es-x-andaluz': 'Reintentar', 'es-x-chileno': 'Reintentar',
         'de': 'Erneut versuchen'}


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            extra = dict(zip(KEYS, words, strict=True))
            if language in RETRY and 'Retry' not in catalogues[language]:
                extra['Retry'] = RETRY[language]
            catalogues[language] = ChainMap(extra, catalogues[language])
    install_unread(catalogues)
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']


# 5.1: the line a chat opens at, above the first message not read yet.
UNREAD = {
    'es': 'Mensajes no leídos', 'de': 'Ungelesene Nachrichten', 'fr': 'Messages non lus', 'it': 'Messaggi non letti',
    'pt': 'Mensagens não lidas', 'ca': 'Missatges no llegits', 'gl': 'Mensaxes sen ler', 'eu': 'Irakurri gabeko mezuak',
    'an': 'Mensaches no leyius', 'oc-aran': 'Messatges non legits', 'cbk': 'Mensaje no leído',
    'ru': 'Непрочитанные сообщения', 'uk': 'Непрочитані повідомлення', 'be': 'Непрачытаныя паведамленні',
    'pl': 'Nieprzeczytane wiadomości', 'cs': 'Nepřečtené zprávy', 'sk': 'Neprečítané správy',
    'sl': 'Neprebrana sporočila', 'hr': 'Nepročitane poruke', 'bs': 'Nepročitane poruke', 'sr': 'Непрочитане поруке',
    'mk': 'Непрочитани пораки', 'bg': 'Непрочетени съобщения', 'ro': 'Mesaje necitite', 'hu': 'Olvasatlan üzenetek',
    'el': 'Μη αναγνωσμένα μηνύματα', 'nl': 'Ongelezen berichten', 'af': 'Ongeleesde boodskappe',
    'da': 'Ulæste beskeder', 'sv': 'Olästa meddelanden', 'nb': 'Uleste meldinger', 'nn': 'Ulesne meldingar',
    'is': 'Ólesin skilaboð', 'fi': 'Lukemattomat viestit', 'et': 'Lugemata sõnumid', 'lv': 'Nelasītās ziņas',
    'lt': 'Neperskaitytos žinutės', 'ga': 'Teachtaireachtaí gan léamh', 'cy': 'Negeseuon heb eu darllen',
    'mt': 'Messaġġi mhux moqrija', 'sq': 'Mesazhe të palexuara', 'eo': 'Nelegitaj mesaĝoj',
    'tr': 'Okunmamış mesajlar', 'az': 'Oxunmamış mesajlar', 'kk': 'Оқылмаған хабарлар',
    'uz': 'O‘qilmagan xabarlar', 'mn': 'Уншаагүй зурвасууд', 'ar': 'رسائل غير مقروءة', 'he': 'הודעות שלא נקראו',
    'fa': 'پیام‌های خوانده‌نشده', 'ur': 'غیر پڑھے پیغامات', 'ps': 'نالوستل شوي پیغامونه', 'sd': 'اڻ پڙهيل پيغام',
    'pa-Arab': 'ان پڑھے سنیہے', 'hi': 'अपठित संदेश', 'mr': 'न वाचलेले संदेश', 'ne': 'नपढिएका सन्देशहरू',
    'bn': 'অপঠিত বার্তা', 'gu': 'ન વાંચેલા સંદેશા', 'pa': 'ਅਣਪੜ੍ਹੇ ਸੁਨੇਹੇ', 'ta': 'படிக்காத செய்திகள்',
    'te': 'చదవని సందేశాలు', 'kn': 'ಓದದ ಸಂದೇಶಗಳು', 'ml': 'വായിക്കാത്ത സന്ദേശങ്ങൾ', 'si': 'නොකියවූ පණිවිඩ',
    'th': 'ข้อความที่ยังไม่ได้อ่าน', 'vi': 'Tin nhắn chưa đọc', 'id': 'Pesan belum dibaca',
    'ms': 'Mesej belum dibaca', 'fil': 'Mga hindi pa nababasang mensahe', 'sw': 'Ujumbe ambao haujasomwa',
    'zh-Hans': '未读消息', 'zh-Hant': '未讀訊息', 'ja': '未読メッセージ', 'ko': '읽지 않은 메시지',
}
UNREAD['es-419'] = UNREAD['es-x-andaluz'] = UNREAD['es-x-chileno'] = UNREAD['es']
UNREAD['ca-valencia'] = UNREAD['ca']


# 5.1: a bot's reply keyboard; the desktop catalogues have it except in these.
BOT_KEYBOARD = {'de': 'Bot-Tastatur', 'fil': 'Keyboard ng bot', 'es-419': 'Teclado del bot'}


def install_unread(catalogues):
    for language, words in UNREAD.items():
        if language in catalogues:
            catalogues[language] = ChainMap({'Unread messages': words}, catalogues[language])
    for language, words in BOT_KEYBOARD.items():
        if language in catalogues:
            catalogues[language] = ChainMap({'Bot keyboard': words}, catalogues[language])
