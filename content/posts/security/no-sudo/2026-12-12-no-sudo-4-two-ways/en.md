+++
title = "Removing sudo 4: rules on existing actions vs a root daemon"
description = "Two ways to replace sudo with polkit: writing rules for the actions of services that already ask polkit, like systemd and logind, or building your own root D-Bus daemon that exposes only the tasks you need. Examples of each, the traps, and a side-by-side comparison."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-12T20:00:00
+++

[Part 3](/posts/security/no-sudo/no-sudo-3-polkit/) ended with "a rule can only decide on what the service passed in
its details". So moving sudo's work to polkit has two paths: answer the questions existing services already ask, or
build a service that asks the questions you want.

Here's what the technician account (`maint` group) and the HMI used sudo for:

| Task | Until now | Existing polkit action |
|---|---|---|
| Restart the HMI | `sudo systemctl restart hmi.service` | `org.freedesktop.systemd1.manage-units` (`unit`, `verb` details) |
| Reboot | `sudo reboot` | The `org.freedesktop.login1.reboot` family |
| Collect logs | `sudo /usr/local/bin/collect-logs` | None |
| Install an update | `sudo rauc install …` | None |

## Way A: rules on existing actions

systemd and logind already ask polkit, so one rules file covers the first two rows.

```js
// /usr/share/polkit-1/rules.d/60-maint.rules
polkit.addRule(function (action, subject) {
    if (!subject.isInGroup("maint")) {
        return polkit.Result.NOT_HANDLED;
    }
    if (action.id == "org.freedesktop.systemd1.manage-units" &&
        action.lookup("unit") == "hmi.service" &&
        action.lookup("verb") == "restart") {
        return polkit.Result.YES;
    }
    if (action.id == "org.freedesktop.login1.reboot" ||
        action.id == "org.freedesktop.login1.reboot-multiple-sessions") {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

A technician logged in as `maint` now runs `systemctl restart hmi.service` and `systemctl reboot` without sudo. Not a
single line of new root code: polkitd decides, and the work is done by systemd and logind, which were doing it anyway.
The rules file is in `/usr`, so only updates change it.

### Trap: actions are wider than they look

The shorter the rule, the easier it is to drop a condition.

- Ignore the details and you allow everything. Checking only
  `action.id == "org.freedesktop.systemd1.manage-units"` allows every verb on every unit. The permission given to
  restart the HMI could `stop` a safety-related service or `start` `rescue.target`. Check both `unit` and `verb`.
- Some actions have no details. How much each service passes varies. NetworkManager's
  `org.freedesktop.NetworkManager.settings.modify.system` is permission to change all system connection settings;
  it can't be narrowed to "just this Wi-Fi". timedated's `set-time` allows any time at all, not a small thing on a
  robot whose certificate validity and log ordering depend on the clock.
- Different actions with similar names. Besides `reboot`, logind has `reboot-ignore-inhibit`: reboot while
  ignoring the inhibitor locks taken, for example, while the robot is moving. A regex that allows every action
  containing `reboot` grants that too.
- Actions are each service's API. Names and details grow or change between versions. When an update brings a new
  systemd, the rules need another look.

### Limit: tasks without an action

The last two rows can't be done with way A. Log collection is a vendor script that reads other services' logs and
core dumps, and no service does that for you. RAUC has a D-Bus interface but doesn't ask polkit, so all you can say is
"this group may send messages to RAUC" in bus policy. Way A only covers tasks someone already built a
polkit-aware service for.

## Way B: a root daemon

This is how you become that someone. Write a small root daemon that joins the system bus as `com.example.Robot1` and
exposes just the needed tasks as methods.

```mermaid
sequenceDiagram
  participant M as maint (uid 1001)
  participant D as robotd (root)
  participant P as polkitd
  M->>D: InstallUpdate("/data/update/incoming.raucb")
  D->>P: CheckAuthorization(system-bus-name=sender,<br/>"com.example.robot.install-update", {})
  P-->>D: allowed
  D->>D: validate path, rauc install
  D-->>M: result
