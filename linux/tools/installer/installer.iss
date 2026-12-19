; Inno Setup 6 script for TeleGraph (per-user install, no administrator rights).
; Based on the 1.3.1 script (same AppId, so 1.3.2 upgrades 1.3.1 in place).
; Paths are passed by tools/installer/build_installer_vm.ps1:
;   ISCC /DMyAppVersion=1.3.2 /DSourceDir=<unzipped app> /DOutputDir=<dir> installer.iss
#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#ifndef SourceDir
  #error SourceDir must point to the unzipped TeleGraph-<version>-windows-x64 folder
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif
#define MyAppName "TeleGraph"
#define MyAppPublisher "TeleGraph"
#define MyAppExeName "TeleGraph.exe"
; Up to 5.1 the program was TG-ASCII.exe in the same folder (same AppId).
#define LegacyExeName "TG-ASCII.exe"

[Setup]
AppId={{D37E6B41-7A85-42F3-9118-B5490AE84A22}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename={#MyAppName}-{#MyAppVersion}-Setup
SetupIconFile={#SourcePath}app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; TeleGraph keeps running in the tray for notifications: close it (Restart
; Manager) before replacing its files, and offer to reopen it afterwards.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; New in 1.3.2: remove the previous version's bundled runtime before copying,
; so stale modules/DLLs from an older build are never mixed with the new ones.
; User data lives in %USERPROFILE%\.tg-ascii and is never touched.
Type: filesandordirs; Name: "{app}\_internal"
; 5.1.1: the program is TeleGraph.exe now; the old executable must not stay behind.
Type: files; Name: "{app}\{#LegacyExeName}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; AppUserModelID: "org.tgas.desktop"; AppUserModelToastActivatorCLSID: "1CB125E9-67B5-4D07-BF80-AEE48129FAD2"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; AppUserModelID: "org.tgas.desktop"; AppUserModelToastActivatorCLSID: "1CB125E9-67B5-4D07-BF80-AEE48129FAD2"; Tasks: desktopicon

[Registry]
; 3.5: the notification activator. A reply typed on a card after TeleGraph quit starts it with the
; text (tg_ascii/windows_activation.py). The app also writes these keys at runtime (portable ZIP);
; uninstalling removes them.
Root: HKCU; Subkey: "Software\Classes\CLSID\{{1CB125E9-67B5-4D07-BF80-AEE48129FAD2}"; ValueType: string; ValueName: ""; ValueData: "TeleGraph notification activator"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\CLSID\{{1CB125E9-67B5-4D07-BF80-AEE48129FAD2}\LocalServer32"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\org.tgas.desktop"; ValueType: string; ValueName: "CustomActivator"; ValueData: "{{1CB125E9-67B5-4D07-BF80-AEE48129FAD2}"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure RemoveLegacyShortcut(const LinkPath: String);
var
  Shell, Link, Files: Variant;
  Target, Arguments: String;
begin
  try
    { Use the same Windows shell filesystem view that created the shortcut. }
    Files := CreateOleObject('Scripting.FileSystemObject');
    if not Files.FileExists(LinkPath) then Exit;
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(LinkPath);
    Target := Link.TargetPath;
    Arguments := Link.Arguments;
    if (CompareText(Target, ExpandConstant('{app}\{#LegacyExeName}')) = 0) and
       (Arguments = '') and (Link.Description = '') and (Link.Hotkey = '') and
       (Link.WindowStyle = 1) and (Link.IconLocation = ',0') and
       (CompareText(Link.WorkingDirectory, ExpandConstant('{app}')) = 0) then
    begin
      Files.DeleteFile(LinkPath);
      Log('Removed the previous application shortcut: ' + LinkPath);
    end;
  except
    Log('Could not check the previous application shortcut: ' + GetExceptionMessage);
  end;
end;

{ 5.1.1: any other shortcut to the old TG-ASCII.exe (the Start and desktop links
  under the name chosen in the app, taskbar pins) now opens TeleGraph.exe. Only
  the target changes, and an icon only if it was the old executable's. }
procedure RetargetLegacyShortcuts(const Folder: String);
var
  Shell, Link: Variant;
  Found: TFindRec;
  OldExe, NewExe, Target, Icon: String;
begin
  OldExe := ExpandConstant('{app}\{#LegacyExeName}');
  NewExe := ExpandConstant('{app}\{#MyAppExeName}');
  if not FindFirst(AddBackslash(Folder) + '*.lnk', Found) then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    repeat
      try
        Link := Shell.CreateShortcut(AddBackslash(Folder) + Found.Name);
        Target := Link.TargetPath;
        if CompareText(Target, OldExe) = 0 then
        begin
          Link.TargetPath := NewExe;
          Icon := Link.IconLocation;
          if CompareText(Copy(Icon, 1, Length(OldExe)), OldExe) = 0 then
            Link.IconLocation := NewExe + Copy(Icon, Length(OldExe) + 1, Length(Icon));
          Link.Save;
          Log('Shortcut now opens ' + NewExe + ': ' + Found.Name);
        end;
      except
        Log('Could not update the shortcut ' + Found.Name + ': ' + GetExceptionMessage);
      end;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

{ The "open when I log in" entry of an older version named TG-ASCII.exe. The app
  rewrites it when it starts; until then the next login would find no program. }
procedure UpdateLegacyLoginEntry;
var
  Value: String;
begin
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'TG-ASCII', Value) and
     (CompareText(Value, '"' + ExpandConstant('{app}\{#LegacyExeName}') + '"') = 0) then
    RegWriteStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'TG-ASCII',
      '"' + ExpandConstant('{app}\{#MyAppExeName}') + '"');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { After the files and the new shortcuts, before TeleGraph is offered to open.
    The old default links go first, so they are removed rather than retargeted. }
  if CurStep = ssPostInstall then
  begin
    RemoveLegacyShortcut(ExpandConstant('{autoprograms}\TG-ASCII.lnk'));
    RemoveLegacyShortcut(ExpandConstant('{autodesktop}\TG-ASCII.lnk'));
    RetargetLegacyShortcuts(ExpandConstant('{autoprograms}'));
    RetargetLegacyShortcuts(ExpandConstant('{autodesktop}'));
    RetargetLegacyShortcuts(ExpandConstant('{userappdata}\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar'));
    UpdateLegacyLoginEntry;
  end;
end;
