"""Story albums. Only a separate, explicitly opened picker reads an authorized archive."""
from telethon import functions as f, types as t, utils

from .advanced_messaging import config_values, limit
from .cloud_panel import act, done, field, integer, people, photo, required, row, s, stamp, view


def unavailable():
    return ValueError(s('Story unavailable.', 'Historia no disponible.'))


def stale():
    return ValueError(s('The album changed. Open it again.', 'El álbum ha cambiado. Vuelve a abrirlo.'))


def usable(c, item, entity, peer, sources):
    if (not isinstance(item, t.StoryItem) or not isinstance(item.media, (t.MessageMediaPhoto, t.MessageMediaDocument))
            or c.restricted(item, sources.get(peer, entity), peer)):
        return False
    for origin in (item.from_id, getattr(item.fwd_from, 'from_', None)):
        if origin:
            ident = utils.get_peer_id(origin)
            if c.restricted(None, sources.get(ident), ident):
                return False
    return True


async def limits(c):
    try:
        values = config_values(await c.backend.app_config()) if hasattr(c.backend, 'app_config') else {}
    except (TimeoutError, ConnectionError):
        values = {}
    c.check()
    return limit(values, 'stories_albums_limit', 100), limit(values, 'stories_album_stories_limit', 1000)


async def resolved_items(c, target, ids, entity, peer):
    """Fetch only the requested stories. Recheck availability before opening or modifying a selection."""
    data = await c.rpc(f.stories.GetStoriesByIDRequest(target, ids))
    sources = people(data)
    items = {item.id: item for item in data.stories if usable(c, item, entity, peer, sources)}
    if any(ident not in items for ident in ids):
        raise unavailable()
    return [items[ident] for ident in ids]


async def album_list(c, target):
    result = await c.rpc(f.stories.GetAlbumsRequest(target, 0))
    if not isinstance(result, t.stories.Albums):
        raise stale()
    return result.albums


def unique_ids(items, key='id'):
    ids = [integer(getattr(item, key)) for item in items]
    if len(set(ids)) != len(ids):
        raise stale()
    return ids


def reposition(ids, ident, direction):
    if ident not in ids:
        raise stale()
    index = ids.index(ident)
    destination = 0 if direction == 'cover' else index + direction
    if not 0 <= destination < len(ids) or index == destination:
        raise stale()
    ids.insert(destination, ids.pop(index))
    return ids


async def members(c, target, album, entity, peer):
    """Build the complete order only for writes. Never submit a partial or mixed snapshot."""
    result = []
    total = None
    while total is None or len(result) < total:
        page = await c.rpc(f.stories.GetAlbumStoriesRequest(target, album, len(result), 100))
        if total is None:
            total = integer(page.count, minimum=0)
        if page.count != total or (not page.stories and len(result) < total):
            raise stale()
        sources = people(page)
        if any(not usable(c, item, entity, peer, sources) for item in page.stories):
            raise unavailable()
        result.extend(page.stories)
        if len(result) > total:
            raise stale()
    return unique_ids(result)


class Actions:
    """One opaque token per page, including its confirmations. Large albums must not evict their first rows."""
    def __init__(self, c):
        self.items = []
        self.token = c.token('story_actions', self.items)

    def args(self, page, values):
        self.items.append((page, values))
        return {'token': self.token, 'index': len(self.items) - 1}

    @staticmethod
    def take(c, page, *, once=False):
        items = c.take('story_actions')
        index = integer(c.args.get('index'), minimum=0, maximum=len(items)-1)
        if items[index][0] != page:
            raise stale()
        if once:
            c.take('story_actions', once=True)
        return items[index][1]


def change(actions, title, action, values, subject, *, danger=False):
    return act(title, action, actions.args(action, values), confirm=title + ' · ' + subject,
               refresh=True, danger=danger)


def move_actions(scope, ident, index, total, title, album=None):
    actions = []
    for direction, label in ((-1, s('Move up', 'Subir')), (1, s('Move down', 'Bajar'))):
        if 0 <= index + direction < total:
            if album is None:
                actions.append(change(scope, label, 'album_order', (ident, index, direction), title))
            else:
                actions.append(change(scope, label, 'album_move', (album, ident, index, direction), title))
    return actions


def album_rows(c, albums, can_edit, entity, peer):
    result = []
    scope = Actions(c)
    for index, album in enumerate(albums):
        if c.restricted(album, entity, peer):
            continue
        ident, title = album.album_id, album.title
        params = dict(album=ident, title=title)
        options = []
        if can_edit:
            options.append(act(s('Rename album', 'Renombrar álbum'), 'album_rename', params))
            options.extend(move_actions(scope, ident, index, len(albums), title))
            remove = s('Delete album', 'Eliminar álbum')
            options.append(change(scope, remove, 'album_delete', (ident, title),
                                  title + ' · ' + s('The stories will be kept.', 'Se conservarán las historias.'), danger=True))
        cover = album.icon_photo or album.icon_video
        result.append(row(title, action=act(title, 'album', params), actions=options, **photo(cover)))
    return result


