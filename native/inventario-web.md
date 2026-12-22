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
| `loadStrings` | 642 | `strings` |
| `openAndroidNotification` | 678 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 708 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 1141 | `chats`, `state` |
| `closeMainPane` | 1191 | `close` |
| `synchronizingHistory` | 1273 | `login_qr_cancel` |
| `loginView` | 1539 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1765 | `archived` |
| `fetchFolders` | 1787 | `folders` |
| `folderTabMenu` | 1840 | `folder_bulk` |
| `reorderChatTabs` | 1874 | `reorder_folders` |
| `designMenu` | 2394 | `design` |
| `chatsMenu` | 2404 | `account_add`, `saved_messages` |
| `appLifeItems` | 2430 | `quit` |
| `reconnect` | 2437 | `reconnect` |
| `restartApp` | 2441 | `restart` |
| `folderPin` | 2449 | `folder_pin` |
| `pinMoves` | 2455 | `move_pin` |
| `peekChat` | 2483 | `telegram_panel` |
| `accountMenuLabel` | 2510 | `telegram_panel` |
| `chatMenu` | 2529 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 2553 | `tv_share` |
| `chatTools` | 2565 | `tv_disconnect` |
| `leaveItems` | 2599 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2613 | `secret_start` |
| `secretChatSheet` | 2635 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2691 | `mute_chat` |
| `folderSheet` | 2702 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2721 | `pinned` |
| `scheduledList` | 2736 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2809 | `chats_batch` |
| `switchAccount` | 2839 | `account_select` |
| `openChat` | 2847 | `open`, `saved_view` |
| `refreshOpenChat` | 2894 | `open` |
| `openAtUnread` | 2970 | `unread` |
| `loadNewer` | 2998 | `newer` |
| `showLatest` | 3021 | `open` |
| `writeDraft` | 3143 | `draft` |
| `newChat` | 3177 | `resolve` |
| `savedMenu` | 3220 | `saved_view` |
| `loadSavedTitles` | 3249 | `saved_tags` |
| `editSavedTitle` | 3267 | `saved_tag_title` |
| `savedTagEditor` | 3280 | `saved_tag`, `saved_tags` |
| `savedBrowser` | 3325 | `saved_order`, `saved_pin`, `saved_tags` |
| `chatView` | 3485 | `read` |
| `acknowledgeReactions` | 3615 | `unread_reactions` |
| `loadPinned` | 3679 | `pinned` |
| `jumpTo` | 3715 | `context` |
| `selectionMenu` | 3793 | `forward_many` |
| `joinOpenChat` | 3822 | `join` |
| `conversationMenu` | 3848 | `archive_chat`, `pin_chat` |
| `searchInChat` | 3879 | `search_messages` |
| `attachMessageEffect` | 4045 | `message_effect` |
| `messageReactions` | 4212 | `reaction_list` |
| `translationSetting` | 4302 | `languages` |
| `translateMessage` | 4347 | `translate` |
| `summarizeMessage` | 4356 | `summarize` |
| `transcribeMessage` | 4363 | `transcribe` |
| `translateChat` | 4385 | `set_chat_translation` |
| `translatePending` | 4405 | `translate` |
| `composeAI` | 4437 | `compose_ai` |
| `loadComments` | 4467 | `comments` |
| `refreshCallState` | 4500 | `call_state`, `group_call_state` |
| `nativeCallAction` | 4522 | `call_action` |
| `callPipButton` | 4529 | `call_pip` |
| `drawNativeCall` | 4536 | `call_frames` |
| `groupCallAction` | 4595 | `group_call_action` |
| `groupCallSheet` | 4610 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 4637 | `group_call_frames` |
| `refreshGroupDetails` | 4719 | `group_call_details` |
| `conferenceInvitation` | 4758 | `conference_invitation` |
| `inviteToGroupCall` | 4772 | `contacts` |
| `newCallPanel` | 4806 | `call_link`, `contacts` |
| `showCallLink` | 4880 | `call_link` |
| `callHistoryView` | 4929 | `call_history_delete`, `calls` |
| `articleSheet` | 5045 | `send_article` |
| `checklistSheet` | 5057 | `send_checklist` |
| `articleView` | 5073 | `article` |
| `pollNode` | 5108 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 5190 | `bot_button` |
| `dateActions` | 5283 | `date_reminder` |
| `openTelegramName` | 5614 | `resolve` |
| `openForwardOrigin` | 5624 | `forward_origin` |
| `openBotApp` | 5641 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 5760 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 5788 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 5827 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 5877 | `profile_music_save` |
| `notePlayed` | 5893 | `played` |
| `musicQueue` | 5908 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 5966 | `open_url` |
| `voiceRecorder` | 6044 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 6337 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 6573 | `outbox_remove`, `outbox_retry` |
| `editPending` | 6594 | `outbox_edit` |
| `loadOlder` | 6605 | `comments_older`, `forum_older`, `older` |
| `composer` | 6651 | `typing` |
| `reminderSheet` | 6932 | `premium` |
| `dropEditAttachment` | 7030 | `discard_files` |
| `saveLook` | 7117 | `appearance` |
| `saveWindows` | 7211 | `appearance` |
| `openChatWindow` | 7225 | `system_window` |
| `refreshFloatingWindow` | 7270 | `window_open` |
| `closeWindow` | 7314 | `window_close` |
| `sendFromWindow` | 7493 | `window_send` |
| `chooseBackground` | 7583 | `discard_files`, `set_background` |
| `appearanceSection` | 7666 | `clear_background` |
| `keepUnlocked` | 7737 | `expect_external` |
| `pollSheet` | 7767 | `discard_files`, `send_poll` |
| `shareContactSheet` | 7859 | `send_contact` |
| `chooseFiles` | 7882 | `discard_files`, `pick_files` |
| `addAttachments` | 7939 | `discard_files` |
| `drawAttachments` | 7970 | `discard_files` |
| `send` | 7993 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 8120 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 8415 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 8648 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 8704 | `send_sticker`, `sticker_suggestions` |
| `packView` | 8774 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 8817 | `react` |
| `messageMenu` | 8851 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 8944 | `report_message` |
| `reactionPicker` | 8962 | `reactions` |
| `deletionItems` | 8978 | `delete`, `delete_many` |
| `forwardTo` | 9025 | `share_contacts`, `story_share` |
| `loadContacts` | 9479 | `contacts` |
| `createCommunity` | 9568 | `create_community` |
| `newGroup` | 9595 | `create_group` |
| `addByUsername` | 9614 | `resolve` |
| `contactForm` | 9625 | `add_contact` |
| `deleteContact` | 9642 | `delete_contact` |
| `refreshProfile` | 9655 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 9718 | `contact_card_appearance` |
| `profileView` | 9845 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 10043 | `profile_tab` |
| `manageCommunity` | 10074 | `community_permissions` |
| `inviteCommunityMembers` | 10149 | `contacts` |
| `discussionGroups` | 10189 | `discussion_groups` |
| `communityMembers` | 10208 | `members` |
| `communityMember` | 10294 | `member` |
| `contactPhoto` | 10374 | `contact_photo`, `discard_files` |
| `editNote` | 10398 | `contact_note` |
| `suggestBirthday` | 10407 | `suggest_birthday` |
| `commonGroups` | 10418 | `common_chats` |
| `openShared` | 10431 | `shared_media` |
| `loadSharedPage` | 10446 | `shared_media` |
| `devicesView` | 10516 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 10558 | `approve_login` |
| `scanQRWithCamera` | 10572 | `scan_qr` |
| `pickOnePhoto` | 10585 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 10613 | `scan_qr_photo` |
| `chooseDefaultReaction` | 10635 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 10700 | `discard_files`, `logo_catalogue`, `open_home_icons`, `set_logo_photo` |
| `notificationOptions` | 10763 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 10839 | `notification_status` |
| `telegramNotifications` | 10902 | `notify_reset` |
| `notificationForm` | 10922 | `save_notify_preferences` |
| `reactionNotifications` | 11000 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 11035 | `settings` |
| `chooseSiriChats` | 11048 | `siri_chats` |
| `openNotificationHistory` | 11074 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 11170 | `download_history_locate` |
| `openDownloadHistory` | 11197 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 11232 | `design_return` |
| `welcomeView` | 11238 | `languages`, `settings`, `welcome` |
| `designsSection` | 11314 | `design`, `designs` |
| `settingsView` | 11331 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 11532 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 11573 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 11613 | `set_emoji_status` |
| `myProfileSection` | 11624 | `my_profile`, `save_my_profile` |
| `enableLock` | 11649 | `lock_set` |
| `changeLock` | 11660 | `lock_set` |
| `disableLock` | 11669 | `lock_remove` |
| `lockSection` | 11677 | `lock_now`, `lock_options` |
| `aliasPrompt` | 11695 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 11715 | `unlock`, `unlock_biometric` |
| `chooserView` | 11731 | `choose_account` |
| `connectionAlert` | 11743 | `chats`, `designs`, `launch_ready`, `state` |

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
| `forumListView` | 45 | `forum_manage` |
| `openForumTopic` | 121 | `forum_open` |
| `refreshOpenForum` | 153 | `forum_topic_info` |
| `forumTopicMenu` | 182 | `forum_manage` |
| `openLinkedDiscussion` | 205 | `linked_discussion` |
| `chooseForumTarget` | 212 | `forum_topics` |

