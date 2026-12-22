"""Guards for the Android list, including its legacy layout and theme preferences."""
from pathlib import Path
import unittest


APP = Path(__file__).resolve().parents[1] / "native" / "android" / "App"


def source(name):
    return (APP / (name + ".kt")).read_text(encoding="utf-8")


class AndroidList521(unittest.TestCase):
    def test_header_actions_are_optional_and_both_sides_save_together(self):
        for key in ("header_left", "header_right"):
            self.assertIn(f'string("{key}", "")', source("TGTheme"))
            self.assertIn(f'.put("{key}",', source("TGListHeader"))
        self.assertIn('put("presentation_changes", changes)', source("TGListHeader"))
        for screen in ("TGModernChatList", "TGChatList"):
            self.assertEqual(source(screen).count("TGHeaderButtons(store, controls,"), 2)
            self.assertIn("tgHeaderControls(store, selection", source(screen))
        self.assertIn('if (name == "list_avatar_size") changes.put("avatar_size", 0)', source("TGSettings"))

    def test_camera_is_an_attachment_for_review(self):
        header = source("TGListHeader")
        self.assertIn("stories?.create()", header)
        self.assertIn("feed.stories.create()", source("TGListStories"))
        self.assertEqual(source("TGStoriesViews").count("stories.create()"), 2)
        self.assertIn("TGStorySheet.Creator -> TGStoryCreator(", source("TGStoriesViews"))
        self.assertNotIn(".publish(", header)
        stories = source("TGStories").split("suspend fun pick(camera:", 1)[1]
        self.assertIn('api.pickFiles(kind = if (camera) "camera" else "gallery")', stories)
        self.assertIn("show(TGStorySheet.Publish(file.key, file.name))", stories)

    def test_pins_follow_the_first_visible_row_and_tags_use_their_own_font(self):
        classic = source("TGChatList")
        for screen in ("TGModernChatList", "TGChatList"):
            self.assertIn("tgPinnedHeader(theme, chats, position(chats.folder)", source(screen))
        self.assertIn("pins + if (archive) 1 else 0", classic)
        self.assertIn("derivedStateOf { list.firstVisibleItemIndex < count }", classic)
        self.assertEqual(classic.count("matchEmojiSize = true"), 2)
        self.assertIn("style.fontSize.toDp()", source("TGInlineEmoji"))
