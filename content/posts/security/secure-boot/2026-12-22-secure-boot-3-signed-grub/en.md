+++
title = "Secure Boot 3: a signed GRUB that carries its own configuration"
description = "GRUB normally reads grub.cfg from an unsigned ESP. This post builds a signed GRUB with the slot selector and a public key inside the image, makes it verify the kernel, the initrd and the command line, and goes through the traps along the way, all in a QEMU lab."
tags = ["security", "linux", "secure-boot", "grub", "boot"]
date = 2026-12-22T21:00:00
+++

After [part 2](/posts/security/secure-boot/secure-boot-2-own-keys/), the firmware only boots executables we signed. But A/B
updates need [a GRUB that picks a slot](/posts/unix/boot/grub-ab/), and GRUB reads what to do from `grub.cfg`. Even with a
signed GRUB, if that file sits on the unsigned ESP, anyone who can modify the ESP gets a root shell just by adding
`init=/bin/sh` to the kernel command line.

At work I run our own keys, a signed GRUB and kernel, and dm-verity. The layout and configuration in this post are not the
ones from work, though: I built them from scratch in QEMU to explain the idea.

## What has to be checked

Here is what GRUB reads while booting, one item at a time.

| File | What happens if it can be modified | So |
|---|---|---|
| The slot selector | Arbitrary GRUB commands run | Put it inside the GRUB image and sign them together |
| `grubenv` | Slot order and attempt flags change | Leave it writable, and limit which variables are read |
| The slot's boot configuration | The kernel command line changes | Verify a signature |
| `vmlinuz` | Another kernel runs | Verify a signature |
| `initrd.img` | Arbitrary code runs before the root is mounted | Verify a signature |

`grubenv` is the exception because both GRUB and Linux have to write to it. You can't sign a file that changes at every boot,
so the goal is that the worst anyone can do with it is choose between two signed slots.

There are two main ways to verify the rest.

| | GPG signatures | Chainloading a UKI |
|---|---|---|
| Checked by | GRUB, with `.sig` files | The firmware, with db |
| Unit | Each file | Kernel, initrd and command line in one file |
| Keys | One more: a GPG public key inside GRUB | The db key is enough |
| Slot name on the command line | Possible, through a GRUB variable | Fixed when signing |

If your setup passes `rauc.slot=A` on the command line, as RAUC does, the GPG way fits naturally, so this post focuses on it.
We come back to the UKI near the end.

## Disk layout

| Partition | Contents |
|---|---|
| `ESP` | The signed GRUB, `grubenv` |
| `boot_A`, `boot_B` | Kernel, initrd, the slot configuration `slot.cfg`, and a `.sig` for each |
| `rootfs_A`, `rootfs_B` | The root filesystem and its hash tree |

In the earlier A/B post the kernel lived in `/boot` inside the root filesystem. Here it has its own partition, because in part
4 we put the hash of the root filesystem on the command line, and the hash of the root can't be stored inside the root.

## The configuration that goes inside GRUB

The selector itself is almost the same as in the A/B post.

```bash
# embedded.cfg: goes inside the signed GRUB image
set superusers=nobody
export superusers

search --no-floppy --label ROBOT_ESP --hint hd0,gpt1 --set=esp
regexp --set=1:disk '^([^,]+),' "$esp"
set envfile=($esp)/EFI/BOOT/grubenv

set ORDER="A B"
set A_OK=0
set A_TRY=0
set B_OK=0
set B_TRY=0
load_env --skip-sig --file $envfile ORDER A_OK A_TRY B_OK B_TRY

set SLOT=
for s in $ORDER; do
  if [ "$s" = A ]; then ok=$A_OK; try=$A_TRY; fi
  if [ "$s" = B ]; then ok=$B_OK; try=$B_TRY; fi
  if [ "$ok" = 1 -a "$try" = 0 ]; then SLOT=$s; break; fi
done

if [ "$SLOT" = A ]; then set A_TRY=1; set root=($disk,gpt2); fi
if [ "$SLOT" = B ]; then set B_TRY=1; set root=($disk,gpt3); fi
if [ -n "$SLOT" ]; then
  save_env --file $envfile A_TRY B_TRY
  echo "ab: ORDER=$ORDER A=$A_OK/$A_TRY B=$B_OK/$B_TRY -> slot $SLOT"
  export SLOT
  source /slot.cfg
fi

echo "No bootable slot, rebooting"
sleep 5
reboot
```

We pack this with a GPG public key into a single GRUB image and sign it with the db key. `grub-mkstandalone` puts the
configuration and the modules in a memdisk inside the image. The memdisk was signed along with the image, so GRUB doesn't
check it separately.

```bash
gpg --batch --passphrase '' --quick-gen-key "Example Robotics boot" rsa2048 sign never
gpg --export "Example Robotics boot" > boot.pub

grub-mkstandalone -O x86_64-efi -o grub.unsigned.efi \
  --pubkey=boot.pub --disable-shim-lock --sbat sbat.csv \
  --modules "part_gpt fat ext2 pgp gcry_sha256 gcry_sha512 gcry_rsa" \
  --install-modules "part_gpt fat ext2 normal test echo sleep reboot regexp search \
    search_label loadenv linux gzio pgp gcry_sha256 gcry_sha512 gcry_rsa configfile" \
  --locales= --themes= --fonts= boot/grub/grub.cfg=embedded.cfg

sbsign --key db.key --cert db.crt --output BOOTX64.EFI grub.unsigned.efi
```

With a key added through `--pubkey`, GRUB is in the `check_signatures=enforce` state before it reads any configuration, and
from then on it asks for a `.sig` for every file it opens. Listing only the modules we need in `--install-modules` keeps the
image small, but above all it keeps unused code out of the boot path.

