+++
title = "Secure Boot 5: locking the data partition with the TPM"
description = "Handing a disk encryption key to the TPM on a machine where nobody can type a password: what the PCRs measure, which changes still unlock and which lock a key sealed to PCR 7, checked with QEMU and swtpm, and the questions to settle before adopting it."
tags = ["security", "linux", "secure-boot", "tpm", "luks"]
date = 2026-12-22T23:00:00
+++

The chain up to [part 4](/posts/security/secure-boot/secure-boot-4-dm-verity/) makes the machine run only our software. It does nothing
against someone who takes the disk out and plugs it into another computer. The root holds no secrets, so it can be read without harm, but
the data partition holds things like Wi-Fi passwords, certificate private keys and logs from the customer's site, and that person can not
only read them but also change them.

LUKS takes care of the encryption. The problem is the key. Nobody can type it each time, so it has to be somewhere in the machine, and if it
is on the disk, it gets stolen with the disk. The place to hand it to is the TPM.

All the results in this post come from QEMU and a software TPM (swtpm).

## PCRs: what has run so far

A TPM has registers called PCRs (Platform Configuration Registers). You can't write a value to them. You can only say "add this to the current
value and hash again", so the same value only comes out if everything since power-on happened again in the same order. During boot, each stage
records the hash of the next one in a PCR before running it.

| PCR | What is recorded |
|---|---|
| 0, 2 | Firmware code, Option ROMs |
| 4 | EFI executables such as the bootloader |
| 7 | The Secure Boot state: PK, KEK, db, dbx, and the certificate that allowed the image |
| 8 | Commands run by GRUB and the kernel command line |
| 9 | Files read by GRUB, the initrd |

This is a different job from Secure Boot. Secure Boot stops something from running when its signature is wrong; the TPM stops nothing and only
records. In exchange, you can hand it a secret with the condition "only release this when the PCRs have these values", which is called sealing.
For the GRUB from part 3 to record PCRs 8 and 9, add `tpm` to the `--modules` of `grub-mkstandalone`.

## Sealing

`systemd-cryptenroll`, which comes with systemd, does this in one line. It adds one more key slot to a LUKS2 volume, opened by the TPM.

```console
# systemd-cryptenroll --tpm2-device=auto --tpm2-pcrs=7 /dev/vdb
New TPM2 token enrolled as key slot 1.
# systemd-cryptenroll /dev/vdb
SLOT TYPE
   0 password
   1 tpm2
# cryptsetup open --token-only /dev/vdb data
#
```

A randomly generated key is encrypted by a key inside the TPM and stored in the LUKS header. To open the volume, the TPM checks the PCRs and then
decrypts it. The original password is still there in slot 0.

:::tip Putting it in an initramfs
The TPM libraries (`libtss2-esys`, `libtss2-rc`, `libtss2-mu`, `libtss2-tcti-device`) and
`cryptsetup/libcryptsetup-token-systemd-tpm2.so` are loaded at run time, so `ldd` doesn't list them. When one is missing, it can fail without any
message; `cryptsetup --debug` shows which file it was looking for.
:::

## Which PCRs to bind to

It might seem that binding to more PCRs is safer, but if a value changes with every normal update, the machine can't open its own data each time.
Changing one condition at a time gives this.

| What changed | PCR 4 | PCR 7 | Sealed to PCR 7 | Sealed to PCRs 4+7 |
|---|---|---|---|---|
| Nothing | Same | Same | Opens | Opens |
| GRUB updated to a new version (signed with the same key) | Changes | Same | Opens | Locked |
| One key added to db | Same | Changes | Locked | Locked |
| The same GRUB signed with another key in db | Same | Changes | Locked | Locked |
| Secure Boot turned off | Same | Changes | Locked | Locked |
| Disk moved to a machine with another TPM | Same | Same | Locked | Locked |

(In the 4+7 column, the last four rows follow from the PCR 7 results; everything else comes from actually booting.) When it is locked, you get this
message.

```text
Failed to unseal secret using TPM2: Operation not permitted
```

