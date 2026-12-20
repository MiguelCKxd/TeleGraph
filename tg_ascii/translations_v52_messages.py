"""5.2 desktop message and news actions, using the same strings as the mobile catalogues."""
from collections import ChainMap

ALIASES = {'Traducir': 'Translate', 'Volver': 'Back', 'Enviar': 'Send', 'Adjuntar': 'Attach', 'Guardar': 'Save'}
KEYS = ('Translate', 'Back', 'Send', 'Formatting', 'View {count} packs', '{count} monthly users')
ROWS = {
    'es': ('Traducir', 'Volver', 'Enviar', 'Formato', 'Ver {count} paquetes', '{count} usuarios al mes'),
    'ru': ('Перевести', 'Назад', 'Отправить', 'Форматирование', 'Показать наборы ({count})', '{count} пользователей в месяц'),
    'pl': ('Przetłumacz', 'Wstecz', 'Wyślij', 'Formatowanie', 'Pokaż zestawy ({count})', '{count} użytkowników miesięcznie'),
    'ca': ('Tradueix', 'Torna', 'Envia', 'Format', 'Mostra {count} paquets', '{count} usuaris al mes'),
    'ca-valencia': ('Traduïx', 'Torna', 'Envia', 'Format', 'Mostra {count} paquets', '{count} usuaris al mes'),
    'uk': ('Перекласти', 'Назад', 'Надіслати', 'Форматування', 'Переглянути набори ({count})', '{count} користувачів на місяць'),
    'zh-Hans': ('翻译', '返回', '发送', '格式', '查看 {count} 个表情包', '{count} 名月活跃用户'),
    'ko': ('번역', '뒤로', '보내기', '서식', '팩 {count}개 보기', '월간 사용자 {count}명'),
    'ja': ('翻訳', '戻る', '送信', '書式', '{count}個のパックを表示', '月間ユーザー{count}人'),
    'it': ('Traduci', 'Indietro', 'Invia', 'Formattazione', 'Vedi {count} pacchetti', '{count} utenti mensili'),
    'pt': ('Traduzir', 'Voltar', 'Enviar', 'Formatação', 'Ver {count} pacotes', '{count} utilizadores por mês'),
    'el': ('Μετάφραση', 'Πίσω', 'Αποστολή', 'Μορφοποίηση', 'Προβολή πακέτων ({count})', '{count} χρήστες τον μήνα'),
    'eu': ('Itzuli', 'Itzuli', 'Bidali', 'Formatua', 'Ikusi {count} pakete', '{count} erabiltzaile hilean'),
    'gl': ('Traducir', 'Volver', 'Enviar', 'Formato', 'Ver {count} paquetes', '{count} usuarios ao mes'),
    'oc-aran': ('Tradusir', 'Tornar', 'Mandar', 'Format', 'Veir {count} paquets', '{count} usatgèrs ath mes'),
    'an': ('Traducir', 'Tornar', 'Ninviar', 'Formato', 'Veyer {count} paquetz', '{count} usuarios a lo mes'),
    'ar': ('ترجمة', 'رجوع', 'إرسال', 'التنسيق', 'عرض الحزم ({count})', '{count} مستخدم شهريًا'),
    'fr': ('Traduire', 'Retour', 'Envoyer', 'Mise en forme', 'Afficher {count} lots', '{count} utilisateurs par mois'),
    'nl': ('Vertalen', 'Terug', 'Versturen', 'Opmaak', '{count} pakketten bekijken', '{count} gebruikers per maand'),
    'fi': ('Käännä', 'Takaisin', 'Lähetä', 'Muotoilu', 'Näytä paketit ({count})', '{count} käyttäjää kuukaudessa'),
    'be': ('Перакласці', 'Назад', 'Адправіць', 'Фарматаванне', 'Паказаць наборы ({count})', '{count} карыстальнікаў у месяц'),
    'ro': ('Tradu', 'Înapoi', 'Trimite', 'Formatare', 'Vezi pachetele ({count})', '{count} utilizatori lunar'),
    'sv': ('Översätt', 'Tillbaka', 'Skicka', 'Formatering', 'Visa {count} paket', '{count} användare per månad'),
    'nb': ('Oversett', 'Tilbake', 'Send', 'Formatering', 'Vis {count} pakker', '{count} brukere per måned'),
    'hi': ('अनुवाद करें', 'वापस', 'भेजें', 'फ़ॉर्मैटिंग', '{count} पैक देखें', '{count} मासिक उपयोगकर्ता'),
    'th': ('แปล', 'กลับ', 'ส่ง', 'การจัดรูปแบบ', 'ดู {count} แพ็ก', 'ผู้ใช้ {count} คนต่อเดือน'),
    'bn': ('অনুবাদ করুন', 'ফিরে যান', 'পাঠান', 'ফরম্যাটিং', '{count}টি প্যাক দেখুন', 'মাসে {count} জন ব্যবহারকারী'),
    'fil': ('Isalin', 'Bumalik', 'Ipadala', 'Pag-format', 'Tingnan ang {count} pakete', '{count} gumagamit bawat buwan'),
    'ur': ('ترجمہ کریں', 'واپس', 'بھیجیں', 'فارمیٹنگ', '{count} پیک دیکھیں', '{count} ماہانہ صارفین'),
    'vi': ('Dịch', 'Quay lại', 'Gửi', 'Định dạng', 'Xem {count} bộ', '{count} người dùng hàng tháng'),
    'he': ('תרגום', 'חזרה', 'שליחה', 'עיצוב טקסט', 'הצגת ערכות ({count})', '{count} משתמשים בחודש'),
}


def install(catalogues):
    for language, catalog in catalogues.items():
        labels = ROWS.get(language) or ROWS.get(language.split('-')[0])
        if labels is None:
            continue
        values = dict(zip(KEYS, labels, strict=True))
        if isinstance(catalog, dict):
            catalog.update(values)
        else:
            catalogues[language] = ChainMap(values, catalog)
