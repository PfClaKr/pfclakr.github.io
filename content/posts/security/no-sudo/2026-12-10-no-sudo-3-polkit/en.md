+++
title = "Removing sudo 3: polkit, \"may this caller do this?\""
description = "polkit, where D-Bus services hand off their authorization decisions: the roles of service, caller, polkitd and authentication agent, actions and their defaults, JavaScript rules, what changed in Debian 12 (.pkla, a separate pkexec, the sudo group as polkit admin), and polkit's own security record."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-10T20:00:00
+++

[Part 2](/posts/security/no-sudo/no-sudo-2-dbus/) ended with D-Bus delivering the caller's identity reliably, but
unable to decide based on arguments or to say "allowed if you enter a password". polkit is where those decisions are
collected, so each service doesn't have to write its own.

## The cast

```mermaid
sequenceDiagram
  participant C as Client<br/>systemctl, uid 1001
  participant S as Service<br/>systemd (root)
  participant P as polkitd
  participant A as Auth agent
  C->>S: RestartUnit("hmi.service")
  S->>P: CheckAuthorization(subject=:1.42,<br/>action=manage-units, details)
  P->>P: run rules, else action defaults
  opt result is auth_admin etc.
    P->>A: ask this person for a password
    A-->>P: authentication result
  end
  P-->>S: allowed / denied
  S-->>C: result or "Access denied"
```

| Role | Who | Does |
|---|---|---|
| Mechanism | A service running as root (systemd, logind, timedated…) | The actual work. Asks polkit first |
| Subject | The calling process | Usually referred to by its D-Bus unique name (`system-bus-name`) |
| Authority | `polkitd` (`org.freedesktop.PolicyKit1` on the system bus) | Decides, from actions and rules |
| Authentication agent | A desktop password dialog, `pkttyagent` | Asks a human when the decision is "authentication required" |

The key point is that polkit doesn't run anything. It answers a question; the service does the work in its own
process. It also matters that the service names the subject by bus name rather than PID. PIDs get reused once a
process exits, and the old way `pkcheck --process` identified a subject by PID and start time had a race
(CVE-2013-4288). A bus unique name points at the same peer until it disconnects.

## Actions: what is being asked

A service declares the questions it will ask as actions, in XML files under `/usr/share/polkit-1/actions/`.
Trimmed down, the unit management part of systemd's file is:

```xml
<action id="org.freedesktop.systemd1.manage-units">
  <description>Manage system services or other units</description>
  <defaults>
    <allow_any>auth_admin</allow_any>
    <allow_inactive>auth_admin</allow_inactive>
    <allow_active>auth_admin_keep</allow_active>
  </defaults>
</action>
```

`pkaction` lists installed actions and their defaults:

```sh
pkaction | grep systemd1
pkaction --verbose --action-id org.freedesktop.login1.reboot
```

Defaults are set separately for three situations of the subject:

| Situation | Meaning |
|---|---|
| `allow_active` | An active session on a local seat. Someone logged in at the screen |
| `allow_inactive` | Local, but not the active session |
| `allow_any` | Everything else. **SSH sessions and system services land here** |

