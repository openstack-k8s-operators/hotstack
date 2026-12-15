==================
hotstack-sonic-vs
==================

This element creates a CentOS 10 Stream image that runs SONiC
(Software for Open Networking in the Cloud) using systemd-nspawn
with a persistent network namespace.

Environment Variables
=====================

DIB_SONIC_IMAGE
  Path to the SONiC docker image file (e.g., docker-sonic-vs.gz).
  Required unless DIB_SONIC_BRANCH is set.

DIB_SONIC_MGMT_FRAMEWORK_IMAGE
  Path to the SONiC management framework docker image file
  (e.g., docker-sonic-mgmt-framework.gz). Required unless
  DIB_SONIC_BRANCH is set. The RESTCONF server of the management
  framework runs as a systemd-nspawn sidecar container, see
  `Management Framework Sidecar (RESTCONF)`_ below.

DIB_SONIC_BRANCH
  SONiC branch (e.g. ``202611``, ``master``) to fetch both images
  from during the build. When set, the latest successful build of the
  branch is downloaded through the SONiC artifacts API (see
  `Obtaining the SONiC Images`_ below) and
  DIB_SONIC_IMAGE/DIB_SONIC_MGMT_FRAMEWORK_IMAGE must not be set.

DIB_SONIC_DOWNLOAD_CACHE
  Cache directory for the images downloaded for DIB_SONIC_BRANCH,
  defaults to ``${DIB_IMAGE_CACHE}/sonic-downloads``.

Obtaining the SONiC Images
==========================

docker-sonic-vs.gz and docker-sonic-mgmt-framework.gz must come from
the same SONiC build. The easiest way is to let the build fetch them
by branch, either through the Makefile wrapper::

  make sonic SONIC_BRANCH=202611

or directly with diskimage-builder by setting DIB_SONIC_BRANCH::

  DIB_SONIC_BRANCH=202611 diskimage-builder dib/sonic-vs-image.yaml

Both resolve the latest successful build of the branch through the
SONiC artifacts API and download the two files from that single build
into ``${DIB_IMAGE_CACHE}/sonic-downloads/<branch>/<build-id>/`` (the
make wrapper points DIB_IMAGE_CACHE at ``.sonic-build/cache``),
reusing the cache on subsequent builds. Any release branch (e.g.
``202611``) or ``master`` works; ``make sonic_clean`` removes the
cache together with the build workdir. The resolved version (e.g.
``202611-1291244``) is recorded in the built image as
``/var/lib/sonic/sonic-version.txt``.

Alternatively fetch the images manually and pass them through
DIB_SONIC_IMAGE and DIB_SONIC_MGMT_FRAMEWORK_IMAGE. The unauthenticated
SONiC artifacts API serves the latest successful build of a branch::

  curl -L -o docker-sonic-vs.gz \
    "https://sonic-build.azurewebsites.net/api/sonic/artifacts?branchName=master&platform=vs&target=target/docker-sonic-vs.gz"
  curl -L -o docker-sonic-mgmt-framework.gz \
    "https://sonic-build.azurewebsites.net/api/sonic/artifacts?branchName=master&platform=vs&target=target/docker-sonic-mgmt-framework.gz"

Since the API always returns the latest build of the branch, download
both files together; alternatively lock to one immutable build through
the SONiC build UI
(https://sonic-build.azurewebsites.net/ui/sonic/pipelines, pipeline
"Azure.sonic-buildimage.official.vs"): open a succeeded build's
"sonic-buildimage.vs" artifact and take both ``target/`` files from
that build.

The builds mirrored at https://sonic.software work too: take the
docker-sonic-vs.gz download URL of the build and change the subpath
parameter (``subpath=/target/docker-sonic-mgmt-framework.gz``).

Verify both downloads are gzip archives and not HTML error pages
before building::

  file docker-sonic-vs.gz docker-sonic-mgmt-framework.gz

Overview
========

The image includes:

