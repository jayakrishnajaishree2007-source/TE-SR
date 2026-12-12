# Real SR-MPLS on WSL: the MPLS kernel

The stock WSL kernel (6.18.58.1-microsoft-standard-WSL2) has `CONFIG_MPLS=y` but no MPLS forwarding
(`MPLS_ROUTING`), no label encapsulation (`MPLS_IPTUNNEL`) and no SRv6 (`IPV6_SEG6_LWTUNNEL`). Without them FRR
can compute SR labels but the kernel cannot push or swap them, so the lab steers intents with Linux policy routing
instead (`backend/intent_engine/dataplane.py`, `PolicyRoutingDeployer`).

Everything above the kernel is already in the repo:

* `SR_MPLS=1 python3 configs/isp/gen_isp.py` generates IS-IS SR-MPLS (SRGB 16000-23999, node SIDs), TI-LFA and
  L3VPN configs and the MPLS sysctls in the Containerlab file.
* `SrMplsDeployer` checks `net.mpls.platform_labels` on the routers at runtime. When the kernel forwards MPLS it
  deploys each intent as an SR-TE policy at the headend (pathd, label stack = compressed segment list) and the
  assurance loop verifies the label walk router by router (`ip -M route`); otherwise it falls back to policy
  routing.

## The kernel

Built from `microsoft/WSL2-Linux-Kernel` tag `linux-msft-wsl-6.18.58.1` (the exact source of the stock kernel)
with `Microsoft/config-wsl` plus:

```
CONFIG_MPLS_ROUTING=y  CONFIG_MPLS_IPTUNNEL=y  CONFIG_NET_MPLS_GSO=y  CONFIG_LWTUNNEL=y  CONFIG_LWTUNNEL_BPF=y
CONFIG_IPV6_SEG6_LWTUNNEL=y  CONFIG_IPV6_SEG6_HMAC=y  CONFIG_IPV6_SEG6_BPF=y  CONFIG_NET_ACT_MPLS=y
CONFIG_NET_SCH_NETEM=y   LOCALVERSION=-microsoft-standard-WSL2-mpls
```

Its modules are shipped in their own `modules.vhdx` (`kernelModules=` in `.wslconfig`), built the way
`README-Microsoft.WSL2` describes. A custom kernel without its own modules disk boots with modules that do not
match it, which is the likely reason the first attempt (Dec 2) made Ubuntu shut down on open.

## Install (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File tools\wsl-kernel\install-mpls-kernel.ps1 -Source "<folder with bzImage, modules.vhdx, SHA256SUMS>"
wsl --shutdown
```

The script checks the SHA-256 sums, copies the two files to `%USERPROFILE%\wsl-kernel\mpls-20261212\` and writes
`%USERPROFILE%\.wslconfig` (any existing one is kept as `.wslconfig.before-mpls`). It does not restart WSL.

Check after opening Ubuntu again:

```bash
uname -r                                   # 6.18.58.1-microsoft-standard-WSL2-mpls
ls /proc/sys/net/mpls                      # platform_labels etc.
docker ps                                  # Docker still works
```

## Roll back

Double-click `tools\wsl-kernel\rollback-kernel.cmd` (or run it from `cmd`). It renames `.wslconfig` to
`.wslconfig.mpls-disabled` and runs `wsl --shutdown`; the next start uses the stock kernel. It needs nothing from
inside Linux, so it works even if Ubuntu does not start.

## Switch the lab to SR-MPLS

```bash
cd ~/sr-project
SR_MPLS=1 python3 configs/isp/gen_isp.py
sudo containerlab deploy -t topology.isp.clab.yml --reconfigure
SR_MPLS=1 ./start_services.sh
```

`/api/workflow/deployments` then reports `"dataplane": {"mode": "sr-mpls", "mpls_kernel": true}`, and deployed
intents show their pushed label stacks and the verified label walk in the Intent Workflow tab.
