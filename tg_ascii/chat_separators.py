"""One reusable, non-interactive ttk element confined to the chat list."""
from PIL import Image, ImageColor, ImageTk


def base_color(values, panel):
    if configured := values.get('separator_color'):
        return configured
    red, green, blue = ImageColor.getrgb(panel)
    return '#000000' if red * .213 + green * .715 + blue * .072 > 128 else '#ffffff'


def rule_image(values, panel):
    # The first 160 pixels are fixed (the maximum custom inset). The tail tiles.
    image = Image.new('RGBA', (166, 1))
    start = values.get('separator_inset', 0)
    color = ImageColor.getrgb(base_color(values, panel))
    alpha = round(255 * values.get('separator_intensity', 10) / 100)
    mode = values.get('separators', 'dashed')
    if mode != 'none' and alpha:
        for x in range(start, image.width, 3 if mode == 'dashed' else 1):
            image.putpixel((x, 0), (*color, alpha))
    return image


def configure_chat_separators(root, style, values, panel):
    """Reuse the Treeview's row hit targets, avatar width, selection and scroll state."""
    layout = style.layout('Item')
    if values.get('separators') == 'none' or values.get('separator_intensity') == 0:
        style.layout('Chats.Treeview.Item', layout)
        return
    image = rule_image(values, panel)
    photo = getattr(root, '_tg_chat_separator', None)
    if photo is None:
        root._tg_chat_separator = ImageTk.PhotoImage(image, master=root)
        style.element_create('Tgas.ChatSeparator', 'image', root._tg_chat_separator,
                             sticky='sew', border=(160, 0, 0, 0), width=0, height=1)
    else:
        photo.paste(image)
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
