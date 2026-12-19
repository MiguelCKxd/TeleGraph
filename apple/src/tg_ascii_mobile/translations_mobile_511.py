"""5.1.1: «Tamaño de los chats» (a percentage that replaces «Lista de chats compacta») and the optional margin bands."""
from collections import ChainMap


KEYS = ('Chat size (%)', 'Margin bands', 'No bands', 'Top', 'Bottom', 'Top and bottom')

LABELS = {
    'es': ('Tamaño de los chats (%)', 'Bandas de margen', 'Sin bandas', 'Arriba', 'Abajo', 'Arriba y abajo'),
    'de': ('Chatgröße (%)', 'Randbalken', 'Keine Balken', 'Oben', 'Unten', 'Oben und unten'),
    'fr': ('Taille des discussions (%)', 'Bandes de marge', 'Aucune bande', 'En haut', 'En bas', 'En haut et en bas'),
    'it': ('Dimensione delle chat (%)', 'Bande di margine', 'Nessuna banda', 'In alto', 'In basso', 'In alto e in basso'),
    'pt': ('Tamanho das conversas (%)', 'Faixas de margem', 'Sem faixas', 'Em cima', 'Em baixo', 'Em cima e em baixo'),
    'ca': ('Mida dels xats (%)', 'Bandes de marge', 'Sense bandes', 'A dalt', 'A baix', 'A dalt i a baix'),
    'gl': ('Tamaño dos chats (%)', 'Bandas de marxe', 'Sen bandas', 'Arriba', 'Abaixo', 'Arriba e abaixo'),
    'eu': ('Txaten tamaina (%)', 'Marjina-bandak', 'Bandarik ez', 'Goian', 'Behean', 'Goian eta behean'),
    'an': ("Grandaria d'os chats (%)", 'Bandas de marguin', 'Sin bandas', 'Alto', 'Baixo', 'Alto y baixo'),
    'oc-aran': ('Talha des chats (%)', 'Bandes de marge', 'Sense bandes', 'Ensús', 'Enjós', 'Ensús e enjós'),
    'cbk': ('Tamaño del maga chat (%)', 'Banda de margen', 'Nuay banda', 'Arriba', 'Abajo', 'Arriba y abajo'),
    'ru': ('Размер чатов (%)', 'Полосы по краям', 'Без полос', 'Сверху', 'Снизу', 'Сверху и снизу'),
    'uk': ('Розмір чатів (%)', 'Смуги по краях', 'Без смуг', 'Згори', 'Знизу', 'Згори і знизу'),
    'be': ('Памер чатаў (%)', 'Палосы па краях', 'Без палос', 'Зверху', 'Знізу', 'Зверху і знізу'),
    'pl': ('Rozmiar czatów (%)', 'Pasy marginesu', 'Bez pasów', 'Na górze', 'Na dole', 'Na górze i na dole'),
    'cs': ('Velikost chatů (%)', 'Okrajové pruhy', 'Bez pruhů', 'Nahoře', 'Dole', 'Nahoře i dole'),
    'sk': ('Veľkosť četov (%)', 'Okrajové pruhy', 'Bez pruhov', 'Hore', 'Dole', 'Hore aj dole'),
    'sl': ('Velikost klepetov (%)', 'Robni pasovi', 'Brez pasov', 'Zgoraj', 'Spodaj', 'Zgoraj in spodaj'),
    'hr': ('Veličina razgovora (%)', 'Rubne trake', 'Bez traka', 'Gore', 'Dolje', 'Gore i dolje'),
    'bs': ('Veličina razgovora (%)', 'Rubne trake', 'Bez traka', 'Gore', 'Dole', 'Gore i dole'),
    'sr': ('Величина ћаскања (%)', 'Ивичне траке', 'Без трака', 'Горе', 'Доле', 'Горе и доле'),
    'mk': ('Големина на разговорите (%)', 'Рабни ленти', 'Без ленти', 'Горе', 'Долу', 'Горе и долу'),
    'bg': ('Размер на чатовете (%)', 'Ленти по краищата', 'Без ленти', 'Горе', 'Долу', 'Горе и долу'),
    'ro': ('Dimensiunea conversațiilor (%)', 'Benzi de margine', 'Fără benzi', 'Sus', 'Jos', 'Sus și jos'),
    'hu': ('Csevegések mérete (%)', 'Szegélysávok', 'Nincs sáv', 'Fent', 'Lent', 'Fent és lent'),
    'el': ('Μέγεθος συνομιλιών (%)', 'Λωρίδες περιθωρίου', 'Χωρίς λωρίδες', 'Πάνω', 'Κάτω', 'Πάνω και κάτω'),
    'nl': ('Chatgrootte (%)', 'Randbalken', 'Geen balken', 'Boven', 'Onder', 'Boven en onder'),
    'af': ('Kletsgrootte (%)', 'Kantstroke', 'Geen stroke', 'Bo', 'Onder', 'Bo en onder'),
    'da': ('Chatstørrelse (%)', 'Kantbjælker', 'Ingen bjælker', 'Øverst', 'Nederst', 'Øverst og nederst'),
    'sv': ('Chattstorlek (%)', 'Kantfält', 'Inga fält', 'Upptill', 'Nedtill', 'Upptill och nedtill'),
    'nb': ('Chattestørrelse (%)', 'Kantfelt', 'Ingen felt', 'Øverst', 'Nederst', 'Øverst og nederst'),
    'nn': ('Chattestorleik (%)', 'Kantfelt', 'Ingen felt', 'Øvst', 'Nedst', 'Øvst og nedst'),
    'is': ('Stærð spjalla (%)', 'Jaðarborðar', 'Engir borðar', 'Efst', 'Neðst', 'Efst og neðst'),
    'fi': ('Keskustelujen koko (%)', 'Reunapalkit', 'Ei palkkeja', 'Ylhäällä', 'Alhaalla', 'Ylhäällä ja alhaalla'),
    'et': ('Vestluste suurus (%)', 'Servaribad', 'Ribasid pole', 'Üleval', 'All', 'Üleval ja all'),
    'lv': ('Tērzēšanu izmērs (%)', 'Malu joslas', 'Bez joslām', 'Augšā', 'Apakšā', 'Augšā un apakšā'),
    'lt': ('Pokalbių dydis (%)', 'Kraštų juostos', 'Be juostų', 'Viršuje', 'Apačioje', 'Viršuje ir apačioje'),
    'ga': ('Méid na gcomhráite (%)', 'Bandaí imill', 'Gan bandaí', 'Thuas', 'Thíos', 'Thuas agus thíos'),
    'cy': ('Maint sgyrsiau (%)', 'Bandiau ymyl', 'Dim bandiau', 'Brig', 'Gwaelod', 'Brig a gwaelod'),
    'mt': ('Daqs taċ-chats (%)', 'Strixxi tal-marġni', 'Ebda strixxa', 'Fuq', 'Isfel', 'Fuq u isfel'),
    'sq': ('Madhësia e bisedave (%)', 'Shirita anësorë', 'Pa shirita', 'Lart', 'Poshtë', 'Lart dhe poshtë'),
    'eo': ('Grando de babiloj (%)', 'Randaj strioj', 'Sen strioj', 'Supre', 'Malsupre', 'Supre kaj malsupre'),
    'tr': ('Sohbet boyutu (%)', 'Kenar şeritleri', 'Şerit yok', 'Üstte', 'Altta', 'Üstte ve altta'),
    'az': ('Söhbət ölçüsü (%)', 'Kənar zolaqları', 'Zolaq yoxdur', 'Yuxarıda', 'Aşağıda', 'Yuxarıda və aşağıda'),
    'kk': ('Чаттар өлшемі (%)', 'Шет жолақтары', 'Жолақсыз', 'Жоғарыда', 'Төменде', 'Жоғарыда және төменде'),
    'uz': ('Chatlar oʻlchami (%)', 'Chekka chiziqlar', 'Chiziqsiz', 'Tepada', 'Pastda', 'Tepada va pastda'),
    'mn': ('Чатын хэмжээ (%)', 'Захын зурвас', 'Зурвасгүй', 'Дээр', 'Доор', 'Дээр ба доор'),
    'ar': ('حجم الدردشات (%)', 'أشرطة الهامش', 'بلا أشرطة', 'في الأعلى', 'في الأسفل', 'في الأعلى والأسفل'),
    'he': ('גודל הצ׳אטים (%)', 'פסי שוליים', 'ללא פסים', 'למעלה', 'למטה', 'למעלה ולמטה'),
    'fa': ('اندازهٔ گفتگوها (%)', 'نوارهای حاشیه', 'بدون نوار', 'بالا', 'پایین', 'بالا و پایین'),
    'ur': ('چیٹس کا سائز (%)', 'حاشیے کی پٹیاں', 'کوئی پٹی نہیں', 'اوپر', 'نیچے', 'اوپر اور نیچے'),
    'ps': ('د چټونو اندازه (%)', 'د څنډې پټۍ', 'پرته له پټیو', 'پورته', 'لاندې', 'پورته او لاندې'),
    'sd': ('چيٽن جي ماپ (%)', 'حاشيي جون پٽيون', 'ڪا پٽي نه', 'مٿي', 'هيٺ', 'مٿي ۽ هيٺ'),
    'pa-Arab': ('چیٹاں دا آکار (%)', 'حاشیے دیاں پٹیاں', 'کوئی پٹی نہیں', 'اُتے', 'تھلے', 'اُتے تے تھلے'),
    'hi': ('चैट का आकार (%)', 'हाशिये की पट्टियाँ', 'कोई पट्टी नहीं', 'ऊपर', 'नीचे', 'ऊपर और नीचे'),
    'mr': ('चॅटचा आकार (%)', 'समासाच्या पट्ट्या', 'पट्ट्या नाहीत', 'वर', 'खाली', 'वर आणि खाली'),
    'ne': ('च्याटको आकार (%)', 'किनाराका पट्टीहरू', 'पट्टी छैन', 'माथि', 'तल', 'माथि र तल'),
    'bn': ('চ্যাটের আকার (%)', 'মার্জিনের ব্যান্ড', 'কোনো ব্যান্ড নেই', 'উপরে', 'নিচে', 'উপরে ও নিচে'),
    'gu': ('ચેટનું કદ (%)', 'હાંસિયાની પટ્ટીઓ', 'કોઈ પટ્ટી નહીં', 'ઉપર', 'નીચે', 'ઉપર અને નીચે'),
    'pa': ('ਚੈਟਾਂ ਦਾ ਆਕਾਰ (%)', 'ਹਾਸ਼ੀਏ ਦੀਆਂ ਪੱਟੀਆਂ', 'ਕੋਈ ਪੱਟੀ ਨਹੀਂ', 'ਉੱਪਰ', 'ਹੇਠਾਂ', 'ਉੱਪਰ ਅਤੇ ਹੇਠਾਂ'),
    'ta': ('அரட்டைகளின் அளவு (%)', 'ஓரப் பட்டைகள்', 'பட்டைகள் இல்லை', 'மேலே', 'கீழே', 'மேலும் கீழும்'),
    'te': ('చాట్\u200cల పరిమాణం (%)', 'అంచు పట్టీలు', 'పట్టీలు లేవు', 'పైన', 'కింద', 'పైన మరియు కింద'),
    'kn': ('ಚಾಟ್\u200cಗಳ ಗಾತ್ರ (%)', 'ಅಂಚಿನ ಪಟ್ಟಿಗಳು', 'ಪಟ್ಟಿಗಳಿಲ್ಲ', 'ಮೇಲೆ', 'ಕೆಳಗೆ', 'ಮೇಲೆ ಮತ್ತು ಕೆಳಗೆ'),
    'ml': ('ചാറ്റുകളുടെ വലുപ്പം (%)', 'അരികിലെ ബാൻഡുകൾ', 'ബാൻഡുകളില്ല', 'മുകളിൽ', 'താഴെ', 'മുകളിലും താഴെയും'),
    'si': ('කතාබස්වල ප්\u200dරමාණය (%)', 'මායිම් තීරු', 'තීරු නැත', 'ඉහළ', 'පහළ', 'ඉහළ සහ පහළ'),
    'th': ('ขนาดแชท (%)', 'แถบขอบ', 'ไม่มีแถบ', 'ด้านบน', 'ด้านล่าง', 'ด้านบนและด้านล่าง'),
    'vi': ('Kích thước cuộc trò chuyện (%)', 'Dải lề', 'Không có dải', 'Trên', 'Dưới', 'Trên và dưới'),
    'id': ('Ukuran obrolan (%)', 'Pita tepi', 'Tanpa pita', 'Atas', 'Bawah', 'Atas dan bawah'),
    'ms': ('Saiz sembang (%)', 'Jalur tepi', 'Tiada jalur', 'Atas', 'Bawah', 'Atas dan bawah'),
    'fil': ('Laki ng mga chat (%)', 'Mga banda sa gilid', 'Walang banda', 'Itaas', 'Ibaba', 'Itaas at ibaba'),
    'sw': ('Ukubwa wa gumzo (%)', 'Mikanda ya pembeni', 'Bila mikanda', 'Juu', 'Chini', 'Juu na chini'),
    'zh-Hans': ('聊天大小 (%)', '边距条', '无边距条', '顶部', '底部', '顶部和底部'),
    'zh-Hant': ('聊天大小 (%)', '邊距條', '無邊距條', '頂部', '底部', '頂部和底部'),
    'ja': ('チャットのサイズ (%)', '余白の帯', '帯なし', '上', '下', '上と下'),
    'ko': ('채팅 크기 (%)', '여백 띠', '띠 없음', '위', '아래', '위와 아래'),
}

LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
