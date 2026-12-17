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
| `loadStrings` | 471 | `strings` |
| `openAndroidNotification` | 507 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 536 | `account_select`, `chats`, `reply_to_notice` |
| `syncState` | 906 | `chats`, `state` |
| `synchronizingHistory` | 952 | `login_qr_cancel` |
| `back` | 973 | `close` |
| `loginView` | 1214 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1337 | `archived` |
| `fetchFolders` | 1360 | `folders` |
| `drawGlobal` | 1608 | `search_global` |
| `chatsMenu` | 1640 | `account_add`, `saved_messages` |
| `appLifeItems` | 1661 | `quit` |
| `reconnect` | 1668 | `reconnect` |
| `restartApp` | 1672 | `restart` |
| `folderPin` | 1680 | `folder_pin` |
| `pinMoves` | 1686 | `move_pin` |
| `chatMenu` | 1694 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1716 | `tv_share` |
| `chatTools` | 1728 | `tv_disconnect` |
| `leaveItems` | 1754 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1768 | `secret_start` |
| `secretChatSheet` | 1790 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1846 | `mute_chat` |
| `folderSheet` | 1857 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1876 | `pinned` |
| `scheduledList` | 1886 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1916 | `chats_batch` |
| `switchAccount` | 1946 | `account_select` |
| `openChat` | 1954 | `open` |
| `writeDraft` | 2069 | `draft` |
| `newChat` | 2103 | `resolve` |
| `chatView` | 2113 | `read` |
| `loadPinned` | 2190 | `pinned` |
| `jumpTo` | 2226 | `context` |
| `selectionMenu` | 2300 | `forward_many` |
| `joinOpenChat` | 2329 | `join` |
| `conversationMenu` | 2355 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2385 | `search_messages` |
| `translateMessage` | 2603 | `translate` |
| `summarizeMessage` | 2612 | `summarize` |
| `transcribeMessage` | 2619 | `transcribe` |
| `translateChat` | 2641 | `set_chat_translation` |
| `translatePending` | 2661 | `translate` |
| `composeAI` | 2693 | `compose_ai` |
| `loadComments` | 2723 | `comments` |
| `refreshCallState` | 2753 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2775 | `call_action` |
| `callPipButton` | 2782 | `call_pip` |
| `drawNativeCall` | 2789 | `call_frames` |
| `groupCallAction` | 2848 | `group_call_action` |
| `groupCallSheet` | 2863 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 2890 | `group_call_frames` |
| `refreshGroupDetails` | 2972 | `group_call_details` |
| `conferenceInvitation` | 3011 | `conference_invitation` |
| `inviteToGroupCall` | 3025 | `contacts` |
| `callsView` | 3045 | `calls` |
| `articleSheet` | 3099 | `send_article` |
| `checklistSheet` | 3111 | `send_checklist` |
| `articleView` | 3127 | `article` |
| `pollNode` | 3162 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3244 | `bot_button` |
| `openTelegramName` | 3537 | `resolve` |
| `openUrl` | 3545 | `open_url` |
| `voiceRecorder` | 3607 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 3878 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 4072 | `outbox_remove`, `outbox_retry` |
| `editPending` | 4089 | `outbox_edit` |
| `loadOlder` | 4100 | `comments_older`, `forum_older`, `older` |
| `composer` | 4146 | `typing` |
| `saveLook` | 4322 | `appearance` |
| `saveWindows` | 4358 | `appearance` |
| `openChatWindow` | 4372 | `system_window` |
| `refreshFloatingWindow` | 4417 | `window_open` |
| `closeWindow` | 4461 | `window_close` |
| `sendFromWindow` | 4624 | `window_send` |
| `chooseBackground` | 4712 | `discard_files`, `set_background` |
| `appearanceSection` | 4737 | `clear_background` |
| `keepUnlocked` | 4800 | `expect_external` |
| `pollSheet` | 4830 | `discard_files`, `send_poll` |
| `shareContactSheet` | 4922 | `send_contact` |
| `chooseFiles` | 4945 | `discard_files`, `pick_files` |
| `send` | 5043 | `edit`, `send`, `send_files` |
| `stickerPicker` | 5088 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5189 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5223 | `react` |
| `messageMenu` | 5243 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5289 | `report_message` |
| `reactionPicker` | 5307 | `reactions` |
| `deletionItems` | 5323 | `delete`, `delete_many` |
| `forwardTo` | 5370 | `share_contacts`, `story_share` |
| `loadContacts` | 5488 | `contacts` |
| `createCommunity` | 5575 | `create_community` |
| `newGroup` | 5602 | `create_group` |
| `addByUsername` | 5621 | `resolve` |
| `contactForm` | 5632 | `add_contact` |
| `deleteContact` | 5649 | `delete_contact` |
| `refreshProfile` | 5662 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5717 | `contact_card_appearance` |
| `profileView` | 5816 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 5989 | `profile_tab` |
| `manageCommunity` | 6020 | `community_permissions` |
| `inviteCommunityMembers` | 6095 | `contacts` |
| `discussionGroups` | 6135 | `discussion_groups` |
| `communityMembers` | 6154 | `members` |
| `communityMember` | 6240 | `member` |
| `contactPhoto` | 6320 | `contact_photo`, `discard_files` |
| `editNote` | 6344 | `contact_note` |
| `suggestBirthday` | 6353 | `suggest_birthday` |
| `commonGroups` | 6364 | `common_chats` |
| `openShared` | 6373 | `shared_media` |
| `loadSharedPage` | 6385 | `shared_media` |
| `devicesView` | 6443 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6484 | `approve_login` |
| `scanLogin` | 6493 | `scan_qr` |
| `pickOnePhoto` | 6500 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6528 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6548 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6613 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6664 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6740 | `notification_status` |
| `telegramNotifications` | 6803 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 6825 | `save_notify_preferences` |
| `reactionNotifications` | 6903 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 6938 | `settings` |
| `chooseSiriChats` | 6951 | `siri_chats` |
| `openNotificationHistory` | 6977 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 7073 | `download_history_locate` |
| `openDownloadHistory` | 7100 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7134 | `design_return` |
| `welcomeView` | 7140 | `languages`, `settings`, `welcome` |
| `designsSection` | 7216 | `design`, `designs` |
| `settingsView` | 7232 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7400 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7440 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7476 | `set_emoji_status` |
| `myProfileSection` | 7487 | `my_profile`, `save_my_profile` |
| `enableLock` | 7509 | `lock_set` |
| `changeLock` | 7520 | `lock_set` |
| `disableLock` | 7529 | `lock_remove` |
| `lockSection` | 7537 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7555 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7575 | `unlock`, `unlock_biometric` |
| `chooserView` | 7591 | `choose_account` |
| `connectionAlert` | 7603 | `chats`, `designs`, `launch_ready`, `state` |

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
| `revealGalleryMessage` | 225 | `gallery_origin` |

## mobile_controls.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `performChatSwipe` | 40 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `installSearchHistory` | 172 | `frequent_peers`, `recent_searches` |
| `showMessageDates` | 253 | `message_read_details` |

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

`accounts`, `appearance`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `forum_topics`, `group_call`, `header`, `history`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 237 llamadas distintas y 34 tipos de evento.
