; Swipe Switcher Windows installer (Inno Setup 6). Build: iscc /DAppVersion=0.5.0 packaging\windows-installer.iss
; Installs for the current user (no admin prompt) into %LOCALAPPDATA%\Programs\Swipe Switcher.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{8C3E5B2A-6D1F-4F7A-9B2E-5A1C0D7E9F31}
AppName=Swipe Switcher
AppVersion={#AppVersion}
AppVerName=Swipe Switcher {#AppVersion}
AppPublisher=yashkumar13
AppPublisherURL=https://github.com/yashkumar13/swipe-switcher
DefaultDirName={autopf}\Swipe Switcher
DefaultGroupName=Swipe Switcher
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\installer
OutputBaseFilename=SwipeSwitcher-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\SwipeSwitcher.exe
UninstallDisplayName=Swipe Switcher
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[InstallDelete]
; files from the previous version
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\SwipeSwitcher\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README-windows.txt"; DestDir: "{app}"; DestName: "README.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Swipe Switcher"; Filename: "{app}\SwipeSwitcher.exe"
Name: "{autodesktop}\Swipe Switcher"; Filename: "{app}\SwipeSwitcher.exe"; Tasks: desktopicon

[Registry]
; "Start with my computer" writes this value: take it away on uninstall
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Swipe Switcher"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\SwipeSwitcher.exe"; Description: "Open Swipe Switcher now"; Flags: nowait postinstall skipifsilent
; in-app updates run the installer silently: reopen the app afterwards
Filename: "{app}\SwipeSwitcher.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM SwipeSwitcher.exe /F"; Flags: runhidden; RunOnceId: "StopApp"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
