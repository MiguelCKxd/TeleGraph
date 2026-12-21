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
| `loadStrings` | 515 | `strings` |
| `openAndroidNotification` | 551 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 580 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 1003 | `chats`, `state` |
| `synchronizingHistory` | 1049 | `login_qr_cancel` |
| `back` | 1070 | `close` |
| `loginView` | 1315 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1500 | `archived` |
| `fetchFolders` | 1523 | `folders` |
| `chatsMenu` | 1914 | `account_add`, `saved_messages` |
| `appLifeItems` | 1938 | `quit` |
| `reconnect` | 1945 | `reconnect` |
| `restartApp` | 1949 | `restart` |
| `folderPin` | 1957 | `folder_pin` |
| `pinMoves` | 1963 | `move_pin` |
| `chatMenu` | 1971 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1993 | `tv_share` |
| `chatTools` | 2005 | `tv_disconnect` |
| `leaveItems` | 2039 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2053 | `secret_start` |
| `secretChatSheet` | 2075 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2131 | `mute_chat` |
| `folderSheet` | 2142 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2161 | `pinned` |
| `scheduledList` | 2176 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2249 | `chats_batch` |
| `switchAccount` | 2279 | `account_select` |
| `openChat` | 2287 | `open`, `saved_view` |
| `refreshOpenChat` | 2329 | `open` |
| `openAtUnread` | 2403 | `unread` |
| `loadNewer` | 2431 | `newer` |
| `showLatest` | 2454 | `open` |
| `writeDraft` | 2576 | `draft` |
| `newChat` | 2610 | `resolve` |
| `savedMenu` | 2653 | `saved_view` |
| `loadSavedTitles` | 2682 | `saved_tags` |
| `editSavedTitle` | 2700 | `saved_tag_title` |
| `savedTagEditor` | 2713 | `saved_tag`, `saved_tags` |
| `savedBrowser` | 2758 | `saved_order`, `saved_pin`, `saved_tags` |
| `chatView` | 2918 | `read` |
| `acknowledgeReactions` | 3030 | `unread_reactions` |
| `loadPinned` | 3094 | `pinned` |
| `jumpTo` | 3130 | `context` |
| `selectionMenu` | 3208 | `forward_many` |
| `joinOpenChat` | 3237 | `join` |
| `conversationMenu` | 3263 | `archive_chat`, `pin_chat` |
| `searchInChat` | 3294 | `search_messages` |
| `attachMessageEffect` | 3449 | `message_effect` |
| `messageReactions` | 3611 | `reaction_list` |
| `translateMessage` | 3689 | `translate` |
| `summarizeMessage` | 3698 | `summarize` |
| `transcribeMessage` | 3705 | `transcribe` |
| `translateChat` | 3727 | `set_chat_translation` |
| `translatePending` | 3747 | `translate` |
| `composeAI` | 3779 | `compose_ai` |
| `loadComments` | 3809 | `comments` |
| `refreshCallState` | 3839 | `call_state`, `group_call_state` |
| `nativeCallAction` | 3861 | `call_action` |
| `callPipButton` | 3868 | `call_pip` |
| `drawNativeCall` | 3875 | `call_frames` |
| `groupCallAction` | 3934 | `group_call_action` |
| `groupCallSheet` | 3949 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3976 | `group_call_frames` |
| `refreshGroupDetails` | 4058 | `group_call_details` |
| `conferenceInvitation` | 4097 | `conference_invitation` |
| `inviteToGroupCall` | 4111 | `contacts` |
| `callsView` | 4131 | `calls` |
| `articleSheet` | 4185 | `send_article` |
| `checklistSheet` | 4197 | `send_checklist` |
| `articleView` | 4213 | `article` |
| `pollNode` | 4248 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 4330 | `bot_button` |
| `dateActions` | 4423 | `date_reminder` |
| `openTelegramName` | 4754 | `resolve` |
| `openForwardOrigin` | 4764 | `forward_origin` |
| `openBotApp` | 4781 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 4900 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 4928 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 4967 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 5017 | `profile_music_save` |
| `notePlayed` | 5033 | `played` |
| `musicQueue` | 5048 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 5106 | `open_url` |
| `voiceRecorder` | 5184 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 5477 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 5691 | `outbox_remove`, `outbox_retry` |
| `editPending` | 5708 | `outbox_edit` |
| `loadOlder` | 5719 | `comments_older`, `forum_older`, `older` |
| `composer` | 5765 | `typing` |
| `reminderSheet` | 6037 | `premium` |
| `dropEditAttachment` | 6135 | `discard_files` |
| `saveLook` | 6222 | `appearance` |
| `saveWindows` | 6258 | `appearance` |
| `openChatWindow` | 6272 | `system_window` |
| `refreshFloatingWindow` | 6317 | `window_open` |
| `closeWindow` | 6361 | `window_close` |
| `sendFromWindow` | 6540 | `window_send` |
| `chooseBackground` | 6628 | `discard_files`, `set_background` |
| `appearanceSection` | 6653 | `clear_background` |
| `keepUnlocked` | 6720 | `expect_external` |
| `pollSheet` | 6750 | `discard_files`, `send_poll` |
| `shareContactSheet` | 6842 | `send_contact` |
| `chooseFiles` | 6865 | `discard_files`, `pick_files` |
| `addAttachments` | 6922 | `discard_files` |
| `drawAttachments` | 6953 | `discard_files` |
| `send` | 6976 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 7102 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 7397 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 7630 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 7686 | `send_sticker`, `sticker_suggestions` |
| `packView` | 7756 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 7799 | `react` |
| `messageMenu` | 7833 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 7926 | `report_message` |
| `reactionPicker` | 7944 | `reactions` |
| `deletionItems` | 7960 | `delete`, `delete_many` |
| `forwardTo` | 8007 | `share_contacts`, `story_share` |
| `loadContacts` | 8129 | `contacts` |
| `createCommunity` | 8218 | `create_community` |
| `newGroup` | 8245 | `create_group` |
| `addByUsername` | 8264 | `resolve` |
| `contactForm` | 8275 | `add_contact` |
| `deleteContact` | 8292 | `delete_contact` |
| `refreshProfile` | 8305 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 8368 | `contact_card_appearance` |
| `profileView` | 8467 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 8657 | `profile_tab` |
| `manageCommunity` | 8688 | `community_permissions` |
| `inviteCommunityMembers` | 8763 | `contacts` |
| `discussionGroups` | 8803 | `discussion_groups` |
| `communityMembers` | 8822 | `members` |
| `communityMember` | 8908 | `member` |
| `contactPhoto` | 8988 | `contact_photo`, `discard_files` |
| `editNote` | 9012 | `contact_note` |
| `suggestBirthday` | 9021 | `suggest_birthday` |
| `commonGroups` | 9032 | `common_chats` |
| `openShared` | 9045 | `shared_media` |
| `loadSharedPage` | 9060 | `shared_media` |
| `devicesView` | 9130 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 9172 | `approve_login` |
| `scanQRWithCamera` | 9186 | `scan_qr` |
| `pickOnePhoto` | 9199 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 9227 | `scan_qr_photo` |
| `chooseDefaultReaction` | 9249 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 9314 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 9365 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 9441 | `notification_status` |
| `telegramNotifications` | 9504 | `notify_reset` |
| `notificationForm` | 9524 | `save_notify_preferences` |
| `reactionNotifications` | 9602 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 9637 | `settings` |
| `chooseSiriChats` | 9650 | `siri_chats` |
| `openNotificationHistory` | 9676 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 9772 | `download_history_locate` |
| `openDownloadHistory` | 9799 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 9833 | `design_return` |
| `welcomeView` | 9839 | `languages`, `settings`, `welcome` |
| `designsSection` | 9915 | `design`, `designs` |
| `settingsView` | 9931 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 10109 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 10149 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 10189 | `set_emoji_status` |
| `myProfileSection` | 10200 | `my_profile`, `save_my_profile` |
| `enableLock` | 10225 | `lock_set` |
| `changeLock` | 10236 | `lock_set` |
| `disableLock` | 10245 | `lock_remove` |
| `lockSection` | 10253 | `lock_now`, `lock_options` |
| `aliasPrompt` | 10271 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 10291 | `unlock`, `unlock_biometric` |
| `chooserView` | 10307 | `choose_account` |
| `connectionAlert` | 10319 | `chats`, `designs`, `launch_ready`, `state` |

