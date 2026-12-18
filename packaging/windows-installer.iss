; Swipe Switcher Beta Windows installer (Inno Setup 6). Build: iscc /DAppVersion=0.5.0 packaging\windows-installer.iss
; Installs for the current user (no admin prompt) into %LOCALAPPDATA%\Programs\Swipe Switcher Beta.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{3F6B1C8E-2A47-4D95-B0C3-7E9A1D52F648}
AppName=Swipe Switcher Beta
AppVersion={#AppVersion}
AppVerName=Swipe Switcher Beta {#AppVersion}
AppPublisher=yashkumar13
AppPublisherURL=https://github.com/yashkumar13/swipe-switcher
DefaultDirName={autopf}\Swipe Switcher Beta
DefaultGroupName=Swipe Switcher Beta
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\installer
OutputBaseFilename=SwipeSwitcherBeta-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\SwipeSwitcherBeta.exe
UninstallDisplayName=Swipe Switcher Beta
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
Source: "..\dist\SwipeSwitcherBeta\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README-windows.txt"; DestDir: "{app}"; DestName: "README.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Swipe Switcher Beta"; Filename: "{app}\SwipeSwitcherBeta.exe"
Name: "{autodesktop}\Swipe Switcher Beta"; Filename: "{app}\SwipeSwitcherBeta.exe"; Tasks: desktopicon

[Registry]
; "Start with my computer" writes this value: take it away on uninstall
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Swipe Switcher Beta"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\SwipeSwitcherBeta.exe"; Description: "Open Swipe Switcher Beta now"; Flags: nowait postinstall skipifsilent
; in-app updates run the installer silently: reopen the app afterwards
Filename: "{app}\SwipeSwitcherBeta.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM SwipeSwitcherBeta.exe /F"; Flags: runhidden; RunOnceId: "StopApp"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
