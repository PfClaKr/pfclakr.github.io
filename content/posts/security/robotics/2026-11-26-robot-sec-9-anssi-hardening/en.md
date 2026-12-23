+++
title = "Robot cybersecurity 9: hardening a Linux robot with ANSSI's recommendations"
description = "ANSSI's GNU/Linux configuration guide (BP-028 v2.0) read for an embedded robot rather than a server: what a read-only A/B root already gives, the firewall, systemd sandboxing and sysctl settings in place, why hardening belongs in /usr rather than an overlaid /etc, and the next steps: AppArmor and boot options."
tags = ["security", "robotics", "linux", "anssi"]
date = 2026-11-26T20:00:00
+++

The CRA asks for a limited attack surface and for exploitation mitigation ([part 3](/posts/security/robotics/robot-sec-3-cra-requirements/),
requirements (j) and (k)), and IEC 62443 asks for system integrity and restricted data flow
([part 8](/posts/security/robotics/robot-sec-8-iec-62443/)). Neither says how to do that on a Linux system.
For that, the reference in France is ANSSI's guide *Recommandations de configuration d'un système GNU/Linux*
(ANSSI-BP-028), whose version 2.0 dates from October 2022.

## The guide, and how to read it for a robot

The guide is a list of recommendations grouped by theme (hardware and boot, kernel, partitioning, accounts,
services, access control, logging), each tagged with one of four levels:

| Level | Meant for |
|---|---|
| Minimal | Every system |
| Intermediate | Every system, with some more effort |
| Enhanced | Systems with higher security needs or exposure |
| High | Systems with strong needs, accepting real operational cost |

It's written with servers and workstations in mind, so reading it for a robot means sorting each
recommendation into three piles: what the robot's design already gives for free, what applies as written, and
what doesn't apply (separate `/home` partitions for users who don't exist, say). Writing that sorting down,
with a reason for each "doesn't apply", is most of the documentation an auditor will want.

## What the design already gives

A few of the guide's recommendations are answered by the system's architecture rather than by configuration,
which is a good reason to build robots this way:

- A read-only root. The root filesystem is a slot of an A/B pair, mounted read-only, replaced as a whole by
  updates. Executables and libraries can't be modified in place, and a wrong change rolls back with the slot.
- Minimal installation. The image is built from a package list, not grown by hand on a running system, so
  removing a package is a change to the recipe that shows up in the SBOM
  ([part 5](/posts/security/robotics/robot-sec-5-sbom-cve/)).
- Separate data. Logs, maps and site configuration live on their own partition, which can be mounted
  `nodev,nosuid,noexec` because nothing on it should ever run.

## What's in place: firewall, sandboxing, sysctl

Three layers of configuration are already in the image.

A default-deny firewall. `nftables` drops incoming traffic except what's explicitly allowed. With the HMI
listening only locally and technicians coming in over the maintenance path, the input chain stays very short:

```text
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif lo accept
    iifname "maint0" tcp dport 22 accept    # technicians, maintenance interface only
    icmp type echo-request limit rate 5/second accept
  }
}
```

systemd sandboxing. Each service the manufacturer writes runs with the restrictions it can live with. A
drop-in like this one removes most of what an attacker who takes over the HMI process could use:

```ini
# /usr/lib/systemd/system/hmi.service.d/hardening.conf
[Service]
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
RestrictNamespaces=yes
SystemCallFilter=@system-service
CapabilityBoundingSet=
```

`systemd-analyze security hmi.service` scores the result and lists what's still open, which makes it easy to
tighten service by service and to show progress.

Kernel settings. The guide recommends a set of `sysctl` values that reduce what an unprivileged process can
learn or do: hiding kernel pointers and the kernel log, restricting `ptrace`, disabling unprivileged BPF,
protecting symlinks and hard links, and refusing ICMP redirects and source routing on the network side:

```ini
# /usr/lib/sysctl.d/90-hardening.conf
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.yama.ptrace_scope = 2
kernel.unprivileged_bpf_disabled = 1
kernel.sysrq = 0
fs.protected_symlinks = 1
fs.protected_hardlinks = 1
fs.suid_dumpable = 0
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.all.rp_filter = 1
```

### Checking that it applied

A configuration file in the image does not guarantee that it applied, so it is a good habit to check on a running robot. The
commands below can also go straight into a release test script.

| What to check | Command | Expected result |
|---|---|---|
| Firewall rules are loaded | `nft list ruleset` | `policy drop` on the input chain and a few allow rules |
| Open ports | `ss -tulpn` | Only the documented services |
| sysctl values | `sysctl kernel.kptr_restrict kernel.yama.ptrace_scope` | The same values as in the file |
| Kernel command line | `cat /proc/cmdline` | The intended options, and no debug options |
| Mount options | `findmnt -o TARGET,OPTIONS` | Root `ro`, the data partition `nodev,nosuid,noexec` |
| Service sandboxing | `systemd-analyze security` | Exposure score per service, no worse than the last release |
| AppArmor, if used | `aa-status` | Profiles loaded in enforce mode |

When a sysctl value differs from the file, a file read later has usually overridden it. `systemd-sysctl` prefers `/etc` over
`/usr/lib` for files with the same name, and across different names the later file in lexical order wins.
`systemd-analyze cat-config sysctl.d` shows the order in which they are actually read.

## Why `/usr`, not `/etc`

Both files above live under `/usr/lib`, and that's deliberate. On these robots `/etc` is an overlay: the
read-only `/etc` of the slot, with a persistent writable layer on top. As the
[OverlayFS post](/posts/architecture/os/ota-update/overlayfs/) showed, a file once written to the upper layer
hides every later version of that file shipped by an update.

For hardening that's a trap in both directions: a technician's edit to `/etc/sysctl.d/` would survive every
future update, and a stricter value shipped in an update would never take effect on a robot where someone had
touched the file. systemd and `sysctl` read `/usr/lib/...` as well as `/etc/...`, so settings the manufacturer
owns go in the read-only `/usr`, where only an update can change them, and `/etc` stays for what is genuinely
local to a site.

## Next steps

The guide's recommendations at the intermediate and enhanced levels point to what's still missing:

- Mandatory access control. Debian enables AppArmor by default; what's missing is a profile for each of
  the manufacturer's own services, so that a compromised process is confined to the files and capabilities it
  needs. The usual path is to run a new profile in complain mode on a test robot, refine it from the logs, then
  enforce it.
- Kernel boot options. The guide lists boot parameters that harden the kernel at little cost, such as
  enabling the IOMMU strictly, zeroing memory on allocation and free (`init_on_alloc=1 init_on_free=1`),
  disabling slab merging and the legacy `vsyscall` page. Each one needs a check on the real hardware, since
  some cost performance or break old drivers.
- Removable media. A USB port on a robot in a public warehouse is an interface; if nothing should ever be
  plugged into it outside maintenance, USB storage can be refused by default.

The guide's hardware and boot section starts with UEFI Secure Boot and protecting
the bootloader. Without it, everything above can be undone by whoever gets root once, or the disk in hand.
That's the subject of the last part of this series. Secure Boot and dm-verity are already in place, and the
[Secure Boot series](/posts/security/secure-boot/secure-boot-1-chain/) shows how they are built.

ANSSI's recommendations are also available as automated checks: the SCAP Security Guide project maps BP-028
v2.0 to OpenSCAP profiles. Those profiles mostly target enterprise distributions, so on a Debian robot they're
a checklist to adapt rather than a scan to run as is.

Next: [part 10](/posts/security/robotics/robot-sec-10-update-chain/), securing the update chain.
