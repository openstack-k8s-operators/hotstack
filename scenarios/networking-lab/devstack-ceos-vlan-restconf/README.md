# Devstack with Arista cEOS VLAN Trunking (RESTCONF OpenConfig)

Single-switch topology with 1 Arista cEOS switch, 1 Devstack node, 2 Ironic nodes, and 1 controller.
Uses networking-generic-switch with the `restconf_openconfig` driver for RESTCONF-based switch management.

## Topology

![Topology Diagram](topology-diagram.svg)

Management: `192.168.32.0/24` | VLANs: 100-105 | MTU: 1500

## Deployment

Deploy the scenario:

```bash
ansible-playbook -e @scenarios/networking-lab/devstack-ceos-vlan-restconf/bootstrap_vars.yml -e os_cloud=<cloud-name> bootstrap_devstack.yml
```

## NGS Configuration

The switch is managed via RESTCONF (RFC 8040) over HTTPS on the default
EOS RESTCONF port `6020`, using the switch's built-in self-signed
certificate (see `switch-startup.cfg`). networking-generic-switch is
configured with the `restconf_openconfig` device type and TLS
certificate verification disabled (`ngs_verify_tls = False`) since the
switch certificate is self-signed. The default control-plane ACL does
not permit TCP 6020, so the startup-config applies a custom control-plane
ACL (`hotstack-cp`) with 6020 permitted to the MGMT VRF. VLAN membership
on trunk and access ports is managed dynamically by NGS through OpenConfig
YANG models.

## Accessing

Access the switch and devstack nodes via SSH from the controller.

```bash
# Switch
ssh admin@switch.stack.lab

# Devstack
ssh stack@devstack.stack.lab
```
