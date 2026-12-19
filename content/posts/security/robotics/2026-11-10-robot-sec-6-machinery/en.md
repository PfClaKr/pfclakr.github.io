+++
title = "Robot cybersecurity 6: the Machinery Regulation, where safety meets security"
description = "What Annex III 1.1.9 and 1.2.1 of the Machinery Regulation ask from 20 January 2027, read on a mobile robot whose safety functions run in a separate safety PLC with safety laser scanners: what a compromised Linux computer must not be able to do, protecting safety configuration, and keeping evidence of interventions for five years."
tags = ["security", "robotics", "regulation", "safety"]
date = 2026-11-10T20:00:00
+++

The CRA ([parts 2 to 5](/posts/security/robotics/robot-sec-2-cra-scope/)) looks at a robot as a computer
that must resist attacks. The Machinery Regulation, Regulation (EU) 2023/1230, looks at it as a machine that
must not hurt anyone, and from 20 January 2027 it says, for the first time, that an attack is one of the ways
a machine can end up hurting someone. This part reads its two cybersecurity requirements on a robot with a
classic safety architecture.

## The architecture

On the robots I work on, safety doesn't run on Linux. The safety functions (protective fields around the
robot, speed monitoring, emergency stop) live in a separate safety PLC wired to safety laser scanners and
encoders, and both are configured with their vendors' tools. The Linux computer navigates: it plans paths,
talks to the customer's systems and the HMI, and sends the safety PLC requests such as which protective
field set to use for the current speed and direction.

```mermaid
flowchart TB
  nav["Navigation computer<br>Debian, HMI, Wi-Fi"] -->|requests: field set, speed| plc["Safety PLC"]
  scan["Safety laser scanners"] --> plc
  enc["Encoders"] --> plc
  plc -->|safe stop, speed limit| drive["Drives and brakes"]
  tool["Vendor configuration tool"] -.->|password, maintenance only| plc
  tool -.-> scan
```

This split is good for safety and turns out to be good for security too, because it gives a clear question
to ask: if the Linux computer is completely compromised, what can it make the robot do?

## What the Regulation asks

Two essential health and safety requirements in Annex III mention protection against attacks.

1.1.9, protection against corruption. Connecting another device to the machine, directly or remotely,
must not lead to a hazardous situation. Hardware components that transmit signals or data relevant to safety
must be protected against accidental or intentional corruption. Software and data critical for the machine's
conformity must be identified and protected likewise, the installed version of safety-relevant software
must be identifiable, and the machine must collect evidence of legitimate or illegitimate interventions in
that software or its configuration.

1.2.1, safety and reliability of control systems. Among the older points, control systems must now
withstand reasonably foreseeable malicious attempts by third parties that lead to a hazardous situation,
and must keep a tracing log of interventions and of the versions of safety software uploaded after the
machine was placed on the market, available for five years after each upload.

The scope is narrower than the CRA's: the Regulation only cares about attacks that can create a hazard. It is
also stricter where it applies, because safety is what the machine's CE marking was always about.

## A compromised navigation computer

Starting from the worst case for the Linux side makes the requirements concrete. Assume an attacker has root
on the navigation computer. The safety design should make sure they still can't:

- change the safety configuration: protective fields, speed limits and the safety PLC's program must not
  be writable from the navigation computer. In practice the configuration interfaces of the PLC and scanners
  are protected by their own passwords and are not reachable from the networks the Linux computer is on,
  outside a maintenance session;
- make an unsafe request succeed: the navigation computer asks for a field set; the safety PLC decides
  whether that request is consistent with what it measures itself (speed from the encoders, direction), and
  falls back to the most protective field or a stop when it isn't;
- hide what it did: interventions are recorded on the safety side, not only in a Linux log that root
  could edit.

None of this is new to safety engineers: it's the same reasoning used against a faulty navigation
computer, applied to a malicious one. What 1.2.1(a) adds is that the reasoning must be documented with
attackers in mind, and that "the navigation computer would never send that" isn't an argument any more.

## Connecting a device

The first sentence of 1.1.9 is about connections: plugging something into the robot, or connecting to it
remotely, must not create a hazard. For a mobile robot the connections are known:

- the maintenance port where a technician plugs a laptop, through which Ansible deploys
  ([part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/));
- the Wi-Fi link to the customer's network;
- USB ports on the computer;
- the configuration interfaces of the safety devices.

For each, the safety analysis should say what can be done through it and what prevents it from creating a
hazard: authentication, a key switch or enabling device for maintenance modes that allow motion, or the
simple fact that the safety PLC stays in charge whatever arrives on that link.

## Identify, protect, prove

The second half of 1.1.9 and 1.2.1(f) are about knowing what's installed and being able to prove who changed
it. On a robot like this, that's three records:

- The safety configuration: the safety PLC program and scanner configurations each have a version and a
  checksum. The checksums expected for a given release belong in the technical file, and showing the
  current ones on the HMI makes a silent change visible.
- The software on the Linux side that the safety case relies on. Most of the navigation software isn't
  safety software; some data might be, for example parameters that select field sets. Whatever the risk
  assessment classes as critical for compliance should be identified by version, and its installs logged:
  RAUC's install history, together with the Ansible deployment record, already says what was installed and
  when.
- Who did it. A tracing log is only evidence if it names someone. Shared passwords on the safety
  configuration tools and the HMI make that impossible, which is the same conclusion
  [part 3](/posts/security/robotics/robot-sec-3-cra-requirements/) reached from the CRA side.

Those records must survive for five years after each upload of safety software. A log rotated after a month
on the robot's disk doesn't qualify; copying the intervention log off the robot at each maintenance visit,
alongside the deployment record, does.

## Who does the conformity assessment

Under the Machinery Regulation too, most machinery is assessed by the manufacturer itself (internal control). A third-party notified
body is mandatory only for the high-risk machinery listed in Annex I, and what stands out in the new regulation is that this list now
includes safety components and machinery whose safety functions rely on self-evolving behaviour such as machine learning.

For a mobile robot this distinction follows straight from design choices. A safety function that stops for people, built from
components with fixed behaviour such as a certified safety laser scanner and a safety PLC, stays off that list; let a trained model
make the same decision and a notified body becomes necessary. That is why many manufacturers use cameras and models for navigation
and efficiency, and keep the safety function on a separate path that does not learn.

That structure helps cybersecurity as well. With the safety path separate from the Linux navigation computer, it is easy to show, as
above, that the safety function survives a compromised navigation computer.

## Standards and timing

The harmonised standard for these requirements is being written: prEN 50742, "Safety of machinery —
Protection against corruption", went through its public enquiry in spring 2026 and isn't cited yet. Until it
is, ISO/TR 22100-4 (guidance on IT security aspects for machinery manufacturers) and IEC 62443
([part 8](/posts/security/robotics/robot-sec-8-iec-62443/)) are the usual references, next to ISO 3691-4 for
the safety of driverless industrial trucks itself.

The requirements apply to machines placed on the market from 20 January 2027. Industry associations have
asked to push 1.1.9 and 1.2.1(f) back to December 2027, to line up with the CRA; at the time of writing that
hasn't happened. Robots already in the field stay under the Machinery Directive they were certified to,
unless they're substantially modified.

Next: [part 7](/posts/security/robotics/robot-sec-7-red/), the RED delegated act and EN 18031.
