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
| `syncState` | 902 | `chats`, `state` |
| `synchronizingHistory` | 948 | `login_qr_cancel` |
| `back` | 969 | `close` |
| `loginView` | 1204 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1320 | `archived` |
| `fetchFolders` | 1343 | `folders` |
| `drawGlobal` | 1578 | `search_global` |
| `chatsMenu` | 1610 | `account_add`, `saved_messages` |
| `appLifeItems` | 1631 | `quit` |
| `reconnect` | 1638 | `reconnect` |
| `restartApp` | 1642 | `restart` |
| `folderPin` | 1650 | `folder_pin` |
| `pinMoves` | 1656 | `move_pin` |
| `chatMenu` | 1664 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1686 | `tv_share` |
| `chatTools` | 1698 | `tv_disconnect` |
| `leaveItems` | 1724 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1738 | `secret_start` |
| `secretChatSheet` | 1760 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1816 | `mute_chat` |
| `folderSheet` | 1827 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1846 | `pinned` |
| `scheduledList` | 1856 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1886 | `chats_batch` |
| `switchAccount` | 1916 | `account_select` |
| `openChat` | 1924 | `open` |
| `writeDraft` | 2039 | `draft` |
| `newChat` | 2073 | `resolve` |
| `chatView` | 2083 | `read` |
| `loadPinned` | 2158 | `pinned` |
| `jumpTo` | 2194 | `context` |
| `selectionMenu` | 2268 | `forward_many` |
| `conversationMenu` | 2293 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2323 | `search_messages` |
| `translateMessage` | 2541 | `translate` |
| `summarizeMessage` | 2550 | `summarize` |
| `transcribeMessage` | 2557 | `transcribe` |
| `translateChat` | 2579 | `set_chat_translation` |
| `translatePending` | 2599 | `translate` |
| `composeAI` | 2631 | `compose_ai` |
| `loadComments` | 2661 | `comments` |
| `refreshCallState` | 2691 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2713 | `call_action` |
| `callPipButton` | 2720 | `call_pip` |
| `drawNativeCall` | 2727 | `call_frames` |
| `groupCallAction` | 2786 | `group_call_action` |
| `groupCallSheet` | 2801 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 2828 | `group_call_frames` |
| `refreshGroupDetails` | 2910 | `group_call_details` |
| `conferenceInvitation` | 2949 | `conference_invitation` |
| `inviteToGroupCall` | 2963 | `contacts` |
| `callsView` | 2983 | `calls` |
| `articleSheet` | 3037 | `send_article` |
| `checklistSheet` | 3049 | `send_checklist` |
| `articleView` | 3065 | `article` |
| `pollNode` | 3100 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3182 | `bot_button` |
| `openTelegramName` | 3475 | `resolve` |
| `openUrl` | 3483 | `open_url` |
| `voiceRecorder` | 3545 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 3816 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 3975 | `outbox_remove`, `outbox_retry` |
| `editPending` | 3992 | `outbox_edit` |
| `loadOlder` | 4003 | `comments_older`, `forum_older`, `older` |
| `composer` | 4049 | `typing` |
| `saveLook` | 4225 | `appearance` |
| `saveWindows` | 4261 | `appearance` |
| `openChatWindow` | 4275 | `system_window` |
| `refreshFloatingWindow` | 4320 | `window_open` |
| `closeWindow` | 4364 | `window_close` |
| `sendFromWindow` | 4527 | `window_send` |
| `chooseBackground` | 4615 | `discard_files`, `set_background` |
| `appearanceSection` | 4640 | `clear_background` |
| `keepUnlocked` | 4703 | `expect_external` |
| `pollSheet` | 4733 | `discard_files`, `send_poll` |
| `shareContactSheet` | 4825 | `send_contact` |
| `chooseFiles` | 4848 | `discard_files`, `pick_files` |
| `send` | 4946 | `edit`, `send`, `send_files` |
| `stickerPicker` | 4991 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5092 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5126 | `react` |
| `messageMenu` | 5146 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5192 | `report_message` |
| `reactionPicker` | 5210 | `reactions` |
| `deletionItems` | 5226 | `delete`, `delete_many` |
| `forwardTo` | 5273 | `share_contacts`, `story_share` |
| `loadContacts` | 5391 | `contacts` |
| `createCommunity` | 5478 | `create_community` |
| `newGroup` | 5505 | `create_group` |
| `addByUsername` | 5524 | `resolve` |
| `contactForm` | 5535 | `add_contact` |
| `deleteContact` | 5552 | `delete_contact` |
| `refreshProfile` | 5565 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5620 | `contact_card_appearance` |
| `profileView` | 5719 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 5892 | `profile_tab` |
| `manageCommunity` | 5923 | `community_permissions` |
| `inviteCommunityMembers` | 5998 | `contacts` |
| `discussionGroups` | 6038 | `discussion_groups` |
| `communityMembers` | 6057 | `members` |
| `communityMember` | 6143 | `member` |
| `contactPhoto` | 6223 | `contact_photo`, `discard_files` |
| `editNote` | 6247 | `contact_note` |
| `suggestBirthday` | 6256 | `suggest_birthday` |
| `commonGroups` | 6267 | `common_chats` |
| `openShared` | 6276 | `shared_media` |
| `loadSharedPage` | 6288 | `shared_media` |
| `devicesView` | 6346 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6387 | `approve_login` |
| `scanLogin` | 6396 | `scan_qr` |
| `pickOnePhoto` | 6403 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6431 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6451 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6516 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6567 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6643 | `notification_status` |
| `telegramNotifications` | 6706 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 6728 | `save_notify_preferences` |
| `reactionNotifications` | 6806 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 6841 | `settings` |
| `chooseSiriChats` | 6854 | `siri_chats` |
| `openNotificationHistory` | 6880 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 6976 | `download_history_locate` |
| `openDownloadHistory` | 7003 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7037 | `design_return` |
| `welcomeView` | 7043 | `languages`, `settings`, `welcome` |
| `designsSection` | 7119 | `design`, `designs` |
| `settingsView` | 7135 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7303 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7343 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7379 | `set_emoji_status` |
| `myProfileSection` | 7390 | `my_profile`, `save_my_profile` |
| `enableLock` | 7412 | `lock_set` |
| `changeLock` | 7423 | `lock_set` |
| `disableLock` | 7432 | `lock_remove` |
| `lockSection` | 7440 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7458 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7478 | `unlock`, `unlock_biometric` |
| `chooserView` | 7494 | `choose_account` |
| `connectionAlert` | 7506 | `chats`, `designs`, `launch_ready`, `state` |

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
