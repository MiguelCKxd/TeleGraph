"""4.1: your account as Telegram's «Edit profile» shows it, and its Premium «Profile» and «Name» styles.

Point 15: name, bio (and who sees it), birthday (and who sees it), number, username, profile colour, personal
channel, chat automation, «Change photo» (a picture, «Use an emoji» or «Remove photo»).
Point 16: the profile and name colours with their background icons, and the collectible gifts that carry a style.
What the account cannot use (without Premium, say) comes back from Telegram as its own error, as in Telegram.
"""
import asyncio

# Who sees the bio and the birthday: the three choices of Telegram's privacy screens; «Custom» when the rules
# hold exceptions this screen does not show (they are kept when the base changes, as save_privacy does).
PROFILE_PRIVACY = {'about': 'Bio', 'birthday': 'Birthday'}
PRIVACY_BASES = ('Everyone', 'Contacts only', 'Nobody')

# «Use an emoji»: the gradients Telegram offers behind an emoji profile photo (four colours, as the
# freeform backgrounds; VideoSizeEmojiMarkup.background_colors).
EMOJI_BACKGROUNDS = (
    ('#5a7fff', '#2ca0f2', '#4dff89', '#6bfceb'),
    ('#ff011d', '#ff530d', '#fe64dc', '#ffdc61'),
    ('#fe64dc', '#ff6847', '#ffdd02', '#ffae10'),
    ('#84ec00', '#00b7c2', '#00c217', '#ffe600'),
    ('#86b0ff', '#35ffcf', '#69ffff', '#76deff'),
    ('#fae100', '#ff54ee', '#fc2b78', '#ff52d9'),
    ('#73a4ff', '#5f55ff', '#ff49f8', '#ec76ff'),
    ('#3a3a3c', '#636366', '#48484a', '#2c2c2e'),
)

GIFT_PAGE = 60
# 4.3: the emoji pickers (profile photo, background icons) list Telegram's own set and then every custom emoji pack of
# the account, as Telegram does. The caps keep a very large collection within what the sticker store remembers.
EMOJI_CHOICE_LIMIT = 2000
EMOJI_PACK_LOADS = 4


def _hex(value):
    return '#%06x' % (int(value) & 0xFFFFFF)


def _colour(value):
    """'#rrggbb' → int, or ValueError."""
    text = str(value).strip().lstrip('#')
    if len(text) != 6:
        raise ValueError('Invalid colour')
    return int(text, 16)


def _privacy_base(rules):
    """The base rule of a privacy setting, «Custom» when it also has exceptions."""
    names = [type(rule).__name__ for rule in rules or ()]
    base = ('Everyone' if 'PrivacyValueAllowAll' in names else 'Contacts only' if 'PrivacyValueAllowContacts' in names
            else 'Nobody')
    extra = [name for name in names if name not in ('PrivacyValueAllowAll', 'PrivacyValueAllowContacts', 'PrivacyValueDisallowAll')]
    return {'base': base, 'exceptions': bool(extra)}


def _style(color):
    """A PeerColor (or a collectible's) as {color, background_emoji_id, collectible}."""
    if color is None:
        return {'color': None, 'background_emoji_id': None, 'collectible': None}
    collectible = getattr(color, 'collectible_id', None)
    emoji = getattr(color, 'background_emoji_id', None)
    return {'color': getattr(color, 'color', None), 'background_emoji_id': str(emoji) if emoji else None,
            'collectible': str(collectible) if collectible else None,
            'colors': [_hex(value) for value in getattr(color, 'colors', None) or []] if collectible else None}


