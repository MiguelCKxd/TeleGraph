"""Android 5.2.1: selection, native actions and the edited menu in both composers."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = module_from_spec(spec)
spec.loader.exec_module(native)


def read(name):
    return (APP / (name + '.kt')).read_text(encoding='utf-8')


class ComposerAndroid(unittest.TestCase):
    def test_native_selection_and_layout(self):
        for name in ('TGChatView', 'TGModernChatView'):
            source = read(name)
            self.assertIn('tgComposerFormatting(store, conversation, field)', source)
            self.assertIn('takeIf { theme.presentation.largeEmoji }', source)
            self.assertLess(source.index('formatPosition == "above"'), source.index('then(formatting.modifier)'))
            self.assertLess(source.index('then(formatting.modifier)'), source.index('formatPosition == "below"'))
        field = read('TGComposerFormatting')
        self.assertIn('appendTextContextMenuComponents {', field)
        self.assertIn('item(TGFormatKey, store.t("Format"))', field)
        self.assertIn('TextRange(0, draft.text.length)', field)
        self.assertIn('PointerEventPass.Final', field)
        self.assertNotIn('.consume()', field)
        self.assertIn('"keyboard" -> focused && tgKeyboardUp()', field)
        menu = read('TGMessageMenu')
        self.assertIn('val current = conversation.message(message.id) ?: return', menu)
        self.assertIn('item.editedAt == original.editedAt', menu)
        self.assertIn('item.formats == original.formats', menu)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_style_conflicts_and_toggles(self):
        java, compiler, libs = native.kotlin_toolchain()
        styles = read('TGRichText')
        field = read('TGComposerFormatting')
        program = '''
package org.tgas.nativeui
import kotlin.math.abs
data class Emoji(val at: Int, val alt: String)
data class TGConversationState(val composerFormats: List<TGDraftFormat>, val composerEmoji: List<Emoji> = emptyList())
''' + styles[styles.index('data class TGDraftFormat('):styles.index('        /** For the core', styles.index('data class TGDraftFormat('))] + '''
    }
}
''' + field[field.index('private val exclusiveFormats'):field.index('@Composable\ninternal fun tgComposerFormatting')] + '''
fun main() {
    val text = "😀 abc"
    val bold = TGDraftFormat.applied(emptyList(), text, 3, 6, "bold")
    val state = TGConversationState(bold)
    check(!state.conflict("bold", 3, 6) && !state.conflict("italic", 3, 6))
    check(state.conflict("italic", 0, 5))
    val withEmoji = TGConversationState(emptyList(), listOf(Emoji(0, "😀")))
    for (style in listOf("pre", "code", "date")) {
        check(state.conflict(style, 3, 6))
        check(!state.conflict(style, 0, 2))
        check(withEmoji.conflict(style, 0, 2))
    }
    val date = TGDraftFormat.applied(emptyList(), text, 3, 6, "date", "100")
    val edited = TGDraftFormat.applied(date, text, 3, 6, "date", "300")
    check(edited.single().argument == "300" && edited.single().text == "abc")
    check(TGDraftFormat.applied(edited, text, 3, 6, "date", "300").isEmpty())
    check(TGDraftFormat.STYLES.map { it.first }.take(10) == listOf("quote", "spoiler", "bold", "italic", "code",
        "link", "date", "strike", "underline", "pre"))
}'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'DraftChecks.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.DraftChecksKt'], check=True)
