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
| `loadStrings` | 482 | `strings` |
| `openAndroidNotification` | 518 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 547 | `account_select`, `archived_unread`, `chats`, `reply_to_notice` |
| `syncState` | 928 | `chats`, `state` |
| `synchronizingHistory` | 974 | `login_qr_cancel` |
| `back` | 995 | `close` |
| `loginView` | 1240 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1397 | `archived` |
| `fetchFolders` | 1420 | `folders` |
| `globalSection` | 1797 | `search_global` |
| `chatsMenu` | 1840 | `account_add`, `saved_messages` |
| `appLifeItems` | 1863 | `quit` |
| `reconnect` | 1870 | `reconnect` |
| `restartApp` | 1874 | `restart` |
| `folderPin` | 1882 | `folder_pin` |
| `pinMoves` | 1888 | `move_pin` |
| `chatMenu` | 1896 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1918 | `tv_share` |
| `chatTools` | 1930 | `tv_disconnect` |
| `leaveItems` | 1956 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1970 | `secret_start` |
| `secretChatSheet` | 1992 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 2048 | `mute_chat` |
| `folderSheet` | 2059 | `chats_batch`, `folder_membership` |
| `pinnedList` | 2078 | `pinned` |
| `scheduledList` | 2093 | `note_reminder`, `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 2140 | `chats_batch` |
| `switchAccount` | 2170 | `account_select` |
| `openChat` | 2178 | `open` |
| `refreshOpenChat` | 2212 | `open` |
| `openAtUnread` | 2286 | `unread` |
| `loadNewer` | 2314 | `newer` |
| `showLatest` | 2337 | `open` |
| `writeDraft` | 2455 | `draft` |
| `newChat` | 2489 | `resolve` |
| `chatView` | 2499 | `read` |
| `loadPinned` | 2586 | `pinned` |
| `jumpTo` | 2622 | `context` |
| `selectionMenu` | 2700 | `forward_many` |
| `joinOpenChat` | 2729 | `join` |
| `conversationMenu` | 2755 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2785 | `search_messages` |
| `attachMessageEffect` | 2940 | `message_effect` |
| `translateMessage` | 3130 | `translate` |
| `summarizeMessage` | 3139 | `summarize` |
| `transcribeMessage` | 3146 | `transcribe` |
| `translateChat` | 3168 | `set_chat_translation` |
| `translatePending` | 3188 | `translate` |
| `composeAI` | 3220 | `compose_ai` |
| `loadComments` | 3250 | `comments` |
| `refreshCallState` | 3280 | `call_state`, `group_call_state` |
| `nativeCallAction` | 3302 | `call_action` |
| `callPipButton` | 3309 | `call_pip` |
| `drawNativeCall` | 3316 | `call_frames` |
| `groupCallAction` | 3375 | `group_call_action` |
| `groupCallSheet` | 3390 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3417 | `group_call_frames` |
| `refreshGroupDetails` | 3499 | `group_call_details` |
| `conferenceInvitation` | 3538 | `conference_invitation` |
| `inviteToGroupCall` | 3552 | `contacts` |
| `callsView` | 3572 | `calls` |
| `articleSheet` | 3626 | `send_article` |
| `checklistSheet` | 3638 | `send_checklist` |
| `articleView` | 3654 | `article` |
| `pollNode` | 3689 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3771 | `bot_button` |
| `dateActions` | 3864 | `date_reminder` |
| `openTelegramName` | 4193 | `resolve` |
| `openForwardOrigin` | 4203 | `forward_origin` |
| `openBotApp` | 4220 | `mini_app_open`, `mini_app_session` |
| `greetingCard` | 4339 | `greeting`, `send_sticker` |
| `editBusinessIntro` | 4367 | `business_intro`, `sticker_documents`, `sticker_packs` |
| `musicQueue` | 4405 | `profile_music_ids`, `profile_music_save` |
| `openUrl` | 4450 | `open_url` |
| `voiceRecorder` | 4512 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 4804 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 5017 | `outbox_remove`, `outbox_retry` |
| `editPending` | 5034 | `outbox_edit` |
| `loadOlder` | 5045 | `comments_older`, `forum_older`, `older` |
| `composer` | 5091 | `typing` |
| `reminderSheet` | 5358 | `premium` |
| `dropEditAttachment` | 5447 | `discard_files` |
| `saveLook` | 5521 | `appearance` |
| `saveWindows` | 5557 | `appearance` |
| `openChatWindow` | 5571 | `system_window` |
| `refreshFloatingWindow` | 5616 | `window_open` |
| `closeWindow` | 5660 | `window_close` |
| `sendFromWindow` | 5839 | `window_send` |
| `chooseBackground` | 5927 | `discard_files`, `set_background` |
| `appearanceSection` | 5952 | `clear_background` |
| `keepUnlocked` | 6015 | `expect_external` |
| `pollSheet` | 6045 | `discard_files`, `send_poll` |
| `shareContactSheet` | 6137 | `send_contact` |
| `chooseFiles` | 6160 | `discard_files`, `pick_files` |
| `addAttachments` | 6214 | `discard_files` |
| `drawAttachments` | 6245 | `discard_files` |
| `send` | 6266 | `edit`, `note_reminder`, `send`, `send_files` |
| `stickerPicker` | 6387 | `send_sticker`, `sticker_documents`, `sticker_manage`, `sticker_packs`, `sticker_search` |
| `stickerLibrary` | 6669 | `sticker_documents`, `sticker_library`, `sticker_manage` |
| `createWebSticker` | 6902 | `sticker_create`, `sticker_owned` |
| `draftStickerSuggestions` | 6958 | `send_sticker`, `sticker_suggestions` |
| `packView` | 7028 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 7071 | `react` |
| `messageMenu` | 7092 | `message_packs`, `pin_message`, `profile_music_save`, `save_to_saved` |
| `reportMessage` | 7155 | `report_message` |
| `reactionPicker` | 7173 | `reactions` |
| `deletionItems` | 7189 | `delete`, `delete_many` |
| `forwardTo` | 7236 | `share_contacts`, `story_share` |
| `loadContacts` | 7354 | `contacts` |
| `createCommunity` | 7441 | `create_community` |
| `newGroup` | 7468 | `create_group` |
| `addByUsername` | 7487 | `resolve` |
| `contactForm` | 7498 | `add_contact` |
| `deleteContact` | 7515 | `delete_contact` |
| `refreshProfile` | 7528 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 7591 | `contact_card_appearance` |
| `profileView` | 7690 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 7868 | `profile_tab` |
| `manageCommunity` | 7897 | `community_permissions` |
| `inviteCommunityMembers` | 7972 | `contacts` |
| `discussionGroups` | 8012 | `discussion_groups` |
| `communityMembers` | 8031 | `members` |
| `communityMember` | 8117 | `member` |
| `contactPhoto` | 8197 | `contact_photo`, `discard_files` |
| `editNote` | 8221 | `contact_note` |
| `suggestBirthday` | 8230 | `suggest_birthday` |
| `commonGroups` | 8241 | `common_chats` |
| `openShared` | 8250 | `shared_media` |
| `loadSharedPage` | 8262 | `shared_media` |
| `devicesView` | 8320 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 8361 | `approve_login` |
| `scanLogin` | 8370 | `scan_qr` |
| `pickOnePhoto` | 8377 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 8405 | `scan_qr_photo` |
| `chooseDefaultReaction` | 8425 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 8490 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 8541 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 8617 | `notification_status` |
| `telegramNotifications` | 8680 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 8702 | `save_notify_preferences` |
| `reactionNotifications` | 8780 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 8815 | `settings` |
| `chooseSiriChats` | 8828 | `siri_chats` |
| `openNotificationHistory` | 8854 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 8950 | `download_history_locate` |
| `openDownloadHistory` | 8977 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 9011 | `design_return` |
| `welcomeView` | 9017 | `languages`, `settings`, `welcome` |
| `designsSection` | 9093 | `design`, `designs` |
| `settingsView` | 9109 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 9277 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 9317 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 9353 | `set_emoji_status` |
| `myProfileSection` | 9364 | `my_profile`, `save_my_profile` |
| `enableLock` | 9386 | `lock_set` |
| `changeLock` | 9397 | `lock_set` |
| `disableLock` | 9406 | `lock_remove` |
| `lockSection` | 9414 | `lock_now`, `lock_options` |
| `aliasPrompt` | 9432 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 9452 | `unlock`, `unlock_biometric` |
| `chooserView` | 9468 | `choose_account` |
| `connectionAlert` | 9480 | `chats`, `designs`, `launch_ready`, `state` |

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

**Total**: 257 llamadas distintas y 37 tipos de evento.
