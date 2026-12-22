+++
title = "Robot cybersecurity 3: the CRA's essential requirements, in engineering terms"
description = "The thirteen product requirements of the CRA's Annex I read against a real robot: Debian on x86, a local web HMI with shared role passwords, service access through Ansible, signed RAUC updates and Secure Boot with its own keys. What each requirement turns into, and where the gaps are."
tags = ["security", "robotics", "regulation", "cra", "linux"]
date = 2026-10-25T20:00:00
+++

The CRA's Annex I has two parts. Part II is about the process of handling vulnerabilities and gets
[part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/). Part I, this part's subject, is about
the product: thirteen properties it must have, written in the language of law rather than engineering. The
point of this post is to translate them, against the robot I described in
[part 1](/posts/security/robotics/robot-sec-1-map/):

- Debian on an x86 computer, A/B root partitions with a read-only root and a writable `/etc` overlay;
- a web-based HMI served locally by the robot, with a shared password per role;
- Wi-Fi to the customer's network, no internet;
- service technicians who reach the robot and deploy through Ansible;
- updates as RAUC bundles, signed in CI;
- Secure Boot with our own keys and a root verified by dm-verity.

## First, the risk assessment

The thirteen requirements aren't a checklist to tick blindly. Article 13 asks the manufacturer to assess the
product's cybersecurity risks, and that assessment decides which requirements apply and how. It goes in the
technical documentation. A requirement that doesn't apply needs a reason written down; "the robot has no
internet" is a fact to take into account, not a reason to skip things, since the customer's network is a
network and a technician's laptop is a device.

## The thirteen, mapped

| Annex I, Part I (2) | In plain words | On this robot |
|---|---|---|
| (a) | No known exploitable vulnerabilities at release | Release gate on the SBOM's vulnerability report ([part 5](/posts/security/robotics/robot-sec-5-sbom-cve/)) |
| (b) | Secure by default, with a way back to the original state | No shared default password across the fleet; services off unless needed; factory reset |
| (c) | Vulnerabilities fixable by security updates, automatic where applicable, users notified | RAUC bundles; "automatic" bounded by an offline site |
| (d) | Protection from unauthorised access, and reporting of it | HMI accounts, technician keys, failed login logging |
| (e) | Confidentiality of data stored and in transit | TLS if the HMI leaves the robot; encrypted data partition |
| (f) | Integrity of data, commands, programs and configuration, and reporting of corruption | Signed bundles, Secure Boot and a verified root |
| (g) | Data minimisation | Only the logs and maps the robot needs |
| (h) | Availability of essential functions, resilience against denial of service | Safety independent of Linux; services that degrade instead of falling over |
| (i) | Minimal impact on other devices and networks | No broadcast storms, no scanning, rate-limited reconnects |
| (j) | Limited attack surface, including external interfaces | Few listening sockets, default-deny firewall, no debug tools in production |
| (k) | Exploitation mitigation | systemd sandboxing, AppArmor, kernel hardening ([part 9](/posts/security/robotics/robot-sec-9-anssi-hardening/)) |
| (l) | Recording and monitoring of security-relevant activity, with an opt-out | journald, login and update history |
| (m) | Users can securely remove all data and settings | A wipe that reaches the overlay and the data partition |

Most of these are ordinary good practice. A few deserve more than a line.

## (b) and (d): the shared password

A shared password per role is the most common HMI setup in industrial machines, and the one the CRA pushes
hardest against. The problem isn't that a password is shared inside one site's team; it's that the same
default ends up on every robot, in every manual, and in the head of every former employee and integrator.
Secure by default means at least:

- a password that differs per robot or per site, set at commissioning rather than shipped, with the
  shipped value usable only to set a new one;
- a rate limit on login attempts, and failed attempts written to the log so (d)'s "report possible
  unauthorised access" has something to report;
- and ideally personal accounts for technicians, so an action can be traced to a person, which the
  Machinery Regulation will ask for anyway on safety settings ([part 6](/posts/security/robotics/robot-sec-6-machinery/)).

The same applies to the technicians' path. Ansible reaches the robot over SSH, which makes it the most
powerful interface the robot has: whoever holds that access can install anything. Keys per technician rather
than one shared key, password authentication turned off, and the SSH daemon listening only where technicians
actually connect from, not on the customer Wi-Fi by default.

## (e) and (j): where the HMI listens

