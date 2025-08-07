#!/usr/bin/python3
# -*- coding: utf-8 -*-

import sys
import os
from os import path
import logging

class SadmLogger:
    _levels = ('critical', 'error', 'warning', 'info', 'debug')

    def __init__(self,
                 level = logging.ERROR,
                 format_string = '%(name)s: %(message)s'):
        arg0 = path.basename(sys.argv[0])
        hdlr = logging.StreamHandler()
        fmt = logging.Formatter(format_string)
        hdlr.setFormatter(fmt)
        log = logging.getLogger(arg0)
        log.setLevel(level)
        log.addHandler(hdlr)
        self._log = log

    def __getattr__(self, attribute):
        return getattr(self._log, attribute)

    @property
    def level(self):
        return self._log.level

    @property
    def levels(self):
        return self._levels

    def setLevel(self, level):
        if level == 'notset':
            return
        if level not in self._levels:
            raise ValueError(
                "'{}': invalid logging level specified.".format(level))
        self._log.setLevel(logging.getLevelName(level.upper()))


log = SadmLogger()
try:
    import shutil
    import platformdirs
    from argparse import ArgumentParser
    from enum import Enum
    import libvirt
    from rich.table import Table
    from rich.console import Console
    from rich.box import Box
    import subprocess
except Exception as e:
    log.critical("Python module import failed: {}.".format(e))
    sys.exit(1)


class VirtLogLevel(Enum):
    ERROR   = 4
    WARNING = 3
    INFO    = 2
    DEBUG   = 1
    DISABLE = 0


# See libvirt virErrorNumber definition:
# https://libvirt.org/html/libvirt-virterror.html#virErrorNumber
class VirtErrNum(Enum):
    NO_DOMAIN = libvirt.VIR_ERR_NO_DOMAIN

    def __str__(self):
        return str(self.name).lower()


# See libvirt virDomainState definition:
# https://libvirt.org/html/libvirt-libvirt-domain.html#virDomainState
class VirtState(Enum):
    RUNNING  = libvirt.VIR_DOMAIN_RUNNING
    BLOCKED  = libvirt.VIR_DOMAIN_BLOCKED
    PAUSED   = libvirt.VIR_DOMAIN_PAUSED
    SHUTDOWN = libvirt.VIR_DOMAIN_SHUTDOWN
    SHUTOFF  = libvirt.VIR_DOMAIN_SHUTOFF
    CRASHED  = libvirt.VIR_DOMAIN_CRASHED
    NOSTATE  = libvirt.VIR_DOMAIN_NOSTATE

    def __str__(self):
        return str(self.name).lower()


class VirtVmState(Enum):
    UNKNOWN = 0
    STARTED = 1
    PAUSED  = 2
    STOPPED = 3
    CRASHED = 4

    def __str__(self):
        return str(self.name).lower()


class VirtGuestState(Enum):
    OFF     = 0
    ON      = 1
    UNKNOWN = 2

    def __str__(self):
        return str(self.name).lower()

