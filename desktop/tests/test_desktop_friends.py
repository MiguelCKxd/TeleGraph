"""Close friends on desktop. Synthetic service, no account, contacts or network."""
import unittest

import test_desktop_cloud_531 as fixture
from tg_ascii import desktop_cloud as cloud
from tg_ascii.i18n import LANGUAGES, get_language, set_language, tr


def friends(extra=0):
    names = ['Zoé', 'ÁlVaRo   Núñez', 'Zoe'] + [f'Sample {i}' for i in range(extra)]
    return dict(title='Close friends', info='Who may see my stories',
                fields=[dict(kind='toggle', key=str(i), label=name, value=i == 1)
                        for i, name in enumerate(names, 1)],
                submit=dict(title='Save', page='friends_set', args=dict(token='opaque')))


class Picker(unittest.TestCase):
    setUp = fixture.NativeTools.setUp
    dialog = fixture.NativeTools.dialog
    close = fixture.NativeTools.close
    click = fixture.NativeTools.click

    def toggle(self, form, key):
        self.root.update()
        tree = form.friends.listing
        x, y, w, h = tree.bbox(key)
        tree.event_generate('<Button-1>', x=x+w//2, y=y+h//2)
        self.root.update()

    def test_only_save_submits_ids_including_hidden_contacts(self):
        self.panel.side_effect = [friends(), dict(done=True)]
        form = cloud.show(self.app, 'friends')
        picker = form.friends
        picker.search.insert(0, '  aLVARO  nuNEz ')
        picker.search.event_generate('<Return>')
        self.assertEqual(picker.listing.get_children(), ('2',))
        self.toggle(form, '2')
        picker.query.set('ZOE')
        self.assertEqual(picker.listing.get_children(), ('1', '3'))
        self.assertIn('☑', picker.listing.item('1', 'text'))
        self.assertIn('☐', picker.listing.item('3', 'text'))
        picker.query.set('nobody')
        self.root.update()
        self.assertTrue(picker.empty.winfo_ismapped())
        self.assertEqual(self.panel.await_count, 1)
        self.click(form, tr('Save'))
        self.assertTrue(form.closed)
        self.assertEqual(self.panel.await_args.args, (self.backend, 'friends_set', 0, None,
                                                      dict(token='opaque', selected=['1', '2'])))

    def test_global_select_all_deselect_all_no_paging_or_empty_area_toggle(self):
        self.panel.side_effect = [friends(3000)]
        form = cloud.show(self.app, 'friends')
        picker = form.friends
        self.assertEqual(len(picker.listing.get_children()), 3003)
        picker.query.set('Sample 2999')
        self.click(form, tr('Deselect all'))
        self.assertEqual(picker.values(), [])
        self.click(form, tr('Select all'))
        self.assertEqual(len(picker.values()), 3003)
        self.assertEqual(picker.listing.get_children(), ('3003',))
        self.click(form, tr('Deselect all'))
        picker.listing.event_generate('<Button-1>', x=30, y=180)
        self.assertEqual(picker.values(), [])
        self.toggle(form, '3003')
        picker.query.set('')
        self.assertEqual(picker.values(), ['3003'])
        self.assertEqual(len(picker.listing.get_children()), 3003)
        self.click(form, tr('Cancel'))
        self.assertTrue(form.closed)
        self.assertEqual(self.panel.await_count, 1)

    def test_story_preserves_edits_on_cancel_failed_save_and_success(self):
        story = dict(title='Story', fields=[dict(key='caption', label='Caption', kind='multiline', value='Intro')],
                     buttons=[dict(title='Audience', page='friends')])
        self.panel.side_effect = [story, friends(), friends(), ValueError('offline'), dict(done=True)]
        form = cloud.show(self.app, 'story_editor')
        form.editors[0].insert('end', '… unsent')
        self.click(form, 'Audience')
        self.toggle(form, '1')
        self.click(form, tr('Cancel'))
        self.assertEqual(form.inputs['caption'](), 'Intro… unsent')
        self.click(form, 'Audience')
        form.friends.query.set('zoé')
        self.toggle(form, '1')
        self.click(form, tr('Save'))
        self.assertEqual(form.friends.query.get(), 'zoé')
        self.assertEqual(form.friends.values(), [])
        self.assertTrue(form.status.cget('text'))
        self.click(form, tr('Save'))
        self.assertEqual(form.inputs['caption'](), 'Intro… unsent')
        self.assertEqual(self.panel.await_count, 5)
        self.assertEqual(self.panel.await_args.args[-1], dict(token='opaque', selected=[]))

    def test_empty_list_and_wrong_account_cannot_submit(self):
        self.panel.side_effect = [dict(title='Empty', fields=[]), friends()]
        form = cloud.show(self.app, 'friends')
        self.click(form, tr('Save'))
        self.assertTrue(form.friends.empty.winfo_ismapped())
        self.assertTrue(form.friends.bulk.instate(['disabled']))
        self.assertTrue(form.friends.clear.instate(['disabled']))
        self.click(form, tr('Cancel'))
        form = cloud.show(self.app, 'friends')
        self.app.ui_account = 'other'
        self.click(form, tr('Save'))
        self.assertEqual(self.panel.await_count, 2)


class Translations(unittest.TestCase):
    def test_clear_label_all_desktop_languages(self):
        self.addCleanup(set_language, get_language())
        for lang in LANGUAGES:
            set_language(lang)
            if lang != 'en':
                self.assertNotEqual(tr('Deselect all'), 'Deselect all', lang)
