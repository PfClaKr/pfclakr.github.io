+++
title = "Robot cybersecurity 4: the CRA's vulnerability handling and reporting"
description = "The eight vulnerability-handling requirements of the CRA's Annex I, Part II as a process a robot maker can run, and the Article 14 reporting clock that has been ticking since 11 September 2026: what counts as actively exploited, who gets told within 24 hours, and how security updates reach robots on sites without internet."
tags = ["security", "robotics", "regulation", "cra"]
date = 2026-10-30T20:00:00
+++

[Part 3](/posts/security/robotics/robot-sec-3-cra-requirements/) was about what the robot must be when it
leaves the factory. This part is about what the manufacturer must keep doing afterwards, for the whole
support period: finding vulnerabilities, fixing them, telling people, and, since 11 September 2026,
reporting some of them to the authorities within hours.

## Annex I, Part II as a process

Part II lists eight requirements. Read one after another they look like separate duties; put in order, they
describe a loop:

| Part II | Requirement | In the loop |
|---|---|---|
| (1) | Identify and document components and vulnerabilities, including an SBOM covering at least top-level dependencies | **Know what's inside** |
| (2) | Address and remediate vulnerabilities without delay; security updates separate from feature updates where technically feasible | **Fix** |
| (3) | Test and review security regularly | **Find** |
| (4) | Once a fix is available, publicly disclose fixed vulnerabilities: description, affected products, impact, severity, remediation | **Tell** |
| (5) | Have and enforce a coordinated vulnerability disclosure policy | **Receive** |
| (6) | Make it easy to share information about vulnerabilities, including a contact address | **Receive** |
| (7) | Distribute updates securely | **Deliver** |
| (8) | Disseminate security updates without delay and free of charge, with advisory messages | **Deliver** |

```mermaid
flowchart TB
  recv["Receive<br>reports, CVE feeds"] --> triage["Triage<br>affected? exploitable?"]
  triage -->|not affected| vex["Record why<br>(VEX)"]
  triage -->|affected| fix["Fix<br>security-only bundle"]
  fix --> tell["Advisory<br>customers, public"]
  tell --> deliver["Deliver<br>to each site"]
  deliver --> recv
```

## Know what's inside: the SBOM

Everything else depends on step (1). A robot image built from Debian contains around a thousand packages
before any of the manufacturer's own software goes in, and a vulnerability feed is useless if you can't tell
which of its entries apply to you.

On the robots I work on, the SBOM is generated in the CI pipeline that builds the image: syft reads the
built root filesystem and writes a CycloneDX document, which is uploaded to Dependency-Track for every
release. Dependency-Track keeps one project version per release, matches its components against
vulnerability databases continuously, and raises a finding when a new CVE lands on a package that's already
in the field. [Part 5](/posts/security/robotics/robot-sec-5-sbom-cve/) goes into how that's set up for a
Debian image and where it gets noisy.

The CRA asks for the SBOM to be kept in the technical documentation, not published. Customers will ask for
it anyway, and handing it over is usually a matter of contract.

## Receive: a door for reporters

Points (5) and (6) are about the people outside the company who find problems: researchers, customers'
security teams, integrators. They need a place to write to and a promise about what happens next:

- a security contact that's easy to find: a `security@` address, and a `security.txt` file under
  `/.well-known/` on the company website (RFC 9116), pointing to it and to the policy;
- a disclosure policy that says how reports are acknowledged, how long a fix is expected to take, and
  when the reporter may publish;
- someone who actually reads the mailbox, which sounds obvious and is where most programmes fail.

The manufacturer's own discoveries count too, and so do vulnerabilities in other people's code: when the
manufacturer finds one in an integrated component, open source included, it must report it to whoever
maintains that component.

## Triage: affected, exploitable, urgent

Most findings an SBOM scanner raises don't need a fix on the robot: the vulnerable function isn't used, the
service isn't running, or the package is only there as a build dependency. The CRA doesn't ask to patch
everything; it asks to address vulnerabilities based on the risk they pose. The work is to decide, for each
finding, and to write the decision down:

