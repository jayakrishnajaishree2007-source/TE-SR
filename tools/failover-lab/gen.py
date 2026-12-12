#!/usr/bin/env python3
"""Write FRR configs for the failover mini-lab: `fast` = BFD 100 ms x3 + IETF SPF (what gen_isp.py now emits), `plain` = previous config."""
import os, sys
fast = sys.argv[1] == "fast"
nodes = {"A": [("eth0","10.9.1.2",10),("eth1","10.9.2.2",20)], "B": [("eth0","10.9.1.3",10),("eth1","10.9.3.2",10)],
         "C": [("eth0","10.9.2.3",20),("eth1","10.9.4.2",20)], "D": [("eth0","10.9.3.3",10),("eth1","10.9.4.3",20)]}
for i,(n,ifs) in enumerate(nodes.items(), start=1):
    os.makedirs(n, exist_ok=True)
    L=["frr defaults traditional", f"hostname {n}", "!"]
    if fast: L+=["bfd"," profile core-fast","  detect-multiplier 3","  receive-interval 100","  transmit-interval 100"," exit","exit","!"]
    L+=["router isis CORE"," is-type level-2-only",f" net 49.0001.0000.0000.000{i}.00"," metric-style wide"]
    if fast: L+=[" spf-delay-ietf init-delay 50 short-delay 200 long-delay 2000 holddown 1000 time-to-learn 500"," lsp-gen-interval 1"," spf-interval 1"]
    L+=["exit","!"]
    for ifn,ip,m in ifs:
        L+=[f"interface IF_{ip}"," ip router isis CORE"," isis circuit-type level-2-only"," isis network point-to-point",f" isis metric {m}"]
        if fast: L+=[" isis hello-interval 3"," isis hello-multiplier 3"," isis bfd"," isis bfd profile core-fast"]
        L+=["exit","!"]
    L+=["interface lo",f" ip address 10.255.0.{i}/32"," ip router isis CORE"," isis passive","exit",""]
    open(f"{n}/frr.conf.tmpl","w").write("\n".join(L))
    open(f"{n}/frr.conf","w").write("frr defaults traditional\nhostname "+n+"\n")
    d=["zebra=yes","staticd=yes","isisd=yes",f"bfdd={'yes' if fast else 'no'}","bgpd=no","ospfd=no","ospf6d=no","ripd=no","ripngd=no","pimd=no","ldpd=no","nhrpd=no","eigrpd=no","babeld=no","sharpd=no","pbrd=no","fabricd=no","vrrpd=no","pathd=no","vtysh_enable=yes"]
    open(f"{n}/daemons","w").write("\n".join(d)+"\n")
    open(f"{n}/vtysh.conf","w").write("service integrated-vtysh-config\n")
