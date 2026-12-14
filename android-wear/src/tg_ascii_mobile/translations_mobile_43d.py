"""Telegram's AI writing styles. The existing catalogues already provide Example and Original."""
from collections import ChainMap


KEYS = (
    'Writing tones', 'New tone', 'Edit tone', 'Delete tone', 'Remove tone', 'Save tone', 'Tone link', 'Try once',
    'Instructions', 'Show my name', 'Another example', 'Result', 'Tone name', 'Delete this tone?',
    'Enter a tone link', 'Choose an emoji', 'No tone', 'Writing style',
)

LABELS = {
    'es': (
        'Tonos de escritura', 'Nuevo tono', 'Editar tono', 'Eliminar tono', 'Quitar tono', 'Guardar tono',
        'Enlace del tono', 'Usar una vez', 'Instrucciones', 'Mostrar mi nombre', 'Otro ejemplo', 'Resultado',
        'Nombre del tono', '¿Eliminar este tono?', 'Introduce un enlace de tono', 'Elige un emoji', 'Sin tono',
        'Estilo de escritura',
    ),
    'ru': (
        'Стили письма', 'Новый стиль', 'Изменить стиль', 'Удалить стиль', 'Убрать из списка', 'Сохранить стиль',
        'Ссылка на стиль', 'Попробовать один раз', 'Инструкции', 'Показывать моё имя', 'Другой пример', 'Результат',
        'Название стиля', 'Удалить этот стиль?', 'Введите ссылку на стиль', 'Выберите эмодзи', 'Без стиля',
        'Стиль письма',
    ),
    'pl': (
        'Style pisania', 'Nowy styl', 'Edytuj styl', 'Usuń styl', 'Usuń z listy', 'Zapisz styl', 'Link do stylu',
        'Wypróbuj raz', 'Instrukcje', 'Pokaż moje imię', 'Inny przykład', 'Wynik', 'Nazwa stylu',
        'Usunąć ten styl?', 'Wpisz link do stylu', 'Wybierz emoji', 'Bez stylu', 'Styl pisania',
    ),
    'ca': (
        'Tons d’escriptura', 'Nou to', 'Edita el to', 'Elimina el to', 'Treu el to', 'Desa el to', 'Enllaç del to',
        'Utilitza un cop', 'Instruccions', 'Mostra el meu nom', 'Un altre exemple', 'Resultat', 'Nom del to',
        'Vols eliminar aquest to?', 'Introdueix l’enllaç d’un to', 'Tria un emoji', 'Sense to',
        'Estil d’escriptura',
    ),
    'uk': (
        'Стилі письма', 'Новий стиль', 'Редагувати стиль', 'Видалити стиль', 'Прибрати стиль', 'Зберегти стиль',
        'Посилання на стиль', 'Спробувати раз', 'Інструкції', 'Показувати моє ім’я', 'Інший приклад', 'Результат',
        'Назва стилю', 'Видалити цей стиль?', 'Введіть посилання на стиль', 'Виберіть емодзі', 'Без стилю',
        'Стиль письма',
    ),
    'zh-Hans': (
        '写作语气', '新建语气', '编辑语气', '删除语气', '移除语气', '保存语气', '语气链接', '试用一次', '指令', '显示我的名字', '换个示例', '结果', '语气名称',
        '要删除此语气吗？', '输入语气链接', '选择表情符号', '不指定语气', '写作风格',
    ),
    'ko': (
        '문체 목록', '새 문체', '문체 편집', '문체 삭제', '목록에서 제거', '문체 저장', '문체 링크', '한 번만 사용', '지시 사항', '내 이름 표시', '다른 예시',
        '결과', '문체 이름', '이 문체를 삭제할까요?', '문체 링크를 입력하세요', '이모지를 선택하세요', '문체 지정 안 함', '문체',
    ),
    'ja': (
        '文体一覧', '新しい文体', '文体を編集', '文体を削除', '一覧から外す', '文体を保存', '文体のリンク', '一度だけ試す', '指示', '自分の名前を表示', '別の例文', '結果',
        '文体の名前', 'この文体を削除しますか？', '文体のリンクを入力', '絵文字を選択', '文体を指定しない', '文体',
    ),
    'it': (
        'Toni di scrittura', 'Nuovo tono', 'Modifica tono', 'Elimina tono', 'Rimuovi tono', 'Salva tono',
        'Link del tono', 'Usa una volta', 'Istruzioni', 'Mostra il mio nome', 'Altro esempio', 'Risultato',
        'Nome del tono', 'Eliminare questo tono?', 'Inserisci il link di un tono', 'Scegli un’emoji', 'Nessun tono',
        'Stile di scrittura',
    ),
    'pt': (
        'Tons de escrita', 'Novo tom', 'Editar tom', 'Excluir tom', 'Remover tom', 'Salvar tom', 'Link do tom',
        'Usar uma vez', 'Instruções', 'Mostrar meu nome', 'Outro exemplo', 'Resultado', 'Nome do tom',
        'Excluir este tom?', 'Insira o link de um tom', 'Escolha um emoji', 'Sem tom', 'Estilo de escrita',
    ),
    'el': (
        'Τόνοι γραφής', 'Νέος τόνος', 'Επεξεργασία τόνου', 'Διαγραφή τόνου', 'Αφαίρεση τόνου', 'Αποθήκευση τόνου',
        'Σύνδεσμος τόνου', 'Χρήση μία φορά', 'Οδηγίες', 'Εμφάνιση ονόματός μου', 'Άλλο παράδειγμα', 'Αποτέλεσμα',
        'Όνομα τόνου', 'Διαγραφή αυτού του τόνου;', 'Εισαγάγετε έναν σύνδεσμο τόνου', 'Επιλέξτε emoji',
        'Χωρίς τόνο', 'Ύφος γραφής',
    ),
    'eu': (
        'Idazteko tonuak', 'Tonu berria', 'Editatu tonua', 'Ezabatu tonua', 'Kendu tonua', 'Gorde tonua',
        'Tonuaren esteka', 'Erabili behin', 'Argibideak', 'Erakutsi nire izena', 'Beste adibide bat', 'Emaitza',
        'Tonuaren izena', 'Tonu hau ezabatu?', 'Sartu tonu baten esteka', 'Aukeratu emoji bat', 'Tonurik gabe',
        'Idazteko estiloa',
    ),
    'gl': (
        'Tons de escritura', 'Novo ton', 'Editar ton', 'Eliminar ton', 'Quitar ton', 'Gardar ton', 'Ligazón do ton',
        'Usar unha vez', 'Instrucións', 'Amosar o meu nome', 'Outro exemplo', 'Resultado', 'Nome do ton',
        'Eliminar este ton?', 'Introduce unha ligazón de ton', 'Escolle un emoji', 'Sen ton', 'Estilo de escritura',
    ),
    'oc-aran': (
        'Tons d’escritura', 'Nau ton', 'Editar eth ton', 'Suprimir eth ton', 'Trèir eth ton', 'Desar eth ton',
        'Ligam deth ton', 'Utilizar un còp', 'Instruccions', 'Mostrar eth mèn nòm', 'Un aute exemple', 'Resultat',
        'Nòm deth ton', 'Suprimir aguest ton?', 'Introdusís eth ligam d’un ton', 'Triga un emoji', 'Sense ton',
        'Estil d’escritura',
    ),
    'an': (
        'Tons d’escritura', 'Nuevo ton', 'Editar o ton', 'Eliminar o ton', 'Sacar o ton', 'Alzar o ton',
        'Vinclo d’o ton', 'Usar una vegada', 'Instruccions', 'Amostrar o mío nombre', 'Atro exemplo', 'Resultau',
        'Nombre d’o ton', 'Eliminar iste ton?', 'Introduz un vinclo de ton', 'Tría un emoji', 'Sin ton',
        'Estilo d’escritura',
    ),
    'ar': (
        'نبرات الكتابة', 'نبرة جديدة', 'تعديل النبرة', 'حذف النبرة', 'إزالة النبرة', 'حفظ النبرة', 'رابط النبرة',
        'تجربة لمرة واحدة', 'التعليمات', 'إظهار اسمي', 'مثال آخر', 'النتيجة', 'اسم النبرة',
        'هل تريد حذف هذه النبرة؟', 'أدخل رابط النبرة', 'اختر رمزًا تعبيريًا', 'بلا نبرة', 'أسلوب الكتابة',
    ),
    'fr': (
        'Tons de rédaction', 'Nouveau ton', 'Modifier le ton', 'Supprimer le ton', 'Retirer le ton',
        'Enregistrer le ton', 'Lien du ton', 'Essayer une fois', 'Consignes', 'Afficher mon nom', 'Autre exemple',
        'Résultat', 'Nom du ton', 'Supprimer ce ton\xa0?', 'Saisissez un lien de ton', 'Choisir un emoji',
        'Aucun ton', 'Style d’écriture',
    ),
    'nl': (
        'Schrijftonen', 'Nieuwe toon', 'Toon bewerken', 'Toon wissen', 'Toon uit lijst halen', 'Toon opslaan',
        'Link naar toon', 'Eenmalig proberen', 'Instructies', 'Mijn naam tonen', 'Ander voorbeeld', 'Resultaat',
        'Naam van de toon', 'Deze toon wissen?', 'Voer een link naar een toon in', 'Kies een emoji', 'Geen toon',
        'Schrijfstijl',
    ),
    'fi': (
        'Tekstin sävyt', 'Uusi sävy', 'Muokkaa sävyä', 'Poista sävy', 'Poista listalta', 'Tallenna sävy',
        'Sävyn linkki', 'Kokeile kerran', 'Ohjeet', 'Näytä nimeni', 'Toinen esimerkki', 'Tulos', 'Sävyn nimi',
        'Poistetaanko tämä sävy?', 'Anna sävyn linkki', 'Valitse emoji', 'Ei sävyä', 'Kirjoitustyyli',
    ),
    'be': (
        'Тоны тэксту', 'Новы тон', 'Змяніць тон', 'Выдаліць тон', 'Прыбраць тон', 'Захаваць тон', 'Спасылка на тон',
        'Паспрабаваць раз', 'Інструкцыі', 'Паказваць маё імя', 'Іншы прыклад', 'Вынік', 'Назва тону',
        'Выдаліць гэты тон?', 'Увядзіце спасылку на тон', 'Выберыце эмодзі', 'Без тону', 'Стыль пісьма',
    ),
    'ro': (
        'Tonuri de scriere', 'Ton nou', 'Editează tonul', 'Șterge tonul', 'Scoate tonul din listă',
        'Salvează tonul', 'Linkul tonului', 'Încearcă o dată', 'Instrucțiuni', 'Arată-mi numele', 'Alt exemplu',
        'Rezultat', 'Numele tonului', 'Ștergi acest ton?', 'Introdu un link către un ton', 'Alege un emoji',
        'Fără ton', 'Stil de scriere',
    ),
    'sv': (
        'Tonaliteter', 'Ny tonalitet', 'Redigera tonalitet', 'Radera tonalitet', 'Ta bort från listan',
        'Spara tonalitet', 'Länk till tonalitet', 'Prova en gång', 'Instruktioner', 'Visa mitt namn',
        'Ett annat exempel', 'Resultat', 'Tonalitetens namn', 'Radera den här tonaliteten?',
        'Ange en länk till en tonalitet', 'Välj en emoji', 'Ingen tonalitet', 'Skrivstil',
    ),
    'nb': (
        'Toner i teksten', 'Ny tone', 'Rediger tone', 'Slett tone', 'Fjern tone', 'Lagre tone', 'Lenke til tone',
        'Prøv én gang', 'Instruksjoner', 'Vis navnet mitt', 'Et annet eksempel', 'Resultat', 'Navn på tonen',
        'Slette denne tonen?', 'Skriv inn en lenke til en tone', 'Velg en emoji', 'Ingen tone', 'Skrivestil',
    ),
    'hi': (
        'लेखन के लहजे', 'नया लहजा', 'लहजा बदलें', 'लहजा मिटाएँ', 'लहजा हटाएँ', 'लहजा सहेजें', 'लहजे का लिंक',
        'एक बार आज़माएँ', 'निर्देश', 'मेरा नाम दिखाएँ', 'दूसरा उदाहरण', 'नतीजा', 'लहजे का नाम', 'यह लहजा मिटाएँ?',
        'लहजे का लिंक डालें', 'इमोजी चुनें', 'कोई लहजा नहीं', 'लेखन शैली',
    ),
    'th': (
        'โทนการเขียน', 'โทนใหม่', 'แก้ไขโทน', 'ลบโทน', 'นำโทนออก', 'บันทึกโทน', 'ลิงก์โทน', 'ลองใช้ครั้งเดียว',
        'คำสั่ง', 'แสดงชื่อของฉัน', 'ตัวอย่างอื่น', 'ผลลัพธ์', 'ชื่อโทน', 'ลบโทนนี้ไหม', 'ป้อนลิงก์โทน',
        'เลือกอีโมจิ', 'ไม่ใช้โทน', 'สไตล์การเขียน',
    ),
    'bn': (
        'লেখার ভঙ্গি', 'নতুন ভঙ্গি', 'ভঙ্গি সম্পাদনা করুন', 'ভঙ্গি মুছুন', 'ভঙ্গি সরান', 'ভঙ্গি সেভ করুন',
        'ভঙ্গির লিঙ্ক', 'একবার চেষ্টা করুন', 'নির্দেশনা', 'আমার নাম দেখান', 'আরেকটি উদাহরণ', 'ফলাফল', 'ভঙ্গির নাম',
        'এই ভঙ্গি মুছবেন?', 'ভঙ্গির লিঙ্ক লিখুন', 'একটি ইমোজি বেছে নিন', 'কোনো ভঙ্গি নয়', 'লেখার ধরন',
    ),
    'fil': (
        'Mga tono ng pagsulat', 'Bagong tono', 'I-edit ang tono', 'Burahin ang tono', 'Alisin ang tono',
        'I-save ang tono', 'Link ng tono', 'Subukan nang minsan', 'Mga tagubilin', 'Ipakita ang pangalan ko',
        'Ibang halimbawa', 'Resulta', 'Pangalan ng tono', 'Burahin ang tonong ito?', 'Maglagay ng link ng tono',
        'Pumili ng emoji', 'Walang tono', 'Estilo ng pagsulat',
    ),
    'ur': (
        'تحریر کے لہجے', 'نیا لہجہ', 'لہجہ بدلیں', 'لہجہ مٹائیں', 'لہجہ ہٹائیں', 'لہجہ محفوظ کریں', 'لہجے کا لنک',
        'ایک بار آزمائیں', 'ہدایات', 'میرا نام دکھائیں', 'ایک اور مثال', 'نتیجہ', 'لہجے کا نام', 'یہ لہجہ مٹائیں؟',
        'لہجے کا لنک درج کریں', 'ایموجی منتخب کریں', 'کوئی لہجہ نہیں', 'تحریر کا انداز',
    ),
    'vi': (
        'Giọng điệu', 'Giọng điệu mới', 'Sửa giọng điệu', 'Xóa giọng điệu', 'Gỡ giọng điệu', 'Lưu giọng điệu',
        'Liên kết giọng điệu', 'Thử một lần', 'Hướng dẫn', 'Hiện tên tôi', 'Ví dụ khác', 'Kết quả',
        'Tên giọng điệu', 'Xóa giọng điệu này?', 'Nhập liên kết giọng điệu', 'Chọn biểu tượng cảm xúc',
        'Không dùng giọng điệu', 'Văn phong',
    ),
    'he': (
        'סגנונות ניסוח', 'סגנון חדש', 'עריכת הסגנון', 'מחיקת הסגנון', 'הסרת הסגנון', 'שמירת הסגנון', 'קישור לסגנון',
        'ניסיון חד־פעמי', 'הנחיות', 'הצגת השם שלי', 'דוגמה נוספת', 'התוצאה', 'שם הסגנון', 'למחוק את הסגנון הזה?',
        'יש להזין קישור לסגנון', 'בחירת אימוג׳י', 'ללא סגנון', 'סגנון כתיבה',
    ),
    'af': (
        'Skryftone', 'Nuwe toon', 'Wysig toon', 'Skrap toon', 'Verwyder toon', 'Stoor toon', 'Skakel na toon',
        'Probeer een keer', 'Instruksies', 'Wys my naam', 'Nog ’n voorbeeld', 'Resultaat', 'Naam van toon',
        'Skrap hierdie toon?', 'Voer ’n skakel na ’n toon in', 'Kies ’n emoji', 'Geen toon', 'Skryfstyl',
    ),
    'az': (
        'Yazı tonları', 'Yeni ton', 'Tonu redaktə et', 'Tonu sil', 'Tonu siyahıdan çıxar', 'Tonu saxla',
        'Tonun keçidi', 'Bir dəfə sına', 'Təlimatlar', 'Adımı göstər', 'Başqa nümunə', 'Nəticə', 'Tonun adı',
        'Bu ton silinsin?', 'Tonun keçidini daxil edin', 'Emoji seçin', 'Ton yoxdur', 'Yazı üslubu',
    ),
    'bg': (
        'Тонове на текста', 'Нов тон', 'Редактиране на тона', 'Изтриване на тона', 'Премахване на тона',
        'Запазване на тона', 'Връзка към тона', 'Изпробвай веднъж', 'Указания', 'Показвай името ми', 'Друг пример',
        'Резултат', 'Име на тона', 'Да се изтрие ли този тон?', 'Въведете връзка към тон', 'Изберете емоджи',
        'Без тон', 'Стил на писане',
    ),
    'bs': (
        'Tonovi pisanja', 'Novi ton', 'Uredi ton', 'Izbriši ton', 'Ukloni ton', 'Sačuvaj ton', 'Link do tona',
        'Isprobaj jednom', 'Upute', 'Prikaži moje ime', 'Drugi primjer', 'Rezultat', 'Naziv tona',
        'Izbrisati ovaj ton?', 'Unesite link do tona', 'Odaberite emoji', 'Bez tona', 'Stil pisanja',
    ),
    'cbk': (
        'Maga tono de escritura', 'Nuevo tono', 'Edita el tono', 'Borra el tono', 'Quita el tono', 'Guarda el tono',
        'Enlace del tono', 'Proba un vez', 'Maga instruccion', 'Mostra mi nombre', 'Otro ejemplo', 'Resultao',
        'Nombre del tono', 'Borra este tono?', 'Pone el enlace del tono', 'Escoge un emoji', 'Sin tono',
        'Estilo de escritura',
    ),
    'cs': (
        'Tóny textu', 'Nový tón', 'Upravit tón', 'Smazat tón', 'Odebrat tón', 'Uložit tón', 'Odkaz na tón',
        'Zkusit jednou', 'Pokyny', 'Zobrazit mé jméno', 'Další příklad', 'Výsledek', 'Název tónu',
        'Smazat tento tón?', 'Zadejte odkaz na tón', 'Vyberte emoji', 'Bez tónu', 'Styl psaní',
    ),
    'cy': (
        'Tonau ysgrifennu', 'Tôn newydd', 'Golygu’r dôn', 'Dileu’r dôn', 'Tynnu’r dôn', 'Cadw’r dôn',
        'Dolen i’r dôn', 'Rhoi cynnig arni unwaith', 'Cyfarwyddiadau', 'Dangos fy enw', 'Enghraifft arall',
        'Canlyniad', 'Enw’r dôn', 'Dileu’r dôn hon?', 'Rhowch ddolen i dôn', 'Dewiswch emoji', 'Dim tôn',
        'Arddull ysgrifennu',
    ),
    'da': (
        'Skrivetoner', 'Ny tone', 'Rediger tone', 'Slet tone', 'Fjern tone', 'Gem tone', 'Link til tone',
        'Prøv én gang', 'Instruktioner', 'Vis mit navn', 'Et andet eksempel', 'Resultat', 'Tonens navn',
        'Slet denne tone?', 'Indtast et link til en tone', 'Vælg en emoji', 'Ingen tone', 'Skrivestil',
    ),
    'eo': (
        'Skribaj tonoj', 'Nova tono', 'Redakti tonon', 'Forigi tonon', 'Demeti el la listo', 'Konservi tonon',
        'Ligilo al tono', 'Provi unufoje', 'Instrukcioj', 'Montri mian nomon', 'Alia ekzemplo', 'Rezulto',
        'Nomo de la tono', 'Ĉu forigi ĉi tiun tonon?', 'Enigu ligilon al tono', 'Elektu emoĝion', 'Sen tono',
        'Skribstilo',
    ),
    'et': (
        'Kirjutamise toonid', 'Uus toon', 'Muuda tooni', 'Kustuta toon', 'Eemalda toon', 'Salvesta toon',
        'Tooni link', 'Proovi üks kord', 'Juhised', 'Näita minu nime', 'Veel üks näide', 'Tulemus', 'Tooni nimi',
        'Kas kustutada see toon?', 'Sisesta tooni link', 'Vali emotikon', 'Toonita', 'Kirjutamisstiil',
    ),
    'fa': (
        'لحن\u200cهای نوشتار', 'لحن جدید', 'ویرایش لحن', 'حذف لحن', 'برداشتن لحن', 'ذخیرهٔ لحن', 'پیوند لحن',
        'یک بار امتحان کن', 'دستورالعمل', 'نمایش نام من', 'نمونهٔ دیگر', 'نتیجه', 'نام لحن', 'این لحن حذف شود؟',
        'پیوند لحن را وارد کنید', 'یک ایموجی انتخاب کنید', 'بدون لحن', 'سبک نوشتار',
    ),
    'ga': (
        'Toin scríbhneoireachta', 'Ton nua', 'Cuir ton in eagar', 'Scrios ton', 'Bain ton', 'Sábháil ton',
        'Nasc toin', 'Bain triail as uair amháin', 'Treoracha', 'Taispeáin m’ainm', 'Sampla eile', 'Toradh',
        'Ainm an toin', 'An bhfuil fonn ort an ton seo a scriosadh?', 'Cuir isteach nasc toin', 'Roghnaigh emoji',
        'Gan ton', 'Stíl scríbhneoireachta',
    ),
    'gu': (
        'લખાણના ભાવ', 'નવો ભાવ', 'ભાવમાં ફેરફાર કરો', 'ભાવ કાઢી નાખો', 'ભાવ દૂર કરો', 'ભાવ સાચવો', 'ભાવની લિંક',
        'એક વાર અજમાવો', 'સૂચનાઓ', 'મારું નામ બતાવો', 'બીજું ઉદાહરણ', 'પરિણામ', 'ભાવનું નામ',
        'આ ભાવ કાઢી નાખવો છે?', 'ભાવની લિંક દાખલ કરો', 'ઇમોજી પસંદ કરો', 'ભાવ વગર', 'લેખનશૈલી',
    ),
    'hr': (
        'Tonovi pisanja', 'Novi ton', 'Uredi ton', 'Izbriši ton', 'Ukloni ton', 'Spremi ton', 'Poveznica na ton',
        'Isprobaj jednom', 'Upute', 'Prikaži moje ime', 'Još jedan primjer', 'Rezultat', 'Naziv tona',
        'Izbrisati ovaj ton?', 'Unesi poveznicu na ton', 'Odaberi emoji', 'Bez tona', 'Stil pisanja',
    ),
    'hu': (
        'Írásbeli hangnemek', 'Új hangnem', 'Hangnem szerkesztése', 'Hangnem törlése', 'Hangnem eltávolítása',
        'Hangnem mentése', 'Hangnem hivatkozása', 'Egyszeri kipróbálás', 'Utasítások', 'Nevem megjelenítése',
        'Másik példa', 'Eredmény', 'Hangnem neve', 'Törlöd ezt a hangnemet?', 'Add meg a hangnem hivatkozását',
        'Válassz emojit', 'Nincs hangnem', 'Írásstílus',
    ),
    'id': (
        'Nada tulisan', 'Nada baru', 'Edit nada', 'Hapus nada', 'Keluarkan dari daftar', 'Simpan nada',
        'Tautan nada', 'Coba sekali', 'Petunjuk', 'Tampilkan nama saya', 'Contoh lain', 'Hasil', 'Nama nada',
        'Hapus nada ini?', 'Masukkan tautan nada', 'Pilih emoji', 'Tanpa nada', 'Gaya penulisan',
    ),
    'is': (
        'Tónar í texta', 'Nýr tónn', 'Breyta tóni', 'Eyða tóni', 'Fjarlægja tón', 'Vista tón', 'Tengill á tón',
        'Prófa einu sinni', 'Leiðbeiningar', 'Sýna nafnið mitt', 'Annað dæmi', 'Niðurstaða', 'Heiti tóns',
        'Eyða þessum tóni?', 'Sláðu inn tengil á tón', 'Veldu tjákn', 'Án tóns', 'Ritstíll',
    ),
    'kk': (
        'Мәтін реңктері', 'Жаңа реңк', 'Реңкті өңдеу', 'Реңкті жою', 'Реңкті алып тастау', 'Реңкті сақтау',
        'Реңк сілтемесі', 'Бір рет сынап көру', 'Нұсқаулар', 'Атымды көрсету', 'Басқа мысал', 'Нәтиже',
        'Реңк атауы', 'Осы реңк жойылсын ба?', 'Реңк сілтемесін енгізіңіз', 'Эмодзи таңдаңыз', 'Реңксіз',
        'Жазу стилі',
    ),
    'kn': (
        'ಬರವಣಿಗೆಯ ಧಾಟಿಗಳು', 'ಹೊಸ ಧಾಟಿ', 'ಧಾಟಿ ಸಂಪಾದಿಸಿ', 'ಧಾಟಿ ಅಳಿಸಿ', 'ಧಾಟಿ ತೆಗೆದುಹಾಕಿ', 'ಧಾಟಿ ಉಳಿಸಿ',
        'ಧಾಟಿಯ ಲಿಂಕ್', 'ಒಮ್ಮೆ ಪ್ರಯತ್ನಿಸಿ', 'ಸೂಚನೆಗಳು', 'ನನ್ನ ಹೆಸರನ್ನು ತೋರಿಸಿ', 'ಇನ್ನೊಂದು ಉದಾಹರಣೆ', 'ಫಲಿತಾಂಶ',
        'ಧಾಟಿಯ ಹೆಸರು', 'ಈ ಧಾಟಿಯನ್ನು ಅಳಿಸಬೇಕೇ?', 'ಧಾಟಿಯ ಲಿಂಕ್ ನಮೂದಿಸಿ', 'ಎಮೋಜಿ ಆಯ್ಕೆಮಾಡಿ', 'ಧಾಟಿ ಇಲ್ಲ',
        'ಬರವಣಿಗೆಯ ಶೈಲಿ',
    ),
    'lt': (
        'Rašymo tonai', 'Naujas tonas', 'Redaguoti toną', 'Ištrinti toną', 'Pašalinti toną', 'Išsaugoti toną',
        'Tono nuoroda', 'Išbandyti kartą', 'Nurodymai', 'Rodyti mano vardą', 'Kitas pavyzdys', 'Rezultatas',
        'Tono pavadinimas', 'Ištrinti šį toną?', 'Įveskite tono nuorodą', 'Pasirinkite jaustuką', 'Be tono',
        'Rašymo stilius',
    ),
    'lv': (
        'Rakstīšanas toņi', 'Jauns tonis', 'Rediģēt toni', 'Dzēst toni', 'Noņemt toni', 'Saglabāt toni',
        'Saite uz toni', 'Izmēģināt vienreiz', 'Norādījumi', 'Rādīt manu vārdu', 'Cits piemērs', 'Rezultāts',
        'Toņa nosaukums', 'Dzēst šo toni?', 'Ievadiet saiti uz toni', 'Izvēlieties emocijzīmi', 'Bez toņa',
        'Rakstīšanas stils',
    ),
    'mk': (
        'Тонови на пишување', 'Нов тон', 'Уреди тон', 'Избриши тон', 'Отстрани тон', 'Зачувај тон',
        'Врска до тонот', 'Пробај еднаш', 'Упатства', 'Прикажи го моето име', 'Друг пример', 'Резултат',
        'Име на тонот', 'Да се избрише овој тон?', 'Внеси врска до тонот', 'Избери емоџи', 'Без тон',
        'Стил на пишување',
    ),
    'ml': (
        'എഴുത്തിലെ ഭാവങ്ങൾ', 'പുതിയ ഭാവം', 'ഭാവം തിരുത്തുക', 'ഭാവം ഇല്ലാതാക്കുക', 'ഭാവം നീക്കുക',
        'ഭാവം സംരക്ഷിക്കുക', 'ഭാവത്തിന്റെ ലിങ്ക്', 'ഒരിക്കൽ പരീക്ഷിക്കുക', 'നിർദ്ദേശങ്ങൾ', 'എന്റെ പേര് കാണിക്കുക',
        'മറ്റൊരു ഉദാഹരണം', 'ഫലം', 'ഭാവത്തിന്റെ പേര്', 'ഈ ഭാവം ഇല്ലാതാക്കണോ?', 'ഭാവത്തിന്റെ ലിങ്ക് നൽകുക',
        'ഇമോജി തിരഞ്ഞെടുക്കുക', 'ഭാവമില്ലാതെ', 'എഴുത്തുശൈലി',
    ),
    'mn': (
        'Бичвэрийн өнгө аяс', 'Шинэ өнгө аяс', 'Өнгө аяс засах', 'Өнгө аяс устгах', 'Өнгө аясыг хасах',
        'Өнгө аяс хадгалах', 'Өнгө аясын холбоос', 'Нэг удаа турших', 'Заавар', 'Миний нэрийг харуулах',
        'Өөр жишээ', 'Үр дүн', 'Өнгө аясын нэр', 'Энэ өнгө аясыг устгах уу?', 'Өнгө аясын холбоос оруулна уу',
        'Эможи сонгох', 'Өнгө аясгүй', 'Бичгийн хэв маяг',
    ),
    'mr': (
        'लेखनाचे सूर', 'नवा सूर', 'सूर संपादित करा', 'सूर हटवा', 'सूर काढा', 'सूर जतन करा', 'सुराची लिंक',
        'एकदा वापरून पाहा', 'सूचना', 'माझे नाव दाखवा', 'आणखी एक उदाहरण', 'निकाल', 'सुराचे नाव',
        'हा सूर हटवायचा आहे का?', 'सुराची लिंक टाका', 'इमोजी निवडा', 'सूर नको', 'लेखनशैली',
    ),
    'ms': (
        'Nada penulisan', 'Nada baharu', 'Edit nada', 'Padam nada', 'Alih keluar nada', 'Simpan nada',
        'Pautan nada', 'Cuba sekali', 'Arahan', 'Tunjukkan nama saya', 'Contoh lain', 'Hasil', 'Nama nada',
        'Padam nada ini?', 'Masukkan pautan nada', 'Pilih emoji', 'Tanpa nada', 'Gaya penulisan',
    ),
    'mt': (
        'Toni tal-kitba', 'Ton ġdid', 'Editja t-ton', 'Ħassar it-ton', 'Neħħi t-ton', 'Issejvja t-ton',
        'Link għat-ton', 'Ipprova darba', 'Istruzzjonijiet', 'Uri ismi', 'Eżempju ieħor', 'Riżultat', 'Isem it-ton',
        'Tħassar dan it-ton?', 'Daħħal link għat-ton', 'Agħżel emoji', 'Bla ton', 'Stil tal-kitba',
    ),
    'ne': (
        'लेखनका लबजहरू', 'नयाँ लबज', 'लबज सम्पादन गर्नुहोस्', 'लबज मेटाउनुहोस्', 'लबज हटाउनुहोस्',
        'लबज सुरक्षित गर्नुहोस्', 'लबजको लिङ्क', 'एक पटक प्रयास गर्नुहोस्', 'निर्देशनहरू', 'मेरो नाम देखाउनुहोस्',
        'अर्को उदाहरण', 'नतिजा', 'लबजको नाम', 'यो लबज मेटाउने हो?', 'लबजको लिङ्क राख्नुहोस्', 'इमोजी छान्नुहोस्',
        'लबज बिना', 'लेखन शैली',
    ),
    'nn': (
        'Tonefall i tekst', 'Nytt tonefall', 'Rediger tonefall', 'Slett tonefall', 'Fjern tonefall',
        'Lagre tonefall', 'Lenkje til tonefall', 'Prøv éin gong', 'Instruksjonar', 'Vis namnet mitt',
        'Eit anna døme', 'Resultat', 'Namn på tonefall', 'Slette dette tonefallet?',
        'Skriv inn ei lenkje til eit tonefall', 'Vel ein emoji', 'Utan tonefall', 'Skrivestil',
    ),
    'pa': (
        'ਲਿਖਤ ਦੇ ਲਹਿਜ਼ੇ', 'ਨਵਾਂ ਲਹਿਜ਼ਾ', 'ਲਹਿਜ਼ਾ ਸੋਧੋ', 'ਲਹਿਜ਼ਾ ਮਿਟਾਓ', 'ਲਹਿਜ਼ਾ ਹਟਾਓ', 'ਲਹਿਜ਼ਾ ਸਾਂਭੋ',
        'ਲਹਿਜ਼ੇ ਦਾ ਲਿੰਕ', 'ਇੱਕ ਵਾਰ ਅਜ਼ਮਾਓ', 'ਹਦਾਇਤਾਂ', 'ਮੇਰਾ ਨਾਮ ਦਿਖਾਓ', 'ਹੋਰ ਉਦਾਹਰਨ', 'ਨਤੀਜਾ', 'ਲਹਿਜ਼ੇ ਦਾ ਨਾਮ',
        'ਇਹ ਲਹਿਜ਼ਾ ਮਿਟਾਉਣਾ ਹੈ?', 'ਲਹਿਜ਼ੇ ਦਾ ਲਿੰਕ ਪਾਓ', 'ਇਮੋਜੀ ਚੁਣੋ', 'ਬਿਨਾਂ ਲਹਿਜ਼ੇ ਦੇ', 'ਲਿਖਣ ਦਾ ਅੰਦਾਜ਼',
    ),
    'pa-Arab': (
        'لکھت دے لہجے', 'نواں لہجہ', 'لہجہ سوਧو', 'لہجہ مٹاؤ', 'لہجہ ہٹاؤ', 'لہجہ سانبھ لو', 'لہجے دا لنک',
        'اک واری آزماؤ', 'ہدایتاں', 'میرا ناں وکھاؤ', 'ہور مثال', 'نتیجہ', 'لہجے دا ناں', 'ایہہ لہجہ مٹانا اے؟',
        'لہجے دا لنک پاؤ', 'ایموجی چنو', 'بناں لہجے دے', 'لکھن دا انداز',
    ),
    'ps': (
        'د لیکنې لحنونه', 'نوی لحن', 'لحن سمول', 'لحن ړنګول', 'لحن لرې کول', 'لحن خوندي کول', 'د لحن تړونی',
        'یو ځل یې وازمویئ', 'لارښوونې', 'زما نوم وښایئ', 'بله بېلګه', 'پایله', 'د لحن نوم', 'دا لحن ړنګ شي؟',
        'د لحن تړونی دننه کړئ', 'اېموجي وټاکئ', 'بې له لحنه', 'د لیکنې سبک',
    ),
    'sd': (
        'لکڻ جا لهجا', 'نئون لهجو', 'لهجو سنواريو', 'لهجو ڊاهيو', 'لهجو هٽايو', 'لهجو محفوظ ڪريو', 'لهجي جي لنڪ',
        'هڪ ڀيرو آزمايو', 'هدايتون', 'منهنجو نالو ڏيکاريو', 'ٻيو مثال', 'نتيجو', 'لهجي جو نالو', 'هي لهجو ڊاهجي؟',
        'لهجي جي لنڪ داخل ڪريو', 'ايموجي چونڊيو', 'بنا لهجي جي', 'لکڻ جو انداز',
    ),
    'si': (
        'ලිවීමේ ස්වර', 'නව ස්වරයක්', 'ස්වරය සංස්කරණය කරන්න', 'ස්වරය මකන්න', 'ස්වරය ඉවත් කරන්න', 'ස්වරය සුරකින්න',
        'ස්වරයේ සබැඳිය', 'වරක් අත්හදා බලන්න', 'උපදෙස්', 'මගේ නම පෙන්වන්න', 'තවත් උදාහරණයක්', 'ප්\u200dරතිඵලය',
        'ස්වරයේ නම', 'මෙම ස්වරය මකන්නද?', 'ස්වරයේ සබැඳිය ඇතුළත් කරන්න', 'ඉමෝජියක් තෝරන්න', 'ස්වරයක් නැත',
        'ලිවීමේ ශෛලිය',
    ),
    'sk': (
        'Štýly písania', 'Nový štýl', 'Upraviť štýl', 'Vymazať štýl', 'Odobrať štýl', 'Uložiť štýl',
        'Odkaz na štýl', 'Vyskúšať raz', 'Pokyny', 'Zobraziť moje meno', 'Ďalší príklad', 'Výsledok', 'Názov štýlu',
        'Vymazať tento štýl?', 'Zadajte odkaz na štýl', 'Vyberte emoji', 'Bez štýlu', 'Štýl písania',
    ),
    'sl': (
        'Slogi pisanja', 'Nov slog', 'Uredi slog', 'Izbriši slog', 'Odstrani slog', 'Shrani slog',
        'Povezava do sloga', 'Preizkusi enkrat', 'Navodila', 'Prikaži moje ime', 'Drug primer', 'Rezultat',
        'Ime sloga', 'Izbrišem ta slog?', 'Vnesite povezavo do sloga', 'Izberite emoji', 'Brez sloga',
        'Slog pisanja',
    ),
    'sq': (
        'Stilet e shkrimit', 'Stil i ri', 'Ndrysho stilin', 'Fshi stilin', 'Hiq stilin', 'Ruaj stilin',
        'Lidhja e stilit', 'Provo një herë', 'Udhëzime', 'Shfaq emrin tim', 'Shembull tjetër', 'Rezultati',
        'Emri i stilit', 'Ta fshij këtë stil?', 'Fut lidhjen e stilit', 'Zgjidh një emoji', 'Pa stil',
        'Stili i shkrimit',
    ),
    'sr': (
        'Стилови писања', 'Нови стил', 'Уреди стил', 'Избриши стил', 'Уклони стил', 'Сачувај стил', 'Линк до стила',
        'Испробај једном', 'Упутства', 'Прикажи моје име', 'Још један пример', 'Резултат', 'Назив стила',
        'Избрисати овај стил?', 'Унесите линк до стила', 'Изаберите емоџи', 'Без стила', 'Стил писања',
    ),
    'sw': (
        'Mitindo ya uandishi', 'Mtindo mpya', 'Hariri mtindo', 'Futa mtindo', 'Ondoa mtindo', 'Hifadhi mtindo',
        'Kiungo cha mtindo', 'Jaribu mara moja', 'Maelekezo', 'Onyesha jina langu', 'Mfano mwingine', 'Matokeo',
        'Jina la mtindo', 'Ufute mtindo huu?', 'Weka kiungo cha mtindo', 'Chagua emoji', 'Bila mtindo',
        'Mtindo wa uandishi',
    ),
    'ta': (
        'எழுத்து நடைகள்', 'புதிய நடை', 'நடையைத் திருத்து', 'நடையை நீக்கு', 'பட்டியலிலிருந்து அகற்று',
        'நடையைச் சேமி', 'நடைக்கான இணைப்பு', 'ஒரு முறை முயல்க', 'வழிமுறைகள்', 'என் பெயரைக் காட்டு',
        'மற்றொரு எடுத்துக்காட்டு', 'முடிவு', 'நடையின் பெயர்', 'இந்த நடையை நீக்கவா?', 'நடைக்கான இணைப்பை உள்ளிடவும்',
        'ஓர் எமோஜியைத் தேர்ந்தெடுக்கவும்', 'நடை ஏதுமில்லை', 'எழுத்து நடை',
    ),
    'te': (
        'రచనా శైలులు', 'కొత్త శైలి', 'శైలిని సవరించు', 'శైలిని తొలగించు', 'జాబితా నుంచి తీసివేయి',
        'శైలిని సేవ్ చేయి', 'శైలి లింక్', 'ఒకసారి ప్రయత్నించు', 'సూచనలు', 'నా పేరును చూపించు', 'మరో ఉదాహరణ',
        'ఫలితం', 'శైలి పేరు', 'ఈ శైలిని తొలగించాలా?', 'శైలి లింక్\u200cను నమోదు చేయండి', 'ఎమోజీని ఎంచుకోండి',
        'శైలి లేదు', 'రచనా శైలి',
    ),
    'tr': (
        'Yazım tarzları', 'Yeni tarz', 'Tarzı düzenle', 'Tarzı sil', 'Tarzı kaldır', 'Tarzı kaydet',
        'Tarz bağlantısı', 'Bir kez dene', 'Talimatlar', 'Adımı göster', 'Başka örnek', 'Sonuç', 'Tarz adı',
        'Bu tarz silinsin mi?', 'Tarz bağlantısını girin', 'Bir emoji seçin', 'Tarz yok', 'Yazım tarzı',
    ),
    'uz': (
        'Yozish uslublari', 'Yangi uslub', 'Uslubni tahrirlash', 'Uslubni oʻchirish', 'Uslubni olib tashlash',
        'Uslubni saqlash', 'Uslub havolasi', 'Bir marta sinash', 'Koʻrsatmalar', 'Ismimni koʻrsatish',
        'Boshqa misol', 'Natija', 'Uslub nomi', 'Bu uslub oʻchirilsinmi?', 'Uslub havolasini kiriting',
        'Emoji tanlang', 'Uslubsiz', 'Yozish uslubi',
    ),
    'zh-Hant': (
        '寫作語氣', '新增語氣', '編輯語氣', '刪除語氣', '移除語氣', '儲存語氣', '語氣連結', '試用一次', '指示', '顯示我的姓名', '其他範例', '結果', '語氣名稱',
        '要刪除此語氣嗎？', '輸入語氣連結', '選擇表情符號', '不指定語氣', '寫作風格',
    ),
}
LABELS['es-419'] = LABELS['es-x-andaluz'] = LABELS['es-x-chileno'] = LABELS['es']
LABELS['ca-valencia'] = LABELS['ca']


def install(catalogues):
    for language, words in LABELS.items():
        if language in catalogues:
            catalogues[language] = ChainMap(dict(zip(KEYS, words, strict=True)), catalogues[language])
    if 'ro-MD' in catalogues:
        catalogues['ro-MD'] = catalogues['ro']