- systemd-nspawn for running the SONiC container
- Custom SONiC-VS rootfs with SSH access and admin user pre-configured
- Persistent network namespace that survives container restarts
- Systemd service (sonic.service) to manage the container lifecycle
- Python setup script (setup-sonic) that creates namespace and moves interfaces
- Default minimal configuration for management access
- Support for config_db.json configuration format
- Uses S6000 default hardware configuration (40G ports, 4 lanes per port)
- Management framework sidecar container (sonic-mgmt.service) serving
  RESTCONF on the switch management interface

Configuration
=============

The SONiC switch is configured via cloud-init by writing to
/etc/hotstack-sonic/config and /etc/hotstack-sonic/config_db.json.

The config file contains shell-style variables for the host configuration:
- MGMT_INTERFACE: Host management interface (default: eth0)
- SWITCH_INTERFACE_START: First interface to move to container (default: eth1)
- SWITCH_INTERFACE_COUNT: Number of interfaces to move (default: 5)
Host interfaces are moved and renamed into a persistent network namespace (sonic-ns)
before the container starts, ensuring they survive container restarts:
- Host eth1 -> Namespace eth0 (SONiC management interface)
- Host eth2 -> Namespace eth1 (first data port)
- Host eth3 -> Namespace eth2 (second data port)
- etc.

The config_db.json file contains SONiC native configuration in JSON format.

Interface Mapping
==================

The setup-sonic script moves and renames host interfaces into the sonic-ns
namespace. This renaming ensures the management interface is always eth0
inside the container:

- Host eth1 becomes namespace eth0 (used for SONiC management)
- Host eth2 becomes namespace eth1 (first data port)
- Host eth3 becomes namespace eth2 (second data port)
- etc.

The SONiC container uses the default Force10-S6000 hardware configuration.
Configure ports in config_db.json using standard SONiC port naming.

Network Namespace Architecture
================================

The container uses a persistent network namespace (sonic-ns) that survives
container restarts:

1. **Setup Phase** (before container starts):
   - Create persistent namespace: /var/run/netns/sonic-ns
   - Move and rename host interfaces (eth1->eth0, eth2->eth1, etc.) into sonic-ns
   - Configure management interface IP from config_db.json
   - Interfaces remain in namespace even if container crashes

2. **Container Start**:
   - systemd-nspawn joins the sonic-ns namespace
   - SONiC processes see eth0, eth1, eth2, etc. immediately
   - No race conditions or timing issues

3. **Container Restart**:
   - Namespace persists with interfaces intact
   - Container rejoins same namespace
   - No interface movement needed

This solves the critical issue where interfaces were lost when the podman
container restarted, as they were tied to the container's ephemeral namespace.

Management Interface Configuration
===================================

In hardware SONiC, the ``hostcfgd`` daemon reads the ``MGMT_INTERFACE`` section
from Redis CONFIG_DB and applies it to ``eth0``. However, ``hostcfgd`` requires
full systemd and other system services not available in containerized SONiC-VS.

Instead, the ``setup-sonic`` script (which runs on the host before the container
starts) reads the ``MGMT_INTERFACE`` configuration from ``config_db.json`` and
applies it directly to ``eth0`` in the ``sonic-ns`` network namespace using
standard Linux ``ip`` commands.

This approach is cleaner than configuring the IP inside the container because:

- No timing issues - IP is configured before container starts
- No capability concerns - runs with full host privileges
- Simpler architecture - all network setup happens in one place
- Management interface is ready immediately when container starts

Example ``MGMT_INTERFACE`` configuration in ``config_db.json``::

  "MGMT_INTERFACE": {
    "eth0|192.168.32.113/24": {
      "gwaddr": "192.168.32.1"
    }
  }

The ``setup-sonic`` script extracts this configuration and applies it to ``eth0``
in the persistent network namespace before ``systemd-nspawn`` starts the container.

SSH Access
==========

The custom SONiC-VS rootfs includes SSH access pre-configured:

