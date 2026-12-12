"""Native chat options. The photo tools reuse the desktop image editor's catalogue."""
from collections import ChainMap

CLOSE_PICKER = 'Close picker after choosing an emoji or sticker'
LABELS = {
    'es': 'Cerrar el selector al elegir un emoji o una pegatina',
    'ca': 'Tanca el selector en triar un emoji o un adhesiu',
    'ru': 'Закрывать панель после выбора эмодзи или стикера',
    'pl': 'Zamknij panel po wybraniu emoji lub naklejki',
    'uk': 'Закривати панель після вибору емодзі чи наліпки',
    'zh-Hans': '选择表情或贴纸后关闭选择器',
    'ko': '이모지 또는 스티커 선택 후 선택창 닫기',
    'ja': '絵文字やステッカーを選んだらパネルを閉じる',
    'it': 'Chiudi il pannello dopo aver scelto un’emoji o un adesivo',
    'pt': 'Fechar o seletor após escolher um emoji ou autocolante',
    'el': 'Κλείσιμο του πίνακα μετά την επιλογή emoji ή αυτοκόλλητου',
    'eu': 'Itxi hautatzailea emoji edo eranskailu bat hautatzean',
    'gl': 'Pechar o selector ao escoller un emoji ou un adhesivo',
    'oc-aran': 'Barrar eth selector en trigar un emoji o un adesiu',
    'an': 'Zarrar o selector en trigar un emoji u una pegatina',
    'de': 'Auswahl nach dem Einfügen eines Emojis oder Stickers schließen',
    'fr': 'Fermer le sélecteur après le choix d’un emoji ou d’un autocollant',
    'ar': 'إغلاق اللوحة بعد اختيار رمز تعبيري أو ملصق',
    'nl': 'Kiezer sluiten na het kiezen van een emoji of sticker',
    'fi': 'Sulje valitsin emojin tai tarran valinnan jälkeen',
    'be': 'Закрываць панэль пасля выбару эмодзі або налепкі',
    'ro': 'Închide panoul după alegerea unui emoji sau autocolant',
    'sv': 'Stäng väljaren när du valt en emoji eller ett klistermärke',
    'nb': 'Lukk velgeren etter valg av emoji eller klistremerke',
    'hi': 'इमोजी या स्टिकर चुनने के बाद पैनल बंद करें',
    'th': 'ปิดแผงหลังเลือกอีโมจิหรือสติกเกอร์',
    'bn': 'ইমোজি বা স্টিকার বেছে নেওয়ার পর প্যানেল বন্ধ করুন',
    'fil': 'Isara ang panel pagkatapos pumili ng emoji o sticker',
    'ur': 'ایموجی یا اسٹیکر منتخب کرنے کے بعد پینل بند کریں',
    'vi': 'Đóng bảng sau khi chọn biểu tượng cảm xúc hoặc nhãn dán',
    'he': 'סגירת הלוח לאחר בחירת אמוג׳י או מדבקה',
}
LABELS['ca-valencia'] = LABELS['ca']
LABELS['es-x-chileno'] = LABELS['es-x-andaluz'] = LABELS['es']


def install(catalogues):
    for language, text in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap({CLOSE_PICKER: text}, catalogues[language])
