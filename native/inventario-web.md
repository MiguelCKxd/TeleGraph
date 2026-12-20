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
| `loadStrings` | 507 | `strings` |
| `openAndroidNotification` | 543 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 572 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 965 | `chats`, `state` |
| `synchronizingHistory` | 1011 | `login_qr_cancel` |
| `back` | 1032 | `close` |
| `loginView` | 1277 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1455 | `archived` |
| `fetchFolders` | 1478 | `folders` |
| `globalSection` | 1860 | `search_global` |
| `chatsMenu` | 1903 | `account_add`, `saved_messages` |
| `appLifeItems` | 1927 | `quit` |
| `reconnect` | 1934 | `reconnect` |
| `restartApp` | 1938 | `restart` |
| `folderPin` | 1946 | `folder_pin` |
| `pinMoves` | 1952 | `move_pin` |
| `chatMenu` | 1960 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1982 | `tv_share` |
| `chatTools` | 1994 | `tv_disconnect` |
| `leaveItems` | 2020 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2034 | `secret_start` |
| `secretChatSheet` | 2056 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2112 | `mute_chat` |
| `folderSheet` | 2123 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2142 | `pinned` |
| `scheduledList` | 2157 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2230 | `chats_batch` |
| `switchAccount` | 2260 | `account_select` |
| `openChat` | 2268 | `open` |
| `refreshOpenChat` | 2302 | `open` |
| `openAtUnread` | 2376 | `unread` |
| `loadNewer` | 2404 | `newer` |
| `showLatest` | 2427 | `open` |
| `writeDraft` | 2545 | `draft` |
| `newChat` | 2579 | `resolve` |
| `chatView` | 2589 | `read` |
| `acknowledgeReactions` | 2694 | `unread_reactions` |
| `loadPinned` | 2756 | `pinned` |
| `jumpTo` | 2792 | `context` |
| `selectionMenu` | 2870 | `forward_many` |
| `joinOpenChat` | 2899 | `join` |
| `conversationMenu` | 2925 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2955 | `search_messages` |
| `attachMessageEffect` | 3110 | `message_effect` |
| `messageReactions` | 3262 | `reaction_list` |
| `translateMessage` | 3330 | `translate` |
| `summarizeMessage` | 3339 | `summarize` |
| `transcribeMessage` | 3346 | `transcribe` |
| `translateChat` | 3368 | `set_chat_translation` |
| `translatePending` | 3388 | `translate` |
| `composeAI` | 3420 | `compose_ai` |
| `loadComments` | 3450 | `comments` |
| `refreshCallState` | 3480 | `call_state`, `group_call_state` |
| `nativeCallAction` | 3502 | `call_action` |
| `callPipButton` | 3509 | `call_pip` |
| `drawNativeCall` | 3516 | `call_frames` |
| `groupCallAction` | 3575 | `group_call_action` |
| `groupCallSheet` | 3590 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3617 | `group_call_frames` |
| `refreshGroupDetails` | 3699 | `group_call_details` |
| `conferenceInvitation` | 3738 | `conference_invitation` |
| `inviteToGroupCall` | 3752 | `contacts` |
| `callsView` | 3772 | `calls` |
| `articleSheet` | 3826 | `send_article` |
| `checklistSheet` | 3838 | `send_checklist` |
| `articleView` | 3854 | `article` |
| `pollNode` | 3889 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3971 | `bot_button` |
| `dateActions` | 4064 | `date_reminder` |
| `openTelegramName` | 4393 | `resolve` |
| `openForwardOrigin` | 4403 | `forward_origin` |
| `openBotApp` | 4420 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 4539 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 4567 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 4606 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 4656 | `profile_music_save` |
| `notePlayed` | 4672 | `played` |
| `musicQueue` | 4679 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 4737 | `open_url` |
| `voiceRecorder` | 4814 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 5107 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 5321 | `outbox_remove`, `outbox_retry` |
| `editPending` | 5338 | `outbox_edit` |
| `loadOlder` | 5349 | `comments_older`, `forum_older`, `older` |
| `composer` | 5395 | `typing` |
| `reminderSheet` | 5662 | `premium` |
| `dropEditAttachment` | 5760 | `discard_files` |
| `saveLook` | 5834 | `appearance` |
| `saveWindows` | 5870 | `appearance` |
| `openChatWindow` | 5884 | `system_window` |
| `refreshFloatingWindow` | 5929 | `window_open` |
| `closeWindow` | 5973 | `window_close` |
| `sendFromWindow` | 6152 | `window_send` |
| `chooseBackground` | 6240 | `discard_files`, `set_background` |
| `appearanceSection` | 6265 | `clear_background` |
| `keepUnlocked` | 6332 | `expect_external` |
| `pollSheet` | 6362 | `discard_files`, `send_poll` |
| `shareContactSheet` | 6454 | `send_contact` |
| `chooseFiles` | 6477 | `discard_files`, `pick_files` |
| `addAttachments` | 6534 | `discard_files` |
| `drawAttachments` | 6565 | `discard_files` |
| `send` | 6586 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 6709 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 7004 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 7237 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 7293 | `send_sticker`, `sticker_suggestions` |
| `packView` | 7363 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 7406 | `react` |
| `messageMenu` | 7427 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 7504 | `report_message` |
| `reactionPicker` | 7522 | `reactions` |
| `deletionItems` | 7538 | `delete`, `delete_many` |
| `forwardTo` | 7585 | `share_contacts`, `story_share` |
| `loadContacts` | 7703 | `contacts` |
| `createCommunity` | 7791 | `create_community` |
| `newGroup` | 7818 | `create_group` |
| `addByUsername` | 7837 | `resolve` |
| `contactForm` | 7848 | `add_contact` |
| `deleteContact` | 7865 | `delete_contact` |
| `refreshProfile` | 7878 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 7941 | `contact_card_appearance` |
| `profileView` | 8040 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 8225 | `profile_tab` |
| `manageCommunity` | 8256 | `community_permissions` |
| `inviteCommunityMembers` | 8331 | `contacts` |
| `discussionGroups` | 8371 | `discussion_groups` |
| `communityMembers` | 8390 | `members` |
| `communityMember` | 8476 | `member` |
| `contactPhoto` | 8556 | `contact_photo`, `discard_files` |
| `editNote` | 8580 | `contact_note` |
| `suggestBirthday` | 8589 | `suggest_birthday` |
| `commonGroups` | 8600 | `common_chats` |
| `openShared` | 8609 | `shared_media` |
| `loadSharedPage` | 8621 | `shared_media` |
| `devicesView` | 8679 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 8720 | `approve_login` |
| `scanQRWithCamera` | 8734 | `scan_qr` |
| `pickOnePhoto` | 8747 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 8775 | `scan_qr_photo` |
| `chooseDefaultReaction` | 8797 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 8862 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 8913 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 8989 | `notification_status` |
| `telegramNotifications` | 9052 | `notify_reset` |
| `notificationForm` | 9071 | `save_notify_preferences` |
| `reactionNotifications` | 9149 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 9184 | `settings` |
| `chooseSiriChats` | 9197 | `siri_chats` |
| `openNotificationHistory` | 9223 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 9319 | `download_history_locate` |
| `openDownloadHistory` | 9346 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 9380 | `design_return` |
| `welcomeView` | 9386 | `languages`, `settings`, `welcome` |
| `designsSection` | 9462 | `design`, `designs` |
| `settingsView` | 9478 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 9650 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 9690 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 9730 | `set_emoji_status` |
| `myProfileSection` | 9741 | `my_profile`, `save_my_profile` |
| `enableLock` | 9766 | `lock_set` |
| `changeLock` | 9777 | `lock_set` |
| `disableLock` | 9786 | `lock_remove` |
| `lockSection` | 9794 | `lock_now`, `lock_options` |
| `aliasPrompt` | 9812 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 9832 | `unlock`, `unlock_biometric` |
| `chooserView` | 9848 | `choose_account` |
| `connectionAlert` | 9860 | `chats`, `designs`, `launch_ready`, `state` |

## chat_export.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `createChatExporter` | 3 | `export_*`, `export_info`, `export_start`, `export_status` |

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
| `storyReact` | 250 | `story_react` |
| `storyViewers` | 260 | `story_viewers` |
| `storyReport` | 273 | `story_report` |
| `composeStory` | 287 | `discard_files`, `publish_story` |

## wallpapers.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `resolveChatBackdrop` | 9 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 71 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 76 | `apply_chat_wallpaper`, `wallpaper_gallery` |
| `editWallpaper` | 126 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `folders`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 265 llamadas distintas y 38 tipos de evento.