## Signing a slot

Each slot holds three files, and each gets a detached signature.

```bash
cat > boot_A/slot.cfg <<'EOT'
if linux /vmlinuz console=ttyS0 panic=5 ro rauc.slot=$SLOT; then
  if initrd /initrd.img; then
    boot
  fi
fi
EOT
sbsign --key db.key --cert db.crt --output boot_A/vmlinuz vmlinuz
for f in vmlinuz initrd.img slot.cfg; do
    gpg --batch --yes --detach-sign boot_A/$f
done
```

The kernel is signed twice. GRUB checks the `.sig` when it reads the file, and the db signature inside the file is checked when
GRUB hands the kernel over to the firmware to start it. If either is missing, it doesn't boot.

Booting this gives:

```text
BdsDxe: starting Boot0001 "UEFI Misc Device" from PciRoot(0x0)/Pci(0x2,0x0)
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
```

## The traps

That is the final answer, and there are a few places to trip on the way to it. Each one looks small, but left as it is, it
makes the signatures pointless.

### Always give `load_env` the variable names

`--skip-sig` lets GRUB read grubenv without a signature, so we need it. The problem is leaving out the variable names: then
every variable in grubenv becomes a GRUB variable. Anyone can modify grubenv, and a single `check_signatures=no` line in it
turns signature checking off.

Trying this with the names removed, a `slot.cfg` with a wrong signature is executed instead of refused. In that test, GRUB's
lockdown, which it enters by itself when Secure Boot is on, did stop things once more when loading the kernel.

```text
error: verification requested but nobody cares: /vmlinuz.
```

By then the attacker's GRUB commands are already running, so don't rely on this second line of defence: name the variables. With
the names in place, booting with the same grubenv has no effect at all.

### A GRUB script goes on to the next line after a failure

If you simply write `linux`, `initrd` and `boot` on three lines, a wrong initrd signature makes GRUB print an error and go on to
`boot`. The result is a kernel booted without its initrd. That is why `slot.cfg` above is wrapped in `if`, and with that it stops
as it should.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
error: bad signature.
No bootable slot, rebooting
```

### Without `--disable-shim-lock`, the kernel can't be loaded

With Secure Boot on, GRUB tries by default to ask shim to verify the kernel. We use our own keys and removed shim, so there is
nobody to ask, and you get this error.

```text
error: shim_lock protocol not found.
```

This option marks the image as meant to run without shim. If you also leave out `--pubkey`, nobody is left to verify anything, and
in that case GRUB refuses to load the kernel. That is the `nobody cares` message we saw above.

### `search --file` wants a signature too

If you look for the ESP with `search --file /EFI/BOOT/grubenv`, GRUB really opens the file and fails because there is no `.sig`.
Use `--label`, which opens no file. Anyone can copy a label, but even if GRUB ends up on a fake disk, the files on it still have to
pass the signature check.

### Don't fall through to a shell

Whoever can use the GRUB shell can type `set check_signatures=no`. Once the configuration has run to the end, GRUB moves on to a
menu or a shell, so the last line is a `reboot`, and on top of that `superusers` is set. When it names a user without a password,
nobody can log in. Removing the `reboot` on purpose shows the difference.

| Configuration | When there is no slot to boot |
|---|---|
| No `superusers` | The `grub>` shell simply opens |
| `superusers=nobody` | Stops at `Enter username:` |

## Attacking it

Changing one thing at a time on the finished disk gives this.

| What was changed | Result |
|---|---|
| `init=/bin/sh` added to `slot.cfg` | Not executed, reboots |
| One byte appended to `initrd.img` | `bad signature` |
| A kernel with a valid GPG signature but no db signature | `cannot load image` |
| `check_signatures=no` added to `grubenv` | Ignored |

Since `A_TRY=1` is saved before each attempt, a slot A refused this way means the next boot goes to B. The mechanism that blocks
attacks and the one that recovers from failed updates end up sharing the same path.

## The other way: a UKI

You can also let GRUB only pick the slot and leave the rest to a UKI like the one from part 2. Add the `chain` module and change
`slot.cfg` to this.

```bash
if chainloader /uki.efi; then boot; fi
```

Here the firmware's db checks the UKI, and one without a db signature is refused with `cannot load image`. The big advantage is
that there is only one unit, so mistakes such as losing just the initrd can't happen. In exchange, the command line is fixed when
you sign it, so to use the same image in both A and B, the initramfs has to find out its slot some other way. If you are starting
fresh and don't need to fit in with RAUC, this is the simpler choice.

:::note Updating GRUB itself
In this layout, the GRUB on the ESP belongs to no slot. Keep it small so that it hardly ever needs updating. Part 6 covers the
order to follow when it does.
:::

At this point, everything from power-on to the kernel, the initrd and the command line is linked by signatures. But nobody checks
the root filesystem yet, which is where our own programs live. In [part 4](/posts/security/secure-boot/secure-boot-4-dm-verity/) we
add one hash to the command line above and connect the whole root to this chain.

## References

- [GRUB manual: Using digital signatures](https://www.gnu.org/software/grub/manual/grub/html_node/Using-digital-signatures.html)
- [GRUB manual: UEFI secure boot and shim](https://www.gnu.org/software/grub/manual/grub/html_node/UEFI-secure-boot-and-shim.html)
- [GRUB manual: Lockdown](https://www.gnu.org/software/grub/manual/html_node/Lockdown.html)
- [RAUC documentation: Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [UAPI Group: Unified Kernel Images](https://uapi-group.org/specifications/specs/unified_kernel_image/)
