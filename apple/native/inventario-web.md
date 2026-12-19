# Inventario de la interfaz web del móvil (4.0)

Generado por `tools/web_inventory.py`; no editar a mano. Cada fila es una función de la interfaz web
que llama al núcleo. La interfaz nativa (SwiftUI y Compose) tiene que cubrirlas todas antes de retirar
la web del móvil. `*` marca un nombre construido en tiempo de ejecución (`api('download_' + acción)`).

## ai_writer.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createAIWriter` | 4 | `ai_tone`, `ai_tones`, `ai_write` |

## app.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `loadStrings` | 473 | `strings` |
| `openAndroidNotification` | 509 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 538 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 913 | `chats`, `state` |
| `synchronizingHistory` | 959 | `login_qr_cancel` |
| `back` | 980 | `close` |
| `loginView` | 1222 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1347 | `archived` |
| `fetchFolders` | 1370 | `folders` |
| `globalSection` | 1655 | `search_global` |
| `chatsMenu` | 1698 | `account_add`, `saved_messages` |
| `appLifeItems` | 1721 | `quit` |
| `reconnect` | 1728 | `reconnect` |
| `restartApp` | 1732 | `restart` |
| `folderPin` | 1740 | `folder_pin` |
| `pinMoves` | 1746 | `move_pin` |
| `chatMenu` | 1754 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1776 | `tv_share` |
| `chatTools` | 1788 | `tv_disconnect` |
| `leaveItems` | 1814 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1828 | `secret_start` |
| `secretChatSheet` | 1850 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1906 | `mute_chat` |
| `folderSheet` | 1917 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1936 | `pinned` |
| `scheduledList` | 1946 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1976 | `chats_batch` |
| `switchAccount` | 2006 | `account_select` |
| `openChat` | 2014 | `open` |
| `refreshOpenChat` | 2048 | `open` |
| `openAtUnread` | 2122 | `unread` |
| `loadNewer` | 2150 | `newer` |
| `showLatest` | 2173 | `open` |
| `writeDraft` | 2282 | `draft` |
| `newChat` | 2316 | `resolve` |
| `chatView` | 2326 | `read` |
| `loadPinned` | 2410 | `pinned` |
| `jumpTo` | 2446 | `context` |
| `selectionMenu` | 2524 | `forward_many` |
| `joinOpenChat` | 2553 | `join` |
| `conversationMenu` | 2579 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2609 | `search_messages` |
| `translateMessage` | 2830 | `translate` |
| `summarizeMessage` | 2839 | `summarize` |
| `transcribeMessage` | 2846 | `transcribe` |
| `translateChat` | 2868 | `set_chat_translation` |
| `translatePending` | 2888 | `translate` |
| `composeAI` | 2920 | `compose_ai` |
| `loadComments` | 2951 | `comments` |
| `refreshCallState` | 2981 | `call_state`, `group_call_state` |
| `nativeCallAction` | 3003 | `call_action` |
| `callPipButton` | 3010 | `call_pip` |
| `drawNativeCall` | 3017 | `call_frames` |
| `groupCallAction` | 3076 | `group_call_action` |
| `groupCallSheet` | 3091 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3118 | `group_call_frames` |
| `refreshGroupDetails` | 3200 | `group_call_details` |
| `conferenceInvitation` | 3239 | `conference_invitation` |
| `inviteToGroupCall` | 3253 | `contacts` |
| `callsView` | 3273 | `calls` |
| `articleSheet` | 3327 | `send_article` |
| `checklistSheet` | 3339 | `send_checklist` |
| `articleView` | 3355 | `article` |
| `pollNode` | 3390 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3472 | `bot_button` |
| `openTelegramName` | 3770 | `resolve` |
| `openForwardOrigin` | 3780 | `forward_origin` |
| `openUrl` | 3796 | `open_url` |
| `voiceRecorder` | 3858 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 4141 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 4354 | `outbox_remove`, `outbox_retry` |
| `editPending` | 4371 | `outbox_edit` |
| `loadOlder` | 4382 | `comments_older`, `forum_older`, `older` |
| `composer` | 4428 | `typing` |
| `saveLook` | 4621 | `appearance` |
| `saveWindows` | 4657 | `appearance` |
| `openChatWindow` | 4671 | `system_window` |
| `refreshFloatingWindow` | 4716 | `window_open` |
| `closeWindow` | 4760 | `window_close` |
| `sendFromWindow` | 4923 | `window_send` |
| `chooseBackground` | 5011 | `discard_files`, `set_background` |
| `appearanceSection` | 5036 | `clear_background` |
| `keepUnlocked` | 5099 | `expect_external` |
| `pollSheet` | 5129 | `discard_files`, `send_poll` |
| `shareContactSheet` | 5221 | `send_contact` |
| `chooseFiles` | 5244 | `discard_files`, `pick_files` |
| `send` | 5342 | `edit`, `send`, `send_files` |
| `stickerPicker` | 5387 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5488 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5522 | `react` |
| `messageMenu` | 5542 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5590 | `report_message` |
| `reactionPicker` | 5608 | `reactions` |
| `deletionItems` | 5624 | `delete`, `delete_many` |
| `forwardTo` | 5671 | `share_contacts`, `story_share` |
| `loadContacts` | 5789 | `contacts` |
| `createCommunity` | 5876 | `create_community` |
| `newGroup` | 5903 | `create_group` |
| `addByUsername` | 5922 | `resolve` |
| `contactForm` | 5933 | `add_contact` |
| `deleteContact` | 5950 | `delete_contact` |
| `refreshProfile` | 5963 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 6026 | `contact_card_appearance` |
| `profileView` | 6125 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 6299 | `profile_tab` |
| `manageCommunity` | 6330 | `community_permissions` |
| `inviteCommunityMembers` | 6405 | `contacts` |
| `discussionGroups` | 6445 | `discussion_groups` |
| `communityMembers` | 6464 | `members` |
| `communityMember` | 6550 | `member` |
| `contactPhoto` | 6630 | `contact_photo`, `discard_files` |
| `editNote` | 6654 | `contact_note` |
| `suggestBirthday` | 6663 | `suggest_birthday` |
| `commonGroups` | 6674 | `common_chats` |
| `openShared` | 6683 | `shared_media` |
| `loadSharedPage` | 6695 | `shared_media` |
| `devicesView` | 6753 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6794 | `approve_login` |
| `scanLogin` | 6803 | `scan_qr` |
| `pickOnePhoto` | 6810 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6838 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6858 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6923 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6974 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 7050 | `notification_status` |
| `telegramNotifications` | 7113 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 7135 | `save_notify_preferences` |
| `reactionNotifications` | 7213 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 7248 | `settings` |
| `chooseSiriChats` | 7261 | `siri_chats` |
| `openNotificationHistory` | 7287 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 7383 | `download_history_locate` |
| `openDownloadHistory` | 7410 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7444 | `design_return` |
| `welcomeView` | 7450 | `languages`, `settings`, `welcome` |
| `designsSection` | 7526 | `design`, `designs` |
| `settingsView` | 7542 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7710 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7750 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7786 | `set_emoji_status` |
| `myProfileSection` | 7797 | `my_profile`, `save_my_profile` |
| `enableLock` | 7819 | `lock_set` |
| `changeLock` | 7830 | `lock_set` |
| `disableLock` | 7839 | `lock_remove` |
| `lockSection` | 7847 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7865 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7885 | `unlock`, `unlock_biometric` |
| `chooserView` | 7901 | `choose_account` |
| `connectionAlert` | 7913 | `chats`, `designs`, `launch_ready`, `state` |

