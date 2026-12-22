+++
title = "Secure Boot 6: storing, rotating and revoking the keys"
description = "The last part of the series: what each key in a Secure Boot chain does and where to keep it, signing without taking the private key out of an HSM, rotating the db key with dual signatures and the trap waiting in dbx, and how TPM sealing and ESP updates fit in with A/B updates."
tags = ["security", "linux", "secure-boot", "pki", "ota"]
date = 2026-12-22T23:30:00
+++

With [part 5](/posts/security/secure-boot/secure-boot-5-tpm/), the chain now runs from power-on to the data partition. You build it once, but it has to hold for
the years the product spends in the field. In that time, the people who handled the keys leave, certificates expire, and perhaps a key leaks. This last post is
about changing keys when that happens, without bricking the machines.

## Which keys there are

| Key | Signs | Used | If lost | If leaked |
|---|---|---|---|---|
| PK | Changes to KEK | Almost never | KEK can only be changed with physical access | The attacker can replace the whole key structure |
| KEK | Changes to db and dbx | Only to rotate or revoke | db can't be changed remotely | The attacker adds their own key to db |
| db | GRUB, the kernel | Every release | No new bootloader or kernel can ship | The attacker's bootloader runs |
| GPG | `slot.cfg`, kernel, initrd | Every release | A new GRUB must ship to change the key | The attacker's initrd runs |
| RAUC | Bundles | Every release | No updates can ship | The attacker's bundle gets installed |

What separates them is how often they are used. PK and KEK are needed perhaps once every few years, so they belong offline. Two USB tokens in two different safes is
something even a small company can do. In exchange, write down the procedure for getting them out and using them, and I recommend rehearsing it about once a year. If
nobody knows the PIN on the day you need it, having the key doesn't help.

The db, GPG and RAUC keys are used for every release, so CI has to be able to reach them. But if you store them as files in CI variables, everyone with access to the
runner has the keys.

## Keep the key where it is and send only the hash

With an HSM or a signing server, you can sign without taking the key out. In a PE signature, what is really signed is not the file but a small blob containing its hash,
so that is all the build server has to send. `pesign` splits the process into two steps. You can practise with SoftHSM instead of a real HSM.

```sh
softhsm2-util --init-token --free --label signing
pkcs11-tool --module $MODULE --login --keypairgen --key-type rsa:2048 --label db-2026 --id 01

mkdir nss && certutil -N -d nss --empty-password      # hsm.crt: certificate for this key
certutil -A -d nss -n db-2026 -t ,, -i hsm.crt

pesign -n nss -c db-2026 -i grub.unsigned.efi -E attrs.bin
pkcs11-tool --module $MODULE --login --id 01 --sign -m SHA256-RSA-PKCS \
    --input-file attrs.bin --output-file sig.bin
pesign -n nss -c db-2026 -i grub.unsigned.efi -o BOOTX64.EFI -I attrs.bin -R sig.bin
sbverify --cert hsm.crt BOOTX64.EFI                   # Signature verification OK
```

For a GRUB of about 1 MB, only the 125 bytes of `attrs.bin` went to the HSM, and the GRUB signed this way boots fine on a firmware whose db contains only hsm.crt.
`sbsign` also has an `--engine pkcs11` option, but with Ubuntu 24.04's packages and SoftHSM it crashed with a segmentation fault, so I couldn't use it.

Of course, a hash alone doesn't tell you what it belongs to, so the signing server has to look at who is asking: accept requests only from release jobs on a protected
branch, and log each one. The principles from the [update chain post](/posts/security/robotics/robot-sec-10-update-chain/) about the RAUC key apply here unchanged.

## Rotating the db key

Changing the db key is hard because the machines are not all in the same state. Some only know the old key, some already know the new one, and some have been switched off
for six months. This is where dual signatures help. A PE file can carry several signatures, so you just sign an already signed file again with another key.

```console
$ sbsign --key db2.key --cert db2.crt --output grub-dual.efi grub.efi
Image was already signed; adding additional signature
```

Booting the three kinds of image on machines in each state gives this.

| State of the machine | Signed with the old key | Signed with the new key | Signed with both |
|---|---|---|---|
| Only the old key in db | Boots | Refused | Boots |
| Old and new keys in db | Boots | Boots | Boots |
| Only the new key in db | Refused | Boots | Boots |
| Both in db, old certificate in dbx | Refused | Boots | Refused |

The first three rows show that an image signed with both keys boots on every machine, so that is what to ship during the rotation. The last row is the trap. The image is
refused even though its new signature is valid and the new key is in db. In OVMF, if any one of the signatures leads to a certificate on the deny list, the whole image is
refused.

So the order is this.

1. Create the new key and prepare an append update (`-a`) for db, signed with the KEK.
2. Ship a GRUB and kernel signed with both keys. They also boot on machines that only know the old key.
3. Add the new key to db.
4. Once every machine is confirmed to have finished step 3, ship images signed only with the new key. This isn't finished until both slots, A and B, have changed.
5. Only then remove the old key from db or put it in dbx.

