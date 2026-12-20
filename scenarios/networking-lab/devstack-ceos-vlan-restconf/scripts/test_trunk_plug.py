#!/usr/bin/env python3
"""Exercise NGS trunk plugging against the devstack CEOS lab.

Creates a trunk parent port on the switch, binds it, adds and
removes subports, and verifies the switched-vlan configuration
on the device after every step.

The script authenticates as the ironic service account. Policy
denies port binding updates to the admin user, while the ironic
service account holds the required role.

Run from the devstack host or any machine that can reach both
the devstack API and the switch. Requires openstacksdk and
ncclient. On the hotstack controller both are installed in
the hot-venv (see controller_install_netconf_client); run
the script with that interpreter:

    /opt/hot-venv/bin/python3 test_trunk_plug.py

Usage:
    ./test_trunk_plug.py             run the test
    ./test_trunk_plug.py --cleanup   remove resources from earlier runs

The OpenStack credentials are hardcoded; the script ignores
OS_* environment variables, so an exported OS_CLOUD (such as
devstack-admin on the controller) cannot change them.
"""

import argparse
import os
import sys
import time
import xml.etree.ElementTree as ET

import openstack
from ncclient import manager as ncmanager

# OpenStack. Matches the devstack-ceos-vlan-restconf scenario.
# Hardcoded; connect() ignores OS_* environment variables.
AUTH_URL = "http://192.168.32.20/identity/v3"
USERNAME = "ironic"
PASSWORD = "secret"
PROJECT_NAME = "service"
USER_DOMAIN_NAME = "Default"
PROJECT_DOMAIN_NAME = "Default"
REGION_NAME = "RegionOne"

# Switch, as configured in ml2_conf_genericswitch.ini.
SWITCH_HOST = "switch.stack.lab"
SWITCH_PORT = 830
SWITCH_USERNAME = "admin"
SWITCH_PASSWORD = "admin"

# The parent port is plugged here. Ethernet1 is the lab uplink
# and the NGS trunk port. Do not plug the parent port there.
PARENT_SWITCH_PORT = "Ethernet2"
LLI = [
    {
        "switch_id": "22:57:f8:dd:01:01",
        "switch_info": "switch",
        "port_id": PARENT_SWITCH_PORT,
    }
]

# The lab networks, looked up by name at runtime. devstack
# allocates the provider VLANs from the tenant range when it
# creates the networks, so the IDs differ between deployments;
# the script reads them instead of hardcoding VLAN IDs.
# ('private' also exists but belongs to the demo project and is
# not visible to the ironic account.)
PARENT_NETWORK = "shared"
SUBPORT_NETWORK = "provisioning"

BIND_HOST = "trunk-test-host"
PREFIX = "trunk-test-"

OC_IF = "http://openconfig.net/yang/interfaces"
OC_ETH = "http://openconfig.net/yang/interfaces/ethernet"
OC_VLAN = "http://openconfig.net/yang/vlan"
NS = {"oc-if": OC_IF, "oc-eth": OC_ETH, "oc-vlan": OC_VLAN}


def connect():
    # Everything is hardcoded. openstack.connect() merges OS_*
    # variables and the OS_CLOUD clouds.yaml entry into the
    # config even when explicit values are passed, so scrub the
    # environment first; the controller shell often exports
    # OS_CLOUD=devstack-admin for the openstack CLI.
    for name in [v for v in os.environ if v.startswith("OS_")]:
        del os.environ[name]

    return openstack.connect(
        auth_url=AUTH_URL,
        username=USERNAME,
        password=PASSWORD,
        project_name=PROJECT_NAME,
        user_domain_name=USER_DOMAIN_NAME,
        project_domain_name=PROJECT_DOMAIN_NAME,
        region_name=REGION_NAME,
    )


def get_lab_networks(conn):
    """Look up the lab networks and their provider VLANs.

    devstack allocates the VLANs from the tenant range when it
    creates the networks, so the IDs differ between deployments.
    Returns a {name: network} mapping, or None on error.
    """
    networks = {}
    for name in (PARENT_NETWORK, SUBPORT_NETWORK):
        net = conn.network.find_network(name)
        if net is None or net.provider_segmentation_id is None:
            print(
                "ERROR: cannot read network %s or its provider" " segmentation" % name
            )
            return None
        networks[name] = net
    return networks


def cleanup(conn):
    """Delete resources left over from earlier runs."""
    for trunk in conn.network.trunks():
        if trunk.name and trunk.name.startswith(PREFIX):
            conn.network.delete_trunk(trunk)
    for port in conn.network.ports():
        if port.name and port.name.startswith(PREFIX):
            conn.network.delete_port(port)


def trunk_subport_action(conn, trunk_id, action, sub_ports):
    """Call a trunk action endpoint.

    openstacksdk does not wrap the add_subports and remove_subports
    trunk actions, so drive the REST API directly.
    """
    endpoint = conn.session.get_endpoint(
        service_type="network", region_name=REGION_NAME
    )
    url = "%s/v2.0/trunks/%s/%s" % (endpoint.rstrip("/"), trunk_id, action)
    response = conn.session.put(url, json={"sub_ports": sub_ports})
    response.raise_for_status()
    return response.json()


def get_switch_vlan_config():
    """Return (mode, native_vlan, trunk_vlans) of the parent port."""
    filt = (
        '<interfaces xmlns="%s">'
        "<interface><name>%s</name>"
        '<ethernet xmlns="%s">'
        '<switched-vlan xmlns="%s"><config>'
        "<interface-mode/><native-vlan/><trunk-vlans/>"
        "</config></switched-vlan>"
        "</ethernet>"
        "</interface>"
        "</interfaces>" % (OC_IF, PARENT_SWITCH_PORT, OC_ETH, OC_VLAN)
    )
    with ncmanager.connect(
        host=SWITCH_HOST,
        port=SWITCH_PORT,
        username=SWITCH_USERNAME,
        password=SWITCH_PASSWORD,
        hostkey_verify=False,
        timeout=30,
        device_params={"name": "default"},
    ) as conn:
        reply = conn.get(filter=("subtree", filt))
    return parse_switch_vlan_config(reply.data_xml)


