+++
title = "Robot cybersecurity 1: which rules apply, and when"
description = "A map of the EU rules that reach a connected mobile robot: the Cyber Resilience Act, the Machinery Regulation, the RED delegated act and NIS2, what each one regulates, who it puts on the hook, and the dates between 2025 and 2027."
tags = ["security", "robotics", "regulation"]
date = 2026-10-14T20:00:00
+++

Security used to be something a robot maker did because customers asked. In the EU it's becoming
something the law asks for, through several texts at once, each with its own scope and calendar. This
series goes through them from the point of view of an embedded Linux engineer: what they require, and
what that turns into on an actual robot.

The robot I have in mind throughout is the kind I work on: an autonomous mobile machine in a warehouse,
running Debian on an x86 computer, talking to the customer's network over Wi-Fi, with no connection to
the internet beyond the customer's site. Nothing exotic, and already enough to fall under most of what
follows.

## The calendar

| Date | What happens |
|---|---|
| 1 Aug 2025 | The RED delegated act (EU) 2022/30 applies: cybersecurity becomes an essential requirement for internet-capable radio equipment |
| 11 Sep 2026 | The Cyber Resilience Act's reporting obligations apply, to every product in its scope, including those already on the market |
| 20 Jan 2027 | The Machinery Regulation (EU) 2023/1230 replaces the Machinery Directive, with cybersecurity requirements for safety functions |
| 11 Dec 2027 | The CRA applies in full; on the same day the RED delegated act is repealed, to avoid two overlapping regimes |

NIS2 isn't on this list because it doesn't regulate products at all. It comes in through the customers,
further down.

## Two kinds of rules

The texts split into two families, and mixing them up is the most common source of confusion.

```mermaid
flowchart TB
  subgraph product["Product rules (CE)"]
    CRA["Cyber Resilience Act"]
    MR["Machinery Regulation"]
    RED["RED delegated act"]
  end
  subgraph org["Organisation rules"]
    NIS2["NIS2, enforced in France by ANSSI"]
  end
  NIS2 --> cust["Customer requirements in contracts"]
  cust --> std["IEC 62443, questionnaires, audits"]
  std -.-> product
```

Product rules apply to the thing being sold. The manufacturer has to meet them before placing the
product on the EU market, documents how in the technical file, and declares it with the CE marking. A
robot already carries a CE marking for safety; these texts add cybersecurity to what that marking means.

Organisation rules apply to a company and how it runs its systems. NIS2 is one: it tells hospitals,
energy suppliers, transport and logistics operators and many manufacturers how to manage their own
security, including their suppliers. A robot maker meets NIS2 mostly indirectly, when a customer in its
scope writes security requirements into a purchase contract.

## The Cyber Resilience Act

The CRA, Regulation (EU) 2024/2847, covers every "product with digital elements" whose intended use
includes a data connection to a device or a network. A robot with an Ethernet port or a Wi-Fi card is in.
It asks the manufacturer for three things:

- Security by design: the essential requirements of its Annex I, such as no known exploitable
  vulnerabilities at release, a secure default configuration, a reduced attack surface, protection of
  data, and the ability to receive security updates.
- Vulnerability handling for the whole support period, which is at least five years unless the
  product is expected to be used for less: a way to receive reports, a software bill of materials,
  security updates delivered without delay and, where possible, separately from feature updates.
- Reporting: since 11 September 2026, an actively exploited vulnerability or a severe incident has
  to be reported through ENISA's single reporting platform, with an early warning within 24 hours.

Most products, a mobile robot included, are in the default category and can be self-assessed by the
manufacturer. The "important" and "critical" categories, which need a third party (or, for the lower
class, full use of harmonised standards), are for things like operating systems, routers, firewalls and
smart cards: they matter to a robot maker as suppliers, not as
the robot itself.

The harmonised standards that will let a manufacturer presume conformity aren't cited yet; the EN 40000
series is still being written. Until then the text itself, the Commission's guidance and existing
standards are what there is to work with.

## The Machinery Regulation

From 20 January 2027, Regulation (EU) 2023/1230 replaces the Machinery Directive for every machine,
mobile robots included. For the first time, the safety rules talk about cybersecurity, in two places of
Annex III:

- 1.1.9, protection against corruption: connecting a device, locally or remotely, must not lead to a
  hazardous situation, and the hardware and software that matter for safety must be protected against
  accidental or intentional corruption, with evidence kept of legitimate or illegitimate interventions.
- 1.2.1, safety and reliability of control systems: among other points, control systems must resist
  malicious attempts that lead to hazardous situations, and keep a log of interventions and of changes
  to safety-related software.

