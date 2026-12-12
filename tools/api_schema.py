"""4.0: the contract between the Python core and the native interfaces (SwiftUI and Compose).

The phone interface talks to ``Core`` through the app's local server (``server.py``):

* ``POST /api/<method>`` with the ``X-TG-Token`` header and a JSON object of keyword arguments,
  answered with ``{"ok": true, "result": ...}`` or ``{"ok": false, "error": "..."}``;
* ``GET /events`` (Server-Sent Events): ``{"type": ..., "data": ..., "account": ...}`` per line;
* ``GET`` resources (``/media``, ``/avatar``...) addressed by query parameters.

This tool reads that surface from the code itself and writes:

* ``native/api-schema.json``: every method with its parameters, every event, every resource;
* ``native/ios/Generated/TGAPI.swift``: one typed call per method for the SwiftUI client;
* ``native/android/generated/TGApi.kt``: the same for the Compose client.

Run it after changing an ``api_*`` method, an emitted event or a resource route; a test checks that
the files are up to date. Needs ``src`` and the shared core (``tg_ascii``) importable. No I/O at import."""
import ast
import inspect
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'src' / 'tg_ascii_mobile'
SCHEMA = ROOT / 'native' / 'api-schema.json'
SWIFT = ROOT / 'native' / 'ios' / 'Generated' / 'TGAPI.swift'
KOTLIN = ROOT / 'native' / 'android' / 'generated' / 'TGApi.kt'
VERSION = 1
# Calls the server cancels when the page's request disconnects (server.py page_result).
CANCEL_ON_DISCONNECT = ('native_dialog', 'news_page')

SWIFT_KEYWORDS = {
    'associatedtype', 'class', 'deinit', 'enum', 'extension', 'fileprivate', 'func', 'import', 'init', 'inout',
    'internal', 'let', 'open', 'operator', 'private', 'protocol', 'public', 'rethrows', 'static', 'struct',
    'subscript', 'typealias', 'var', 'break', 'case', 'continue', 'default', 'defer', 'do', 'else',
    'fallthrough', 'for', 'guard', 'if', 'in', 'repeat', 'return', 'switch', 'where', 'while', 'as', 'catch',
    'false', 'is', 'nil', 'super', 'self', 'Self', 'throw', 'throws', 'true', 'try', 'Type', 'Protocol'}
KOTLIN_KEYWORDS = {
    'as', 'break', 'class', 'continue', 'do', 'else', 'false', 'for', 'fun', 'if', 'in', 'interface', 'is',
    'null', 'object', 'package', 'return', 'super', 'this', 'throw', 'true', 'try', 'typealias', 'typeof',
    'val', 'var', 'when', 'while'}


def _core():
    sys.path.insert(0, str(ROOT / 'src'))
    from tg_ascii_mobile import core
    return core


def _summary(function):
    doc = inspect.getdoc(function) or ''
    return ' '.join(doc.split('\n\n')[0].split())


def _default(value):
    return list(value) if isinstance(value, tuple) else value


def methods():
    core = _core()
    unlocked = set(core.UNLOCKED_METHODS)
    result = []
    for name in sorted(attribute for attribute in dir(core.Core) if attribute.startswith('api_')):
        function = getattr(core.Core, name)
        method = name[len('api_'):]
        parameters = []
        for parameter in list(inspect.signature(function).parameters.values())[1:]:
            if parameter.kind not in (parameter.POSITIONAL_OR_KEYWORD, parameter.KEYWORD_ONLY):
                raise ValueError(f'{name}: only named parameters reach the API ({parameter})')
            entry = {'name': parameter.name, 'required': parameter.default is parameter.empty}
            if not entry['required']:
                entry['default'] = _default(parameter.default)
            parameters.append(entry)
        owner = next(cls for cls in core.Core.__mro__ if name in cls.__dict__)
        result.append({
            'name': method, 'parameters': parameters, 'summary': _summary(function),
            'defined_in': f'{owner.__module__}.{owner.__name__}',
            'while_locked': method in unlocked, 'cancel_on_disconnect': method in CANCEL_ON_DISCONNECT})
    return result


