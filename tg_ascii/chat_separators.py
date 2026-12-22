"""One reusable, non-interactive ttk element confined to the chat list."""
from PIL import Image, ImageColor, ImageTk
from .color_gradients import moving, moving_line, stops


def base_color(values, panel):
    if configured := values.get('separator_color'):
        return configured
    red, green, blue = ImageColor.getrgb(panel)
    return '#000000' if red * .213 + green * .715 + blue * .072 > 128 else '#ffffff'


def rule_image(values, panel, width=245, phase=0):
    # The first 160 pixels are fixed. An integral number of dot cycles tiles
    # beyond the visible portion. The same 1-row photo serves every chat.
    image = Image.new('RGBA', (160 + 3072, 1))
    start = values.get('separator_inset', 0)
    first = base_color(values, panel)
    color = ImageColor.getrgb(first)
    alpha = round(255 * values.get('separator_intensity', 10) / 100)
    mode = values.get('separators', 'dashed')
    if mode != 'none' and alpha:
        ramp = stops(values, 'separator', first)
        if ramp:
            length = min(image.width - start, max(2, width - start))
            line = moving_line(ramp, length, phase)
            image.paste(line, (start, 0))
            color = line.getpixel((length-1, 0))
            start_fill = start + length
        else:
            start_fill = start
        if start_fill < image.width:
            image.paste((*color, 255), (start_fill, 0, image.width, 1))
        step = 3 if mode == 'dashed' else 1
        mask = bytearray(image.width)
        mask[start::step] = bytes([alpha]) * len(range(start, image.width, step))
        image.putalpha(Image.frombytes('L', image.size, bytes(mask)))
    return image


def fit_separator(root, tree):
    """Reuse the chat list's coalesced reflow. Never bind per row or per scroll."""
    if not getattr(root, '_tg_separator_gradient', None):
        return
    from .tree_fit import text_width
    values, panel = root._tg_separator_gradient
    width = tree.winfo_width() if values.get('separator_inset') else text_width(tree)
    if width > 1 and width != root._tg_separator_width:
        root._tg_separator_width = width
        root._tg_chat_separator.paste(rule_image(values, panel, width))


def _animate_separator(root, phase):
    values, panel = root._tg_separator_gradient
    root._tg_chat_separator.paste(rule_image(values, panel, root._tg_separator_width, phase))


def configure_chat_separators(root, style, values, panel, tree=None):
    """Reuse the Treeview's row hit targets, avatar width, selection and scroll state."""
    layout = style.layout('Item')
    from .gradient_motion import watch
    if getattr(root, '_tg_ramp_clock', None):
        watch(root, 'separator', None)
    root._tg_separator_gradient = None
    if values.get('separators') == 'none' or values.get('separator_intensity') == 0:
        style.layout('Chats.Treeview.Item', layout)
        return
    root._tg_separator_width = 245
    if values.get('separator_end_color'):
        root._tg_separator_gradient = values, panel
        if tree is not None and tree.winfo_exists():
            from .tree_fit import text_width
            root._tg_separator_width = tree.winfo_width() if values.get('separator_inset') else text_width(tree)
    image = rule_image(values, panel, root._tg_separator_width)
    photo = getattr(root, '_tg_chat_separator', None)
    if photo is None:
        root._tg_chat_separator = ImageTk.PhotoImage(image, master=root)
        style.element_create('Tgas.ChatSeparator', 'image', root._tg_chat_separator,
                             sticky='sew', border=(160, 0, 0, 0), width=0, height=1)
    else:
        photo.paste(image)
    if root._tg_separator_gradient and moving(values, 'separator'):
        watch(root, 'separator', _animate_separator)
    # The remaining cavity starts after the row's indicator and actual avatar
    # (including when there is no avatar). An explicit inset starts at the edge.
    target = layout
    if not values.get('separator_inset'):
        for name, options in layout:
            if name == 'Treeitem.padding' and 'children' in options:
                target = options['children']
                break
    target.append(('Tgas.ChatSeparator', {'sticky': 'sew'}))
    style.layout('Chats.Treeview.Item', layout)
