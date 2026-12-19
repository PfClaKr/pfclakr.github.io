+++
title = "Robot cybersecurity 8: IEC 62443 applied to a robot"
description = "Using IEC 62443 as a reference without certifying against it: which parts matter to a robot maker, the robot drawn as zones and conduits, security levels and what they assume about the attacker, the seven foundational requirements mapped to a Debian robot, and the eight development practices of 62443-4-1 as a checklist for the team."
tags = ["security", "robotics", "iec-62443"]
date = 2026-11-21T20:00:00
+++

IEC 62443 isn't a law, and no regulation in this series requires it. It still runs through all of them:
the CRA's essential requirements read like a summary of it, the Machinery Regulation's guidance points to it,
and industrial customers use its vocabulary when they ask questions. On the robots I work on it's a
reference rather than a certification target: the frame the design and its documentation are organised
around. This part shows what that looks like.

## Which parts matter

The series is large, but it splits cleanly by who it's written for:

| Part | For | Content |
|---|---|---|
| 1-x | Everyone | Concepts, vocabulary, the seven foundational requirements |
| 2-x | Asset owners, service providers | Security programme of the operator; 2-4 for integrators and maintenance providers |
| 3-x | System integrators | 3-2 risk assessment with zones and conduits; 3-3 system requirements by security level |
| 4-x | Product suppliers | **4-1** secure development lifecycle; **4-2** technical requirements for components |

A robot maker is a product supplier, so 4-1 and 4-2 are the parts written for it. 3-2 and 3-3 matter too,
because they describe how the customer or integrator will place the robot in their system, and so which
questions will come back.

## The robot as zones and conduits

62443 thinks in zones (groups of assets with the same security requirements) connected by conduits
(the communication paths between them, which carry the controls). Drawing a robot that way is the most useful
exercise in the whole series, because it forces every connection onto the page:

```mermaid
flowchart TB
  subgraph site["Customer site network"]
    wms["WMS / fleet system"]
  end
  subgraph robot["Robot"]
    subgraph navz["Navigation zone"]
      nav["Navigation computer<br>Debian, local web HMI"]
    end
    subgraph safez["Safety zone"]
      plc["Safety PLC, scanners"]
    end
  end
  laptop["Technician laptop"]
  wms <-->|"C1: Wi-Fi"| nav
  laptop -->|"C2: maintenance, Ansible over SSH"| nav
  nav -->|"C3: requests only"| plc
  laptop -.->|"C4: safety configuration tool"| plc
```

Each conduit gets a short description: who uses it, what flows through it, and what protects it. C1 is the
customer's Wi-Fi, which the robot doesn't control, so the robot must assume it's hostile and expose as little
as possible on it. C2 is the most powerful path, so it's authenticated per technician and not open on C1.
C3 carries requests that the safety PLC validates, so a compromised navigation zone can't push its way into
the safety zone ([part 6](/posts/security/robotics/robot-sec-6-machinery/)). C4 exists only during
maintenance, behind its own password.

## Security levels

62443 grades protection in four security levels, defined by the attacker they're meant to resist:

| SL | Protection against |
|---|---|
| 1 | Casual or coincidental violation |
| 2 | Intentional violation with simple means, low resources, generic skills, low motivation |
| 3 | Intentional violation with sophisticated means, moderate resources, IACS-specific skills |
| 4 | The same, with extended resources and high motivation |

The level is set per zone and conduit, and the standard distinguishes the target (SL-T, what the risk
assessment asks for), the capability (SL-C, what the component can do) and the achieved level (SL-A, what's
actually deployed). For a warehouse robot on a customer network, SL 2 on the network-facing zone is the
level customers most often name, and a reasonable target for the design even without anyone asking.

## The seven foundational requirements

Every technical requirement in 3-3 and 4-2 hangs under one of seven foundational requirements. Read against
the robot, they're a compact summary of the earlier parts of this series:

| FR | Name | On this robot |
|---|---|---|
| 1 | Identification and authentication control | HMI passwords per robot or site, SSH keys per technician |
| 2 | Use control | Roles in the HMI; maintenance modes that allow motion behind authentication (and a key switch where there is one) |
| 3 | System integrity | Signed RAUC bundles; Secure Boot and verified root next ([part 10](/posts/security/robotics/robot-sec-10-update-chain/)) |
| 4 | Data confidentiality | TLS where the HMI leaves the robot; stored credentials protected |
| 5 | Restricted data flow | Navigation and safety zones separated; default-deny firewall on the navigation computer |
| 6 | Timely response to events | Security events logged, logs collected at maintenance, the vulnerability process of [part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/) |
| 7 | Resource availability | Safety independent of Linux, A/B fallback, services that degrade under load |

62443-4-2 then splits its requirements by component type: software applications, embedded devices, host
devices and network devices. In those terms the navigation computer is a host device, the HMI a software
application, and the safety PLC an embedded device, each with its own list.

## 62443-4-1 as a team checklist

4-1 doesn't look at the robot at all; it looks at how the team builds it. It defines eight practices, and
even without an audit they make a good checklist for whether the process behind the robot holds up:

| Practice | What it asks | What it looks like for a robot team |
|---|---|---|
| SM, security management | Roles, responsibilities, protection of private keys, training | Who owns security decisions; how the RAUC signing key is held |
| SR, security requirements | Threat model and requirements per product | The zone diagram above, written down |
| SD, secure by design | Defence in depth, design reviews | Safety/navigation separation, minimal services |
| SI, secure implementation | Coding standards, static analysis, reviews | Code review, linters, analysers in CI |
| SVV, verification and validation | Security testing, including penetration tests | Tests on the HMI and exposed services |
| DM, defect management | Receiving and handling vulnerabilities | Dependency-Track triage, disclosure policy ([part 5](/posts/security/robotics/robot-sec-5-sbom-cve/)) |
| SUM, security update management | Qualifying and delivering security updates | Security-only bundles, delivered by technicians |
| SG, security guidelines | Documentation for secure installation and operation | A deployment guide for customers: network placement, accounts, update policy |

The last one is easy to forget and cheap to do: a customer who's told "put the robots on their own VLAN, and
only the fleet system needs to reach them" will usually do it.

## How SL-T gets chosen

So that the target security level is not picked by feel, 62443-3-2 defines a risk assessment procedure. In short, it goes like this.

1. Define the system under consideration (SuC): what is in scope, what is outside, and which connections link the two. For a robot,
   the robot itself and the robot management system go inside, and the customer's WMS is an external system.
2. Initial risk assessment: assume no security controls and look at the worst outcome. This is where the size of the consequences
   is set, such as whether the robot can hurt someone or stop the warehouse.
3. Partition into zones and conduits: group assets with similar risk and function. The diagram above is the result of this step.
4. Detailed risk assessment: for each zone and conduit, look at threats, vulnerabilities, impact and likelihood, and add controls
   until the residual risk is acceptable. This is where each zone's SL-T is set.
5. Document: write the result up as a cybersecurity requirements specification (CRS).

A manufacturer does not know the customer's site, so steps 2 and 4 assume a "typical deployment", and that assumption is worth
writing straight into the security guidelines (SG) above. A customer who deploys differently can then judge for themselves what
changes.

## Why use it without certifying

Certification schemes exist (ISASecure for 4-1 and 4-2, the IECEE scheme), and some customers will ask for
them one day. Until then, using 62443 as the reference still pays: it gives conversations with customers a
shared vocabulary, it gives the CRA technical documentation a structure that's already familiar to auditors,
and it turns "is the robot secure?" into a set of questions with answers. If certification does become a
target later, the zone diagram and the 4-1 checklist are where it starts.

Next: [part 9](/posts/security/robotics/robot-sec-9-anssi-hardening/), hardening the Linux computer with
ANSSI's recommendations.