#guestInfo()
#isPersistent()
#isUpdated()
#undefine()
class VirtDom:
    def __init__(self, domain, statedir_path, connection):
        self._dom = domain
        self._conn = connection
        self._save_path = path.join(statedir_path, domain.name(), 'save.img')

    @property
    def name(self):
        return self._dom.name()

    @property
    def uuid(self):
        return self._dom.UUIDString()

    @property
    def _state(self):
        return VirtState(self._dom.state()[0])

    @property
    def vm_state(self):
        if self._state in (VirtState.RUNNING, VirtState.BLOCKED):
            return VirtVmState.STARTED
        elif self._state in (VirtState.SHUTDOWN, VirtState.PAUSED):
            return VirtVmState.PAUSED
        elif self._state in (VirtState.SHUTDOWN, VirtState.SHUTOFF):
            return  VirtVmState.STOPPED
        elif self._state == VirtState.CRASHED:
            return VirtVmState.CRASHED
        elif self._state == VirtState.NOSTATE:
            return VirtVmState.UNKNOWN
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    @property
    def guest_state(self):
        if self._state in (VirtState.RUNNING,
                           VirtState.BLOCKED,
                           VirtState.PAUSED):
            return VirtGuestState.ON
        elif self._state in (VirtState.SHUTDOWN, VirtState.SHUTOFF):
            if path.exists(self._save_path):
                return VirtGuestState.ON
            else:
                return VirtGuestState.OFF
        elif self._state in (VirtState.CRASHED, VirtState.NOSTATE):
                return VirtGuestState.UNKNOWN
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    def start_vm(self):
        if self._state in (VirtState.SHUTDOWN,
                           VirtState.SHUTOFF,
                           VirtState.CRASHED):
            if path.exists(self._save_path):
                if self._conn.restore(self._save_path) == 0:
                    try:
                        dom = self._conn.lookupByName(self._dom.name())
                    except libvirt.libvirtError as exc:
                        if exc.get_error_code() == VirtErrNum.NO_DOMAIN.value:
                            return -1
                        raise exc
                    del self._dom
                    self._dom = dom
                    os.remove(self._save_path)
                    return 0
                else:
                    return -1
            else:
                return self._dom.createWithFlags(libvirt.VIR_DOMAIN_START_PAUSED)
        elif self._state in (VirtState.RUNNING,
                             VirtState.BLOCKED,
                             VirtState.PAUSED):
            log.info("'{}': VM already started.".format(self.name))
            return 0
        elif self._state == VirtState.NOSTATE:
            log.warning("'{}': cannot start VM from '{}' state.".format(self.name,
                                                                        self._state))
            return -1
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    def stop_vm(self):
        if self._state in (VirtState.RUNNING,
                           VirtState.BLOCKED,
                           VirtState.PAUSED):
            os.makedirs(path.dirname(self._save_path), exist_ok = True)
            return self._dom.save(self._save_path)
        elif self._state in (VirtState.SHUTDOWN, VirtState.SHUTOFF):
            log.info("'{}': VM already stopped.".format(self.name))
            return 0
        elif self._state == VirtState.CRASHED:
            return self._dom.destroy()
        elif self._state == VirtState.NOSTATE:
            log.warning("'{}': cannot stop VM from '{}' state.".format(self.name,
                                                                       self._state))
            return -1
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    def pause_vm(self):
        if self._state in (VirtState.RUNNING, VirtState.BLOCKED):
            return self._dom.suspend()
        elif self._state == VirtState.PAUSED:
            log.info("'{}': VM already paused.".format(self.name))
            return 0
        elif self._state in (VirtState.SHUTDOWN,
                             VirtState.SHUTOFF,
                             VirtState.CRASHED,
                             VirtState.NOSTATE):
            log.warning("'{}': cannot pause VM in '{}' state.".format(self.name,
                                                                      self._state))
            return -1
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    def resume_vm(self):
        if self._state == VirtState.PAUSED:
            return self._dom.resume()
        elif self._state in (VirtState.RUNNING, VirtState.BLOCKED):
            log.info("'{}': VM already running.".format(self.name))
            return 0
        elif self._state in (VirtState.SHUTDOWN,
                             VirtState.SHUTOFF,
                             VirtState.CRASHED,
                             VirtState.NOSTATE):
            log.warning("'{}': cannot resume VM from '{}' state.".format(self.name,
                                                                         self._state))
            return -1
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))

    def pwron_guest(self):
        if self.guest_state == VirtGuestState.ON:
            log.info("'{}': guest already powered on.".format(self.name))
            return 0
        elif self.guest_state == VirtGuestState.OFF:
            return self._dom.createWithFlags()
        else:
            log.warning("'{}': cannot power on guest from '{}' state.".format(self.name,
                                                                              self.guest_state))
            return -1

    def pwroff_guest(self):
        if self.guest_state == VirtGuestState.OFF:
            log.info("'{}': guest already powered off.".format(self.name))
            return 0
        elif self.guest_state == VirtGuestState.ON:
            if self._state in (VirtState.RUNNING,
                               VirtState.BLOCKED,
                               VirtState.PAUSED):
                if self._dom.destroy() != 0:
                    return -1
            if path.exists(self._save_path):
                os.remove(self._save_path)
            return 0
        else:
            log.warning("'{}': cannot power on guest from '{}' state.".format(self.name,
                                                                              self.guest_state))
            return -1

    def reset_guest(self):
        if self._state in (VirtState.RUNNING, VirtState.BLOCKED):
            if self._dom.reset() != 0:
                return -1
            if path.exists(self._save_path):
                os.remove(self._save_path)
        elif self._state in (VirtState.PAUSED,
                             VirtState.SHUTDOWN,
                             VirtState.SHUTOFF,
                             VirtState.CRASHED,
                             VirtState.NOSTATE):
            log.warning("'{}': cannot reset guest from '{}' state.".format(self.name,
                                                                           self._state))
            return -1
        else:
            raise AssertionError("unexpected state '{}'".format(self._state))


