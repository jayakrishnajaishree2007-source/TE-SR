#!/usr/bin/env bash
# 4-router FRR square (A-B-D preferred, A-C-D backup) on plain Docker networks. Usage: python3 gen.py fast|plain && bash up.sh
set -e
cd "$(dirname "$0")"
docker rm -f rA rB rC rD >/dev/null 2>&1 || true
for n in ab ac bd cd; do docker network rm ffo-$n >/dev/null 2>&1 || true; done
docker network create --subnet 10.9.1.0/24 ffo-ab >/dev/null; docker network create --subnet 10.9.2.0/24 ffo-ac >/dev/null
docker network create --subnet 10.9.3.0/24 ffo-bd >/dev/null; docker network create --subnet 10.9.4.0/24 ffo-cd >/dev/null
run(){ n=$1 n1=$2 ip1=$3 n2=$4 ip2=$5
  docker create --name r$n --hostname $n --privileged --network ffo-$n1 --ip $ip1 --sysctl net.ipv4.ip_forward=1 --sysctl net.ipv4.conf.all.rp_filter=0 --sysctl net.ipv4.conf.default.rp_filter=0 \
   -v $PWD/$n/frr.conf:/etc/frr/frr.conf -v $PWD/$n/daemons:/etc/frr/daemons -v $PWD/$n/vtysh.conf:/etc/frr/vtysh.conf frrouting/frr:v8.4.0 >/dev/null
  docker network connect --ip $ip2 ffo-$n2 r$n; docker start r$n >/dev/null; }
run A ab 10.9.1.2 ac 10.9.2.2; run B ab 10.9.1.3 bd 10.9.3.2; run C ac 10.9.2.3 cd 10.9.4.2; run D bd 10.9.3.3 cd 10.9.4.3

for n in A B C D; do
  conf=$(cat $n/frr.conf.tmpl)
  for ifn in $(docker exec r$n ls /sys/class/net | grep eth); do
    ip=$(docker exec r$n ip -4 -o addr show dev $ifn | awk '{print $4}' | cut -d/ -f1)
    conf=$(echo "$conf" | sed "s/IF_$ip\b/$ifn/")
  done
  echo "$conf" > $n/frr.conf.live
  sleep 1; docker cp $n/frr.conf.live r$n:/tmp/live.conf; docker exec r$n vtysh -f /tmp/live.conf >/dev/null
done

# Host H behind A. Its test address 10.77.0.10 is outside Docker's subnets (Docker drops routed traffic to
# container IPs arriving from other bridges), and A redistributes it into IS-IS.
docker rm -f rH >/dev/null 2>&1 || true; docker network rm ffo-ha >/dev/null 2>&1 || true
docker network create --subnet 10.9.5.0/24 ffo-ha >/dev/null
docker network connect --ip 10.9.5.2 ffo-ha rA
docker run -d --name rH --hostname H --privileged --network ffo-ha --ip 10.9.5.10 frrouting/frr:v8.4.0 sleep infinity >/dev/null
docker exec rH sh -c "ip addr add 10.77.0.10/32 dev lo; ip route add 10.255.0.0/16 via 10.9.5.2; ip route add 10.9.0.0/16 via 10.9.5.2"
docker exec rA vtysh -c "conf t" -c "ip route 10.77.0.0/24 10.9.5.10" -c "router isis CORE" -c "redistribute ipv4 static level-2" -c end
