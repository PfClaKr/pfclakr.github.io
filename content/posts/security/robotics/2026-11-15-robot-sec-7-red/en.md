+++
title = "Robot cybersecurity 7: the RED delegated act and EN 18031"
description = "Why a robot with a Wi-Fi card has had cybersecurity requirements since 1 August 2025, which of the three RED articles apply when it processes no personal data, how EN 18031-1 works through assets, mechanisms and decision trees, the default-password restriction, and why the work carries over when the CRA takes over in December 2027."
tags = ["security", "robotics", "regulation"]
date = 2026-11-15T20:00:00
+++

Of all the texts in this series, the RED delegated act is the one already in force for products being placed
on the market today, and the one with the shortest life. A robot with a Wi-Fi card has been subject to it
since 1 August 2025, and it will be repealed on 11 December 2027, when the
[CRA](/posts/security/robotics/robot-sec-2-cra-scope/) takes over. In between, it's the cybersecurity
requirement a CE marking has to cover.

## Why a robot is radio equipment

The Radio Equipment Directive, 2014/53/EU, applies to any product that intentionally emits or receives radio
waves for communication. A Wi-Fi card makes the whole robot radio equipment, not just the card: the
directive's essential requirements apply to the product placed on the market. Buying a Wi-Fi module that is
itself RED-compliant helps for the radio parts (spectrum use, EMC, electrical safety), but the cybersecurity
requirements are about what the host does with the connection: which services it exposes, how it
authenticates, how it updates. A module can't vouch for the robot's software.

Article 3(3) of the directive always had optional essential requirements that the Commission could switch on
for categories of equipment. Delegated Regulation (EU) 2022/30 switched three of them on, applying from
1 August 2025:

| Article 3(3) | Requirement | Applies to |
|---|---|---|
| (d) | Does not harm the network or its functioning, nor misuse network resources | Radio equipment that can communicate over the internet, directly or via other equipment |
| (e) | Safeguards personal data and privacy | Internet-capable equipment that processes personal data, toys, childcare and wearables |
| (f) | Supports protection against fraud | Internet-capable equipment that enables transfers of money or virtual currency |

The robot I keep coming back to talks only to the customer's network, but a device with an IP stack on a Wi-Fi
network is generally considered capable of reaching the internet through it, so (d) applies. It processes no
personal data (no cameras recording people, no operator identities in its logs), so (e) doesn't, and it moves
no money, so (f) doesn't. That leaves one requirement and one standard: EN 18031-1.

## How EN 18031-1 works

The three harmonised standards, EN 18031-1, -2 and -3, follow (d), (e) and (f). They were cited in the
Official Journal in January 2025 by Implementing Decision (EU) 2025/138, with restrictions. They all share
the same method, which is closer to a structured argument than a checklist:

1. List the assets. Security assets are what protects the device: credentials, keys, the firmware itself.
   Network assets are what the device can do to the network: its interfaces and the functions they expose.
2. Go through the mechanisms. The standard defines a set of security mechanisms, each with requirements:

| Mechanism | What it covers | On this robot |
|---|---|---|
| ACM, access control | Who can reach which asset | HMI roles, technician access, local-only services |
| AUM, authentication | How identities are checked, password rules | HMI passwords, SSH keys for Ansible |
| SUM, secure update | Updates are authentic and integrity-checked | Signed RAUC bundles |
| SSM, secure storage | Stored security assets are protected | Wi-Fi credentials and keys stored on the robot |
| SCM, secure communication | Integrity, authenticity, confidentiality on the wire | TLS where the HMI leaves the robot; the site's WPA2/WPA3 Wi-Fi security |
| RLM, resilience | Surviving denial of service | Services that degrade, safety independent of Linux |
| NMM, TCM | Network monitoring, traffic control | Mostly for network equipment; not applicable here |
| CCK, CRY | Confidential keys, best-practice cryptography | No home-made crypto, keys unique per device |
| GEC | General capabilities: up-to-date software, documented interfaces, no unnecessary services | The SBOM process of [part 5](/posts/security/robotics/robot-sec-5-sbom-cve/), the listening sockets of [part 3](/posts/security/robotics/robot-sec-3-cra-requirements/) |

3. Walk the decision trees. For each requirement, a tree of questions leads to one of three outcomes:
   *not applicable* (with the reason), *pass*, or *fail*. The record of those walks, per asset and per
   mechanism, is the core of the technical documentation.

## The default-password restriction

The Official Journal citation comes with a notice worth reading before designing the HMI's login. Clauses
6.2.5.1 and 6.2.5.2 of the standards allow, under conditions, a user to choose not to set or use a password.
If the product makes use of that possibility, the standard gives no presumption of conformity, and the
manufacturer has to go through a notified body.

For a robot with a shared password per role, the conclusion is simple and matches what the CRA asks anyway: a
password must exist and must be set, and a factory value shared by every robot isn't one. A value unique per
robot, or one that has to be changed at commissioning, keeps the self-assessment route open.

## Conformity route

If EN 18031-1 is applied in full and none of its restrictions is triggered, the manufacturer can assess
conformity alone (module A, internal production control) and declare it in the EU declaration of conformity
alongside the other RED articles. Otherwise, an EU-type examination by a notified body is needed. For a
robot that only falls under (d), self-assessment is realistic, provided the password question is settled.

## Test records next to the decision tree

A "pass" in the decision tree is a claim, and in the technical documentation it becomes convincing when a test record backs it up.
EN 18031-1 distinguishes conceptual assessment, functional completeness assessment and, where needed, tests of actual behaviour, and
for a robot most of it fits in a few short commands.

| Claim | Test | Record |
|---|---|---|
| No undocumented service is open | Scan the Wi-Fi-facing interface from another machine with `nmap -sS -sU -p-` | Scan output compared with the documented service list |
| The factory password does not get in | Try the default on a freshly reset robot | Refusal, or a screen that forces a change |
| Repeated login attempts are throttled | Enter wrong passwords in a row | The point where a delay or lockout starts |
| A tampered update is not installed | Flip one byte of a signed bundle and install it | The signature verification failure |
| Stored Wi-Fi credentials are not readable by ordinary users | Try reading the configuration file from an unprivileged account | Permission denied |
| The safety function survives load | Test the stop function while flooding the network side | Measured stopping time |

It pays to script these so they run again on every release, which also produces material showing the "conformity maintained over
the product's lifetime" that the CRA asks for.

## Twenty-eight months, then the CRA

Delegated Regulation (EU) 2026/339 repeals 2022/30 from 11 December 2027, the day the CRA applies in full,
so that radio equipment isn't held to two overlapping cybersecurity regimes. Robots placed on the market
before that date stay under the RED requirements they were assessed against.

That makes EN 18031 look like wasted effort; it isn't. Its mechanisms line up closely with the CRA's Annex I:
access control and authentication with (d), secure storage and communication with (e) and (f), secure update
with (c), general capabilities with (a) and (j). An asset list, a documented authentication design and a
working secure update are exactly what the CRA's technical documentation will ask for in a year, in a
different format.

Next: [part 8](/posts/security/robotics/robot-sec-8-iec-62443/), IEC 62443 applied to a robot.
