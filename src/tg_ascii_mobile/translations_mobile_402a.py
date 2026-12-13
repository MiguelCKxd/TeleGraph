"""4.0.2 (Claude's points): editing one's own photo again, in its message or as a new one; the bottom tabs' menus.

One row per key, in the order of ``KEYS``. A key a desktop catalogue already translates keeps that text.
"""
from collections import ChainMap

KEYS = (
    'Replace it in the message',
    'Send it as a new photo',
    'New call',
    'Hide tab',
    'Show hidden tabs',
)

_TEXT = {
    'es': """
Sustituirla en el mensaje
Enviarla como foto nueva
Nueva llamada
Ocultar pestaña
Mostrar pestañas ocultas
""",
    'ca': """
Substituir-la al missatge
Enviar-la com a foto nova
Nova trucada
Amaga la pestanya
Mostra les pestanyes amagades
""",
    'eu': """
Mezuan ordeztu
Argazki berri gisa bidali
Dei berria
Ezkutatu fitxa
Erakutsi ezkutuko fitxak
""",
    'gl': """
Substituíla na mensaxe
Enviala como foto nova
Nova chamada
Ocultar lapela
Mostrar lapelas ocultas
""",
    'oc-aran': """
Substituïr-la en messatge
Enviar-la coma fòto naua
Naua cridada
Amagar pestanha
Amuishar pestanhes amagades
""",
    'an': """
Substituir-la en o mensache
Ninviar-la como foto nueva
Nueva clamada
Amagar pestanya
Amostrar pestanyas amagadas
""",
    'pt': """
Substituí-la na mensagem
Enviá-la como foto nova
Nova chamada
Ocultar separador
Mostrar separadores ocultos
""",
    'it': """
Sostituiscila nel messaggio
Inviala come nuova foto
Nuova chiamata
Nascondi scheda
Mostra schede nascoste
""",
    'fr': """
La remplacer dans le message
L’envoyer comme nouvelle photo
Nouvel appel
Masquer l’onglet
Afficher les onglets masqués
""",
    'ro': """
Înlocuiește-o în mesaj
Trimite-o ca fotografie nouă
Apel nou
Ascunde fila
Afișează filele ascunse
""",
    'de': """
In der Nachricht ersetzen
Als neues Foto senden
Neuer Anruf
Tab ausblenden
Ausgeblendete Tabs anzeigen
""",
    'nl': """
Vervangen in het bericht
Als nieuwe foto versturen
Nieuw gesprek
Tabblad verbergen
Verborgen tabbladen tonen
""",
    'sv': """
Ersätt den i meddelandet
Skicka den som ett nytt foto
Nytt samtal
Dölj flik
Visa dolda flikar
""",
    'nb': """
Erstatt det i meldingen
Send det som et nytt bilde
Ny samtale
Skjul fane
Vis skjulte faner
""",
    'fi': """
Korvaa se viestissä
Lähetä se uutena kuvana
Uusi puhelu
Piilota välilehti
Näytä piilotetut välilehdet
""",
    'pl': """
Zastąp w wiadomości
Wyślij jako nowe zdjęcie
Nowe połączenie
Ukryj kartę
Pokaż ukryte karty
""",
    'ru': """
Заменить в сообщении
Отправить как новое фото
Новый звонок
Скрыть вкладку
Показать скрытые вкладки
""",
    'uk': """
Замінити в повідомленні
Надіслати як нове фото
Новий дзвінок
Приховати вкладку
Показати приховані вкладки
""",
    'be': """
Замяніць у паведамленні
Адправіць як новае фота
Новы званок
Схаваць укладку
Паказаць схаваныя ўкладкі
""",
    'el': """
Αντικατάσταση στο μήνυμα
Αποστολή ως νέα φωτογραφία
Νέα κλήση
Απόκρυψη καρτέλας
Εμφάνιση κρυφών καρτελών
""",
    'ar': """
استبدالها في الرسالة
إرسالها كصورة جديدة
مكالمة جديدة
إخفاء التبويب
إظهار التبويبات المخفية
""",
    'he': """
להחליף בהודעה
לשלוח כתמונה חדשה
שיחה חדשה
הסתרת לשונית
הצגת לשוניות מוסתרות
""",
    'ur': """
پیغام میں بدل دیں
نئی تصویر کے طور پر بھیجیں
نئی کال
ٹیب چھپائیں
چھپے ہوئے ٹیب دکھائیں
""",
    'hi': """
संदेश में बदलें
नई फ़ोटो के रूप में भेजें
नई कॉल
टैब छिपाएँ
छिपे हुए टैब दिखाएँ
""",
    'bn': """
বার্তায় প্রতিস্থাপন করুন
নতুন ছবি হিসেবে পাঠান
নতুন কল
ট্যাব লুকান
লুকানো ট্যাব দেখান
""",
    'th': """
แทนที่ในข้อความ
ส่งเป็นรูปภาพใหม่
โทรใหม่
ซ่อนแท็บ
แสดงแท็บที่ซ่อนไว้
""",
    'vi': """
Thay thế trong tin nhắn
Gửi dưới dạng ảnh mới
Cuộc gọi mới
Ẩn thẻ
Hiện các thẻ đã ẩn
""",
    'fil': """
Palitan sa mensahe
Ipadala bilang bagong larawan
Bagong tawag
Itago ang tab
Ipakita ang mga nakatagong tab
""",
    'zh-Hans': """
在消息中替换
作为新照片发送
新通话
隐藏标签页
显示隐藏的标签页
""",
    'ja': """
メッセージ内で差し替える
新しい写真として送信
新しい通話
タブを隠す
隠したタブを表示
""",
    'ko': """
메시지에서 바꾸기
새 사진으로 보내기
새 통화
탭 숨기기
숨긴 탭 보기
""",
}

ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = ROWS['ca']
ROWS['es-419'] = ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language


def values(language):
    return dict(zip(KEYS, ROWS[language], strict=True))


def install(catalogues):
    """Adds the texts a catalogue lacks; one it already has stays."""
    for language in ROWS:
        if language in catalogues:
            current = catalogues[language]
            missing = {key: text for key, text in values(language).items() if key not in current}
            if missing:
                catalogues[language] = ChainMap(missing, current)
