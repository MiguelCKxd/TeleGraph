"""Execute the Web client's actual edit and emoji helpers without a live Telegram session."""
from pathlib import Path
import shutil
import subprocess
import unittest

WEB = Path(__file__).parents[1] / 'src/tg_ascii_mobile/web'
NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'Requires Node')
class WebMessages(unittest.TestCase):
    def run_js(self, script):
        subprocess.run([NODE, '-e', script], check=True)

    def test_size_grapheme_clusters_mixed_custom_and_stale_clock(self):
        app = (WEB / 'app.js').read_text()
        controls = (WEB / 'mobile_controls.js').read_text()
        self.run_js(app[app.index('const graphemes ='):app.index('const effectObserver =')] +
                    controls[controls.index('function messageClock('):controls.index('function messageFooter(')] + r"""
const assert = require('node:assert/strict');
const state = {settings: {}};
assert.deepEqual(bigEmoji({text:'👨‍👩‍👧‍👦'}), {single:'👨‍👩‍👧‍👦', side:94});
assert.deepEqual(bigEmoji({text:'😭😉😅😇'}), {single:null, side:49});
assert.deepEqual(bigEmoji({text:'😀😀', custom_spans:[[1,2,'12345','😀']]}), {single:null, side:78});
assert.equal(bigEmoji({text:'😀\n😀\n😀'}).side,64);
for (const message of [{text:'😀 more'}, {text:'😀', visual:true}, {text:'1'}, {text:'😀',formats:[[0,2,'bold']]}])
  assert.equal(bigEmoji(message), null);
const date = new Date(2026, 11, 19, 17, 7, 5).getTime() / 1000;
assert.equal(messageClock({date, time:'17:07:05'}), '17:07');
state.settings.show_seconds = true;
assert.equal(messageClock({date, time:'17:07'}), '17:07:05');
""")

    def test_edit_preserves_exact_utf16_ranges_and_previous_draft(self):
        app = (WEB / 'app.js').read_text()
        self.run_js(app[app.index('const emptyDraft ='):app.index('function saveDraft()')] +
                    app[app.index('function dropEditAttachment()'):app.index('function cancelComposerContext(')] + r"""
const assert = require('node:assert/strict');
const draft = {text:'Previous draft', files:[{key:'old'}]};
const state = {open:{}, drafts:{9:draft}, attachments:draft.files, formats:{}, customEmoji:{}};
const field = {focus(){}, setSelectionRange(){}};
const document = {getElementById: () => field};
const composerPeer = () => 9, selectedPhotoQuality = () => 'sd';
function saveDraft(){} function composerMode(){} function drawFormatPreview(){}
function drawAttachments(){} function drawContext(){} function resizeComposer(){}
beginMessageEdit({id:1, edit_text:'😀😀 test', custom_spans:[[1,2,'81','😀']], formats:[[5,9,'bold','']]});
assert.equal(field.value, '😀😀 test');
assert.deepEqual(state.attachments, []);
const result = draftContents(9, field.value);
assert.deepEqual(result.formats, [[3,7,'bold','']]);
assert.deepEqual(result.custom, [[1,2,'81','😀']]);
updateDraftEmoji(9, 't😀😀 test');
assert.deepEqual(state.customEmoji[9], [['81','😀',3]]);
assert.equal(state.drafts[9].files[0].key, 'old');
assert.equal(state.drafts[9].text, 'Previous draft');
beginMessageEdit({id:2, edit_text:null});
assert.equal(state.editing.id, 1);
beginMessageEdit({id:3, edit_text:'Expired', edit_until:1});
assert.equal(state.editing.id, 1);
""")


if __name__ == '__main__':
    unittest.main()
