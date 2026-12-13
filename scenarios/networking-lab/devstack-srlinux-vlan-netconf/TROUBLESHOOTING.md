# Troubleshooting Network Connectivity

## Access Methods

- **Nokia SR Linux Switch CLI**: `ssh admin@switch.stack.lab` (password: `admin`)
- **Switch Container Host**: `ssh zuul@switch-host.stack.lab`
- **Devstack**: `ssh stack@devstack.stack.lab`

## Check the Switch Host

The SR Linux switch runs as a privileged container on the switch host.

```bash
# Check the switch services (image import + switch lifecycle)
sudo systemctl status srlinux.service
sudo journalctl -u srlinux.service -f

# Check the container
sudo podman ps --filter name=srl
sudo podman logs srl

# Enter the SR Linux CLI
sudo podman exec -it srl sr_cli

# Enter the container shell
sudo podman exec -it srl bash
```

## Verify Network Topology

### Nokia SR Linux Switch

Connect to the switch CLI (`ssh admin@switch.stack.lab`) or use
`podman exec -it srl sr_cli` on the switch host.

```bash
# System and interface state
info from state system information
info from state interface ethernet-1/1,2,3

# Running configuration of the managed ports
info from running interface ethernet-1/1
info from running interface ethernet-1/2
info from running interface ethernet-1/3

# VLANs are mac-vrf network-instances created by networking-generic-switch
# (one per Neutron network, named mac-vrf-<vlan-id>)
info from running network-instance mac-vrf-*
info from running network-instance * interface

# NETCONF server state
info from state system netconf-server
info from state system ssh-server
```

### Switch Host Interfaces

The data-plane interfaces are moved into the `srl` network namespace and
appear inside the container as `eth0` (mgmt0) and `eth1..ethN`
(ethernet-1/N). Inspect them from the host:

```bash
# Interfaces inside the switch namespace
sudo ip netns exec srl ip link

# On a stopped switch the interfaces are back on the host
ip link show
```

### Devstack VLAN Interfaces

```bash
# Check trunk and bridge interfaces
ip link show | grep -E "trunk0|br-ex"
```

## NETCONF Troubleshooting

### Verify NETCONF Connectivity

```bash
# Test the NETCONF SSH subsystem from devstack to switch port 830
ssh -p 830 admin@switch.stack.lab netconf
```

### Check networking-generic-switch Logs

```bash
# On devstack, check neutron-server logs for NGS activity
sudo journalctl -u devstack@q-svc -f | grep -i generic
```

## Capture Network Traffic

```bash
# On the switch host, capture inside the switch namespace
sudo ip netns exec srl tcpdump -i eth1 -evnn

# On devstack, watch traffic on the trunk
sudo tcpdump -i trunk0 -evnn vlan 103
```

## Restarting the Switch

The `srlinux.service` unit is safe to restart. Stopping it stops the
container gracefully (30 second SIGTERM window), returns the interfaces
from the switch network namespace back to the host, and only deletes
the namespace when nothing is left in it:

```bash
sudo systemctl restart srlinux.service
```

SR Linux keeps its management interface in an internal `srbase-mgmt`
network namespace (and one namespace per network-instance). Interfaces
that were inside such a namespace when the container died abruptly are
destroyed with it. The `start-srlinux` script recreates lost switch
NICs on the next start by removing and rescanning their virtio PCI
functions, so the switch recovers without a host reboot. Watch for
`PCI recovery restored the missing interfaces` in the service log:

```bash
sudo journalctl -u srlinux.service | grep -i -E "recovered|rescan|missing"
```
