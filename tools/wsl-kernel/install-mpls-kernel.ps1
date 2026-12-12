# Install the MPLS/SRv6-enabled WSL kernel built from microsoft/WSL2-Linux-Kernel tag
# linux-msft-wsl-6.18.58.1 (same version as the stock kernel, plus MPLS_ROUTING, MPLS_IPTUNNEL,
# LWTUNNEL, IPV6_SEG6_LWTUNNEL, NET_SCH_NETEM). See docs/mpls-kernel.md.
#
#   powershell -ExecutionPolicy Bypass -File install-mpls-kernel.ps1 -Source "<folder with bzImage + modules.vhdx>"
#
# It only copies two files and writes %USERPROFILE%\.wslconfig. It does NOT restart WSL: run
# `wsl --shutdown` yourself when ready. To undo: rollback-kernel.cmd.
param([Parameter(Mandatory = $true)][string]$Source,
      [string]$Dest = "$env:USERPROFILE\wsl-kernel\mpls-20261212")
$ErrorActionPreference = "Stop"
foreach ($f in "bzImage", "modules.vhdx", "SHA256SUMS") {
  if (-not (Test-Path (Join-Path $Source $f))) { throw "missing $f in $Source" }
}
# verify checksums before touching anything
foreach ($line in Get-Content (Join-Path $Source "SHA256SUMS")) {
  $hash, $name = $line -split "\s+", 2
  $name = Split-Path $name -Leaf
  $got = (Get-FileHash (Join-Path $Source $name) -Algorithm SHA256).Hash.ToLower()
  if ($got -ne $hash.ToLower()) { throw "checksum mismatch for $name" }
}
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
Copy-Item (Join-Path $Source "bzImage"), (Join-Path $Source "modules.vhdx") $Dest -Force
$cfg = "$env:USERPROFILE\.wslconfig"
if (Test-Path $cfg) { Copy-Item $cfg "$cfg.before-mpls" -Force; Write-Host "Existing .wslconfig saved as .wslconfig.before-mpls" }
$k = ($Dest + "\bzImage") -replace '\\', '\\'
$m = ($Dest + "\modules.vhdx") -replace '\\', '\\'
Set-Content -Path $cfg -Encoding ascii -Value "[wsl2]`r`nkernel=$k`r`nkernelModules=$m`r`n"
Write-Host "Installed. Kernel: $Dest\bzImage"
Write-Host "Next: run 'wsl --shutdown', open Ubuntu, then 'uname -r' should end in -mpls."
Write-Host "If Ubuntu does not start: run rollback-kernel.cmd (stock kernel back in one step)."