- **Admin user**: Pre-created with sudo, redis, and frrvty groups (password: "password")
- **SSH daemon**: Starts automatically via supervisord
- **Authentication**: Supports both SSH keys and password authentication

Example cloud-init configuration for SSH key authentication::

  write_files:
    - path: /etc/hotstack-sonic/authorized_keys
      content: |
        ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC... user@host
      owner: root:root
      permissions: '0644'

To access the switch via SSH (using keys or password "password")::

  ssh admin@<switch-ip>

Or from the host using machinectl::

  machinectl shell sonic

The admin user has full sudo access (password: "password") and can run all SONiC CLI
commands (show, config) and FRR commands (vtysh).

Management Framework Sidecar (RESTCONF)
=======================================

The SONiC management framework provides the RESTCONF server
(``rest_server``, RESTCONF root ``/restconf``, HTTPS on port 443). It
is not part of the docker-sonic-vs image, so the element installs it
as a second systemd-nspawn container that shares the SONiC persistent
network namespace::

  +-------------------------------------------------------------+
  | switch host (CentOS 10 Stream)                              |
  |                                                             |
  |  sonic.service                sonic-mgmt.service            |
  |  +---------------------+      +--------------------------+  |
  |  | nspawn: sonic       |      | nspawn: sonic-mgmt       |  |
  |  |  supervisord:       |      |  supervisord:            |  |
  |  |   redis, sshd, ...  |      |   rest-server (RESTCONF) |  |
  |  +---------------------+      +--------------------------+  |
  |         |                            |                      |
  |         +--- /var/run/netns/sonic-ns +                      |
  |        127.0.0.1:6379 redis / :22 sshd / :443 RESTCONF      |
  +-------------------------------------------------------------+

The sidecar is wired to the SONiC container through:

- **Network namespace**: the container joins sonic-ns
  (--network-namespace-path), so the RESTCONF server listens on the
  switch management interface and reaches the SONiC redis and sshd
  over TCP loopback.
- **/etc/sonic**: bind-mounted from /var/lib/sonic, the same
  directory sonic.service mounts into the SONiC container.
- **database_config.json**: /var/lib/sonic-mgmt/database_config.json
  is generated at image build time from the SONiC rootfs copy with
  the redis ``unix_socket_path`` entries removed, and mounted over
  /run/redis/sonic-db/database_config.json. Both translib (the REST
  server) and sonic-cfggen read this canonical path; without the
  socket paths they connect to redis over TCP loopback through the
  shared namespace.
- **Authentication**: with the default ``client_auth=user`` the REST
  server authenticates basic-auth credentials with an SSH login to
  127.0.0.1:22, which lands on the SONiC sshd through the shared
  namespace. Write authorization resolves the "admin" user and group
  in the sidecar's /etc/passwd and /etc/group; the sidecar rootfs
  therefore pre-creates the admin user (UID/GID 1000) with the same
  Containerfile technique used for the SONiC rootfs.

Both images (docker-sonic-vs.gz and docker-sonic-mgmt-framework.gz)
are consumed entirely at image build time on the build host; no
container runtime is installed in the switch host image.

Verify the RESTCONF server from the switch host or the lab
controller::

  # Sidecar state on the switch host
  systemctl status sonic-mgmt.service
  machinectl shell sonic-mgmt
  supervisorctl status

  # RESTCONF root discovery (self-signed certificate)
  curl -sk -u admin:password https://<switch-ip>/.well-known/host-meta

Custom Rootfs Build
===================

During disk image creation (DIB), a custom SONiC-VS rootfs is prepared:

1. Base SONiC-VS podman image is loaded on the build host
2. Custom image is built using Containerfile from the DIB element
3. Rootfs is extracted from the custom image during the DIB build
4. Rootfs tar archive is included in the disk image and extracted to /var/lib/machines/sonic during installation

