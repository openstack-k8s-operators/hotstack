# Devstack with Arista cEOS VXLAN Spine-and-Leaf (NETCONF)

Spine-and-leaf topology with 4 Arista cEOS switches, 1 Devstack node, 2 Ironic
nodes, and 1 controller. The leaf switches are managed by
networking-generic-switch over NETCONF using the `netconf_arista_eos` device
driver.

This scenario tests networking-generic-switch change
[1020050](https://review.opendev.org/c/openstack/networking-generic-switch/+/1020050)
("netconf: Add Arista EOS NETCONF switch driver"), pinned via a Gerrit ref in
`local.conf.j2`. Update the ref when new patchsets upload and it needs retesting.

## Topology

![Topology Diagram](topology-diagram.svg)

## Networks

### Management (`192.168.32.0/24`)
- Controller: `192.168.32.254`
- Spine01 (host): `192.168.32.11`, (switch): `192.168.32.111`
- Spine02 (host): `192.168.32.12`, (switch): `192.168.32.112`
- Leaf01 (host): `192.168.32.13`, (switch): `192.168.32.113`
- Leaf02 (host): `192.168.32.14`, (switch): `192.168.32.114`
- Devstack: `192.168.32.20`

### Inter-Switch Links (`10.1.1.0/24`)
- Spine01 ↔ Spine02: `10.1.1.0/30`
- Leaf01 ↔ Spine01: `10.1.1.4/30`
- Leaf01 ↔ Spine02: `10.1.1.8/30`
- Leaf02 ↔ Spine01: `10.1.1.12/30`
- Leaf02 ↔ Spine02: `10.1.1.16/30`

### Loopback/VTEP Addresses
- Spine01: `10.255.255.1/32`
- Spine02: `10.255.255.2/32`
- Leaf01: `10.255.255.3/32` (VTEP)
- Leaf02: `10.255.255.4/32` (VTEP)

### BGP EVPN
- AS 65001 iBGP
- Spines: Route reflectors
- Leafs: Route reflector clients, Vxlan1 VTEP (source Loopback0)
- ML2 dynamically manages VLANs/VNIs

## DevStack Plugins

| Plugin                     | Branch / Ref                    | Purpose                           |
|----------------------------|---------------------------------|-----------------------------------|
| networking-generic-switch  | `refs/changes/50/1020050/1`     | NETCONF Arista EOS driver         |
| networking-baremetal       | latest                          | Baremetal ML2 mechanism driver    |
| ironic                     | latest                          | Bare metal provisioning           |

## NGS Configuration

Only the leaf switches are managed by NGS (spines are pure route reflectors):

- **leaf01**: `netconf_arista_eos` on port 830 — trunk ports Ethernet3
  (devstack trunk) and Ethernet4 (devstack br-ex)
- **leaf02**: `netconf_arista_eos` on port 830 — baremetal ports Ethernet3
  (ironic0) and Ethernet4 (ironic1)

The NETCONF driver programs VLANs, trunk ports, trunk subports and VLAN to
VNI (L2VNI) mappings only. The VXLAN tunnel interface configuration
(`vxlan source-interface`, `vxlan udp-port`) and the VTEP flood lists are
operator managed and pre-provisioned in the leaf startup configs (BGP EVPN
AS 65001, spines as route reflectors).

Per-device `ngs_max_connections = 1` together with etcd3-based coordination
(`enable_service etcd3`, `GENERIC_SWITCH_USER_MAX_SESSIONS=1` in
`local.conf.j2`) serializes NETCONF sessions to the same switch when multiple
Neutron workers act on it concurrently.

## Deployment

```bash
ansible-playbook -e @scenarios/networking-lab/devstack-ceos-vxlan-netconf/bootstrap_vars.yml -e os_cloud=<cloud-name> bootstrap_devstack.yml
```

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