def parse_switch_vlan_config(data_xml):
    root = ET.fromstring(data_xml)
    iface = root.find(".//oc-if:interface[oc-if:name='%s']" % PARENT_SWITCH_PORT, NS)
    if iface is None:
        return None, None, []
    cfg = iface.find(".//oc-vlan:switched-vlan/oc-vlan:config", NS)
    if cfg is None:
        return None, None, []
    mode = cfg.findtext("oc-vlan:interface-mode", None, NS)
    native = cfg.findtext("oc-vlan:native-vlan", None, NS)
    vlans = []
    for entry in cfg.findall("oc-vlan:trunk-vlans", NS):
        text = (entry.text or "").strip()
        if not text:
            continue
        # The openconfig vlan-range union member is the string
        # 'low..high'; single VLANs are plain integers.
        if ".." in text:
            low, high = text.split("..", 1)
            vlans.extend(range(int(low), int(high) + 1))
        else:
            vlans.append(int(text))
    return mode, (int(native) if native else None), vlans


def verify(failures, step, expect_mode, expect_native, expect_vlans):
    mode, native, vlans = get_switch_vlan_config()
    print(
        "%s: interface-mode=%s native-vlan=%s trunk-vlans=%s"
        % (PARENT_SWITCH_PORT, mode, native, sorted(vlans))
    )
    ok = (
        mode == expect_mode
        and native == expect_native
        and sorted(vlans) == sorted(expect_vlans)
    )
    print("%s: %s" % (step, "PASS" if ok else "FAIL"))
    if not ok:
        failures.append(step)


def wait_port_active(conn, port_id, timeout=30):
    port = conn.network.get_port(port_id)
    for _ in range(timeout):
        if port.status == "ACTIVE":
            break
        time.sleep(1)
        port = conn.network.get_port(port_id)
    return port


def run_test(conn):
    failures = []

    networks = get_lab_networks(conn)
    if networks is None:
        return ["network lookup"]

    vlans = {name: net.provider_segmentation_id for name, net in networks.items()}
    print("network VLANs: %s" % vlans)
    parent_net = networks[PARENT_NETWORK]
    native_vlan = vlans[PARENT_NETWORK]
    sub_vlan = vlans[SUBPORT_NETWORK]

    # The subport segmentation ID is its network's provider
    # VLAN, as the networking-baremetal trunk flow uses them.
    sub1 = conn.network.create_port(
        name=PREFIX + "sub-1", network_id=networks[SUBPORT_NETWORK].id
    )
    parent = conn.network.create_port(
        name=PREFIX + "parent",
        network_id=parent_net.id,
        binding_vnic_type="baremetal",
        binding_profile={"local_link_information": LLI},
    )
    trunk = conn.network.create_trunk(
        name=PREFIX + "trunk",
        port_id=parent.id,
        sub_ports=[
            {
                "port_id": sub1.id,
                "segmentation_type": "vlan",
                "segmentation_id": sub_vlan,
            },
        ],
    )
    print("created trunk %s, parent port %s" % (trunk.id, parent.id))

    # 1. Bind the parent port. This exercises the plug path.
    conn.network.update_port(parent.id, binding_host_id=BIND_HOST)
    port = wait_port_active(conn, parent.id)
    print(
        "parent port: status=%s vif_type=%s host=%s"
        % (port.status, port.binding_vif_type, port.binding_host_id)
    )
    if port.binding_vif_type != "other":
        print("WARNING: expected NGS to bind the parent port" " (vif_type other)")
        failures.append("bind")
    verify(
        failures, "plug with trunk (%s)" % sub_vlan, "TRUNK", native_vlan, [sub_vlan]
    )

    # 2. Add a subport to the bound trunk. This exercises the
    #    trunk driver flow. The port sits on the parent network,
    #    the only other network the ironic account can read, so
    #    its VLAN is also the native VLAN and appears in the
    #    allowed VLAN list too.
    sub2 = conn.network.create_port(name=PREFIX + "sub-2", network_id=parent_net.id)
    trunk_subport_action(
        conn,
        trunk.id,
        "add_subports",
        [
            {
                "port_id": sub2.id,
                "segmentation_type": "vlan",
                "segmentation_id": native_vlan,
            }
        ],
    )
    verify(
        failures,
        "add subport (%s)" % native_vlan,
        "TRUNK",
        native_vlan,
        [sub_vlan, native_vlan],
    )

    # 3. Remove a subport from the bound trunk.
    trunk_subport_action(conn, trunk.id, "remove_subports", [{"port_id": sub2.id}])
    verify(
        failures, "remove subport (%s)" % native_vlan, "TRUNK", native_vlan, [sub_vlan]
    )

    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="delete resources from earlier runs and exit",
    )
    args = parser.parse_args()

    conn = connect()
    cleanup(conn)
    if args.cleanup:
        print(
            "cleaned up. Note: NGS disables the switch port on"
            " unplug. Re-enable it on the switch with"
            " 'default interface %s' if needed." % PARENT_SWITCH_PORT
        )
        return 0

    failures = run_test(conn)
    print()
    if failures:
        print("FAILED: %s" % ", ".join(failures))
        return 1
    print(
        "All checks passed. Resources are left for inspection."
        " Run with --cleanup to remove them."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
