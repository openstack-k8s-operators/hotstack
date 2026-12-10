# Troubleshooting

## Switches Not Booting
- Check OpenStack console logs for the switch instances
- Verify the `hotstack-ceos` image is properly configured
- Check cloud-init logs: `sudo journalctl -u cloud-init`
- Verify the cEOS container is running: `sudo systemctl status ceos.service`

## Switches Not Reachable
- Verify management interface configuration on switches: `show interface Management0`
- Check DNS resolution from controller: `dig spine01.stack.lab @192.168.32.254`
- Ensure routes are configured in management VRF: `show ip route vrf MGMT`
- Check that Management0 received DHCP address: `show ip interface Management0`

## OSPF Not Working
- Verify OSPF is running: `show ip ospf`
- Check OSPF neighbors: `show ip ospf neighbor`
- Verify interface MTU matches on both ends: `show interface Ethernet1`
- Check OSPF interface configuration: `show ip ospf interface`

## BGP EVPN Not Working
- Verify BGP is running: `show bgp summary`
- Check BGP EVPN neighbors: `show bgp evpn summary`
- Verify loopback reachability: `ping 10.255.255.1 source 10.255.255.3`
- Check BGP configuration: `show running-config section bgp`

## VLAN-to-VNI mapping / learned MACs and IPs
- Confirm VLAN ↔ VNI binding: `show vxlan vni`
- Learned MACs on overlay: `show vxlan address-table`
- Learned MACs on local VLAN ports: `show mac address-table dynamic` (narrow with `vlan <vlan-id>`)
- EVPN Type-2 MAC/IP routes: `show bgp evpn route-type mac-ip`

## NETCONF
- Test NETCONF from devstack to switch (port 830):
  `ssh -s -p 830 admin@leaf01.stack.lab netconf`
- Check the NETCONF management agent on the switch: `show management api netconf`
- Verify the transport is served in the MGMT VRF (see `management api netconf` in the startup configs)
- Review NGS NETCONF session logs: `sudo journalctl -u devstack@q-svc | grep -i netconf` on devstack

## Packet capture on cEOS (tcpdump in bash)
- `bash` → `sudo tcpdump -i eth3` (Linux `ethN` from `ip link`, not `EthernetN`)

## Devstack Deployment Issues
- Check network connectivity on trunk0: `ip link show trunk0`
- Verify trunk0 is added to br-ex: `sudo ovs-vsctl show`
- Review devstack logs: `/opt/stack/logs/stack.sh.log`
- Check neutron-server logs: `sudo journalctl -u devstack@q-svc`

## ML2 Not Configuring Switches
- Verify networking-generic-switch credentials in `/etc/neutron/plugins/ml2/ml2_conf_genericswitch.ini`
- Check neutron-server can reach switches: `ping 192.168.32.113` from devstack
- Review neutron-server logs for genericswitch errors: `sudo journalctl -u devstack@q-svc | grep genericswitch`
- Test NETCONF connectivity manually (see the NETCONF section above)
- Confirm the VLAN to VNI mapping the driver should have pushed: `show run interfaces Vxlan1`

## Container-Specific Issues
- Check cEOS container status: `sudo podman ps` or `sudo docker ps`
- View container logs: `sudo podman logs ceos` or `sudo docker logs ceos`
- Restart cEOS service: `sudo systemctl restart ceos.service`
- Verify cEOS image is loaded: `sudo podman images` or `sudo docker images`
