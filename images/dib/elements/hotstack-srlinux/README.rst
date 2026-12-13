================
hotstack-srlinux
================

This element creates a CentOS 10 Stream image that runs Nokia SR Linux
(Nokia SR Linux container image for the 7220 IXR data center routers) in
a privileged Podman container. SR Linux requires all dataplane
interfaces to be present in the container network namespace before its
``sr_linux`` process starts, so the startup script places the switch
data interfaces in a named network namespace and starts the container
sharing that namespace:

- Host ``eth1`` -> Namespace ``eth0`` = SR Linux ``mgmt0``
- Host ``eth2`` -> Namespace ``eth1`` = SR Linux ``ethernet-1/1``
- Host ``eth3`` -> Namespace ``eth2`` = SR Linux ``ethernet-1/2``
- Host ``eth4`` -> Namespace ``eth3`` = SR Linux ``ethernet-1/3``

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
  network namespace, moves host interfaces into it, generates the
  chassis topology file, starts the container, waits for the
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

Lifecycle and interface recovery
================================

SR Linux moves interfaces out of the container network namespace into
its own internal network namespaces: the management interface
(``mgmt0``) into ``srbase-mgmt``, and interfaces assigned to a
network-instance into a per-instance namespace. When the container
dies abruptly, those namespaces are destroyed and the interfaces
inside them are destroyed with them.

To keep the switch host recoverable:

- Failures after the container has started tear the switch down
  gracefully (``podman stop`` with a 30 second SIGTERM window) and
  return the interfaces to the host before the service reports the
  failure, so systemd restarts never hard-kill a running container.
- On every start the script recreates switch NICs that were lost:
  on a virtualized host the virtio PCI functions survive, so removing
  and rescanning the lost functions (only PCI functions bound to
  virtio_net without a network device are touched) re-probes the
  netdevs with their original MAC addresses.
- The script refuses to start when the switch management interface
  (the first interface of the configured range) is missing and could
  not be recovered, so the mgmt0 role can never silently end up on a
  data-port NIC.

Troubleshooting
===============

Check service status::

  systemctl status srlinux.service
  journalctl -u srlinux.service -f

Check the SR Linux container::

  podman ps --filter name=srl
  podman logs srl
  podman exec -it srl sr_cli

Check the network namespace and interface moves::

  ip netns exec srl ip link

The ``srlinux.service`` unit is safe to restart: stopping it stops the
container gracefully, returns the interfaces that are still in the
switch network namespace to the host, and only deletes the namespace
when nothing is left in it. Interfaces that were inside the SR Linux
internal namespaces when the container died are recreated from their
virtio PCI functions on the next start.
