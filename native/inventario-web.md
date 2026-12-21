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
| `loadStrings` | 516 | `strings` |
| `openAndroidNotification` | 552 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 581 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 1006 | `chats`, `state` |
| `synchronizingHistory` | 1052 | `login_qr_cancel` |
| `back` | 1073 | `close` |
| `loginView` | 1318 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1540 | `archived` |
| `fetchFolders` | 1563 | `folders` |
| `chatsMenu` | 2000 | `account_add`, `saved_messages` |
| `appLifeItems` | 2024 | `quit` |
| `reconnect` | 2031 | `reconnect` |
| `restartApp` | 2035 | `restart` |
| `folderPin` | 2043 | `folder_pin` |
| `pinMoves` | 2049 | `move_pin` |
| `peekChat` | 2077 | `telegram_panel` |
| `accountMenuLabel` | 2102 | `telegram_panel` |
| `chatMenu` | 2121 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 2145 | `tv_share` |
| `chatTools` | 2157 | `tv_disconnect` |
| `leaveItems` | 2191 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2205 | `secret_start` |
| `secretChatSheet` | 2227 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2283 | `mute_chat` |
| `folderSheet` | 2294 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2313 | `pinned` |
| `scheduledList` | 2328 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2401 | `chats_batch` |
| `switchAccount` | 2431 | `account_select` |
| `openChat` | 2439 | `open`, `saved_view` |
| `refreshOpenChat` | 2481 | `open` |
| `openAtUnread` | 2555 | `unread` |
| `loadNewer` | 2583 | `newer` |
| `showLatest` | 2606 | `open` |
| `writeDraft` | 2728 | `draft` |
| `newChat` | 2762 | `resolve` |
| `savedMenu` | 2805 | `saved_view` |
| `loadSavedTitles` | 2834 | `saved_tags` |
| `editSavedTitle` | 2852 | `saved_tag_title` |
| `savedTagEditor` | 2865 | `saved_tag`, `saved_tags` |
| `savedBrowser` | 2910 | `saved_order`, `saved_pin`, `saved_tags` |
| `chatView` | 3070 | `read` |
| `acknowledgeReactions` | 3182 | `unread_reactions` |
| `loadPinned` | 3246 | `pinned` |
| `jumpTo` | 3282 | `context` |
| `selectionMenu` | 3360 | `forward_many` |
| `joinOpenChat` | 3389 | `join` |
| `conversationMenu` | 3415 | `archive_chat`, `pin_chat` |
| `searchInChat` | 3446 | `search_messages` |
| `attachMessageEffect` | 3601 | `message_effect` |
| `messageReactions` | 3763 | `reaction_list` |
| `translateMessage` | 3841 | `translate` |
| `summarizeMessage` | 3850 | `summarize` |
| `transcribeMessage` | 3857 | `transcribe` |
| `translateChat` | 3879 | `set_chat_translation` |
| `translatePending` | 3899 | `translate` |
| `composeAI` | 3931 | `compose_ai` |
| `loadComments` | 3961 | `comments` |
| `refreshCallState` | 3991 | `call_state`, `group_call_state` |
| `nativeCallAction` | 4013 | `call_action` |
| `callPipButton` | 4020 | `call_pip` |
| `drawNativeCall` | 4027 | `call_frames` |
| `groupCallAction` | 4086 | `group_call_action` |
| `groupCallSheet` | 4101 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 4128 | `group_call_frames` |
| `refreshGroupDetails` | 4210 | `group_call_details` |
| `conferenceInvitation` | 4249 | `conference_invitation` |
| `inviteToGroupCall` | 4263 | `contacts` |
| `callsView` | 4283 | `calls` |
| `articleSheet` | 4337 | `send_article` |
| `checklistSheet` | 4349 | `send_checklist` |
| `articleView` | 4365 | `article` |
| `pollNode` | 4400 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 4482 | `bot_button` |
| `dateActions` | 4575 | `date_reminder` |
| `openTelegramName` | 4906 | `resolve` |
| `openForwardOrigin` | 4916 | `forward_origin` |
| `openBotApp` | 4933 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 5052 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 5080 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 5119 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 5169 | `profile_music_save` |
| `notePlayed` | 5185 | `played` |
| `musicQueue` | 5200 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 5258 | `open_url` |
| `voiceRecorder` | 5336 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 5629 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 5843 | `outbox_remove`, `outbox_retry` |
| `editPending` | 5860 | `outbox_edit` |
| `loadOlder` | 5871 | `comments_older`, `forum_older`, `older` |
| `composer` | 5917 | `typing` |
| `reminderSheet` | 6189 | `premium` |
| `dropEditAttachment` | 6287 | `discard_files` |
| `saveLook` | 6374 | `appearance` |
| `saveWindows` | 6410 | `appearance` |
| `openChatWindow` | 6424 | `system_window` |
| `refreshFloatingWindow` | 6469 | `window_open` |
| `closeWindow` | 6513 | `window_close` |
| `sendFromWindow` | 6692 | `window_send` |
| `chooseBackground` | 6780 | `discard_files`, `set_background` |
| `appearanceSection` | 6805 | `clear_background` |
| `keepUnlocked` | 6872 | `expect_external` |
| `pollSheet` | 6902 | `discard_files`, `send_poll` |
| `shareContactSheet` | 6994 | `send_contact` |
| `chooseFiles` | 7017 | `discard_files`, `pick_files` |
| `addAttachments` | 7074 | `discard_files` |
| `drawAttachments` | 7105 | `discard_files` |
| `send` | 7128 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 7254 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 7549 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 7782 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 7838 | `send_sticker`, `sticker_suggestions` |
| `packView` | 7908 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 7951 | `react` |
| `messageMenu` | 7985 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 8078 | `report_message` |
| `reactionPicker` | 8096 | `reactions` |
| `deletionItems` | 8112 | `delete`, `delete_many` |
| `forwardTo` | 8159 | `share_contacts`, `story_share` |
| `loadContacts` | 8281 | `contacts` |
| `createCommunity` | 8370 | `create_community` |
| `newGroup` | 8397 | `create_group` |
| `addByUsername` | 8416 | `resolve` |
| `contactForm` | 8427 | `add_contact` |
| `deleteContact` | 8444 | `delete_contact` |
| `refreshProfile` | 8457 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 8520 | `contact_card_appearance` |
| `profileView` | 8619 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 8809 | `profile_tab` |
| `manageCommunity` | 8840 | `community_permissions` |
| `inviteCommunityMembers` | 8915 | `contacts` |
| `discussionGroups` | 8955 | `discussion_groups` |
| `communityMembers` | 8974 | `members` |
| `communityMember` | 9060 | `member` |
| `contactPhoto` | 9140 | `contact_photo`, `discard_files` |
| `editNote` | 9164 | `contact_note` |
| `suggestBirthday` | 9173 | `suggest_birthday` |
| `commonGroups` | 9184 | `common_chats` |
| `openShared` | 9197 | `shared_media` |
| `loadSharedPage` | 9212 | `shared_media` |
| `devicesView` | 9282 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 9324 | `approve_login` |
| `scanQRWithCamera` | 9338 | `scan_qr` |
| `pickOnePhoto` | 9351 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 9379 | `scan_qr_photo` |
| `chooseDefaultReaction` | 9401 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 9466 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 9517 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 9593 | `notification_status` |
| `telegramNotifications` | 9656 | `notify_reset` |
| `notificationForm` | 9676 | `save_notify_preferences` |
| `reactionNotifications` | 9754 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 9789 | `settings` |
| `chooseSiriChats` | 9802 | `siri_chats` |
| `openNotificationHistory` | 9828 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 9924 | `download_history_locate` |
| `openDownloadHistory` | 9951 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 9985 | `design_return` |
| `welcomeView` | 9991 | `languages`, `settings`, `welcome` |
| `designsSection` | 10067 | `design`, `designs` |
| `settingsView` | 10083 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 10261 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 10301 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 10341 | `set_emoji_status` |
| `myProfileSection` | 10352 | `my_profile`, `save_my_profile` |
| `enableLock` | 10377 | `lock_set` |
| `changeLock` | 10388 | `lock_set` |
| `disableLock` | 10397 | `lock_remove` |
| `lockSection` | 10405 | `lock_now`, `lock_options` |
| `aliasPrompt` | 10423 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 10443 | `unlock`, `unlock_biometric` |
| `chooserView` | 10459 | `choose_account` |
| `connectionAlert` | 10471 | `chats`, `designs`, `launch_ready`, `state` |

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
| `resolveChatBackdrop` | 9 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 71 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 76 | `apply_chat_wallpaper`, `wallpaper_gallery`, `wallpaper_preview` |
| `editWallpaper` | 161 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `folders`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `ringtones`, `saved_changed`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 282 llamadas distintas y 40 tipos de evento.
