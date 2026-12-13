================
hotstack-srlinux
================

This element creates a CentOS 10 Stream image that runs Nokia SR Linux
(Nokia SR Linux container image for the 7220 IXR data center routers) in
a privileged Podman container. SR Linux's emulated datapath (XDP)
forwards traffic between veth interfaces only, so the startup script
keeps the physical NICs on the host and wires each switch port through
a per-port Linux bridge joined to a veth pair; the container shares the
namespace that holds the veth ends:

- Host ``eth1`` -> bridge ``hs-srl-br-0`` -> veth -> Namespace ``eth0`` = SR Linux ``mgmt0``
- Host ``eth2`` -> bridge ``hs-srl-br-1`` -> veth -> Namespace ``e1-1`` = SR Linux ``ethernet-1/1``
- Host ``eth3`` -> bridge ``hs-srl-br-2`` -> veth -> Namespace ``e1-2`` = SR Linux ``ethernet-1/2``
- Host ``eth4`` -> bridge ``hs-srl-br-3`` -> veth -> Namespace ``e1-3`` = SR Linux ``ethernet-1/3``

SR Linux enumerates data-plane netdevs by the ``e1-<port>`` name
pattern, so the names above are required for the switch to adopt the
interfaces; the management interface is adopted from ``eth0`` and
renamed to ``mgmt0`` by SR Linux itself.

The SR Linux container image is freely available at
``ghcr.io/nokia/srlinux``. It runs without a license, emulating the
data center (7220 IXR) platforms; in this unlicensed mode the datapath
is limited to 1000 packets per second and the ``sr_linux`` process
restarts once a week, which is fine for lab use.

Environment Variables
=====================

DIB_SRLINUX_VERSION
  SR Linux version tag to pull from ``ghcr.io/nokia/srlinux`` during
  the build (default: ``latest``). The pulled image is saved as a
  podman archive that is embedded in the image and loaded at first
  boot; the version is also recorded as the container image reference
  (``srlinux-image-ref.txt``) that the startup script uses when no
  ``SRLINUX_IMAGE`` is set in the runtime configuration.

The build host must have ``podman`` and network access to
``ghcr.io``: the ``extra-data.d/10-pull-srlinux-image`` hook pulls and
saves the container image outside the chroot.

Overview
========

The image includes:

- Podman for running the SR Linux container
- Systemd services (``srlinux-import.service`` to load the embedded
  container image archive, ``srlinux.service`` to manage the switch
  lifecycle)
- Python startup script (``start-srlinux``) that creates the SR Linux
  network namespace and the bridge/veth interface plumbing, generates
  the chassis topology file, starts the container, waits for the
  management server and applies the startup configuration
- Default minimal startup configuration enabling NETCONF (port 830,
  ``mgmt`` network instance), the OpenConfig data models and automatic
  save of the running configuration (SR Linux >= 24.7.1; the OpenConfig
  part requires >= 24.10)

The chassis topology numbers (chassis/CPM/card/MDA) embedded in
``start-srlinux`` correspond to the fixed 7220 IXR / 7215 IXS
platforms. Only single-slot (fixed) platforms are supported, which
covers the whole 7220 IXR range used in the hotstack networking lab
scenarios.

Configuration
=============

The switch is configured via cloud-init by writing to
``/etc/hotstack-srlinux/config`` and
``/etc/hotstack-srlinux/startup-config``.

``/etc/hotstack-srlinux/config`` is a shell-style ``KEY=value`` file
with the following variables:

MGMT_INTERFACE
  Host management interface (default: ``eth0``).

SWITCH_INTERFACE_START
  First switch data interface (default: ``eth1``). This interface
  becomes the SR Linux management interface ``mgmt0``; the following
  interfaces become ``ethernet-1/N`` ports.

SWITCH_INTERFACE_COUNT
  Number of switch data interfaces (default: ``4``).

SWITCH_HOSTNAME
  Hostname for the SR Linux container (default: ``srl``).

SRLINUX_IMAGE
  Container image reference to run (default: the image reference
  recorded at build time, e.g. ``ghcr.io/nokia/srlinux:latest``).

SRL_TYPE
  SR Linux hardware profile (default: ``ixr-d2l``). Supported types:
  ``ixr-d1``, ``ixr-d2``, ``ixr-d3``, ``ixr-d2l``, ``ixr-d3l``,
  ``ixr-d4``, ``ixr-d5`` and ``ixs-a1``.

``/etc/hotstack-srlinux/startup-config`` contains the SR Linux startup
configuration in CLI format (``set / ...`` statements). It is applied
on top of the factory configuration when the switch first boots, then
committed and saved. When the file is not provided the built-in default
at ``/usr/share/hotstack-srlinux/default-startup.cli`` is applied.

The default configuration enables the OpenConfig data models via
``set / system management openconfig admin-state enable``, gated on the
platform advertising the OpenConfig feature (probed with
``sr_cli -d "info from state system features | grep openconfig"``).
When the probe finds no OpenConfig feature the line is dropped with a
warning. Newer SR Linux releases may
not expose the ``/system features`` state or the ``system management
openconfig`` configuration at all (the paths are guarded by the
``platform-imgmt`` YANG feature); if the startup log reports an empty
probe output, pin ``SRLINUX_VERSION`` to a release where the paths
exist.

Lifecycle
=========

The physical NICs never leave the host and the bridge/veth plumbing is
pure software, so the switch lifecycle is restart-safe by construction:
stopping the switch removes the container, the network namespace and
the host bridges, and the next start recreates the plumbing. A failed
start tears the switch down gracefully so a systemd restart begins
from a clean state.

Troubleshooting
===============

Check service status::

  systemctl status srlinux.service
  journalctl -u srlinux.service -f

Check the SR Linux container::

  podman ps --filter name=srl
  podman logs srl
  podman exec -it srl sr_cli

Check the interface plumbing::

  ip netns exec srl ip link
  ip link | grep hs-srl

The ``srlinux.service`` unit is safe to restart: stopping it stops the
container gracefully and removes the namespace and the host bridges;
all plumbing is software and is recreated on the next start.
