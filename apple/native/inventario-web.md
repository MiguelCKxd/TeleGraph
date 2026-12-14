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
| `loginView` | 1210 | `account_select`, `login_back`, `login_qr`, `login_qr_cancel`, `login_signup_help`, `retry` |
| `fetchArchived` | 1333 | `archived` |
| `fetchFolders` | 1356 | `folders` |
| `drawGlobal` | 1604 | `search_global` |
| `chatsMenu` | 1636 | `account_add`, `saved_messages` |
| `appLifeItems` | 1657 | `quit` |
| `reconnect` | 1664 | `reconnect` |
| `restartApp` | 1668 | `restart` |
| `folderPin` | 1676 | `folder_pin` |
| `pinMoves` | 1682 | `move_pin` |
| `chatMenu` | 1690 | `archive_chat`, `mark_read_chat`, `mark_unread`, `pin_chat` |
| `shareChatWithTV` | 1712 | `tv_share` |
| `chatTools` | 1724 | `tv_disconnect` |
| `leaveItems` | 1750 | `clear_chat`, `delete_chat`, `leave_chat`, `secret_discard` |
| `startSecretChat` | 1764 | `secret_start` |
| `secretChatSheet` | 1786 | `secret_discard`, `secret_info`, `secret_rekey`, `secret_screenshot`, `secret_ttl` |
| `muteSheet` | 1842 | `mute_chat` |
| `folderSheet` | 1853 | `chats_batch`, `folder_membership` |
| `pinnedList` | 1872 | `pinned` |
| `scheduledList` | 1882 | `scheduled`, `scheduled_action` |
| `chatSelectionMenu` | 1912 | `chats_batch` |
| `switchAccount` | 1942 | `account_select` |
| `openChat` | 1950 | `open` |
| `writeDraft` | 2065 | `draft` |
| `newChat` | 2099 | `resolve` |
| `chatView` | 2109 | `read` |
| `loadPinned` | 2184 | `pinned` |
| `jumpTo` | 2220 | `context` |
| `selectionMenu` | 2294 | `forward_many` |
| `conversationMenu` | 2319 | `archive_chat`, `pin_chat` |
| `searchInChat` | 2349 | `search_messages` |
| `translateMessage` | 2567 | `translate` |
| `summarizeMessage` | 2576 | `summarize` |
| `transcribeMessage` | 2583 | `transcribe` |
| `translateChat` | 2605 | `set_chat_translation` |
| `translatePending` | 2625 | `translate` |
| `composeAI` | 2657 | `compose_ai` |
| `loadComments` | 2687 | `comments` |
| `refreshCallState` | 2717 | `call_state`, `group_call_state` |
| `nativeCallAction` | 2739 | `call_action` |
| `callPipButton` | 2746 | `call_pip` |
| `drawNativeCall` | 2753 | `call_frames` |
| `groupCallAction` | 2812 | `group_call_action` |
| `groupCallSheet` | 2827 | `group_call_info`, `group_call_manage` |
| `drawGroupCall` | 2854 | `group_call_frames` |
| `refreshGroupDetails` | 2936 | `group_call_details` |
| `conferenceInvitation` | 2975 | `conference_invitation` |
| `inviteToGroupCall` | 2989 | `contacts` |
| `callsView` | 3009 | `calls` |
| `articleSheet` | 3063 | `send_article` |
| `checklistSheet` | 3075 | `send_checklist` |
| `articleView` | 3091 | `article` |
| `pollNode` | 3126 | `poll_answer`, `poll_close`, `vote` |
| `pressButton` | 3208 | `bot_button` |
| `openTelegramName` | 3501 | `resolve` |
| `openUrl` | 3509 | `open_url` |
| `voiceRecorder` | 3571 | `send_voice`, `voice_cancel`, `voice_level`, `voice_start`, `voice_stop` |
| `avatarViewer` | 3842 | `open_profile_photo`, `profile_photos` |
| `drawOutbox` | 4036 | `outbox_remove`, `outbox_retry` |
| `editPending` | 4053 | `outbox_edit` |
| `loadOlder` | 4064 | `comments_older`, `forum_older`, `older` |
| `composer` | 4110 | `typing` |
| `saveLook` | 4286 | `appearance` |
| `saveWindows` | 4322 | `appearance` |
| `openChatWindow` | 4336 | `system_window` |
| `refreshFloatingWindow` | 4381 | `window_open` |
| `closeWindow` | 4425 | `window_close` |
| `sendFromWindow` | 4588 | `window_send` |
| `chooseBackground` | 4676 | `discard_files`, `set_background` |
| `appearanceSection` | 4701 | `clear_background` |
| `keepUnlocked` | 4764 | `expect_external` |
| `pollSheet` | 4794 | `discard_files`, `send_poll` |
| `shareContactSheet` | 4886 | `send_contact` |
| `chooseFiles` | 4909 | `discard_files`, `pick_files` |
| `send` | 5007 | `edit`, `send`, `send_files` |
| `stickerPicker` | 5052 | `send_sticker`, `sticker_documents`, `sticker_packs`, `sticker_search` |
| `packView` | 5153 | `install_pack`, `send_sticker`, `sticker_pack_of` |
| `react` | 5187 | `react` |
| `messageMenu` | 5207 | `pin_message`, `save_to_saved` |
| `reportMessage` | 5253 | `report_message` |
| `reactionPicker` | 5271 | `reactions` |
| `deletionItems` | 5287 | `delete`, `delete_many` |
| `forwardTo` | 5334 | `share_contacts`, `story_share` |
| `loadContacts` | 5452 | `contacts` |
| `createCommunity` | 5539 | `create_community` |
| `newGroup` | 5566 | `create_group` |
| `addByUsername` | 5585 | `resolve` |
| `contactForm` | 5596 | `add_contact` |
| `deleteContact` | 5613 | `delete_contact` |
| `refreshProfile` | 5626 | `contact_facts`, `personal_channel_preview`, `profile` |
| `contactCardAppearance` | 5681 | `contact_card_appearance` |
| `profileView` | 5780 | `block`, `contact_photo`, `join`, `leave_chat` |
| `profileTab` | 5953 | `profile_tab` |
| `manageCommunity` | 5984 | `community_permissions` |
| `inviteCommunityMembers` | 6059 | `contacts` |
| `discussionGroups` | 6099 | `discussion_groups` |
| `communityMembers` | 6118 | `members` |
| `communityMember` | 6204 | `member` |
| `contactPhoto` | 6284 | `contact_photo`, `discard_files` |
| `editNote` | 6308 | `contact_note` |
| `suggestBirthday` | 6317 | `suggest_birthday` |
| `commonGroups` | 6328 | `common_chats` |
| `openShared` | 6337 | `shared_media` |
| `loadSharedPage` | 6349 | `shared_media` |
| `devicesView` | 6407 | `device_end`, `device_flags`, `devices`, `devices_end_others`, `devices_ttl` |
| `approveScanned` | 6448 | `approve_login` |
| `scanLogin` | 6457 | `scan_qr` |
| `pickOnePhoto` | 6464 | `discard_files`, `pick_files` |
| `scanLoginPhoto` | 6492 | `scan_qr_photo` |
| `chooseDefaultReaction` | 6512 | `default_reaction_choices`, `set_default_reaction` |
| `logoSettings` | 6577 | `discard_files`, `logo_catalogue`, `set_logo_photo` |
| `notificationOptions` | 6628 | `notify_preferences`, `ringtones` |
| `checkNotificationStatus` | 6704 | `notification_status` |
| `telegramNotifications` | 6767 | `notify_exceptions`, `notify_reset` |
| `notificationForm` | 6789 | `save_notify_preferences` |
| `reactionNotifications` | 6867 | `notify_reactions_and_contacts`, `save_notify_contacts`, `save_notify_reactions` |
| `editDisplayName` | 6902 | `settings` |
| `chooseSiriChats` | 6915 | `siri_chats` |
| `openNotificationHistory` | 6941 | `notification_history`, `notification_history_clear`, `notification_history_delete`, `notification_history_delete_range` |
| `goToDownload` | 7037 | `download_history_locate` |
| `openDownloadHistory` | 7064 | `download_history`, `download_history_clear`, `download_history_delete`, `download_history_delete_range` |
| `designReturnButton` | 7098 | `design_return` |
| `welcomeView` | 7104 | `languages`, `settings`, `welcome` |
| `designsSection` | 7180 | `design`, `designs` |
| `settingsView` | 7196 | `cache_size`, `clear_cache`, `delete_all`, `languages`, `reset_settings`, `settings` |
| `accountsSection` | 7364 | `account_add`, `account_reorder`, `logout` |
| `premiumSection` | 7404 | `global_privacy`, `premium_settings`, `set_color`, `set_emoji_status` |
| `chooseEmojiStatus` | 7440 | `set_emoji_status` |
| `myProfileSection` | 7451 | `my_profile`, `save_my_profile` |
| `enableLock` | 7473 | `lock_set` |
| `changeLock` | 7484 | `lock_set` |
| `disableLock` | 7493 | `lock_remove` |
| `lockSection` | 7501 | `lock_now`, `lock_options` |
| `aliasPrompt` | 7519 | `alias`, `app_hidden`, `app_visible` |
| `lockView` | 7539 | `unlock`, `unlock_biometric` |
| `chooserView` | 7555 | `choose_account` |
| `connectionAlert` | 7567 | `chats`, `designs`, `launch_ready`, `state` |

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
