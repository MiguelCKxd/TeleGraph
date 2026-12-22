"""Add native SwiftUI controls to the generated phone target, idempotently."""
from pathlib import Path
import re
import shutil

from app_names import IOS_PROJECT, IOS_SOURCES
from add_watch_target import IOS_TARGET, add_to_list, add_to_section


# 4.0: native/ios/App, in a fixed order (their place gives their project IDs).
NATIVE_APP = ('TGKeyboardBoundary.swift', 'TGListSurface.swift', 'TGProfileContent.swift',
              'TGStore.swift', 'TGFolderUnjoined.swift', 'TGSettingsAutoSave.swift', 'TGSettingsExceptions.swift', 'TGTheme.swift', 'TGRootView.swift', 'TGLoginViews.swift', 'TGNativeRoot.swift',
              'TGChats.swift', 'TGChatListView.swift', 'TGTerminal.swift', 'TGModern.swift',
              'TGConversation.swift', 'TGChatView.swift', 'TGModernChatView.swift', 'TGMedia.swift',
              'TGProfile.swift', 'TGModernProfile.swift', 'TGDownloads.swift', 'TGViewer.swift',
              'TGContacts.swift', 'TGShare.swift', 'TGAttach.swift', 'TGForum.swift', 'TGCompose.swift',
              'TGFormattedDate.swift', 'TGListHeader.swift', 'TGSavedDialogs.swift', 'TGAccountTools.swift', 'TGDiscovery.swift', 'TGCloudPanel.swift', 'TGStickerSettings.swift', 'TGStickerSuggestions.swift',
              'TGMessageTools.swift', 'TGStickers.swift', 'TGRichText.swift', 'TGChatExtras.swift',
              'TGSecretExport.swift', 'TGWallpapers.swift', 'TGWallpaperViews.swift',
              'TGSettings.swift', 'TGSettingsViews.swift',
              'TGCommunity.swift', 'TGCommunityViews.swift',
              'TGSettingsAccount.swift', 'TGSettingsAccountViews.swift', 'TGDevices.swift', 'TGSettingsLook.swift',
              'TGStories.swift', 'TGStoriesViews.swift', 'TGNews.swift', 'TGNewsViews.swift',
              'TGProfileExtras.swift', 'TGProfileAppearance.swift', 'TGCalls.swift', 'TGCallsViews.swift',
              'TGWindows.swift', 'TGWindowsViews.swift', 'TGNotices.swift', 'TGWide.swift',
              'TGInlineEmoji.swift', 'TGPhotoEditor.swift', 'TGAccountEdit.swift', 'TGAccountAvatar.swift',
              'TGPeerStyle.swift', 'TGProfileStyleScreen.swift', 'TGChatThemeViews.swift',
              'TGPhotoRender.swift', 'TGPhotoTools.swift', 'TGVideoNote.swift', 'TGVideoCapture.swift', 'TGMediaExport.swift',
              'TGVideoPlayback.swift',
              # 4.2: the chat folder manager and the QR codes.
              'TGFolderEditor.swift', 'TGQRCode.swift', 'TGAlbum.swift', 'TGReactors.swift',
              'TGStickerEditor.swift', 'TGStickerMotion.swift', 'TGMessageMenu.swift', 'TGMiniApp.swift', 'TGAIWriter.swift',
              # 5.1.1: Telegram's search in the chat.
              'TGChatSearch.swift',
              # 5.3.1: Telegram composer actions, effects and on-device invite codes.
              'TGCloudExtras.swift', 'TGListStories.swift', 'TGChatPreview.swift',
              'TGHomeIconLibrary.swift', 'TGHomeIcons.swift', 'TGHomeIconViews.swift', 'TGActionOrder.swift',
              'TGFolderPaging.swift', 'TGStoryCreator.swift', 'TGStoryCamera.swift', 'TGStoryLive.swift')


