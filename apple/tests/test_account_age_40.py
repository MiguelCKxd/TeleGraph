"""4.0: when someone joined Telegram, for the contact card (account_age.py and Core's profile)."""
import pathlib
import re
import unittest

from tg_ascii_mobile import account_age
from tg_ascii_mobile.core import joined_telegram

ROOT = pathlib.Path(__file__).resolve().parents[1]


class JoinedTests(unittest.TestCase):
    def test_telegram_month_wins_over_the_estimate(self):
        self.assertEqual(account_age.joined('03.2015', 7_000_000_000),
                         {'year': 2015, 'month': 3, 'approx': False, 'after': False})
        self.assertEqual(account_age.joined('3.2015', None)['month'], 3)

    def test_malformed_months_fall_back_to_the_estimate(self):
        for value in ('', '13.2015', '0.2015', '03.1999', '03/2015', 'marzo', None, 201503):
            self.assertIsNone(account_age.registration_month(value), value)
            self.assertTrue(account_age.joined(value, 1_000_000_000)['approx'], value)

    def test_estimates_interpolate_between_known_points(self):
        # Exactly on a point: its month (ID 805158066 is 15/07/2019).
        self.assertEqual(account_age.joined(None, 805_158_066),
                         {'year': 2019, 'month': 7, 'approx': True, 'after': False})
        # Halfway between 1974255900 (12/10/2021) and 5795034000 (02/09/2022): about late March 2022.
        middle = account_age.joined(None, (1_974_255_900 + 5_795_034_000) // 2)
        self.assertEqual((middle['year'], middle['month'], middle['approx']), (2022, 3, True))

    def test_outside_the_known_points(self):
        self.assertEqual(account_age.joined(None, 1), {'year': 2013, 'month': 11, 'approx': True, 'after': False})
        self.assertEqual(account_age.joined(None, 9_000_000_000),
                         {'year': 2025, 'month': 9, 'approx': True, 'after': True})
        self.assertFalse(account_age.joined(None, 8_235_679_900)['after'])

    def test_no_estimate_without_a_person_id(self):
        for value in (None, 0, -1001000000301, '201', True):
            self.assertIsNone(account_age.joined(None, value), value)

    def test_estimates_grow_with_the_id_over_a_year(self):
        months = [account_age.joined(None, ident) for ident in range(100_000_000, 8_200_000_000, 50_000_000)]
        stamps = [item['year'] * 12 + item['month'] for item in months]
        # IDs are not handed out strictly in order, so a few months may go back, never a whole year.
        self.assertTrue(all(later >= earlier - 12 for earlier, later in zip(stamps, stamps[1:])))
        self.assertGreater(stamps[-1], stamps[0])

    def test_the_source_and_its_licence_are_kept(self):
        text = (ROOT / 'src' / 'tg_ascii_mobile' / 'account_age.py').read_text(encoding='utf-8')
        self.assertIn('wjclub/telegram-bot-getids', text)
        self.assertIn('Copyright (c) 2019 Jonas Zohren', text)
        self.assertIn('The above copyright notice and this permission notice shall be included', text)
        self.assertEqual(len(account_age._AGES), 48)


class ProfileTests(unittest.TestCase):
    def test_only_people_get_a_join_date(self):
        self.assertEqual(joined_telegram({'is_user': True, 'id': 805_158_066})['year'], 2019)
        self.assertEqual(joined_telegram({'is_user': True, 'id': 5, 'registration_month': '03.2015'})['approx'], False)
        self.assertIsNone(joined_telegram({'is_user': False, 'id': -1001000000301}))
        self.assertIsNone(joined_telegram({'is_user': True, 'id': 805_158_066, 'deleted': True}))

    def test_a_secret_chat_uses_the_person_behind_it(self):
        data = {'is_user': True, 'is_secret': True, 'id': -(2 ** 52) - 7, 'user_id': 805_158_066}
        self.assertEqual(joined_telegram(data)['year'], 2019)


class InterfaceTests(unittest.TestCase):
    def test_every_design_shows_it(self):
        app = (ROOT / 'src' / 'tg_ascii_mobile' / 'web' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("field(t('Joined Telegram'), joinedText(data.joined))", app)
        self.assertRegex(app, re.compile(r"function joinedText\(joined\).*calendar: 'gregory'", re.S))
        for name in ('TGProfile.swift', 'TGModernProfile.swift'):
            self.assertIn('store.t("Joined Telegram"), joined.text(language: store.language)',
                          (ROOT / 'native' / 'ios' / 'App' / name).read_text(encoding='utf-8'), name)
        for name in ('TGProfile.kt', 'TGModernProfile.kt'):
            self.assertIn('store.t("Joined Telegram"), it.text(store.state.value.language)',
                          (ROOT / 'native' / 'android' / 'App' / name).read_text(encoding='utf-8'), name)

    def test_the_label_is_translated_everywhere(self):
        from tg_ascii_mobile import translations_mobile_40 as translations
        self.assertIn('Joined Telegram', translations.KEYS)
        for language in translations.ROWS:
            value = translations.values(language)['Joined Telegram']
            self.assertTrue(value and value != 'Joined Telegram', language)


if __name__ == '__main__':
    unittest.main()
