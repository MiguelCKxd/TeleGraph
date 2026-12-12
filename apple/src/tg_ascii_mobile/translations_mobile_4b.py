"""Native accessibility actions and corrections to the shared mobile catalogue."""
from collections import ChainMap


CORNER = {
    'en': 'Move to next corner', 'es': 'Mover a la siguiente esquina',
    'ca': 'Mou a la cantonada següent', 'ru': 'Переместить в следующий угол',
    'pl': 'Przenieś do następnego rogu', 'uk': 'Перемістити до наступного кута',
    'zh-Hans': '移到下一个角落', 'ko': '다음 모서리로 이동', 'ja': '次の隅に移動',
    'it': 'Sposta nell’angolo successivo', 'pt': 'Mover para o canto seguinte',
    'el': 'Μετακίνηση στην επόμενη γωνία', 'eu': 'Eraman hurrengo izkinara',
    'gl': 'Mover á seguinte esquina', 'oc-aran': 'Mòir ath canton següent',
    'an': 'Mover ta la siguient cantonada', 'ar': 'نقل إلى الزاوية التالية',
    'fr': 'Déplacer vers le coin suivant', 'nl': 'Naar de volgende hoek verplaatsen',
    'fi': 'Siirrä seuraavaan kulmaan', 'be': 'Перамясціць у наступны вугал',
    'ro': 'Mută în colțul următor', 'sv': 'Flytta till nästa hörn', 'nb': 'Flytt til neste hjørne',
    'hi': 'अगले कोने में ले जाएँ', 'th': 'ย้ายไปยังมุมถัดไป', 'bn': 'পরের কোণে সরান',
    'fil': 'Ilipat sa susunod na sulok', 'ur': 'اگلے کونے میں منتقل کریں',
    'vi': 'Di chuyển đến góc tiếp theo', 'he': 'העברה לפינה הבאה',
}
CORNER['ca-valencia'] = 'Mou al cantó següent'
for dialect in ('es-419', 'es-x-chileno', 'es-x-andaluz'):
    CORNER[dialect] = CORNER['es']

PACKS = {
    'zh-Hans': ('Telegram 已将较早的表情包归档，为这个表情包腾出空间。', '此表情包不可用。'),
    'ko': ('Telegram에서 이 팩을 추가할 공간을 확보하기 위해 이전 팩을 보관했습니다.', '팩을 사용할 수 없습니다.'),
    'ja': ('このパックのために、Telegram が古いパックをアーカイブしました。', 'このパックは利用できません。'),
    'el': ('Το Telegram αρχειοθέτησε παλιότερα πακέτα για να κάνει χώρο για αυτό το πακέτο.', 'Το πακέτο δεν είναι διαθέσιμο.'),
    'eu': ('Telegramek pakete zaharragoak artxibatu ditu pakete honi lekua egiteko.', 'Paketea ez dago erabilgarri.'),
    'gl': ('Telegram arquivou paquetes anteriores para facerlle sitio a este.', 'O paquete non está dispoñible.'),
    'oc-aran': ('Telegram a archivat paquets mès antics entà hèr lòc ad aguest paquet.', 'Paquet non disponible.'),
    'an': ('Telegram ha archivau paquetz antigos ta fer puesto a este paquet.', 'Paquet no disponible.'),
}

FIXES = {
    'pt': {'Designs': 'Estilos', 'Picture in Picture': 'Imagem em imagem'},
    'it': {'Picture in Picture': 'Immagine nell’immagine'},
    'fr': {'Designs': 'Apparences', '1 story': '1 publication éphémère',
           '{count} stories': '{count} publications éphémères', 'Story': 'Publication éphémère',
           'Stories': 'Publications éphémères'},
    'nl': {'Native Liquid Glass': 'Systeemeigen Liquid Glass', 'Volume (%)': 'Geluidsvolume (%)'},
    'sv': {'Volume (%)': 'Volym (%)'},
    'ro': {'Bold': 'Aldin', 'SD · Standard': 'SD · Calitate standard'},
    'oc-aran': {'5 minutes': '5 menutes'},
    'an': {'Participants': 'Participantes'},
    'fil': {
        'Picture in Picture': 'Larawan sa loob ng larawan', 'Offline': 'Walang koneksyon',
        'Online': 'May koneksyon', 'Telegram code': 'Kodigo ng Telegram', 'Archive': 'I-archive',
        'Bubbles': 'Mga bula ng mensahe', 'Error': 'May pagkakamali', 'File': 'Talaksan',
        'Profile': 'Personal na profile', 'Username': 'Pangalan ng gumagamit',
        'Bio': 'Tungkol sa akin', 'Draft': 'Burador', 'Monochrome': 'Iisang kulay',
        'App lock': 'Kandado ng app', 'Poll': 'Botohan', 'Gallery': 'Galeriya',
        'Camera': 'Kamera', 'Default': 'Paunang takda', 'Typeface': 'Estilo ng titik',
        'View': 'Tingnan', 'Channel': 'Tsanel', 'Monospace': 'Pantay na lapad ng titik',
        'Format': 'Pormat', 'Apple environment: development.': 'Kapaligiran ng Apple para sa pagbuo.',
        'Apple environment: distribution.': 'Kapaligiran ng Apple para sa pamamahagi.',
        'Code: {code}.': 'Kodigo: {code}.', 'Audio file': 'Talaksang audio',
        'Contact card': 'Kard ng kontak', 'Self-destruct timer (TTL)': 'Oras bago kusang mabura (TTL)',
        'End-to-end encrypted': 'Naka-encrypt mula sa nagpadala hanggang sa tatanggap',
        'Italic': 'Pahilig', 'Checklist': 'Listahan ng gagawin', 'Voice message': 'Mensaheng boses',
        'Background': 'Likuran', 'Address': 'Adres', 'Time zone': 'Sona ng oras',
        'Unlink discussion group': 'Alisin ang pagkakaugnay ng pangkat ng talakayan',
        'Custom': 'Pasadya', 'Strikethrough': 'May guhit sa gitna', 'Caption': 'Paliwanag',
        'Audience': 'Mga manonood', 'Blur': 'Palabuin', 'Video call': 'Tawag na may video',
        'Proofread': 'Suriin ang pagkakasulat', 'Account': 'Akawnt',
    },
}


def install(i18n, catalogues):
    # These Spanish source keys previously resolved to Spanish even in English.
    aliases = {'Diseño del perfil': 'Profile design', 'Editar mi perfil': 'Edit my profile'}
    i18n.TRANSLATIONS.update(aliases)
    for language, corner in CORNER.items():
        if language == 'en':
            continue
        base = catalogues[language]
        values = {english: base[spanish] for spanish, english in aliases.items() if spanish in base and english not in base}
        values[CORNER['en']] = corner
        values.update(FIXES.get(language, {}))
        if language in PACKS:
            values['Telegram archived older packs to make room for this pack.'], values['Pack unavailable.'] = PACKS[language]
        catalogues[language] = ChainMap(values, base)
