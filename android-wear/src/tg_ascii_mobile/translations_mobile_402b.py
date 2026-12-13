"""4.0.2 native message headers and continuation of a paused voice note."""
from collections import ChainMap

KEYS = ('Continue recording', 'Read at', 'Edited at', 'Read today at', 'Edited today at')
LABELS = {
    'es': ('Seguir grabando', 'Leído a las', 'Editado a las', 'Leído hoy a las', 'Editado hoy a las'),
    'ca': ('Continua gravant', 'Llegit a les', 'Editat a les', 'Llegit avui a les', 'Editat avui a les'),
    'ru': ('Продолжить запись', 'Прочитано в', 'Изменено в', 'Прочитано сегодня в', 'Изменено сегодня в'),
    'pl': ('Kontynuuj nagrywanie', 'Odczytano o', 'Edytowano o', 'Odczytano dziś o', 'Edytowano dziś o'),
    'uk': ('Продовжити запис', 'Прочитано о', 'Змінено о', 'Прочитано сьогодні о', 'Змінено сьогодні о'),
    'zh-Hans': ('继续录音', '已读时间', '编辑时间', '今天已读', '今天编辑'),
    'ko': ('녹음 계속', '읽은 시간', '수정 시간', '오늘 읽은 시간', '오늘 수정한 시간'),
    'ja': ('録音を続ける', '既読時刻', '編集時刻', '今日の既読時刻', '今日の編集時刻'),
    'it': ('Continua a registrare', 'Letto alle', 'Modificato alle', 'Letto oggi alle', 'Modificato oggi alle'),
    'pt': ('Continuar a gravar', 'Lida às', 'Editada às', 'Lida hoje às', 'Editada hoje às'),
    'el': ('Συνέχεια εγγραφής', 'Διαβάστηκε στις', 'Τροποποιήθηκε στις', 'Διαβάστηκε σήμερα στις', 'Τροποποιήθηκε σήμερα στις'),
    'eu': ('Jarraitu grabatzen', 'Irakurketa-ordua', 'Edizio-ordua', 'Gaur irakurrita', 'Gaur editatuta'),
    'gl': ('Seguir gravando', 'Lido ás', 'Editado ás', 'Lido hoxe ás', 'Editado hoxe ás'),
    'oc-aran': ('Contunhar de gravar', 'Liejut tàs', 'Editat tàs', 'Liejut aué tàs', 'Editat aué tàs'),
    'an': ('Seguir gravando', 'Leyiu a las', 'Editau a las', 'Leyiu hue a las', 'Editau hue a las'),
    'de': ('Aufnahme fortsetzen', 'Gelesen um', 'Bearbeitet um', 'Heute gelesen um', 'Heute bearbeitet um'),
    'fr': ('Continuer à enregistrer', 'Lu à', 'Modifié à', 'Lu aujourd’hui à', 'Modifié aujourd’hui à'),
    'ar': ('متابعة التسجيل', 'تمت القراءة في', 'تم التعديل في', 'تمت القراءة اليوم في', 'تم التعديل اليوم في'),
    'nl': ('Opname hervatten', 'Gelezen om', 'Bewerkt om', 'Vandaag gelezen om', 'Vandaag bewerkt om'),
    'fi': ('Jatka tallennusta', 'Luettu klo', 'Muokattu klo', 'Luettu tänään klo', 'Muokattu tänään klo'),
    'be': ('Працягнуць запіс', 'Прачытана а', 'Зменена а', 'Прачытана сёння а', 'Зменена сёння а'),
    'ro': ('Continuă înregistrarea', 'Citit la', 'Editat la', 'Citit azi la', 'Editat azi la'),
    'sv': ('Fortsätt spela in', 'Läst kl.', 'Redigerat kl.', 'Läst idag kl.', 'Redigerat idag kl.'),
    'nb': ('Fortsett opptaket', 'Lest kl.', 'Redigert kl.', 'Lest i dag kl.', 'Redigert i dag kl.'),
    'hi': ('रिकॉर्डिंग जारी रखें', 'पढ़ने का समय', 'संपादन का समय', 'आज पढ़ने का समय', 'आज संपादन का समय'),
    'th': ('บันทึกเสียงต่อ', 'อ่านเมื่อ', 'แก้ไขเมื่อ', 'อ่านวันนี้เวลา', 'แก้ไขวันนี้เวลา'),
    'bn': ('রেকর্ডিং চালিয়ে যান', 'পড়ার সময়', 'সম্পাদনার সময়', 'আজ পড়ার সময়', 'আজ সম্পাদনার সময়'),
    'fil': ('Ipagpatuloy ang pag-record', 'Binasa nang', 'Na-edit nang', 'Binasa ngayong araw nang', 'Na-edit ngayong araw nang'),
    'ur': ('ریکارڈنگ جاری رکھیں', 'پڑھنے کا وقت', 'ترمیم کا وقت', 'آج پڑھنے کا وقت', 'آج ترمیم کا وقت'),
    'vi': ('Tiếp tục ghi âm', 'Đã đọc lúc', 'Đã sửa lúc', 'Đã đọc hôm nay lúc', 'Đã sửa hôm nay lúc'),
    'he': ('המשך הקלטה', 'נקרא בשעה', 'נערך בשעה', 'נקרא היום בשעה', 'נערך היום בשעה'),
}
LABELS['ca-valencia'] = LABELS['ca']
LABELS['es-x-chileno'] = LABELS['es-x-andaluz'] = LABELS['es']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words)), catalogues[language])