class VirtMgr:
    _uri = 'qemu:///session'

    def __init__(self, statedir_path):
        self._conn = libvirt.open(self._uri)
        if not self._conn:
            raise Exception("'{}': failed to connect.".format(self._uri))
        self._statedir_path = statedir_path

    def __del__(self):
        self._conn.close()

    @property
    def uri(self):
        return self._uri

    @property
    def domains(self):
        for dom in self._conn.listAllDomains():
            yield VirtDom(dom, self._statedir_path, self._conn)

    def find_domain(self, name):
        try:
            dom = self._conn.lookupByName(name)
            return VirtDom(dom, self._statedir_path, self._conn)
        except libvirt.libvirtError as exc:
            if exc.get_error_code() == VirtErrNum.NO_DOMAIN.value:
                return None
            raise exc

    def create(self, xml_path):
        with open(xml_path, 'r') as f:
            xml = f.read()
        dom = self._conn.defineXMLFlags(xml, libvirt.VIR_DOMAIN_DEFINE_VALIDATE)
        if dom is None:
            return -1
        return 0
    
    def destroy(self, name):
        try:
            dom = self._conn.lookupByName(name)
        except libvirt.libvirtError as exc:
            if exc.get_error_code() == VirtErrNum.NO_DOMAIN.value:
                log.error("'{}': domain not found".format(name))
                return -1
            raise exc
        if dom.undefineFlags(libvirt.VIR_DOMAIN_UNDEFINE_MANAGED_SAVE |
                             libvirt.VIR_DOMAIN_UNDEFINE_SNAPSHOTS_METADATA |
                             libvirt.VIR_DOMAIN_UNDEFINE_NVRAM |
                             libvirt.VIR_DOMAIN_UNDEFINE_CHECKPOINTS_METADATA) != 0:
            return -1
        dpath = path.join(self._statedir_path, name)
        if path.isdir(dpath):
            shutil.rmtree(dpath)
        return 0


class VirtDomOverView:
    BOX: Box = Box(
        "    \n"
        "    \n"
        " ━━ \n"
        "    \n"
        " ── \n"
        " ── \n"
        "    \n"
        "    \n"
    )

    def __init__(self, manager):
        self._mgr = manager
        self._tbl = None

    def render(self, domains = []):
        if self._tbl:
            del self._tbl
        self._tbl = Table(box = self.BOX,
                          show_edge = False,
                          pad_edge = False,
                          collapse_padding = True)
        self._tbl.add_column('Name')
        self._tbl.add_column('VM state', justify = 'center')
        self._tbl.add_column('Guest state', justify = 'center')
        if len(domains) > 0:
            for name in domains:
                dom = self._mgr.find_domain(name)
                if dom is not None:
                    self._tbl.add_row(dom.name,
                                      str(dom.vm_state),
                                      str(dom.guest_state))
                else:
                    self._tbl.add_row(name, '??', '??')
        else:
            for dom in self._mgr.domains:
                self._tbl.add_row(dom.name,
                                  str(dom.vm_state),
                                  str(dom.guest_state))

    def show(self, console):
        if self._tbl is None:
            self.render()
        console.print(self._tbl)


