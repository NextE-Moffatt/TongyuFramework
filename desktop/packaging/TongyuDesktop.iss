#ifndef AppVersion
  #define AppVersion "0.6.0-RC5"
#endif

[Setup]
AppId=TongyuFramework.Desktop
AppName=Tongyu Desktop
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\TongyuDesktop
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=TongyuDesktop-{#AppVersion}-x64-Setup
UninstallDisplayIcon={app}\TongyuDesktop.exe
WizardStyle=modern

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\TongyuDesktop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Tongyu Desktop"; Filename: "{app}\TongyuDesktop.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\TongyuDesktop.exe"; Description: "{cm:LaunchProgram,Tongyu Desktop}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
