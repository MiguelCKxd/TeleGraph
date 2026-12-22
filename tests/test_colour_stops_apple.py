"""SwiftUI colour editing on Apple devices. No account or real palette required."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


def source(name):
    return (APP / (name + '.swift')).read_text()


class AppleColourStops(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_edit_restore_and_legacy_endpoints(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        settings = source('TGSettings')
        profile = source('TGProfileAppearance')
        # Run the actual Swift models without pulling UIKit into the host test.
        program = (client[:client.index('public enum TGClientError:')] +
                   settings[settings.index('struct TGColourStops {'):settings.index('/// A text or a number typed in:')] +
                   profile[profile.index('struct TGCardAppearance:'):profile.index('@available(')] +
                   'extension TGCardAppearance {\n' +
                   profile[profile.index('    func colors('):profile.index('    func style(')] +
                   profile[profile.index('    mutating func setColors('):profile.index('@available(', profile.index('    mutating func setColors('))] +
                   r"""
@main struct Run {
    static func main() {
        let stops = ["#a02255", "#337799", "#00001f", "#dcddff"]
        for key in ["s:accent", "s:bubble_in", "s:bubble_out"] {
            let last = key + "_end_color"
            precondition(TGColourStops.canonical(last) == key + "_color")
            var draft = TGColourStops(key: last, start: stops[0], end: "", stored: nil, fallback: "#424242")
            precondition(draft.colors == [stops[0], stops[0]] && draft.index == 1)
            draft.set(stops[1], at: draft.index)
            for i in 2..<4 {
                draft.add()
                draft.set(stops[i], at: draft.index)
            }
            draft.add()
            precondition(draft.colors == stops && draft.index == 3 && draft.reset == [stops[0]])
            draft.select(1)
            draft.remove()
            precondition(draft.colors == [stops[0], stops[2], stops[3]] && draft.index == 1)
            draft.remove()
            draft.remove()
            draft.remove()
            precondition(draft.colors == [stops[0]] && draft.index == 0)
            let saved = TGColourStops(key: last, start: stops[0], end: stops[3], stored: stops, fallback: "")
            precondition(saved.index == 3 && saved.colors == stops)
            let legacy = TGColourStops(key: key + "_color", start: stops[0], end: stops[3], stored: nil, fallback: "")
            precondition(legacy.index == 0 && legacy.colors == [stops[0], stops[3]] && legacy.reset.isEmpty)
        }
        for global in [true, false] {
            var motion = TGGradientMotion(global: global, csv:"e:desktop_only,a:future")
            precondition(motion.enabled("p:title_color") == global)
            motion.set(!global, for:"s:bubble_out_end_color")
            precondition(motion.enabled("s:bubble_out_color") != global)
            precondition(motion.csv == "a:future,e:desktop_only,s:bubble_out_color")
            motion.set(global, for:"s:bubble_out_color")
            precondition(motion.csv == "a:future,e:desktop_only")
        }
        let blank = TGColourStops(key:"p:title_color", start:"", end:"", stored:[], fallback:"#420042")
        precondition(blank.colors == ["#420042"])
        for bad: JSONValue in [[], ["#000000"], ["#000000",false], ["1234567", "#000000"],
                               ["#zzzfff", "#000000"], ["#000000","#111111","#222222","#333333","#444444"]] {
            precondition(TGColourStops.gradient(bad) == nil)
        }
        for key in ["e:button_border_color", "e:menu_border_color", "s:background_color", "p:separator_color"] {
            precondition(TGColourStops.supported(key))
        }
        for key in ["e:text_shadow_color", "e:text_border_color", "e:button_shadow_color", "a:profile_color"] {
            precondition(!TGColourStops.supported(key))
        }
        let base = TGCardAppearance(["contact_text":"#a02255", "color_stops":["c:contact_text":.array(stops.map(JSONValue.string))]])
        var card = TGCardAppearance(["animate_color_stops":true, "color_motion_exceptions":"a:future,c:contact_text",
            "contact_text":"#a02255", "color_stops":["c:contact_text":.array(stops.map(JSONValue.string))]])
        precondition(card.values.count == 1 && !card.hasMotion)
        let savedCard = card
        card.setColors(stops, for:"text", animated:true)
        precondition(card.hasMotion && card.changes(from:savedCard)["color_motion_exceptions"]?.string == "a:future")
        precondition(card.changes(from:savedCard)["color_stops"] == nil)
        card.setColors(stops, for:"text", animated:false)
        precondition(card.changes(from:savedCard).isEmpty)
        card.setColors([], for:"text")
        precondition(card.changes(from:savedCard)["color_motion_exceptions"]?.string == "a:future")
        var draft = base
        precondition(draft.colors("text") == stops && draft.changes(from:base).isEmpty)
        draft.setColors([stops[0]], for:"text")
        precondition(draft.changes(from:base)["color_stops"]?["c:contact_text"] == .array([.string(stops[0])]))
        draft.setColors([], for:"text")
        precondition(draft.changes(from:base)["color_stops"]?["c:contact_text"] == .array([]))
        draft.setColors(stops, for:"accent")
        precondition(draft.changes(from:base)["contact_accent"]?.string == stops[0])
        precondition(draft.changes(from:base)["color_stops"]?["c:contact_accent"]?.array?.count == 4)
    }
}
""")
        with tempfile.TemporaryDirectory() as working:
            folder = Path(working)
            (folder / 'run.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'run.swift', '-o', 'run'],
                           cwd=folder, check=True, timeout=90)
            subprocess.run(['./run'], cwd=folder, check=True, timeout=10)

    def test_local_editor_saves_atomically_with_shared_rendering(self):
        settings = source('TGSettings')
        action = settings.split('func saveColours(', 1)[1].split('/// A colour chosen', 1)[0]
        self.assertEqual(action.count('await saveLook('), 1)
        self.assertIn('"color_stops": .object([key: .array(array)])', action)
        self.assertIn('try await api.settings()', action)
        self.assertIn('TGColourStops.gradient(value?["colors"])', source('TGTheme'))
        for target in ['TGChatView', 'TGModernChatView']:
            self.assertIn('theme.metadataStyle(out: message.out', source(target))
            self.assertIn('theme.messageStyle(out: true', source(target))
        self.assertIn('theme.messageStyle(out: message.out', source('TGWallpaperViews'))
        self.assertIn('theme.messageStyle(out: outgoing', source('TGRichText'))
        self.assertIn('paint: theme.separatorStyle', source('TGTerminal'))
        self.assertIn('TGColourEditor(store: store', source('TGProfileAppearance'))
        self.assertIn('TGColourPicker.present(title: title', source('TGSettingsViews'))
