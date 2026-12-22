"""Check the real Swift wallpaper model without launching a device or a Telegram session."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tg_ascii_mobile.incoming_settings import official_color


IOS = Path(__file__).resolve().parents[1] / 'native' / 'ios'


class IncomingSource(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift'), 'Swift required')
    def test_precedence_opaque_exceptions_and_tinted_editor(self):
        client = (IOS / 'TGClient.swift').read_text()
        wallpaper = (IOS / 'App' / 'TGWallpapers.swift').read_text()
        program = client[:client.index('public enum TGClientError')]
        program += 'struct TGStore { func t(_ key: String) -> String { key } }\n'
        program += wallpaper[wallpaper.index('private func tgColor('):wallpaper.index('public struct TGGalleryWallpaper')]
        program += wallpaper[wallpaper.index('enum TGIncomingSource:'):wallpaper.index('extension TGChat {')]
        program += r'''
let defaults = TGWallpaperLook(["incoming_source":"old"])
precondition(defaults.incomingSource == .auto && defaults.source(12, dark: true) == nil)
let palettes: JSONValue = ["all":["dark":["id":"t","accent":"#ff3874","incoming":"#25354a"]],
                           "13":["dark":["id":"n","accent":"#0088ff","incoming":"#182533"]]]
var look = TGWallpaperLook([
    "adaptive_incoming":true, "adaptive_incoming_chats":["-12":false,"13":true],
    "adaptive_incoming_themes":["n":false], "chat_themes":palettes,
    "incoming_source":"telegram", "incoming_source_themes":["t":"telegraph"],
    "incoming_source_chats":["12":"auto","13":"bad","-12":"telegram"]
])
precondition(look.source(12,dark:true) == .auto)
precondition(look.source(13,dark:true) == .telegram)
precondition(look.source(-12,dark:true) == nil)
precondition(look.source(17,dark:true) == .telegraph)
precondition(look.source(12,dark:false) == nil && look.source(13,dark:false) == nil)
look.sourceChats.removeValue(forKey:"12")
precondition(look.source(12,dark:true) == .telegraph)
look.sourceThemes.removeValue(forKey:"t")
precondition(look.source(12,dark:true) == .telegram)
precondition(look.palette(12,dark:true)?.incomingOfficial == "#402327")
precondition(look.palette(13,dark:true)?.incomingOfficial == "#1d1d1d")
while let accent = readLine() {
    print(TGIncomingSource.official(accent, tinted:true))
}
'''
        colors = ['#0088ff', '#ff3874', '#fafafa', '#000000', '#ffffff', '#ff0004', '#0a1a1e']
        colors += [f'#{i * 1971331 % 0x1000000:06x}' for i in range(512)]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'main.swift'
            source.write_text(program)
            result = subprocess.run(['swift', str(source)], input='\n'.join(colors), text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr[:1000])
        self.assertEqual(result.stdout.splitlines(), [official_color(c, True) for c in colors])