async def picker(c, target, album, entity, peer):
    """Select a page of stories. Tokens bind the checkboxes to this archive and album."""
    offset = integer(c.args.get('offset', 0), minimum=0)
    data = await c.rpc(f.stories.GetStoriesArchiveRequest(target, offset, c.size))
    sources = people(data)
    ids, fields = [], []
    create = album is None
    title = s('Create album', 'Crear álbum') if create else s('Add stories', 'Añadir historias')
    if create:
        fields.append(field('title', s('Album name', 'Nombre del álbum')))
    for item in data.stories:
        if not usable(c, item, entity, peer, sources):
            continue
        ids.append(item.id)
        label = ' · '.join(filter(None, (stamp(item.date), (item.caption or '')[:85])))
        fields.append(field('s' + str(item.id), label or str(item.id), False, 'toggle'))
    buttons = []
    if len(data.stories) == c.size and data.stories[-1].id != offset:
        args = {'offset': data.stories[-1].id}
        if album is not None:
            args['album'] = album
        buttons.append(act(s('Older stories', 'Historias anteriores'), 'album_create' if create else 'story_edit', args, replace=True))
    result = view(title, fields=fields, buttons=buttons,
                  info=s('Select stories from the archive.', 'Selecciona historias del archivo.') if ids
                  else s('No available stories.', 'No hay historias disponibles.'))
    if ids:
        page = 'album_save' if create else 'story_add'
        token = c.token(page, (album, tuple(ids)))
        result['submit'] = act(title, page, {'token': token}, confirm=title + '?')
    return result


async def apply_selection(c, page, target, entity, peer):
    album, choices = c.take(page)
    ids = [ident for ident in choices if c.args.get('s' + str(ident)) is True]
    if not ids:
        raise ValueError(s('Select at least one story.', 'Selecciona al menos una historia.'))
    name = required(c.args.get('title'), 128) if album is None else ''
    max_albums, max_stories = await limits(c)
    if album is None:
        if len(await album_list(c, target)) >= max_albums:
            raise ValueError(s('Album limit reached.', 'Se ha alcanzado el límite de álbumes.'))
        current = []
    else:
        current = await members(c, target, album, entity, peer)
        ids = [ident for ident in ids if ident not in current]
        if not ids:
            raise ValueError(s('Already in this album.', 'Ya están en este álbum.'))
    if len(ids) + len(current) > max_stories:
        raise ValueError(s('Story limit reached.', 'Se ha alcanzado el límite de historias.'))
    await resolved_items(c, target, ids, entity, peer)
    c.take(page, once=True)
    if album is None:
        await c.rpc(f.stories.CreateAlbumRequest(target, name, ids))
    else:
        await c.rpc(f.stories.UpdateAlbumRequest(target, album, add_stories=ids))
    return done()


async def history(c, target, album, title, can_edit, entity, peer):
    offset = integer(c.args.get('offset', 0), minimum=0)
    archive = album is None
    if archive:
        page = await c.rpc(f.stories.GetStoriesArchiveRequest(target, offset, c.size))
    else:
        page = await c.rpc(f.stories.GetAlbumStoriesRequest(target, album, offset, c.size))
    rows = []
    scope = Actions(c)
    sources = people(page)
    for index, item in enumerate(page.stories, offset):
        if not usable(c, item, entity, peer, sources):
            continue
        label = stamp(item.date) or str(item.id)
        options = []
        if can_edit and not archive:
            if index:
                options.append(change(scope, s('Set as cover', 'Usar como portada'), 'album_cover',
                                      (album, item.id, index, 'cover'), label))
            options.extend(move_actions(scope, item.id, index, page.count, label, album))
            options.append(change(scope, s('Remove from album', 'Quitar del álbum'), 'story_remove', (album, item.id),
                                  label + ' · ' + s('The story will be kept.', 'Se conservará la historia.'), danger=True))
        rows.append(row(label, (item.caption or '')[:200], act(s('Open', 'Abrir'), 'story',
                        scope.args('story', (item.id, archive))), actions=options, **photo(item.media)))
    buttons = []
    if can_edit and not archive:
        buttons.append(act(s('Add stories', 'Añadir historias'), 'story_edit', {'album': album}))
    result = view(title, rows, buttons=buttons)
    if page.stories:
        if archive and len(page.stories) == c.size and page.stories[-1].id != offset:
            result['more'] = act(s('Load more', 'Cargar más'), 'archive', {'offset': page.stories[-1].id})
        elif not archive and offset + len(page.stories) < page.count:
            result['more'] = act(s('Load more', 'Cargar más'), 'album',
                                 dict(album=album, title=title, offset=offset + len(page.stories)))
    return result