PCRs 8 and 9 change even more often. The command line contains the slot name and the root hash, so the values differ not only after an update but
even when just moving from A to B.

So for this kind of machine PCR 7 is the realistic choice, and it is also the default of systemd-cryptenroll. The condition means "Secure Boot is on,
the enrolled keys haven't changed, and what booted was signed with that key", so as long as you sign with the same key, it keeps opening after GRUB or
kernel updates.

## Where your own keys pay off

You may have heard that binding only to PCR 7 is weak. In a distribution's default setup, that is right. With Microsoft's key in db and a shim that
trusts everything the distribution signed, booting the same distribution's installer from USB can give the same PCR 7. The TPM could then release the
key to an attacker's USB stick as well.

With your own keys, things are different. The only thing that can boot is something we signed, that is the GRUB from part 3, and that GRUB only starts a
signed kernel and initrd and the root from part 4. In the end, a matching PCR 7 means that our software is running. This is also why it is natural to
add the TPM once the first four parts are in place. If you start with the TPM instead, you have a lock that opens for anyone.

For the same reason, old versions we signed also meet the condition. Bringing back an old GRUB or kernel with a vulnerability leaves PCR 7 unchanged. What
blocks that is not the TPM but dbx and key changes, covered in part 6.

## What the TPM can't prevent

- A running system: once booted, the data partition is open. An attacker who came in through a vulnerable service can simply read it.
- Bus sniffing: if the TPM is a separate chip on the board, the signals between it and the CPU can be observed. There is a well-known demonstration that
  extracts a BitLocker key in under a minute with a board costing a few dollars. Check whether the session used encrypts the traffic, or whether to use a
  firmware TPM (fTPM) inside the CPU. Adding a PIN is another way, but it doesn't suit a machine that has to start on its own.
- Failure: the TPM is attached to the motherboard, so replacing the board loses the key with it.

## A recovery key from day one

Because of that last item, a way to recover is not optional. Something that changes PCR 7 will happen one day, whether a motherboard replacement, a
firmware reset or an unexpected db change, and if there is only one way to open the data then, the data is lost.

```sh
systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/data
```

Keep the recovery key it prints in a safe place inside the company, together with the machine's serial number, and don't use the same value for every
machine. After that, remove the initial password slot with `--wipe-slot=password`. If a shared password used in the factory stays in slot 0, the TPM is
just decoration.

It is worth looking at it the other way round, too. If the data partition holds only settings and logs that can be refilled at any time, wiping it and
starting over may be simpler and safer than recovering it.

## What to decide before adopting it

These are the questions that need an answer before this goes into a real machine.

| Question | Why |
|---|---|
| Is the board's TPM a separate chip or an fTPM? | It changes how you deal with bus sniffing and motherboard replacement |
| Do firmware updates change PCR 7? | If the vendor touches the key lists, every machine locks itself |
| When is the key sealed? | It has to be after enrolling our own keys and rebooting. Before that, PCR 7 has another value |
| What does the machine do when it is locked? | Start with minimal functions and no data, or stop and call a technician |
| Who gets the recovery key out, and from where? | It has to be usable at the moment it is needed in the field |
| How are machines already in the field migrated? | Turning a plain data partition into an encrypted one needs its own procedure |

The third question is especially easy to miss. As we saw in part 2, `SecureBoot=0` still holds during the boot in which the keys are enrolled, so if you
seal right there, it won't open at the next boot.

By now there are quite a few keys: PK, KEK, db, the GPG key, the RAUC key, and a different recovery key for each machine. And as the table shows, the
moment you change the db key, the TPM locks. The last post, [part 6](/posts/security/secure-boot/secure-boot-6-key-management/), covers where to keep these
keys and in which order to change them.

## References

- [UAPI Group: Linux TPM PCR Registry](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- [systemd-cryptenroll manual](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html)
- [Hackaday: Beating BitLocker in 43 seconds](https://hackaday.com/2024/02/06/beating-bitlocker-in-43-seconds)
- [Dell: response to research on TPM bus sniffing](https://dell.com/support/kbdoc/en-ca/000222428/dell-response-to-tpm-interposer-bitlocker-research)
