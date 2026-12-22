+++
title = "Robot cybersecurity 10: securing the update chain"
description = "Following one security update from the CI pipeline to a robot's next boot: where the RAUC signing key lives, a PKI that allows rotation and revocation, verity bundles, a technician's laptop and Ansible as the transport, refusing downgrades, and the Secure Boot chain that makes the robot's own trust anchor trustworthy."
tags = ["security", "robotics", "linux", "rauc", "secure-boot"]
date = 2026-12-01T20:00:00
+++

Every regulation in this series ends up asking for the same thing: that the manufacturer can fix a robot in
the field, and that nobody else can change it. The CRA wants security updates and their secure distribution
([part 3](/posts/security/robotics/robot-sec-3-cra-requirements/), [part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)),
the Machinery Regulation wants safety software protected and its changes traceable
([part 6](/posts/security/robotics/robot-sec-6-machinery/)), EN 18031 has its secure update mechanism. This
last part follows one update through the whole chain and looks at each link.

## The chain

```mermaid
flowchart TB
  ci["GitLab CI<br>build image, bundle"] --> sign["Sign<br>RAUC key"]
  sign --> reg["Package registry"]
  reg --> laptop["Technician laptop"]
  laptop -->|"Ansible over SSH"| robot["Robot: rauc install<br>verify, write inactive slot"]
  robot --> boot["GRUB A/B<br>boot count, mark good"]
```

The parts were described before: the image built by Packer and released from GitLab CI
([image build series](/posts/architecture/os/image-build/image-3-gitlab-ci/)), RAUC verifying and installing
bundles ([RAUC](/posts/architecture/os/ota-update/rauc/)), and GRUB choosing between slots with a boot counter
([GRUB A/B](/posts/unix/boot/grub-ab/)). The question here is different: at each step, what would an attacker
need in order to get their own code onto the robot?

## Link 1: the signing key

The bundle's signature is the whole security of the chain. Whoever holds the key can make a bundle every robot
will install. Today the key is a protected File variable in GitLab CI: only pipelines on protected tags see it.
That's a reasonable start, and its limits are clear: anyone who can change the pipeline definition on a
protected branch, or a compromised runner, can read it.

Improvements, roughly in order of effort:

- separate keys for development and release. Development bundles are signed with a key whose certificate
  is never in a production robot's keyring, so a leaked developer key can't touch the field;
- a dedicated signing step on a runner that does nothing else, so the key isn't exposed to every job of
  the pipeline;
- a key that can't be copied: RAUC can sign through PKCS#11, so the private key can live in an HSM or a
  hardware token, and signing becomes an operation rather than a file.

## Link 2: a PKI instead of one certificate

If robots trust exactly the certificate that signs bundles, replacing that certificate means updating every
robot's keyring first, which is itself an update. A small PKI avoids the trap:

- the robots' keyring holds a root CA certificate, kept offline;
- bundles are signed with a signing certificate issued by an intermediate CA, with a limited lifetime;
- rotating the signing certificate is then invisible to the robots, and a compromised one can be revoked:
  RAUC can check a certificate revocation list kept with the keyring.

The RAUC configuration on the robot ends up short:

```ini
[system]
compatible=robot-x86
bootloader=grub
bundle-formats=-plain

[keyring]
path=/usr/lib/rauc/ca.cert.pem
check-crl=true
```

`bundle-formats=-plain` refuses the old bundle format. The `verity` format that replaces it carries a dm-verity
hash tree, so the payload is checked block by block as it's read, not only once at the start, which matters
when a bundle is read from a slow or untrusted medium. If bundles ever contain something confidential, the
`crypt` format adds encryption on top, to the robots' own keys.

## Link 3: the laptop and Ansible

Updates reach sites without internet on a technician's laptop, deployed through Ansible. The signature makes
the transport irrelevant for integrity: a bundle tampered with on the laptop, or on a USB key on the way,
fails verification on the robot. Nobody needs to trust the laptop for that.

The laptop matters for a different reason: Ansible reaches the robot over SSH with enough privileges to run
`rauc install`, and usually more. A compromised laptop can't forge a bundle, but it can use that access
directly. That's why the technician access path was treated as the robot's most powerful interface in
[part 3](/posts/security/robotics/robot-sec-3-cra-requirements/): keys per technician, not exposed on the site
network, and, where deployment is the only routine task, an account that can do little else.

## Link 4: refusing downgrades

