include $(TOPDIR)/build/rules.mk

VM_OS         := debian12
VM_MEM_SIZE   := 1024
VM_CPU_NR     := 2
VM_CDROM_PATH := /home/grb/devel/tools/debinst/out/minserver-debian-bookworm-12.11.0.iso
# Size of disk0 / sda in gBytes
VM_SDA_GB     := 64

$(BUILDDIR)/domain.xml: | $(BUILDDIR)/sda.qcow2
	$(Q)$(call gen_xmldef_cmd, \
	           $(@), \
	           $(VM_CPU_NR), \
	           $(VM_MEM_SIZE), \
	           $(VM_OS), \
	           $(call decl_sata_disk,sda,$(BUILDDIR)/sda.qcow2,$(VM_SDA_GB),2) \
	           $(call decl_sata_cdrom,sdb,$(VM_CDROM_PATH),1))

$(BUILDDIR)/sda.qcow2: | $(BUILDDIR)/
	$(Q)$(call create_disk_file_cmd,$(@),$(VM_SDA_GB))

.PHONY: insert
insert:
	$(Q)$(call insert_cdrom,sdb,$(VM_CDROM_PATH))

.PHONY: eject
eject:
	$(Q)$(call eject_cdrom,sdb)
