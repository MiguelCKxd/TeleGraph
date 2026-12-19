"""5.1.1 (2): «Tamaño de las fotos» (a percentage of Telegram's photo in the chat list) and the «Archivados» row over
the list, which can be hidden from its own menu and shown again from the list's, as in Telegram."""
from collections import ChainMap


KEYS = ('Photo size (%)', 'Archived chats in the chat list', 'Hide archived chats', 'Show archived chats')

LABELS = {
    'es': ('Tamaño de las fotos (%)', 'Archivados en la lista de chats', 'Ocultar archivados', 'Mostrar archivados'),
    'de': ('Fotogröße (%)', 'Archivierte Chats in der Chatliste', 'Archivierte Chats ausblenden', 'Archivierte Chats einblenden'),
    'fr': ('Taille des photos (%)', 'Discussions archivées dans la liste', 'Masquer les discussions archivées',
           'Afficher les discussions archivées'),
    'it': ('Dimensione delle foto (%)', 'Chat archiviate nell’elenco delle chat', 'Nascondi chat archiviate', 'Mostra chat archiviate'),
    'pt': ('Tamanho das fotos (%)', 'Conversas arquivadas na lista', 'Ocultar conversas arquivadas', 'Mostrar conversas arquivadas'),
    'ca': ('Mida de les fotos (%)', 'Xats arxivats a la llista de xats', 'Amaga els xats arxivats', 'Mostra els xats arxivats'),
    'gl': ('Tamaño das fotos (%)', 'Chats arquivados na lista de chats', 'Ocultar os arquivados', 'Amosar os arquivados'),
    'eu': ('Argazkien tamaina (%)', 'Artxibatutako txatak txat-zerrendan', 'Ezkutatu artxibatutako txatak', 'Erakutsi artxibatutako txatak'),
    'an': ("Grandaria d'as fotos (%)", "Chats archivaus en a lista de chats", 'Amagar os archivaus', 'Amostrar os archivaus'),
    'oc-aran': ('Talha des fotos (%)', 'Chats archivats ena lista de chats', 'Amagar es chats archivats', 'Mostrar es chats archivats'),
    'cbk': ('Tamaño del maga foto (%)', 'Maga chat archivado na lista', 'Esconde el maga archivado', 'Enseña el maga archivado'),
    'ru': ('Размер фото (%)', 'Архив в списке чатов', 'Скрыть архив', 'Показать архив'),
    'uk': ('Розмір фото (%)', 'Архів у списку чатів', 'Приховати архів', 'Показати архів'),
    'be': ('Памер фота (%)', 'Архіў у спісе чатаў', 'Схаваць архіў', 'Паказаць архіў'),
    'pl': ('Rozmiar zdjęć (%)', 'Archiwum na liście czatów', 'Ukryj archiwum', 'Pokaż archiwum'),
    'cs': ('Velikost fotek (%)', 'Archiv v seznamu chatů', 'Skrýt archiv', 'Zobrazit archiv'),
    'sk': ('Veľkosť fotiek (%)', 'Archív v zozname četov', 'Skryť archív', 'Zobraziť archív'),
    'sl': ('Velikost fotografij (%)', 'Arhiv na seznamu klepetov', 'Skrij arhiv', 'Prikaži arhiv'),
    'hr': ('Veličina fotografija (%)', 'Arhiva na popisu razgovora', 'Sakrij arhivu', 'Prikaži arhivu'),
    'bs': ('Veličina fotografija (%)', 'Arhiva na listi razgovora', 'Sakrij arhivu', 'Prikaži arhivu'),
    'sr': ('Величина фотографија (%)', 'Архива на листи ћаскања', 'Сакриј архиву', 'Прикажи архиву'),
    'mk': ('Големина на фотографиите (%)', 'Архива во списокот разговори', 'Скриј ја архивата', 'Прикажи ја архивата'),
    'bg': ('Размер на снимките (%)', 'Архив в списъка с чатове', 'Скриване на архива', 'Показване на архива'),
    'ro': ('Dimensiunea fotografiilor (%)', 'Arhiva în lista de conversații', 'Ascunde arhiva', 'Afișează arhiva'),
    'hu': ('Fotók mérete (%)', 'Archívum a csevegőlistában', 'Archívum elrejtése', 'Archívum megjelenítése'),
    'el': ('Μέγεθος φωτογραφιών (%)', 'Αρχειοθήκη στη λίστα συνομιλιών', 'Απόκρυψη αρχειοθήκης', 'Εμφάνιση αρχειοθήκης'),
    'nl': ('Fotogrootte (%)', 'Archief in de chatlijst', 'Archief verbergen', 'Archief tonen'),
    'af': ('Fotogrootte (%)', 'Argief in die kletslys', 'Versteek argief', 'Wys argief'),
    'da': ('Billedstørrelse (%)', 'Arkiv i chatlisten', 'Skjul arkiv', 'Vis arkiv'),
    'sv': ('Bildstorlek (%)', 'Arkiv i chattlistan', 'Dölj arkiv', 'Visa arkiv'),
    'nb': ('Bildestørrelse (%)', 'Arkiv i chattelisten', 'Skjul arkiv', 'Vis arkiv'),
    'nn': ('Biletstorleik (%)', 'Arkiv i chattelista', 'Gøym arkiv', 'Vis arkiv'),
    'is': ('Stærð mynda (%)', 'Safn í spjalllistanum', 'Fela safn', 'Sýna safn'),
    'fi': ('Kuvien koko (%)', 'Arkisto keskusteluluettelossa', 'Piilota arkisto', 'Näytä arkisto'),
    'et': ('Fotode suurus (%)', 'Arhiiv vestluste loendis', 'Peida arhiiv', 'Näita arhiivi'),
    'lv': ('Fotoattēlu izmērs (%)', 'Arhīvs tērzēšanu sarakstā', 'Paslēpt arhīvu', 'Rādīt arhīvu'),
    'lt': ('Nuotraukų dydis (%)', 'Archyvas pokalbių sąraše', 'Slėpti archyvą', 'Rodyti archyvą'),
    'ga': ('Méid na ngrianghraf (%)', 'Cartlann i liosta na gcomhráite', 'Folaigh an chartlann', 'Taispeáin an chartlann'),
    'cy': ('Maint lluniau (%)', 'Archif yn y rhestr sgyrsiau', 'Cuddio’r archif', 'Dangos yr archif'),
    'mt': ('Daqs tar-ritratti (%)', 'Arkivju fil-lista taċ-chats', 'Aħbi l-arkivju', 'Uri l-arkivju'),
    'sq': ('Madhësia e fotove (%)', 'Arkivi në listën e bisedave', 'Fshih arkivin', 'Shfaq arkivin'),
    'eo': ('Grando de fotoj (%)', 'Arkivo en la listo de babiloj', 'Kaŝi arkivon', 'Montri arkivon'),
    'tr': ('Fotoğraf boyutu (%)', 'Sohbet listesinde arşiv', 'Arşivi gizle', 'Arşivi göster'),
    'az': ('Fotoların ölçüsü (%)', 'Söhbət siyahısında arxiv', 'Arxivi gizlət', 'Arxivi göstər'),
    'kk': ('Фото өлшемі (%)', 'Чаттар тізіміндегі мұрағат', 'Мұрағатты жасыру', 'Мұрағатты көрсету'),
    'uz': ('Rasmlar oʻlchami (%)', 'Chatlar roʻyxatida arxiv', 'Arxivni yashirish', 'Arxivni koʻrsatish'),
    'mn': ('Зургийн хэмжээ (%)', 'Чатын жагсаалт дахь архив', 'Архивыг нуух', 'Архивыг харуулах'),
    'ar': ('حجم الصور (%)', 'الأرشيف في قائمة الدردشات', 'إخفاء الأرشيف', 'إظهار الأرشيف'),
    'he': ('גודל התמונות (%)', 'הארכיון ברשימת הצ׳אטים', 'הסתרת הארכיון', 'הצגת הארכיון'),
    'fa': ('اندازهٔ عکس‌ها (%)', 'بایگانی در فهرست گفتگوها', 'پنهان کردن بایگانی', 'نمایش بایگانی'),
    'ur': ('تصاویر کا سائز (%)', 'چیٹ کی فہرست میں آرکائیو', 'آرکائیو چھپائیں', 'آرکائیو دکھائیں'),
    'ps': ('د انځورونو اندازه (%)', 'د چټونو په لېست کې آرشیف', 'آرشیف پټ کړئ', 'آرشیف وښایاست'),
    'sd': ('تصويرن جي ماپ (%)', 'چيٽن جي فهرست ۾ آرڪائيو', 'آرڪائيو لڪايو', 'آرڪائيو ڏيکاريو'),
    'pa-Arab': ('تصویراں دا آکار (%)', 'چیٹاں دی لسٹ وچ آرکائیو', 'آرکائیو لکاؤ', 'آرکائیو وکھاؤ'),
    'hi': ('फ़ोटो का आकार (%)', 'चैट सूची में संग्रह', 'संग्रह छिपाएँ', 'संग्रह दिखाएँ'),
    'mr': ('फोटोंचा आकार (%)', 'चॅट सूचीमध्ये संग्रह', 'संग्रह लपवा', 'संग्रह दाखवा'),
    'ne': ('फोटोको आकार (%)', 'च्याट सूचीमा संग्रह', 'संग्रह लुकाउनुहोस्', 'संग्रह देखाउनुहोस्'),
    'bn': ('ছবির আকার (%)', 'চ্যাট তালিকায় আর্কাইভ', 'আর্কাইভ লুকান', 'আর্কাইভ দেখান'),
    'gu': ('ફોટાનું કદ (%)', 'ચેટ સૂચિમાં આર્કાઇવ', 'આર્કાઇવ છુપાવો', 'આર્કાઇવ બતાવો'),
    'pa': ('ਫ਼ੋਟੋਆਂ ਦਾ ਆਕਾਰ (%)', 'ਚੈਟ ਸੂਚੀ ਵਿੱਚ ਆਰਕਾਈਵ', 'ਆਰਕਾਈਵ ਲੁਕਾਓ', 'ਆਰਕਾਈਵ ਦਿਖਾਓ'),
    'ta': ('படங்களின் அளவு (%)', 'அரட்டைப் பட்டியலில் காப்பகம்', 'காப்பகத்தை மறை', 'காப்பகத்தைக் காட்டு'),
    'te': ('ఫోటోల పరిమాణం (%)', 'చాట్ జాబితాలో ఆర్కైవ్', 'ఆర్కైవ్\u200cను దాచు', 'ఆర్కైవ్\u200cను చూపు'),
    'kn': ('ಫೋಟೋಗಳ ಗಾತ್ರ (%)', 'ಚಾಟ್ ಪಟ್ಟಿಯಲ್ಲಿ ಆರ್ಕೈವ್', 'ಆರ್ಕೈವ್ ಮರೆಮಾಡಿ', 'ಆರ್ಕೈವ್ ತೋರಿಸಿ'),
    'ml': ('ഫോട്ടോകളുടെ വലുപ്പം (%)', 'ചാറ്റ് ലിസ്റ്റിൽ ആർക്കൈവ്', 'ആർക്കൈവ് മറയ്ക്കുക', 'ആർക്കൈവ് കാണിക്കുക'),
    'si': ('ඡායාරූපවල ප්\u200dරමාණය (%)', 'කතාබස් ලැයිස්තුවේ සංරක්ෂණය', 'සංරක්ෂණය සඟවන්න', 'සංරක්ෂණය පෙන්වන්න'),
    'th': ('ขนาดรูปภาพ (%)', 'คลังเก็บในรายการแชท', 'ซ่อนคลังเก็บ', 'แสดงคลังเก็บ'),
    'vi': ('Kích thước ảnh (%)', 'Lưu trữ trong danh sách trò chuyện', 'Ẩn lưu trữ', 'Hiện lưu trữ'),
    'id': ('Ukuran foto (%)', 'Arsip di daftar obrolan', 'Sembunyikan arsip', 'Tampilkan arsip'),
    'ms': ('Saiz foto (%)', 'Arkib dalam senarai sembang', 'Sembunyikan arkib', 'Tunjukkan arkib'),
    'fil': ('Laki ng mga larawan (%)', 'Archive sa listahan ng chat', 'Itago ang archive', 'Ipakita ang archive'),
    'sw': ('Ukubwa wa picha (%)', 'Kumbukumbu kwenye orodha ya gumzo', 'Ficha kumbukumbu', 'Onyesha kumbukumbu'),
    'zh-Hans': ('照片大小 (%)', '聊天列表中的归档', '隐藏归档', '显示归档'),
    'zh-Hant': ('照片大小 (%)', '聊天列表中的封存', '隱藏封存', '顯示封存'),
    'ja': ('写真のサイズ (%)', 'チャットリストのアーカイブ', 'アーカイブを隠す', 'アーカイブを表示'),
    'ko': ('사진 크기 (%)', '채팅 목록의 보관함', '보관함 숨기기', '보관함 표시'),
}

LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
