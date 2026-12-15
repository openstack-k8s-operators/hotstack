# Devstack with SONiC VLAN Trunking (RESTCONF OpenConfig)

Single-switch topology with 1 SONiC switch, 1 Devstack node, 2 Ironic
nodes, and 1 controller. Uses networking-generic-switch with the
`restconf_openconfig` driver for RESTCONF-based switch management.

## Topology

Management: `192.168.32.0/24` | VLANs: 103-105 | MTU: 1500

## Switch Image Prerequisite

The scenario requires a `hotstack-sonic` image built with the SONiC
[management framework](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/Management%20Framework.md)
sidecar, which provides the RESTCONF server (`rest_server`):

```bash
make sonic SONIC_BRANCH=202611
```

The management framework runs as a second systemd-nspawn container
(`sonic-mgmt.service`) sharing the SONiC network namespace, so the
RESTCONF server serves HTTPS on port 443 on the switch management
interface with the RESTCONF root at `/restconf`. It authenticates
users with HTTP basic auth (the server performs an SSH login to
`127.0.0.1:22`, which reaches the SONiC sshd through the shared
namespace, so the `admin` user and its password work as they do for
SSH).

The stock `docker-sonic-vs` base image does not include the
management framework. See `images/dib/elements/hotstack-sonic-vs`
for the image build and the SONiC branches it can fetch images from.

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
- [1020877](https://review.opendev.org/c/openstack/networking-generic-switch/+/1020877)
  restconf,netconf: guard default VLAN restore
- [1020362](https://review.opendev.org/c/openstack/networking-generic-switch/+/1020362)
  restconf: unqualified path option for NX-OS

The pin can be dropped once these merge. SONiC's request binder decodes
a write body against the parent of the target node, so the per-resource
bodies are sent wrapped in the target node's module-qualified name
(`ngs_restconf_wrapped_payloads = True`). Released ports are plugged
back into the pre-provisioned Vlan1000 (`ngs_port_default_vlan = 1000`);
with `ngs_manage_vlans = False` the restore only assigns the VLAN and
never creates it.

## Accessing

Access the switch and devstack nodes via SSH from the controller.

```bash
# Switch
ssh admin@switch.stack.lab

# Devstack
ssh stack@devstack.stack.lab
```

## Verifying RESTCONF

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for RESTCONF verification
commands.
