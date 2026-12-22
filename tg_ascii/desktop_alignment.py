"""Physical alignment choices. Retain the native widgets and automatic RTL rules."""
LABELS = {'align_list_name': 'Chat names', 'align_list_preview': 'Chat previews',
          'align_message': 'Message text', 'align_composer': 'Message field',
          'align_chat_header': 'Conversation title', 'align_news': 'News text',
          'align_menu': 'Menu items', 'align_sheet': 'Panel titles'}
OPTIONS = {'auto': 'Automatic', 'left': 'Left', 'center': 'Centered', 'right': 'Right'}
ANCHORS = {'left': 'w', 'center': 'center', 'right': 'e'}


def explicit(values, key):
    value = values.get(key) if isinstance(values, dict) else None
    return value if isinstance(value, str) and value in ANCHORS else None


def local_setting(widget, key):
    owner = getattr(widget._root(), '_lock_app_owner', None)
    values = getattr(getattr(owner, 'preferences', None), 'values', {})
    return explicit(values, key)


def menu_style(parent, original):
    alignment = local_setting(parent, 'align_menu')
    if not alignment:
        return original
    # Inherit the existing state map, style and native keyboard navigation.
    from tkinter import ttk
    name = f'TGAlign{alignment}.' + original
    ttk.Style(parent).configure(name, anchor=ANCHORS[alignment])
    return name


def physical_anchor(widget, alignment):
    """Do not mirror an explicit physical location when the locale changes."""
    if alignment:
        widget._tg_fixed_anchor = True
    return ANCHORS.get(alignment, 'w')


def list_line(tree, text, width, alignment):
    """Native Treeview offers one anchor per column. Pad the displayed lines
    only, after wrapping, without changing source text, search or previews."""
    if not width or alignment not in ('center', 'right') or not text:
        return text
    from .tree_fit import _measure
    cache = _measure(tree)
    face = cache['font']
    if 'align_space' not in cache:
        cache['align_space'] = max(1, face.measure(' ' * 20) / 20)

    def place(line):
        if not line:
            return line
        free = max(0, width - face.measure(line) - 2)
        pixels = free if alignment == 'right' else free / 2
        return ' ' * int(pixels / cache['align_space']) + line
    return '\n'.join(place(part) for part in text.split('\n'))


class Lines:
    """Move each complete rich-text line inside its existing bubble."""
    def __init__(self, message, right, alignment):
        self.message, self.right, self.alignment = message, right, alignment
        self.ends = {}

    def tags(self, y, end):
        key = f'{self.message}:line:{y}'
        self.ends[key] = max(end, self.ends.get(key, end))
        return self.message, key

    def place(self, canvas, last, end):
        last_key = f'{self.message}:line:{last}'
        for key, limit in self.ends.items():
            free = max(0, self.right - limit)
            dx = free if self.alignment == 'right' else free // 2
            if dx:
                canvas.move(key, dx, 0)
                if key == last_key:
                    end = max(end, limit) + dx
        return end
