# Devstack with Arista cEOS, Cisco NX-OS and Nokia SR Linux (NETCONF)

Multi-vendor, single-fabric topology with three switches - Arista cEOS,
Cisco NX-OS and Nokia SR Linux - one Devstack node, three Ironic nodes
(one attached to each switch) and one controller.

networking-generic-switch manages all three switches over NETCONF:

- cEOS: `netconf_openconfig` driver, running datastore, config saved with
  `write memory`
- NX-OS: `netconf_openconfig` driver with `device_params = name:nexus`
- SR Linux: `netconf_srlinux` driver, candidate datastore

A single physical network (`public`) with a shared tenant VLAN range
(103-105) spans the whole fabric; the Devstack node trunks the tenant
VLANs to each switch over a common L2 segment.

## Topology

Management: `192.168.32.0/24` | VLANs: 100, 103-105 | MTU: 1500

```text
                    trunk to all switches (VLANs 103-105)
  devstack ---------+-----------+-----------+
  (br-ex/trunk0)    |           |           |
               switch-ceos  switch-nxos  switch-srlinux
                    |           |           |
                 ironic0     ironic1     ironic2
```

Each switch has four Neutron ports: host management (eth0), switch
management (eth1), trunk to devstack (eth2) and one Ironic node access
port (eth3).

## Deployment

Prerequisites: build and upload the three switch images by following
the instructions in [images/README.md](../../images/README.md):

- `hotstack-ceos`: "Building and uploading the cEOS image"
  (`make ceos CEOS_TAR_IMAGE=...`)
- `hotstack-nxos`: "Building and uploading the NXOS image"
  (`make nxos NXOS_QCOW2_IMAGE=...`)
- `hotstack-srlinux`: "Building and uploading the SR Linux image"
  (`make srlinux`)

Deploy the scenario:

```bash
ansible-playbook \
  -e @scenarios/networking-lab/devstack-ceos-nxos-srlinux-netconf/bootstrap_vars.yml \
  -e os_cloud=<cloud-name> \
  bootstrap_devstack.yml
```

The NX-OS switch bootstraps itself via POAP over TFTP on the controller
at first boot; the stack `wait_for_hosts` output makes automation wait
for all three NETCONF agents (up to 30 minutes for NX-OS).

## Accessing

Access the switches and the devstack node via SSH from the controller.

```bash
# Arista cEOS CLI (password: admin)
ssh admin@switch-ceos.stack.lab

# cEOS container host
ssh zuul@switch-ceos-host.stack.lab

# Cisco NX-OS switch host (CentOS wrapper VM)
ssh zuul@switch-nxos-host.stack.lab

# NX-OS console (from the switch host)
telnet localhost 55001

# NX-OS CLI (password: password, after POAP completes)
ssh admin@switch-nxos.stack.lab

# Nokia SR Linux CLI (password: admin)
ssh admin@switch-srlinux.stack.lab

# SR Linux CLI from the switch host
ssh zuul@switch-srlinux-host.stack.lab podman\ exec\ -it\ srl\ sr_cli

# Devstack
ssh stack@devstack.stack.lab
```

## Ironic node switch ports

The data-plane interfaces of each switch map to the OpenStack ports as
follows (host eth0 is the switch host management interface).

cEOS (ironic0):

| Host port | cEOS port | Purpose |
|-----------|-----------|---------|
| eth1      | Management0 | Switch management (192.168.32.111) |
| eth2      | Ethernet1 | Trunk port to devstack |
| eth3      | Ethernet2 | Ironic node 0 access port |

NX-OS (ironic1):

| Host port | NX-OS port | Purpose |
|-----------|------------|---------|
| eth1      | mgmt0 | Switch management (192.168.32.112) |
| eth2      | Ethernet1/1 | Trunk port to devstack |
| eth3      | Ethernet1/2 | Ironic node 1 access port |

SR Linux (ironic2):

| Host port | SR Linux port | Purpose |
|-----------|---------------|---------|
| eth1      | mgmt0 | Switch management (192.168.32.113) |
| eth2      | ethernet-1/1 | Trunk port to devstack |
| eth3      | ethernet-1/2 | Ironic node 2 access port |

The NX-OS management interface is configured with DHCP and receives its
address (plus the POAP TFTP options) from the machine subnet; the cEOS
and SR Linux management interfaces are configured statically in their
startup configurations.

## NGS Configuration

networking-generic-switch is configured with three devices in
`local.conf.j2`. Switches are matched by the `switch_id` (MAC) of the
Ironic port local link connection via `ngs_mac_address`:

| Device | Driver | Trunk port | Ironic port |
|--------------|------------------|-------------|-------------|
| switch-ceos | netconf_openconfig | Ethernet1 | Ethernet2 |
| switch-nxos | netconf_openconfig | eth1/1 | eth1/2 |
| switch-srlinux | netconf_srlinux | ethernet-1/1 | ethernet-1/2 |

Well-known lab credentials are used on all switches (cEOS admin/admin,
NX-OS admin/password, SR Linux admin/admin). NX-OS accepts a single
NETCONF session per user, so NGS coordination via etcd3 is enabled
(`GENERIC_SWITCH_USER_MAX_SESSIONS=1`). VLAN membership on trunk and
access ports is managed dynamically by NGS across all three switches.
