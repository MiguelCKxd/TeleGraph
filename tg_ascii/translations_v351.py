"""3.5.0 (11): story list and actions, and the watch chat history. No I/O at import time.

The same file ships in the desktop (``extend`` for the built-in catalogues; the on-demand JSON
packs carry these entries themselves) and in the mobile app (``install``, which also layers them
over catalogues that are read-only maps). Existing entries always win."""
KEYS = (
    '1 story',
    '{count} stories',
    '{count} new',
    '{count} views',
    '{count} min ago',
    '{count} h ago',
    'just now',
    'Your stories',
    'Seen',
    'Hidden stories',
    'No active stories.',
    'No hidden stories.',
    'Hide stories',
    'Show stories',
    'Hide stories from {name}? You can see them again under Hidden stories.',
    'Stories hidden.',
    'Stories shown again.',
    'React',
    'Remove reaction',
    'Reaction sent.',
    'Reaction removed.',
    'You reacted {emoji}',
    'Reply to {name}’s story',
    'Reply privately…',
    'Share',
    'Share story',
    'Story shared.',
    'Link copied.',
    'View',
    'Viewers',
    'Nobody has seen this story yet.',
    '{views} views · {reactions} reactions · {forwards} shares',
    'Reactions and views',
    'Posted',
    'Keep on profile',
    'Kept on your profile.',
    'Removed from your profile.',
    'Delete story',
    'Delete this story for everyone?',
    'Story deleted.',
    'Report',
    'Report sent. Thank you.',
    'Add a comment for Telegram',
    'Comment (optional)',
    'Stories need a connected Telegram account.',
    'Media unavailable.',
    'Pause',
    'Next',
    'Previous',
    'Could not load this chat.',
)

