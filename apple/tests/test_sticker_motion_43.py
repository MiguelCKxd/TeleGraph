"""Both native clients use the same local-only TGS/WebM renderer."""
from pathlib import Path
import shutil
import subprocess
import unittest


DECODER = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile/web/sticker_frames.js'


@unittest.skipUnless(shutil.which('node'), 'Requires Node')
class StickerMotion(unittest.TestCase):
    def test_native_decoders_cancel_remote_or_hidden_cells_and_bound_frames(self):
        subprocess.run(['node', '-', str(DECODER)], input=r'''
const assert = require("node:assert/strict");
global.window = global;
global.location = {origin: "http://127.0.0.1:7777"};
const local = location.origin + "/sticker?window_account=one&id=123";
let calls = 0, aborted = false, rendered = 0, destroyed = 0;
global.fetch = (url, options) => {
    calls++;
    assert.equal(url.searchParams.get("window_account"), "one");
    assert.equal(url.searchParams.get("anim"), "1");
    assert.equal(options.redirect, 'error');
    return new Promise((ok, fail) => options.signal.addEventListener("abort", () => { aborted = true; fail(); }));
};
require(process.argv[2]);
async function test() {
    for (const [url, size] of [["https://example.org/sticker", 64], [location.origin + "/api/state", 64], [local, 1024]]) {
        assert.equal(await stickerFrames(url, size, "ios"), "");
    }
    assert.equal(calls, 0);
    assert.ok(startSticker(1, local, 64));
    assert.equal(takeSticker(1), null);
    takeSticker(1, true);
    assert.ok(aborted);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(takeSticker(1), undefined);
    const task = stickerFrames(local, 128, "ios");
    cancelSticker("ios");
    assert.equal(await task, "");
    assert.equal(calls, 2);
    global.fetch = async () => ({status: 204});
    startSticker(2, local, 64);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(takeSticker(2), "still");
    assert.equal(takeSticker(2), undefined);
    let data = {w: 512, h: 512, assets: [{p: "https://example.org/photo"}]};
    global.fetch = async () => ({status:200, headers:{get: () => 'application/json'}, json: async () => data});
    global.document = {
        body: {appendChild(){}},
        createElement: tag => tag === 'canvas' ? {
            getContext: () => ({drawImage(){rendered++;}}),
            toDataURL(){return 'data:image/png;base64,ZW5jb2RlZA==';}
        } : {querySelector: () => ({setAttribute(){}}), remove(){}}
    };
    global.lottie = {loadAnimation() {
        return {totalFrames: 100, getDuration: () => 3, goToAndStop(){}, destroy(){destroyed++;}};
    }};
    global.XMLSerializer = class { serializeToString(){return '<svg/>';} };
    global.Image = class { constructor(w,h){ this.width = w; this.height = h; } async decode() {} };
    assert.equal(await stickerFrames(local, 64, 'unsafe'), '');
    assert.equal(rendered, 0);
    data.assets = [];
    assert.equal(await stickerFrames(local, 64, 'picker'), '72,3000,ZW5jb2RlZA==');
    assert.equal(await stickerFrames(local, 192, 'message'), '60,3000,ZW5jb2RlZA==');
    assert.equal(rendered, 132);
    assert.equal(destroyed, 2);
}
test().catch(error => {console.error(error); process.exitCode = 1;});
''', check=True, text=True, timeout=10)
