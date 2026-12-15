# Troubleshooting Network Connectivity

## Access Methods

- **SONiC Switch Container**: `ssh admin@switch.stack.lab` (password: `password`)
- **Switch Container Host**: `ssh zuul@switch-host.stack.lab`
- **Devstack**: `ssh stack@devstack.stack.lab`

## Verify RESTCONF

### Is the RESTCONF server running?

The RESTCONF server runs in the `sonic-mgmt` sidecar container, a
second systemd-nspawn machine on the switch host that shares the
SONiC network namespace.

```bash
# On the switch host (ssh zuul@switch-host.stack.lab)
systemctl status sonic-mgmt.service
journalctl -u sonic-mgmt.service -f

# Inside the sidecar container
sudo machinectl shell sonic-mgmt
supervisorctl status

# The server must listen on port 443 in the shared namespace
sudo ip netns exec sonic-ns ss -tlnp | grep 443
```

### Can the server be reached and does auth work?

Run from the controller or devstack node. A `401` means the server is
up but authentication failed; a connection refused/timeout means the
server is down or unreachable.

```bash
# RESTCONF root discovery
curl -sk -u admin:password https://switch.stack.lab/.well-known/host-meta

# RESTCONF capabilities
curl -sk -u admin:password \
  https://switch.stack.lab/restconf/data/ietf-restconf-monitoring:restconf-state/capabilities

# Read the switched-vlan state of an Ironic port
curl -sk -u admin:password \
  https://switch.stack.lab/restconf/data/openconfig-interfaces:interfaces/interface=Ethernet4/openconfig-if-ethernet:ethernet/openconfig-vlan:switched-vlan
```

The server authenticates basic-auth credentials by SSH-ing to
`127.0.0.1:22` inside the switch, so the credentials are the switch
SSH credentials (`admin`/`password`), and write operations require the
user to be in the `admin` group.

### Did NGS operations reach the switch?

```bash
# On devstack, NGS logs end up in the neutron-server (q-svc) logs,
# search for RESTCONF requests and errors
sudo journalctl -u devstack@q-svc | grep -i "restconf\|generic"

# On the switch, compare VLAN membership with what NGS should have
# configured; the pre-provisioned state is Ethernet0 tagged on
# VLANs 103-105, while Ethernet4/Ethernet8 are managed dynamically
show vlan config
```

Remember that `ngs_manage_vlans = False` in this scenario: NGS never
creates or deletes VLANs and never tags the uplink trunk port, those
only come from `switch-config_db.json`. Only the access-port
membership of `Ethernet4` and `Ethernet8` changes through RESTCONF.

## Verify Network Topology

### SONiC Switch VLAN Configuration
```bash
# Check VLAN configuration
show vlan config

# Check interface status
ip link show | grep -E "Ethernet0|Ethernet4|Ethernet8|Vlan"
```

### Devstack VLAN Interfaces
```bash
# Check trunk and bridge interfaces
ip link show | grep -E "trunk0|br-ex"
```

## Check Interface Statistics

### On SONiC Switch
```bash
# Check baremetal-facing ports
ip -s link show Ethernet4  # ironic0
ip -s link show Ethernet8  # ironic1

# Check trunk to devstack
ip -s link show Ethernet0

# Check bridge and VLAN interfaces
ip -s link show Bridge
ip -s link show Vlan103
ip -s link show Vlan104
ip -s link show Vlan105

# Look for:
# - RX/TX errors
# - RX/TX dropped packets
# - Collisions
```

### On Devstack
```bash
# Check trunk interface
ip -s link show trunk0

# Check bridge interfaces
ip -s link show br-ex
ip -s link show br-ex.103

# Look for dropped or error counters
```

## Capture Network Traffic

### Basic Packet Capture

**On Devstack:**
```bash
# Watch traffic on VLAN 103
sudo tcpdump -i trunk0 -evnn vlan 103

# Filter by port (e.g., Ironic API on port 80)
sudo tcpdump -i trunk0 -evnn vlan 103 and port 80

# More verbose output with packet contents
sudo tcpdump -i trunk0 -evvvnXX vlan 103
```

**On SONiC Switch:**
```bash
# Capture on baremetal-facing port
sudo tcpdump -i Ethernet4 -evnn

# Capture on trunk to devstack
sudo tcpdump -i Ethernet0 -evnn vlan 103

# Capture on bridge with VLAN filter
sudo tcpdump -i Bridge -evnn vlan 103
```
