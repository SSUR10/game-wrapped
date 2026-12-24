; Inno Setup script for the Game Wrapped installer.
; GitHub Actions builds this automatically. To build by hand:
;   iscc /DAppVersion=1.0.0 installer.iss

#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif

[Setup]
AppId={{6C1B0F43-2A9E-4D1B-9E55-7A1F3C0B9A11}
AppName=Game Wrapped
AppVersion={#AppVersion}
AppPublisher=Game Wrapped
DefaultDirName={localappdata}\Programs\GameWrapped
DefaultGroupName=Game Wrapped
DisableProgramGroupPage=yes
; Installs for the current user only, so no admin prompt
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=GameWrapped-Setup-{#AppVersion}
SetupIconFile=build_assets\icon.ico
UninstallDisplayIcon={app}\GameWrapped.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "autostart"; Description: "Start Game Wrapped when Windows starts (recommended, so no session is missed)"
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\GameWrapped\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Game Wrapped"; Filename: "{app}\GameWrapped.exe"
Name: "{userdesktop}\Game Wrapped"; Filename: "{app}\GameWrapped.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; \
  ValueName: "GameWrapped"; ValueData: """{app}\GameWrapped.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\GameWrapped.exe"; Description: "Launch Game Wrapped"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /F /IM GameWrapped.exe"; Flags: runhidden; RunOnceId: "StopApp"

; Your play history in %LOCALAPPDATA%\GameWrapped is kept when uninstalling.
