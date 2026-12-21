"""Account-scoped chat backgrounds and opt-in Telegram wallpaper operations."""
import asyncio
import copy
import gzip
import hashlib
import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from tg_ascii.i18n import tr
from tg_ascii.preferences import write_json

from .customization_sync import ChatThemes

COLOR_FIELDS = ('background_color', 'second_background_color', 'third_background_color', 'fourth_background_color')


def wallpaper_options(options, original=None):
    from telethon import types
    settings = copy.copy(original) if original is not None else types.WallPaperSettings()
    if 'colors' in options:
        colors = options['colors']
        if not isinstance(colors, list) or not 1 <= len(colors) <= 4 or not all(
                isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color) for color in colors):
            raise ValueError('Invalid wallpaper colors')
        for index, field in enumerate(COLOR_FIELDS):
            setattr(settings, field, int(colors[index][1:], 16) if index < len(colors) else None)
    for name in ('blur', 'motion'):
        if name in options:
            setattr(settings, name, bool(options[name]))
    if settings.second_background_color is not None:
        settings.rotation = int(options.get('rotation', settings.rotation or 0)) % 360
    else:
        settings.rotation = None
    if 'intensity' in options:
        settings.intensity = max(-100, min(100, int(options['intensity'])))
    if 'dimming' in options and 'intensity' not in options:
        settings.intensity = max(0, min(100, int(options['dimming'])))
    extra = options.get('pattern_colors')
    if extra:
        if not isinstance(extra,list) or len(extra)>4 or not all(isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in extra):
            raise ValueError('Invalid pattern colors')
        # A local drawing hint. The Telegram TL serializer writes only its declared fields.
        settings._pattern_colors = tuple(int(v[1:],16) for v in extra)
    return settings


def cloud_identity(record,settings):
    return hashlib.sha256(f"531/{record.id}/{getattr(getattr(record,'document',None),'id','')}/".encode()+bytes(settings)).hexdigest()


def image_dimming(settings):
    return max(0,min(100,int(getattr(settings,'intensity',0) or 0)))


def telegram_wallpaper_link(wallpaper, settings):
    """Create the official preview link using the settings applied to this background."""
    slug = getattr(wallpaper, 'slug', None)
    if slug and not re.fullmatch(r'[A-Za-z0-9_-]+', slug):
        return None
    colors = [f'{color & 0xffffff:06x}' for key in COLOR_FIELDS
              if (color := getattr(settings, key)) is not None]
    fill = ('-' if len(colors) == 2 else '~').join(colors)
    pattern = bool(getattr(wallpaper, 'pattern', False))
    if not slug and not fill:
        return None
    query = {}
    if pattern:
        if not slug or not fill:
            return None
        query.update(intensity=settings.intensity if settings.intensity is not None else 50, bg_color=fill)
    if len(colors) == 2 and (pattern or not slug):
        query['rotation'] = settings.rotation or 0
    if slug:
        modes = []
        if not pattern and settings.blur:
            modes.append('blur')
        if settings.motion:
            modes.append('motion')
        if modes:
            query['mode'] = ' '.join(modes)
    suffix = '?' + urlencode(query) if query else ''
    return 'https://t.me/bg/' + (slug or fill) + suffix


