+++
title = "Robot cybersecurity 2: the CRA's scope, categories and calendar"
description = "What the Cyber Resilience Act counts as a product, who in the supply chain carries which duty, how the default, important and critical categories decide the conformity route, and why a five-year support period collides with a Debian release on a robot that lives ten."
tags = ["security", "robotics", "regulation", "cra"]
date = 2026-10-19T20:00:00
+++

[Part 1](/posts/security/robotics/robot-sec-1-map/) placed the Cyber Resilience Act among the other rules.
This part reads its first chapters closely: what it covers, who it puts on the hook, which category a
product falls into and what follows from that, and the dates that matter.

## What counts as a product

The CRA applies to "products with digital elements made available on the market whose intended purpose or
reasonably foreseeable use includes a direct or indirect logical or physical data connection to a device or
network". Hardware with software in it, and software sold on its own, both qualify. Two details widen the
net:

- Remote data processing is part of the product when the product can't perform one of its functions
  without it and the manufacturer is responsible for it. A cloud service a robot needs in order to work is
  covered as part of the robot.
- Software sold separately is a product of its own. A fleet manager installed on the customer's server,
  a configuration tool for service technicians, a mobile app: each one, if it's made available on the
  market, has its own CRA obligations.

Some sectors are left out because their own law already covers cybersecurity: medical devices, motor
vehicles, civil aviation, marine equipment, and products made only for national security or defence. A
warehouse robot is in none of them.

Free and open-source software is out of scope when it's not supplied in the course of a commercial
activity, and foundations that support open-source projects get a lighter regime as "stewards". That
doesn't take Debian, GRUB or the Linux kernel off the manufacturer's plate: once they're inside a robot
that's sold, the robot's manufacturer answers for them, and has to exercise due diligence when it
integrates third-party components.

## Who carries what

| Role | Main duties |
|---|---|
| **Manufacturer** | Meets the essential requirements, assesses conformity, writes the technical documentation, affixes CE, handles vulnerabilities for the support period, reports |
| **Importer** | Places only compliant products on the market, checks the CE marking and documentation, keeps a copy |
| **Distributor** | Checks the CE marking and documentation before selling, reports non-compliance |

Anyone who makes a "substantial modification" to a product already on the market, or sells it under their
own name, becomes its manufacturer for those obligations. An integrator who changes the software of a robot
in a way that affects its security is in that position.

## Categories decide the route

Most products are in the default category, and the manufacturer can assess them alone (module A, internal
control). Annexes III and IV list the products whose function is security-relevant enough to need more:

| Category | Examples from the annexes | Conformity route |
|---|---|---|
| Default | Everything not listed, including a mobile robot | Self-assessment |
| Important, class I | Operating systems, boot managers, routers and switches, VPNs, network management systems, password managers | Self-assessment only with harmonised standards (or a certification scheme) applied in full; otherwise a notified body |
| Important, class II | Hypervisors and container runtimes, firewalls and intrusion detection, tamper-resistant microcontrollers | Notified body |
| Critical | Hardware security boxes, smart meter gateways, smart cards and secure elements | European certification where required, otherwise as class II |

The category follows the product's core functionality. A robot that runs an operating system doesn't become
an operating system; it stays in the default category. The suppliers of the operating system, the boot
manager or a router built into the robot are the ones who meet the stricter routes for those components,
which is one more reason for the robot maker to know exactly what is inside.

## The calendar, and what applies to robots already sold

| Date | Applies |
|---|---|
| 10 Dec 2024 | The Regulation enters into force |
| 11 Jun 2026 | Rules for the bodies that will assess conformity |
| 11 Sep 2026 | Reporting of actively exploited vulnerabilities and severe incidents (Article 14) |
| 11 Dec 2027 | Everything else |

Products placed on the market before 11 December 2027 only fall under the essential requirements if they're
substantially modified afterwards. The reporting duty is the exception: since 11 September 2026 it covers
every product in scope, including the ones sold years ago. A robot from 2022 that's still running in a
warehouse has to be reported on if one of its vulnerabilities is exploited.

The Commission published guidance on applying the Regulation in July 2026, and the harmonised standards are
still being written, so for now the text, that guidance and existing standards are the references.

## The support period meets the Debian calendar

The manufacturer sets a support period that reflects how long the product is expected to be used, and it
can't be shorter than five years unless the product is used for less. During it, vulnerabilities must be
handled and security updates provided; each security update then has to stay available for at least ten
years after it's issued, or until the end of the support period if that's later.

Warehouse robots are bought to run for a decade or more, so five years is a floor, not a target. That's
where it meets the distribution:

| Debian release | Regular security support | LTS ends |
|---|---|---|
| 12 "bookworm" | until July 2026 | 30 June 2028 |
| 13 "trixie" (stable since August 2025) | until August 2028 | 30 June 2030 |

A robot shipped on bookworm in 2025 with a ten-year support period outlives Debian's free security
support by seven years. There are only a few ways to close that gap, and each one is a decision to make
before shipping, not after:

- plan major OS upgrades in the field, which an A/B layout makes realistic: the new release is
  installed into the inactive slot like any other update;
- buy extended commercial support for the old release, for the years beyond LTS;
- shorten the support period to what can actually be held, and say so, since the CRA requires the end
  of support to be stated at the time of purchase.

## What goes into the technical documentation

Whether the assessment is done in-house or by a notified body, it rests on the technical documentation the manufacturer writes.
Annex VII sets its table of contents, which reads roughly like this from a robot maker's point of view.

1. A general description: intended purpose, software versions that affect security, the information given to users (Annex II)
2. A description of design, development, production and vulnerability handling: system architecture, the SBOM, the vulnerability
   disclosure policy, the reporting contact, how updates are distributed securely
3. The cybersecurity risk assessment
4. The information considered when setting the support period
5. The list of harmonised standards or common specifications applied, and for anything not covered by a standard, how the
   requirement is met
6. Test and verification reports
7. A copy of the EU declaration of conformity

The documentation must be kept available to market surveillance authorities for ten years after the product is placed on the
market, or for the support period if that is longer. Rather than writing it in one go, the realistic approach is to file the outputs
of the activities in this series (risk assessment, SBOM, vulnerability handling, update chain) under that table of contents as they
are produced.

## Penalties

Breaking the essential requirements or the manufacturer's obligations can cost up to €15 million or 2.5% of
worldwide annual turnover, whichever is higher. More practically, a market surveillance authority can order
a non-compliant product withdrawn or recalled.

Next: [part 3](/posts/security/robotics/robot-sec-3-cra-requirements/), the essential requirements in
engineering terms.
