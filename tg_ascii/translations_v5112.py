"""5.1.1 (2) on desktop: «Tamaño de las fotos» in the chat list and the «Reenviado de» header that opens
where a forwarded message came from (forward_origin.py), with Telegram's notices when it cannot. No I/O at
import time.

The photo size and the notices read as in the mobile apps (translations_mobile_5112.py and
translations_mobile_511_forward.py there); the built-in catalogues get these through ``extend`` and the
on-demand JSON packs carry them too."""
KEYS = ('Photo size', 'Forwarded from {name}', 'The account was hidden by the user.', 'This channel is private.',
        'This group is private.', 'The original message is not available.')

ROWS = {
    'es': (
        'Tamaño de las fotos',
        'Reenviado de {name}',
        'La cuenta fue ocultada por el usuario.',
        'Este canal es privado.',
        'Este grupo es privado.',
        'El mensaje original no está disponible.',
    ),
    'ru': (
        'Размер фото',
        'Переслано от {name}',
        'Пользователь скрыл свой аккаунт.',
        'Это частный канал.',
        'Это частная группа.',
        'Исходное сообщение недоступно.',
    ),
    'pl': (
        'Rozmiar zdjęć',
        'Przekazano od {name}',
        'Użytkownik ukrył swoje konto.',
        'Ten kanał jest prywatny.',
        'Ta grupa jest prywatna.',
        'Oryginalna wiadomość jest niedostępna.',
    ),
    'ca': (
        'Mida de les fotos',
        'Reenviat de {name}',
        'L’usuari ha amagat el compte.',
        'Aquest canal és privat.',
        'Aquest grup és privat.',
        'El missatge original no està disponible.',
    ),
    'ca-valencia': (
        'Mida de les fotos',
        'Reenviat de {name}',
        'L’usuari ha amagat el compte.',
        'Aquest canal és privat.',
        'Aquest grup és privat.',
        'El missatge original no està disponible.',
    ),
    'uk': (
        'Розмір фото',
        'Переслано від {name}',
        'Користувач приховав свій акаунт.',
        'Це приватний канал.',
        'Це приватна група.',
        'Оригінальне повідомлення недоступне.',
    ),
    'zh-Hans': (
        '照片大小',
        '转发自 {name}',
        '该用户已隐藏其账号。',
        '此频道为私有频道。',
        '此群组为私有群组。',
        '原始消息不可用。',
    ),
    'ko': (
        '사진 크기',
        '{name}에서 전달됨',
        '사용자가 계정을 숨겼습니다.',
        '비공개 채널입니다.',
        '비공개 그룹입니다.',
        '원본 메시지를 사용할 수 없습니다.',
    ),
    'ja': (
        '写真のサイズ',
        '{name} から転送',
        'このユーザーはアカウントを非表示にしています。',
        'このチャンネルは非公開です。',
        'このグループは非公開です。',
        '元のメッセージは利用できません。',
    ),
    'it': (
        'Dimensione delle foto',
        'Inoltrato da {name}',
        'L’account è stato nascosto dall’utente.',
        'Questo canale è privato.',
        'Questo gruppo è privato.',
        'Il messaggio originale non è disponibile.',
    ),
    'pt': (
        'Tamanho das fotos',
        'Reencaminhado de {name}',
        'A conta foi ocultada pelo utilizador.',
        'Este canal é privado.',
        'Este grupo é privado.',
        'A mensagem original não está disponível.',
    ),
    'el': (
        'Μέγεθος φωτογραφιών',
        'Προωθήθηκε από {name}',
        'Ο χρήστης έχει αποκρύψει τον λογαριασμό του.',
        'Αυτό το κανάλι είναι ιδιωτικό.',
        'Αυτή η ομάδα είναι ιδιωτική.',
        'Το αρχικό μήνυμα δεν είναι διαθέσιμο.',
    ),
    'eu': (
        'Argazkien tamaina',
        'Birbidalia: {name}',
        'Erabiltzaileak kontua ezkutatu du.',
        'Kanal hau pribatua da.',
        'Talde hau pribatua da.',
        'Jatorrizko mezua ez dago erabilgarri.',
    ),
    'gl': (
        'Tamaño das fotos',
        'Reenviado de {name}',
        'O usuario ocultou a conta.',
        'Esta canle é privada.',
        'Este grupo é privado.',
        'A mensaxe orixinal non está dispoñible.',
    ),
    'oc-aran': (
        'Talha des fotos',
        'Reenviat de {name}',
        'Er usuari a amagat eth compde.',
        'Aguest canau ei privat.',
        'Aguest grop ei privat.',
        'Eth messatge originau non ei disponible.',
    ),
    'an': (
        "Grandaria d'as fotos",
        'Reninviau de {name}',
        'L’usuario ha amagau a cuenta.',
        'Iste canal ye privau.',
        'Iste grupo ye privau.',
        'O mensache orichinal no ye disponible.',
    ),
    'ar': (
        'حجم الصور',
        'تمت إعادة توجيهه من {name}',
        'أخفى المستخدم حسابه.',
        'هذه القناة خاصة.',
        'هذه المجموعة خاصة.',
        'الرسالة الأصلية غير متاحة.',
    ),
    'fr': (
        'Taille des photos',
        'Transféré de {name}',
        'Le compte a été masqué par l’utilisateur.',
        'Cette chaîne est privée.',
        'Ce groupe est privé.',
        'Le message d’origine n’est pas disponible.',
    ),
    'nl': (
        'Fotogrootte',
        'Doorgestuurd van {name}',
        'De gebruiker heeft het account verborgen.',
        'Dit kanaal is privé.',
        'Deze groep is privé.',
        'Het oorspronkelijke bericht is niet beschikbaar.',
    ),
    'fi': (
        'Kuvien koko',
        'Välitetty: {name}',
        'Käyttäjä on piilottanut tilinsä.',
        'Tämä kanava on yksityinen.',
        'Tämä ryhmä on yksityinen.',
        'Alkuperäinen viesti ei ole saatavilla.',
    ),
    'be': (
        'Памер фота',
        'Пераслана ад {name}',
        'Карыстальнік схаваў свой акаўнт.',
        'Гэта прыватны канал.',
        'Гэта прыватная група.',
        'Зыходнае паведамленне недаступнае.',
    ),
    'ro': (
        'Dimensiunea fotografiilor',
        'Redirecționat de la {name}',
        'Utilizatorul și-a ascuns contul.',
        'Acest canal este privat.',
        'Acest grup este privat.',
        'Mesajul original nu este disponibil.',
    ),
    'sv': (
        'Bildstorlek',
        'Vidarebefordrat från {name}',
        'Användaren har dolt sitt konto.',
        'Den här kanalen är privat.',
        'Den här gruppen är privat.',
        'Det ursprungliga meddelandet är inte tillgängligt.',
    ),
    'nb': (
        'Bildestørrelse',
        'Videresendt fra {name}',
        'Brukeren har skjult kontoen sin.',
        'Denne kanalen er privat.',
        'Denne gruppen er privat.',
        'Den opprinnelige meldingen er ikke tilgjengelig.',
    ),
    'hi': (
        'फ़ोटो का आकार',
        '{name} से फ़ॉरवर्ड किया गया',
        'उपयोगकर्ता ने अपना खाता छिपा रखा है।',
        'यह चैनल निजी है।',
        'यह समूह निजी है।',
        'मूल संदेश उपलब्ध नहीं है।',
    ),
    'th': (
        'ขนาดรูปภาพ',
        'ส่งต่อจาก {name}',
        'ผู้ใช้ซ่อนบัญชีของตนไว้',
        'ช่องนี้เป็นแบบส่วนตัว',
        'กลุ่มนี้เป็นแบบส่วนตัว',
        'ข้อความต้นฉบับไม่พร้อมใช้งาน',
    ),
    'bn': (
        'ছবির আকার',
        '{name} থেকে ফরোয়ার্ড করা',
        'ব্যবহারকারী তাঁর অ্যাকাউন্ট লুকিয়ে রেখেছেন।',
        'এই চ্যানেলটি ব্যক্তিগত।',
        'এই গ্রুপটি ব্যক্তিগত।',
        'মূল বার্তাটি উপলব্ধ নেই।',
    ),
    'fil': (
        'Laki ng mga larawan',
        'Ipinasa mula sa {name}',
        'Itinago ng user ang kanyang account.',
        'Pribado ang channel na ito.',
        'Pribado ang grupong ito.',
        'Hindi available ang orihinal na mensahe.',
    ),
    'ur': (
        'تصاویر کا سائز',
        '{name} سے فارورڈ کیا گیا',
        'صارف نے اپنا اکاؤنٹ چھپا لیا ہے۔',
        'یہ چینل نجی ہے۔',
        'یہ گروپ نجی ہے۔',
        'اصل پیغام دستیاب نہیں ہے۔',
    ),
    'vi': (
        'Kích thước ảnh',
        'Chuyển tiếp từ {name}',
        'Người dùng đã ẩn tài khoản của mình.',
        'Kênh này là riêng tư.',
        'Nhóm này là riêng tư.',
        'Tin nhắn gốc không khả dụng.',
    ),
    'he': (
        'גודל התמונות',
        'הועבר מ־{name}',
        'המשתמש הסתיר את החשבון שלו.',
        'הערוץ הזה פרטי.',
        'הקבוצה הזו פרטית.',
        'ההודעה המקורית אינה זמינה.',
    ),
    'de': (
        'Fotogröße',
        'Weitergeleitet von {name}',
        'Das Konto wurde vom Nutzer verborgen.',
        'Dieser Kanal ist privat.',
        'Diese Gruppe ist privat.',
        'Die Originalnachricht ist nicht verfügbar.',
    ),
    'es-x-chileno': (
        'Tamaño de las fotos',
        'Reenviado de {name}',
        'La cuenta fue ocultada por el usuario.',
        'Este canal es privado.',
        'Este grupo es privado.',
        'El mensaje original no está disponible.',
    ),
    'es-x-andaluz': (
        'Tamaño de las fotos',
        'Reenviado de {name}',
        'La cuenta fue ocultada por el usuario.',
        'Este canal es privado.',
        'Este grupo es privado.',
        'El mensaje original no está disponible.',
    ),
}


def values(language):
    row = ROWS.get(language)
    return dict(zip(KEYS, row, strict=True)) if row else {}


def extend(catalogues):
    """Desktop: add the entries to the built-in catalogues (plain dicts); a real translation wins."""
    for language, catalogue in catalogues.items():
        if isinstance(catalogue, dict) and language in ROWS:
            for key, value in values(language).items():
                if catalogue.get(key, key) == key:
                    catalogue[key] = value
