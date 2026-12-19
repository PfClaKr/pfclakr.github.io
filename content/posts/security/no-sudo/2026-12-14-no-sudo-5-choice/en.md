+++
title = "Removing sudo 5: one systemd template unit for everything"
description = "The series' conclusion: open only one polkit door, the manage-units action systemd already has, and keep every root task in a single script run by a template unit. The unit, the script, the polkit rule, calling it from the HMI, the traps in the rule, and a checklist for actually removing sudo from the image."
tags = ["security", "linux", "polkit", "systemd", "sudo"]
date = 2026-12-14T20:00:00
+++

The two ways in [part 4](/posts/security/no-sudo/no-sudo-4-two-ways/) were each good at something different. Way A,
rules on existing actions, adds no root code; way B, a root daemon, lets you define the unit of permission. What we
picked mixes the two.

- The decision door comes from A. polkit opens a single action that systemd already has:
  `org.freedesktop.systemd1.manage-units`.
- The root code sits in one place, as in B. Not a D-Bus daemon, though: one shell script that systemd runs per
  request.

Every maintenance task becomes starting a template unit called `robot-admin@<task>.service`. The polkit rule only
says "this group may start units with this name", and what actually happens is decided by the `case` statement in the
script the unit runs.

```mermaid
flowchart LR
  T["maint technician<br/>SSH"] -->|"systemctl start<br/>robot-admin@reboot"| SD["systemd"]
  H["HMI service"] -->|"D-Bus StartUnit"| SD
  SD -->|"manage-units?<br/>unit, verb"| PK["polkitd<br/>60-robot-admin.rules"]
  PK -->|"allowed"| SD
  SD -->|"runs as root"| S["/usr/libexec/robot-admin reboot"]
```

## Four files

All of them under `/usr`: part of the image recipe, changed only by updates, visible in the SBOM.

The group. Put the `maint` user in a `robot-admin` group.

```text
# /usr/lib/sysusers.d/robot-admin.conf
g robot-admin -
m maint robot-admin
```

The template unit. The instance name after `@` reaches the script as `%i`.

```ini
# /usr/lib/systemd/system/robot-admin@.service
[Unit]
Description=Robot admin operation: %i

[Service]
Type=oneshot
ExecStart=/usr/libexec/robot-admin %i
TimeoutStartSec=15min
PrivateTmp=yes
ProtectHome=yes
```

The script. The only way in for every maintenance task done as root. Unknown tasks are refused.

```sh
#!/bin/sh
# /usr/libexec/robot-admin
set -eu

case "${1:-}" in
  restart-hmi)
    systemctl restart hmi.service
    ;;
  reboot)
    systemctl --no-block reboot
    ;;
  collect-logs)
    out="/data/export/logs-$(date +%Y%m%d-%H%M%S).tar.zst"
    journalctl --since "2 days ago" -o export > /run/robot-admin-journal
    tar --zstd -cf "$out" /run/robot-admin-journal /var/lib/systemd/coredump
    rm -f /run/robot-admin-journal
    chgrp robot-admin "$out"
    chmod 0640 "$out"
    ;;
  install-update)
    rauc install /data/update/incoming.raucb
    ;;
  *)
    echo "robot-admin: unknown operation '${1:-}'" >&2
    exit 2
    ;;
esac
```

The update task only takes the bundle at a fixed path. The technician can put a file there, but RAUC checks the
signature ([RAUC post](/posts/architecture/os/ota-update/rauc/)), so not just any bundle gets installed. The reboot is
`--no-block`: it queues the request and lets the script end. Shutdown stops this unit as well, so there's no reason for
the script to wait for it.

The polkit rule.

```js
// /usr/share/polkit-1/rules.d/60-robot-admin.rules
polkit.addRule(function (action, subject) {
    if (action.id != "org.freedesktop.systemd1.manage-units") {
        return polkit.Result.NOT_HANDLED;
    }
    if (!subject.isInGroup("robot-admin") && subject.user != "hmi") {
        return polkit.Result.NOT_HANDLED;
    }
    var unit = action.lookup("unit");
    var verb = action.lookup("verb");
    if (verb == "start" && /^robot-admin@[a-z0-9-]+\.service$/.test(unit)) {
        polkit.log("robot-admin: " + subject.user + " started " + unit);
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

## Using it

A technician in over SSH does this:

```sh
systemctl start robot-admin@restart-hmi.service
systemctl start robot-admin@collect-logs.service
journalctl -u 'robot-admin@*' -n 20          # see the results (systemd-journal group)
```

`start` on a `Type=oneshot` unit waits until the script finishes, and if the script fails, `systemctl` reports the
failure. The script's output goes to the journal, not the caller's terminal, so results are read with `journalctl`.

The HMI doesn't even need to run `systemctl`. It's already on the system bus, so it asks systemd directly:

```sh
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
    org.freedesktop.systemd1.Manager StartUnit ss \
    robot-admin@reboot.service replace
