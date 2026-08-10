!macro AEGIS_StopProcesses

  DetailPrint "Stopping running AEGIS processes..."

  ; Stop the desktop shell first.
  nsExec::ExecToStack 'taskkill /F /IM aegis-desktop.exe'
  Pop $0
  Pop $1

  ; Stop the backend Core sidecar.
  nsExec::ExecToStack 'taskkill /F /IM aegis-core.exe'
  Pop $0
  Pop $1

  ; Give Windows time to release executable handles.
  Sleep 1500

!macroend


!macro NSIS_HOOK_PREINSTALL

  DetailPrint "Preparing AEGIS for installation or upgrade..."
  !insertmacro AEGIS_StopProcesses

!macroend


!macro NSIS_HOOK_PREUNINSTALL

  DetailPrint "Preparing AEGIS for uninstall..."
  !insertmacro AEGIS_StopProcesses

!macroend