_TEXT = {
    'es': """
1 historia
{count} historias
{count} nuevas
{count} visualizaciones
hace {count} min
hace {count} h
ahora mismo
Tus historias
Visto
Historias ocultas
No hay historias activas.
No hay historias ocultas.
Ocultar historias
Mostrar historias
¿Ocultar las historias de {name}? Podrás volver a verlas en Historias ocultas.
Historias ocultadas.
Historias visibles de nuevo.
Reaccionar
Quitar reacción
Reacción enviada.
Reacción quitada.
Reaccionaste {emoji}
Responder a la historia de {name}
Responder en privado…
Compartir
Compartir historia
Historia compartida.
Enlace copiado.
Ver
Espectadores
Nadie ha visto esta historia todavía.
{views} visualizaciones · {reactions} reacciones · {forwards} compartidas
Reacciones y visualizaciones
Publicada
Mantener en el perfil
Se mantiene en tu perfil.
Quitada de tu perfil.
Eliminar historia
¿Eliminar esta historia para todos?
Historia eliminada.
Denunciar
Denuncia enviada. Gracias.
Añade un comentario para Telegram
Comentario (opcional)
Las historias necesitan una cuenta de Telegram conectada.
Contenido no disponible.
Pausa
Siguiente
Anterior
No se pudo cargar este chat.
""",
    'ca': """
1 història
{count} històries
{count} noves
{count} visualitzacions
fa {count} min
fa {count} h
ara mateix
Les teves històries
Vist
Històries amagades
No hi ha històries actives.
No hi ha històries amagades.
Amaga les històries
Mostra les històries
Vols amagar les històries de {name}? Les podràs tornar a veure a Històries amagades.
S'han amagat les històries.
Les històries tornen a ser visibles.
Reacciona
Treu la reacció
Reacció enviada.
Reacció treta.
Has reaccionat {emoji}
Respon a la història de {name}
Respon en privat…
Comparteix
Comparteix la història
Història compartida.
Enllaç copiat.
Mostra
Espectadors
Encara no ha vist ningú aquesta història.
{views} visualitzacions · {reactions} reaccions · {forwards} compartides
Reaccions i visualitzacions
Publicada
Mantén al perfil
Es manté al teu perfil.
Treta del teu perfil.
Elimina la història
Vols eliminar aquesta història per a tothom?
Història eliminada.
Denuncia
Denúncia enviada. Gràcies.
Afegeix un comentari per a Telegram
Comentari (opcional)
Les històries necessiten un compte de Telegram connectat.
Contingut no disponible.
Pausa
Següent
Anterior
No s'ha pogut carregar aquest xat.
""",
    'gl': """
1 historia
{count} historias
{count} novas
{count} visualizacións
hai {count} min
hai {count} h
agora mesmo
As túas historias
Vista
Historias agochadas
Non hai historias activas.
Non hai historias agochadas.
Agochar historias
Amosar historias
Queres agochar as historias de {name}? Poderás velas de novo en Historias agochadas.
Agocháronse as historias.
As historias volven estar visibles.
Reaccionar
Quitar reacción
Reacción enviada.
Reacción quitada.
Reaccionaches {emoji}
Responder á historia de {name}
Responder en privado…
Compartir
Compartir historia
Historia compartida.
Ligazón copiada.
Ver
Espectadores
Ninguén viu aínda esta historia.
{views} visualizacións · {reactions} reaccións · {forwards} compartidas
Reaccións e visualizacións
Publicada
Manter no perfil
Mantense no teu perfil.
Quitada do teu perfil.
Eliminar historia
Queres eliminar esta historia para todos?
Historia eliminada.
Denunciar
Denuncia enviada. Grazas.
Engade un comentario para Telegram
Comentario (opcional)
As historias precisan unha conta de Telegram conectada.
Contido non dispoñible.
Pausa
Seguinte
Anterior
Non se puido cargar esta conversa.
""",
    'eu': """
Istorio 1
{count} istorio
{count} berri
{count} ikustaldi
duela {count} min
duela {count} h
oraintxe
Zure istorioak
Ikusia
Ezkutatutako istorioak
Ez dago istorio aktiborik.
Ez dago ezkutatutako istoriorik.
Ezkutatu istorioak
Erakutsi istorioak
{name}(r)en istorioak ezkutatu nahi dituzu? Ezkutatutako istorioak atalean ikus ditzakezu berriro.
Istorioak ezkutatu dira.
Istorioak berriro ikusgai daude.
Erreakzionatu
Kendu erreakzioa
Erreakzioa bidali da.
Erreakzioa kendu da.
{emoji} erreakzioa egin duzu
Erantzun {name}(r)en istorioari
Erantzun pribatuan…
Partekatu
Partekatu istorioa
Istorioa partekatu da.
Esteka kopiatu da.
Ikusi
Ikusleak
Inork ez du oraindik istorio hau ikusi.
{views} ikustaldi · {reactions} erreakzio · {forwards} partekatze
Erreakzioak eta ikustaldiak
Argitaratua
Mantendu profilean
Zure profilean mantenduko da.
Zure profiletik kendu da.
Ezabatu istorioa
Istorio hau guztientzat ezabatu nahi duzu?
Istorioa ezabatu da.
Salatu
Salaketa bidali da. Eskerrik asko.
Gehitu iruzkin bat Telegramentzat
Iruzkina (aukerakoa)
Istorioek konektatutako Telegram kontu bat behar dute.
Edukia ez dago erabilgarri.
Pausatu
Hurrengoa
Aurrekoa
Ezin izan da txat hau kargatu.
""",
    'an': """
1 historia
{count} historias
{count} nuevas
{count} visualizacions
fa {count} min
fa {count} h
agora mesmo
As tuyas historias
Vista
Historias amagadas
No i hai historias activas.
No i hai historias amagadas.
Amagar historias
Amostrar historias
Amagar as historias de {name}? Podrás veyer-las de nuevo en Historias amagadas.
S'han amagau as historias.
As historias tornan a estar visibles.
Reaccionar
Quitar reacción
Reacción ninviada.
Reacción quitada.
Has reaccionau {emoji}
Responder a la historia de {name}
Responder en privau…
Compartir
Compartir historia
Historia compartida.
Vinclo copiau.
Veyer
Espectadors
Dengún no ha visto encara esta historia.
{views} visualizacions · {reactions} reaccions · {forwards} compartidas
Reaccions y visualizacions
Publicada
Mantener en o perfil
Se mantiene en o tuyo perfil.
Quitada d'o tuyo perfil.
Eliminar historia
Eliminar esta historia ta totz?
Historia eliminada.
Denunciar
Denuncia ninviada. Gracias.
Adhibe un comentario ta Telegram
Comentario (opcional)
As historias amenesten una cuenta de Telegram connectada.
Conteniu no disponible.
Pausa
Siguient
Anterior
No s'ha puesto cargar este chat.
""",
    'oc-aran': """
1 istòria
{count} istòries
{count} naues
{count} visualizacions
hè {count} min
hè {count} h
ara madeish
Es tues istòries
Vista
Istòries amagades
Non i a istòries actives.
Non i a istòries amagades.
Amagar istòries
Mostrar istòries
Vòs amagar es istòries de {name}? Les poderàs tornar a veir en Istòries amagades.
S'an amagat es istòries.
Es istòries tornen a èster visibles.
Reaccionar
Trèir era reaccion
Reaccion mandada.
Reaccion trèta.
As reaccionat {emoji}
Respóner ara istòria de {name}
Respóner en privat…
Partejar
Partejar era istòria
Istòria partejada.
Ligam copiat.
Veir
Espectadors
Arrés a vist encara aguesta istòria.
{views} visualizacions · {reactions} reaccions · {forwards} partejades
Reaccions e visualizacions
Publicada
Mantier en perfil
Se manten en tòn perfil.
Trèta deth tòn perfil.
Suprimir era istòria
Vòs suprimir aguesta istòria entà toti?
Istòria suprimida.
Denonciar
Denóncia mandada. Mercés.
Ajustar un comentari entà Telegram
Comentari (opcionau)
Es istòries an de besonh un compde de Telegram connectat.
Contengut non disponible.
Pausa
Seguenta
Anteriora
Non s'a pogut cargar aguest chat.
""",
    'pt': """
1 história
{count} histórias
{count} novas
{count} visualizações
há {count} min
há {count} h
agora mesmo
As suas histórias
Vista
Histórias ocultas
Não há histórias ativas.
Não há histórias ocultas.
Ocultar histórias
Mostrar histórias
Ocultar as histórias de {name}? Pode voltar a vê-las em Histórias ocultas.
Histórias ocultadas.
As histórias voltaram a estar visíveis.
Reagir
Remover reação
Reação enviada.
Reação removida.
Reagiu com {emoji}
Responder à história de {name}
Responder em privado…
Partilhar
Partilhar história
História partilhada.
Ligação copiada.
Ver
Visualizadores
Ainda ninguém viu esta história.
{views} visualizações · {reactions} reações · {forwards} partilhas
Reações e visualizações
Publicada
Manter no perfil
Mantida no seu perfil.
Removida do seu perfil.
Eliminar história
Eliminar esta história para todos?
História eliminada.
Denunciar
Denúncia enviada. Obrigado.
Adicione um comentário para o Telegram
Comentário (opcional)
As histórias precisam de uma conta do Telegram ligada.
Conteúdo indisponível.
Pausa
Seguinte
Anterior
Não foi possível carregar esta conversa.
""",
    'it': """
1 storia
{count} storie
{count} nuove
{count} visualizzazioni
{count} min fa
{count} h fa
proprio ora
Le tue storie
Vista
Storie nascoste
Nessuna storia attiva.
Nessuna storia nascosta.
Nascondi storie
Mostra storie
Nascondere le storie di {name}? Potrai rivederle in Storie nascoste.
Storie nascoste.
Storie di nuovo visibili.
Reagisci
Rimuovi reazione
Reazione inviata.
Reazione rimossa.
Hai reagito con {emoji}
Rispondi alla storia di {name}
Rispondi in privato…
Condividi
Condividi storia
Storia condivisa.
Link copiato.
Visualizza
Spettatori
Nessuno ha ancora visto questa storia.
{views} visualizzazioni · {reactions} reazioni · {forwards} condivisioni
Reazioni e visualizzazioni
Pubblicata
Mantieni sul profilo
Mantenuta sul tuo profilo.
Rimossa dal tuo profilo.
Elimina storia
Eliminare questa storia per tutti?
Storia eliminata.
Segnala
Segnalazione inviata. Grazie.
Aggiungi un commento per Telegram
Commento (facoltativo)
Le storie richiedono un account Telegram collegato.
Contenuto non disponibile.
Pausa
Successiva
Precedente
Impossibile caricare questa chat.
""",
    'fr': """
1 story
{count} stories
{count} nouvelles
{count} vues
il y a {count} min
il y a {count} h
à l’instant
Vos stories
Vue
Stories masquées
Aucune story active.
Aucune story masquée.
Masquer les stories
Afficher les stories
Masquer les stories de {name} ? Vous pourrez les revoir dans Stories masquées.
Stories masquées.
Stories de nouveau visibles.
Réagir
Retirer la réaction
Réaction envoyée.
Réaction retirée.
Vous avez réagi {emoji}
Répondre à la story de {name}
Répondre en privé…
Partager
Partager la story
Story partagée.
Lien copié.
Voir
Spectateurs
Personne n’a encore vu cette story.
{views} vues · {reactions} réactions · {forwards} partages
Réactions et vues
Publiée
Garder sur le profil
Conservée sur votre profil.
Retirée de votre profil.
Supprimer la story
Supprimer cette story pour tout le monde ?
Story supprimée.
Signaler
Signalement envoyé. Merci.
Ajoutez un commentaire pour Telegram
Commentaire (facultatif)
Les stories nécessitent un compte Telegram connecté.
Contenu indisponible.
Pause
Suivante
Précédente
Impossible de charger cette discussion.
""",
    'de': """
1 Story
{count} Storys
{count} neu
{count} Aufrufe
vor {count} Min.
vor {count} Std.
gerade eben
Deine Storys
Gesehen
Ausgeblendete Storys
Keine aktiven Storys.
Keine ausgeblendeten Storys.
Storys ausblenden
Storys anzeigen
Storys von {name} ausblenden? Du findest sie wieder unter Ausgeblendete Storys.
Storys ausgeblendet.
Storys wieder sichtbar.
Reagieren
Reaktion entfernen
Reaktion gesendet.
Reaktion entfernt.
Du hast mit {emoji} reagiert
Auf die Story von {name} antworten
Privat antworten…
Teilen
Story teilen
Story geteilt.
Link kopiert.
Ansehen
Zuschauer
Diese Story hat noch niemand gesehen.
{views} Aufrufe · {reactions} Reaktionen · {forwards}-mal geteilt
Reaktionen und Aufrufe
Veröffentlicht
Im Profil behalten
Bleibt in deinem Profil.
Aus deinem Profil entfernt.
Story löschen
Diese Story für alle löschen?
Story gelöscht.
Melden
Meldung gesendet. Danke.
Füge einen Kommentar für Telegram hinzu
Kommentar (optional)
Storys benötigen ein verbundenes Telegram-Konto.
Inhalt nicht verfügbar.
Pause
Weiter
Zurück
Dieser Chat konnte nicht geladen werden.
""",
    'nl': """
1 verhaal
{count} verhalen
{count} nieuw
{count} weergaven
{count} min geleden
{count} u geleden
zojuist
Jouw verhalen
Gezien
Verborgen verhalen
Geen actieve verhalen.
Geen verborgen verhalen.
Verhalen verbergen
Verhalen tonen
Verhalen van {name} verbergen? Je kunt ze terugzien onder Verborgen verhalen.
Verhalen verborgen.
Verhalen weer zichtbaar.
Reageren
Reactie verwijderen
Reactie verstuurd.
Reactie verwijderd.
Je reageerde met {emoji}
Reageren op het verhaal van {name}
Privé antwoorden…
Delen
Verhaal delen
Verhaal gedeeld.
Link gekopieerd.
Bekijken
Kijkers
Nog niemand heeft dit verhaal gezien.
{views} weergaven · {reactions} reacties · {forwards} keer gedeeld
Reacties en weergaven
Geplaatst
Op profiel houden
Blijft op je profiel.
Van je profiel verwijderd.
Verhaal verwijderen
Dit verhaal voor iedereen verwijderen?
Verhaal verwijderd.
Melden
Melding verstuurd. Bedankt.
Voeg een opmerking voor Telegram toe
Opmerking (optioneel)
Voor verhalen is een verbonden Telegram-account nodig.
Inhoud niet beschikbaar.
Pauzeren
Volgende
Vorige
Kan deze chat niet laden.
""",
    'sv': """
1 händelse
{count} händelser
{count} nya
{count} visningar
för {count} min sedan
för {count} tim sedan
nyss
Dina händelser
Sedd
Dolda händelser
Inga aktiva händelser.
Inga dolda händelser.
Dölj händelser
Visa händelser
Dölj händelser från {name}? Du kan se dem igen under Dolda händelser.
Händelserna har dolts.
Händelserna visas igen.
Reagera
Ta bort reaktion
Reaktionen har skickats.
Reaktionen har tagits bort.
Du reagerade med {emoji}
Svara på händelsen från {name}
Svara privat…
Dela
Dela händelse
Händelsen har delats.
Länken har kopierats.
Visa
Tittare
Ingen har sett den här händelsen än.
{views} visningar · {reactions} reaktioner · {forwards} delningar
Reaktioner och visningar
Publicerad
Behåll på profilen
Behålls på din profil.
Borttagen från din profil.
Radera händelse
Radera den här händelsen för alla?
Händelsen har raderats.
Rapportera
Rapporten har skickats. Tack.
Lägg till en kommentar till Telegram
Kommentar (valfritt)
Händelser kräver ett anslutet Telegram-konto.
Innehållet är inte tillgängligt.
Pausa
Nästa
Föregående
Det gick inte att läsa in chatten.
""",
    'nb': """
1 historie
{count} historier
{count} nye
{count} visninger
for {count} min siden
for {count} t siden
akkurat nå
Historiene dine
Sett
Skjulte historier
Ingen aktive historier.
Ingen skjulte historier.
Skjul historier
Vis historier
Skjule historiene til {name}? Du kan se dem igjen under Skjulte historier.
Historiene er skjult.
Historiene vises igjen.
Reager
Fjern reaksjon
Reaksjonen er sendt.
Reaksjonen er fjernet.
Du reagerte med {emoji}
Svar på historien til {name}
Svar privat…
Del
Del historie
Historien er delt.
Lenken er kopiert.
Vis
Seere
Ingen har sett denne historien ennå.
{views} visninger · {reactions} reaksjoner · {forwards} delinger
Reaksjoner og visninger
Publisert
Behold på profilen
Beholdes på profilen din.
Fjernet fra profilen din.
Slett historie
Slette denne historien for alle?
Historien er slettet.
Rapporter
Rapporten er sendt. Takk.
Legg til en kommentar til Telegram
Kommentar (valgfritt)
Historier krever en tilkoblet Telegram-konto.
Innholdet er ikke tilgjengelig.
Pause
Neste
Forrige
Kunne ikke laste inn denne chatten.
""",
    'fi': """
1 tarina
{count} tarinaa
{count} uutta
{count} katselukertaa
{count} min sitten
{count} t sitten
juuri nyt
Omat tarinasi
Nähty
Piilotetut tarinat
Ei aktiivisia tarinoita.
Ei piilotettuja tarinoita.
Piilota tarinat
Näytä tarinat
Piilotetaanko käyttäjän {name} tarinat? Näet ne taas kohdassa Piilotetut tarinat.
Tarinat piilotettu.
Tarinat näkyvät taas.
Reagoi
Poista reaktio
Reaktio lähetetty.
Reaktio poistettu.
Reagoit: {emoji}
Vastaa käyttäjän {name} tarinaan
Vastaa yksityisesti…
Jaa
Jaa tarina
Tarina jaettu.
Linkki kopioitu.
Näytä
Katsojat
Kukaan ei ole vielä nähnyt tätä tarinaa.
{views} katselukertaa · {reactions} reaktiota · {forwards} jakoa
Reaktiot ja katselukerrat
Julkaistu
Pidä profiilissa
Pidetään profiilissasi.
Poistettu profiilistasi.
Poista tarina
Poistetaanko tämä tarina kaikilta?
Tarina poistettu.
Ilmoita
Ilmoitus lähetetty. Kiitos.
Lisää kommentti Telegramille
Kommentti (valinnainen)
Tarinat vaativat yhdistetyn Telegram-tilin.
Sisältö ei ole saatavilla.
Tauko
Seuraava
Edellinen
Keskustelua ei voitu ladata.
""",
    'pl': """
1 relacja
Relacje: {count}
Nowe: {count}
Wyświetlenia: {count}
{count} min temu
{count} godz. temu
przed chwilą
Twoje relacje
Wyświetlono
Ukryte relacje
Brak aktywnych relacji.
Brak ukrytych relacji.
Ukryj relacje
Pokaż relacje
Ukryć relacje użytkownika {name}? Możesz je znowu zobaczyć w sekcji Ukryte relacje.
Relacje ukryte.
Relacje znów są widoczne.
Zareaguj
Usuń reakcję
Reakcja wysłana.
Reakcja usunięta.
Twoja reakcja: {emoji}
Odpowiedz na relację użytkownika {name}
Odpowiedz prywatnie…
Udostępnij
Udostępnij relację
Relacja udostępniona.
Link skopiowany.
Wyświetl
Widzowie
Nikt jeszcze nie widział tej relacji.
Wyświetlenia: {views} · reakcje: {reactions} · udostępnienia: {forwards}
Reakcje i wyświetlenia
Opublikowano
Zachowaj w profilu
Zachowano w Twoim profilu.
Usunięto z Twojego profilu.
Usuń relację
Usunąć tę relację dla wszystkich?
Relacja usunięta.
Zgłoś
Zgłoszenie wysłane. Dziękujemy.
Dodaj komentarz dla Telegrama
Komentarz (opcjonalnie)
Relacje wymagają połączonego konta Telegram.
Treść niedostępna.
Wstrzymaj
Dalej
Wstecz
Nie udało się wczytać tego czatu.
""",
    'ru': """
1 история
Историй: {count}
Новых: {count}
Просмотров: {count}
{count} мин назад
{count} ч назад
только что
Ваши истории
Просмотрено
Скрытые истории
Нет активных историй.
Нет скрытых историй.
Скрыть истории
Показать истории
Скрыть истории {name}? Их можно снова увидеть в разделе «Скрытые истории».
Истории скрыты.
Истории снова видны.
Реакция
Убрать реакцию
Реакция отправлена.
Реакция убрана.
Ваша реакция: {emoji}
Ответить на историю {name}
Ответить лично…
Поделиться
Поделиться историей
История отправлена.
Ссылка скопирована.
Открыть
Зрители
Эту историю ещё никто не видел.
Просмотры: {views} · реакции: {reactions} · репосты: {forwards}
Реакции и просмотры
Опубликовано
Оставить в профиле
Оставлено в вашем профиле.
Убрано из вашего профиля.
Удалить историю
Удалить эту историю для всех?
История удалена.
Пожаловаться
Жалоба отправлена. Спасибо.
Добавьте комментарий для Telegram
Комментарий (необязательно)
Для историй нужна подключённая учётная запись Telegram.
Материал недоступен.
Пауза
Далее
Назад
Не удалось загрузить этот чат.
""",
    'uk': """
1 історія
Історій: {count}
Нових: {count}
Переглядів: {count}
{count} хв тому
{count} год тому
щойно
Ваші історії
Переглянуто
Приховані історії
Немає активних історій.
Немає прихованих історій.
Приховати історії
Показати історії
Приховати історії {name}? Їх можна знову побачити в розділі «Приховані історії».
Історії приховано.
Історії знову видимі.
Реакція
Прибрати реакцію
Реакцію надіслано.
Реакцію прибрано.
Ваша реакція: {emoji}
Відповісти на історію {name}
Відповісти особисто…
Поділитися
Поділитися історією
Історію надіслано.
Посилання скопійовано.
Відкрити
Глядачі
Цю історію ще ніхто не бачив.
Перегляди: {views} · реакції: {reactions} · поширення: {forwards}
Реакції та перегляди
Опубліковано
Залишити в профілі
Залишено у вашому профілі.
Прибрано з вашого профілю.
Видалити історію
Видалити цю історію для всіх?
Історію видалено.
Поскаржитися
Скаргу надіслано. Дякуємо.
Додайте коментар для Telegram
Коментар (необов’язково)
Для історій потрібен підключений обліковий запис Telegram.
Матеріал недоступний.
Пауза
Далі
Назад
Не вдалося завантажити цей чат.
""",
    'be': """
1 гісторыя
Гісторый: {count}
Новых: {count}
Праглядаў: {count}
{count} хв таму
{count} гадз таму
толькі што
Вашы гісторыі
Прагледжана
Схаваныя гісторыі
Няма актыўных гісторый.
Няма схаваных гісторый.
Схаваць гісторыі
Паказаць гісторыі
Схаваць гісторыі {name}? Іх можна зноў убачыць у раздзеле «Схаваныя гісторыі».
Гісторыі схаваны.
Гісторыі зноў бачныя.
Рэакцыя
Прыбраць рэакцыю
Рэакцыя адпраўлена.
Рэакцыя прыбрана.
Ваша рэакцыя: {emoji}
Адказаць на гісторыю {name}
Адказаць асабіста…
Падзяліцца
Падзяліцца гісторыяй
Гісторыя адпраўлена.
Спасылка скапіравана.
Адкрыць
Гледачы
Гэту гісторыю яшчэ ніхто не бачыў.
Прагляды: {views} · рэакцыі: {reactions} · перасылкі: {forwards}
Рэакцыі і прагляды
Апублікавана
Пакінуць у профілі
Пакінута ў вашым профілі.
Прыбрана з вашага профілю.
Выдаліць гісторыю
Выдаліць гэту гісторыю для ўсіх?
Гісторыя выдалена.
Паскардзіцца
Скарга адпраўлена. Дзякуй.
Дадайце каментарый для Telegram
Каментарый (неабавязкова)
Для гісторый патрэбны падключаны ўліковы запіс Telegram.
Матэрыял недаступны.
Паўза
Далей
Назад
Не ўдалося загрузіць гэты чат.
""",
    'ro': """
1 poveste
{count} povești
{count} noi
{count} vizualizări
acum {count} min
acum {count} h
chiar acum
Poveștile tale
Văzută
Povești ascunse
Nicio poveste activă.
Nicio poveste ascunsă.
Ascunde poveștile
Arată poveștile
Ascunzi poveștile lui {name}? Le poți vedea din nou în Povești ascunse.
Poveștile au fost ascunse.
Poveștile sunt din nou vizibile.
Reacționează
Elimină reacția
Reacție trimisă.
Reacție eliminată.
Ai reacționat cu {emoji}
Răspunde la povestea lui {name}
Răspunde în privat…
Distribuie
Distribuie povestea
Poveste distribuită.
Link copiat.
Vezi
Spectatori
Nimeni nu a văzut încă această poveste.
{views} vizualizări · {reactions} reacții · {forwards} distribuiri
Reacții și vizualizări
Publicată
Păstrează în profil
Păstrată în profilul tău.
Eliminată din profilul tău.
Șterge povestea
Ștergi această poveste pentru toți?
Poveste ștearsă.
Raportează
Raport trimis. Mulțumim.
Adaugă un comentariu pentru Telegram
Comentariu (opțional)
Poveștile necesită un cont Telegram conectat.
Conținut indisponibil.
Pauză
Următoarea
Anterioara
Conversația nu a putut fi încărcată.
""",
    'el': """
1 ιστορία
{count} ιστορίες
{count} νέες
{count} προβολές
πριν από {count} λεπ.
πριν από {count} ώρ.
μόλις τώρα
Οι ιστορίες σας
Προβλήθηκε
Κρυφές ιστορίες
Δεν υπάρχουν ενεργές ιστορίες.
Δεν υπάρχουν κρυφές ιστορίες.
Απόκρυψη ιστοριών
Εμφάνιση ιστοριών
Απόκρυψη των ιστοριών του χρήστη {name}; Μπορείτε να τις δείτε ξανά στις Κρυφές ιστορίες.
Οι ιστορίες αποκρύφτηκαν.
Οι ιστορίες εμφανίζονται ξανά.
Αντίδραση
Αφαίρεση αντίδρασης
Η αντίδραση στάλθηκε.
Η αντίδραση αφαιρέθηκε.
Αντιδράσατε με {emoji}
Απάντηση στην ιστορία του χρήστη {name}
Ιδιωτική απάντηση…
Κοινοποίηση
Κοινοποίηση ιστορίας
Η ιστορία κοινοποιήθηκε.
Ο σύνδεσμος αντιγράφηκε.
Προβολή
Θεατές
Κανείς δεν έχει δει ακόμη αυτή την ιστορία.
{views} προβολές · {reactions} αντιδράσεις · {forwards} κοινοποιήσεις
Αντιδράσεις και προβολές
Δημοσιεύτηκε
Διατήρηση στο προφίλ
Διατηρείται στο προφίλ σας.
Αφαιρέθηκε από το προφίλ σας.
Διαγραφή ιστορίας
Διαγραφή αυτής της ιστορίας για όλους;
Η ιστορία διαγράφηκε.
Αναφορά
Η αναφορά στάλθηκε. Ευχαριστούμε.
Προσθέστε ένα σχόλιο για το Telegram
Σχόλιο (προαιρετικό)
Οι ιστορίες χρειάζονται συνδεδεμένο λογαριασμό Telegram.
Το περιεχόμενο δεν είναι διαθέσιμο.
Παύση
Επόμενη
Προηγούμενη
Δεν ήταν δυνατή η φόρτωση αυτής της συνομιλίας.
""",
    'he': """
סיפור אחד
{count} סיפורים
{count} חדשים
{count} צפיות
לפני {count} דק׳
לפני {count} שע׳
עכשיו
הסיפורים שלך
נצפה
סיפורים מוסתרים
אין סיפורים פעילים.
אין סיפורים מוסתרים.
הסתרת סיפורים
הצגת סיפורים
להסתיר את הסיפורים של {name}? אפשר לראות אותם שוב בסיפורים מוסתרים.
הסיפורים הוסתרו.
הסיפורים מוצגים שוב.
הגבה
הסרת הגבה
ההגבה נשלחה.
ההגבה הוסרה.
הגבת {emoji}
תשובה לסיפור של {name}
תשובה פרטית…
שיתוף
שיתוף סיפור
הסיפור שותף.
הקישור הועתק.
הצגה
צופים
עדיין אף אחד לא צפה בסיפור הזה.
{views} צפיות · {reactions} הגבות · {forwards} שיתופים
הגבות וצפיות
פורסם
שמירה בפרופיל
נשמר בפרופיל שלך.
הוסר מהפרופיל שלך.
מחיקת סיפור
למחוק את הסיפור הזה לכולם?
הסיפור נמחק.
דיווח
הדיווח נשלח. תודה.
הוספת הערה ל-Telegram
הערה (לא חובה)
סיפורים דורשים חשבון Telegram מחובר.
התוכן אינו זמין.
השהיה
הבא
הקודם
לא ניתן לטעון את הצ׳אט הזה.
""",
    'ar': """
قصة واحدة
القصص: {count}
جديدة: {count}
المشاهدات: {count}
منذ {count} د
منذ {count} س
الآن
قصصك
شوهدت
القصص المخفية
لا توجد قصص نشطة.
لا توجد قصص مخفية.
إخفاء القصص
إظهار القصص
هل تريد إخفاء قصص {name}؟ يمكنك رؤيتها مجددًا في القصص المخفية.
تم إخفاء القصص.
أصبحت القصص ظاهرة مجددًا.
تفاعل
إزالة التفاعل
تم إرسال التفاعل.
تمت إزالة التفاعل.
تفاعلت بـ {emoji}
الرد على قصة {name}
رد خاص…
مشاركة
مشاركة القصة
تمت مشاركة القصة.
تم نسخ الرابط.
عرض
المشاهدون
لم يشاهد أحد هذه القصة بعد.
المشاهدات: {views} · التفاعلات: {reactions} · المشاركات: {forwards}
التفاعلات والمشاهدات
تاريخ النشر
الإبقاء في الملف الشخصي
ستبقى في ملفك الشخصي.
أُزيلت من ملفك الشخصي.
حذف القصة
هل تريد حذف هذه القصة للجميع؟
تم حذف القصة.
إبلاغ
تم إرسال البلاغ. شكرًا لك.
أضف تعليقًا إلى تيليجرام
تعليق (اختياري)
تحتاج القصص إلى حساب تيليجرام متصل.
المحتوى غير متاح.
إيقاف مؤقت
التالي
السابق
تعذّر تحميل هذه المحادثة.
""",
    'ur': """
1 کہانی
{count} کہانیاں
{count} نئی
{count} مناظر
{count} منٹ پہلے
{count} گھنٹے پہلے
ابھی
آپ کی کہانیاں
دیکھی گئی
چھپی ہوئی کہانیاں
کوئی فعال کہانی نہیں۔
کوئی چھپی ہوئی کہانی نہیں۔
کہانیاں چھپائیں
کہانیاں دکھائیں
{name} کی کہانیاں چھپائیں؟ آپ انہیں چھپی ہوئی کہانیوں میں دوبارہ دیکھ سکتے ہیں۔
کہانیاں چھپا دی گئیں۔
کہانیاں دوبارہ دکھائی دے رہی ہیں۔
ردعمل دیں
ردعمل ہٹائیں
ردعمل بھیج دیا گیا۔
ردعمل ہٹا دیا گیا۔
آپ نے {emoji} سے ردعمل دیا
{name} کی کہانی کا جواب دیں
نجی جواب دیں…
شیئر کریں
کہانی شیئر کریں
کہانی شیئر ہو گئی۔
لنک کاپی ہو گیا۔
دیکھیں
دیکھنے والے
ابھی تک کسی نے یہ کہانی نہیں دیکھی۔
{views} مناظر · {reactions} ردعمل · {forwards} شیئر
ردعمل اور مناظر
شائع شدہ
پروفائل پر رکھیں
آپ کی پروفائل پر رکھی گئی۔
آپ کی پروفائل سے ہٹا دی گئی۔
کہانی حذف کریں
یہ کہانی سب کے لیے حذف کریں؟
کہانی حذف ہو گئی۔
رپورٹ کریں
رپورٹ بھیج دی گئی۔ شکریہ۔
ٹیلی گرام کے لیے تبصرہ شامل کریں
تبصرہ (اختیاری)
کہانیوں کے لیے منسلک ٹیلی گرام اکاؤنٹ درکار ہے۔
مواد دستیاب نہیں۔
روکیں
اگلی
پچھلی
یہ چیٹ لوڈ نہیں ہو سکی۔
""",
    'hi': """
1 कहानी
{count} कहानियाँ
{count} नई
{count} व्यू
{count} मिनट पहले
{count} घंटे पहले
अभी
आपकी कहानियाँ
देखी गई
छिपी कहानियाँ
कोई सक्रिय कहानी नहीं।
कोई छिपी कहानी नहीं।
कहानियाँ छिपाएँ
कहानियाँ दिखाएँ
{name} की कहानियाँ छिपाएँ? आप उन्हें छिपी कहानियों में फिर से देख सकते हैं।
कहानियाँ छिपा दी गईं।
कहानियाँ फिर से दिख रही हैं।
प्रतिक्रिया दें
प्रतिक्रिया हटाएँ
प्रतिक्रिया भेजी गई।
प्रतिक्रिया हटाई गई।
आपने {emoji} से प्रतिक्रिया दी
{name} की कहानी का जवाब दें
निजी जवाब दें…
शेयर करें
कहानी शेयर करें
कहानी शेयर की गई।
लिंक कॉपी किया गया।
देखें
दर्शक
अभी तक किसी ने यह कहानी नहीं देखी।
{views} व्यू · {reactions} प्रतिक्रियाएँ · {forwards} शेयर
प्रतिक्रियाएँ और व्यू
प्रकाशित
प्रोफ़ाइल पर रखें
आपकी प्रोफ़ाइल पर रखी गई।
आपकी प्रोफ़ाइल से हटाई गई।
कहानी हटाएँ
यह कहानी सभी के लिए हटाएँ?
कहानी हटा दी गई।
रिपोर्ट करें
रिपोर्ट भेजी गई। धन्यवाद।
Telegram के लिए टिप्पणी जोड़ें
टिप्पणी (वैकल्पिक)
कहानियों के लिए जुड़ा हुआ Telegram खाता चाहिए।
सामग्री उपलब्ध नहीं है।
रोकें
अगली
पिछली
यह चैट लोड नहीं हो सकी।
""",
    'bn': """
১টি গল্প
{count}টি গল্প
{count}টি নতুন
{count} বার দেখা হয়েছে
{count} মিনিট আগে
{count} ঘণ্টা আগে
এইমাত্র
আপনার গল্প
দেখা হয়েছে
লুকানো গল্প
কোনো সক্রিয় গল্প নেই।
কোনো লুকানো গল্প নেই।
গল্প লুকান
গল্প দেখান
{name}-এর গল্প লুকাবেন? লুকানো গল্পে আবার দেখতে পারবেন।
গল্প লুকানো হয়েছে।
গল্প আবার দেখা যাচ্ছে।
প্রতিক্রিয়া দিন
প্রতিক্রিয়া সরান
প্রতিক্রিয়া পাঠানো হয়েছে।
প্রতিক্রিয়া সরানো হয়েছে।
আপনি {emoji} দিয়ে প্রতিক্রিয়া দিয়েছেন
{name}-এর গল্পের উত্তর দিন
ব্যক্তিগতভাবে উত্তর দিন…
শেয়ার করুন
গল্প শেয়ার করুন
গল্প শেয়ার করা হয়েছে।
লিঙ্ক কপি করা হয়েছে।
দেখুন
দর্শক
এখনও কেউ এই গল্প দেখেনি।
{views} বার দেখা · {reactions}টি প্রতিক্রিয়া · {forwards} বার শেয়ার
প্রতিক্রিয়া ও দেখা
প্রকাশিত
প্রোফাইলে রাখুন
আপনার প্রোফাইলে রাখা হয়েছে।
আপনার প্রোফাইল থেকে সরানো হয়েছে।
গল্প মুছুন
সবার জন্য এই গল্প মুছবেন?
গল্প মুছে ফেলা হয়েছে।
রিপোর্ট করুন
রিপোর্ট পাঠানো হয়েছে। ধন্যবাদ।
Telegram-এর জন্য একটি মন্তব্য যোগ করুন
মন্তব্য (ঐচ্ছিক)
গল্পের জন্য সংযুক্ত Telegram অ্যাকাউন্ট প্রয়োজন।
বিষয়বস্তু উপলভ্য নয়।
থামান
পরবর্তী
পূর্ববর্তী
এই চ্যাট লোড করা যায়নি।
""",
    'th': """
1 เรื่องราว
{count} เรื่องราว
ใหม่ {count}
ดู {count} ครั้ง
{count} นาทีที่แล้ว
{count} ชม. ที่แล้ว
เมื่อสักครู่
เรื่องราวของคุณ
ดูแล้ว
เรื่องราวที่ซ่อนไว้
ไม่มีเรื่องราวที่ใช้งานอยู่
ไม่มีเรื่องราวที่ซ่อนไว้
ซ่อนเรื่องราว
แสดงเรื่องราว
ซ่อนเรื่องราวของ {name} หรือไม่ คุณดูได้อีกครั้งในเรื่องราวที่ซ่อนไว้
ซ่อนเรื่องราวแล้ว
แสดงเรื่องราวอีกครั้งแล้ว
แสดงความรู้สึก
ลบความรู้สึก
ส่งความรู้สึกแล้ว
ลบความรู้สึกแล้ว
คุณแสดงความรู้สึก {emoji}
ตอบกลับเรื่องราวของ {name}
ตอบกลับแบบส่วนตัว…
แชร์
แชร์เรื่องราว
แชร์เรื่องราวแล้ว
คัดลอกลิงก์แล้ว
ดู
ผู้ชม
ยังไม่มีใครดูเรื่องราวนี้
ดู {views} ครั้ง · ความรู้สึก {reactions} · แชร์ {forwards} ครั้ง
ความรู้สึกและการดู
โพสต์เมื่อ
เก็บไว้ในโปรไฟล์
เก็บไว้ในโปรไฟล์ของคุณแล้ว
นำออกจากโปรไฟล์ของคุณแล้ว
ลบเรื่องราว
ลบเรื่องราวนี้สำหรับทุกคนหรือไม่
ลบเรื่องราวแล้ว
รายงาน
ส่งรายงานแล้ว ขอบคุณ
เพิ่มความคิดเห็นสำหรับ Telegram
ความคิดเห็น (ไม่บังคับ)
เรื่องราวต้องใช้บัญชี Telegram ที่เชื่อมต่ออยู่
เนื้อหาไม่พร้อมใช้งาน
หยุดชั่วคราว
ถัดไป
ก่อนหน้า
โหลดแชตนี้ไม่ได้
""",
    'vi': """
1 truyện
{count} truyện
{count} mới
{count} lượt xem
{count} phút trước
{count} giờ trước
vừa xong
Truyện của bạn
Đã xem
Truyện đã ẩn
Không có truyện nào đang hoạt động.
Không có truyện nào bị ẩn.
Ẩn truyện
Hiện truyện
Ẩn truyện của {name}? Bạn có thể xem lại trong Truyện đã ẩn.
Đã ẩn truyện.
Truyện đã hiện lại.
Bày tỏ cảm xúc
Gỡ cảm xúc
Đã gửi cảm xúc.
Đã gỡ cảm xúc.
Bạn đã bày tỏ {emoji}
Trả lời truyện của {name}
Trả lời riêng…
Chia sẻ
Chia sẻ truyện
Đã chia sẻ truyện.
Đã sao chép liên kết.
Xem
Người xem
Chưa có ai xem truyện này.
{views} lượt xem · {reactions} cảm xúc · {forwards} lượt chia sẻ
Cảm xúc và lượt xem
Đã đăng
Giữ trên hồ sơ
Đã giữ trên hồ sơ của bạn.
Đã gỡ khỏi hồ sơ của bạn.
Xóa truyện
Xóa truyện này với mọi người?
Đã xóa truyện.
Báo cáo
Đã gửi báo cáo. Cảm ơn bạn.
Thêm nhận xét cho Telegram
Nhận xét (không bắt buộc)
Truyện cần một tài khoản Telegram đã kết nối.
Nội dung không khả dụng.
Tạm dừng
Tiếp
Trước
Không thể tải cuộc trò chuyện này.
""",
    'fil': """
1 kwento
{count} na kwento
{count} bago
{count} view
{count} min ang nakalipas
{count} oras ang nakalipas
ngayon lang
Mga kwento mo
Nakita
Mga nakatagong kwento
Walang aktibong kwento.
Walang nakatagong kwento.
Itago ang mga kwento
Ipakita ang mga kwento
Itago ang mga kwento ni {name}? Makikita mo ulit ang mga ito sa Mga nakatagong kwento.
Naitago ang mga kwento.
Ipinapakita ulit ang mga kwento.
Mag-react
Alisin ang reaction
Naipadala ang reaction.
Naalis ang reaction.
Nag-react ka ng {emoji}
Sumagot sa kwento ni {name}
Sumagot nang pribado…
Ibahagi
Ibahagi ang kwento
Naibahagi ang kwento.
Nakopya ang link.
Tingnan
Mga nanood
Wala pang nakakita sa kwentong ito.
{views} view · {reactions} reaction · {forwards} pagbabahagi
Mga reaction at view
Na-post
Panatilihin sa profile
Pinanatili sa iyong profile.
Inalis sa iyong profile.
Burahin ang kwento
Burahin ang kwentong ito para sa lahat?
Nabura ang kwento.
Iulat
Naipadala ang ulat. Salamat.
Magdagdag ng komento para sa Telegram
Komento (opsyonal)
Kailangan ng mga kwento ng nakakonektang Telegram account.
Hindi available ang nilalaman.
I-pause
Susunod
Nakaraan
Hindi ma-load ang chat na ito.
""",
    'zh-Hans': """
1 条动态
{count} 条动态
{count} 条新动态
{count} 次观看
{count} 分钟前
{count} 小时前
刚刚
你的动态
观看时间
已隐藏的动态
没有正在显示的动态。
没有已隐藏的动态。
隐藏动态
显示动态
要隐藏 {name} 的动态吗？你可以在“已隐藏的动态”中再次查看。
已隐藏动态。
动态已重新显示。
回应
移除回应
回应已发送。
回应已移除。
你的回应：{emoji}
回复 {name} 的动态
私下回复…
分享
分享动态
动态已分享。
链接已复制。
查看
观看者
还没有人看过这条动态。
{views} 次观看 · {reactions} 个回应 · {forwards} 次分享
回应和观看
发布时间
保留在个人资料中
已保留在你的个人资料中。
已从你的个人资料中移除。
删除动态
要为所有人删除这条动态吗？
动态已删除。
举报
举报已发送。谢谢。
为 Telegram 添加备注
备注（可选）
动态需要已连接的 Telegram 账号。
内容不可用。
暂停
下一个
上一个
无法加载此聊天。
""",
    'ja': """
ストーリー1件
ストーリー{count}件
新着{count}件
{count}回表示
{count}分前
{count}時間前
たった今
自分のストーリー
閲覧日時
非表示のストーリー
公開中のストーリーはありません。
非表示のストーリーはありません。
ストーリーを非表示
ストーリーを表示
{name}のストーリーを非表示にしますか？「非表示のストーリー」で再び見られます。
ストーリーを非表示にしました。
ストーリーを再表示しました。
リアクション
リアクションを取り消す
リアクションを送信しました。
リアクションを取り消しました。
{emoji}でリアクションしました
{name}のストーリーに返信
非公開で返信…
共有
ストーリーを共有
ストーリーを共有しました。
リンクをコピーしました。
表示
閲覧者
このストーリーはまだ誰も見ていません。
{views}回表示 · リアクション{reactions}件 · 共有{forwards}回
リアクションと表示回数
投稿日時
プロフィールに残す
プロフィールに残しました。
プロフィールから外しました。
ストーリーを削除
このストーリーを全員に対して削除しますか？
ストーリーを削除しました。
報告
報告を送信しました。ありがとうございます。
Telegram へのコメントを追加
コメント（任意）
ストーリーには接続済みの Telegram アカウントが必要です。
コンテンツを利用できません。
一時停止
次へ
前へ
このチャットを読み込めませんでした。
""",
    'ko': """
스토리 1개
스토리 {count}개
새 스토리 {count}개
조회 {count}회
{count}분 전
{count}시간 전
방금
내 스토리
본 시간
숨긴 스토리
활성 스토리가 없습니다.
숨긴 스토리가 없습니다.
스토리 숨기기
스토리 보이기
{name}님의 스토리를 숨길까요? 숨긴 스토리에서 다시 볼 수 있습니다.
스토리를 숨겼습니다.
스토리가 다시 표시됩니다.
반응
반응 취소
반응을 보냈습니다.
반응을 취소했습니다.
{emoji}(으)로 반응함
{name}님의 스토리에 답장
비공개로 답장…
공유
스토리 공유
스토리를 공유했습니다.
링크를 복사했습니다.
보기
본 사람
아직 아무도 이 스토리를 보지 않았습니다.
조회 {views}회 · 반응 {reactions}개 · 공유 {forwards}회
반응 및 조회수
게시 시간
프로필에 유지
프로필에 유지됩니다.
프로필에서 제거했습니다.
스토리 삭제
모든 사람에게서 이 스토리를 삭제할까요?
스토리를 삭제했습니다.
신고
신고를 보냈습니다. 감사합니다.
Telegram에 보낼 의견 추가
의견(선택 사항)
스토리를 사용하려면 연결된 Telegram 계정이 필요합니다.
콘텐츠를 사용할 수 없습니다.
일시정지
다음
이전
이 채팅을 불러올 수 없습니다.
""",
}

