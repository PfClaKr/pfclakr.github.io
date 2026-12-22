+++
title = "Secure Boot 1: what the firmware checks before it lets you boot"
description = "The UEFI Secure Boot chain of trust, followed through the signatures of real binaries: whose keys PK, KEK, db and dbx are and what each one decides, why distributions put shim in the middle, and what this chain does and does not protect."
tags = ["security", "linux", "secure-boot", "uefi"]
date = 2026-12-21T20:00:00
+++

In the [post on the update chain](/posts/security/robotics/robot-sec-10-update-chain/), the last link was the robot
itself. However carefully you check a bundle's signature, it means nothing if someone can replace the disk that holds
the checking program and its keyring. To prevent that, the question "is what we are about to run something we made?"
has to be asked from the moment the power comes on. On x86, the first to ask it is UEFI Secure Boot.

This series goes through Secure Boot in six parts: the principle, enrolling your own keys, a signed GRUB and kernel,
dm-verity, the TPM, and key management. This first part is less about typing commands and more about seeing how the
chain holds together. All the output shown here really came from Ubuntu 24.04 packages and from OVMF, the UEFI firmware
for QEMU.

## The signature is inside the file

As we saw in [boot part 1](/posts/unix/boot/boot-1-firmware/), a UEFI bootloader is a PE/COFF executable sitting on the
ESP. A Secure Boot signature is not a separate file: it is attached to the end of that executable, and the certificate
table entry in the header points to it. So you can look at it directly with `sbverify`.

```console
$ sbverify --list shimx64.efi.signed.latest
signature 1
image signature issuers:
 - /C=US/ST=Washington/L=Redmond/O=Microsoft Corporation/CN=Microsoft Corporation UEFI CA 2011
image signature certificates:
 - subject: /C=US/.../CN=Microsoft Windows UEFI Driver Publisher
   issuer:  /C=US/.../CN=Microsoft Corporation UEFI CA 2011
```

What gets signed is not the hash of the whole file but its Authenticode hash. It is computed without the parts that
necessarily change when a signature is added: the checksum in the header, the certificate table entry, and the
certificates themselves. As a result, the same binary has the same hash before and after signing, whoever signs it. It
looks like a detail, but it matters later when we get to revocation lists.

## Four variables

The firmware judges signatures using four UEFI variables stored in NVRAM.

| Variable | Name | Contains | To change it |
|---|---|---|---|
| `PK` | Platform Key | The owner of this machine. Only one | A signature from the current PK |
| `KEK` | Key Exchange Key | The keys allowed to update db and dbx | A signature from the PK |
| `db` | Allow list | Certificates and hashes allowed to run | A signature from a KEK (or the PK) |
| `dbx` | Deny list | Certificates and hashes forbidden to run | A signature from a KEK (or the PK) |

There are four because they have different roles. Only db and dbx are used while booting; PK and KEK decide who may edit
those lists. On a PC, the PK usually belongs to the hardware vendor and the KEK to the vendor and Microsoft, which lets
Microsoft update the deny list without going through each vendor.

These rules only apply once a PK is enrolled. With an empty PK the firmware is in Setup Mode, and anyone can write keys.
The moment a PK is written it switches to User Mode, and from then on it only accepts signed updates. We will watch this
transition happen in part 2.

To make this less abstract, let's open an OVMF variable file that contains Microsoft's keys, like an ordinary PC.

```console
$ virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.ms.fd -p -v
name=PK
    subject CN=Ubuntu OVMF Secure Boot (PK/KEK key)
name=KEK
    subject CN=Ubuntu OVMF Secure Boot (PK/KEK key)
    subject CN=Microsoft Corporation KEK CA 2011
    subject CN=Microsoft Corporation KEK 2K CA 2023
name=db
    subject CN=Microsoft Windows Production PCA 2011
    subject CN=Microsoft Corporation UEFI CA 2011
    subject CN=Microsoft UEFI CA 2023
    subject CN=Microsoft Option ROM UEFI CA 2023
    subject CN=Windows UEFI CA 2023
```

