"""Swift JSONValue accepts a nil literal. An absent preference must actually be Optional.none."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native/ios'


class SettingsOptionalValues(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_existing_null_settings_restore_defaults(self):
        client = (IOS / 'TGClient.swift').read_text()
        settings = (IOS / 'App/TGSettings.swift').read_text()
        types = client[client.index('public enum JSONValue:'):client.index('public enum TGClientError:')]
        accessors = [line for line in settings.splitlines() if any(
            ('private func ' + name + '(_ key: String) -> JSONValue') in line
            for name in ['value', 'lookValue', 'shown'])]
        self.assertEqual(len(accessors), 3)
        source = 'import Foundation\n' + types + """
struct Values {
    let presentation: [String:JSONValue] = ["test":.null, "flag":false]
    let tgPresentationDefaults: [String:JSONValue] = ["test":true, "flag":true]
    var values: [String:JSONValue] { presentation }
    var look: [String:JSONValue] { presentation }
""" + '\n'.join(accessors) + """
    func check() {
        precondition(value("test") == nil && lookValue("test") == nil)
        precondition(shown("test") == .bool(true) && shown("flag") == .bool(false))
    }
}
Values().check()
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'settings'
            subprocess.run(['swiftc','-swift-version','6','-','-o',exe],input=source,text=True,check=True)
            subprocess.run([exe],check=True)
