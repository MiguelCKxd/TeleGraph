"""5.1: the Web design is the only one on iPhones with iOS 15 and 16 (the native ones need iOS 17), so its
scripts and styles must work in the WebKit of iOS 15.0. One unsupported regular expression stops the whole
script (a blank app); an unsupported selector drops the whole rule it is listed in."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile/web'
SCRIPTS = sorted(path for path in WEB.glob('*.js'))
STYLES = sorted(WEB.glob('*.css'))


def without_comments(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


class WebKit15(unittest.TestCase):
    def test_scripts_parse_and_run_in_ios_15_webkit(self):
        # Syntax or methods that iOS 15.0's WebKit lacks: a lookbehind is a SyntaxError for the whole file
        # (until 16.4); the methods are TypeErrors where they run (until 15.4 or later).
        missing = {
            r'\(\?<[=!]': 'regular expression lookbehind (iOS 16.4)',
            r'\.at\(-?\w': 'Array/String.prototype.at (iOS 15.4)',
            r'\bObject\.hasOwn\(': 'Object.hasOwn (iOS 15.4)',
            r'\bstructuredClone\(': 'structuredClone (iOS 15.4)',
            r'\.findLast(Index)?\(': 'findLast (iOS 15.4)',
            r'\.(toSorted|toReversed|toSpliced)\(': 'change-array-by-copy (iOS 16)',
            r'\bObject\.groupBy\(|\bMap\.groupBy\(': 'groupBy (iOS 17.4)',
            r'\bPromise\.withResolvers\(': 'Promise.withResolvers (iOS 17.4)',
            r'\bAbortSignal\.(timeout|any)\(': 'AbortSignal.timeout/any (iOS 16)',
            r'\brequestIdleCallback\(': 'requestIdleCallback (not in WebKit)',
            r'\bstartViewTransition\(': 'view transitions (iOS 18)',
            r'^\s*static\s*\{': 'class static blocks (iOS 16.4)',
            r'\.showModal\(\)': '<dialog> (iOS 15.4) without the fallback in mediaDialog',
            r'querySelector(All)?\([^)]*:has\(': ':has() in a selector query (iOS 15.4: SyntaxError)',
        }
        for path in SCRIPTS:
            if path.name.endswith('.min.js'):
                continue
            text = path.read_text('utf-8')
            for pattern, feature in missing.items():
                for match in re.finditer(pattern, text, re.M):
                    line = text.count('\n', 0, match.start()) + 1
                    source = text.splitlines()[line - 1]
                    if pattern == r'\.showModal\(\)' and 'layer.showModal =' in source:
                        continue
                    self.fail(f'{path.name}:{line} uses {feature}: {source.strip()[:120]}')

    def test_has_selectors_stand_alone(self):
        # Before iOS 15.4 a selector list that includes :has() is dropped whole, with its other selectors.
        for path in STYLES:
            css = without_comments(path.read_text('utf-8'))
            for selector in re.findall(r'([^{};]+)\{', css):
                selector = selector.strip()
                if ':has(' not in selector or selector.startswith('@'):
                    continue
                depth, parts = 0, 1
                for char in selector:
                    depth += char == '('
                    depth -= char == ')'
                    parts += char == ',' and depth == 0
                self.assertEqual(parts, 1, f'{path.name}: «{selector}» lists :has() with other selectors')

    def test_dynamic_viewport_units_have_a_fallback(self):
        # dvh/svh/lvh arrived in iOS 15.4: each one follows the same property in vh (or sits in a var() fallback).
        for path in STYLES:
            css = without_comments(path.read_text('utf-8'))
            for block in re.findall(r'\{([^{}]*)\}', css):
                declarations = [item.strip() for item in block.split(';') if ':' in item]
                for index, declaration in enumerate(declarations):
                    name, value = (part.strip() for part in declaration.split(':', 1))
                    if not re.search(r'\d[dsl]vh\b', value) or re.search(r'var\([^)]*\d[dsl]vh', value):
                        continue
                    earlier = [item.split(':', 1) for item in declarations[:index]]
                    self.assertTrue(any(key.strip() == name and re.search(r'\d(vh|%|px|rem|em)\b', other)
                                        for key, other in earlier),
                                    f'{path.name}: «{declaration}» has no fallback for iOS before 15.4')

    def test_backdrop_filter_keeps_the_webkit_prefix(self):
        # Safari needs -webkit-backdrop-filter until 18.
        for path in STYLES:
            css = without_comments(path.read_text('utf-8'))
            for block in re.findall(r'\{([^{}]*)\}', css):
                if re.search(r'(^|[;\s])backdrop-filter\s*:', block):
                    self.assertIn('-webkit-backdrop-filter', block, f'{path.name}: {block.strip()[:100]}')

    def test_links_need_no_lookbehind(self):
        app = (WEB / 'app.js').read_text('utf-8')
        self.assertIn('const value = match[2] || match[4] || match[0];', app)
        self.assertIn('WEB_LINK', app)


if __name__ == '__main__':
    unittest.main()