(Only the subject lines of those variables are kept, for readability.) The certificates in db have different purposes.
Those with Windows in their name are for the Windows bootloader, and the UEFI CA ones are what Microsoft uses to sign
other companies' binaries. Linux's shim falls in that second group.

## The order of the decision

When the firmware is handed an executable, it decides in this order.

```mermaid
flowchart TD
    A[EFI executable] --> B{Hash or certificate<br/>in dbx?}
    B -- yes --> X[Refused]
    B -- no --> C{Hash in db, or signature<br/>leading to a db certificate?}
    C -- no --> X
    C -- yes --> R[Runs]
```

dbx always wins over db. Even with a valid signature, a file on the deny list does not run, because this is the only way
to take back a binary that was signed and shipped before a vulnerability was found in it.

To see whether the content is really checked, flip a single bit in the code section of the shim file above and boot it:

```text
BdsDxe: loading Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

A file with no signature at all gives exactly the same `Access Denied`. From the firmware's point of view, both are
simply files it has no reason to allow.

## Why shim is needed

If db only contains Microsoft's keys, a Linux distribution would need a Microsoft signature for every GRUB or kernel
update. You can't ship security updates that way, so distributions only send Microsoft shim, a small program that almost
never changes. The distribution's own certificate is embedded in shim, and from there shim takes over the checking with
the distribution's key. Extracted from Ubuntu's shim, that certificate is:

```console
$ openssl x509 -inform DER -in vendor.der -noout -subject
subject=C = GB, ST = Isle of Man, L = Douglas, O = Canonical Ltd., CN = Canonical Ltd. Master Certificate Authority
```

This is exactly the issuer of the signatures on GRUB and the kernel. Put together, the chain looks like this:

| What runs | Signed by | Checked by | Against |
|---|---|---|---|
| `shimx64.efi` | Microsoft UEFI CA | The firmware | `db`, `dbx` |
| `grubx64.efi` | Canonical | shim | The certificate embedded in shim, MOK, `db` |
| `vmlinuz` | Canonical | GRUB asks shim | Same as above |
| Kernel modules | The kernel build key, or a MOK | The kernel | The kernel keyrings |

If you put an unsigned GRUB behind shim, it is shim that refuses it this time, not the firmware. The firmware log says
shim started normally, and the screen shows an error box drawn by shim. When you debug a boot problem, this tells you
which stage said no.

```text
                    ERROR
