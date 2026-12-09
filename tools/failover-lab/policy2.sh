#!/usr/bin/env bash
# $1 = guard|noguard. Intent pinned host H (10.77.0.10, behind A) -> D's loopback over A -> C -> D (IS-IS prefers A -> B -> D).
IFOF(){ docker exec $1 ip -4 -o addr | awk -v ip="$2" '$4 ~ "^"ip"/" {print $2}'; }
AC=$(IFOF rA 10.9.2.2); CD=$(IFOF rC 10.9.4.2)
for r in rA rC; do docker exec $r sh -c 'for p in 10001 20001; do while ip rule del priority $p 2>/dev/null; do :; done; done; ip route flush table 20001'; done
docker exec rA sh -c "ip route replace 10.255.0.4/32 via 10.9.2.3 dev $AC table 20001; ip rule add from 10.77.0.0/24 to 10.255.0.4/32 lookup 20001 priority 20001"
docker exec rC sh -c "ip route replace 10.255.0.4/32 via 10.9.4.3 dev $CD table 20001; ip rule add from 10.77.0.0/24 to 10.255.0.4/32 lookup 20001 priority 20001"
if [ "$1" = guard ]; then
  docker exec rA ip rule add from 10.77.0.0/24 to 10.255.0.4/32 iif $AC lookup main priority 10001
  docker exec rC ip rule add from 10.77.0.0/24 to 10.255.0.4/32 iif $CD lookup main priority 10001
fi
echo "[$1] pinned path: $(docker exec rH traceroute -n -q1 -w1 -m6 -s 10.77.0.10 10.255.0.4 | awk 'NR>1{print $2}' | tr '\n' ' ')"
docker exec rH sh -c 'ping -q -I 10.77.0.10 -i 0.01 -c 1500 -W 1 10.255.0.4 > /tmp/ping.txt 2>&1' &
sleep 3; docker exec rC ip link set dev $CD down; wait
docker exec rH cat /tmp/ping.txt | grep transmitted | awk -v l="$1" '{lost=$1-$4; printf "[%s] controller absent, C-D link down: %d of %d lost => ~%d ms\n", l, lost, $1, lost*10}'
echo "[$1] path after: $(docker exec rH traceroute -n -q1 -w1 -m6 -s 10.77.0.10 10.255.0.4 | awk 'NR>1{print $2}' | tr '\n' ' ')"
docker exec rC ip link set dev $CD up; sleep 8
