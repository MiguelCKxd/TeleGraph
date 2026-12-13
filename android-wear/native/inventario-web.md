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
| `syncState` | 901 | `chats`, `state` |
| `synchronizingHistory` | 947 | `login_qr_cancel` |
| `back` | 968 | `close` |
| `loginView` | 1203 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1319 | `archived` |
| `fetchFolders` | 1342 | `folders` |
| `drawGlobal` | 1577 | `search_global` |
| `chatsMenu` | 1609 | `account_add`, `saved_messages` |
| `appLifeItems` | 1630 | `quit` |
| `reconnect` | 1637 | `reconnect` |
| `restartApp` | 1641 | `restart` |
| `folderPin` | 1649 | `folder_pin` |
| `pinMoves` | 1655 | `move_pin` |
| `chatMenu` | 1663 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1685 | `tv_share` |
| `chatTools` | 1697 | `tv_disconnect` |
| `leaveItems` | 1723 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1737 | `secret_start` |
| `secretChatSheet` | 1759 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1815 | `mute_chat` |
| `folderSheet` | 1826 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1845 | `pinned` |
| `scheduledList` | 1855 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1885 | `chats_batch` |
| `switchAccount` | 1915 | `account_select` |
| `openChat` | 1923 | `open` |
| `writeDraft` | 2038 | `draft` |
| `newChat` | 2072 | `resolve` |
| `chatView` | 2082 | `read` |
| `loadPinned` | 2157 | `pinned` |
| `jumpTo` | 2193 | `context` |
| `selectionMenu` | 2267 | `forward_many` |
| `conversationMenu` | 2292 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2322 | `search_messages` |
| `translateMessage` | 2540 | `translate` |
| `summarizeMessage` | 2549 | `summarize` |
| `transcribeMessage` | 2556 | `transcribe` |
| `translateChat` | 2578 | `set_chat_translation` |
| `translatePending` | 2598 | `translate` |
| `composeAI` | 2630 | `compose_ai` |
| `loadComments` | 2659 | `comments` |
| `refreshCallState` | 2689 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2711 | `call_action` |
| `callPipButton` | 2718 | `call_pip` |
| `drawNativeCall` | 2725 | `call_frames` |
| `groupCallAction` | 2784 | `group_call_action` |
| `groupCallSheet` | 2799 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 2826 | `group_call_frames` |
| `refreshGroupDetails` | 2908 | `group_call_details` |
| `conferenceInvitation` | 2947 | `conference_invitation` |
| `inviteToGroupCall` | 2961 | `contacts` |
| `callsView` | 2981 | `calls` |
| `articleSheet` | 3035 | `send_article` |
| `checklistSheet` | 3047 | `send_checklist` |
| `articleView` | 3063 | `article` |
| `pollNode` | 3098 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3180 | `bot_button` |
| `openTelegramName` | 3473 | `resolve` |
| `openUrl` | 3481 | `open_url` |
| `voiceRecorder` | 3543 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 3814 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 3973 | `outbox_remove`, `outbox_retry` |
| `editPending` | 3990 | `outbox_edit` |
| `loadOlder` | 4001 | `comments_older`, `forum_older`, `older` |
| `composer` | 4047 | `typing` |
| `saveLook` | 4221 | `appearance` |
| `saveWindows` | 4257 | `appearance` |
| `openChatWindow` | 4271 | `system_window` |
| `refreshFloatingWindow` | 4316 | `window_open` |
| `closeWindow` | 4360 | `window_close` |
| `sendFromWindow` | 4523 | `window_send` |
| `chooseBackground` | 4611 | `discard_files`, `set_background` |
| `appearanceSection` | 4636 | `clear_background` |
| `keepUnlocked` | 4699 | `expect_external` |
| `pollSheet` | 4729 | `discard_files`, `send_poll` |
| `shareContactSheet` | 4821 | `send_contact` |
| `chooseFiles` | 4844 | `discard_files`, `pick_files` |
| `send` | 4942 | `edit`, `send`, `send_files` |
| `stickerPicker` | 4987 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5088 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5122 | `react` |
| `messageMenu` | 5142 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5188 | `report_message` |
| `reactionPicker` | 5206 | `reactions` |
| `deletionItems` | 5222 | `delete`, `delete_many` |
| `forwardTo` | 5269 | `share_contacts`, `story_share` |
| `loadContacts` | 5387 | `contacts` |
| `createCommunity` | 5474 | `create_community` |
| `newGroup` | 5501 | `create_group` |
| `addByUsername` | 5520 | `resolve` |
| `contactForm` | 5531 | `add_contact` |
| `deleteContact` | 5548 | `delete_contact` |
| `refreshProfile` | 5561 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5616 | `contact_card_appearance` |
| `profileView` | 5715 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 5888 | `profile_tab` |
| `manageCommunity` | 5919 | `community_permissions` |
| `inviteCommunityMembers` | 5994 | `contacts` |
| `discussionGroups` | 6034 | `discussion_groups` |
| `communityMembers` | 6053 | `members` |
| `communityMember` | 6139 | `member` |
| `contactPhoto` | 6219 | `contact_photo`, `discard_files` |
| `editNote` | 6243 | `contact_note` |
| `suggestBirthday` | 6252 | `suggest_birthday` |
| `commonGroups` | 6263 | `common_chats` |
| `openShared` | 6272 | `shared_media` |
| `loadSharedPage` | 6284 | `shared_media` |
| `devicesView` | 6342 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6383 | `approve_login` |
| `scanLogin` | 6392 | `scan_qr` |
| `pickOnePhoto` | 6399 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6427 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6447 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6512 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6563 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6639 | `notification_status` |
| `telegramNotifications` | 6702 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 6724 | `save_notify_preferences` |
| `reactionNotifications` | 6802 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 6837 | `settings` |
| `chooseSiriChats` | 6850 | `siri_chats` |
| `openNotificationHistory` | 6876 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 6972 | `download_history_locate` |
| `openDownloadHistory` | 6999 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7033 | `design_return` |
| `welcomeView` | 7039 | `languages`, `settings`, `welcome` |
| `designsSection` | 7115 | `design`, `designs` |
| `settingsView` | 7131 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7298 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7338 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7374 | `set_emoji_status` |
| `myProfileSection` | 7385 | `my_profile`, `save_my_profile` |
| `enableLock` | 7407 | `lock_set` |
| `changeLock` | 7418 | `lock_set` |
| `disableLock` | 7427 | `lock_remove` |
| `lockSection` | 7435 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7453 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7473 | `unlock`, `unlock_biometric` |
| `chooserView` | 7489 | `choose_account` |
| `connectionAlert` | 7501 | `chats`, `designs`, `launch_ready`, `state` |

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