class AccountEditor:
    """The Core's «Edit profile» and «Profile / Name» style calls."""

    async def _full_me(self):
        from telethon import functions, types
        result = await asyncio.wait_for(self.backend.client(functions.users.GetFullUserRequest(types.InputUserSelf())), 30)
        me = next((user for user in result.users if getattr(user, 'is_self', False)), result.users[0] if result.users else None)
        return result, me

    async def api_account_details(self, account=None):
        """Everything «Edit profile» shows, read again each time the screen opens."""
        from telethon import functions, errors, utils
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        result, me = await self._full_me()
        full = result.full_user
        birthday = getattr(full, 'birthday', None)
        channel = None
        if getattr(full, 'personal_channel_id', None):
            peer = next((chat for chat in result.chats if chat.id == full.personal_channel_id), None)
            channel = {'id': str(utils.get_peer_id(peer)) if peer is not None else str(-1000000000000 - full.personal_channel_id),
                       'name': self.text(getattr(peer, 'title', '') or '')}
        privacy = {}
        for key, label in PROFILE_PRIVACY.items():
            try:
                privacy[key] = _privacy_base((await asyncio.wait_for(backend.privacy(label), 20)).rules)
            except (errors.RPCError, asyncio.TimeoutError, ConnectionError, OSError):
                privacy[key] = None
        automation = None
        try:
            bots = await asyncio.wait_for(backend.client(functions.account.GetConnectedBotsRequest()), 20)
            connected = (getattr(bots, 'connected_bots', None) or [None])[0]
            if connected is not None:
                bot = next((user for user in bots.users if user.id == connected.bot_id), None)
                automation = {'id': str(connected.bot_id), 'name': self.text(utils.get_display_name(bot)) if bot else '',
                              'username': getattr(bot, 'username', '') or ''}
        except (errors.RPCError, asyncio.TimeoutError, ConnectionError, OSError):
            automation = None
        photo = getattr(full, 'profile_photo', None)
        self.check_backend_context(owner, backend)
        return {
            'first': getattr(me, 'first_name', '') or '', 'last': getattr(me, 'last_name', '') or '',
            'about': getattr(full, 'about', '') or '', 'username': getattr(me, 'username', '') or
            next((item.username for item in getattr(me, 'usernames', None) or () if getattr(item, 'active', False)), ''),
            'phone': getattr(me, 'phone', '') or '', 'premium': bool(getattr(me, 'premium', False)),
            'birthday': {'day': birthday.day, 'month': birthday.month, 'year': getattr(birthday, 'year', None)}
            if birthday is not None else None,
            'personal_channel': channel, 'automation': automation, 'privacy': privacy,
            'photo': bool(photo is not None and getattr(photo, 'id', None)),
            'name_style': _style(getattr(me, 'color', None)), 'profile_style': _style(getattr(me, 'profile_color', None)),
        }

    async def api_save_account(self, first, last, about, username, account=None):
        """The name, bio and username of «Edit profile», saved together (its ✓)."""
        self.check_active_account(account)
        await self.api_save_my_profile(str(first), str(last), str(about), str(username))
        return await self.api_account_details(account)

    async def api_set_birthday(self, day=None, month=None, year=None, account=None):
        from tg_ascii.profile_customization import set_native
        self.check_active_account(account)
        value = None if day is None else {'day': int(day), 'month': int(month), 'year': int(year) if year else None}
        await asyncio.wait_for(set_native(self.backend, 'birthday', value), 30)
        return await self.api_account_details(account)

    async def api_set_profile_privacy(self, field, base, account=None):
        """Who sees the bio or the birthday; its exceptions stay."""
        self.check_active_account(account)
        if field not in PROFILE_PRIVACY or base not in PRIVACY_BASES:
            raise ValueError('Invalid privacy setting')
        label = PROFILE_PRIVACY[field]
        snapshot = await asyncio.wait_for(self.backend.privacy(label), 20)
        await asyncio.wait_for(self.backend.save_privacy(label, base, snapshot), 30)
        return await self.api_account_details(account)

    async def api_my_channels(self, account=None):
        """The public channels you own that can be your personal channel."""
        from telethon import functions, utils
        self.check_active_account(account)
        result = await asyncio.wait_for(self.backend.client(functions.channels.GetAdminedPublicChannelsRequest(for_personal=True)), 30)
        return [{'id': str(utils.get_peer_id(chat)), 'name': self.text(getattr(chat, 'title', '') or ''),
                 'username': getattr(chat, 'username', '') or ''} for chat in getattr(result, 'chats', ()) or ()]

    async def api_set_personal_channel(self, peer=None, account=None):
        from tg_ascii.profile_customization import set_native
        self.check_active_account(account)
        await asyncio.wait_for(set_native(self.backend, 'personal_channel', int(peer) if peer else None), 30)
        return await self.api_account_details(account)

    async def api_set_automation(self, username=None, account=None):
        """«Chat automation»: a bot that replies on your behalf (Telegram Business), or none."""
        from telethon import functions, types, utils
        self.check_active_account(account)
        client = self.backend.client
        if username:
            bot = await asyncio.wait_for(client.get_entity(str(username).strip().lstrip('@')), 20)
            if not getattr(bot, 'bot', False):
                raise ValueError('Choose a bot')
            request = functions.account.UpdateConnectedBotRequest(
                bot=utils.get_input_user(bot),
                recipients=types.InputBusinessBotRecipients(existing_chats=True, new_chats=True, contacts=True,
                                                            non_contacts=True, exclude_selected=True),
                rights=types.BusinessBotRights(reply=True, read_messages=True))
        else:
            current = await asyncio.wait_for(client(functions.account.GetConnectedBotsRequest()), 20)
            connected = (getattr(current, 'connected_bots', None) or [None])[0]
            if connected is None:
                return await self.api_account_details(account)
            bot = next(user for user in current.users if user.id == connected.bot_id)
            request = functions.account.UpdateConnectedBotRequest(bot=utils.get_input_user(bot), deleted=True,
                                                                  recipients=types.InputBusinessBotRecipients())
        await asyncio.wait_for(client(request), 30)
        return await self.api_account_details(account)

    # -- «Change photo» ---------------------------------------------------------------------------------
    async def api_set_my_photo(self, key, account=None):
        """A picture from the library or the camera (staged by /upload) as your profile photo."""
        from telethon import functions
        self.check_active_account(account)
        source = self.staged(key)
        try:
            if source.stat().st_size > 10 * 1024 * 1024:
                raise ValueError('Choose a smaller image')
            client = self.backend.client
            uploaded = await asyncio.wait_for(client.upload_file(str(source)), 120)
            await asyncio.wait_for(client(functions.photos.UploadProfilePhotoRequest(file=uploaded)), 60)
        finally:
            source.unlink(missing_ok=True)
        self._account_photo_changed()
        return await self.api_account_details(account)

    async def api_emoji_photo_options(self):
        """«Use an emoji»: its backgrounds; the emoji come from api_emoji_photo_emoji."""
        return {'backgrounds': [list(colours) for colours in EMOJI_BACKGROUNDS]}

    async def api_emoji_photo_emoji(self, account=None):
        """The emoji Telegram suggests for a profile photo, as documents /sticker can draw."""
        from telethon import functions
        self.check_active_account(account)
        result = await asyncio.wait_for(self.backend.client(functions.account.GetDefaultProfilePhotoEmojisRequest(hash=0)), 30)
        return await self._emoji_choices(list(getattr(result, 'document_id', None) or []))

    async def api_set_emoji_photo(self, emoji, background, sticker=False, account=None):
        """An emoji or a sticker over one of the gradients, as Telegram's «Use an emoji» and its «Stickers» tab.
        A sticker goes with the pack it belongs to (VideoSizeStickerMarkup): one that is in no pack cannot be used.
        Telegram has no such markup for gifts, so they are not offered."""
        from telethon import functions, types
        self.check_active_account(account)
        colours = [_colour(value) for value in list(background)[:4]]
        if not colours:
            raise ValueError('Choose a background')
        if sticker:
            document = self.__dict__.get('sticker_store', {}).get(int(emoji))
            if document is None:
                raise LookupError('sticker')
            pack = next((attribute.stickerset for attribute in getattr(document, 'attributes', None) or ()
                         if isinstance(attribute, types.DocumentAttributeSticker)), None)
            if pack is None or isinstance(pack, types.InputStickerSetEmpty):
                raise ValueError('This sticker cannot be used as a profile photo')
            markup = types.VideoSizeStickerMarkup(stickerset=pack, sticker_id=document.id, background_colors=colours)
        else:
            markup = types.VideoSizeEmojiMarkup(emoji_id=int(emoji), background_colors=colours)
        await asyncio.wait_for(self.backend.client(functions.photos.UploadProfilePhotoRequest(video_emoji_markup=markup)), 60)
        self._account_photo_changed()
        return await self.api_account_details(account)

    async def api_delete_my_photo(self, account=None):
        from telethon import functions, types
        self.check_active_account(account)
        result, _ = await self._full_me()
        photo = getattr(result.full_user, 'profile_photo', None)
        if photo is not None and getattr(photo, 'id', None):
            await asyncio.wait_for(self.backend.client(functions.photos.DeletePhotosRequest(
                [types.InputPhoto(photo.id, photo.access_hash, photo.file_reference)])), 30)
            self._account_photo_changed()
        return await self.api_account_details(account)

    def _account_photo_changed(self):
        """The accounts list and the tab bar draw the new photo."""
        refresh = getattr(getattr(self, 'accounts', None), 'refresh_account', None)
        if refresh is not None:
            self.loop.create_task(refresh())
        self.emit('accounts', self.account_list())

    # -- «Profile» and «Name» -----------------------------------------------------------------------------
    async def api_set_style(self, field, color=None, background_emoji=None, collectible=None, account=None):
        """A colour with its background icons, or a collectible gift's style, or none (reset)."""
        from telethon import functions, types
        self.check_active_account(account)
        if field not in ('name_color', 'profile_color'):
            raise ValueError(field)
        if collectible:
            value = types.InputPeerColorCollectible(collectible_id=int(collectible))
        elif color is None and not background_emoji:
            value = None
        else:
            value = types.PeerColor(color=int(color) if color is not None else None,
                                    background_emoji_id=int(background_emoji) if background_emoji else None)
        result = await asyncio.wait_for(self.backend.client(
            functions.account.UpdateColorRequest(for_profile=field == 'profile_color', color=value)), 30)
        if result is False:
            raise ValueError('Telegram did not accept the profile change.')
        return await self.api_account_details(account)

    async def api_style_gifts(self, account=None):
        """«Use a gift»: your collectible gifts that carry a style (StarGiftUnique.peer_color)."""
        from telethon import functions, types, errors
        self.check_active_account(account)
        try:
            result = await asyncio.wait_for(self.backend.client(functions.payments.GetSavedStarGiftsRequest(
                peer=types.InputPeerSelf(), offset='', limit=GIFT_PAGE, exclude_unlimited=True, peer_color_available=True)), 30)
        except errors.RPCError:
            return []
        gifts = []
        for saved in getattr(result, 'gifts', ()) or ():
            gift = getattr(saved, 'gift', None)
            color = getattr(gift, 'peer_color', None)
            if not isinstance(gift, types.StarGiftUnique) or color is None:
                continue
            model = next((attribute for attribute in gift.attributes if isinstance(attribute, types.StarGiftAttributeModel)), None)
            document = getattr(model, 'document', None)
            emoji = self.remember_documents([document])[0]['id'] if document is not None else None
            gifts.append({'id': str(gift.id), 'title': self.text(gift.title), 'num': gift.num, 'emoji': emoji,
                          'colors': [_hex(value) for value in getattr(color, 'colors', None) or []],
                          'background_emoji_id': str(color.background_emoji_id) if getattr(color, 'background_emoji_id', None) else None})
        return gifts

    async def api_style_icons(self, account=None):
        """«Add icons»: the custom emoji Telegram offers as background icons of a profile or of replies."""
        from telethon import functions
        self.check_active_account(account)
        result = await asyncio.wait_for(self.backend.client(functions.account.GetDefaultBackgroundEmojisRequest(hash=0)), 30)
        return await self._emoji_choices(list(getattr(result, 'document_id', None) or []))

    async def _emoji_choices(self, ids):
        """Telegram's suggested emoji first, then those of every custom emoji pack the account has added, without
        repeats (4.3: before, only the suggested ones were offered). A pack that cannot be read is left out."""
        from telethon import errors
        ids = ids[:EMOJI_CHOICE_LIMIT]
        documents = list(await asyncio.wait_for(self.backend.custom_emoji_documents(ids), 30)) if ids else []
        packs_of = getattr(self.backend, 'sticker_packs', None)
        if packs_of is None:
            return self.remember_documents(documents)
        failures = (asyncio.TimeoutError, ConnectionError, OSError, errors.RPCError)
        try:
            packs = list(await asyncio.wait_for(packs_of(True), 30))
        except failures:
            packs = []
        gate = asyncio.Semaphore(EMOJI_PACK_LOADS)

        async def pack_documents(pack):
            async with gate:
                try:
                    return list(await asyncio.wait_for(self.backend.sticker_documents(pack), 30))
                except failures:
                    return []
        seen = {getattr(document, 'id', None) for document in documents}
        for found in await asyncio.gather(*(pack_documents(pack) for pack in packs)):
            for document in found:
                if len(documents) >= EMOJI_CHOICE_LIMIT:
                    break
                if getattr(document, 'id', None) not in seen:
                    seen.add(document.id)
                    documents.append(document)
        return self.remember_documents(documents)