def web_pattern(source, target, settings):
    """Draw compressed Telegram vector patterns natively in the WebView, using only path geometry."""
    with gzip.open(source, 'rb') as stream:
        data = stream.read(4 * 1024 * 1024 + 1)
    # Only UTF-8 is accepted: in UTF-16 or UTF-32 the declarations below would hide between zero
    # bytes, and ASCII text in those encodings is still valid UTF-8, so zero bytes are refused too.
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise ValueError('Unsupported pattern') from None
    declared = re.match(r'\ufeff?\s*<\?xml[^>]*?encoding\s*=\s*["\']([^"\']+)', text)
    if '\x00' in text or (declared and declared.group(1).lower().replace('-', '') != 'utf8'):
        raise ValueError('Unsupported pattern')
    if len(data) > 4 * 1024 * 1024 or re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b', data, re.I):
        raise ValueError('Unsupported pattern')
    source_svg = ET.fromstring(data)
    viewbox = source_svg.get('viewBox')
    if not viewbox:
        viewbox = '0 0 ' + source_svg.get('width', '512') + ' ' + source_svg.get('height', '512')
    if not re.fullmatch(r'[-+0-9.eE, ]{5,100}', viewbox):
        raise ValueError('Unsupported pattern dimensions')
    svg = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', viewBox=viewbox, preserveAspectRatio='xMidYMid slice')
    defs = ET.SubElement(svg, 'defs')
    colors = [getattr(settings, field) for field in COLOR_FIELDS if getattr(settings, field, None) is not None] or [0xd6e2d1]
    colors = [value & 0xffffff for value in colors]
    extra = getattr(settings,'_pattern_colors',())
    if extra:
        svg.set('data-pattern-colors',','.join(f'#{value:06x}' for value in extra))
    gradient = ET.SubElement(defs, 'linearGradient', id='gradient', x2='0', y2='1',
                             gradientTransform=f'rotate({settings.rotation or 0} .5 .5)')
    for index, color in enumerate(colors):
        ET.SubElement(gradient, 'stop', offset=str(index / max(1, len(colors) - 1)),
                      attrib={'stop-color': f'#{color:06x}'})
    from .pattern_colors import brightness, gradient as color_field
    intensity = 50 if settings.intensity is None else max(-100, min(100, settings.intensity))
    light = brightness(colors)

    def paint_gradient():
        if len(colors) < 3:
            return ET.SubElement(svg, 'rect', width='100%', height='100%', fill='url(#gradient)')
        # Only the small image produced here can be embedded. Never copy href or image from the input.
        import base64
        import io
        pixels = io.BytesIO()
        color_field(colors).save(pixels, format='PNG')
        return ET.SubElement(svg, 'image', width='100%', height='100%', preserveAspectRatio='none',
                             href='data:image/png;base64,' + base64.b64encode(pixels.getvalue()).decode('ascii'))

    if intensity < 0 and not extra:
        ET.SubElement(svg, 'rect', width='100%', height='100%', fill='black')
    else:
        paint_gradient()
    ink = 'white' if intensity < 0 else 'black'
    group = ET.SubElement(svg, 'g', fill=ink, opacity=str(abs(intensity) / 100))
    if intensity >= 0 and not extra:
        # Keep the native sign marker (fill=white means negative) independent of the web ink.
        filters = 'filter:invert(1);' if light <= .30 else ''
        blend = 'mix-blend-mode:soft-light' if light > .01 and not (colors == [0xffffff] and intensity == 100) else ''
        group.set('style', filters + blend)
    # Telegram's illustrated patterns export stroke-only paths via simple CSS classes.
    def paint_attributes(declarations):
        attributes = {}
        for prop, value in declarations:
            prop, value = prop.strip(), value.strip()
            if prop in ('stroke', 'fill') and re.fullmatch(r'none|black|white|#[a-fA-F0-9]{3,8}', value):
                attributes[prop] = 'none' if value == 'none' else ink
            elif prop in ('stroke-width', 'stroke-miterlimit') and re.fullmatch(r'\d{1,3}(?:\.\d+)?', value):
                attributes[prop] = value
            elif prop == 'stroke-linecap' and value in ('round', 'butt', 'square'):
                attributes[prop] = value
            elif prop == 'stroke-linejoin' and value in ('round', 'miter', 'bevel'):
                attributes[prop] = value
        return attributes

    classes = {}
    for style in source_svg.iter():
        if style.tag.split('}')[-1] == 'style' and style.text:
            for name, rules in re.findall(r'\.([A-Za-z_][\w-]*)\s*\{([^{}]+)\}', style.text):
                classes[name] = paint_attributes(rule.split(':', 1) for rule in rules.split(';') if ':' in rule)

    def geometry(node, parent):
        tag = node.tag.split('}')[-1]
        if tag not in ('svg', 'g', 'path'):
            return
        dest = ET.SubElement(parent, 'g') if tag == 'g' else parent
        if tag == 'path':
            d = node.get('d', '')
            if not re.fullmatch('[MmZzLlHhVvCcSsQqTtAaEe0-9+.,\\s-]+', d):
                return
            dest = ET.SubElement(parent, 'path', d=d)
            dest.attrib.update(paint_attributes(node.attrib.items()))
            for classname in node.get('class', '').split():
                dest.attrib.update(classes.get(classname, {}))
            if node.get('fill-rule') == 'evenodd':
                dest.set('fill-rule', 'evenodd')
        transform = node.get('transform', '')
        if transform and re.fullmatch(r'(?:(?:matrix|translate|scale|rotate|skewX|skewY)\([-+.0-9eE, ]+\)\s*)+', transform):
            dest.set('transform', transform)
        for child in node:
            geometry(child, dest)
    geometry(source_svg, group)
    if not group.findall('.//path'):
        raise ValueError('Unsupported pattern geometry')
    if extra:
        mask = ET.SubElement(defs,'mask',id='silhouette',style='mask-type:alpha')
        svg.remove(group)
        mask.append(group)
        foreground = ET.SubElement(svg,'g',mask='url(#silhouette)')
        colors = extra
        if len(extra)<3:
            custom = ET.SubElement(defs,'linearGradient',id='pigment',x2='0',y2='1',
                                   gradientTransform=f'rotate({settings.rotation or 0} .5 .5)')
            for index,value in enumerate(extra):
                ET.SubElement(custom,'stop',offset=str(index),attrib={'stop-color':f'#{value:06x}'})
            ET.SubElement(foreground,'rect',width='100%',height='100%',fill='url(#pigment)')
        else:
            layer=paint_gradient()
            svg.remove(layer)
            foreground.append(layer)
    elif intensity < 0:
        # Multiply the gradient by the opaque black field with the white silhouettes above it.
        paint_gradient().set('style', 'mix-blend-mode:multiply')
    ET.ElementTree(svg).write(target, encoding='utf-8')


