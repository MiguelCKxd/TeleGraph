"""4.0 phase 5: what the parity review with 3.5.1 found missing, in the web and the native designs."""
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding='utf-8')


class StoriesOneNew(TestCase):
    """«1 nuevas» in the list of stories: one new story says it in the singular, as «1 story» does."""

    def test_every_interface_says_one_new_story_in_the_singular(self):
        self.assertIn("unseen === 1 ? t('1 new') : t('{count} new')", read('src', 'tg_ascii_mobile', 'web', 'stories.js'))
        self.assertIn('group.unseen == 1 ? t("1 new") : t("{count} new")', read('native', 'ios', 'App', 'TGStories.swift'))
        self.assertIn('if (group.unseen == 1) t("1 new") else t("{count} new")', read('native', 'android', 'App', 'TGStories.kt'))
        for store in (read('native', 'ios', 'App', 'TGStore.swift'), read('native', 'android', 'App', 'TGStore.kt')):
            self.assertIn('"1 story", "{count} stories", "1 new",', store)

    def test_one_new_has_its_text_in_every_language(self):
        from tg_ascii import i18n
        from tg_ascii_mobile import strings
        self.addCleanup(i18n.set_language, i18n.get_language())
        strings.install()
        self.assertIn('1 new', strings.web_keys())
        for language in i18n.LANGUAGES:
            i18n.set_language(language)
            text = i18n.tr('1 new')
            self.assertEqual([int(digit) for digit in text if digit.isdecimal()], [1], (language, text))
            self.assertNotIn('{count}', text, language)
        i18n.set_language('es')
        self.assertEqual((i18n.tr('1 new'), i18n.tr('{count} new')), ('1 nueva', '{count} nuevas'))


class ClassicProfileTabs(TestCase):
    """In iOS Clásico the profile's sections were the system's menu and its own tabs (gifts, music…) a sheet with
    the system's list; Android and the web show TeleGraph's tab row and the tab under it."""

    def test_ios_classic_shows_the_tab_row_and_the_tab_inside_the_profile(self):
        profile = read('native', 'ios', 'App', 'TGProfile.swift')
        extras = read('native', 'ios', 'App', 'TGProfileExtras.swift')
        self.assertIn('TGProfileSections(model: model, profile: profile, section: $section, classic: true)', profile)
        self.assertIn('TGProfileTab(model: model, kind: section, classic: true)', profile)
        self.assertIn('if classic { row(sections, names: names, current: current) } else { menu(', extras)
        self.assertIn('if classic { inline } else { sheet }', extras)
        # Moderno keeps its menu and its sheet
        self.assertIn('TGProfileSections(model: model, profile: profile, section: $section) { shared = $0 }',
                      read('native', 'ios', 'App', 'TGModernProfile.swift'))

    def test_android_classic_already_shows_the_tab_inside_the_profile(self):
        profile = read('native', 'android', 'App', 'TGProfile.kt')
        self.assertIn('TGTabs(store, sections, { it == section })', profile)
        self.assertIn('TGProfileTab(store, model, section, false)', profile)


class ClassicSettingSwitches(TestCase):
    """The web's settings are `<label class="setting">`: a tap on a switch's text flips it. In the native Clásico
    only the «[ x ]» did."""

    def test_a_tap_anywhere_on_a_classic_switch_row_flips_it(self):
        android = read('native', 'android', 'App', 'TGSettingsViews.kt')
        self.assertIn('val whole = if (row is TGSettingRow.Toggle) Modifier.clickable(', android)
        self.assertIn('.settingAccessibility(store, settings, row, tap).then(whole)', android)
        ios = read('native', 'ios', 'App', 'TGSettingsViews.swift')
        self.assertIn('.onTapGesture { leave(); Task { await settings.set(key, .bool(!on)) } }', ios)
        self.assertIn("h('label', {class: 'setting'}", read('src', 'tg_ascii_mobile', 'web', 'app.js'))