A web HMI served locally can mean two different things, and the answer decides two requirements at once:

- if it exists only for the robot's own screen, it should listen on `127.0.0.1` and nothing else. Then
  it's not part of the network attack surface at all, and transport encryption is moot;
- if operators also reach it from a tablet or a supervisor's PC over the site network, it's a network
  service: it needs TLS (a per-robot certificate, ideally issued by a CA the customer trusts) and the
  authentication above.

Checking which case you're in takes one command on a running robot, and it's worth doing because
reality drifts from the design. An example of what it shows:

```console
$ ss -tlnpu
Netid State  Local Address:Port  Process
tcp   LISTEN 127.0.0.1:8080      users:(("hmi-server",pid=812))
tcp   LISTEN 0.0.0.0:22          users:(("sshd",pid=640))
```

Everything bound to `0.0.0.0` or `[::]` is reachable from every network the robot is on. Behind that, a
default-deny `nftables` policy that opens only what the list above says should be open, so a new service
added later doesn't become reachable by accident.

## (f): integrity, and where Secure Boot fits

Signed RAUC bundles already protect the *delivery* of software: a bundle that isn't signed by the right key
doesn't install. What they don't protect is what happens after: with root access, or with the disk in hand,
someone can change the root filesystem, the bootloader, or the keyring the robot uses to check bundles. The
read-only root makes accidental changes unlikely, not deliberate ones.

Closing that gap is the job of a verified boot chain: UEFI Secure Boot with the manufacturer's own keys, a
signed bootloader and kernel, and a root filesystem whose hash is checked as it's read (dm-verity). That's
already in place on this robot, and [part 10](/posts/security/robotics/robot-sec-10-update-chain/)
follows it through. Requirement (f) also asks that corruption be *reported*: a boot that fails verification
should leave a trace somewhere a technician will see it, not just a robot that won't start.

## (c): "automatic" without internet

The CRA wants security updates installed automatically by default, with an opt-out, "where applicable".
On a robot in a site without internet, with updates carried in by a technician, automatic installation isn't
applicable as written, and the risk assessment should say so. What remains applicable is the rest of (c): a
way to install security updates, notifying the user that one exists, and being able to postpone it, which
on an industrial site means scheduling it with the customer rather than at an arbitrary time.

## (h) and (i): the robot as a network citizen

Availability has a specific meaning on a robot: the safety functions must not depend on the Linux computer
being healthy. A denial-of-service attack that saturates the navigation computer must stop the robot safely,
not make it unsafe, and that separation is mostly a safety design question that the CRA happens to share
with the Machinery Regulation.

Requirement (i) is the mirror: the robot must not harm the network it lives on. In practice that means
bounded reconnect loops, no aggressive discovery protocols, and logs that don't flood a syslog server when
something goes wrong.

## (l) and (m): logs in, data out

`journald` with persistent storage and a size cap covers most of (l), as long as the security events are
actually logged: logins and failed logins on the HMI and SSH, privilege changes, bundle installs and slot
switches. The opt-out the CRA mentions makes sense for consumer products; on an industrial robot the customer
is more likely to want the logs forwarded to their own system than turned off.

For (m), a factory reset on an A/B system with an overlay has to reach three places: the overlay's upper
layer (everything changed in `/etc`), the data partition (maps, logs, site configuration), and any
credentials or certificates provisioned at commissioning. A robot returned from one customer and redeployed
at another should carry nothing of the first site's network.

## What users must be told

Where Annex I sets requirements for the product itself, Annex II lists the information that must come with it. To an engineer it
looks like paperwork, but it is really a public commitment to design decisions, so it ties back to the requirements above.

- The manufacturer's name and contact details, and the point of contact for reporting vulnerabilities
- Product identification, intended purpose, and foreseeable misuse that could affect security
- Where the EU declaration of conformity can be found
- The type of security support and the date it ends
- How to commission the product securely, how updates are installed, and how to erase data and decommission it securely
- Where to get the SBOM, if it is made available to users

Applied to the robot, this means the commissioning guide needs a step for changing the shared passwords ((b) and (d)), the update
guide needs to explain installing a security bundle ((c)), and the decommissioning guide needs a procedure for wiping the data
partition ((m)). Announcing the end-of-support date at purchase ties straight back to the Debian schedule in
[part 2](/posts/security/robotics/robot-sec-2-cra-scope/).

Next: [part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/), vulnerability handling and
reporting.