GALLERY_PREVIEW = (180, 320)


def gallery_preview(record, source, destination, size=GALLERY_PREVIEW, *, quality=85):
    """4.1: a «Fondos de Telegram» entry as its small picture: the photo, or the colours with the pattern over them
    as Telegram draws it (a negative intensity is the dark way: the pattern shows the colours through black)."""
    from PIL import Image, ImageOps
    from tg_ascii.wallpaper_render import fill_image
    settings = getattr(record, 'settings', None)
    jpeg = {}
    if source and not getattr(record, 'pattern', False):
        with Image.open(source) as picture:
            image = ImageOps.fit(ImageOps.exif_transpose(picture).convert('RGB'), size)
    else:
        from .incoming_field import fill_comment
        from .pattern_colors import compose, gradient
        colors = [getattr(settings, key) for key in COLOR_FIELDS if getattr(settings, key, None) is not None] or [0xd6e2d1]
        jpeg['comment'] = fill_comment(colors, getattr(settings, 'rotation', None))
        image = gradient(colors).resize(size, Image.Resampling.BICUBIC) if len(colors) >= 3 else fill_image(settings, size)
        if source:
            with Image.open(source) as picture:
                if picture.width * picture.height > 30_000_000:
                    raise ValueError('Wallpaper is too large')
                drawing = ImageOps.fit(picture.convert('RGBA'), size)
            mask = drawing.getchannel('A')
            if mask.getextrema() == (255, 255):  # No transparency: the dark lines are the pattern.
                mask = ImageOps.invert(drawing.convert('L'))
            intensity = getattr(settings, 'intensity', None)
            intensity = 50 if intensity is None else max(-100, min(100, intensity))
            extra = getattr(settings,'_pattern_colors',())
            if extra:
                layer = wallpaper_options({'colors':[f'#{color:06x}' for color in extra], 'rotation':settings.rotation or 0})
                ink = gradient(extra).resize(size,Image.Resampling.BICUBIC) if len(extra)>2 else fill_image(layer,size)
                image = Image.composite(ink,image,mask.point(lambda x:round(x*abs(intensity)/100)))
            else:
                image = compose(image, mask, colors, intensity)
    if source and not getattr(record,'pattern',False) and image_dimming(settings):
        image = image.point(lambda x:round(x*(100-image_dimming(settings))/100))
    image.save(destination, format='JPEG', quality=quality, **jpeg)
    return Path(destination)