```

It takes three files.

1. Bus policy: only root owns `com.example.Robot1`, only the `maint` group may send to it. The same file as in
   [part 2](/posts/security/no-sudo/no-sudo-2-dbus/#bus-policy).
2. polkit actions: one per task, every default `no`.

   ```xml
   <!-- /usr/share/polkit-1/actions/com.example.robot.policy -->
   <policyconfig>
     <action id="com.example.robot.install-update">
       <description>Install a robot update bundle</description>
       <defaults>
         <allow_any>no</allow_any>
         <allow_inactive>no</allow_inactive>
         <allow_active>no</allow_active>
       </defaults>
     </action>
     <!-- restart-hmi, reboot, collect-logs look the same -->
   </policyconfig>
   ```

3. A rule: `YES` for `maint` on actions starting with `com.example.robot.`.

The core of the daemon's decision is one polkitd method:

```text
org.freedesktop.PolicyKit1.Authority.CheckAuthorization(
    (sa{sv}) subject,          # ("system-bus-name", {"name": <":1.42">})
    s        action_id,        # "com.example.robot.install-update"
    a{ss}    details,          # extra information for the rules
    u        flags,            # 0: don't ask a human
    s        cancellation_id)
  → (b is_authorized, b is_challenge, a{ss} details)
```

What to get right when writing it yourself:

- Build the subject from the message's `sender`. Never trust a PID or UID the client passes as an argument.
- Validate arguments in code even after authorization. A path must not point outside its directory; a name must be on
  the allow list.
- Put the daemon in a systemd sandbox, as in part 9. Being root doesn't mean it needs everything.
- Start it through D-Bus activation (`SystemdService=`) so it only runs when called, rather than being an always-on
  root process.

Done this way, the unit of permission is exactly the shape you want. The technician gets "install an update", not
"`rauc` with any arguments", and there's one daemon to audit. The price is new root code: bus handling, polkit
calls, argument validation, error handling, all written, tested, packaged, and patched when a vulnerability turns up.
Remember that CVE-2021-3560 from part 3 was a bug inside polkitd; nothing guarantees your own daemon won't make the
same kind of mistake.

## What to test either way

Whether you pick A or B, the test that checks "only what I allowed works" has the same shape. A rule that is too broad looks fine
in daily use, so it matters to put the cases that must be refused into the tests on purpose.

| Who | Does what | Expected |
|---|---|---|
| Technician account | The allowed task | Success |
| Technician account | Another task (another unit, another method) | Refused |
| Technician account | The allowed task with odd arguments (empty, a path with `../`, a very long string) | Refused |
| Another ordinary account | The allowed task | Refused |
| Technician account, through a path other than SSH | The allowed task | Success or refusal, per the policy |

Running this table automatically in a VM after each image build catches regressions before release: an upstream action that
changed with a Debian update (A), or an argument check lost while editing the daemon (B). Do not only look at success versus
refusal; also check that a refusal leaves a log entry saying who tried what.

## Comparison

| | A: existing actions + rules | B: own root daemon |
|---|---|---|
| New root code | None | The whole daemon |
| Unit of permission | Actions and details the service defined | Methods and arguments you define |
| Tasks covered | Only those with a polkit-aware service | Anything |
| Argument checks | As far as the details go | As far as you code them |
| Where to audit | Rules file + each service's logs | One daemon |
| On updates | Check whether upstream actions changed | Test and release your code |
| When it goes wrong | A rule wider than you thought | A bug in a root process |

A has no code but is bound to the size of someone else's questions; B lets you define the questions but makes you
responsible for the root code that answers them. Rather than pick one, you can split what to take from each: leave the
decision to a door that's already proven, and keep the root work in one place you wrote. But does that place have to
be a D-Bus daemon?

Next: [part 5](/posts/security/no-sudo/no-sudo-5-choice/), one systemd template unit for everything.