A signed bundle is not necessarily a good bundle. An old release, properly signed, with a vulnerability since
fixed, will verify perfectly. RAUC checks that the bundle is meant for this kind of system (the `compatible`
string) but doesn't compare versions by itself, so anti-rollback is a decision for the manufacturer. A
pre-install handler along these lines refuses anything older than what's running:

```sh
#!/bin/sh
# /usr/lib/rauc/pre-install
. /usr/lib/os-release                       # IMAGE_VERSION of the running slot
if ! dpkg --compare-versions "$RAUC_MF_VERSION" ge "$IMAGE_VERSION"; then
    echo "refusing downgrade from $IMAGE_VERSION to $RAUC_MF_VERSION" >&2
    exit 1
fi
```

A real downgrade path is still needed for the day a release turns out to be broken; it should require an
explicit, logged decision, not just an older file. RAUC's `prevent-late-fallback` option covers the
neighbouring case: once a new slot has been marked good, the system no longer falls back to the old one.

## Link 5: the robot's own trust anchor

Everything so far rests on one assumption: that the keyring and the code checking bundles on the robot are
the ones the manufacturer shipped. With a read-only root but no verified boot, that holds against accidents,
not against someone with root or the disk in hand. They can replace the keyring, the `rauc` binary or the
bootloader, and every later update will be judged by their rules.

A verified boot chain closes that loop, and the
[Secure Boot series](/posts/security/secure-boot/secure-boot-1-chain/) goes through how each piece is built:

- UEFI Secure Boot with the manufacturer's own keys (its own PK, KEK and db enrolled in the firmware), so
  the firmware only starts a bootloader the manufacturer signed;
- a signed GRUB that verifies what it loads. Its configuration should be built into the signed image rather
  than read from the ESP, since the ESP isn't signed. The `grubenv` slot selection and boot counter can stay
  writable: the worst they can do is choose between two signed slots;
- a signed kernel whose command line carries the dm-verity root hash of its slot, so the root
  filesystem, keyring included, is verified block by block as it's read;
- optionally, the TPM to seal the data partition's key to that measured state, so the disk taken out of
  the robot is unreadable.

Once that's in place, the chain is closed in both directions: the robot only installs bundles the manufacturer
signed, and only boots software that will keep enforcing that rule.

## When a key leaks

A procedure for the day a key leaks is worth settling while designing the chain, because on the day itself there is little time to
decide.

1. Establish the scope: first decide which key leaked. A signing certificate's key, the intermediate CA that issued it, or the root
   each lead to very different work.
2. A signing certificate leaked: revoke it with the intermediate CA and ship the updated CRL with the next bundle. Bundles signed with
   a new signing certificate install without any change to the robot's keyring.
3. The intermediate CA leaked: revoke it with the root and issue a new intermediate. This is one of the rare days the offline root
   comes out, so decide in advance how it is brought out and who witnesses it.
4. The root leaked: the robot's very basis of trust is gone, so a keyring with a new root has to ship in a bundle still signed under
   the old root. An attacker can do the same, which makes it a race, and on robots with verified boot the boot chain keys change too.
5. Record and notify: check whether any bundle signed with that key was not made by the manufacturer, and if needed follow the
   reporting procedure from [part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/).

One caveat with keeping the CRL on the robot is that a robot without internet does not learn of a revocation until its next update.
On a day when a leak is suspected, a small update carrying only the CRL is worth considering. A CRL also has a validity period, and on
a robot with `check-crl=true` an expired CRL left in place can make verification fail, so the CRL refresh cycle is worth setting
together with the release cycle.

## Link 6: the record

The last link isn't a protection but a memory. RAUC keeps the install history and slot status on the robot,
and each Ansible deployment knows the site, the robot and the version it installed. Collected at each visit,
those records are the field inventory Dependency-Track needs to say which customers a new CVE affects
([part 5](/posts/security/robotics/robot-sec-5-sbom-cve/)), and the five-year tracing log of safety software
versions the Machinery Regulation asks for. The boot counter and "mark good" step at the end of the chain make
sure the update that did all this doesn't take the robot down with it: a bundle that doesn't boot rolls itself
back.

## Where the series leaves the robot

Ten parts later, the robot from [part 1](/posts/security/robotics/robot-sec-1-map/) has a clear list. Already
in place: a read-only A/B system, signed updates, an SBOM and continuous vulnerability tracking, a firewall,
sandboxed services, the Secure Boot chain, and safety functions that don't depend on Linux. Next: unique passwords and personal
accounts, AppArmor profiles, a PKI behind the signing key, and anti-rollback. The regulations' dates decide the order; most of the work was worth doing anyway.