Values are `no`, `yes`, `auth_self` (your own password), `auth_admin` (an administrator's password), and `_keep`
variants that don't ask again for a while. logind's `reboot` is `yes` for active local sessions and `auth_admin_keep`
otherwise: the person at the laptop can just reboot, someone in over SSH needs an admin password.

A service can attach details to its question. When systemd asks about a unit operation it includes `unit` (the
unit name) and `verb` (`start`, `stop`, `restart`…). The "decide based on arguments" that bus policy couldn't do in
part 2 becomes possible here.

## Rules: changing the defaults

Defaults are changed by rules, JavaScript files read from both `/usr/share/polkit-1/rules.d/` and
`/etc/polkit-1/rules.d/`. Files from both directories are run together in file name order; for the same name, the one
in `/etc` wins.

```js
// /usr/share/polkit-1/rules.d/60-example.rules
polkit.addRule(function (action, subject) {
    if (action.id == "org.freedesktop.login1.reboot" &&
        subject.isInGroup("maint")) {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

- Functions registered with `polkit.addRule` are called in turn, and the first to return something other than
  `NOT_HANDLED` decides. If none answers, the action's default applies.
- `action.id` is the action name; `action.lookup("unit")` reads the details the service attached.
- `subject` has properties such as `user`, `groups`, `pid`, `local`, `active`, `session`, and `isInGroup()`.
- `polkit.log()` writes a line to polkitd's log (the journal).

`subject.groups` is not the process's actual supplementary groups but the groups the user belongs to in the user
database. A group added to a systemd service with `SupplementaryGroups=` is invisible to polkit. This comes back in
part 5.

## What to watch for on Debian 12

Debian stayed on polkit 0.105 for a long time, which used INI-style `.pkla` files instead of JavaScript rules. Moving
to polkit 122 in Debian 12 (bookworm) changed a few things.

- Rules are `.rules`. Old `.pkla` files are only read if the `polkitd-pkla` package is installed. Old examples
  from the internet, copied as is, silently do nothing.
- `pkexec` is a separate package. You can install `polkitd` and leave `pkexec` out. The security record below
  shows why that's welcome.
- The `sudo` group is polkit's admin. Debian changes `/usr/share/polkit-1/rules.d/50-default.rules` to this
  (upstream it's `unix-user:0`, i.e. root):

  ```js
  polkit.addAdminRule(function (action, subject) {
      return ["unix-group:sudo"];
  });
  ```

  This rule decides who "admin" means in `auth_admin`. Even with the sudo package removed, an account still in the
  `sudo` group can pass `auth_admin` actions with its own password. Removing sudo means cleaning up group membership
  too.

## Checking a decision yourself

Once a rule is written you need to check that decisions really follow it, and some tools save you from calling each service by
hand.

```sh
pkaction --verbose --action-id org.freedesktop.systemd1.manage-units   # the action's defaults and description
pkcheck --action-id org.freedesktop.systemd1.manage-units --process $$ ; echo $?
journalctl -u polkit -f                                               # rule loading errors and polkit.log() output
```

`pkcheck` asks polkitd whether the given process (here the current shell) can obtain the action and answers with its exit code: 0
means allowed, anything else means denied or authentication required. It does not send the details a service attaches (`unit`,
`verb` and so on), though, so rules that look at details can only be checked by going through the real service.

Rule files are JavaScript, so a syntax error makes polkitd ignore the whole file and log an error to the journal. After changing a
rule, it is a good habit to check in `journalctl -u polkit` that the file was reloaded without errors.

## When there is no authentication agent

On an `auth_*` result, polkitd asks the authentication agent registered for the subject's session to prompt for a
password. On a desktop a dialog pops up; in a terminal, programs like `systemctl` may start `pkttyagent` themselves.
With no agent the result is a denial, and `systemctl` says "Interactive authentication required".

On a robot that's actually what we want. Nobody is there to type a password for the HMI service, and we don't want to
hand technicians a shared admin password either. So the rules in this series only ever return `YES` or
`NOT_HANDLED`, and there are no admins at all. Anything a rule doesn't allow falls through to the default
`auth_admin`, and with no admin to authenticate as, it's denied.

## polkit's own security record

polkit is root code too, and it has had incidents.

| CVE | What |
|---|---|
| CVE-2021-3560 | If the caller disconnected while polkitd waited for a reply, the failed identity lookup was treated as UID 0. Local users could get root-level D-Bus operations through (polkit 0.113 and later) |
| CVE-2021-4034 (PwnKit) | `pkexec` mishandled an empty `argv`, allowing environment variable injection. Every version since 2009, root for any local user |

The second is the same kind of story as sudo in part 1. `pkexec` is a setuid sudo that uses polkit to decide, and
it has the same weakness of being a root program starting inside its caller's environment. What this series uses is
polkit's decision making, not `pkexec`, so `pkexec` leaves the image along with sudo.

The first is a cost you can't avoid. polkitd and the bus are a shared core that every decision passes through, so a
bug there affects every service on top. On the other hand, every distribution uses that core and fixes it together.
For a robot that can receive updates ([part 10](/posts/security/robotics/robot-sec-10-update-chain/)), that's a
better position than decision code written alone.

## Summary

- D-Bus reliably says *who*, polkit answers *may this person do this*, and the service does the work.
- Services define questions through actions and details; rules change the answers.
- A rule can only decide on what the service passed in its details.

That last line is where the next part forks: write rules for the actions existing services already have, or build a
service that asks exactly the question you want.

Next: [part 4](/posts/security/no-sudo/no-sudo-4-two-ways/), two ways.