def virt_init(logger):
    def handle_libvirt_error(logger, err):
        global errno

        code = err[0]
        src = err[1]
        msg = err[2]
        if err[3] == VirtLogLevel.ERROR:
            mlvl = logging.ERROR
        elif err[3] == VirtLogLevel.WARNING:
            mlvl = logging.WARNING
        elif err[3] == VirtLogLevel.INFO:
            mlvl = logging.INFO
        elif err[3] == VirtLogLevel.DEBUG:
            mlvl = logging.DEBUG
        else:
            mlvl = logging.NOTSET
        logger.log(mlvl, "libvirt<{}>:{} ({}).", src, msg, code)
        errno = err

    # Setup libvirt logging.
    # See https://libvirt.org/errors.html
    libvirt.registerErrorHandler(handle_libvirt_error, logger)


def virt_list_domains(domains, statedir_path):
    mgr = VirtMgr(statedir_path)
    view = VirtDomOverView(mgr)
    cons = Console()

    view.render(domains)
    view.show(cons)


def virt_start_dom_vm_op(domain):
    if domain.start_vm() != 0:
        log.error("'{}': failed to start domain VM".format(domain.name))
        return -1
    else:
        return 0


def virt_stop_dom_vm_op(domain):
    if domain.stop_vm() != 0:
        log.error("'{}': failed to stop domain VM".format(domain.name))
        return -1
    else:
        return 0


def virt_pause_dom_vm_op(domain):
    if domain.pause_vm() != 0:
        log.error("'{}': failed to pause domain VM".format(domain.name))
        return -1
    else:
        return 0


def virt_resume_dom_vm_op(domain):
    if domain.resume_vm() != 0:
        log.error("'{}': failed to resume domain VM".format(domain.name))
        return -1
    else:
        return 0


def virt_pwron_dom_guest_op(domain):
    if domain.pwron_guest() != 0:
        log.error("'{}': failed to power on domain guest".format(domain.name))
        return -1
    else:
        return 0


def virt_pwroff_dom_guest_op(domain):
    if domain.pwroff_guest() != 0:
        log.error("'{}': failed to power off domain guest".format(domain.name))
        return -1
    else:
        return 0


def virt_reset_dom_guest_op(domain):
    if domain.reset_guest() != 0:
        log.error("'{}': failed to reset domain guest".format(domain.name))
        return -1
    else:
        return 0


def virt_run_dom_vms_op(op, statedir_path, domains = []):
    mgr = VirtMgr(statedir_path)
    ret = 0
    if len(domains) > 0:
        for name in domains:
            dom = mgr.find_domain(name)
            if dom is not None:
                ret += op(dom)
            else:
                log.warning("'{}': domain not found".format(name))
    else:
        for dom in mgr.domains:
            ret += op(dom)
    return ret


def virt_show_graph_console(domain, statedir_path):
    mgr = VirtMgr(statedir_path)
    if mgr.find_domain(domain) is None:
        raise Exception("'{}': cannot run graphical console: "
                        "domain not found.".format(domain))

    # virt-manager forks itself in the background by default.
    #cmd = ['virt-manager',
    #       "--connect={}".format(mgr.uri),
    #       "--show-domain-console={}".format(domain)]
    #subprocess.run(cmd)

    # Spawn virt-viewer in the background.
    cmd = ['virt-viewer',
           '--connect={}'.format(mgr.uri),
           '--wait',
           '--reconnect',
           '--attach',
           domain]
    subprocess.Popen(cmd)


def virt_create_dom(xmldef_path, statedir_path):
    mgr = VirtMgr(statedir_path)
    if mgr.create(xmldef_path) != 0:
        raise Exception("'{}': failed to create domain".format(xmldef_path))


def virt_destroy_dom(domain, statedir_path):
    mgr = VirtMgr(statedir_path)
    if mgr.destroy(domain) != 0:
        raise Exception("'{}': failed to destroy domain".format(domain))


