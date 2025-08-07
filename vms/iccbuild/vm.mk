include $(TOPDIR)/build/rules.mk

VM_OS         := debian12
VM_MEM_SIZE   := 1024
VM_CPU_NR     := 2
VM_CDROM_PATH := /home/grb/devel/tools/debinst/out/iccbuild-debian-bookworm-12.11.0.iso
# Size of disk0 / sda in gBytes
VM_SDA_GB     := 32
# Size of disk1 / sdb in gBytes
VM_SDB_GB     := 32
# Size of disk2 / sdc in gBytes
VM_SDC_GB     := 32

$(BUILDDIR)/domain.xml: | $(BUILDDIR)/sda.qcow2 \
                          $(BUILDDIR)/sdb.qcow2 \
                          $(BUILDDIR)/sdc.qcow2
	$(Q)$(call gen_xmldef_cmd, \
	           $(@), \
	           $(VM_CPU_NR), \
	           $(VM_MEM_SIZE), \
	           $(VM_OS), \
	           $(call decl_sata_disk,sda,$(BUILDDIR)/sda.qcow2,$(VM_SDA_GB),2) \
	           $(call decl_sata_disk,sdb,$(BUILDDIR)/sdb.qcow2,$(VM_SDB_GB)) \
	           $(call decl_sata_disk,sdc,$(BUILDDIR)/sdc.qcow2,$(VM_SDC_GB)) \
	           $(call decl_sata_cdrom,sdd,$(VM_CDROM_PATH),1))

$(BUILDDIR)/sda.qcow2: | $(BUILDDIR)/
	$(Q)$(call create_disk_file_cmd,$(@),$(VM_SDA_GB))

$(BUILDDIR)/sdb.qcow2: | $(BUILDDIR)/
	$(Q)$(call create_disk_file_cmd,$(@),$(VM_SDB_GB))

$(BUILDDIR)/sdc.qcow2: | $(BUILDDIR)/
	$(Q)$(call create_disk_file_cmd,$(@),$(VM_SDC_GB))

.PHONY: insert
insert:
	$(Q)$(call insert_cdrom,sdd,$(VM_CDROM_PATH))

.PHONY: eject
eject:
	$(Q)$(call eject_cdrom,sdd)
