CONTROLLER_IMAGE_NAME        ?= controller.qcow2
CONTROLLER_IMAGE_FORMAT      ?= raw
CONTROLLER_DIB_VENV          ?= $(HOME)/controller-dib-venv
CONTROLLER_DIB_WORKDIR       ?= $(CURDIR)/.controller-build
CONTROLLER_BASE_IMAGE_FILE   ?= CentOS-Stream-GenericCloud-10-latest.x86_64.qcow2
MICROSHIFT_VERSION           ?= 4.20
MICROSHIFT_IMAGE_NAME        ?= microshift-$(MICROSHIFT_VERSION).qcow2
MICROSHIFT_IMAGE_FORMAT      ?= qcow2
MICROSHIFT_DIB_VENV          ?= $(HOME)/microshift-dib-venv
MICROSHIFT_DIB_WORKDIR       ?= $(CURDIR)/.microshift-build
MICROSHIFT_RPM_ARCHIVE       ?=
BLANK_IMAGE_NAME             ?= blank-image.qcow2
BLANK_IMAGE_FORMAT           ?= raw
BLANK_IMAGE_SIZE             ?= 1M
UEFI_NETBOOT_IMAGE_NAME      ?= uefi-netboot.img
UEFI_NETBOOT_IMAGE_SIZE      ?= 10M
UEFI_NETBOOT_ESP_SIZE        ?= 8M
HOT_PXE_CHAIN_DIR           ?= $(CURDIR)/hot-pxe-chain
HOT_PXE_CHAIN_CONTAINER_IMAGE ?= localhost/hot-pxe-chain-build:latest
NAT64_IMAGE_NAME             ?= nat64-appliance.qcow2
NAT64_IMAGE_FORMAT           ?= raw
NAT64_CIFMW_DIR              ?= $(CURDIR)/.ci-framework
NAT64_BASEDIR                ?= $(CURDIR)/.nat64-build
CEOS_IMAGE_NAME              ?= ceos-switch-host.qcow2
CEOS_IMAGE_FORMAT            ?= qcow2
CEOS_DIB_VENV                ?= $(HOME)/ceos-dib-venv
CEOS_DIB_WORKDIR             ?= $(CURDIR)/.ceos-build
CEOS_TAR_IMAGE               ?=
SONIC_IMAGE_NAME             ?= sonic-vs-switch-host.qcow2
SONIC_IMAGE_FORMAT           ?= qcow2
SONIC_DIB_VENV               ?= $(HOME)/sonic-dib-venv
SONIC_DIB_WORKDIR            ?= $(CURDIR)/.sonic-build
SONIC_DOCKER_IMAGE           ?=
SONIC_MGMT_FRAMEWORK_IMAGE   ?=
SONIC_BRANCH                 ?=
NXOS_IMAGE_NAME              ?= nxos-switch-host.qcow2
NXOS_IMAGE_FORMAT            ?= qcow2
NXOS_DIB_VENV                ?= $(HOME)/nxos-dib-venv
NXOS_DIB_WORKDIR             ?= $(CURDIR)/.nxos-build
NXOS_QCOW2_IMAGE             ?=
SRLINUX_IMAGE_NAME           ?= srlinux-switch-host.qcow2
SRLINUX_IMAGE_FORMAT         ?= qcow2
SRLINUX_DIB_VENV             ?= $(HOME)/srlinux-dib-venv
SRLINUX_DIB_WORKDIR          ?= $(CURDIR)/.srlinux-build
SRLINUX_VERSION              ?= latest
VJUNOS_VMM_DATA_IMAGE        ?= vjunos-vmm-data.qcow2
VJUNOS_VMM_DATA_CONF         ?=

# diskimage-builder source URL (installed via pip directly from git)
DIB_SRC_URL                  ?= https://opendev.org/openstack/diskimage-builder

all: controller microshift blank nat64

clean: controller_clean microshift_clean blank_clean nat64_clean uefi-netboot_clean

controller: controller_dib_setup controller_dib_build controller_convert