ROWS = {language: tuple(text.strip('\n').split('\n')) for language, text in _TEXT.items()}
ROWS['ca-valencia'] = tuple(row.replace('aquesta', 'esta').replace('aquest', 'este').replace('teves', 'teues')
                            .replace('Comparteix', 'Compartix') for row in ROWS['ca'])
ROWS['es-x-andaluz'] = ROWS['es-x-chileno'] = ROWS['es']
for _language, _row in ROWS.items():
    assert len(_row) == len(KEYS), _language

# Languages whose desktop catalogue is an on-demand JSON pack (tg_ascii/locales/<code>.json).
PACK_LANGUAGES = ('ar', 'be', 'bn', 'es-x-andaluz', 'es-x-chileno', 'fi', 'fil', 'fr', 'he', 'hi', 'nb', 'nl',
                  'ro', 'sv', 'th', 'ur', 'vi')


def values(language):
    return dict(zip(KEYS, ROWS[language], strict=True))


def pack_values():
    return {code: values(code) for code in PACK_LANGUAGES}


def extend(catalogues):
    """Desktop: add the entries to the built-in catalogues (plain dicts)."""
    for language, catalogue in catalogues.items():
        if isinstance(catalogue, dict) and language in ROWS:
            for key, value in values(language).items():
                catalogue.setdefault(key, value)


def install(catalogues):
    """Mobile: like ``extend``, layering a map over catalogues that are read-only."""
    from collections import ChainMap
    for language in ROWS:
        existing = catalogues.get(language)
        if isinstance(existing, dict):
            for key, value in values(language).items():
                existing.setdefault(key, value)
        elif existing is None:
            catalogues[language] = values(language)
        else:
            catalogues[language] = ChainMap(existing, values(language))
