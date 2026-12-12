"""Contact-card labels shared by desktop, mobile, watches and TV."""
from collections import ChainMap

KEYS = ('Has you in their contacts', 'Does not have you in their contacts', 'Saved in your contacts', 'First retained message')
ROWS = {
    'es': ('Te tiene en sus contactos', 'No te tiene en sus contactos', 'Guardado en tus contactos', 'Primer mensaje conservado'),
    'ca': ('Et té als seus contactes', 'No et té als seus contactes', 'Desat als teus contactes', 'Primer missatge conservat'),
    'ru': ('Вы есть в контактах этого пользователя', 'Вас нет в контактах этого пользователя', 'Добавлен в ваши контакты', 'Первое сохранившееся сообщение'),
    'pl': ('Ma Cię w kontaktach', 'Nie ma Cię w kontaktach', 'Data dodania do kontaktów', 'Pierwsza zachowana wiadomość'),
    'uk': ('Ви є в контактах цього користувача', 'Вас немає в контактах цього користувача', 'Додано до ваших контактів', 'Перше збережене повідомлення'),
    'zh-Hans': ('对方已将你添加为联系人', '对方未将你添加为联系人', '添加到联系人的日期', '最早保留的消息'),
    'ko': ('상대방의 연락처에 내가 있습니다', '상대방의 연락처에 내가 없습니다', '내 연락처에 추가한 날짜', '남아 있는 첫 메시지'),
    'ja': ('相手の連絡先に登録されています', '相手の連絡先に登録されていません', '連絡先に追加した日', '残っている最初のメッセージ'),
    'it': ('Ti ha tra i suoi contatti', 'Non ti ha tra i suoi contatti', 'Data di aggiunta ai tuoi contatti', 'Primo messaggio conservato'),
    'pt': ('Tem-te nos contactos', 'Não te tem nos contactos', 'Data de adição aos teus contactos', 'Primeira mensagem conservada'),
    'el': ('Σε έχει στις επαφές του', 'Δεν σε έχει στις επαφές του', 'Προσθήκη στις επαφές σου', 'Πρώτο μήνυμα που διατηρείται'),
    'eu': ('Bere kontaktuetan zaude', 'Ez zaude bere kontaktuetan', 'Zure kontaktuetan gordetako data', 'Gordetzen den lehen mezua'),
    'gl': ('Tente nos seus contactos', 'Non te ten nos seus contactos', 'Gardado nos teus contactos', 'Primeira mensaxe conservada'),
    'oc-aran': ('Te ten entre es sòns contactes', 'Non te ten entre es sòns contactes', 'Sauvament enes tòns contactes', 'Prumèr messatge conservat'),
    'an': ('Te tien en os suyos contactos', 'No te tien en os suyos contactos', 'Alzau en os tuyos contactos', 'Primer mensache conservau'),
    'ar': ('أنت ضمن جهات اتصال هذا الشخص', 'لست ضمن جهات اتصال هذا الشخص', 'تاريخ الإضافة إلى جهات اتصالك', 'أقدم رسالة باقية'),
    'fr': ('Vous figurez dans ses contacts', 'Vous ne figurez pas dans ses contacts', 'Date d’ajout à vos contacts', 'Premier message conservé'),
    'nl': ('Je staat in de contacten van deze persoon', 'Je staat niet in de contacten van deze persoon', 'Toegevoegd aan je contacten', 'Eerste bewaarde bericht'),
    'fi': ('Olet tämän henkilön yhteystiedoissa', 'Et ole tämän henkilön yhteystiedoissa', 'Lisätty yhteystietoihisi', 'Ensimmäinen säilynyt viesti'),
    'be': ('Вы ёсць у кантактах гэтага карыстальніка', 'Вас няма ў кантактах гэтага карыстальніка', 'Дададзены ў вашы кантакты', 'Першае захаванае паведамленне'),
    'ro': ('Te are în lista de contacte', 'Nu te are în lista de contacte', 'Adăugat în contactele tale', 'Primul mesaj păstrat'),
    'sv': ('Du finns i personens kontakter', 'Du finns inte i personens kontakter', 'Tillagd i dina kontakter', 'Första bevarade meddelandet'),
    'nb': ('Du er i personens kontaktliste', 'Du er ikke i personens kontaktliste', 'Lagt til i kontaktene dine', 'Første bevarte melding'),
    'hi': ('आप इस व्यक्ति के संपर्कों में हैं', 'आप इस व्यक्ति के संपर्कों में नहीं हैं', 'आपके संपर्कों में जोड़े जाने की तारीख', 'सबसे पुराना उपलब्ध संदेश'),
    'th': ('คุณอยู่ในรายชื่อผู้ติดต่อของบุคคลนี้', 'คุณไม่ได้อยู่ในรายชื่อผู้ติดต่อของบุคคลนี้', 'วันที่เพิ่มในรายชื่อผู้ติดต่อของคุณ', 'ข้อความแรกที่ยังอยู่'),
    'bn': ('আপনি এই ব্যক্তির পরিচিতির তালিকায় আছেন', 'আপনি এই ব্যক্তির পরিচিতির তালিকায় নেই', 'আপনার পরিচিতিতে যোগ করার তারিখ', 'প্রথম সংরক্ষিত বার্তা'),
    'fil': ('Kasama ka sa mga contact niya', 'Hindi ka kasama sa mga contact niya', 'Idinagdag sa mga contact mo', 'Unang mensaheng natitira'),
    'ur': ('آپ اس شخص کے رابطوں میں ہیں', 'آپ اس شخص کے رابطوں میں نہیں ہیں', 'آپ کے رابطوں میں شامل کرنے کی تاریخ', 'پہلا باقی ماندہ پیغام'),
    'vi': ('Bạn có trong danh bạ của người này', 'Bạn không có trong danh bạ của người này', 'Ngày thêm vào danh bạ của bạn', 'Tin nhắn đầu tiên còn lại'),
    'he': ('השם שלך מופיע באנשי הקשר של המשתמש הזה', 'השם שלך לא מופיע באנשי הקשר של המשתמש הזה', 'תאריך ההוספה לאנשי הקשר שלך', 'ההודעה הראשונה שנשמרה'),
}

ROWS['ca-valencia'] = (*ROWS['ca'][:2], 'Guardat als teus contactes', ROWS['ca'][3])
for language in ('es-419', 'es-x-andaluz', 'es-x-chileno'):
    ROWS[language] = ROWS['es']


def install(catalogues):
    for language, row in ROWS.items():
        labels = dict(zip(KEYS, row))
        existing = catalogues.get(language)
        if isinstance(existing, dict):
            existing.update(labels)
        else:
            catalogues[language] = labels if existing is None else ChainMap(labels, existing)
