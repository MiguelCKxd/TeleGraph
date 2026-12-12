"""4.0: the API contract files are generated from the core and kept up to date."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_tool():
    spec = importlib.util.spec_from_file_location('api_schema', ROOT / 'tools' / 'api_schema.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


class ApiSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.outputs = cls.tool.outputs()

    def test_generated_files_are_up_to_date(self):
        for path, text in self.outputs.items():
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file(), f'run tools/api_schema.py ({path.name} missing)')
                self.assertEqual(path.read_text('utf-8'), text, f'run tools/api_schema.py ({path.name} is stale)')

    def test_every_web_call_exists_in_the_core(self):
        """The native interfaces replace app.js: everything it calls must be in the contract."""
        import re
        methods = {method['name'] for method in json.loads(self.outputs[self.tool.SCHEMA])['methods']}
        called = set()
        for script in (ROOT / 'src' / 'tg_ascii_mobile' / 'web').glob('*.js'):
            called |= {name.replace('.', '_') for name in re.findall(r"\bapi\('([a-z_.]+)'", script.read_text('utf-8'))}
        # api('download_' + action): a prefix that must name at least one method.
        missing = [name for name in called - methods
                   if not (name.endswith('_') and any(method.startswith(name) for method in methods))]
        self.assertEqual(sorted(missing), [])

    def test_contract_shape(self):
        data = json.loads(self.outputs[self.tool.SCHEMA])
        names = [method['name'] for method in data['methods']]
        self.assertEqual(names, sorted(set(names)))
        for method in data['methods']:
            for parameter in method['parameters']:
                self.assertEqual(parameter['required'], 'default' not in parameter, (method['name'], parameter))
        self.assertIn('state', names)
        self.assertTrue(next(m for m in data['methods'] if m['name'] == 'state')['while_locked'])
        self.assertIn('/media', [resource['path'] for resource in data['resources']])
        self.assertIn('stage', [event['type'] for event in data['events']])

    def test_swift_and_kotlin_cover_every_method(self):
        swift, kotlin = self.outputs[self.tool.SWIFT], self.outputs[self.tool.KOTLIN]
        for method in json.loads(self.outputs[self.tool.SCHEMA])['methods']:
            self.assertIn(f'call("{method["name"]}"', swift)
            self.assertIn(f'client.call("{method["name"]}"', kotlin)


    def test_web_inventory_is_up_to_date(self):
        spec = importlib.util.spec_from_file_location('web_inventory', ROOT / 'tools' / 'web_inventory.py')
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        self.assertEqual(tool.OUTPUT.read_text('utf-8'), tool.inventory_text(), 'run tools/web_inventory.py')


if __name__ == '__main__':
    unittest.main()
