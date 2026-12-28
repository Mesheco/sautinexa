; The Windows installer. installer/build.py runs this. It installs for one person, without an
; administrator, and never touches the records, which are in %LOCALAPPDATA%\SautiNexa.

Unicode true
!include "MUI2.nsh"
!include "x64.nsh"

Name "SautiNexa"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\SautiNexa"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
BrandingText "SautiNexa ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "SautiNexa"
VIAddVersionKey "FileDescription" "SautiNexa Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" ""

!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\SautiNexa"
!define PYTHON "$INSTDIR\python\python.exe"
!define MENU "$SMPROGRAMS\SautiNexa"

!define MUI_ICON "sautinexa.ico"
!define MUI_UNICON "sautinexa.ico"
!define MUI_WELCOMEPAGE_TITLE "Install SautiNexa ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "This installs SautiNexa, or updates it. Your records and backups stay.$\r$\n$\r$\nIf SautiNexa is running, close its black window first.$\r$\n$\r$\nPress Install to begin."
!define MUI_FINISHPAGE_TITLE "SautiNexa is installed"
!define MUI_FINISHPAGE_TEXT "Next time, start it with the SautiNexa icon on your desktop.$\r$\n$\r$\nA black window opens first, and then the dashboard in your browser. Keep the black window open while you use SautiNexa."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Start SautiNexa now"
!define MUI_FINISHPAGE_RUN_FUNCTION Start

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; Windows does not let anybody write to a program that is running.
!macro StopIfRunning
  ${If} ${FileExists} "${PYTHON}"
    again:
    ClearErrors
    FileOpen $0 "${PYTHON}" a
    ${If} ${Errors}
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "SautiNexa is running. Close its black window, then press Retry." /SD IDCANCEL IDRETRY again
      SetErrorLevel 3
      Quit
    ${EndIf}
    FileClose $0
  ${EndIf}
!macroend

!macro RemoveProgram
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\backend"
  RMDir /r "$INSTDIR\frontend"
  RMDir /r "$INSTDIR\scripts"
  RMDir /r "$INSTDIR\docs"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\THIRD_PARTY_NOTICES.md"
  Delete "$INSTDIR\licences.txt"
  Delete "$INSTDIR\sautinexa.ico"
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "SautiNexa needs 64-bit Windows." /SD IDOK
    Quit
  ${EndIf}
  ; Always the same folder, so that an update replaces the program and never another folder.
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\SautiNexa"
  !insertmacro StopIfRunning
FunctionEnd

Function un.onInit
  !insertmacro StopIfRunning
FunctionEnd

Function Start
  SetOutPath "$INSTDIR\backend"
  Exec '"${PYTHON}" -m app.launch'
FunctionEnd

Section
  !insertmacro RemoveProgram
  SetOutPath "$INSTDIR"
  File /r "${STAGE}/*"
  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateDirectory "${MENU}"
  SetOutPath "$INSTDIR\backend" ; the shortcuts start in this folder
  CreateShortcut "$DESKTOP\SautiNexa.lnk" "${PYTHON}" "-m app.launch" "$INSTDIR\sautinexa.ico"
  CreateShortcut "${MENU}\SautiNexa.lnk" "${PYTHON}" "-m app.launch" "$INSTDIR\sautinexa.ico"
  ; The pastor's own way in. It also starts SautiNexa when that is not running yet.
  CreateShortcut "$DESKTOP\SautiNexa Pastor's Desk.lnk" "${PYTHON}" "-m app.launch --pastor" "$INSTDIR\sautinexa.ico"
  CreateShortcut "${MENU}\SautiNexa Pastor's Desk.lnk" "${PYTHON}" "-m app.launch --pastor" "$INSTDIR\sautinexa.ico"
  ; These end by themselves, so "pause" keeps the window open until somebody has read it.
  CreateShortcut "${MENU}\Let phones connect to SautiNexa.lnk" "$SYSDIR\cmd.exe" \
    '/c "powershell -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\scripts\allow-phones.ps1" & pause"' "$INSTDIR\sautinexa.ico"
  CreateShortcut "${MENU}\Reset the SautiNexa password.lnk" "$SYSDIR\cmd.exe" \
    '/c ""${PYTHON}" -m app.access.reset & pause"' "$INSTDIR\sautinexa.ico"
  CreateShortcut "${MENU}\Restore a SautiNexa backup.lnk" "$SYSDIR\cmd.exe" \
    '/c ""${PYTHON}" -m app.backup restore & pause"' "$INSTDIR\sautinexa.ico"

  WriteRegStr HKCU "${KEY}" "DisplayName" "SautiNexa"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\sautinexa.ico"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "EstimatedSize" ${SIZE}
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  !insertmacro RemoveProgram
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\SautiNexa.lnk"
  Delete "$DESKTOP\SautiNexa Pastor's Desk.lnk"
  RMDir /r "${MENU}"
  DeleteRegKey HKCU "${KEY}"
  MessageBox MB_ICONINFORMATION "SautiNexa was removed. Your records are still in $LOCALAPPDATA\SautiNexa, and your backups in $PROFILE\SautiNexa Backups. Delete those folders only if you no longer need them." /SD IDOK
SectionEnd