The custom rootfs adds:
- sudo package
- admin user (UID 1000) with proper groups (sudo, redis, frrvty)
- SSH host keys and daemon configuration
- Admin user password set to "password" for ML2 driver compatibility
- Fake docker wrapper for SONiC CLI compatibility
- FRR daemon support (ospfd, bgpd) with supervisord configurations

This approach ensures consistent images across all deployments and faster
first boot times compared to building at runtime.

To customize the rootfs, edit the Containerfile in the
images/dib/elements/hotstack-sonic-vs/extra-data.d/ directory and rebuild
the disk image.

The management framework rootfs is prepared the same way: the
docker-sonic-mgmt-framework.gz archive is loaded on the build host,
customized with Containerfile-mgmt (adds the admin user, UID/GID
1000), and the extracted rootfs is installed to
/var/lib/machines/sonic-mgmt by
extra-data.d/12-build-mgmt-framework-rootfs and
install.d/51-import-mgmt-framework.

Startup Sequence
================

1. **sonic.service ExecStartPre**:
   - Runs: /usr/local/bin/setup-sonic
   - Creates persistent network namespace (sonic-ns) with loopback
   - Moves and renames host interfaces into the namespace
   - Configures management interface IP from config_db.json
   - Prepares configuration files (config_db.json, bgpd.conf, ospfd.conf, sonic_version.yml)

2. **sonic.service ExecStart**:
   - Runs: systemd-nspawn with --network-namespace-path=/var/run/netns/sonic-ns
   - Container boots and joins the persistent namespace
   - SONiC's start.sh runs and initializes services
   - All interfaces are already present (no race conditions)
   - BGPD_GRACEFUL_RESTART_ARG is passed with --setenv: SONiC's rendered
     frr supervisord configuration references it through
     %(ENV_BGPD_GRACEFUL_RESTART_ARG)s in the bgpd command. Docker
     images provide the variable via ENV; under systemd-nspawn it must
     be set explicitly or supervisord refuses to start. Future SONiC
     versions referencing more ENV_ names need matching --setenv
     entries in sonic.service (the supervisord parse error lists the
     available names).

3. **sonic-mgmt.service** (After/Wants sonic.service):
   - ExecStartPre waits for redis to answer PING over TCP loopback
     in sonic-ns (/usr/local/bin/wait-for-sonic-db)
   - Runs: systemd-nspawn with --network-namespace-path=/var/run/netns/sonic-ns
   - Container joins the same namespace as SONiC
   - supervisord starts rsyslogd, start.sh and rest-server.sh
   - The RESTCONF server listens on :443 with a self-signed certificate

Troubleshooting
===============

Check namespace and interfaces::

  # List network namespaces
  ip netns list

  # Check interfaces in sonic-ns namespace
  ip netns exec sonic-ns ip link show

  # Check container status
  machinectl status sonic

  # View container logs
  journalctl -u sonic.service -f

Access container::

  # Interactive shell
  machinectl shell sonic

  # Run command
  machinectl shell sonic /usr/bin/supervisorctl status

Inside container, verify SONiC::

  # Check interfaces
  ip link show

  # Check SONiC configuration
  cat /usr/share/sonic/hwsku/lanemap.ini
  cat /usr/share/sonic/hwsku/port_config.ini

  # Check SONiC services
  supervisorctl status

  # Access SONiC CLI
  show interfaces status
  show ip ospf neighbor

Troubleshoot the management framework sidecar::

  # Check the sidecar unit on the switch host
  systemctl status sonic-mgmt.service
  journalctl -u sonic-mgmt.service -f

  # Interactive shell in the sidecar container
  machinectl shell sonic-mgmt

  # Check the RESTCONF server inside the sidecar; its logs are
  # written by the container's rsyslogd
  machinectl shell sonic-mgmt /usr/bin/supervisorctl status
  machinectl shell sonic-mgmt /usr/bin/tail /var/log/syslog

  # Verify the generated database config points redis at TCP loopback
  grep -A2 '"redis"' /var/lib/sonic-mgmt/database_config.json
