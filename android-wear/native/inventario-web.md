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
| `loadStrings` | 473 | `strings` |
| `openAndroidNotification` | 509 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 538 | `account_select`, `chats`, `reply_to_notice` |
| `syncState` | 905 | `chats`, `state` |
| `synchronizingHistory` | 951 | `login_qr_cancel` |
| `back` | 972 | `close` |
| `loginView` | 1214 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1339 | `archived` |
| `fetchFolders` | 1362 | `folders` |
| `globalSection` | 1616 | `search_global` |
| `chatsMenu` | 1659 | `account_add`, `saved_messages` |
| `appLifeItems` | 1680 | `quit` |
| `reconnect` | 1687 | `reconnect` |
| `restartApp` | 1691 | `restart` |
| `folderPin` | 1699 | `folder_pin` |
| `pinMoves` | 1705 | `move_pin` |
| `chatMenu` | 1713 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1735 | `tv_share` |
| `chatTools` | 1747 | `tv_disconnect` |
| `leaveItems` | 1773 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1787 | `secret_start` |
| `secretChatSheet` | 1809 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1865 | `mute_chat` |
| `folderSheet` | 1876 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1895 | `pinned` |
| `scheduledList` | 1905 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1935 | `chats_batch` |
| `switchAccount` | 1965 | `account_select` |
| `openChat` | 1973 | `open` |
| `refreshOpenChat` | 2007 | `open` |
| `openAtUnread` | 2081 | `unread` |
| `loadNewer` | 2109 | `newer` |
| `showLatest` | 2132 | `open` |
| `writeDraft` | 2241 | `draft` |
| `newChat` | 2275 | `resolve` |
| `chatView` | 2285 | `read` |
| `loadPinned` | 2369 | `pinned` |
| `jumpTo` | 2405 | `context` |
| `selectionMenu` | 2483 | `forward_many` |
| `joinOpenChat` | 2512 | `join` |
| `conversationMenu` | 2538 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2568 | `search_messages` |
| `translateMessage` | 2786 | `translate` |
| `summarizeMessage` | 2795 | `summarize` |
| `transcribeMessage` | 2802 | `transcribe` |
| `translateChat` | 2824 | `set_chat_translation` |
| `translatePending` | 2844 | `translate` |
| `composeAI` | 2876 | `compose_ai` |
| `loadComments` | 2907 | `comments` |
| `refreshCallState` | 2937 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2959 | `call_action` |
| `callPipButton` | 2966 | `call_pip` |
| `drawNativeCall` | 2973 | `call_frames` |
| `groupCallAction` | 3032 | `group_call_action` |
| `groupCallSheet` | 3047 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 3074 | `group_call_frames` |
| `refreshGroupDetails` | 3156 | `group_call_details` |
| `conferenceInvitation` | 3195 | `conference_invitation` |
| `inviteToGroupCall` | 3209 | `contacts` |
| `callsView` | 3229 | `calls` |
| `articleSheet` | 3283 | `send_article` |
| `checklistSheet` | 3295 | `send_checklist` |
| `articleView` | 3311 | `article` |
| `pollNode` | 3346 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3428 | `bot_button` |
| `openTelegramName` | 3726 | `resolve` |
| `openUrl` | 3734 | `open_url` |
| `voiceRecorder` | 3796 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 4079 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 4292 | `outbox_remove`, `outbox_retry` |
| `editPending` | 4309 | `outbox_edit` |
| `loadOlder` | 4320 | `comments_older`, `forum_older`, `older` |
| `composer` | 4366 | `typing` |
| `saveLook` | 4559 | `appearance` |
| `saveWindows` | 4595 | `appearance` |
| `openChatWindow` | 4609 | `system_window` |
| `refreshFloatingWindow` | 4654 | `window_open` |
| `closeWindow` | 4698 | `window_close` |
| `sendFromWindow` | 4861 | `window_send` |
| `chooseBackground` | 4949 | `discard_files`, `set_background` |
| `appearanceSection` | 4974 | `clear_background` |
| `keepUnlocked` | 5037 | `expect_external` |
| `pollSheet` | 5067 | `discard_files`, `send_poll` |
| `shareContactSheet` | 5159 | `send_contact` |
| `chooseFiles` | 5182 | `discard_files`, `pick_files` |
| `send` | 5280 | `edit`, `send`, `send_files` |
| `stickerPicker` | 5325 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5426 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5460 | `react` |
| `messageMenu` | 5480 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5528 | `report_message` |
| `reactionPicker` | 5546 | `reactions` |
| `deletionItems` | 5562 | `delete`, `delete_many` |
| `forwardTo` | 5609 | `share_contacts`, `story_share` |
| `loadContacts` | 5727 | `contacts` |
| `createCommunity` | 5814 | `create_community` |
| `newGroup` | 5841 | `create_group` |
| `addByUsername` | 5860 | `resolve` |
| `contactForm` | 5871 | `add_contact` |
| `deleteContact` | 5888 | `delete_contact` |
| `refreshProfile` | 5901 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5964 | `contact_card_appearance` |
| `profileView` | 6063 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 6237 | `profile_tab` |
| `manageCommunity` | 6268 | `community_permissions` |
| `inviteCommunityMembers` | 6343 | `contacts` |
| `discussionGroups` | 6383 | `discussion_groups` |
| `communityMembers` | 6402 | `members` |
| `communityMember` | 6488 | `member` |
| `contactPhoto` | 6568 | `contact_photo`, `discard_files` |
| `editNote` | 6592 | `contact_note` |
| `suggestBirthday` | 6601 | `suggest_birthday` |
| `commonGroups` | 6612 | `common_chats` |
| `openShared` | 6621 | `shared_media` |
| `loadSharedPage` | 6633 | `shared_media` |
| `devicesView` | 6691 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6732 | `approve_login` |
| `scanLogin` | 6741 | `scan_qr` |
| `pickOnePhoto` | 6748 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6776 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6796 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6861 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6912 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6988 | `notification_status` |
| `telegramNotifications` | 7051 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 7073 | `save_notify_preferences` |
| `reactionNotifications` | 7151 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 7186 | `settings` |
| `chooseSiriChats` | 7199 | `siri_chats` |
| `openNotificationHistory` | 7225 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 7321 | `download_history_locate` |
| `openDownloadHistory` | 7348 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7382 | `design_return` |
| `welcomeView` | 7388 | `languages`, `settings`, `welcome` |
| `designsSection` | 7464 | `design`, `designs` |
| `settingsView` | 7480 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7648 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7688 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7724 | `set_emoji_status` |
| `myProfileSection` | 7735 | `my_profile`, `save_my_profile` |
| `enableLock` | 7757 | `lock_set` |
| `changeLock` | 7768 | `lock_set` |
| `disableLock` | 7777 | `lock_remove` |
| `lockSection` | 7785 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7803 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7823 | `unlock`, `unlock_biometric` |
| `chooserView` | 7839 | `choose_account` |
| `connectionAlert` | 7851 | `chats`, `designs`, `launch_ready`, `state` |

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
| `showMessageDates` | 254 | `message_read_details` |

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

`accounts`, `appearance`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `forum_topics`, `group_call`, `header`, `history`, `history_error`, `lock`, `message`, `message_notice`, `native_call`, `news_settings`, `notice_revoked`, `notification_route`, `outbox`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 239 llamadas distintas y 35 tipos de evento.
