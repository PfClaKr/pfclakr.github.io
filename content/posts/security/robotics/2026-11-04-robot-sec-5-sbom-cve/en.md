+++
title = "Robot cybersecurity 5: SBOMs and CVEs for a Debian image"
description = "Generating a CycloneDX SBOM from a robot's Debian root filesystem with syft in CI, feeding it to Dependency-Track for every release, and dealing with what comes back: upstream version matching versus Debian's backported fixes, kernel CVE volume, packages that shouldn't be in the image, and recording decisions as VEX."
tags = ["security", "robotics", "cra", "linux", "debian"]
date = 2026-11-04T20:00:00
+++

[Part 4](/posts/security/robotics/robot-sec-4-cra-vulnerabilities/) said that vulnerability handling under
the CRA starts with knowing what's inside the product. On a Debian-based robot that's a concrete question
with a concrete answer: the image's package database. This part follows that answer from the CI pipeline to
a list of findings someone can act on.

## Where the SBOM comes from

The image is built in CI (Packer, then a RAUC bundle, as in the
[image build series](/posts/architecture/os/image-build/image-3-gitlab-ci/)), and the SBOM is generated from
the same build output, never from a robot in the field. That way it describes exactly what was released,
and it can be regenerated for any tag.

syft is a good fit for an OS image: pointed at a directory, it reads `/var/lib/dpkg/status`, recognises the
distribution from `/etc/os-release`, and also picks up language packages (Python, Node, Go binaries) that
were installed outside apt. A job like this one turns the built root filesystem into a CycloneDX document
and hands it to Dependency-Track:

```yaml
sbom:
  stage: release
  needs: [build-image]
  rules:
    - if: $CI_COMMIT_TAG
  script:
    - mkdir -p rootfs && sudo mount -o loop,ro output/rootfs.ext4 rootfs
    - syft scan dir:rootfs --source-name robot-os --source-version "$CI_COMMIT_TAG"
        -o cyclonedx-json=sbom.cdx.json
    - sudo umount rootfs
    - curl --fail -X POST "$DT_URL/api/v1/bom" -H "X-Api-Key: $DT_API_KEY"
        -F "projectName=robot-os" -F "projectVersion=$CI_COMMIT_TAG"
        -F "autoCreate=true" -F "bom=@sbom.cdx.json"
  artifacts:
    paths: [sbom.cdx.json]
```

Each Debian package comes out as a component with a package URL that carries the Debian version and the
release, which is what makes accurate matching possible later:

```text
pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64&distro=debian-12
```

The SBOM file is also kept as a release artifact. It belongs in the CRA technical documentation for that
version, and it's what to hand a customer who asks.

### Formats and minimum content

SBOM formats have settled on two: the Linux Foundation's SPDX (standardised as ISO/IEC 5962) and OWASP's CycloneDX (standardised as
ECMA-424). SPDX started from licence compliance and CycloneDX from security analysis, and as each absorbed the other's features both
are now usable. Dependency-Track takes CycloneDX natively, which is why this post uses it.

More important than the format is what each component entry contains, and the minimum elements set out by the US NTIA are the usual
reference: supplier, component name, version, unique identifier, dependency relationships, SBOM author and timestamp. Of these, the
unique identifier decides the quality of vulnerability matching. For a Debian package, a purl such as
`pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64` tells the tool exactly which distribution build it is. With only a name and a
version, tools compare against upstream versions, miss the security patches Debian backported, and pour out false positives. There
is no detailed European specification yet for what a CRA SBOM must contain, so documents such as the German BSI's TR-03183-2 are
often used as a reference.

## What Dependency-Track does with it

Dependency-Track keeps one project version per release (`robot-os` 3.4.0, 3.4.1, …) and re-analyses all of
them continuously. That's the important part: a release that was clean on the day it shipped gets a new
finding the day a CVE is published against one of its packages, without anyone rebuilding anything. Its
dashboard then answers the question the CRA asks of a manufacturer: which of the versions in the field are
affected by what.

Two things make that answer meaningful rather than overwhelming.

The version in the field has to be known. With robots on sites without internet, nothing reports back
automatically, so the record of which release runs where comes from the deployments themselves: each Ansible
run that installs a bundle is the moment to note the site, the robot and the version. Without that record, a
finding on 3.2.0 can't be turned into a list of customers to call.

Old versions have to be retired. A project version that no robot runs any more should be marked inactive,
or its findings drown the ones that matter.

## Why the first report is noisy

The first time a Debian image goes through a vulnerability scanner, the number of findings is usually
alarming. Most of them come from four sources.

Upstream versions against Debian versions. Debian fixes security issues in stable by backporting the
patch, not by moving to the upstream version that contains it. `openssl 3.0.15-1~deb12u1` may well contain a
fix that upstream only shipped in a later 3.0.x release. A database that matches on upstream version ranges
and CPE names, like the NVD, will flag it anyway. The fix is to match Debian packages against data that
speaks Debian versions: Debian's own security tracker, which the OSV database republishes for the Debian
ecosystem. In Dependency-Track that means enabling the OSV source with the Debian ecosystem, and treating
CPE-based NVD matches on `deb` packages with suspicion.

Issues Debian decided not to fix in stable. The security tracker marks some issues as minor ("no-dsa",
"unimportant") or postponed. They're real CVEs against the package, but Debian's judgement is that they
don't warrant an update. Each one still needs a decision on the robot's side, and usually the decision is
the same as Debian's, written down.

The kernel. Since the Linux kernel project became its own CVE numbering authority in 2024, it publishes
a CVE for almost every fix that could have security relevance, dozens a week. A kernel package will always
carry a long list. The practical answer is to track the kernel by its update stream (the Debian kernel
updates, or the stable branch the image follows) and to triage by subsystem: a CVE in a filesystem or driver
the robot never loads isn't the same as one in the network stack.

Packages that shouldn't be there. Compilers, headers, documentation tools and debugging utilities that
were needed during the build or by a developer once. Every one of them adds findings and, more importantly,
attack surface. The best triage for these is `apt-get purge` in the image recipe; the SBOM makes them easy
to spot.

## Recording decisions

For everything that remains, the CRA expects a decision based on risk, and Dependency-Track gives each
finding an analysis state for it: *exploitable*, *in triage*, *not affected* (with a justification such as
"code not reachable" or "requires configuration"), *false positive*, or *resolved*. Those decisions are
attached to the component, carried across releases, and exportable as a CycloneDX VEX document, the standard
way to tell a customer "this CVE is in our SBOM, and here is why it doesn't affect the robot".

A release gate follows naturally: before a tag is shipped, no finding of high or critical severity may be
left untriaged. That's the closest thing to Annex I's "no known exploitable vulnerabilities" that can be
checked by a pipeline.

## A rhythm that holds

With the tooling in place, the work is a routine more than a project:

- on every release, the SBOM goes up and the gate runs;
- every week, new findings on the versions in the field are triaged, and the result decides whether the
  next security bundle can wait for its usual date;
- on every Debian point release and security update that touches the image, a security-only bundle is
  built from the release line in the field.

The SBOM and the scanner don't make a robot secure. What they do is turn "are we affected?" from a question
that takes a week of grepping into one that takes a minute, and that's what the CRA's deadlines need.

Next: [part 6](/posts/security/robotics/robot-sec-6-machinery/), the Machinery Regulation.
