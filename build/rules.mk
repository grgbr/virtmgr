include $(TOPDIR)/build/helpers.mk

# Return the ordinal number for the disk given in argument.
# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): device naming scheme
define _vm_disk_no
letter=$$(echo "$(strip $(2))" | \
          sed --silent --expression='s;^$(strip $(1));;p'); \
len=$$(echo -n "$$letter" | wc --bytes); \
if [ $$len -ne 1 ]; then \
	exit 1; \
fi; \
chrno=$$(printf '%d' \'$$letter); \
chrno=$$((chrno - 0x61)); \
if [ $$chrno -lt 0 ] || [ $$chrno -gt 25 ]; then \
	exit 1; \
fi; \
echo $$chrno
endef

define _decl_sata_disk
$(strip $(2)), \
format=qcow2, \
size=$(strip $(3)), \
device=disk, \
target.dev=$(strip $(1)), \
target.bus=sata, \
address.type=drive, \
address.controller=$(shell $(call _vm_disk_no,sd,$(strip $(1)))), \
address.bus=0, \
address.unit=0 \
$(if $(strip $(4)),$(comma)boot.order=$(strip $(4)))
endef

# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): path to (virtual) disk backing file on the host
# $(3): size of (virtual) disk in gBytes
# $(4): optional boot order starting from 1
define decl_sata_disk
--disk $(subst $(space),,$(call _decl_sata_disk,$(1),$(2),$(3),$(4)))
endef

define _decl_sata_cdrom
$(strip $(2)), \
device=cdrom, \
target.dev=$(strip $(1)), \
target.bus=sata, \
address.type=drive, \
address.controller=$(shell $(call _vm_disk_no,sd,$(strip $(1)))), \
address.bus=0, \
address.unit=0 \
$(if $(strip $(3)),$(comma)boot.order=$(strip $(3)))
endef

# $(1): basename of cdrom device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): path to cdrom backing ISO file on the host
# $(3): optional boot order starting from 1
define decl_sata_cdrom
--disk $(subst $(space),,$(call _decl_sata_cdrom,$(1),$(2),$(3)))
endef

define _decl_ide_cdrom
$(strip $(2)), \
device=cdrom, \
target.dev=$(strip $(1)), \
target.bus=ide, \
address.type=drive, \
address.controller=0, \
address.bus=0, \
address.unit=$(shell $(call _vm_disk_no,hd,$(strip $(1)))) \
$(if $(strip $(3)),$(comma)boot.order=$(strip $(3)))
endef

# $(1): basename of IDE cdrom device node as seen from within the VM, i.e.,
#       without the leading `/dev/'
# $(2): path to cdrom ISO file on the host
# $(3): optional boot order starting from 1
define decl_ide_cdrom
--disk $(subst $(space),,$(call _decl_ide_cdrom,$(1),$(2),$(3)))
endef

# Expand to a shell command that creates a QEMU qcow2 file backed disk.
# $(1): pathname to disk file
# $(2): size of disk in gBytes
define create_disk_file_cmd
$(call log_act_cmd,QIMG,$(1)); \
$(QEMU_IMG) create $(if $(Q),-q) -f qcow2 $(1) $(strip $(2))G
endef

# $(1): pathname to XML definition to generate
# $(2): number of CPUs
# $(3): memory capacity in mBytes
# $(4): optional OS info as shown by `osinfo-query -f "short-id" os'
# $(5): disk creation subcommands
define gen_xmldef_cmd
$(VIRINST) --name "$(VMNAME)" \
           --virt-type kvm \
           $(if $(strip $(4)),--osinfo "$(strip $(4))", \
                              --osinfo detect=on$(comma)require=off) \
           --vcpus "$(strip $(2))" \
           --memory "$(strip $(3))" \
           --tpm none \
           --boot uefi \
           --boot loader=/usr/share/OVMF/OVMF_CODE.fd,loader.readonly=yes,loader.type=pflash,nvram.template=/usr/share/OVMF/OVMF_VARS.fd,loader_secure=no \
           $(5) \
           --print-xml > $(1)
endef

# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): path to cdrom ISO file on the host
define insert_cdrom
$(VIRSH) change-media $(VMNAME) $(1) --insert --source $(2)
endef

# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
define eject_cdrom
$(VIRSH) change-media $(VMNAME) $(1) --eject
endef

.PHONY: create
create: $(BUILDDIR)/domain.xml
	$(Q)$(VIRSH) define --validate $(<)

.PHONY: destroy
destroy:
	$(Q)$(VIRSH) destroy $(VMNAME) >/dev/null 2>&1 || true
	$(Q)$(VIRSH) undefine --nvram $(VMNAME) || true
	$(RM) -r $(BUILDDIR)

.PHONY: start
start:
	$(Q)$(VIRSH) start $(VMNAME)

.PHONY: stop
stop:
	$(Q)$(VIRSH) destroy $(VMNAME)

.PHONY: suspend
suspend:
	$(Q)$(VIRSH) suspend $(VMNAME)

.PHONY: resume
resume:
	$(Q)$(VIRSH) resume $(VMNAME)

save_file_path := $(BUILDDIR)/save.dat

.PHONY: save
save:
	$(Q)$(VIRSH) save $(VMNAME) $(save_file_path)

.PHONY: save
restore:
	$(Q)$(VIRSH) restore $(save_file_path)

.PHONY: reset
reset:
	$(Q)$(VIRSH) reset $(VMNAME)

.PHONY: window
window:
	$(Q)$(VIRMGR) --connect $(LIBVIRT_DEFAULT_URI) --show-domain-console $(VMNAME)

$(BUILDDIR)/:
	@mkdir -p $(@)