## home_icons.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `openHomeIconEditor` | 3 | `discard_files`, `qr_export` |

## media_gallery.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `revealGalleryMessage` | 231 | `gallery_origin` |

## mobile_controls.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `performChatSwipe` | 40 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `installSearchHistory` | 353 | `frequent_peers`, `recent_searches` |
| `showMessageDates` | 479 | `message_read_details` |

## qr_card.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `scanContactQR` | 8 | `discard_files`, `qr_person`, `scan_qr_photo` |
| `contactQR` | 100 | `discard_files`, `qr_code`, `qr_export`, `qr_gifts`, `set_qr_style` |

## stories.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `refreshStories` | 13 | `stories` |
| `storyGroupActions` | 81 | `story_hide` |
| `storyViewer` | 97 | `group_call_action`, `story_delete`, `story_link`, `story_live`, `story_pin`, `story_read`, `story_reply` |
| `storyReact` | 295 | `story_react` |
| `storyViewers` | 305 | `story_viewers` |
| `storyReport` | 318 | `story_report` |
| `composeStory` | 335 | `discard_files` |
| `storyCollage` | 365 | `discard_files` |
| `storyComposePanel` | 461 | `contacts`, `discard_files`, `profile_music_search`, `publish_story`, `story_live`, `story_options` |
| `showStoryBroadcast` | 726 | `story_live` |
| `chatStories` | 787 | `stories` |

## telegram_tools.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `telegramTools` | 3 | `telegram_panel` |
| `authorSheet` | 284 | `telegram_panel` |
| `syncAuthor` | 326 | `telegram_panel` |
| `readMentions` | 410 | `mentions` |
| `applyStatusTint` | 461 | `telegram_panel` |

## wallpapers.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `resolveChatBackdrop` | 144 | `remote_chat_wallpaper` |
| `setWallpaperFollowing` | 212 | `follow_chat_wallpapers` |
| `openWallpaperMenu` | 217 | `apply_chat_wallpaper`, `wallpaper_gallery`, `wallpaper_preview` |
| `editWallpaper` | 305 | `apply_chat_wallpaper`, `discard_files` |

## Eventos que atiende la interfaz web

`accounts`, `appearance`, `archived_unread`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `folders`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `peer_palettes`, `qr`, `read`, `ringtones`, `saved_changed`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 289 llamadas distintas y 40 tipos de evento.