- not affected, with the reason (VEX statements are the standard way to record this, and Dependency-Track
  can hold them per finding);
- affected, low urgency: fixed in the next security bundle;
- affected and exploitable from the network the robot sits on: a fix now, and the reporting question
  below.

For a robot with only a local web HMI and a technician access path, "exploitable from the site network"
narrows things a lot, which is exactly why [part 3](/posts/security/robotics/robot-sec-3-cra-requirements/)
spent time on what listens where.

## Fix and deliver: security bundles, carried to the site

Point (2) asks for security updates to be separate from feature updates where technically feasible. On an
image-based system that means a release line that only takes security fixes: the same image as the release
in the field, with updated Debian packages and patched components, and no new features that would need
re-validation on site. It's the difference between a customer accepting an update next week and scheduling
it for the next maintenance window in six months.

Point (8) asks for updates to be disseminated without delay and free of charge. On sites without internet,
"disseminated" ends at a technician: the signed RAUC bundle is carried to the site and deployed through
Ansible. That makes the delivery time a scheduling question, and the advisory more important: for a serious
issue, the customer should know before the technician arrives, with any mitigation they can apply
themselves in the meantime, such as blocking a port at the network level.

## Tell: advisories

Once a fix exists, point (4) asks for the fixed vulnerability to be disclosed publicly, with enough detail to
judge it: what's affected, the impact and severity, and what to do. Publication can be delayed when
disclosing would create more risk than it removes, for example while most robots are still unpatched. The
usual vehicle is a security advisory on the website, with a machine-readable version in CSAF for customers
who process them automatically.

## Who assigns CVE numbers

Security advisories usually point at vulnerabilities by CVE number, and those numbers are not picked by anyone: they are issued by
organisations called CNAs (CVE Numbering Authorities), each within its own scope. Large software vendors, Linux distributions and
national CERTs are CNAs, and anything outside a CNA's scope goes to a parent organisation or the CNA of last resort (MITRE).

A robot maker can get numbers for its own product's vulnerabilities in two ways: become a CNA for its own products, or ask an
existing CNA. With a handful of vulnerabilities a year, asking is the realistic option, and going through a coordinator that also
coordinates the disclosure date settles the number and the timing together.

Vulnerabilities from Debian packages already have numbers from upstream or Debian, so the maker's advisory cites that CVE and adds
"which robot versions are affected and which bundle fixes it". New numbers are needed only for code the manufacturer wrote itself,
such as the HMI or the management software. For reference, ENISA is registered as a CNA too, and runs the European Vulnerability
Database (EUVD) under NIS2.

## Article 14: the reporting clock

Since 11 September 2026, two kinds of event have to be reported, for every product in scope, including
robots sold years ago:

- an actively exploited vulnerability: there's reliable evidence that someone has exploited it without
  the owner's permission. A CVE in the SBOM report isn't one; a CVE that the vendor or a public catalogue
  says is being used in attacks, or one seen exploited on a customer's robot, is;
- a severe incident affecting the product's security: one that hurts its ability to protect data or
  functions, or that leads to malicious code being introduced or run on it.

| When | Vulnerability | Severe incident |
|---|---|---|
| 24 h after becoming aware | Early warning | Early warning, and whether it looks malicious |
| 72 h | Notification: the product, the nature of the exploit, measures taken, measures users can take | Notification with the same kind of detail |
| Then | Final report within 14 days after a fix or mitigation is available | Final report within one month |

The reports go through ENISA's single reporting platform, to the CSIRT of the member state where the
manufacturer has its main establishment and to ENISA at the same time. The users affected must be told as
well, with the mitigations they can apply. A 24-hour clock that starts on a Friday evening doesn't leave
room to work out who files the report; that's a short internal procedure to write before it's needed: who
decides that something is "actively exploited", who has access to the platform, and who calls the customers.

Next: [part 5](/posts/security/robotics/robot-sec-5-sbom-cve/), SBOMs and CVEs for a Debian image.
