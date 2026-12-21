"""The iOS chat and chat list headers have distinct localized blur switches."""
from pathlib import Path
from unittest import TestCase

from tg_ascii import i18n
from tg_ascii_mobile import strings
from tg_ascii_mobile.presentation import validated


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'
CHAT_LABEL = 'Difuminado de la cabecera del chat'
LIST_LABEL = 'Difuminado de la cabecera de la lista de chats'


class IOSChatHeaderBlur(TestCase):
    def test_existing_switch_is_independent_of_the_chat_list(self):
        self.assertFalse(validated({})['chat_top_gradient'])
        for chat in (False, True):
            for listing in (False, True):
                settings = {'chat_top_gradient': chat, 'telegram_blur': listing}
                result = validated(settings)
                self.assertEqual({key: result[key] for key in settings}, settings)
        settings = (APP / 'TGSettings.swift').read_text('utf-8')
        for key, label in [('chat_top_gradient', CHAT_LABEL), ('telegram_blur', LIST_LABEL)]:
            self.assertEqual(settings.count(f'toggle("{key}",'), 1)
            self.assertIn(f'toggle("{key}", "{label}")', settings)
        self.assertNotIn('toggle("top_gradient",', settings)

    def test_ios_loads_both_labels_without_replacing_the_old_translations(self):
        self.addCleanup(i18n.set_language, i18n.get_language())
        strings.install()
        self.assertIn('includeWeb: true', (APP / 'TGStore.swift').read_text('utf-8'))
        spanish = (CHAT_LABEL, LIST_LABEL)
        english = ('Chat header blur', 'Chat list header blur')
        self.assertTrue(set(spanish).issubset(strings.web_keys()))
        for language in i18n.LANGUAGES:
            with self.subTest(language=language):
                i18n.set_language(language)
                titles = tuple(i18n.tr(label) for label in spanish)
                self.assertTrue(all(title.strip() for title in titles))
                self.assertNotEqual(*titles)
                self.assertNotIn(i18n.tr('Chat header gradient'), titles)
                self.assertNotIn(i18n.tr('Top gradient'), titles)
                if language.startswith('es'):
                    self.assertEqual(titles, spanish)
                elif language == 'en':
                    self.assertEqual(titles, english)
                else:
                    self.assertTrue(set(titles).isdisjoint(spanish + english))

    def test_both_designs_use_the_chat_setting(self):
        modern = (APP / 'TGModernChatView.swift').read_text('utf-8')
        self.assertIn('theme.presentation.chatTopGradient', modern)
        classic = (APP / 'TGTerminal.swift').read_text('utf-8').split('struct TGBarRow', 1)[1]
        classic = classic.split('struct TGBarTitle', 1)[0]
        self.assertIn('chat && theme.presentation.chatTopGradient', classic)
        self.assertIn('.thinMaterial', classic)
        self.assertIn('accessibilityReduceTransparency', classic)