Verification failed: (0x1A) Security Violation
```

The MOK (Machine Owner Key) in the table is an allow list managed by shim itself. It lets users add their own key without
touching the firmware's db, and it is the key used to sign modules built locally with DKMS. You request it with
`mokutil --import`, and it is only enrolled after someone approves it on the MokManager screen at the next boot, so that
a person who gained root remotely can't add a key alone.

## Once the kernel is running

Verifying the kernel is not the end of it. If root can load an unsigned module or modify kernel memory through
`/dev/mem`, a verified kernel quickly becomes an unverified one. So the kernels of distributions like Ubuntu and Debian
put themselves in lockdown when Secure Boot is on.

```console
$ dmesg | grep -i 'secure boot'
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
$ cat /sys/kernel/security/lockdown
none [integrity] confidentiality
$ insmod unsigned.ko
insmod: can't insert 'unsigned.ko': Key was rejected by service
```

:::note If you build your own kernel
Detecting Secure Boot and turning lockdown on automatically is a distribution patch; the mainline kernel doesn't do it.
In Ubuntu's kernel configuration the switch is `CONFIG_LOCK_DOWN_IN_SECURE_BOOT=y`. If you build a mainline kernel, turn
it on with `lockdown=integrity` on the command line.
:::

## Revocation is harder than it looks

BootHole (CVE-2020-10713), published in 2020, was a buffer overflow in the GRUB code that reads `grub.cfg`. Since
`grub.cfg` is not signed, anyone able to write to the ESP could run code of their choice through a properly signed GRUB.
Shipping a fixed GRUB was not enough, because an attacker could bring back the old vulnerable version, whose signature
was still valid.

So the old binaries had to go into dbx, and with one hash per version per distribution, this single incident added about
150 of them. dbx lives in NVRAM, where there are only a few tens of KB, so this could not go on. What came out of it in
shim is SBAT: each binary carries the names of its components with a generation number, and a rule such as "grub must be
at least generation N" blocks all the older versions at once with a single number.

```console
$ objcopy -O binary --only-section=.sbat grubx64.efi.signed sbat.csv && head -3 sbat.csv
sbat,1,SBAT Version,sbat,1,https://github.com/rhboot/shim/blob/main/SBAT.md
grub,5,Free Software Foundation,grub,2.12,https://www.gnu.org/software/grub/
grub.ubuntu,2,Ubuntu,grub2,2.12-1ubuntu7.3,https://www.ubuntu.com/
```

Keep in mind that SBAT is checked by shim, not by the firmware. If you drop shim and sign the bootloader directly with
your own key, you lose this revocation mechanism too, and blocking old versions becomes your job, through dbx or a key
change.

## The 2011 certificates have expired

Microsoft's 2011 certificates expired in 2026: the KEK CA 2011 on 24 June, the UEFI CA 2011 on 27 June, and the Windows
Production PCA 2011 on 19 October. This doesn't mean machines stopped booting on those days, because firmware generally
doesn't look at certificate expiry dates at boot. The shim above is signed only with the 2011 CA, and in December, after
the expiry, it still booted in OVMF all the way to GRUB.

What changes is the binaries to come. New versions of shim can only be signed with the 2023 key, so an old machine
without the 2023 certificate in its db will one day refuse a new shim, and conversely a new machine that only has the
2023 certificate refuses old shims. For a product with a long life, it is worth checking what is in db.

```sh
mokutil --db | grep -E 'Subject:|Not After'
```

## What it protects and what it doesn't

| Situation | With Secure Boot alone |
|---|---|
| Replacing the bootloader on the ESP | Blocked |
| Booting an unsigned kernel | Blocked |
| Booting an unsigned OS from USB | Blocked |
| Booting a distribution's normal installer from USB | Not blocked. With Microsoft's key in db, it is validly signed too |
| Changing the command line by editing `grub.cfg`, or changing the initrd | Not blocked. In a distribution setup they are not signed |
| Modifying files in the root filesystem | Not blocked |
| Taking the disk out and reading it | Not blocked. Encryption is a separate matter |
| A vulnerability in a running service | Not blocked |

The two lines in the middle matter most when you build a product. The default setup of a distribution is designed to
install on any hardware, so it trusts everything Microsoft signed and everything the distribution signed. That is a
sensible choice for a laptop, but far too wide for a robot or a kiosk that should only ever run one image. If someone
holding the disk can boot an Ubuntu installer from USB and modify the root partition, having Secure Boot turned on
doesn't help much.

The rest of the series narrows this gap from two sides. One is to take other people's keys out of db and leave only your
own, which narrows whose signature you trust. The other is to bring the initrd, the command line and the root filesystem
under the signature, which widens how much is checked. [Part 2](/posts/security/secure-boot/secure-boot-2-own-keys/)
starts with the first one, creating and enrolling keys inside QEMU.

## References

- [UEFI Specification: Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Red Hat: 2026 Secure Boot certificate changes](https://access.redhat.com/node/7128933)
- [Debian Wiki: SecureBoot/CAChanges](https://wiki.debian.org/SecureBoot/CAChanges)
- [LWN: expiry of the 2011 UEFI CA](https://lwn.net/Articles/1079808/)
- [Ubuntu: BootHole](https://ubuntu.com/security/vulnerabilities/boothole)
- [Oracle: CVE-2020-10713 (BootHole)](https://blogs.oracle.com/linux/post/an-inside-look-at-cve-2020-10713-aka-the-grub2-boothole)
- [shim: SBAT](https://github.com/rhboot/shim/blob/main/SBAT.md)
