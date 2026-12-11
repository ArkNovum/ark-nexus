; Instalador de ARK NEXUS para Windows (Inno Setup 6). Lo compila el flujo de GitHub Actions.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{0931A2D9-1E2D-4AE3-AAD5-7E76D830A664}
AppName=ARK NEXUS
AppVersion={#AppVersion}
AppPublisher=ARK NOVUM
DefaultDirName={autopf}\ARK NEXUS
DefaultGroupName=ARK NEXUS
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist\installer
OutputBaseFilename=ARK-NEXUS-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\ARK NEXUS.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un icono en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\ARK NEXUS\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\ARK NEXUS"; Filename: "{app}\ARK NEXUS.exe"
Name: "{autodesktop}\ARK NEXUS"; Filename: "{app}\ARK NEXUS.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ARK NEXUS.exe"; Description: "Abrir ARK NEXUS"; Flags: nowait postinstall skipifsilent

; Al desinstalar NO se borran tus datos: viven en tu carpeta ARK-NEXUS y en %APPDATA%\ARK NEXUS.