async def check_album(c, target, ident, title, entity, peer):
    for album in await album_list(c, target):
        if album.album_id == ident and album.title == title and not c.restricted(album, entity, peer):
            return
    raise stale()


async def edit(c, target, entity, peer, page):
    if page in ('album_create', 'story_edit'):
        album = integer(c.args.get('album')) if page == 'story_edit' else None
        return await picker(c, target, album, entity, peer)
    if page == 'album_rename':
        album = integer(c.args.get('album'))
        title = c.args.get('title')
        await check_album(c, target, album, title, entity, peer)
        args = {'token': c.token('rename', (album, title)), 'rename': True}
        label = s('Rename album', 'Renombrar álbum')
        return view(label, fields=[field('title', s('Album name', 'Nombre del álbum'), title)],
                    submit=act(s('Save', 'Guardar'), 'album_save', args, confirm=label + ' · ' + title))
    if page == 'album_save' and c.args.get('rename') is True:
        album, title = c.take('rename')
        name = required(c.args.get('title'), 128)
        await check_album(c, target, album, title, entity, peer)
        c.take('rename', once=True)
        if name != title:
            await c.rpc(f.stories.UpdateAlbumRequest(target, album, title=name))
        return done()
    if page in ('album_save', 'story_add'):
        return await apply_selection(c, page, target, entity, peer)
    values = Actions.take(c, page)
    if page == 'album_delete':
        album, title = values
        await check_album(c, target, album, title, entity, peer)
        request = f.stories.DeleteAlbumRequest(target, album)
    elif page == 'album_order':
        ident, index, direction = values
        albums = await album_list(c, target)
        if any(c.restricted(item, entity, peer) for item in albums):
            raise stale()
        ids = unique_ids(albums, 'album_id')
        if index >= len(ids) or ids[index] != ident:
            raise stale()
        request = f.stories.ReorderAlbumsRequest(target, reposition(ids, ident, direction))
    elif page in ('album_cover', 'album_move'):
        album, ident, index, direction = values
        ids = await members(c, target, album, entity, peer)
        if index >= len(ids) or ids[index] != ident:
            raise stale()
        request = f.stories.UpdateAlbumRequest(target, album, order=reposition(ids, ident, direction))
    elif page == 'story_remove':
        album, ident = values
        if ident not in await members(c, target, album, entity, peer):
            raise stale()
        request = f.stories.UpdateAlbumRequest(target, album, delete_stories=[ident])
    else:
        raise stale()
    Actions.take(c, page, once=True)
    await c.rpc(request)
    return done()


async def stories(c, page, story_row=None):
    if c.topic is not None or c.compact:
        raise PermissionError('Unavailable in this context.')
    if not c.me:
        c.me = await c.client.get_peer_id('me')
        c.check()
    peer = c.peer or c.me
    target = await c.resolve(peer)
    own = peer == c.me
    entity, can_edit = None, own
    if not own:
        entity = await c.client.get_entity(target)
        c.check()
        if utils.get_peer_id(entity) != peer:
            raise stale()
        can_edit = isinstance(entity, t.Channel) and (
            entity.creator or getattr(entity.admin_rights, 'edit_stories', False))
    if c.restricted(None, entity, peer):
        raise unavailable()
    archive_label = s('Story archive', 'Archivo de historias')
    if page in ('albums', 'stories'):
        albums = await album_list(c, target)
        buttons = []
        if can_edit:
            buttons.append(act(archive_label, 'archive'))
            buttons.append(act(s('Create album', 'Crear álbum'), 'album_create'))
        return view(s('Story albums', 'Álbumes de historias'),
                    album_rows(c, albums, can_edit, entity, peer), buttons=buttons)
    if page == 'album':
        album = integer(c.args.get('album'))
        title = c.args.get('title') or s('Story album', 'Álbum de historias')
        return await history(c, target, album, required(title), can_edit, entity, peer)
    if page == 'story':
        ident, archive = Actions.take(c, page)
        if archive and not can_edit:
            raise unavailable()
        item, = await resolved_items(c, target, [ident], entity, peer)
        destination = dict(peer=peer, story=ident, own=own)
        if story_row:
            destination['story_info'] = story_row(item, own)
        return {'open': destination}
    if not can_edit:
        raise PermissionError(s('You cannot edit these stories.', 'No puedes editar estas historias.'))
    if page == 'archive':
        return await history(c, target, None, archive_label, can_edit, entity, peer)
    return await edit(c, target, entity, peer, page)