If you swap steps 4 and 5, every dual-signed image left on the ESP or in the other slot is refused. The point of A/B is that when one side fails you fall back to the other,
but if both slots are refused at the same time, there is nothing to fall back to.

The GPG key is a little simpler. `grub-mkstandalone` accepts `--pubkey` more than once, so you first ship a GRUB with both the old and new keys, and once both slots have been
replaced by ones signed with the new key, you ship a GRUB without the old one.

## If you use the TPM

As part 5 showed, just adding a key to db changes PCR 7, and so does signing the same image with a different key. With the order above, the data partition of every machine
locks once at step 3 and once more at step 4. So an update that touches db needs a step that seals the key again.

- Before the change, while the volume is still open, add a temporary key slot. Keep the temporary key somewhere used only for that reboot, not on the disk.
- After rebooting, open the volume with the temporary key, seal to the new PCR 7, and remove the old TPM slot and the temporary slot.
- If that fails, open it with the recovery key.

It is true that protection is weaker while the temporary key exists. systemd-cryptenroll can also bind to a signed policy instead of the PCR values themselves
(`--tpm2-public-key=`), and I recommend considering it when you adopt the TPM.

## The ESP has no B

The boot partition and the root have an A and a B, but there is only one ESP, where GRUB lives. If the power fails while that file is being written, neither slot boots. So the
first rule is to touch the GRUB on the ESP as little as possible, and when you must change it, do it like this.

```sh
cp BOOTX64.EFI /boot/efi/EFI/BOOT/BOOTX64.NEW
sync -f /boot/efi
sbverify --cert db.crt /boot/efi/EFI/BOOT/BOOTX64.NEW
mv /boot/efi/EFI/BOOT/BOOTX64.NEW /boot/efi/EFI/BOOT/BOOTX64.EFI
sync -f /boot/efi
```

The new file is fully written and checked, and only then renamed, which makes the dangerous window very short. FAT has no journal, so it doesn't disappear completely. To remove
even that, keep two ESPs and alternate between UEFI boot entries. The RAUC documentation has an example of such a layout.

## Preventing a return to old versions

Everything we ever signed stays valid. Even after you ship a fixed kernel, someone with access to the disk can put back an old boot partition and root as a pair, and every
signature passes. As mentioned in part 1, we removed shim, so there is no SBAT either. These are the tools available.

| Method | Blocks | Cost |
|---|---|---|
| Refusing lower versions in RAUC | Old bundles coming through the update path | Almost none |
| Adding the hashes of old kernels and GRUBs to dbx | Those binaries | A KEK signature, a PCR 7 change |
| Changing the GPG key | Every old slot signed with it | Replacing GRUB, and putting the old GRUB in dbx |
| Changing the db key | Everything signed with it | The whole procedure above |

You don't need to revoke something at every release. It is only necessary when a vulnerability can be exploited at boot, that is, when verification can be bypassed in GRUB, the
initrd or the kernel. For everything else, RAUC's version check is enough.

## A planned rotation is not a leak

The order so far is for when you have time. If a key has leaked, the priorities change.

| | Planned rotation | Leak |
|---|---|---|
| Goal | Change keys without stopping any machine | Make the old key unusable as fast as possible |
| Dual-signature period | Until every machine has caught up | As short as possible |
| Machines out of reach | Wait | Decide whether to accept the risk or go there |
| The old key | Remove it from db | Add its certificate to dbx |

When a key leaks, the first thing to do is not to block the old key but to make sure the new one is on every machine. That is why shipping with two keys in db from the start is a good
idea. One is used every day, and the other stays in a safe and is never used. Then step 3 is already done when an incident happens, and since db isn't changed, the TPM locks one time
less.

## What to do in the factory

Finally, here is the whole series as the steps one machine goes through before it leaves the factory.

1. Bring the firmware to the chosen version and put it in Setup Mode.
2. Write the ESP, boot and root partitions.
3. Enrol db, KEK and PK in that order, and reboot. (Part 2)
4. Check that `SecureBoot=1` and `SetupMode=0`, and that an unsigned image is refused.
5. Set the firmware setup password and disable USB boot.
6. Create the data partition, enrol and store a recovery key, seal to the TPM, and remove the temporary password. (Part 5)
7. Reboot again and check that it comes all the way up with nobody touching it.

I recommend never skipping the "is refused" check in step 4. Everything works just as well with Secure Boot off, so unless you deliberately try something wrong, nobody knows whether it
is on.

## Closing the series

Put in one line, the six parts are this: the firmware checks GRUB, GRUB checks the kernel and the configuration, the hash in the configuration checks the root, and only when all of that is
right does the TPM open the data. No single piece is difficult. The hardest thing is that when one link is missing, all the others lose their meaning, just as leaving the variable names out of
one `load_env` line turned signature checking off.

So rather than doing it all at once, I recommend adding the pieces one at a time from the front, and trying to break each one on purpose. The whole lab in this series runs in QEMU, so you can
break it as much as you like without worrying about bricking a board.

## References

- [UEFI Specification: Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [UAPI Group: Linux TPM PCR Registry](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- [RAUC documentation: Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [systemd-cryptenroll manual](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html)