## chat_export.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createChatExporter` | 3 | `export_*`, `export_info`, `export_start`, `export_status` |

## downloads.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createDownloadController` | 3 | `download_*`, `download_delete`, `download_open`, `download_start`, `download_status` |

## forums.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `openForumList` | 2 | `forum_topics` |
| `forumListView` | 15 | `forum_manage`, `forum_topics` |
| `openForumTopic` | 86 | `forum_open` |
| `refreshOpenForum` | 113 | `forum_topic_info` |
| `forumTopicMenu` | 141 | `forum_manage` |
| `openLinkedDiscussion` | 163 | `linked_discussion` |
| `chooseForumTarget` | 170 | `forum_topics` |

## media_gallery.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `revealGalleryMessage` | 228 | `gallery_origin` |

## mobile_controls.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `performChatSwipe` | 40 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `installSearchHistory` | 173 | `frequent_peers`, `recent_searches` |
| `showMessageDates` | 254 | `message_read_details` |

## stories.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `refreshStories` | 13 | `stories` |
| `storyGroupActions` | 80 | `story_hide` |
| `storyViewer` | 95 | `story_delete`, `story_link`, `story_pin`, `story_read`, `story_reply` |
| `storyReact` | 250 | `story_react` |
| `storyViewers` | 260 | `story_viewers` |
| `storyReport` | 273 | `story_report` |
| `composeStory` | 287 | `discard_files`, `publish_story` |

## wallpapers.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `resolveChatBackdrop` | 9 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 61 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 66 | `apply_chat_wallpaper`, `wallpaper_gallery` |
| `editWallpaper` | 113 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 241 llamadas distintas y 36 tipos de evento.
