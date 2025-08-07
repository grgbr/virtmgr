TOPDIR := $(CURDIR)
OUTDIR := $(TOPDIR)/out
VMDIR  := $(CURDIR)/vms

export LIBVIRT_DEFAULT_URI := qemu:///session

bstrap_pkgs += virtinst virt-manager qemu-system libvirt-daemon-system

include $(TOPDIR)/build/helpers.mk

vms     := $(patsubst $(VMDIR)/%/vm.mk,%,$(wildcard $(VMDIR)/*/vm.mk))
actions := create destroy start stop suspend resume save restore reset window \
           insert eject
targets := $(foreach a,$(actions),$(foreach v,$(vms),$(a)-$(v)))

define help_msg :=
Usage: make [TARGET]... [VARIABLE]...
Generate unattended installer images.

Targets
=======

list         -- show available VMs

create-<VM>  -- create VM
destroy-<VM> -- destroy VM
start-<VM>   -- start VM
stop-<VM>    -- stop VM
suspend-<VM> -- suspend VM operations
resume-<VM>  -- resume VM operations
save-<VM>    -- save state and stop VM operation
restore-<VM> -- restore from saved state and start VM operation
window-<VM>  -- open VM graphical console window
insert-<VM>  -- insert CDROM into VM
eject-<VM>   -- eject CDROM from VM

clobber      -- cleanup all generated / downloaded artefacts

bstrap       -- install packages required to build installers
                (sudo called)

help         -- this help message

Where
=====

VM           -- name of VM ; use "$(MAKE) list" to display supported VMs

Variables
=========

V        -- verbosity setting 0 => quiet build (default), 1 => verbose build
OUTDIR   -- path to directory under which all artefacts are produced
            [$(OUTDIR)]
VMDIR    -- path to directory holding VM definitions
            [$(VMDIR)]
endef

# $(1): vm name
# $(2): target
define _make_cmd
$(MAKE) --directory='$(VMDIR)/$(strip $(1))' \
        --makefile=vm.mk \
        $(strip $(2)) \
        TOPDIR='$(TOPDIR)' \
        BUILDDIR='$(OUTDIR)/$(strip $(1))' \
        OUTDIR='$(OUTDIR)' \
        VMDIR='$(VMDIR)' \
        VMNAME='$(strip $(1))' \
        V='$(V)'
endef

# $(1): target prefix
define make_target_cmd
$(call _make_cmd,$(word 2,$(subst -, ,$(@))),$(word 1,$(subst -, ,$(@))))
endef

.DEFAULT_GOAL := help
.PHONY: help
help:
	@$(ECHOE) '$(subst $(newline),\n,$(help_msg))'

.PHONY: bstrap
bstrap:
	$(Q)sudo apt install $(bstrap_pkgs)

.PHONY: list
list:
	@$(foreach s,$(vms),$(ECHO) "$(s)";)

.PHONY: $(targets)
$(targets):
	$(Q)$(call make_target_cmd,$(@))

.PHONY: clobber
clobber:
	FINISH ME!! destroy all VMs before removing backing files
	$(Q)$(call log_act_cmd,CLOBBER,$(OUTDIR))
	$(Q)$(RM) -r $(OUTDIR)
