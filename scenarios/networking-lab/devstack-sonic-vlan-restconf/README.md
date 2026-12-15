# Devstack with SONiC VLAN Trunking (RESTCONF OpenConfig)

Single-switch topology with 1 SONiC switch, 1 Devstack node, 2 Ironic
nodes, and 1 controller. Uses networking-generic-switch with the
`restconf_openconfig` driver for RESTCONF-based switch management.

## Topology

![Topology Diagram](topology-diagram.svg)

Management: `192.168.32.0/24` | VLANs: 100-105 | MTU: 1500

## Switch Image Prerequisite

The scenario requires a `hotstack-sonic` image whose SONiC rootfs
includes the SONiC [management framework](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/Management%20Framework.md)
RESTCONF server (`rest_server`). The REST server serves HTTPS on port
443 with the RESTCONF root at `/restconf` and authenticates users with
HTTP basic auth against the local users of the switch (the server
performs an SSH login to `127.0.0.1:22` with the provided credentials,
so the `admin` user and its password work as they do for SSH).

The stock `docker-sonic-vs` base image does not include the management
framework, see `images/dib/elements/hotstack-sonic-vs` for the image
build.

## Deployment

Required images: `hotstack-controller`, `hotstack-sonic`, `ubuntu-noble-server`, `CentOS-Stream-GenericCloud-9`

```bash
ansible-playbook -e @scenarios/networking-lab/devstack-sonic-vlan-restconf/bootstrap_vars.yml \
  -e os_cloud=<cloud> bootstrap_devstack.yml
```

## NGS Configuration

networking-generic-switch is configured with the
`restconf_openconfig` device type. The switch serves a self-signed
TLS certificate, so certificate verification is disabled
(`ngs_verify_tls = False`). Scheme (`https`), port (`443`), RESTCONF
base path (`/restconf/data`) and content type
(`application/yang-data+json`) all use the networking-generic-switch
defaults, which match the SONiC RESTCONF server.

`ngs_manage_vlans` is set to `False` because SONiC's support for the
OpenConfig VLAN catalog (`/openconfig-vlan:vlans`) is still in flight:
[sonic-net/sonic-mgmt-common#295](https://github.com/sonic-net/sonic-mgmt-common/pull/295).
Instead:

- VLANs 103-105 (the full `TENANT_VLAN_RANGE`) are pre-created in
  `switch-config_db.json`.
- The uplink trunk port `Ethernet0` is pre-tagged as a member of
  VLANs 103-105 in `switch-config_db.json`.

Access port membership on `Ethernet4` and `Ethernet8` (the Ironic
node ports) is managed dynamically by NGS through the OpenConfig
`switched-vlan` subtree, which SONiC supports on its interfaces.

The networking-generic-switch plugin is pinned to open Gerrit changes
that make the driver emit RFC 8040 per-resource requests
(PUT/PATCH/DELETE against the switched-vlan `config` resource of a
single interface) instead of writes to the whole
`openconfig-interfaces:interfaces` container:

- [1020340](https://review.opendev.org/c/openstack/networking-generic-switch/+/1020340)
  restconf: write config as per-resource requests
- [1020362](https://review.opendev.org/c/openstack/networking-generic-switch/+/1020362)
  restconf: unqualified path option for NX-OS

The pin can be dropped once these merge.

## Accessing

Access the switch and devstack nodes via SSH from the controller.

```bash
# Switch
ssh admin@switch.stack.lab

# Devstack
ssh stack@devstack.stack.lab
```

## Verifying RESTCONF

From the controller or devstack node:

```bash
# RESTCONF root discovery
curl -sk -u admin:password https://switch.stack.lab/.well-known/host-meta

# Read the interfaces
curl -sk -u admin:password \
  https://switch.stack.lab/restconf/data/openconfig-interfaces:interfaces

# Read the switched-vlan state of an Ironic port
curl -sk -u admin:password \
  https://switch.stack.lab/restconf/data/openconfig-interfaces:interfaces/interface=Ethernet4/openconfig-if-ethernet:ethernet/openconfig-vlan:switched-vlan
```