def configure_glass(xcode):
    tools = Path(__file__).parent
    native = tools.parent / 'native' / 'ios'
    sources = [tools / 'ios' / name for name in
               ('TGNativeGlass.swift', 'TGNativeGeometry.swift', 'TGNativeViewport.swift', 'TGNativeDialogs.swift', 'TGAESIGE.swift')]
    # 4.0: the native SwiftUI interface (the «Clásico» and «Moderno» designs). Appended: earlier IDs stay put.
    sources += [native / 'TGClient.swift', native / 'Generated' / 'TGAPI.swift',
                *(native / 'App' / name for name in NATIVE_APP)]
    source_names = tuple(source.name for source in sources)
    if len(set(source_names)) != len(source_names):
        raise ValueError('Two Swift sources share a name')
    for source in sources:
        shutil.copyfile(source, xcode / IOS_SOURCES / source.name)
    project = xcode / IOS_PROJECT / 'project.pbxproj'
    prefix = '34A61A55'
    text = '\n'.join(line for line in project.read_text().split('\n') if prefix not in line)

    def uid(number):
        return f'{prefix}{number:016X}'

    builds = []
    for index, name in enumerate(source_names):
        # ID 3 belonged to an obsolete second Sources phase: never reuse it.
        file_id = 1 if index == 0 else 2 * index + 2
        build_id = file_id + 1
        builds.append(build_id)
        for section, number, fields in (
            ('PBXFileReference', file_id, f'lastKnownFileType = sourcecode.swift; path = {IOS_SOURCES}/{name}; sourceTree = SOURCE_ROOT;'),
            ('PBXBuildFile', build_id, f'fileRef = {uid(file_id)};'),
        ):
            text = add_to_section(text, section, f'\t\t{uid(number)} /* {name} */ = {{isa = {section}; {fields} }};\n')
    target = re.search(rf'\n\t\t{IOS_TARGET} /\*.*?\*/ = \{{(.*?)\n\t\t\}};', text, re.S)
    if not target:
        raise ValueError('Missing phone target')
    # One target must have exactly one Sources phase. A second phase makes
    # Xcode schedule duplicate Swift compilation and link tasks for the app.
    phases = re.search(r'buildPhases = \((.*?)\);', target[1], re.S)
    sources = []
    for phase in re.findall(r'[A-F0-9]{24}', phases[1] if phases else ''):
        block = re.search(rf'\n\t\t{phase} /\*.*?\*/ = \{{(.*?)\n\t\t\}};', text, re.S)
        if block and re.search(r'isa = PBXSourcesBuildPhase;', block[1]):
            sources.append(phase)
    if len(sources) != 1:
        raise ValueError('Phone target must have one Sources phase')
    for build in builds:
        text = add_to_list(text, sources[0], 'files', uid(build))
    config_list = re.search(r'buildConfigurationList = ([A-F0-9]{24})', target[1])[1]
    configs = re.search(rf'\n\t\t{config_list} /\*.*?\*/ = \{{(.*?)\n\t\t\}};', text, re.S)
    if not configs:
        raise ValueError('Missing phone build configurations')
    for config in re.findall(r'([A-F0-9]{24}) /\*', configs[1]):
        pattern = rf'(\n\t\t{config} /\*.*?\*/ = \{{)(.*?)(\n\t\t\}};)'

        def swift_settings(match):
            body = re.sub(r'\n\s*(?:SWIFT_VERSION|ALWAYS_EMBED_SWIFT_STANDARD_LIBRARIES) = [^;]+;', '', match[2])
            body = body.replace('buildSettings = {', 'buildSettings = {\n\t\t\t\tSWIFT_VERSION = 5.0;\n\t\t\t\tALWAYS_EMBED_SWIFT_STANDARD_LIBRARIES = YES;', 1)
            return match[1] + body + match[3]

        text, count = re.subn(pattern, swift_settings, text, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f'Missing phone configuration {config}')
    project.write_text(text)