def _python_sources():
    return sorted(path for path in PACKAGE.rglob('*.py') if '__pycache__' not in path.parts)


def events():
    """Every ``emit('<type>', ...)`` of the package, and whether the web interface handles it."""
    found = {}
    for path in _python_sources():
        tree = ast.parse(path.read_text('utf-8'))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'emit'
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, set()).add(path.relative_to(ROOT / 'src').as_posix())
    script = (PACKAGE / 'web' / 'app.js').read_text('utf-8')
    block = re.search(r'^const EVENTS = \{(.*?)^\};', script, re.S | re.M)
    handled = set(re.findall(r'^  ([a-z_]+)\(', block[1], re.M)) if block else set()
    return [{'type': kind, 'emitted_in': sorted(files), 'handled_by_web': kind in handled}
            for kind, files in sorted(found.items())]


def _query_keys(node):
    keys = set()
    for item in ast.walk(node):
        if isinstance(item, ast.Subscript) and isinstance(item.value, ast.Name) and item.value.id == 'query':
            if isinstance(item.slice, ast.Constant):
                keys.add(item.slice.value)
        if (isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.func.attr == 'get'
                and isinstance(item.func.value, ast.Name) and item.func.value.id == 'query'
                and item.args and isinstance(item.args[0], ast.Constant)):
            keys.add(item.args[0].value)
        if (isinstance(item, ast.Compare) and isinstance(item.left, ast.Constant) and len(item.comparators) == 1
                and isinstance(item.comparators[0], ast.Name) and item.comparators[0].id == 'query'):
            keys.add(item.left.value)
    return keys


def resources():
    """GET routes of ``Server.route`` (and ``/upload``) with the query parameters each one reads."""
    tree = ast.parse((PACKAGE / 'server.py').read_text('utf-8'))
    server = next(node for node in tree.body if isinstance(node, ast.ClassDef) and any(
        isinstance(item, ast.AsyncFunctionDef) and item.name == 'route' for item in node.body))
    functions = {item.name: item for item in server.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
    found = {}
    for function, method in (('route', 'GET'), ('handle_one', 'POST')):
        for node in ast.walk(functions.get(function, ast.Module(body=[], type_ignores=[]))):
            if not isinstance(node, ast.If):
                continue
            test = node.test.values[0] if isinstance(node.test, ast.BoolOp) else node.test
            if not (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == 'path'
                    and isinstance(test.ops[0], ast.Eq) and isinstance(test.comparators[0], ast.Constant)):
                continue
            path = test.comparators[0].value
            if path in ('/events',) or (function == 'handle_one' and path != '/upload'):
                continue
            keys, seen, pending = set(), set(), list(node.body)
            while pending:  # the branch, then every server method it calls, transitively
                statement = pending.pop()
                keys |= _query_keys(statement)
                for item in ast.walk(statement):
                    if (isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute)
                            and isinstance(item.func.value, ast.Name) and item.func.value.id == 'self'
                            and item.func.attr in functions and item.func.attr not in seen):
                        seen.add(item.func.attr)
                        pending.append(functions[item.func.attr])
            keys.discard('t')  # the token, sent by the client itself
            found[path] = {'path': path, 'method': 'POST' if path == '/upload' else method, 'query': sorted(keys)}
    return [found[path] for path in sorted(found)]


def schema():
    return {'version': VERSION, 'methods': methods(), 'events': events(), 'resources': resources()}


def schema_text(data=None):
    return json.dumps(data or schema(), ensure_ascii=False, indent=1, sort_keys=True) + '\n'


def _camel(name):
    head, *rest = [part for part in name.split('_') if part]
    return head + ''.join(part[:1].upper() + part[1:] for part in rest)


def _identifier(name, keywords):
    name = _camel(name)
    return f'`{name}`' if name in keywords else name


def _comment(text, prefix):
    text = text.replace('*/', '* /')
    return [f'{prefix}{line}' for line in _wrap(text, 100)] if text else []


