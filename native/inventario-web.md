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
| `loadStrings` | 518 | `strings` |
| `openAndroidNotification` | 554 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 583 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 1008 | `chats`, `state` |
| `synchronizingHistory` | 1054 | `login_qr_cancel` |
| `back` | 1075 | `close` |
| `loginView` | 1320 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1542 | `archived` |
| `fetchFolders` | 1565 | `folders` |
| `chatsMenu` | 2002 | `account_add`, `saved_messages` |
| `appLifeItems` | 2026 | `quit` |
| `reconnect` | 2033 | `reconnect` |
| `restartApp` | 2037 | `restart` |
| `folderPin` | 2045 | `folder_pin` |
| `pinMoves` | 2051 | `move_pin` |
| `peekChat` | 2079 | `telegram_panel` |
| `accountMenuLabel` | 2105 | `telegram_panel` |
| `chatMenu` | 2124 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 2148 | `tv_share` |
| `chatTools` | 2160 | `tv_disconnect` |
| `leaveItems` | 2194 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2208 | `secret_start` |
| `secretChatSheet` | 2230 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2286 | `mute_chat` |
| `folderSheet` | 2297 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2316 | `pinned` |
| `scheduledList` | 2331 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2404 | `chats_batch` |
| `switchAccount` | 2434 | `account_select` |
| `openChat` | 2442 | `open`, `saved_view` |
| `refreshOpenChat` | 2484 | `open` |
| `openAtUnread` | 2558 | `unread` |
| `loadNewer` | 2586 | `newer` |
| `showLatest` | 2609 | `open` |
| `writeDraft` | 2731 | `draft` |
| `newChat` | 2765 | `resolve` |
| `savedMenu` | 2808 | `saved_view` |
| `loadSavedTitles` | 2837 | `saved_tags` |
| `editSavedTitle` | 2855 | `saved_tag_title` |
| `savedTagEditor` | 2868 | `saved_tag`, `saved_tags` |
| `savedBrowser` | 2913 | `saved_order`, `saved_pin`, `saved_tags` |
| `chatView` | 3073 | `read` |
| `acknowledgeReactions` | 3185 | `unread_reactions` |
| `loadPinned` | 3249 | `pinned` |
| `jumpTo` | 3285 | `context` |
| `selectionMenu` | 3363 | `forward_many` |
| `joinOpenChat` | 3392 | `join` |
| `conversationMenu` | 3418 | `archive_chat`, `pin_chat` |
| `searchInChat` | 3449 | `search_messages` |
| `attachMessageEffect` | 3604 | `message_effect` |
| `messageReactions` | 3766 | `reaction_list` |
| `translateMessage` | 3844 | `translate` |
| `summarizeMessage` | 3853 | `summarize` |
| `transcribeMessage` | 3860 | `transcribe` |
| `translateChat` | 3882 | `set_chat_translation` |
| `translatePending` | 3902 | `translate` |
| `composeAI` | 3934 | `compose_ai` |
| `loadComments` | 3964 | `comments` |
| `refreshCallState` | 3994 | `call_state`, `group_call_state` |
| `nativeCallAction` | 4016 | `call_action` |
| `callPipButton` | 4023 | `call_pip` |
| `drawNativeCall` | 4030 | `call_frames` |
| `groupCallAction` | 4089 | `group_call_action` |
| `groupCallSheet` | 4104 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 4131 | `group_call_frames` |
| `refreshGroupDetails` | 4213 | `group_call_details` |
| `conferenceInvitation` | 4252 | `conference_invitation` |
| `inviteToGroupCall` | 4266 | `contacts` |
| `callsView` | 4286 | `calls` |
| `articleSheet` | 4340 | `send_article` |
| `checklistSheet` | 4352 | `send_checklist` |
| `articleView` | 4368 | `article` |
| `pollNode` | 4403 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 4485 | `bot_button` |
| `dateActions` | 4578 | `date_reminder` |
| `openTelegramName` | 4909 | `resolve` |
| `openForwardOrigin` | 4919 | `forward_origin` |
| `openBotApp` | 4936 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 5055 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 5083 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 5122 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 5172 | `profile_music_save` |
| `notePlayed` | 5188 | `played` |
| `musicQueue` | 5203 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 5261 | `open_url` |
| `voiceRecorder` | 5339 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 5632 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 5846 | `outbox_remove`, `outbox_retry` |
| `editPending` | 5863 | `outbox_edit` |
| `loadOlder` | 5874 | `comments_older`, `forum_older`, `older` |
| `composer` | 5920 | `typing` |
| `reminderSheet` | 6192 | `premium` |
| `dropEditAttachment` | 6290 | `discard_files` |
| `saveLook` | 6377 | `appearance` |
| `saveWindows` | 6413 | `appearance` |
| `openChatWindow` | 6427 | `system_window` |
| `refreshFloatingWindow` | 6472 | `window_open` |
| `closeWindow` | 6516 | `window_close` |
| `sendFromWindow` | 6695 | `window_send` |
| `chooseBackground` | 6785 | `discard_files`, `set_background` |
| `appearanceSection` | 6810 | `clear_background` |
| `keepUnlocked` | 6878 | `expect_external` |
| `pollSheet` | 6908 | `discard_files`, `send_poll` |
| `shareContactSheet` | 7000 | `send_contact` |
| `chooseFiles` | 7023 | `discard_files`, `pick_files` |
| `addAttachments` | 7080 | `discard_files` |
| `drawAttachments` | 7111 | `discard_files` |
| `send` | 7134 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 7260 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 7555 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 7788 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 7844 | `send_sticker`, `sticker_suggestions` |
| `packView` | 7914 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 7957 | `react` |
| `messageMenu` | 7991 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 8084 | `report_message` |
| `reactionPicker` | 8102 | `reactions` |
| `deletionItems` | 8118 | `delete`, `delete_many` |
| `forwardTo` | 8165 | `share_contacts`, `story_share` |
| `loadContacts` | 8287 | `contacts` |
| `createCommunity` | 8376 | `create_community` |
| `newGroup` | 8403 | `create_group` |
| `addByUsername` | 8422 | `resolve` |
| `contactForm` | 8433 | `add_contact` |
| `deleteContact` | 8450 | `delete_contact` |
| `refreshProfile` | 8463 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 8526 | `contact_card_appearance` |
| `profileView` | 8625 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 8815 | `profile_tab` |
| `manageCommunity` | 8846 | `community_permissions` |
| `inviteCommunityMembers` | 8921 | `contacts` |
| `discussionGroups` | 8961 | `discussion_groups` |
| `communityMembers` | 8980 | `members` |
| `communityMember` | 9066 | `member` |
| `contactPhoto` | 9146 | `contact_photo`, `discard_files` |
| `editNote` | 9170 | `contact_note` |
| `suggestBirthday` | 9179 | `suggest_birthday` |
| `commonGroups` | 9190 | `common_chats` |
| `openShared` | 9203 | `shared_media` |
| `loadSharedPage` | 9218 | `shared_media` |
| `devicesView` | 9288 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 9330 | `approve_login` |
| `scanQRWithCamera` | 9344 | `scan_qr` |
| `pickOnePhoto` | 9357 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 9385 | `scan_qr_photo` |
| `chooseDefaultReaction` | 9407 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 9472 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 9523 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 9599 | `notification_status` |
| `telegramNotifications` | 9662 | `notify_reset` |
| `notificationForm` | 9682 | `save_notify_preferences` |
| `reactionNotifications` | 9760 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 9795 | `settings` |
| `chooseSiriChats` | 9808 | `siri_chats` |
| `openNotificationHistory` | 9834 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 9930 | `download_history_locate` |
| `openDownloadHistory` | 9957 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 9991 | `design_return` |
| `welcomeView` | 9997 | `languages`, `settings`, `welcome` |
| `designsSection` | 10073 | `design`, `designs` |
| `settingsView` | 10089 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 10267 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 10307 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 10347 | `set_emoji_status` |
| `myProfileSection` | 10358 | `my_profile`, `save_my_profile` |
| `enableLock` | 10383 | `lock_set` |
| `changeLock` | 10394 | `lock_set` |
| `disableLock` | 10403 | `lock_remove` |
| `lockSection` | 10411 | `lock_now`, `lock_options` |
| `aliasPrompt` | 10429 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 10449 | `unlock`, `unlock_biometric` |
| `chooserView` | 10465 | `choose_account` |
| `connectionAlert` | 10477 | `chats`, `designs`, `launch_ready`, `state` |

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
| `storyViewer` | 96 | `story_delete`, `story_link`, `story_pin`, `story_read`, `story_reply` |
| `storyReact` | 262 | `story_react` |
| `storyViewers` | 272 | `story_viewers` |
| `storyReport` | 285 | `story_report` |
| `composeStory` | 299 | `discard_files`, `publish_story` |
| `chatStories` | 338 | `stories` |

## telegram_tools.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `telegramTools` | 3 | `telegram_panel` |
| `readMentions` | 332 | `mentions` |
| `applyStatusTint` | 375 | `telegram_panel` |

## wallpapers.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `resolveChatBackdrop` | 144 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 212 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 217 | `apply_chat_wallpaper`, `wallpaper_gallery`, `wallpaper_preview` |
| `editWallpaper` | 305 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `folders`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `ringtones`, `saved_changed`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 282 llamadas distintas y 40 tipos de evento.