## chat_export.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createChatExporter` | 3 | `export_*`, `export_info`, `export_start`, `export_status` |

## cloud.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `globalSection` | 63 | `global_page` |
| `visitPoll` | 148 | `poll_votes` |
| `loadBirthdays` | 168 | `birthdays` |
| `soundAction` | 192 | `tone_change` |
| `toneLibrary` | 211 | `tone_change`, `tone_library`, `tone_preview` |
| `businessPanel` | 278 | `business_hours`, `business_info`, `business_location` |

## downloads.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createDownloadController` | 3 | `download_*`, `download_delete`, `download_open`, `download_start`, `download_status` |

## folder_manager.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `folderManager` | 4 | `archived` |

## forums.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `readForumPage` | 10 | `forum_topics` |
| `forumListView` | 41 | `forum_manage` |
| `openForumTopic` | 117 | `forum_open` |
| `refreshOpenForum` | 145 | `forum_topic_info` |
| `forumTopicMenu` | 173 | `forum_manage` |
| `openLinkedDiscussion` | 196 | `linked_discussion` |
| `chooseForumTarget` | 203 | `forum_topics` |

## media_gallery.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `revealGalleryMessage` | 231 | `gallery_origin` |

## mobile_controls.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `performChatSwipe` | 40 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `installSearchHistory` | 173 | `frequent_peers`, `recent_searches` |
| `showMessageDates` | 262 | `message_read_details` |

## qr_card.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `scanContactQR` | 8 | `discard_files`, `qr_person`, `scan_qr_photo` |
| `contactQR` | 100 | `discard_files`, `qr_code`, `qr_export`, `qr_gifts`, `set_qr_style` |

## stories.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `refreshStories` | 13 | `stories` |
| `storyGroupActions` | 80 | `story_hide` |
| `storyViewer` | 95 | `story_delete`, `story_link`, `story_pin`, `story_read`, `story_reply` |
| `storyReact` | 251 | `story_react` |
| `storyViewers` | 261 | `story_viewers` |
| `storyReport` | 274 | `story_report` |
| `composeStory` | 288 | `discard_files`, `publish_story` |

## telegram_tools.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `telegramTools` | 3 | `telegram_panel` |
| `readMentions` | 275 | `mentions` |
| `applyStatusTint` | 318 | `telegram_panel` |

## wallpapers.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `resolveChatBackdrop` | 9 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 71 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 76 | `apply_chat_wallpaper`, `wallpaper_gallery`, `wallpaper_preview` |
| `editWallpaper` | 161 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `folders`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `ringtones`, `saved_changed`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 282 llamadas distintas y 40 tipos de evento.
