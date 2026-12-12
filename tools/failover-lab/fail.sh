#!/usr/bin/env bash
# $1 = label. Silent failure of the B-D link: B's port is detached from the link's bridge on the host, so both
# interfaces stay UP (no carrier loss) and every packet is dropped. Measured from A with 10 ms pings.
HIP(){ docker run --rm --net host --privileged frrouting/frr:v8.4.0 ip "$@"; }
BIF=$(docker exec rB ip -4 -o addr | awk "/10.9.3.2\//{print \$2}"); idx=$(docker exec rB cat /sys/class/net/$BIF/iflink)
for f in /sys/class/net/*/ifindex; do [ "$(cat $f)" = "$idx" ] && HV=$(basename $(dirname $f)); done
BR=$(basename $(readlink /sys/class/net/$HV/master))
docker exec rA sh -c 'ping -q -I 10.255.0.1 -i 0.01 -c '${2:-1500}' -W 1 10.255.0.4 > /tmp/ping.txt 2>&1' &
sleep 3
HIP link set dev $HV nomaster
wait
docker exec rA cat /tmp/ping.txt | grep transmitted | awk -v l="$1" '{lost=$1-$4; printf "%s: %d of %d pings lost (10 ms apart) => ~%d ms outage\n", l, lost, $1, lost*10}'
docker exec rA ip route | grep "10.255.0.4"
HIP link set dev $HV master $BR
