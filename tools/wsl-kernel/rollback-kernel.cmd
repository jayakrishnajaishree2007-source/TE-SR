@echo off
rem Switch WSL back to the stock Microsoft kernel (undo install-mpls-kernel.ps1).
rem Works even if Ubuntu no longer starts: it only renames a Windows file and restarts WSL.
if exist "%USERPROFILE%\.wslconfig" (
  move /Y "%USERPROFILE%\.wslconfig" "%USERPROFILE%\.wslconfig.mpls-disabled" >nul
  echo Custom kernel disabled: .wslconfig renamed to .wslconfig.mpls-disabled
) else (
  echo No .wslconfig found: WSL already uses the stock kernel.
)
wsl --shutdown
echo WSL stopped. Open Ubuntu again to boot the stock kernel.
pause
