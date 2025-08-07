include $(TOPDIR)/build/helpers.mk

# Return the ordinal number for the disk given in argument.
# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): device basenaming scheme
#
# Example of basenaming scheme:
#     `sd' for /dev/sd<n> SATA block devices
#     `hd' for /dev/hd<n> IDE block devices
define _virt_disk_no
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

define _virt_decl_sata_disk
$(strip $(2)), \
format=qcow2, \
size=$(strip $(3)), \
device=disk, \
target.dev=$(strip $(1)), \
target.bus=sata, \
address.type=drive, \
address.controller=0, \
address.bus=0, \
address.unit=$(shell $(call _virt_disk_no,sd,$(strip $(1)))) \
$(if $(strip $(4)),$(comma)boot.order=$(strip $(4)))
endef

# Declare a file backed virtual SATA disk for use with libvirt.
# $(1): basename of disk device node as seen from within the VM, i.e., without
#       the leading `/dev/'
# $(2): path to (virtual) disk backing file on the host
# $(3): size of (virtual) disk in gBytes
# $(4): optional boot order starting from 1
#
# This macro expands to a virt-install(1) command line option suitable for
# declaring a file backed virtual SATA disk to be assigned to an arbitrary
# virtual machine / domain.
define virt_decl_sata_disk
--disk $(subst $(space),,$(call _virt_decl_sata_disk,$(1),$(2),$(3),$(4)))
endef