controller_dib_setup:
	@if [ ! -d "$(CONTROLLER_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(CONTROLLER_DIB_VENV)..."; \
		python3 -m venv $(CONTROLLER_DIB_VENV); \
		. $(CONTROLLER_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(CONTROLLER_DIB_VENV)"; \
	fi

controller_dib_build: controller_dib_setup
	@echo "Building controller image using diskimage-builder..."
	@mkdir -p $(CONTROLLER_DIB_WORKDIR)/cache
	@. $(CONTROLLER_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(CONTROLLER_DIB_WORKDIR)/cache \
		BASE_IMAGE_FILE=$(CONTROLLER_BASE_IMAGE_FILE) \
		DIB_DEBUG_TRACE=1 \
		diskimage-builder dib/controller-image.yaml
	@echo "Controller image built successfully: $(CONTROLLER_IMAGE_NAME)"

controller_convert:
ifeq ($(CONTROLLER_IMAGE_FORMAT),raw)
	@echo "Converting controller image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(CONTROLLER_IMAGE_NAME) $(CONTROLLER_IMAGE_NAME).tmp
	mv $(CONTROLLER_IMAGE_NAME).tmp $(CONTROLLER_IMAGE_NAME)
	@echo "Controller image converted to raw format: $(CONTROLLER_IMAGE_NAME)"
endif

controller_clean:
	rm -f $(CONTROLLER_IMAGE_NAME)
	rm -f $(CONTROLLER_IMAGE_NAME).tmp
	rm -rf $(CONTROLLER_DIB_VENV)
	@if [ -z "$(CONTROLLER_DIB_WORKDIR)" ] || [ "$(CONTROLLER_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: CONTROLLER_DIB_WORKDIR is not set or is dangerous: $(CONTROLLER_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(CONTROLLER_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(CONTROLLER_DIB_WORKDIR); \
	fi

microshift: microshift_dib_setup microshift_dib_build microshift_convert

microshift_dib_setup:
	@if [ ! -d "$(MICROSHIFT_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(MICROSHIFT_DIB_VENV)..."; \
		python3 -m venv $(MICROSHIFT_DIB_VENV); \
		. $(MICROSHIFT_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(MICROSHIFT_DIB_VENV)"; \
	fi

microshift_dib_build: microshift_dib_setup
	@echo "Building MicroShift image using diskimage-builder..."
	@mkdir -p $(MICROSHIFT_DIB_WORKDIR)/cache
	@. $(MICROSHIFT_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(MICROSHIFT_DIB_WORKDIR)/cache \
		DIB_DEBUG_TRACE=1 \
		DIB_MICROSHIFT_VERSION=$(MICROSHIFT_VERSION) \
		DIB_MICROSHIFT_RPM_ARCHIVE=$(MICROSHIFT_RPM_ARCHIVE) \
		diskimage-builder dib/microshift-image.yaml
	@echo "MicroShift image built successfully: $(MICROSHIFT_IMAGE_NAME)"

microshift_convert:
ifeq ($(MICROSHIFT_IMAGE_FORMAT),raw)
	@echo "Converting MicroShift image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(MICROSHIFT_IMAGE_NAME) $(MICROSHIFT_IMAGE_NAME).tmp
	mv $(MICROSHIFT_IMAGE_NAME).tmp $(MICROSHIFT_IMAGE_NAME)
	@echo "MicroShift image converted to raw format: $(MICROSHIFT_IMAGE_NAME)"
endif

microshift_clean:
	rm -f $(MICROSHIFT_IMAGE_NAME)
	rm -f $(MICROSHIFT_IMAGE_NAME).tmp
	rm -rf $(MICROSHIFT_DIB_VENV)
	@if [ -z "$(MICROSHIFT_DIB_WORKDIR)" ] || [ "$(MICROSHIFT_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: MICROSHIFT_DIB_WORKDIR is not set or is dangerous: $(MICROSHIFT_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(MICROSHIFT_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(MICROSHIFT_DIB_WORKDIR); \
	fi

blank:
	qemu-img create -f $(BLANK_IMAGE_FORMAT) $(BLANK_IMAGE_NAME) $(BLANK_IMAGE_SIZE)

blank_clean:
	rm -f $(BLANK_IMAGE_NAME)

uefi-netboot: uefi-netboot_build_efi uefi-netboot_disk

uefi-netboot_build_efi:
	@echo "Building HotPxeChain.efi in container..."
	podman build -t $(HOT_PXE_CHAIN_CONTAINER_IMAGE) $(HOT_PXE_CHAIN_DIR)
	@echo "Extracting HotPxeChain.efi from container..."
	podman create --name hot-pxe-chain-extract $(HOT_PXE_CHAIN_CONTAINER_IMAGE) /bin/true
	podman cp hot-pxe-chain-extract:/edk2/Build/HotPxeChainPkg/RELEASE_GCC/X64/HotPxeChain.efi \
		$(HOT_PXE_CHAIN_DIR)/HotPxeChain.efi
	podman rm hot-pxe-chain-extract
	@echo "HotPxeChain.efi extracted to $(HOT_PXE_CHAIN_DIR)/HotPxeChain.efi"

uefi-netboot_disk: uefi-netboot_build_efi
	@echo "Creating GPT+ESP disk image..."
	truncate -s $(UEFI_NETBOOT_IMAGE_SIZE) $(UEFI_NETBOOT_IMAGE_NAME)
	sgdisk --clear \
		--new=1:2048:+$(UEFI_NETBOOT_ESP_SIZE) \
		--typecode=1:EF00 \
		--change-name=1:ESP \
		$(UEFI_NETBOOT_IMAGE_NAME)
	mformat -i $(UEFI_NETBOOT_IMAGE_NAME)@@1M -v RESCUE ::
	mmd -i $(UEFI_NETBOOT_IMAGE_NAME)@@1M ::EFI
	mmd -i $(UEFI_NETBOOT_IMAGE_NAME)@@1M ::EFI/BOOT
	mcopy -i $(UEFI_NETBOOT_IMAGE_NAME)@@1M \
		$(HOT_PXE_CHAIN_DIR)/HotPxeChain.efi ::EFI/BOOT/BOOTX64.EFI
	@echo "UEFI netboot image ready: $(UEFI_NETBOOT_IMAGE_NAME)"

uefi-netboot_clean:
	rm -f $(UEFI_NETBOOT_IMAGE_NAME)
	rm -f $(HOT_PXE_CHAIN_DIR)/HotPxeChain.efi
	-podman rmi $(HOT_PXE_CHAIN_CONTAINER_IMAGE) 2>/dev/null

nat64: nat64_setup nat64_build nat64_convert

nat64_setup:
	@if [ ! -d "$(NAT64_CIFMW_DIR)" ]; then \
		echo "Cloning ci-framework..."; \
		git clone https://github.com/openstack-k8s-operators/ci-framework.git $(NAT64_CIFMW_DIR); \
	fi
	@echo "Setting up molecule environment..."
	@cd $(NAT64_CIFMW_DIR) && make setup_molecule

nat64_build: nat64_setup
	@echo "Building NAT64 appliance image..."
	@mkdir -p $(NAT64_BASEDIR)
	@cd $(NAT64_CIFMW_DIR) && \
		. $(HOME)/test-python/bin/activate && \
		ansible-playbook -i localhost, -e nat64_basedir=$(NAT64_BASEDIR) $(CURDIR)/build-nat64-appliance-image.yaml
	@echo "Copying NAT64 image..."
	@cp $(NAT64_BASEDIR)/nat64_appliance/nat64-appliance.qcow2 $(NAT64_IMAGE_NAME)
	@echo "NAT64 appliance image built successfully: $(NAT64_IMAGE_NAME)"

nat64_convert:
ifeq ($(NAT64_IMAGE_FORMAT),raw)
	@echo "Converting NAT64 image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(NAT64_IMAGE_NAME) $(NAT64_IMAGE_NAME).tmp
	mv $(NAT64_IMAGE_NAME).tmp $(NAT64_IMAGE_NAME)
	@echo "NAT64 image converted to raw format: $(NAT64_IMAGE_NAME)"
endif

nat64_clean:
	rm -f $(NAT64_IMAGE_NAME)
	rm -f $(NAT64_IMAGE_NAME).tmp
	rm -rf $(NAT64_CIFMW_DIR)
	@if [ -z "$(NAT64_BASEDIR)" ] || [ "$(NAT64_BASEDIR)" = "/" ]; then \
		echo "ERROR: NAT64_BASEDIR is not set or is dangerous: $(NAT64_BASEDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(NAT64_BASEDIR)" ]; then \
		sudo rm -rf $(NAT64_BASEDIR); \
	fi
	rm -rf $(HOME)/test-python

ceos: ceos_verify_image ceos_dib_setup ceos_dib_build ceos_convert

ceos_verify_image:
	@if [ -z "$(CEOS_TAR_IMAGE)" ]; then \
		echo "ERROR: CEOS_TAR_IMAGE is not set."; \
		echo "Please provide the path to the cEOS tar.xz file:"; \
		echo "  make ceos CEOS_TAR_IMAGE=/path/to/cEOS64-lab-4.35.3F.tar.xz"; \
		exit 1; \
	fi
	@test -f $(CEOS_TAR_IMAGE) || (echo "ERROR: cEOS image not found: $(CEOS_TAR_IMAGE)" && exit 1)
	@echo "Using cEOS image: $(CEOS_TAR_IMAGE)"

ceos_dib_setup:
	@if [ ! -d "$(CEOS_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(CEOS_DIB_VENV)..."; \
		python3 -m venv $(CEOS_DIB_VENV); \
		. $(CEOS_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(CEOS_DIB_VENV)"; \
	fi

ceos_dib_build: ceos_dib_setup
	@echo "Building cEOS image using diskimage-builder..."
	@mkdir -p $(CEOS_DIB_WORKDIR)/cache
	@. $(CEOS_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(CEOS_DIB_WORKDIR)/cache \
		DIB_DEBUG_TRACE=1 \
		DIB_CEOS_IMAGE=$(CEOS_TAR_IMAGE) \
		diskimage-builder dib/ceos-image.yaml
	@echo "cEOS image built successfully: $(CEOS_IMAGE_NAME)"

ceos_convert:
ifeq ($(CEOS_IMAGE_FORMAT),raw)
	@echo "Converting cEOS image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(CEOS_IMAGE_NAME) $(CEOS_IMAGE_NAME).tmp
	mv $(CEOS_IMAGE_NAME).tmp $(CEOS_IMAGE_NAME)
	@echo "cEOS image converted to raw format: $(CEOS_IMAGE_NAME)"
endif

ceos_clean:
	rm -f $(CEOS_IMAGE_NAME)
	rm -f $(CEOS_IMAGE_NAME).tmp
	rm -rf $(CEOS_DIB_VENV)
	@if [ -z "$(CEOS_DIB_WORKDIR)" ] || [ "$(CEOS_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: CEOS_DIB_WORKDIR is not set or is dangerous: $(CEOS_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(CEOS_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(CEOS_DIB_WORKDIR); \
	fi

sonic: sonic_verify_image sonic_dib_setup sonic_dib_build sonic_convert

sonic_verify_image:
	@if [ -n "$(SONIC_BRANCH)" ]; then \
		if [ -n "$(SONIC_DOCKER_IMAGE)" ] || [ -n "$(SONIC_MGMT_FRAMEWORK_IMAGE)" ]; then \
			echo "ERROR: SONIC_BRANCH and explicit image paths are mutually exclusive."; \
			echo "ERROR: Use either:"; \
			echo "  make sonic SONIC_BRANCH=<branch>"; \
			echo "ERROR: or:"; \
			echo "  make sonic SONIC_DOCKER_IMAGE=<path> SONIC_MGMT_FRAMEWORK_IMAGE=<path>"; \
			exit 1; \
		fi; \
		echo "Fetching SONiC images for branch $(SONIC_BRANCH) during the build"; \
	elif [ -z "$(SONIC_DOCKER_IMAGE)" ] || [ -z "$(SONIC_MGMT_FRAMEWORK_IMAGE)" ]; then \
		echo "ERROR: Provide either a SONiC branch:"; \
		echo "  make sonic SONIC_BRANCH=202611"; \
		echo "ERROR: or both SONiC docker image file paths (same SONiC build):"; \
		echo "  make sonic SONIC_DOCKER_IMAGE=/path/docker-sonic-vs.gz \\"; \
		echo "       SONIC_MGMT_FRAMEWORK_IMAGE=/path/docker-sonic-mgmt-framework.gz"; \
		exit 1; \
	else \
		test -f $(SONIC_DOCKER_IMAGE) || (echo "ERROR: SONiC image not found: $(SONIC_DOCKER_IMAGE)" && exit 1); \
		test -f $(SONIC_MGMT_FRAMEWORK_IMAGE) || (echo "ERROR: SONiC management framework image not found: $(SONIC_MGMT_FRAMEWORK_IMAGE)" && exit 1); \
		echo "Using SONiC image: $(SONIC_DOCKER_IMAGE)"; \
		echo "Using SONiC management framework image: $(SONIC_MGMT_FRAMEWORK_IMAGE)"; \
	fi

sonic_dib_setup:
	@if [ ! -d "$(SONIC_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(SONIC_DIB_VENV)..."; \
		python3 -m venv $(SONIC_DIB_VENV); \
		. $(SONIC_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(SONIC_DIB_VENV)"; \
	fi

sonic_dib_build: sonic_verify_image sonic_dib_setup
	@echo "Building SONiC image using diskimage-builder..."
	@mkdir -p $(SONIC_DIB_WORKDIR)/cache
	@. $(SONIC_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(SONIC_DIB_WORKDIR)/cache \
		DIB_DEBUG_TRACE=1 \
		DIB_SONIC_IMAGE=$(SONIC_DOCKER_IMAGE) \
		DIB_SONIC_MGMT_FRAMEWORK_IMAGE=$(SONIC_MGMT_FRAMEWORK_IMAGE) \
		DIB_SONIC_BRANCH=$(SONIC_BRANCH) \
		diskimage-builder dib/sonic-vs-image.yaml
	@echo "SONiC image built successfully: $(SONIC_IMAGE_NAME)"

sonic_convert:
ifeq ($(SONIC_IMAGE_FORMAT),raw)
	@echo "Converting SONiC image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(SONIC_IMAGE_NAME) $(SONIC_IMAGE_NAME).tmp
	mv $(SONIC_IMAGE_NAME).tmp $(SONIC_IMAGE_NAME)
	@echo "SONiC image converted to raw format: $(SONIC_IMAGE_NAME)"
endif

sonic_clean:
	rm -f $(SONIC_IMAGE_NAME)
	rm -f $(SONIC_IMAGE_NAME).tmp
	rm -rf $(SONIC_DIB_VENV)
	@if [ -z "$(SONIC_DIB_WORKDIR)" ] || [ "$(SONIC_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: SONIC_DIB_WORKDIR is not set or is dangerous: $(SONIC_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(SONIC_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(SONIC_DIB_WORKDIR); \
	fi

nxos: nxos_verify_image nxos_dib_setup nxos_dib_build nxos_convert

nxos_verify_image:
	@if [ -z "$(NXOS_QCOW2_IMAGE)" ]; then \
		echo "ERROR: NXOS_QCOW2_IMAGE is not set."; \
		echo "Please provide the path to the NXOS qcow2 file:"; \
		echo "  make nxos NXOS_QCOW2_IMAGE=/path/to/nexus9300v64.10.5.3.F.qcow2"; \
		exit 1; \
	fi
	@test -f $(NXOS_QCOW2_IMAGE) || (echo "ERROR: NXOS image not found: $(NXOS_QCOW2_IMAGE)" && exit 1)
	@echo "Using NXOS image: $(NXOS_QCOW2_IMAGE)"

nxos_dib_setup:
	@if [ ! -d "$(NXOS_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(NXOS_DIB_VENV)..."; \
		python3 -m venv $(NXOS_DIB_VENV); \
		. $(NXOS_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(NXOS_DIB_VENV)"; \
	fi

nxos_dib_build: nxos_dib_setup
	@echo "Building NXOS image using diskimage-builder..."
	@mkdir -p $(NXOS_DIB_WORKDIR)/cache
	@. $(NXOS_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(NXOS_DIB_WORKDIR)/cache \
		DIB_DEBUG_TRACE=1 \
		DIB_NXOS_IMAGE=$(NXOS_QCOW2_IMAGE) \
		diskimage-builder dib/nxos-image.yaml
	@echo "NXOS image built successfully: $(NXOS_IMAGE_NAME)"

nxos_convert:
ifeq ($(NXOS_IMAGE_FORMAT),raw)
	@echo "Converting NXOS image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(NXOS_IMAGE_NAME) $(NXOS_IMAGE_NAME).tmp
	mv $(NXOS_IMAGE_NAME).tmp $(NXOS_IMAGE_NAME)
	@echo "NXOS image converted to raw format: $(NXOS_IMAGE_NAME)"
endif

nxos_clean:
	rm -f $(NXOS_IMAGE_NAME)
	rm -f $(NXOS_IMAGE_NAME).tmp
	rm -rf $(NXOS_DIB_VENV)
	@if [ -z "$(NXOS_DIB_WORKDIR)" ] || [ "$(NXOS_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: NXOS_DIB_WORKDIR is not set or is dangerous: $(NXOS_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(NXOS_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(NXOS_DIB_WORKDIR); \
	fi

srlinux: srlinux_dib_setup srlinux_dib_build srlinux_convert

srlinux_dib_setup:
	@if [ ! -d "$(SRLINUX_DIB_VENV)" ]; then \
		echo "Creating Python virtual environment at $(SRLINUX_DIB_VENV)..."; \
		python3 -m venv $(SRLINUX_DIB_VENV); \
		. $(SRLINUX_DIB_VENV)/bin/activate && \
		pip install --upgrade pip setuptools wheel && \
		pip install git+$(DIB_SRC_URL); \
	else \
		echo "Virtual environment already exists at $(SRLINUX_DIB_VENV)"; \
	fi

srlinux_dib_build: srlinux_dib_setup
	@echo "Building SR Linux image using diskimage-builder..."
	@mkdir -p $(SRLINUX_DIB_WORKDIR)/cache
	@. $(SRLINUX_DIB_VENV)/bin/activate && \
		cd $(CURDIR) && \
		ELEMENTS_PATH=$(CURDIR)/dib/elements \
		DIB_IMAGE_CACHE=$(SRLINUX_DIB_WORKDIR)/cache \
		DIB_DEBUG_TRACE=1 \
		DIB_SRLINUX_VERSION=$(SRLINUX_VERSION) \
		diskimage-builder dib/srlinux-image.yaml
	@echo "SR Linux image built successfully: $(SRLINUX_IMAGE_NAME)"

srlinux_convert:
ifeq ($(SRLINUX_IMAGE_FORMAT),raw)
	@echo "Converting SR Linux image to raw format (in-place)..."
	qemu-img convert -p -f qcow2 -O raw $(SRLINUX_IMAGE_NAME) $(SRLINUX_IMAGE_NAME).tmp
	mv $(SRLINUX_IMAGE_NAME).tmp $(SRLINUX_IMAGE_NAME)
	@echo "SR Linux image converted to raw format: $(SRLINUX_IMAGE_NAME)"
endif

srlinux_clean:
	rm -f $(SRLINUX_IMAGE_NAME)
	rm -f $(SRLINUX_IMAGE_NAME).tmp
	rm -rf $(SRLINUX_DIB_VENV)
	@if [ -z "$(SRLINUX_DIB_WORKDIR)" ] || [ "$(SRLINUX_DIB_WORKDIR)" = "/" ]; then \
		echo "ERROR: SRLINUX_DIB_WORKDIR is not set or is dangerous: $(SRLINUX_DIB_WORKDIR)"; \
		exit 1; \
	fi
	@if [ -d "$(SRLINUX_DIB_WORKDIR)" ]; then \
		sudo rm -rf $(SRLINUX_DIB_WORKDIR); \
	fi

vjunos_config_disk:
	@if [ -z "$(VJUNOS_VMM_DATA_CONF)" ]; then \
		echo "ERROR: VJUNOS_VMM_DATA_CONF is not set."; \
		echo "Please provide the path to the Junos configuration file, e.g.:"; \
		echo "  make vjunos_config_disk VJUNOS_VMM_DATA_CONF=../scenarios/networking-lab/devstack-vjunos-vlan/vjunos-startup.conf"; \
		exit 1; \
	fi
	@test -f $(VJUNOS_VMM_DATA_CONF) || (echo "ERROR: vJunos config not found: $(VJUNOS_VMM_DATA_CONF)" && exit 1)
	@echo "Building vJunos vmm-data config disk..."
	$(eval VJUNOS_STAGING := $(shell mktemp -d))
	mkdir -p $(VJUNOS_STAGING)/config
	cp $(VJUNOS_VMM_DATA_CONF) $(VJUNOS_STAGING)/config/juniper.conf
	tar -czf $(VJUNOS_STAGING)/vmm-config.tgz -C $(VJUNOS_STAGING) config/
	truncate -s 32M $(VJUNOS_STAGING)/vmm-data.raw
	mformat -i $(VJUNOS_STAGING)/vmm-data.raw -v vmm-data ::
	mcopy -i $(VJUNOS_STAGING)/vmm-data.raw $(VJUNOS_STAGING)/vmm-config.tgz ::
	qemu-img convert -f raw -O qcow2 $(VJUNOS_STAGING)/vmm-data.raw $(VJUNOS_VMM_DATA_IMAGE)
	rm -rf $(VJUNOS_STAGING)
	@echo "vJunos vmm-data config disk ready: $(VJUNOS_VMM_DATA_IMAGE)"

vjunos_config_disk_clean:
	rm -f $(VJUNOS_VMM_DATA_IMAGE)
