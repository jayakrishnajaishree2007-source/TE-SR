#!/usr/bin/env bash
# TI-LFA checks on the running ISP lab (topology.isp.clab.yml, SR_MPLS=1). No sudo needed: only `docker exec`.
#
#   bash isp-ti-lfa.sh apply            # fail-open sysctl on every running FRR router (same as a redeploy would set)
#   bash isp-ti-lfa.sh status [node]    # TI-LFA coverage and the backup of one protected prefix (default P1)
#   bash isp-ti-lfa.sh cut [runs]       # cut C6 (P1 eth3 <-> P5) under 10 ms pings PE1 -> P5, IS-IS traffic
#   bash isp-ti-lfa.sh pinned [runs]    # host sub-c1 -> sub-n1 pinned on AGG4 like a controller intent (ip rule +
#                                       # table, one outgoing interface), then cut that first hop at the far end (A8, P2 eth4)
#
# Each cut: link down at 3 s, back up at 10 s, 1500 pings 10 ms apart. A gap of N missing pings ~= N x 10 ms.
# The first gap is the failover; a 1-2 ping gap ~0.2 s later is IS-IS moving from the backup to the new best path.
set -u
C=clab-sr-project-
SRC=PE1; SRC_IP=10.255.0.11; DST_IP=10.255.0.5          # PE1 loopback -> P5 loopback (primary path PE1-P1-P5)

routers() { docker ps --format '{{.Names}}' | grep "^$C" | while read -r n; do
  docker exec "$n" test -x /usr/lib/frr/zebra 2>/dev/null && echo "$n"; done; }

gaps() { python3 - "$1" <<'EOF'
import re, sys
s = sorted(set(int(m) for m in re.findall(r"seq=(\d+)", open(sys.argv[1]).read())))
g = [(a, b - a - 1) for a, b in zip(s, s[1:]) if b - a > 1]
tail = 1499 - s[-1] if s else 1500
if tail > 0:
    g.append((s[-1] if s else -1, tail))
print("  gaps (after seq, pings lost):", g or "none")
print("  failover ~%d ms%s" % (g[0][1] * 10 if g else 0,
      " (ping aborted: traffic black-holed)" if tail > 100 else ""))
EOF
}

one_cut() {  # $1 node, $2 interface, $3 output file
  docker exec ${C}$SRC ping -i 0.01 -c 1500 -W 1 -I $SRC_IP $DST_IP > "$3" 2>&1 &
  local p=$!
  sleep 3; docker exec ${C}$1 ip link set "$2" down
  sleep 7; docker exec ${C}$1 ip link set "$2" up
  wait $p; gaps "$3"; sleep 15
}

case "${1:-}" in
  apply)
    for n in $(routers); do docker exec "$n" sysctl -qw net.ipv4.conf.all.ignore_routes_with_linkdown=1 && echo "$n ok"; done ;;
  status)
    n=${C}${2:-P1}
    docker exec "$n" vtysh -c "show isis fast-reroute summary"
    docker exec "$n" vtysh -c "show ip route $DST_IP/32" | grep -E "^\s+(\*|b) " ;;
  cut)
    for i in $(seq 1 "${2:-3}"); do echo "C6 cut, run $i"; one_cut P1 eth3 /tmp/ti-lfa-cut-$i.txt; done ;;
  pinned)
    # Host sub-c1 (behind AGG4) -> host sub-n1, pinned on AGG4 over its eth2 uplink to P2 (link A8) with a
    # throw-away table 777 / rule 777, then A8 is cut at the far end (P2 eth4) so AGG4 only loses carrier, as with a real cut. Measured from a host, so the head end's own socket
    # errors do not abort ping. Intents the backend pinned over AGG4 eth1 are not touched.
    SRC=sub-c1; SRC_IP=10.100.4.10; DST_IP=10.100.1.10; HEAD=AGG4
    docker exec ${C}$HEAD sh -c "ip route replace $DST_IP/32 via 10.0.1.15 dev eth2 table 777;
      ip rule add from $SRC_IP to $DST_IP lookup 777 priority 777"
    echo "ignore_routes_with_linkdown on $HEAD: $(docker exec ${C}$HEAD sysctl -n net.ipv4.conf.all.ignore_routes_with_linkdown)"
    for i in $(seq 1 "${2:-2}"); do echo "pinned A8 cut, run $i"; one_cut P2 eth4 /tmp/ti-lfa-pinned-$i.txt; done
    docker exec ${C}$HEAD sh -c "ip rule del priority 777; ip route flush table 777" ;;
  *) sed -n 2,12p "$0"; exit 1 ;;
esac