```

Part 9's sandbox (`NoNewPrivileges=yes`, `ProtectSystem=strict`, an empty `CapabilityBoundingSet=`) stays exactly as it
was. The HMI gains no privileges; it only sends a message on the bus.

There's a reason the rule allows the HMI by user name instead of by group. The HMI runs with `DynamicUser=yes`, so
there's no fixed user to write into `/etc/group`, and as
[part 3](/posts/security/no-sudo/no-sudo-3-polkit/#rules-changing-the-defaults) showed, polkit looks at the groups in
the user database, not the process's supplementary groups. Adding `SupplementaryGroups=robot-admin` would be invisible
to polkit. `nss-systemd` resolves the dynamic user to the unit's name (`hmi`), so matching the name is the reliable
option.

## What systemd gives for free

With a unit instead of a daemon, systemd already does what the daemon in part 4 had to handle itself.

| A daemon would have to | With a template unit |
|---|---|
| Identify the caller, call polkit | systemd does it when it receives `StartUnit` |
| Avoid running the same task twice at once | `start` on a unit that's running joins the job in progress |
| Time out | `TimeoutStartSec=` |
| Log | Per unit, in the journal, with start, end and exit code |
| Sandbox | Unit options. For per-task differences, an instance drop-in like `robot-admin@collect-logs.service.d/` |
| Stay running as root | Not at all. It only runs when asked |

The new root code is one `case` statement. That's the only place to review, and the only place to add a task.

## The traps in the rule

The rule is short, but every character is there for a reason.

- `^` and `$` in the regex. Without them, names like `xrobot-admin@a.service` or `robot-admin@a.service.d` match
  too.
- Instance characters `[a-z0-9-]`. The script never has to care about unit name escaping (`\x2d` and the like).
  The same reason it uses `%i` and not `%I`: `%I` turns `-` back into `/`.
- Only `verb == "start"`. No `stop`, `kill`, `set-property` or other verbs.
- Transient units. A request to create a transient unit with `systemd-run` arrives as the same `manage-units`
  action. A user must not be able to name a transient unit `robot-admin@x.service` and run their own command as root.
  systemd 252 in Debian 12 attaches no `unit` detail to that request, so the regex tests `"undefined"` and doesn't
  match. From systemd 257 (Debian 13), transient units also carry `unit` and `verb = "start"` and could match the rule,
  but systemd stops them earlier: it won't create a transient unit under a name that already has a unit file, and for
  `robot-admin@x.service` that file is the template `robot-admin@.service`. The template is effectively part of the
  rule, so this path stays in the tests.
- The permission stops at starting. Even after the rule, an unknown task name is refused by the script with
  `exit 2`. The decision has two layers.

```sh
# as maint
systemctl start robot-admin@restart-hmi.service   # works
systemctl restart ssh.service                     # denied: no rule answers, no admin to authenticate as
systemctl start robot-admin@shell.service         # polkit allows, the script refuses, the unit fails
systemd-run --unit=robot-admin@x.service /bin/sh  # denied: the name has a template
```

## Where rule files live, and their order

polkitd reads two directories, `/etc/polkit-1/rules.d` and `/usr/share/polkit-1/rules.d`, and lines their files up by file name
regardless of directory. A file with the same name in both places is taken from `/etc`. For each request the rules run in that
order, and the first rule that returns a result decides, so the number at the front of the file name is its priority.

Putting the rule under `/usr/share` on this robot has to do with that order. `/usr` is part of the read-only slot, so it only
changes with an update and rolls back with it. `/etc`, on the other hand, is an overlay where a file once written survives updates,
and a rule with a smaller number dropped into `/etc/polkit-1/rules.d` would run before the vendor's. Only root can write there, so it
is not a direct risk, but checking in routine inspections that no file has appeared in `/etc/polkit-1/rules.d` that the image did not ship quickly reveals an exception
someone left by hand. It is the same reasoning as keeping settings in `/usr` rather than `/etc` in the
[ANSSI post](/posts/security/robotics/robot-sec-9-anssi-hardening/).

## What we gave up

- Arguments. An instance name is one short string, so tasks that take a value (setting the timezone, say) have to
  become predefined variants, or read a value from a fixed location that the script validates. If many tasks need
  that, part 4's daemon becomes the right answer.
- Who called. The script doesn't know who started it. The rule's `polkit.log()` records user and unit in
  polkitd's journal, and the result is in the unit's journal; the two are matched up by time.
- An ad hoc root shell. Technicians can no longer get one. When a situation in the field needs root, we read it as
  a task missing from the script, add a `case`, and ship it in the next update.

systemd 256's `run0` takes the same idea to arbitrary commands: no setuid, a transient unit requested from systemd,
polkit for the decision. But Debian 12 has systemd 252, and above all, what this robot needs isn't "any command as
root" but four specific tasks.

## Taking sudo out

Finally, what actually comes out in the image recipe:

```sh
apt-get purge -y sudo
dpkg -s pkexec >/dev/null 2>&1 && apt-get purge -y pkexec   # keep only polkitd
gpasswd -d maint sudo || true      # the sudo group is polkit's admin (part 3)
passwd -l root                     # close the su route as well
find / -xdev -perm -4000 -type f   # remaining setuid binaries
```

With the `sudo` group empty, the admins Debian's `50-default.rules` points to are nobody, and every `auth_admin` that
no rule allows becomes a denial. With the root account locked, `su` may still be there but can't be used. Keep the
output of the last `find` in the documentation: the list of setuid binaries left on the robot, with why each one is
needed, is good evidence for "limit attack surfaces" in
[part 3](/posts/security/robotics/robot-sec-3-cra-requirements/) of the robot series.

## Summary

- sudo is a setuid program that turns its caller into root. Even with good rules it carries the caller's environment
  and its own bugs, and it can't be used from sandboxed services at all.
- D-Bus passes on the caller's identity from the kernel, and polkit answers the questions services ask, through rules.
- Rules on existing actions need no code but are bound to the size of someone else's questions; a root daemon defines
  the questions but makes you own its code.
- In between: the polkit door is systemd's single `manage-units` action, and the root code is one script run by a
  template unit. sudo, pkexec and the `sudo` group are gone from the image.
