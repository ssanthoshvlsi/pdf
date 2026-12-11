[Setup]
AppName=LocalPDF-QA
AppVersion=1.0.0
DefaultDirName={autopf}\LocalPDF-QA
DefaultGroupName=LocalPDF-QA
OutputDir=..\dist_installer
OutputBaseFilename=LocalPDF-QA-Setup-Win64
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\LocalPDF-QA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\LocalPDF-QA"; Filename: "{app}\LocalPDF-QA.exe"
Name: "{autodesktop}\LocalPDF-QA"; Filename: "{app}\LocalPDF-QA.exe"

[Run]
Filename: "{app}\LocalPDF-QA.exe"; Description: "Launch LocalPDF-QA"; Flags: nowait postinstall skipifsilent
