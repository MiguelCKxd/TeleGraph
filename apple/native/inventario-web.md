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
| `loadStrings` | 475 | `strings` |
| `openAndroidNotification` | 511 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 540 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 921 | `chats`, `state` |
| `synchronizingHistory` | 967 | `login_qr_cancel` |
| `back` | 988 | `close` |
| `loginView` | 1231 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1375 | `archived` |
| `fetchFolders` | 1398 | `folders` |
| `globalSection` | 1775 | `search_global` |
| `chatsMenu` | 1818 | `account_add`, `saved_messages` |
| `appLifeItems` | 1841 | `quit` |
| `reconnect` | 1848 | `reconnect` |
| `restartApp` | 1852 | `restart` |
| `folderPin` | 1860 | `folder_pin` |
| `pinMoves` | 1866 | `move_pin` |
| `chatMenu` | 1874 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1896 | `tv_share` |
| `chatTools` | 1908 | `tv_disconnect` |
| `leaveItems` | 1934 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1948 | `secret_start` |
| `secretChatSheet` | 1970 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2026 | `mute_chat` |
| `folderSheet` | 2037 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2056 | `pinned` |
| `scheduledList` | 2066 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 2096 | `chats_batch` |
| `switchAccount` | 2126 | `account_select` |
| `openChat` | 2134 | `open` |
| `refreshOpenChat` | 2168 | `open` |
| `openAtUnread` | 2242 | `unread` |
| `loadNewer` | 2270 | `newer` |
| `showLatest` | 2293 | `open` |
| `writeDraft` | 2404 | `draft` |
| `newChat` | 2438 | `resolve` |
| `chatView` | 2448 | `read` |
| `loadPinned` | 2535 | `pinned` |
| `jumpTo` | 2571 | `context` |
| `selectionMenu` | 2649 | `forward_many` |
| `joinOpenChat` | 2678 | `join` |
| `conversationMenu` | 2704 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2734 | `search_messages` |
| `attachMessageEffect` | 2867 | `message_effect` |
| `translateMessage` | 3053 | `translate` |
| `summarizeMessage` | 3062 | `summarize` |
| `transcribeMessage` | 3069 | `transcribe` |
| `translateChat` | 3091 | `set_chat_translation` |
| `translatePending` | 3111 | `translate` |
| `composeAI` | 3143 | `compose_ai` |
| `loadComments` | 3173 | `comments` |
| `refreshCallState` | 3203 | `call_state`, `group_call_state` |
| `nativeCallAction` | 3225 | `call_action` |
| `callPipButton` | 3232 | `call_pip` |
| `drawNativeCall` | 3239 | `call_frames` |
| `groupCallAction` | 3298 | `group_call_action` |
| `groupCallSheet` | 3313 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3340 | `group_call_frames` |
| `refreshGroupDetails` | 3422 | `group_call_details` |
| `conferenceInvitation` | 3461 | `conference_invitation` |
| `inviteToGroupCall` | 3475 | `contacts` |
| `callsView` | 3495 | `calls` |
| `articleSheet` | 3549 | `send_article` |
| `checklistSheet` | 3561 | `send_checklist` |
| `articleView` | 3577 | `article` |
| `pollNode` | 3612 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3694 | `bot_button` |
| `openTelegramName` | 4005 | `resolve` |
| `openForwardOrigin` | 4015 | `forward_origin` |
| `openBotApp` | 4032 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 4151 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 4179 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `musicQueue` | 4217 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 4262 | `open_url` |
| `voiceRecorder` | 4324 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 4616 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 4829 | `outbox_remove`, `outbox_retry` |
| `editPending` | 4846 | `outbox_edit` |
| `loadOlder` | 4857 | `comments_older`, `forum_older`, `older` |
| `composer` | 4903 | `typing` |
| `dropEditAttachment` | 5068 | `discard_files` |
| `saveLook` | 5142 | `appearance` |
| `saveWindows` | 5178 | `appearance` |
| `openChatWindow` | 5192 | `system_window` |
| `refreshFloatingWindow` | 5237 | `window_open` |
| `closeWindow` | 5281 | `window_close` |
| `sendFromWindow` | 5450 | `window_send` |
| `chooseBackground` | 5538 | `discard_files`, `set_background` |
| `appearanceSection` | 5563 | `clear_background` |
| `keepUnlocked` | 5626 | `expect_external` |
| `pollSheet` | 5656 | `discard_files`, `send_poll` |
| `shareContactSheet` | 5748 | `send_contact` |
| `chooseFiles` | 5771 | `discard_files`, `pick_files` |
| `addAttachments` | 5825 | `discard_files` |
| `drawAttachments` | 5856 | `discard_files` |
| `send` | 5877 | `edit`, `send`, `send_files` |
| `stickerPicker` | 5972 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 6072 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 6115 | `react` |
| `messageMenu` | 6136 | `message_packs`, `pin_message`, `profile_music_save`, `save_to_saved` |
| `reportMessage` | 6199 | `report_message` |
| `reactionPicker` | 6217 | `reactions` |
| `deletionItems` | 6233 | `delete`, `delete_many` |
| `forwardTo` | 6280 | `share_contacts`, `story_share` |
| `loadContacts` | 6398 | `contacts` |
| `createCommunity` | 6485 | `create_community` |
| `newGroup` | 6512 | `create_group` |
| `addByUsername` | 6531 | `resolve` |
| `contactForm` | 6542 | `add_contact` |
| `deleteContact` | 6559 | `delete_contact` |
| `refreshProfile` | 6572 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 6635 | `contact_card_appearance` |
| `profileView` | 6734 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 6912 | `profile_tab` |
| `manageCommunity` | 6941 | `community_permissions` |
| `inviteCommunityMembers` | 7016 | `contacts` |
| `discussionGroups` | 7056 | `discussion_groups` |
| `communityMembers` | 7075 | `members` |
| `communityMember` | 7161 | `member` |
| `contactPhoto` | 7241 | `contact_photo`, `discard_files` |
| `editNote` | 7265 | `contact_note` |
| `suggestBirthday` | 7274 | `suggest_birthday` |
| `commonGroups` | 7285 | `common_chats` |
| `openShared` | 7294 | `shared_media` |
| `loadSharedPage` | 7306 | `shared_media` |
| `devicesView` | 7364 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 7405 | `approve_login` |
| `scanLogin` | 7414 | `scan_qr` |
| `pickOnePhoto` | 7421 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 7449 | `scan_qr_photo` |
| `chooseDefaultReaction` | 7469 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 7534 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 7585 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 7661 | `notification_status` |
| `telegramNotifications` | 7724 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 7746 | `save_notify_preferences` |
| `reactionNotifications` | 7824 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 7859 | `settings` |
| `chooseSiriChats` | 7872 | `siri_chats` |
| `openNotificationHistory` | 7898 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 7994 | `download_history_locate` |
| `openDownloadHistory` | 8021 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 8055 | `design_return` |
| `welcomeView` | 8061 | `languages`, `settings`, `welcome` |
| `designsSection` | 8137 | `design`, `designs` |
| `settingsView` | 8153 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 8321 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 8361 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 8397 | `set_emoji_status` |
| `myProfileSection` | 8408 | `my_profile`, `save_my_profile` |
| `enableLock` | 8430 | `lock_set` |
| `changeLock` | 8441 | `lock_set` |
| `disableLock` | 8450 | `lock_remove` |
| `lockSection` | 8458 | `lock_now`, `lock_options` |
| `aliasPrompt` | 8476 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 8496 | `unlock`, `unlock_biometric` |
| `chooserView` | 8512 | `choose_account` |
| `connectionAlert` | 8524 | `chats`, `designs`, `launch_ready`, `state` |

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
| `showMessageDates` | 262 | `message_read_details` |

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

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 249 llamadas distintas y 37 tipos de evento.