class ChatWallpapers(ChatThemes):
    def wallpaper_dir(self, account):
        folder = self.root / 'chat-wallpapers' / hashlib.sha256(account.encode()).hexdigest()
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        return folder

    def purge_chat_wallpapers(self, account):
        shutil.rmtree(self.wallpaper_dir(account), ignore_errors=True)
        self.__dict__.pop('_wallpaper_catalog', None)

    def chat_wallpapers(self, account):
        path = self.wallpaper_dir(account) / 'settings.json'
        try:
            result = json.loads(path.read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        return result if isinstance(result, dict) else {}

    def chat_wallpaper_file(self, account, name, preview=False):
        if self.account != account or not re.fullmatch(r'[a-f0-9]{32}\.(jpg|svg)', str(name)):
            return None
        folder = self.wallpaper_dir(account)
        path = (folder / "previews" if preview else folder) / name
        if preview and not path.is_file():
            # 4.1: the small pictures of «Fondos de Telegram» live apart, so editing a background never prunes them.
            path = folder / 'gallery' / name
        return path if path.is_file() else None

    async def api_wallpaper_gallery(self, account):
        self.check_active_account(account)
        from telethon import functions, types
        backend = self.backend
        from tg_ascii.sticker_search import cached
        result = await cached(backend,('wallpaper-gallery',getattr(backend,'_theme_version',0)),
                              lambda:backend.client(functions.account.GetWallPapersRequest(0)),ttl=120)
        self.check_active_account(account)
        records = [(str(item.id), item, bool(getattr(item, 'dark', False))) for item in result.wallpapers]
        # 4.1: the dark backgrounds too, as Telegram's chat themes give them for night and tinted mode.
        for index, item in enumerate(await self._dark_wallpapers(backend, [item for _, item, _ in records])):
            records.append((f'{item.id}-d{index}', item, True))
        self.check_active_account(account)
        self.check_backend_context(account,backend)
        names = {}
        # Older installations used -dN as a saved key. Preserve these aliases
        # and use stable per-look ids for the additional day & library entries.
        from telethon import errors
        async def library():
            return await backend.client(functions.account.GetThemesRequest(self._theme_format(),0))
        try:
            fmt = self._theme_format()
            saved = await cached(backend,('mobile-themes',fmt,getattr(backend,'_theme_version',0)),library,ttl=300)
            themes = list(getattr(saved,'themes',None) or [])
        except (errors.RPCError, ConnectionError, OSError, ValueError, TypeError, AttributeError):
            themes = []
        self.check_backend_context(account,backend)
        themes += list(getattr(backend,'_wallpaper_chat_themes',()))
        seen = {(self._wallpaper_look(item),dark):key for key,item,dark in records}
        for theme in themes:
            for variant in getattr(theme,'settings',None) or []:
                item = getattr(variant,'wallpaper',None)
                if not isinstance(item,(types.WallPaper,types.WallPaperNoFile)):
                    continue
                dark = isinstance(variant.base_theme,(types.BaseThemeNight,types.BaseThemeTinted))
                look = (self._wallpaper_look(item),dark)
                key = seen.get(look)
                if not key:
                    key = f'{item.id}-v'+hashlib.sha256(repr(look).encode()).hexdigest()[:16]
                    records.append((key,item,dark))
                    seen[look]=key
                if getattr(theme,'title',None):
                    names.setdefault(key,theme.title)
        self._wallpaper_catalog = (backend, {key: item for key, item, _ in records})
        return [dict(id=key, name=names.get(key) or getattr(item, 'slug', '') or str(item.id),
                     colors=[f'#{getattr(item.settings, field) & 0xffffff:06x}' for field in COLOR_FIELDS
                             if getattr(getattr(item, 'settings', None), field, None) is not None],
                     has_file=isinstance(item, types.WallPaper), pattern=bool(getattr(item, 'pattern', False)),
                     motion=bool(getattr(getattr(item, 'settings', None), 'motion', False)),
                     blur=bool(getattr(getattr(item, 'settings', None), 'blur', False)),
                     intensity=getattr(getattr(item, 'settings', None), 'intensity', None),
                     rotation=getattr(getattr(item, 'settings', None), 'rotation', None),
                     dimming=image_dimming(getattr(item,'settings',None)) if not getattr(item,'pattern',False) else 0,
                     dark=dark)
                for key, item, dark in records]

    @staticmethod
    def _wallpaper_look(item):
        settings = getattr(item, 'settings', None)
        return (getattr(item, 'id', None),
                tuple(getattr(settings, field, None) for field in COLOR_FIELDS + ('intensity', 'rotation','blur','motion')))

    async def _dark_wallpapers(self, backend, known):
        """4.1: the backgrounds of the night and tinted versions of Telegram's chat themes, each once and none
        already listed; nothing when Telegram does not give them."""
        from telethon import errors, functions, types
        try:
            from tg_ascii.sticker_search import cached
            result = await cached(backend,('wallpaper-theme-list',getattr(backend,'_theme_version',0)),
                                  lambda:backend.client(functions.account.GetChatThemesRequest(0)),ttl=300)
            backend._wallpaper_chat_themes = tuple(getattr(result,'themes',None) or ())
        except (errors.RPCError, ConnectionError, OSError, ValueError, TypeError):
            return []
        seen = {self._wallpaper_look(item) for item in known}
        found = []
        for theme in getattr(result, 'themes', None) or []:
            for settings in getattr(theme, 'settings', None) or []:
                wallpaper = getattr(settings, 'wallpaper', None)
                if not isinstance(getattr(settings, 'base_theme', None), (types.BaseThemeNight, types.BaseThemeTinted)) \
                        or not isinstance(wallpaper, (types.WallPaper, types.WallPaperNoFile)):
                    continue
                look = self._wallpaper_look(wallpaper)
                if look not in seen:
                    seen.add(look)
                    found.append(wallpaper)
        return found

    async def api_wallpaper_preview(self, account, id):
        """4.1: a small picture of one «Fondos de Telegram» entry, drawn once and kept: its name for /chat-wallpaper
        (preview), or None when Telegram has no picture of it."""
        self.check_active_account(account)
        backend = self.backend
        owner, catalog = getattr(self, '_wallpaper_catalog', (None, {}))
        record = catalog.get(str(id)) if owner is backend else None
        if record is None:
            raise ValueError('Reopen the wallpaper gallery')
        identity = hashlib.sha256(b'531/' + repr(self._wallpaper_look(record)).encode()).hexdigest()[:32]
        folder = self.wallpaper_dir(account) / 'gallery'
        folder.mkdir(mode=0o700, exist_ok=True)
        name = identity + '.jpg'
        if (folder / name).is_file():
            return name
        with tempfile.TemporaryDirectory(dir=folder) as scratch:
            source = None
            document = getattr(record, 'document', None)
            if document is not None:
                try:
                    source = await backend.download_media(document, Path(scratch) / 'thumb', thumbnail=True)
                except (ValueError, OSError, ConnectionError):
                    source = None  # No small picture: a pattern shows its colours, a photo nothing.
                if source is None and not getattr(record, 'pattern', False):
                    return None
            self.check_active_account(account)
            target = Path(scratch) / name
            await asyncio.to_thread(gallery_preview, record, source, target)
            target.replace(folder / name)
        return name

    async def render_chat_wallpaper(self, backend, folder, wallpaper, settings, upload=None):
        from tg_ascii.wallpaper_render import render_wallpaper
        record = SimpleNamespace(settings=settings, document=True, pattern=False) if upload else copy.copy(wallpaper)
        record.settings = settings
        vector = False
        doc = getattr(record, 'document', None)
        if upload:
            source = upload
        elif doc:
            if getattr(doc, 'size', 0) > 12 * 1024 * 1024:
                raise ValueError('Wallpaper is too large')
            source = await backend.download_media(doc, folder / 'source')
            vector = getattr(doc, 'mime_type', '') == 'application/x-tgwallpattern'
        else:
            source = None
        target = folder / (uuid.uuid4().hex + ('.svg' if vector else '.jpg'))
        if vector:
            await asyncio.to_thread(web_pattern, source, target, settings)
        elif source and getattr(record, 'pattern', False):
            await asyncio.to_thread(gallery_preview, record, source, target, (900, 1200))
        else:
            if source and image_dimming(settings):
                def shade():
                    from PIL import Image,ImageOps,ImageFilter
                    with Image.open(source) as picture:
                        if picture.width*picture.height>30_000_000:
                            raise ValueError('Wallpaper is too large')
                        resized=ImageOps.fit(ImageOps.exif_transpose(picture).convert('RGB'),(900,1200))
                        if settings.blur:
                            resized=resized.filter(ImageFilter.BoxBlur(24))
                        shade_factor = (100-image_dimming(settings))/100
                        resized.point(lambda x:round(x*shade_factor)).save(target,format='JPEG',quality=90)
                await asyncio.to_thread(shade)
            elif not doc and not source:
                # Retain the original JPEG quality while saving the clean color stops.
                quality = 85 if getattr(settings, 'third_background_color', None) is not None else 90
                await asyncio.to_thread(gallery_preview, record, None, target, (900, 1200), quality=quality)
            else:
                await asyncio.to_thread(render_wallpaper, record, source, target)
        return target

    async def api_follow_chat_wallpapers(self, account, enabled):
        self.check_active_account(account)
        records = self.chat_wallpapers(account)
        records['_follow'] = bool(enabled)
        write_json(self.wallpaper_dir(account) / 'settings.json', records)
        appearance = self.appearance()
        self.emit('appearance', appearance)
        return appearance

    async def api_remote_chat_wallpaper(self, account, peer, themes=False):
        from telethon import functions, types
        from tg_ascii.peer_tools import is_secret_peer
        self.check_active_account(account)
        if is_secret_peer(int(peer)):
            return None
        records = self.chat_wallpapers(account)
        follow = records.get('_follow') or records.get(str(peer), {}).get('sync')
        if not (themes or follow):
            return None
        backend = self.backend
        before = self.saved_chat_themes(account).get(str(peer)) if themes else None
        entity = await backend.client.get_input_entity(int(peer))
        self.check_backend_context(account, backend)
        if isinstance(entity, types.InputPeerUser):
            full = (await backend.client(functions.users.GetFullUserRequest(entity))).full_user
        elif isinstance(entity, types.InputPeerChannel):
            full = (await backend.client(functions.channels.GetFullChannelRequest(entity))).full_chat
        elif themes and isinstance(entity, types.InputPeerChat):
            full = (await backend.client(functions.messages.GetFullChatRequest(entity.chat_id))).full_chat
        else:
            return None
        self.check_backend_context(account, backend)
        if themes:
            await self._receive_theme(account, backend, str(peer), full, before)
        wallpaper = getattr(full, 'wallpaper', None)
        if follow and wallpaper:
            current = self.chat_wallpapers(account).get(str(peer),{})
            if (current.get('options',{}).get('pattern_colors') and current.get('cloud_identity') ==
                    cloud_identity(wallpaper,wallpaper_options({},getattr(wallpaper,'settings',None)))
                    and self.chat_wallpaper_file(account,current.get('file'))):
                return dict(file=current['file'],motion=bool(current.get('motion')))
            return await self._remote_background(account, backend, wallpaper)

    async def _remote_background(self, account, backend, wallpaper):
        settings = wallpaper_options({}, getattr(wallpaper, 'settings', None))
        # Telegram refreshes a document's file_reference even if the artwork is unchanged.
        doc = getattr(wallpaper, 'document', None)
        identity = hashlib.sha256(f"531/{wallpaper.id}/{getattr(doc, 'id', '')}/".encode() + bytes(settings)).hexdigest()[:32]
        folder = self.wallpaper_dir(account)
        vector = getattr(getattr(wallpaper, 'document', None), 'mime_type', '') == 'application/x-tgwallpattern'
        name = identity + ('.svg' if vector else '.jpg')
        if not (folder / name).exists():
            with tempfile.TemporaryDirectory(dir=folder) as scratch:
                rendered = await self.render_chat_wallpaper(backend, Path(scratch), wallpaper, settings)
                self.check_active_account(account)
                rendered.replace(folder / name)
        self.check_active_account(account)
        return dict(file=name, motion=bool(settings.motion))

    async def api_apply_chat_wallpaper(self, account, target='all', source='fill', options=None,
                                       sync='', key=None, catalog_id=None, preview=False):
        pending = self.__dict__.setdefault('_writing_wallpapers', set())
        identity = (account, str(target))
        if not preview:
            if identity in pending:
                raise RuntimeError('Wallpaper change in progress')
            pending.add(identity)
        try:
            return await self._apply_chat_wallpaper(account, target, source, options, sync, key, catalog_id, preview)
        finally:
            if not preview:
                pending.discard(identity)

    async def _apply_chat_wallpaper(self, account, target, source, options, sync, key, catalog_id, preview):
        from telethon import errors, types, functions
        self.check_active_account(account)
        if not account or sync not in ('', 'devices', 'both') or (target == 'all' and sync == 'both'):
            raise ValueError('Invalid wallpaper scope')
        target = 'all' if target == 'all' else str(int(target))
        backend = self.backend
        folder = self.wallpaper_dir(account)
        record = types.WallPaperNoFile(0)
        upload = None
        if source == 'gallery':
            owner, catalog = getattr(self, '_wallpaper_catalog', (None, {}))
            if owner is not backend or str(catalog_id) not in catalog:
                raise ValueError('Reopen the wallpaper gallery')
            record = catalog[str(catalog_id)]
        elif source == 'image':
            if key:
                upload = self.staged(key)
            else:
                saved = self.chat_wallpapers(account).get(target, {})
                original_name = saved.get('original', '')
                if not re.fullmatch(r'[a-f0-9]{32}\.jpg', original_name):
                    raise ValueError('Choose an image')
                upload = folder / original_name
        elif source not in ('fill', 'reset', 'interface'):
            raise ValueError('Invalid wallpaper source')
        settings = wallpaper_options(options or {}, getattr(record, 'settings', None))
        with tempfile.TemporaryDirectory(dir=folder) as scratch:
            scratch = Path(scratch)
            original = None
            if upload:
                original = (scratch / await asyncio.to_thread(self.background_image, upload, scratch)) if key else upload
            if source == 'interface' and (sync or target == 'all'):
                raise ValueError('Invalid wallpaper scope')
            target_file = None if source in ('reset', 'interface') else await self.render_chat_wallpaper(
                backend, scratch, record, settings, original)
            self.check_active_account(account)
            if preview:
                if not target_file:
                    raise ValueError('Select a wallpaper')
                previews = folder / 'previews'
                previews.mkdir(mode=0o700, exist_ok=True)
                target_file.replace(previews / target_file.name)
                for expired in sorted(previews.iterdir(), key=lambda path: path.stat().st_mtime, reverse=True)[12:]:
                    expired.unlink(missing_ok=True)
                return dict(file=target_file.name, motion=bool(settings.motion))
            if sync:
                client = backend.client
                peer = None if target == 'all' else await client.get_input_entity(int(target))
                if sync == 'both' and not isinstance(peer, types.InputPeerUser):
                    raise ValueError('Both participants requires a private chat')
                if source == 'reset' and not peer:
                    catalog = await client(functions.account.GetWallPapersRequest(0))
                    record = next((wall for wall in catalog.wallpapers if getattr(wall, 'default', False)
                                   and isinstance(wall, types.WallPaper)), None)
                    if not record:
                        raise ValueError('Select a Telegram wallpaper to restore the default')
                    settings = wallpaper_options({}, record.settings)
                if original:
                    uploaded = await client.upload_file(str(original))
                    record = await client(functions.account.UploadWallPaperRequest(uploaded, 'image/jpeg', settings,
                                                                                    for_chat=True if peer else None))
                if isinstance(record, types.WallPaper):
                    reference = types.InputWallPaper(record.id, record.access_hash)
                elif peer:
                    reference = types.InputWallPaperNoFile(record.id)
                else:
                    raise ValueError('Telegram keeps global solid and gradient backgrounds on this device.')
                self.check_active_account(account)
                if peer:
                    try:
                        await client(functions.messages.SetChatWallPaperRequest(
                            peer, wallpaper=reference if source != 'reset' else None,
                            settings=settings if source != 'reset' else None, for_both=sync == 'both' or None))
                    except errors.PremiumAccountRequiredError:
                        if sync != 'both':
                            raise
                        raise ValueError(tr('Setting a background for both people requires Telegram Premium. You can apply it just for yourself.')) from None
                else:
                    await client(functions.account.InstallWallPaperRequest(reference, settings))
            # Commit to the originating account even if it switched while Telegram was answering.
            if self.account != account and account not in getattr(self.accounts, 'entries', {}):
                raise ValueError('Account removed')
            records = self.chat_wallpapers(account)
            old = records.get(target, {})
            # A new explicit picture supersedes the one suspended when this theme was installed.
            if target in records.get('_under_theme', {}):
                old = records['_under_theme'].pop(target)
                if not records['_under_theme']:
                    records.pop('_under_theme')
            if target_file:
                target_file.replace(folder / target_file.name)
                records[target] = dict(file=target_file.name, motion=bool(settings.motion), sync=sync, source=source,
                                       options=options or {}, catalog_id=str(catalog_id) if source == 'gallery' else None)
                if sync and (options or {}).get('pattern_colors'):
                    records[target]['cloud_identity'] = cloud_identity(record,settings)
                if target == 'all' and (source != 'image' or sync):
                    link = telegram_wallpaper_link(record, settings)
                    if link:
                        records[target]['telegram_link'] = link
                if original:
                    if key:
                        original.replace(folder / original.name)
                    records[target]['original'] = original.name
            elif source == 'interface':
                records[target] = {'interface': True}
            else:
                records.pop(target, None)
            write_json(folder / 'settings.json', records)
            old_file = old.get('file')
            if isinstance(old_file, str) and re.fullmatch(r'[a-f0-9]{32}\.(jpg|svg)', old_file):
                (folder / old_file).unlink(missing_ok=True)
            old_source = old.get('original', '')
            if (re.fullmatch(r'[a-f0-9]{32}\.jpg', old_source) and
                    old_source != records.get(target, {}).get('original')):
                (folder / old_source).unlink(missing_ok=True)
            if upload and key:
                upload.unlink(missing_ok=True)
        self.check_active_account(account)
        appearance = self.appearance()
        if target != 'all' and target in appearance['chats']:
            appearance['chats'].pop(target, None)
            appearance['chat_sync'].pop(target, None)
            return self.save_appearance(appearance)
        self.emit('appearance', appearance)
        return appearance
