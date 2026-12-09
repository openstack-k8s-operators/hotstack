# Troubleshooting Guide: Juniper vJunos-switch VXLAN EVPN

This guide provides useful Junos commands for troubleshooting the spine-and-leaf
EVPN-VXLAN fabric, and documents the most common failure seen with baremetal
(ironic) deployments in this scenario.

## Table of Contents
- [Baremetal node cannot reach the ironic API (No route to host)](#baremetal-node-cannot-reach-the-ironic-api-no-route-to-host)
- [Conductor cannot reach the agent API (Read timed out)](#conductor-cannot-reach-the-agent-api-read-timed-out)
- [Underlay checks](#underlay-checks)
- [EVPN control plane checks](#evpn-control-plane-checks)
- [VXLAN data plane checks](#vxlan-data-plane-checks)
- [Devstack side checks](#devstack-side-checks)
- [vJunos-switch platform notes](#vjunos-switch-platform-notes)

## Baremetal node cannot reach the ironic API (No route to host)

**Symptom:**

ironic-python-agent on the baremetal node fails to reach the ironic API:

```
urllib3.exceptions.NewConnectionError: HTTPConnection(host='192.168.32.20', port=80):
Failed to establish a new connection: [Errno 113] No route to host
```

**Traffic path:** the node's ARP for its gateway (10.0.5.1) must cross the
fabric: ironic0 → leaf02 ge-0/0/2 (access VLAN 105) → VXLAN VNI 502 → leaf01
ge-0/0/2 (trunk) → devstack trunk0/br-ex. If the ARP is never answered, the
node reports "No route to host" even though everything else looks fine.

**Root cause:**

The EVPN sessions to the spines are Established but the leaves advertise 0 EVPN
prefixes, so the leaves never learn each other as VTEPs for VNI 502 and no
VXLAN tunnel is created — BUM traffic (ARP/DHCP) dies at the local leaf.

On Junos, a VLAN with a `vxlan vni` is only extended into EVPN (type-2/type-3
routes originated, ingress-replication flood lists built) when its VNI is
covered by `protocols evpn extended-vni-list`. The leaf configs therefore
include:

```
protocols {
    evpn {
        encapsulation vxlan;
        extended-vni-list all;
        multicast-mode ingress-replication;
    }
}
```

`all` is required because ML2/NGS creates the VLANs/VNIs dynamically
(`TENANT_VLAN_RANGE=103:105`), so there is no static VNI list to maintain.

The spines are pure BGP route reflectors (no EVPN instance, no VLANs, no
VTEP) and need no EVPN configuration beyond `family evpn signaling` and
`cluster`.

**Diagnosis:**

On leaf01/leaf02:

```bash
# 0 advertised prefixes / 0 output updates
show bgp neighbor 10.255.255.1
# Table default-switch.evpn.0: Send state: not advertising

# Empty output when the VNI is not extended into EVPN
show evpn vni
```

**Solution:**

```bash
# On both leaves
configure
set protocols evpn extended-vni-list all
commit
```

The base configs (`leaf01.conf`, `leaf02.conf`) already include the statement,
so newly built config disks and fresh deployments are unaffected. On a lab
deployed before the fix, either commit the statement live as shown above, or
rebuild the config disks and redeploy (see README.md, "Building Config Disks").

After committing, expect type-2 (MAC/IP) and type-3 (IM) routes for VNI 502 on
both leaves within seconds, and the client MACs in `show evpn database`
shortly after the node ARPs again.

## Conductor cannot reach the agent API (Read timed out)

**Symptom:**

ironic-python-agent heartbeats to the ironic API and serves its own API, but
the conductor fails whenever it invokes or polls commands on the agent:

```
ERROR ironic.drivers.modules.agent_client ... Failed to connect to the agent
running on node ... Error: HTTPSConnectionPool(host='10.0.5.33', port=9999):
Read timed out.
```

Meanwhile the agent's console log shows the conductor's `GET /v1/commands/`
requests arriving (sourced from the devstack router SNAT address, e.g.
::ffff:172.20.200.1) and being served: `200 (0.44ms)`. Requests reach the
agent; the larger responses never make it back. This is a size-dependent
failure, not a routing failure.

**Root cause:**

VXLAN encapsulation adds 50 bytes (outer Ethernet + IP + UDP + VXLAN headers)
to every frame crossing the fabric. The vJunos-switch fabric links default to
MTU 1500, so an inner frame larger than 1450 bytes becomes a 1550-byte packet
that is dropped at the first underlay hop. Small control traffic (ARP, DHCP,
heartbeats, empty command polls) passes; anything bigger — the
clean.get_clean_steps result, image downloads, large command status payloads —
silently dies, and the conductor eventually reads a timeout.

Other scenario fabrics avoid this by default: SONiC ports default to MTU
9100 and cEOS to 9214, so the encapped packets fit; the nxsw scenario instead
shrinks the host side to 1442 end-to-end. vJunos-switch defaults to 1500, so
this scenario shrinks the devstack host side to 1442 and raises the fabric
links to 9000 — but the leaf host-facing ports must stay at the default 1500
(see Fix: Junos counts the frame header inside the MTU where Linux does not).

**Fix:**

The host side carries the shrink; the switches only provide fabric headroom:

- The devstack host side is capped at 1442: netplan sets `mtu: 1442` on
  enp3s0 and trunk0, devstack runs with `PUBLIC_BRIDGE_MTU=1442`, and
  `global_physnet_mtu=1442` caps every network devstack creates (the
  provisioning network lands at 1392 because it is an overlay network).
  The IPA ramdisk does not take the DHCP MTU option (it advertises its
  outer-NIC MSS), so it is devstack's advertised MSS of 1402 that bounds
  the agent's data segments in practice.
- The vJunos host-facing ports (leaf ge-0/0/2 and ge-0/0/3) stay at the
  default 1500. Do NOT mirror the host MTU onto them: Junos interface
  MTU is frame-inclusive while Linux MTU is IP-payload-inclusive, so the
  1442 configured on devstack produces 1460-byte tagged frames on the
  wire — a port set to `mtu 1442` drops exactly those frames, i.e. the
  maximum-size data segments, and re-creates this failure with an
  18-byte error. In a capture the lost segments show up as SACK holes in
  otherwise healthy ACKs.
- The fabric links (leaf uplinks and spine interconnects) run at
  `mtu 9000`: VXLAN adds 50 bytes to every frame (1442 + 50 = 1492), which
  would leave only 1450 for inner frames on default-1500 links; 9000 gives
  the underlay deterministic headroom.

The devstack-side settings are applied at deploy time, so a lab that
predates them needs a redeploy to pick them up. The switch statements can be
committed live (OSPF requires matching MTUs, so change both ends of every
link):

```bash
# leaf01 and leaf02: drop the edge MTU if an older config set it
configure
delete interfaces ge-0/0/2 mtu
delete interfaces ge-0/0/3 mtu
set interfaces ge-0/0/0 mtu 9000
set interfaces ge-0/0/1 mtu 9000
commit

# spine01 and spine02 (all interconnect ports)
configure
set interfaces ge-0/0/0 mtu 9000
set interfaces ge-0/0/1 mtu 9000
set interfaces ge-0/0/2 mtu 9000
commit
```

**Verify:**

Run the path tests from devstack (the baremetal node runs the IPA ramdisk
with no login shell, but its kernel answers echo replies):

```bash
# on devstack, against an agent IP (e.g. ironic0's)
ping -c3 -M do -s 1364 10.0.5.54   # 1392-byte IP packet: the route PMTU; must pass

# reproduce the conductor's request outside ironic; any HTTP status
# (even 401/403 without the agent token) proves the return path
curl -kv --max-time 10 https://10.0.5.54:9999/v1/commands/

# watch VLAN 105 while the curl runs; healthy traffic shows no missing
# sequence ranges — during the blackhole the ACKs carry SACK holes where
# the 1402-byte segments went missing
sudo tcpdump -i trunk0 -envv 'vlan 105 and tcp port 9999'
```

If the curl still times out while tcpdump shows the agent's responses
arriving on trunk0 without SACK holes, the fabric is fine and the loss is
inside devstack (host route selection, rp_filter, OVN/conntrack) rather
than on the fabric.

On the switches:

```bash
show configuration interfaces ge-0/0/2   # host ports: no mtu statement (default 1500)
show configuration interfaces ge-0/0/0   # fabric ports: mtu 9000
show ospf neighbor                       # adjacency survives the MTU change
```

If pings at the route PMTU still fail, verify the outer lab network MTUs
(`openstack network show <net> -f value -c mtu`): the node-to-devstack
networks (ironic0-br-net, the tenant-vlan nets, devstack-br-net) must allow
1460-byte frames — 1442-byte IP plus the Ethernet and VLAN headers; the lab
undercloud defaults them to 9178.

## Underlay checks

```bash
show ospf neighbor          # all fabric links Full
show route protocol ospf    # all loopbacks (10.255.255.1 - 10.255.255.4)
# leaf01 -> leaf02 loopback reachability (VXLAN rides this path)
ping 10.255.255.4 source 10.255.255.3
```

## EVPN control plane checks

```bash
# Leaves: both spine sessions Establ, received EVPN routes > 0
show bgp summary

# Leaves: local and remote type-2 (MAC/IP) and type-3 (IM) routes, per VNI
show route table bgp.evpn.0

# Spines (route reflectors): both leaves Establ, reflected routes in bgp.evpn.0
show bgp summary
show route table bgp.evpn.0
```

## VXLAN data plane checks

On leaf01/leaf02:

```bash
# VNI 502 listed, VLAN/VNI state
show evpn vni
show evpn vni extensive

# Remote leaf loopback listed as VTEP for the VNI
show ethernet-switching vxlan-tunnel-end-point remote

# MAC database: local entries on ge-0/0/x, remote entries on vtep.x
show evpn database
show ethernet-switching table
```

## Devstack side checks

```bash
stack@devstack:~$ sudo tcpdump -i trunk0 -envv arp
stack@devstack:~$ sudo tcpdump -i br-ex -envv arp
```

What to look for: VLAN-tagged ARP requests from the baremetal node arriving on
`trunk0`, and replies leaving. Traffic on `br-ex` but not on `trunk0` points to
an OVS/br-ex issue; tagged requests leaving `trunk0` but never being answered
point back at the fabric (see the EVPN and VXLAN checks above).

## vJunos-switch platform notes

- `Warning: License key missing; requires 'BGP' license` on `show bgp` output
  is expected on vJunos-switch. Sessions and route exchange work normally.
- The `ge-0/0/x` interfaces only exist once the line card is up. After boot,
  poll `show chassis fpc 0` and only debug links once it reads `Online` —
  `error: device ge-0/0/x not found` while the FPC reads `Present` is a boot
  timing artifact, not a config problem.