def _wrap(text, width):
    lines, line = [], ''
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f'{line} {word}' if line else word
    return lines + ([line] if line else [])


HEADER = 'Generated by tools/api_schema.py from the Python core. Do not edit: run the tool again.'


def swift_text(data=None):
    data = data or schema()
    lines = [f'// {HEADER}', '// swiftlint:disable all', 'import Foundation', '',
             f'public let TGAPIVersion = {data["version"]}', '',
             '/// Every method of the core, by its wire name.',
             'public enum TGMethod: String, CaseIterable, Sendable {']
    for method in data['methods']:
        lines.append(f'    case {_identifier(method["name"], SWIFT_KEYWORDS)} = "{method["name"]}"')
    lines += ['}', '', '/// Every event type the core emits on /events.',
              'public enum TGEventType: String, CaseIterable, Sendable {']
    for event in data['events']:
        lines.append(f'    case {_identifier(event["type"], SWIFT_KEYWORDS)} = "{event["type"]}"')
    lines += ['}', '', 'public extension TGClient {']
    for method in data['methods']:
        lines += _comment(method['summary'], '    /// ')
        arguments, body = [], []
        for parameter in method['parameters']:
            label = _identifier(parameter['name'], SWIFT_KEYWORDS)
            plain = label.strip('`')
            if parameter['required']:
                arguments.append(f'{label}: JSONValue')
                body.append(f'        params["{parameter["name"]}"] = {plain}')
            else:
                arguments.append(f'{label}: JSONValue? = nil')
                body.append(f'        if let {plain} {{ params["{parameter["name"]}"] = {plain} }}')
        name = _identifier(method['name'], SWIFT_KEYWORDS)
        lines.append(f'    @discardableResult')
        lines.append(f'    func {name}({", ".join(arguments)}) async throws -> JSONValue {{')
        if body:
            lines.append('        var params: [String: JSONValue] = [:]')
            lines += body
            lines.append(f'        return try await call("{method["name"]}", params)')
        else:
            lines.append(f'        try await call("{method["name"]}", [:])')
        lines.append('    }')
    lines += ['}', '']
    return '\n'.join(lines)


def kotlin_text(data=None):
    data = data or schema()
    lines = [f'// {HEADER}', '@file:Suppress("unused", "RedundantSuspendModifier")', '', 'package org.tgas.nativeui', '',
             f'const val TG_API_VERSION = {data["version"]}', '',
             '/** Every method of the core, by its wire name. */',
             'val TG_METHODS: List<String> = listOf(']
    lines += [f'    "{method["name"]}",' for method in data['methods']]
    lines += [')', '', '/** Every event type the core emits on /events. */', 'val TG_EVENT_TYPES: List<String> = listOf(']
    lines += [f'    "{event["type"]}",' for event in data['events']]
    lines += [')', '', '/** One typed call per core method. A parameter left at [Unset] is not sent. */',
              'class TGApi(private val client: TGClient) {']
    for method in data['methods']:
        summary = _comment(method['summary'], '     * ')
        if summary:
            lines += ['    /**', *summary, '     */']
        arguments, body = [], []
        for parameter in method['parameters']:
            label = _identifier(parameter['name'], KOTLIN_KEYWORDS)
            arguments.append(f'{label}: Any?' if parameter['required'] else f'{label}: Any? = Unset')
            body.append(f'"{parameter["name"]}" to {label}')
        name = _identifier(method['name'], KOTLIN_KEYWORDS)
        lines.append(f'    suspend fun {name}({", ".join(arguments)}): Any? =')
        lines.append(f'        client.call("{method["name"]}", params({", ".join(body)}))')
    lines += ['}', '']
    return '\n'.join(lines)


def outputs():
    data = schema()
    return {SCHEMA: schema_text(data), SWIFT: swift_text(data), KOTLIN: kotlin_text(data)}


if __name__ == '__main__':
    for path, text in outputs().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, 'utf-8')
        print(path.relative_to(ROOT))
