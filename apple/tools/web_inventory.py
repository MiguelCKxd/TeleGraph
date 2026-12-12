"""4.0: what the web interface of the phone does, function by function, as a checklist for the native rewrite.

Writes ``native/inventario-web.md``: for every top-level function of ``src/tg_ascii_mobile/web/*.js``
that calls the core, the API methods it calls; and the event handlers. The native screens must cover
every row before the web interface of the phone is retired (PLAN-4.0.md, phase 5).

A test checks that the file is up to date. No I/O at import."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'src' / 'tg_ascii_mobile' / 'web'
OUTPUT = ROOT / 'native' / 'inventario-web.md'
START = re.compile(r'^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(|^(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=', re.M)
CALL = re.compile(r"\bapi\('([a-z_.]+)'(\s*\+)?")


def functions(path):
    """(name, first line, api calls) of each top-level function or binding of one script."""
    text = path.read_text('utf-8')
    starts = [(match.start(), match[1] or match[2]) for match in START.finditer(text)]
    found = []
    for index, (offset, name) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else len(text)
        calls = sorted({call.replace('.', '_') + ('*' if plus else '') for call, plus in CALL.findall(text[offset:end])})
        if calls:
            found.append((name, text.count('\n', 0, offset) + 1, calls))
    return found


def event_handlers():
    text = (WEB / 'app.js').read_text('utf-8')
    block = re.search(r'^const EVENTS = \{(.*?)^\};', text, re.S | re.M)
    return sorted(set(re.findall(r'^  ([a-z_]+)\(', block[1], re.M))) if block else []


def inventory_text():
    lines = ['# Inventario de la interfaz web del móvil (4.0)', '',
             'Generado por `tools/web_inventory.py`; no editar a mano. Cada fila es una función de la interfaz web',
             'que llama al núcleo. La interfaz nativa (SwiftUI y Compose) tiene que cubrirlas todas antes de retirar',
             'la web del móvil. `*` marca un nombre construido en tiempo de ejecución (`api(\'download_\' + acción)`).', '']
    total = set()
    for path in sorted(WEB.glob('*.js')):
        rows = functions(path)
        if not rows:
            continue
        lines += [f'## {path.name}', '', '| Función | Línea | Llamadas al núcleo |', '|---|---|---|']
        for name, line, calls in rows:
            total |= set(calls)
            lines.append(f'| `{name}` | {line} | {", ".join(f"`{call}`" for call in calls)} |')
        lines.append('')
    handlers = event_handlers()
    lines += ['## Eventos que atiende la interfaz web', '', ', '.join(f'`{name}`' for name in handlers), '',
              f'**Total**: {len(total)} llamadas distintas y {len(handlers)} tipos de evento.', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(inventory_text(), 'utf-8')
    print(OUTPUT.relative_to(ROOT))
