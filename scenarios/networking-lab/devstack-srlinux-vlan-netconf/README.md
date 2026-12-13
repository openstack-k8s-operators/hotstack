# Devstack with Nokia SR Linux VLAN Trunking (NETCONF)

Single-switch topology with 1 Nokia SR Linux switch (7220 IXR), 1 Devstack node,
2 Ironic nodes, and 1 controller. Uses networking-generic-switch with the
`netconf_srlinux` driver, which manages the switch through NETCONF using the
native `srl_nokia` YANG models.

## Topology

![Topology Diagram](topology-diagram.svg)

Management: `192.168.32.0/24` | VLANs: 100, 103-105 | MTU: 1500

## Deployment

Prerequisite: build and upload the SR Linux switch image:

```bash
cd images
make srlinux
openstack image create hotstack-srlinux \
  --disk-format qcow2 \
  --file srlinux-switch-host.qcow2 \
  --property hw_firmware_type=uefi \
  --property hw_machine_type=q35 \
  --property hw_vif_model=e1000
```

Prerequisite: the `netconf_srlinux` device driver is not in
networking-generic-switch master yet; while its review is in flight the
scenario installs NGS from the review change
(`refs/changes/24/1020424/1`, see `local.conf.j2`). Once the driver
merges upstream this becomes a plain master install.

Deploy the scenario:

```bash
ansible-playbook -e @scenarios/networking-lab/devstack-srlinux-vlan-netconf/bootstrap_vars.yml -e os_cloud=<cloud-name> bootstrap_devstack.yml
```

## Accessing

Access the switch and devstack nodes via SSH from the controller.

```bash
# Switch (SR Linux CLI, password: admin)
ssh admin@switch.stack.lab

# Switch container host
ssh zuul@switch-host.stack.lab

# Switch CLI from the switch host
ssh zuul@switch-host.stack.lab podman\ exec\ -it\ srl\ sr_cli

# Devstack
ssh stack@devstack.stack.lab
```

## Ironic node switch ports

The SR Linux data-plane interfaces map to the OpenStack ports as follows:

| Host port | SR Linux port | Neutron port |
|-----------|---------------|--------------|
| eth1      | mgmt0         | switch management (192.168.32.111) |
| eth2      | ethernet-1/1  | Trunk to devstack |
| eth3      | ethernet-1/2  | Ironic node 0 |
| eth4      | ethernet-1/3  | Ironic node 1 |
