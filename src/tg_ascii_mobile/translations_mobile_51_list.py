"""5.1: what VoiceOver and TalkBack say in the chat list: a secret chat, the unread counter (one and several; the
languages with more plural forms say it as «unread: N»), and the @ and ♥ badges."""
from collections import ChainMap


KEYS = ('Secret chat', '1 unread message', '%d unread messages', 'Unread mentions', 'Unread reactions')

LABELS = {
    'es': ('Chat secreto', '1 mensaje sin leer', '%d mensajes sin leer', 'Menciones sin leer', 'Reacciones sin leer'),
    'de': ('Geheimer Chat', '1 ungelesene Nachricht', '%d ungelesene Nachrichten', 'Ungelesene Erwähnungen',
           'Ungelesene Reaktionen'),
    'fr': ('Discussion secrète', '1 message non lu', '%d messages non lus', 'Mentions non lues', 'Réactions non lues'),
    'it': ('Chat segreta', '1 messaggio non letto', '%d messaggi non letti', 'Menzioni non lette', 'Reazioni non lette'),
    'pt': ('Conversa secreta', '1 mensagem não lida', '%d mensagens não lidas', 'Menções não lidas',
           'Reações não lidas'),
    'ca': ('Xat secret', '1 missatge sense llegir', '%d missatges sense llegir', 'Mencions sense llegir',
           'Reaccions sense llegir'),
    'gl': ('Conversa secreta', '1 mensaxe sen ler', '%d mensaxes sen ler', 'Mencións sen ler', 'Reaccións sen ler'),
    'eu': ('Txat sekretua', 'Irakurri gabeko mezu 1', 'Irakurri gabeko %d mezu', 'Irakurri gabeko aipamenak',
           'Irakurri gabeko erreakzioak'),
    'an': ('Chat secreto', '1 mensache sin leyer', '%d mensaches sin leyer', 'Mencions sin leyer',
           'Reaccions sin leyer'),
    'oc-aran': ('Chat secret', '1 messatge sense liéger', '%d messatges sense liéger', 'Mencions sense liéger',
                'Reaccions sense liéger'),
    'cbk': ('Chat secreto', '1 mensaje no pa leido', '%d maga mensaje no pa leido', 'Maga mencion no pa leido',
            'Maga reaccion no pa leido'),
    'ru': ('Секретный чат', '1 непрочитанное сообщение', 'Непрочитанных сообщений: %d', 'Непрочитанные упоминания',
           'Непрочитанные реакции'),
    'uk': ('Секретний чат', '1 непрочитане повідомлення', 'Непрочитаних повідомлень: %d', 'Непрочитані згадки',
           'Непрочитані реакції'),
    'be': ('Сакрэтны чат', '1 непрачытанае паведамленне', 'Непрачытаных паведамленняў: %d', 'Непрачытаныя згадкі',
           'Непрачытаныя рэакцыі'),
    'pl': ('Czat sekretny', '1 nieprzeczytana wiadomość', 'Nieprzeczytane wiadomości: %d', 'Nieprzeczytane wzmianki',
           'Nieprzeczytane reakcje'),
    'cs': ('Tajný chat', '1 nepřečtená zpráva', 'Nepřečtené zprávy: %d', 'Nepřečtené zmínky', 'Nepřečtené reakce'),
    'sk': ('Tajný chat', '1 neprečítaná správa', 'Neprečítané správy: %d', 'Neprečítané zmienky',
           'Neprečítané reakcie'),
    'sl': ('Skrivni klepet', '1 neprebrano sporočilo', 'Neprebrana sporočila: %d', 'Neprebrane omembe',
           'Neprebrane reakcije'),
    'hr': ('Tajni chat', '1 nepročitana poruka', 'Nepročitane poruke: %d', 'Nepročitana spominjanja',
           'Nepročitane reakcije'),
    'bs': ('Tajni chat', '1 nepročitana poruka', 'Nepročitane poruke: %d', 'Nepročitana spominjanja',
           'Nepročitane reakcije'),
    'sr': ('Тајно ћаскање', '1 непрочитана порука', 'Непрочитане поруке: %d', 'Непрочитана помињања',
           'Непрочитане реакције'),
    'mk': ('Таен разговор', '1 непрочитана порака', 'Непрочитани пораки: %d', 'Непрочитани спомнувања',
           'Непрочитани реакции'),
    'bg': ('Таен чат', '1 непрочетено съобщение', '%d непрочетени съобщения', 'Непрочетени споменавания',
           'Непрочетени реакции'),
    'ro': ('Chat secret', '1 mesaj necitit', 'Mesaje necitite: %d', 'Mențiuni necitite', 'Reacții necitite'),
    'hu': ('Titkos csevegés', '1 olvasatlan üzenet', '%d olvasatlan üzenet', 'Olvasatlan említések',
           'Olvasatlan reakciók'),
    'el': ('Μυστική συνομιλία', '1 μη αναγνωσμένο μήνυμα', '%d μη αναγνωσμένα μηνύματα', 'Μη αναγνωσμένες αναφορές',
           'Μη αναγνωσμένες αντιδράσεις'),
    'nl': ('Geheime chat', '1 ongelezen bericht', '%d ongelezen berichten', 'Ongelezen vermeldingen',
           'Ongelezen reacties'),
    'af': ('Geheime klets', '1 ongeleesde boodskap', '%d ongeleesde boodskappe', 'Ongeleesde vermeldings',
           'Ongeleesde reaksies'),
    'da': ('Hemmelig chat', '1 ulæst besked', '%d ulæste beskeder', 'Ulæste omtaler', 'Ulæste reaktioner'),
    'sv': ('Hemlig chatt', '1 oläst meddelande', '%d olästa meddelanden', 'Olästa omnämnanden', 'Olästa reaktioner'),
    'nb': ('Hemmelig chat', '1 ulest melding', '%d uleste meldinger', 'Uleste omtaler', 'Uleste reaksjoner'),
    'nn': ('Hemmeleg chat', '1 ulesen melding', '%d ulesne meldingar', 'Ulesne omtalar', 'Ulesne reaksjonar'),
    'is': ('Leynispjall', '1 ólesin skilaboð', '%d ólesin skilaboð', 'Ólesnar tilvísanir', 'Ólesin viðbrögð'),
    'fi': ('Salainen keskustelu', '1 lukematon viesti', '%d lukematonta viestiä', 'Lukemattomat maininnat',
           'Lukemattomat reaktiot'),
    'et': ('Salavestlus', '1 lugemata sõnum', '%d lugemata sõnumit', 'Lugemata mainimised', 'Lugemata reaktsioonid'),
    'lv': ('Slepenā tērzēšana', '1 nelasīta ziņa', 'Nelasītas ziņas: %d', 'Nelasītas pieminēšanas',
           'Nelasītas reakcijas'),
    'lt': ('Slaptas pokalbis', '1 neperskaityta žinutė', 'Neperskaitytos žinutės: %d', 'Neperskaityti paminėjimai',
           'Neperskaitytos reakcijos'),
    'ga': ('Comhrá rúnda', '1 teachtaireacht neamhléite', 'Teachtaireachtaí neamhléite: %d', 'Luanna neamhléite',
           'Frithghníomhartha neamhléite'),
    'cy': ('Sgwrs gyfrinachol', '1 neges heb ei darllen', 'Negeseuon heb eu darllen: %d',
           'Crybwylliadau heb eu darllen', 'Ymatebion heb eu darllen'),
    'mt': ('Chat sigriet', '1 messaġġ mhux moqri', 'Messaġġi mhux moqrija: %d', 'Referenzi mhux moqrija',
           'Reazzjonijiet mhux moqrija'),
    'sq': ('Bisedë sekrete', '1 mesazh i palexuar', '%d mesazhe të palexuara', 'Përmendje të palexuara',
           'Reagime të palexuara'),
    'eo': ('Sekreta babilejo', '1 nelegita mesaĝo', '%d nelegitaj mesaĝoj', 'Nelegitaj mencioj', 'Nelegitaj reagoj'),
    'tr': ('Gizli sohbet', '1 okunmamış mesaj', '%d okunmamış mesaj', 'Okunmamış bahsetmeler', 'Okunmamış tepkiler'),
    'az': ('Gizli söhbət', '1 oxunmamış mesaj', '%d oxunmamış mesaj', 'Oxunmamış qeydlər', 'Oxunmamış reaksiyalar'),
    'kk': ('Құпия чат', '1 оқылмаған хабар', '%d оқылмаған хабар', 'Оқылмаған аталымдар', 'Оқылмаған реакциялар'),
    'uz': ('Maxfiy chat', '1 ta o‘qilmagan xabar', '%d ta o‘qilmagan xabar', 'O‘qilmagan eslatmalar',
           'O‘qilmagan reaksiyalar'),
    'mn': ('Нууц чат', '1 уншаагүй мессеж', '%d уншаагүй мессеж', 'Уншаагүй дурдалтууд', 'Уншаагүй хариу үйлдлүүд'),
    'ar': ('دردشة سرية', 'رسالة واحدة غير مقروءة', 'الرسائل غير المقروءة: %d', 'إشارات غير مقروءة',
           'تفاعلات غير مقروءة'),
    'he': ('צ׳אט סודי', 'הודעה אחת שלא נקראה', 'הודעות שלא נקראו: %d', 'אזכורים שלא נקראו', 'תגובות שלא נקראו'),
    'fa': ('گفتگوی مخفی', '۱ پیام خوانده‌نشده', '%d پیام خوانده‌نشده', 'اشاره‌های خوانده‌نشده',
           'واکنش‌های خوانده‌نشده'),
    'ur': ('خفیہ چیٹ', '1 ان پڑھا پیغام', '%d ان پڑھے پیغامات', 'ان پڑھے تذکرے', 'ان پڑھے ردعمل'),
    'ps': ('پټه چټ', '1 نالوستی پیغام', '%d نالوستي پیغامونه', 'نالوستي یادونې', 'نالوستي غبرګونونه'),
    'sd': ('ڳجهي چيٽ', '1 اڻ پڙهيل پيغام', '%d اڻ پڙهيل پيغام', 'اڻ پڙهيل ذڪر', 'اڻ پڙهيل ردعمل'),
    'pa-Arab': ('خفیہ چیٹ', '1 اݨ پڑھیا سنیہا', '%d اݨ پڑھے سنیہے', 'اݨ پڑھے ذکر', 'اݨ پڑھے ردعمل'),
    'hi': ('गुप्त चैट', '1 अपठित संदेश', '%d अपठित संदेश', 'अपठित उल्लेख', 'अपठित प्रतिक्रियाएँ'),
    'mr': ('गुप्त चॅट', '1 न वाचलेला संदेश', '%d न वाचलेले संदेश', 'न वाचलेले उल्लेख', 'न वाचलेल्या प्रतिक्रिया'),
    'ne': ('गोप्य च्याट', '1 नपढिएको सन्देश', '%d नपढिएका सन्देश', 'नपढिएका उल्लेख', 'नपढिएका प्रतिक्रिया'),
    'bn': ('গোপন চ্যাট', '১টি অপঠিত বার্তা', '%dটি অপঠিত বার্তা', 'অপঠিত উল্লেখ', 'অপঠিত প্রতিক্রিয়া'),
    'gu': ('ગુપ્ત ચેટ', '1 વણવાંચ્યો સંદેશ', '%d વણવાંચ્યા સંદેશ', 'વણવાંચ્યા ઉલ્લેખ', 'વણવાંચી પ્રતિક્રિયાઓ'),
    'pa': ('ਗੁਪਤ ਚੈਟ', '1 ਅਣਪੜ੍ਹਿਆ ਸੁਨੇਹਾ', '%d ਅਣਪੜ੍ਹੇ ਸੁਨੇਹੇ', 'ਅਣਪੜ੍ਹੇ ਜ਼ਿਕਰ', 'ਅਣਪੜ੍ਹੀਆਂ ਪ੍ਰਤੀਕਿਰਿਆਵਾਂ'),
    'ta': ('ரகசிய அரட்டை', '1 படிக்காத செய்தி', '%d படிக்காத செய்திகள்', 'படிக்காத குறிப்பீடுகள்',
           'படிக்காத எதிர்வினைகள்'),
    'te': ('రహస్య చాట్', '1 చదవని సందేశం', '%d చదవని సందేశాలు', 'చదవని ప్రస్తావనలు', 'చదవని ప్రతిస్పందనలు'),
    'kn': ('ರಹಸ್ಯ ಚಾಟ್', '1 ಓದದ ಸಂದೇಶ', '%d ಓದದ ಸಂದೇಶಗಳು', 'ಓದದ ಉಲ್ಲೇಖಗಳು', 'ಓದದ ಪ್ರತಿಕ್ರಿಯೆಗಳು'),
    'ml': ('രഹസ്യ ചാറ്റ്', 'വായിക്കാത്ത 1 സന്ദേശം', 'വായിക്കാത്ത %d സന്ദേശങ്ങൾ', 'വായിക്കാത്ത പരാമർശങ്ങൾ',
           'വായിക്കാത്ത പ്രതികരണങ്ങൾ'),
    'si': ('රහස් කතාබහ', 'නොකියවූ පණිවිඩ 1', 'නොකියවූ පණිවිඩ %d', 'නොකියවූ සඳහන් කිරීම්', 'නොකියවූ ප්‍රතිචාර'),
    'th': ('แชทลับ', 'ข้อความที่ยังไม่อ่าน 1 ข้อความ', 'ข้อความที่ยังไม่อ่าน %d ข้อความ', 'การกล่าวถึงที่ยังไม่อ่าน',
           'รีแอคชันที่ยังไม่อ่าน'),
    'vi': ('Trò chuyện bí mật', '1 tin nhắn chưa đọc', '%d tin nhắn chưa đọc', 'Lượt nhắc chưa đọc',
           'Cảm xúc chưa đọc'),
    'id': ('Obrolan rahasia', '1 pesan belum dibaca', '%d pesan belum dibaca', 'Sebutan belum dibaca',
           'Reaksi belum dibaca'),
    'ms': ('Sembang rahsia', '1 mesej belum dibaca', '%d mesej belum dibaca', 'Sebutan belum dibaca',
           'Reaksi belum dibaca'),
    'fil': ('Lihim na chat', '1 hindi pa nababasang mensahe', '%d hindi pa nababasang mensahe',
            'Mga hindi pa nababasang pagbanggit', 'Mga hindi pa nababasang reaksyon'),
    'sw': ('Gumzo la siri', 'Ujumbe 1 haujasomwa', 'Jumbe %d hazijasomwa', 'Kutajwa ambako hakujasomwa',
           'Maitikio ambayo hayajasomwa'),
    'zh-Hans': ('私密聊天', '1 条未读消息', '%d 条未读消息', '未读提及', '未读回应'),
    'zh-Hant': ('私密聊天', '1 則未讀訊息', '%d 則未讀訊息', '未讀提及', '未讀心情回應'),
    'ja': ('シークレットチャット', '未読メッセージ 1 件', '未読メッセージ %d 件', '未読のメンション', '未読のリアクション'),
    'ko': ('비밀 대화', '읽지 않은 메시지 1개', '읽지 않은 메시지 %d개', '읽지 않은 멘션', '읽지 않은 반응'),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']

# The marks after a name (Telegram's verified, SCAM and FAKE) already exist in the other languages: only these
# lacked them.
MARKS = {
    'es': {'Verified': 'Verificado', 'Scam': 'Estafa', 'Fake': 'Falso'},
    'de': {'Verified': 'Verifiziert', 'Scam': 'Betrug', 'Fake': 'Fake'},
}
MARKS['es-419'] = MARKS['es']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            extra = dict(zip(KEYS, words, strict=True))
            for key, word in MARKS.get(language, {}).items():
                if not catalogues[language].get(key):
                    extra[key] = word
            catalogues[language] = ChainMap(extra, catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
