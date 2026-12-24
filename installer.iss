; Optional: a normal Windows installer (Start Menu + Desktop shortcut + uninstaller).
; 1) run build_windows.bat   2) install Inno Setup (free)   3) open this file and press Compile.
[Setup]
AppName=Saving Plus
AppVersion=2.0.0
DefaultDirName={autopf}\Saving Plus
DefaultGroupName=Saving Plus
OutputBaseFilename=SavingPlus-Setup
OutputDir=dist
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\SavingPlus.exe
Compression=lzma2
PrivilegesRequired=lowest

[Files]
Source: "dist\SavingPlus.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Saving Plus"; Filename: "{app}\SavingPlus.exe"
Name: "{autodesktop}\Saving Plus"; Filename: "{app}\SavingPlus.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Run]
Filename: "{app}\SavingPlus.exe"; Description: "Start Saving Plus"; Flags: nowait postinstall skipifsilent
