"""Lossless conversions between the formatted draft and Telegram's text-only RichMessage blocks."""
from telethon import types as t
from tg_ascii.i18n import tr
from tg_ascii.message_tools import formatted_entities


_INLINE = {'bold': t.TextBold, 'italic': t.TextItalic, 'underline': t.TextUnderline, 'strike': t.TextStrike,
           'spoiler': t.TextSpoiler, 'code': t.TextFixed, 'link': t.TextUrl}
_STYLE = {cls: style for style, cls in _INLINE.items()}
_QUOTE = ('quote', 'collapsed_quote')


def _invalid():
    # Unsupported media or malformed ranges must never result in a partially overwritten draft.
    return ValueError(tr('Invalid text formatting.'))


def _inline(text, left, right, formats, emoji):
    """The core already rejects crossing spans. Nest equal ranges in a stable order."""
    ranges = [(max(a, left), min(b, right), kind, arg) for a, b, kind, arg in formats
              if kind not in _QUOTE and b > left and a < right]
    ranges.extend((a, b, 'emoji', doc) for a, b, doc, alt in emoji if b > left and a < right)
    ranges.sort(key=lambda r: (r[0], -r[1]))
    spans = iter(ranges)
    current = next(spans, None)

    def visit(cursor, end, depth=0):
        nonlocal current
        if depth > 64:
            raise _invalid()
        parts = []
        while current and current[0] < end:
            a, b, kind, arg = current
            if a < cursor or b > end:
                raise _invalid()
            current = next(spans, None)
            if cursor < a:
                parts.append(t.TextPlain(text[cursor:a]))
            if kind == 'emoji':
                part = t.TextCustomEmoji(arg, text[a:b])
            else:
                child = visit(a, b, depth + 1)
                part = t.TextUrl(child, arg, 0) if kind == 'link' else _INLINE[kind](child)
            parts.append(part)
            cursor = b
        if cursor < end:
            parts.append(t.TextPlain(text[cursor:end]))
        if len(parts) == 1:
            return parts[0]
        return t.TextConcat(parts) if parts else t.TextEmpty()

    return visit(left, right)


def rich_draft(text, formats, emoji, *, boundaries=None):
    """Split at quotes. Keep original separators locally, including quotes within a line."""
    blocks = []
    quotes = sorted((a, b, kind) for a, b, kind, _ in formats if kind in _QUOTE)
    pos = 0

    def append(a, b, quote=None):
        nonlocal pos
        content = _inline(text, a, b, formats, emoji)
        if quote:
            block = t.PageBlockBlockquote(content, t.TextEmpty(), collapsed=quote == 'collapsed_quote')
        else:
            block = t.PageBlockParagraph(content)
        if boundaries is not None:
            boundaries.append((type(block), text[pos:a]))
        blocks.append(block)
        pos = b

    def paragraph(end):
        # A newline between blocks is implicit. Inline quotes and quoted newlines need no extra one.
        a = pos + int(pos > 0 and text[pos] == '\n')
        b = end - int(end < len(text) and text[end - 1] == '\n')
        if a < b or a == b and (not blocks or end == len(text) or end - pos > 1):
            append(a, b)

    for a, b, kind in quotes:
        if a > pos:
            paragraph(a)
        append(a, b, kind)
    if pos < len(text):
        paragraph(len(text))
    return t.InputRichMessage(blocks)


class _Reader:
    def __init__(self):
        self.parts = []
        self.length = 0
        self.spans = []
        self.custom = []

    def add(self, text):
        self.parts.append(text)
        self.length += len(text)

    def mark(self, start, style, argument=''):
        if start < self.length:
            self.spans.append((start, self.length, style, argument))

    def inline(self, node):
        start = self.length
        if isinstance(node, t.TextEmpty):
            return
        if isinstance(node, t.TextPlain):
            self.add(node.text)
        elif isinstance(node, t.TextCustomEmoji):
            self.add(node.alt)
            self.custom.append((start, self.length, node.document_id, node.alt))
        elif isinstance(node, t.TextConcat):
            for part in node.texts:
                self.inline(part)
        elif type(node) in _STYLE:
            self.inline(node.text)
            self.mark(start, _STYLE[type(node)], getattr(node, 'url', ''))
        elif isinstance(node, t.TextMath):
            self.add(node.source)
        elif isinstance(node, (t.TextDiff, t.TextAutoUrl, t.TextMention, t.TextEmail, t.TextAutoEmail,
                               t.TextPhone, t.TextAutoPhone, t.TextHashtag, t.TextCashtag, t.TextMentionName,
                               t.TextBotCommand, t.TextBankCard, t.TextAnchor, t.TextDate, t.TextTonAddress)):
            self.inline(node.text)
        else:
            raise _invalid()

    def blocks(self, blocks, boundaries=None):
        if boundaries and [type(item) for item in blocks] != [kind for kind, _ in boundaries]:
            boundaries = None  # Telegram changed the structure. Use normal paragraph breaks.
        for index, block in enumerate(blocks):
            if index:
                self.add(boundaries[index][1] if boundaries else '\n')
            start = self.length
            if isinstance(block, (t.PageBlockBlockquote, t.PageBlockBlockquoteBlocks, t.PageBlockPullquote)):
                if isinstance(block, t.PageBlockBlockquoteBlocks):
                    self.blocks(block.blocks)
                else:
                    self.inline(block.text)
                self.mark(start, 'collapsed_quote' if getattr(block, 'collapsed', False) else 'quote')
                if not isinstance(block.caption, t.TextEmpty) and block.caption != t.TextPlain(''):
                    self.add('\n')
                    self.inline(block.caption)
            elif isinstance(block, (t.PageBlockList, t.PageBlockOrderedList)):
                first = getattr(block, 'start', None) or 1
                for index, item in enumerate(block.items):
                    if index:
                        self.add('\n')
                    if item.checkbox:
                        self.add('☑ ' if item.checked else '☐ ')
                    elif isinstance(block, t.PageBlockOrderedList):
                        self.add(str(item.num or item.value or (first + index)) + '. ')
                    else:
                        self.add('• ')
                    if hasattr(item, 'blocks'):
                        self.blocks(item.blocks)
                    else:
                        self.inline(item.text)
            elif isinstance(block, t.PageBlockGroup):
                self.blocks(block.blocks)
            elif isinstance(block, t.PageBlockPreformatted):
                self.inline(block.text)
                self.mark(start, 'code')
            elif isinstance(block, t.PageBlockParagraph):
                self.inline(block.text)
            elif isinstance(block, (t.PageBlockTitle, t.PageBlockHeader, t.PageBlockSubheader, t.PageBlockSubtitle,
                                    t.PageBlockHeading1, t.PageBlockHeading2, t.PageBlockHeading3, t.PageBlockHeading4,
                                    t.PageBlockHeading5, t.PageBlockHeading6)):
                self.inline(block.text)
                self.mark(start, 'bold')
            else:
                raise _invalid()


def read_rich(result, *, boundaries=None):
    if not isinstance(result, t.RichMessage) or result.part:
        raise _invalid()
    reader = _Reader()
    reader.blocks(result.blocks, boundaries)
    text = ''.join(reader.parts)
    return t.TextWithEntities(text, formatted_entities(text, reader.spans, reader.custom))