The angle is different from the CRA. The CRA protects the product as a computer; the Machinery
Regulation cares about security only where it can hurt someone. An attacker who stops a robot is a
nuisance; one who changes its speed limits or its safety fields is a hazard. Industry associations have
asked to postpone these two requirements to December 2027 to line them up with the CRA; at the time of
writing, nothing has been decided and the date stands.

## The RED delegated act

A robot with a Wi-Fi card is radio equipment, so the Radio Equipment Directive applies to it as well.
Since 1 August 2025, its delegated act (EU) 2022/30 activates three cybersecurity requirements for radio
equipment that can communicate over the internet, directly or through other equipment: it must not harm
the network, it must protect personal data, and (for some equipment) it must protect against fraud. The
harmonised standards are EN 18031-1, -2 and -3, cited in the Official Journal with restrictions.

A robot that only ever sees the customer's local network is still generally considered capable of
reaching the internet through it, so the requirement applies. It's also short-lived: Delegated Regulation
(EU) 2026/339 repeals it from 11 December 2027, when the CRA takes over the same ground.

## NIS2 and ANSSI, through the customers

NIS2, Directive (EU) 2022/2555, applies to organisations in sectors such as energy, transport, health,
food and manufacturing. They must manage their cybersecurity risks, including those that come from their
suppliers, and report significant incidents. Each country transposes it into its own law; in France the
bill is still in Parliament, and ANSSI, the national cybersecurity agency, will be the authority. ANSSI
has already published ReCyF, a working version of the measures it expects from entities in scope.

For a robot maker the effect is concrete even without a law of its own to follow: a logistics customer in
scope asks what the robot exposes on its network, how vulnerabilities are handled, how updates are
signed, and increasingly for evidence against a recognised standard.

## IEC 62443, the common language

That standard is usually IEC 62443. It's not a law, but it's what industrial customers ask for, and it's
where most of the vocabulary in this field comes from: zones and conduits, security levels, a secure
development lifecycle for the maker (62443-4-1) and technical requirements for components
(62443-4-2). Its ideas overlap heavily with the CRA's Annex I, so work done for one is rarely wasted for
the other.

In practice, those two are the ones on my desk: the CRA because its dates are fixed, and IEC 62443
as the reference the design is measured against, even where no customer asks for it formally. The Machinery Regulation and the RED delegated act are handled
with the CE marking, and NIS2 arrives as questions from customers.

## Vocabulary: regulation, directive, delegated act, harmonised standard

On a first read, EU texts that are all "law" carry different names, which is confusing. The terms that keep coming back in this
series differ like this.

| Term | Meaning | Example in this series |
|---|---|---|
| Regulation | Applies directly and identically in every member state | CRA, Machinery Regulation |
| Directive | Sets goals that each member state must transpose into national law | NIS2, the Radio Equipment Directive (RED) |
| Delegated regulation | Detailed rules the Commission adopts within powers delegated by a parent act | RED delegated regulation 2022/30 |
| Harmonised standard | A standard written by a European standards body at the Commission's request and cited in the Official Journal | The EN 18031 series |

In practice the last row matters most. The law asks for outcomes, such as "secure by default configuration", without saying how,
and following a harmonised standard cited in the Official Journal gives a presumption of conformity for the requirements it covers.
Without a harmonised standard, or when following only part of it, the manufacturer has to explain how the requirement is met some
other way, and the technical documentation grows accordingly.

Once the assessment is done, the manufacturer lists the laws and standards applied in the EU declaration of conformity (DoC), signs
it and affixes the CE marking. One CE marking carries the declaration for several laws, so a robot's DoC lists machinery, radio and,
from the end of 2027, the CRA side by side.

## In this series

1. Which rules apply, and when (this part)
2. [The CRA: scope, categories and calendar](/posts/security/robotics/robot-sec-2-cra-scope/)
3. [The CRA's essential requirements, in engineering terms](/posts/security/robotics/robot-sec-3-cra-requirements/)
4. [The CRA: vulnerability handling and reporting](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)
5. [SBOMs and CVEs for a Debian image](/posts/security/robotics/robot-sec-5-sbom-cve/)
6. [The Machinery Regulation: where safety meets security](/posts/security/robotics/robot-sec-6-machinery/)
7. [The RED delegated act and EN 18031](/posts/security/robotics/robot-sec-7-red/)
8. [IEC 62443 applied to a robot](/posts/security/robotics/robot-sec-8-iec-62443/)
9. [Hardening a Linux robot with ANSSI's recommendations](/posts/security/robotics/robot-sec-9-anssi-hardening/)
10. [Securing the update chain](/posts/security/robotics/robot-sec-10-update-chain/)
