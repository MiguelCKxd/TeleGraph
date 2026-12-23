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
| `loadStrings` | 650 | `strings` |
| `openAndroidNotification` | 686 | `account_select`, `choose_account`, `take_notification_chat` |
| `readChatList` | 739 | `archived_unread`, `chats` |
| `EVENTS` | 783 | `account_select`, `reply_to_notice` |
| `syncState` | 1257 | `state` |
| `closeMainPane` | 1307 | `close` |
| `synchronizingHistory` | 1389 | `login_qr_cancel` |
| `loginView` | 1655 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1886 | `archived` |
| `fetchFolders` | 1910 | `folders` |
| `folderTabMenu` | 1965 | `folder_bulk` |
| `reorderChatTabs` | 1999 | `reorder_folders` |
| `designMenu` | 2562 | `design` |
| `chatsMenu` | 2572 | `account_add`, `saved_messages` |
| `appLifeItems` | 2598 | `quit` |
| `reconnect` | 2605 | `reconnect` |
| `restartApp` | 2609 | `restart` |
| `folderPin` | 2617 | `folder_pin` |
| `pinMoves` | 2623 | `move_pin` |
| `peekChat` | 2651 | `telegram_panel` |
| `accountMenuLabel` | 2678 | `telegram_panel` |
| `chatMenu` | 2697 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 2721 | `tv_share` |
| `chatTools` | 2733 | `tv_disconnect` |
| `leaveItems` | 2767 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 2781 | `secret_start` |
| `secretChatSheet` | 2803 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2859 | `mute_chat` |
| `folderSheet` | 2870 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2889 | `pinned` |
| `scheduledList` | 2904 | `note_reminder`, `scheduled`, `scheduled_action`, `scheduled_edit` |
| `chatSelectionMenu` | 2977 | `chats_batch` |
| `switchAccount` | 3007 | `account_select` |
| `openChat` | 3015 | `open`, `saved_view` |
| `refreshOpenChat` | 3066 | `open` |
| `openAtUnread` | 3153 | `unread` |
| `loadNewer` | 3181 | `newer` |
| `showLatest` | 3209 | `open` |
| `writeDraft` | 3331 | `draft` |
| `newChat` | 3365 | `resolve` |
| `savedMenu` | 3408 | `saved_view` |
| `loadSavedTitles` | 3437 | `saved_tags` |
| `editSavedTitle` | 3455 | `saved_tag_title` |
| `savedTagEditor` | 3468 | `saved_tag`, `saved_tags` |
| `savedBrowser` | 3513 | `saved_order`, `saved_pin`, `saved_tags` |
| `chatView` | 3673 | `read` |
| `acknowledgeReactions` | 3803 | `unread_reactions` |
| `loadPinned` | 3867 | `pinned` |
| `jumpTo` | 3903 | `context` |
| `selectionMenu` | 3986 | `forward_many` |
| `joinOpenChat` | 4015 | `join` |
| `conversationMenu` | 4041 | `archive_chat`, `pin_chat` |
| `searchInChat` | 4072 | `search_messages` |
| `attachMessageEffect` | 4238 | `message_effect` |
| `messageReactions` | 4405 | `reaction_list` |
| `translationSetting` | 4495 | `languages` |
| `translateMessage` | 4540 | `translate` |
| `summarizeMessage` | 4549 | `summarize` |
| `transcribeMessage` | 4556 | `transcribe` |
| `translateChat` | 4578 | `set_chat_translation` |
| `translatePending` | 4598 | `translate` |
| `composeAI` | 4630 | `compose_ai` |
| `loadComments` | 4660 | `comments` |
| `refreshCallState` | 4693 | `call_state`, `group_call_state` |
| `nativeCallAction` | 4723 | `call_action` |
| `callPipButton` | 4730 | `call_pip` |
| `drawNativeCall` | 4737 | `call_frames` |
| `groupCallAction` | 4797 | `group_call_action` |
| `groupCallSheet` | 4812 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 4839 | `group_call_frames` |
| `refreshGroupDetails` | 4921 | `group_call_details` |
| `conferenceInvitation` | 4960 | `conference_invitation` |
| `inviteToGroupCall` | 4974 | `contacts` |
| `newCallPanel` | 5008 | `call_link`, `contacts` |
| `showCallLink` | 5082 | `call_link` |
| `callHistoryView` | 5131 | `call_history_delete`, `calls` |
| `articleSheet` | 5247 | `send_article` |
| `checklistSheet` | 5259 | `send_checklist` |
| `articleView` | 5275 | `article` |
| `pollNode` | 5310 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 5392 | `bot_button` |
| `dateActions` | 5485 | `date_reminder` |
| `openTelegramName` | 5816 | `resolve` |
| `openForwardOrigin` | 5826 | `forward_origin` |
| `openBotApp` | 5843 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 5962 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 5990 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `chooseProfileSong` | 6029 | `profile_music_save`, `profile_music_search` |
| `addSongFromChat` | 6079 | `profile_music_save` |
| `notePlayed` | 6095 | `played` |
| `musicQueue` | 6110 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 6168 | `open_url` |
| `voiceRecorder` | 6246 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 6546 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 6782 | `outbox_remove`, `outbox_retry` |
| `editPending` | 6803 | `outbox_edit` |
| `loadOlder` | 6814 | `comments_older`, `forum_older`, `older` |
| `composer` | 6864 | `typing` |
| `reminderSheet` | 7145 | `premium` |
| `dropEditAttachment` | 7243 | `discard_files` |
| `saveLook` | 7330 | `appearance` |
| `saveWindows` | 7424 | `appearance` |
| `openChatWindow` | 7438 | `system_window` |
| `refreshFloatingWindow` | 7483 | `window_open` |
| `closeWindow` | 7536 | `window_close` |
| `sendFromWindow` | 7719 | `window_send` |
| `chooseBackground` | 7809 | `discard_files`, `set_background` |
| `appearanceSection` | 7892 | `clear_background` |
| `keepUnlocked` | 7963 | `expect_external` |
| `pollSheet` | 7993 | `discard_files`, `send_poll` |
| `shareContactSheet` | 8085 | `send_contact` |
| `chooseFiles` | 8108 | `discard_files`, `pick_files` |
| `addAttachments` | 8165 | `discard_files` |
| `drawAttachments` | 8196 | `discard_files` |
| `send` | 8219 | `edit`, `note_reminder`, `scheduled_edit`, `send`, `send_files` |
| `stickerPicker` | 8346 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 8641 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 8874 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 8930 | `send_sticker`, `sticker_suggestions` |
| `packView` | 9000 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 9043 | `react` |
| `messageMenu` | 9077 | `message_packs`, `message_read_details`, `pin_message`, `save_to_saved` |
| `reportMessage` | 9176 | `report_message` |
| `reactionPicker` | 9194 | `reactions` |
| `deletionItems` | 9210 | `delete`, `delete_many` |
| `forwardTo` | 9257 | `share_contacts`, `story_share` |
| `loadContacts` | 9712 | `contacts` |
| `createCommunity` | 9801 | `create_community` |
| `newGroup` | 9828 | `create_group` |
| `addByUsername` | 9847 | `resolve` |
| `contactForm` | 9858 | `add_contact` |
| `deleteContact` | 9875 | `delete_contact` |
| `refreshProfile` | 9888 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 9951 | `contact_card_appearance` |
| `profileView` | 10078 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 10276 | `profile_tab` |
| `manageCommunity` | 10307 | `community_permissions` |
| `inviteCommunityMembers` | 10382 | `contacts` |
| `discussionGroups` | 10422 | `discussion_groups` |
| `communityMembers` | 10441 | `members` |
| `communityMember` | 10527 | `member` |
| `contactPhoto` | 10607 | `contact_photo`, `discard_files` |
| `editNote` | 10631 | `contact_note` |
| `suggestBirthday` | 10640 | `suggest_birthday` |
| `commonGroups` | 10651 | `common_chats` |
| `openShared` | 10664 | `shared_media` |
| `loadSharedPage` | 10679 | `shared_media` |
| `devicesView` | 10749 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 10791 | `approve_login` |
| `scanQRWithCamera` | 10805 | `scan_qr` |
| `pickOnePhoto` | 10818 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 10846 | `scan_qr_photo` |
| `chooseDefaultReaction` | 10868 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 10933 | `discard_files`, `logo_catalogue`, `open_home_icons`, `set_logo_photo` |
| `notificationOptions` | 10996 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 11072 | `notification_status` |
| `telegramNotifications` | 11135 | `notify_reset` |
| `notificationForm` | 11155 | `save_notify_preferences` |
| `reactionNotifications` | 11233 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 11268 | `settings` |
| `chooseSiriChats` | 11281 | `siri_chats` |
| `openNotificationHistory` | 11307 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 11403 | `download_history_locate` |
| `openDownloadHistory` | 11430 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 11465 | `design_return` |
| `welcomeView` | 11471 | `languages`, `settings`, `welcome` |
| `designsSection` | 11547 | `design`, `designs` |
| `settingsView` | 11564 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 11765 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 11806 | `global_privacy`, `premium_settings`, `set_emoji_status` |
| `chooseEmojiStatus` | 11846 | `set_emoji_status` |
| `myProfileSection` | 11857 | `my_profile`, `save_my_profile` |
| `enableLock` | 11882 | `lock_set` |
| `changeLock` | 11893 | `lock_set` |
| `disableLock` | 11902 | `lock_remove` |
| `lockSection` | 11910 | `lock_now`, `lock_options` |
| `aliasPrompt` | 11928 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 11948 | `unlock`, `unlock_biometric` |
| `chooserView` | 11964 | `choose_account` |
| `connectionAlert` | 11976 | `designs`, `launch_ready`, `state` |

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
| `revealGalleryMessage` | 234 | `gallery_origin` |

## mobile_controls.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `performChatSwipe` | 46 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `installSearchHistory` | 380 | `frequent_peers`, `recent_searches` |
| `showMessageDates` | 506 | `message_read_details` |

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
| `storyReact` | 302 | `story_react` |
| `storyViewers` | 312 | `story_viewers` |
| `storyReport` | 325 | `story_report` |
| `composeStory` | 342 | `discard_files` |
| `storyCollage` | 372 | `discard_files` |
| `storyComposePanel` | 468 | `contacts`, `discard_files`, `profile_music_search`, `publish_story`, `story_live`, `story_options` |
| `showStoryBroadcast` | 733 | `story_live` |
| `chatStories` | 794 | `stories` |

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