def main():
    dom_name_parser = ArgumentParser(add_help = False)
    dom_name_parser.add_argument('domain',
                                 type = str,
                                 default = None,
                                 metavar = 'DOMAIN',
                                 help = 'Name of virtual machine domain')
 
    dom_list_parser = ArgumentParser(add_help = False)
    dom_list_parser.add_argument('domains',
                                 type = str,
                                 nargs = '*',
                                 default = [],
                                 metavar = 'DOMAINS',
                                 help = 'List of virtual machine domain names')

    main_parser = ArgumentParser(
        description = 'Simple virtual machine management tool')
    main_parser.add_argument('-l',
                             '--log',
                             type = str,
                             choices = log.levels,
                             default = 'notset',
                             metavar = 'LEVEL',
                             help = 'Logging level')
    main_parser.add_argument(
            '-s',
            '--statedir',
            type = str,
            default = platformdirs.user_state_path('virtmgr'),
            metavar = 'STATEDIR',
            help = 'Pathname to top-level domain state directory')
     

    cmd_parser = main_parser.add_subparsers(dest = 'cmd',
                                            required = True,
                                            metavar = 'COMMAND')
    cmd_parser.add_parser('list',
                          parents = [dom_list_parser],
                          help = 'List domain informations')
    cmd_parser.add_parser('info',
                          parents = [dom_name_parser],
                          help = 'Display informations about a single domain')
    tmp = cmd_parser.add_parser('create',
                                help = 'Create domain from XML definition file')
    tmp.add_argument('xmldef_path',
                     type = str,
                     default = None,
                     metavar = 'XMLDEF_PATH',
                     help = 'Pathname to domain XML definition file')
    cmd_parser.add_parser('destroy',
                          parents = [dom_name_parser],
                          help = 'Destroy domain')
    cmd_parser.add_parser('start-vm',
                          parents = [dom_list_parser],
                          help = 'Start domain VM(s)')
    cmd_parser.add_parser('stop-vm',
                          parents = [dom_list_parser],
                          help = 'Stop domain VM(s)')
    cmd_parser.add_parser('pause-vm',
                          parents = [dom_list_parser],
                          help = 'Suspend domain VM(s)')
    cmd_parser.add_parser('resume-vm',
                          parents = [dom_list_parser],
                          help = 'Resume paused domain VM(s)')
    cmd_parser.add_parser('pwron-guest',
                          parents = [dom_list_parser],
                          help = 'Power on domain guest(s)')
    cmd_parser.add_parser('pwroff-guest',
                          parents = [dom_list_parser],
                          help = 'Power off domain guest(s)')
    cmd_parser.add_parser('reset-guest',
                          parents = [dom_list_parser],
                          help = 'Reset domain guest(s)')
    cmd_parser.add_parser('console',
                          parents = [dom_name_parser],
                          help = 'Show domain graphical console')

    try:
        args = main_parser.parse_args()
        assert args.cmd is not None

        log.setLevel(args.log)
        virt_init(log)

        if args.cmd == 'list':
            virt_list_domains(args.domains, args.statedir)
        elif args.cmd == 'create-vm':
            virt_create_dom(args.xmldef_path, args.statedir)
        elif args.cmd == 'destroy-vm':
            virt_destroy_dom(args.domain, args.statedir)
        elif args.cmd == 'create-img':
            virt_create_img(args.img_name,
                            args.img_size,
                            args.domain,
                            args.statedir)
        elif args.cmd == 'destroy-img':
            virt_destroy_img(args.img_name, args.domain, args.statedir)
        elif args.cmd == 'start-vm':
            virt_run_dom_vms_op(virt_start_dom_vm_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'stop-vm':
            virt_run_dom_vms_op(virt_stop_dom_vm_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'pause-vm':
            virt_run_dom_vms_op(virt_pause_dom_vm_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'resume-vm':
            virt_run_dom_vms_op(virt_resume_dom_vm_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'pwron-guest':
            virt_run_dom_vms_op(virt_pwron_dom_guest_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'pwroff-guest':
            virt_run_dom_vms_op(virt_pwroff_dom_guest_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'reset-guest':
            virt_run_dom_vms_op(virt_reset_dom_guest_op,
                                args.statedir,
                                args.domains)
        elif args.cmd == 'console':
            virt_show_graph_console(args.domain, args.statedir)
    except Exception as exc:
        raise exc
        log.critical(exc)
        sys.exit(1)


if __name__ == "__main__":
    main()

# ex: set filetype=python :
