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

The switch ports are wired through per-port Linux bridges on the host:
each bridge joins the physical NIC with the host end of a veth pair,
whose namespace end carries the SR Linux interface name (`eth0`,
renamed `mgmt0` by SR Linux, and `e1-1..e1-N` for `ethernet-1/N`; SR
Linux enumerates data-plane netdevs by this name pattern). Inspect the
plumbing from the host:

```bash
# veth ends inside the switch namespace
sudo ip netns exec srl ip -br link

# host bridges and the physical NICs enslaved to them
ip -br link | grep -E "eth[0-9]|hs-srl"
```

### Devstack VLAN Interfaces

```bash
# Check trunk and bridge interfaces
ip link show | grep -E "trunk0|br-ex"
```

## Switch Ports Report Lower-Layer-Down

Ironic nodes fail with `No route to host` and the devstack trunk
carries no data-plane traffic, while the switch is reachable and its
configuration looks correct:

```
ethernet-1/1 is down, reason lower-layer-down
```

and `info from state interface ethernet-1/1 statistics` returns no
output at all. The management interface is not affected (it runs on
the plain Linux stack, outside the dataplane).

This is the fingerprint of data-plane netdevs that SR Linux never
adopted. SR Linux enumerates data-plane interfaces by the `e1-<port>`
name pattern; `start-srlinux` applies the names when it creates the
veth data-plane interfaces. Verify the plumbing and the service log:

```bash
sudo ip netns exec srl ip -br link    # expect mgmt0 and e1-1..e1-N
sudo journalctl -u srlinux.service | grep -i wiring
```

Also confirm the SSSE3 CPU instruction set is available to the switch
VM (`grep -c ssse3 /proc/cpuinfo`), which the XDP datapath requires.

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
# On the switch host, capture on a physical NIC or its host bridge
sudo tcpdump -i eth2 -evnn
sudo tcpdump -i hs-srl-br-1 -evnn

# On devstack, watch traffic on the trunk
sudo tcpdump -i trunk0 -evnn vlan 103
```

## Restarting the Switch

The `srlinux.service` unit is safe to restart. Stopping it stops the
container gracefully (30 second SIGTERM window) and removes the
network namespace and the host bridges; the physical NICs stay on the
host and all plumbing is software, recreated on the next start:

```bash
sudo systemctl restart srlinux.service
```
