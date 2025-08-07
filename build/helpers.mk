CHMOD    := chmod
ECHO     := echo
ECHOE    := /bin/echo -e
PRINTF   := printf
SED      := sed
VIRSH    := virsh
VIRMGR   := virt-manager
VIRINST  := virt-install
QEMU_IMG := qemu-img

# Setup a few variables to handles verbosity.
# User may pass the V variable to enable verbose output on invocation command
# line
ifdef V
verbosity := V=$(V)
else
Q         := @
redirect  := >/dev/null 2>&1
ifeq (,$(filter --no-print-directory,$(MAKEFLAGS)))
MAKEFLAGS += --no-print-directory
endif
endif

empty :=
space := $(empty) $(empty)
comma := ,

define newline :=
$(empty)
$(empty)
endef

define upper
$(shell echo '$(strip $(1))' | tr '[:lower:]' '[:upper:]')
endef

define subst_sed_expr
--expression="s;@@$(strip $(1))@@;$(strip $(subst $(newline),\n,$(2)));"
endef

# Expand to a shell command outputting an action related logging message
# $(1): action
# $(2): subject
define log_act_cmd
$(PRINTF) "%-8.8s %s\n" "$(strip $(1))" "$(strip $(2))"
endef
