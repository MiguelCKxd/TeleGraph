"""Saved Messages on iOS. Execute the actual Swift state machines without a network or account."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


class SavedMessagesIOS(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_pagination_tags_and_profile_sections(self):
        views = (APP / 'TGSavedDialogs.swift').read_text()
        client = (APP.parent / 'TGClient.swift').read_text()
        appearance = (APP / 'TGProfileAppearance.swift').read_text()
        settings = (APP / 'TGSettings.swift').read_text()
        pager = views[views.index('@MainActor @Observable\nfinal class TGSavedPager'):
                      views.index('@available(iOS 17.0, *)\nprivate struct TGSavedSources:')]
        tags = views[views.index('private struct TGSavedTag:'):
                     views.index('@available(iOS 17.0, *)\nprivate struct TGSavedFilter:')]
        program = (
            client[:client.index('public enum TGClientError:')] + '\nimport Observation\n' +
            settings[settings.index('struct TGColourStops {'):settings.index('/// A text or a number typed in:')] +
            appearance[appearance.index('struct TGCardAppearance:'):appearance.index('@available(')] +
            pager + tags + r'''
struct Row: Identifiable {
    let id: Int
    init(_ id: Int) { self.id = id }
}

@main struct Run {
    @MainActor static func main() async {
        let page = TGSavedPager<Row, String>()
        await page.load(first: true) { cursor in
            precondition(cursor == nil)
            return ([Row(4), Row(3), Row(3), Row(2)], "opaque")
        }
        precondition(page.rows.map(\.id) == [4, 3, 2] && page.next == "opaque")
        page.reorder([3, 4])
        precondition(page.rows.map(\.id) == [3, 4, 2])
        await page.load(first: false) { cursor in
            precondition(cursor == "opaque")
            throw URLError(.networkConnectionLost)
        }
        precondition(page.failed && !page.retryFirst && !page.busy && page.rows.count == 3)
        await page.load(first: page.retryFirst) { cursor in
            precondition(cursor == "opaque")
            return ([Row(2), Row(1)], "opaque")
        }
        precondition(!page.failed && page.rows.map(\.id) == [3, 4, 2, 1] && page.next == nil)
        await page.load(first: false) { _ in fatalError("Read past the last page") }

        // A delayed reply cannot replace a newer search or leak into another account.
        var resume: CheckedContinuation<Void, Never>?
        let old = Task { @MainActor in
            await page.load(first: true) { _ in
                await withCheckedContinuation { resume = $0 }
                return ([Row(60)], "stale")
            }
        }
        while resume == nil { await Task.yield() }
        page.reset()
        await page.load(first: true) { _ in ([Row(90)], nil) }
        resume?.resume()
        await old.value
        precondition(!page.busy && page.rows.map(\.id) == [90] && page.next == nil)
        let catalog = TGSavedCatalog([
            "premium": true,
            "tags": [["value": "❤️", "title": "Viaje", "count": 2], ["value": "❤️", "count": 9],
                     ["value": "5456789012345678901", "title": "Nueva"], ["value": ""]],
            "defaults": ["❤️", "⭐", "⭐"]
        ])
        precondition(catalog.premium && catalog.titles.count == 2 && catalog.titles["❤️"] == "Viaje")
        let choices = catalog.choices(including: ["📚", "❤️"], withDefaults: true)
        precondition(choices.map(\.id) == ["❤️", "5456789012345678901", "📚", "⭐"])
        precondition(!TGSavedCatalog([:]).premium)

        let oldCard = TGCardAppearance(["contact_section_order": ["info", "gifs", "polls"]])
        precondition(oldCard.visible("section") == ["info", "gifs", "saved", "polls"])
        let card = TGCardAppearance(["contact_section_order": ["saved", "gifs", "links"],
                                     "contact_hidden_sections": ["saved"]])
        precondition(card.order("section") == ["saved", "gifs", "links"])
        precondition(card.visible("section") == ["gifs", "links"])
    }
}
''')
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'Saved.swift'
            binary = Path(work) / 'saved'
            source.write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', str(source), '-o', str(binary)],
                           check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
