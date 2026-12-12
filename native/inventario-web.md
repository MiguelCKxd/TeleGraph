# Inventario de la interfaz web del móvil (4.0)

Generado por `tools/web_inventory.py`; no editar a mano. Cada fila es una función de la interfaz web
que llama al núcleo. La interfaz nativa (SwiftUI y Compose) tiene que cubrirlas todas antes de retirar
la web del móvil. `*` marca un nombre construido en tiempo de ejecución (`api('download_' + acción)`).

## app.js

| Función | Línea | Llamadas al núcleo |
|---|---|---|
| `loadStrings` | 471 | `strings` |
| `openAndroidNotification` | 507 | `account_select`, `choose_account`, `take_notification_chat` |
| `EVENTS` | 536 | `account_select`, `chats`, `reply_to_notice` |
| `syncState` | 900 | `chats`, `state` |
| `synchronizingHistory` | 946 | `login_qr_cancel` |
| `back` | 967 | `close` |
| `loginView` | 1202 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1318 | `archived` |
| `fetchFolders` | 1341 | `folders` |
| `drawGlobal` | 1576 | `search_global` |
| `chatsMenu` | 1608 | `account_add`, `saved_messages` |
| `appLifeItems` | 1629 | `quit` |
| `reconnect` | 1636 | `reconnect` |
| `restartApp` | 1640 | `restart` |
| `folderPin` | 1648 | `folder_pin` |
| `pinMoves` | 1654 | `move_pin` |
| `chatMenu` | 1662 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1684 | `tv_share` |
| `chatTools` | 1696 | `tv_disconnect` |
| `leaveItems` | 1722 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1736 | `secret_start` |
| `secretChatSheet` | 1758 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1814 | `mute_chat` |
| `folderSheet` | 1825 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1844 | `pinned` |
| `scheduledList` | 1854 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1884 | `chats_batch` |
| `switchAccount` | 1914 | `account_select` |
| `openChat` | 1922 | `open` |
| `writeDraft` | 2037 | `draft` |
| `newChat` | 2071 | `resolve` |
| `chatView` | 2081 | `read` |
| `loadPinned` | 2156 | `pinned` |
| `jumpTo` | 2192 | `context` |
| `selectionMenu` | 2266 | `forward_many` |
| `conversationMenu` | 2291 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2321 | `search_messages` |
| `translateMessage` | 2539 | `translate` |
| `summarizeMessage` | 2548 | `summarize` |
| `transcribeMessage` | 2555 | `transcribe` |
| `translateChat` | 2577 | `set_chat_translation` |
| `translatePending` | 2597 | `translate` |
| `composeAI` | 2629 | `compose_ai` |
| `loadComments` | 2658 | `comments` |
| `refreshCallState` | 2688 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2710 | `call_action` |
| `callPipButton` | 2717 | `call_pip` |
| `drawNativeCall` | 2724 | `call_frames` |
| `groupCallAction` | 2783 | `group_call_action` |
| `groupCallSheet` | 2798 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 2825 | `group_call_frames` |
| `refreshGroupDetails` | 2907 | `group_call_details` |
| `conferenceInvitation` | 2946 | `conference_invitation` |
| `inviteToGroupCall` | 2960 | `contacts` |
| `callsView` | 2980 | `calls` |
| `articleSheet` | 3034 | `send_article` |
| `checklistSheet` | 3046 | `send_checklist` |
| `articleView` | 3062 | `article` |
| `pollNode` | 3097 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3179 | `bot_button` |
| `openTelegramName` | 3472 | `resolve` |
| `openUrl` | 3480 | `open_url` |
| `voiceRecorder` | 3542 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 3813 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 3972 | `outbox_remove`, `outbox_retry` |
| `editPending` | 3989 | `outbox_edit` |
| `loadOlder` | 4000 | `comments_older`, `forum_older`, `older` |
| `composer` | 4046 | `typing` |
| `saveLook` | 4220 | `appearance` |
| `saveWindows` | 4256 | `appearance` |
| `openChatWindow` | 4270 | `system_window` |
| `refreshFloatingWindow` | 4315 | `window_open` |
| `closeWindow` | 4359 | `window_close` |
| `sendFromWindow` | 4522 | `window_send` |
| `chooseBackground` | 4610 | `discard_files`, `set_background` |
| `appearanceSection` | 4635 | `clear_background` |
| `keepUnlocked` | 4698 | `expect_external` |
| `pollSheet` | 4728 | `discard_files`, `send_poll` |
| `shareContactSheet` | 4820 | `send_contact` |
| `chooseFiles` | 4843 | `discard_files`, `pick_files` |
| `send` | 4941 | `edit`, `send`, `send_files` |
| `stickerPicker` | 4986 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5087 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5121 | `react` |
| `messageMenu` | 5141 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5187 | `report_message` |
| `reactionPicker` | 5205 | `reactions` |
| `deletionItems` | 5221 | `delete`, `delete_many` |
| `forwardTo` | 5268 | `share_contacts`, `story_share` |
| `loadContacts` | 5386 | `contacts` |
| `createCommunity` | 5473 | `create_community` |
| `newGroup` | 5500 | `create_group` |
| `addByUsername` | 5519 | `resolve` |
| `contactForm` | 5530 | `add_contact` |
| `deleteContact` | 5547 | `delete_contact` |
| `refreshProfile` | 5560 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5615 | `contact_card_appearance` |
| `profileView` | 5714 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 5887 | `profile_tab` |
| `manageCommunity` | 5918 | `community_permissions` |
| `inviteCommunityMembers` | 5993 | `contacts` |
| `discussionGroups` | 6033 | `discussion_groups` |
| `communityMembers` | 6052 | `members` |
| `communityMember` | 6138 | `member` |
| `contactPhoto` | 6218 | `contact_photo`, `discard_files` |
| `editNote` | 6242 | `contact_note` |
| `suggestBirthday` | 6251 | `suggest_birthday` |
| `commonGroups` | 6262 | `common_chats` |
| `openShared` | 6271 | `shared_media` |
| `loadSharedPage` | 6283 | `shared_media` |
| `devicesView` | 6341 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6382 | `approve_login` |
| `scanLogin` | 6391 | `scan_qr` |
| `pickOnePhoto` | 6398 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6426 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6446 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6511 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6562 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6638 | `notification_status` |
| `telegramNotifications` | 6701 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 6723 | `save_notify_preferences` |
| `reactionNotifications` | 6801 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 6836 | `settings` |
| `chooseSiriChats` | 6849 | `siri_chats` |
| `openNotificationHistory` | 6875 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 6971 | `download_history_locate` |
| `openDownloadHistory` | 6998 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7032 | `design_return` |
| `welcomeView` | 7038 | `languages`, `settings`, `welcome` |
| `designsSection` | 7107 | `design`, `designs` |
| `settingsView` | 7123 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7290 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7330 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7366 | `set_emoji_status` |
| `myProfileSection` | 7377 | `my_profile`, `save_my_profile` |
| `enableLock` | 7399 | `lock_set` |
| `changeLock` | 7410 | `lock_set` |
| `disableLock` | 7419 | `lock_remove` |
| `lockSection` | 7427 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7445 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7465 | `unlock`, `unlock_biometric` |
| `chooserView` | 7481 | `choose_account` |
| `connectionAlert` | 7493 | `chats`, `designs`, `launch_ready`, `state` |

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

`accounts`, `appearance`, `chat`, `chat_export`, `chat_patch`, `chat_translation`, `chats`, `companion_export_request`, `connection`, `delete`, `designs`, `downloads`, `draft`, `edit`, `emoji_status`, `forum_topics`, `group_call`, `header`, `history`, `lock`, `message`, `message_notice`, `native_call`, `notice_revoked`, `notification_route`, `outbox`, `qr`, `read`, `settings`, `stage`, `status`, `toast`, `typing`

**Total**: 234 llamadas distintas y 33 tipos de evento.
