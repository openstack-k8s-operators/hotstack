# devstack-vjunos-vxlan-netconf

EVPN-VXLAN spine-leaf networking lab using 4 vJunos-switch instances with
NETCONF-based networking-generic-switch (NGS) management.

## Topology

### Underlay (OSPF area 0)

| Link                | Subnet         | spine IP    | leaf IP     |
|---------------------|----------------|-------------|-------------|
| spine01 ↔ spine02   | 10.1.1.0/30    | .1          | .2          |
| spine01 ↔ leaf01    | 10.1.1.4/30    | .5          | .6          |
| spine01 ↔ leaf02    | 10.1.1.12/30   | .13         | .14         |
| spine02 ↔ leaf01    | 10.1.1.8/30    | .9          | .10         |
| spine02 ↔ leaf02    | 10.1.1.16/30   | .17         | .18         |

### Overlay (iBGP AS 65001 + EVPN)

- Spines act as route reflectors (`cluster` set to their own loopback).
- Leafs peer with both spines for EVPN address-family signaling.
- Leaf loopbacks serve as VTEP source interfaces.

| Switch  | Loopback       | Router-ID     | Role          |
|---------|----------------|---------------|---------------|
| spine01 | 10.255.255.1   | 10.255.255.1  | Route reflector |
| spine02 | 10.255.255.2   | 10.255.255.2  | Route reflector |
| leaf01  | 10.255.255.3   | 10.255.255.3  | VTEP          |
| leaf02  | 10.255.255.4   | 10.255.255.4  | VTEP          |

### Management (fxp0 on machine-net)

| Switch  | MAC               | IP              |
|---------|-------------------|-----------------|
| spine01 | 22:57:f8:dd:01:10 | 192.168.32.111  |
| spine02 | 22:57:f8:dd:02:10 | 192.168.32.112  |
| leaf01  | 22:57:f8:dd:03:10 | 192.168.32.113  |
| leaf02  | 22:57:f8:dd:04:10 | 192.168.32.114  |

### Server Connectivity

- **leaf01** connects to devstack via trunk (ge-0/0/2) and br-ex (ge-0/0/3)
- **leaf02** connects to ironic0 (ge-0/0/2) and ironic1 (ge-0/0/3)

## Direct Boot Approach

This scenario boots the vanilla vendor vJunos-switch qcow2 image directly in
Nova — no nested KVM, no CentOS host wrapper. Each switch gets a pre-built
vmm-data config disk attached as a second block device. The vJunos VFP scans
all attached disks for a FAT filesystem labeled `vmm-data` containing
`vmm-config.tgz` and applies the embedded `config/juniper.conf` at first boot.

### Glance Image Requirements

The shared vJunos-switch image must have this property set:

```bash
openstack image set vjunos-switch --property hw_system_product=VM-VEX
```

This sets the SMBIOS system product in libvirt so the VM identifies as a
virtual switch.

## Building Config Disks

Each switch needs its own vmm-data config disk. Use the Makefile target in
`images/`:

```bash
cd images

# Build all 4 config disks
make vjunos_config_disk \
  VJUNOS_VMM_DATA_IMAGE=vjunos-vmm-data-spine01.qcow2 \
  VJUNOS_VMM_DATA_CONF=../scenarios/networking-lab/devstack-vjunos-vxlan-netconf/spine01.conf

make vjunos_config_disk \
  VJUNOS_VMM_DATA_IMAGE=vjunos-vmm-data-spine02.qcow2 \
  VJUNOS_VMM_DATA_CONF=../scenarios/networking-lab/devstack-vjunos-vxlan-netconf/spine02.conf

make vjunos_config_disk \
  VJUNOS_VMM_DATA_IMAGE=vjunos-vmm-data-leaf01.qcow2 \
  VJUNOS_VMM_DATA_CONF=../scenarios/networking-lab/devstack-vjunos-vxlan-netconf/leaf01.conf

make vjunos_config_disk \
  VJUNOS_VMM_DATA_IMAGE=vjunos-vmm-data-leaf02.qcow2 \
  VJUNOS_VMM_DATA_CONF=../scenarios/networking-lab/devstack-vjunos-vxlan-netconf/leaf02.conf
```

Then upload each disk to Glance:

```bash
for sw in spine01 spine02 leaf01 leaf02; do
  openstack image create "vjunos-vmm-data-${sw}" \
    --disk-format qcow2 \
    --container-format bare \
    --file "vjunos-vmm-data-${sw}.qcow2"
done
```

## DevStack Plugins

| Plugin                     | Branch / Ref                    | Purpose                           |
|----------------------------|---------------------------------|-----------------------------------|
| networking-generic-switch  | `refs/changes/23/1007523/4`     | NETCONF Juniper driver            |
| networking-baremetal       | latest                          | Baremetal ML2 mechanism driver    |
| ironic                     | latest                          | Bare metal provisioning           |

## NGS Configuration

Only the leaf switches are managed by NGS (spines are pure route reflectors):

- **leaf01**: `netconf_juniper` on port 830 — trunk port ge-0/0/2
- **leaf02**: `netconf_juniper` on port 830 — access ports ge-0/0/2, ge-0/0/3
