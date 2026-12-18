"""5.0.1.1: the option that makes the rows of the chat list smaller («Lista de chats compacta»)."""
from collections import ChainMap


KEYS = ('Compact chat list',)

LABELS = {
    'es': ('Lista de chats compacta',),
    'de': ('Kompakte Chatliste',),
    'fr': ('Liste de discussions compacte',),
    'it': ('Elenco chat compatto',),
    'pt': ('Lista de conversas compacta',),
    'ca': ('Llista de xats compacta',),
    'gl': ('Lista de chats compacta',),
    'eu': ('Txat-zerrenda trinkoa',),
    'an': ('Lista de chats compacta',),
    'oc-aran': ('Lista de chats compacta',),
    'cbk': ('Lista de chat compacto',),
    'ru': ('Компактный список чатов',),
    'uk': ('Компактний список чатів',),
    'be': ('Кампактны спіс чатаў',),
    'pl': ('Kompaktowa lista czatów',),
    'cs': ('Kompaktní seznam chatů',),
    'sk': ('Kompaktný zoznam četov',),
    'sl': ('Strnjen seznam klepetov',),
    'hr': ('Kompaktni popis razgovora',),
    'bs': ('Kompaktna lista razgovora',),
    'sr': ('Збијена листа ћаскања',),
    'mk': ('Збиена листа на разговори',),
    'bg': ('Компактен списък с чатове',),
    'ro': ('Listă de conversații compactă',),
    'hu': ('Tömör csevegőlista',),
    'el': ('Συμπαγής λίστα συνομιλιών',),
    'nl': ('Compacte chatlijst',),
    'af': ('Kompakte kletslys',),
    'da': ('Kompakt chatliste',),
    'sv': ('Kompakt chattlista',),
    'nb': ('Kompakt chatteliste',),
    'nn': ('Kompakt chatteliste',),
    'is': ('Þéttur spjalllisti',),
    'fi': ('Tiivis keskustelulista',),
    'et': ('Kompaktne vestluste loend',),
    'lv': ('Kompakts tērzēšanu saraksts',),
    'lt': ('Kompaktiškas pokalbių sąrašas',),
    'ga': ('Liosta comhrá dlúth',),
    'cy': ('Rhestr sgyrsiau gryno',),
    'mt': ('Lista kompatta taċ-chats',),
    'sq': ('Listë kompakte bisedash',),
    'eo': ('Kompakta babillisto',),
    'tr': ('Sıkışık sohbet listesi',),
    'az': ('Yığcam söhbət siyahısı',),
    'kk': ('Ықшам чаттар тізімі',),
    'uz': ('Ixcham chatlar roʻyxati',),
    'mn': ('Нягт чатын жагсаалт',),
    'ar': ('قائمة دردشات مضغوطة',),
    'he': ('רשימת צ׳אטים צפופה',),
    'fa': ('فهرست فشرده گفتگوها',),
    'ur': ('مختصر چیٹ فہرست',),
    'ps': ('د چټونو لنډ لېست',),
    'sd': ('مختصر چيٽ لسٽ',),
    'pa-Arab': ('سنگھڑی چیٹ لسٹ',),
    'hi': ('संक्षिप्त चैट सूची',),
    'mr': ('संक्षिप्त चॅट सूची',),
    'ne': ('सघन च्याट सूची',),
    'bn': ('সংক্ষিপ্ত চ্যাট তালিকা',),
    'gu': ('સંક્ષિપ્ત ચેટ સૂચિ',),
    'pa': ('ਸੰਖੇਪ ਚੈਟ ਸੂਚੀ',),
    'ta': ('சுருக்கமான அரட்டைப் பட்டியல்',),
    'te': ('కాంపాక్ట్ చాట్ జాబితా',),
    'kn': ('ಸಂಕ್ಷಿಪ್ತ ಚಾಟ್ ಪಟ್ಟಿ',),
    'ml': ('ഒതുക്കിയ ചാറ്റ് പട്ടിക',),
    'si': ('සංක්ෂිප්ත කතාබස් ලැයිස්තුව',),
    'th': ('รายการแชตแบบกะทัดรัด',),
    'vi': ('Danh sách trò chuyện thu gọn',),
    'id': ('Daftar obrolan ringkas',),
    'ms': ('Senarai sembang padat',),
    'fil': ('Siksik na listahan ng chat',),
    'sw': ('Orodha fupi ya gumzo',),
    'zh-Hans': ('紧凑聊天列表',),
    'zh-Hant': ('緊湊聊天列表',),
    'ja': ('コンパクトなチャットリスト',),
    'ko': ('간결한 채팅 목록',),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
