+++
title = "Secure Boot 2: creating and enrolling your own PK, KEK and db"
description = "Creating and enrolling your own Secure Boot keys in QEMU and OVMF: the key file formats, the enrolment order, the moment Setup Mode becomes User Mode, how signed and unsigned images boot, and updating db and revoking through dbx, all with real output."
tags = ["security", "linux", "secure-boot", "uefi", "qemu"]
date = 2026-12-22T20:00:00
+++

[Part 1](/posts/security/secure-boot/secure-boot-1-chain/) explained that a distribution's default setup trusts everything
Microsoft and the distribution have signed. A machine that should only ever run one image should have only your own key in
db. In this post we create those keys, enrol them, and check that everything else really is refused.

I recommend doing this in QEMU first, because enrolling the wrong key on a real board can leave you in serious trouble.
With OVMF, QEMU's UEFI firmware, NVRAM is just a file, so if something goes wrong you copy the file again.

## Preparation

This is on Ubuntu 24.04, and these are the packages you need.

```sh
sudo apt install ovmf qemu-system-x86 openssl efitools sbsigntool uuid-runtime \
    systemd-ukify systemd-boot-efi busybox-static cpio mtools python3-virt-firmware
sudo install -m 644 /boot/vmlinuz-$(uname -r) vmlinuz
```

OVMF comes as separate files for code and variables.

| File | Contents |
|---|---|
| `OVMF_CODE_4M.secboot.fd` | Firmware code with Secure Boot support. Used read-only |
| `OVMF_VARS_4M.fd` | An empty NVRAM. No PK, so Setup Mode |
| `OVMF_VARS_4M.ms.fd` | An NVRAM with Microsoft's keys. Close to an ordinary PC |

## Creating the keys

We create three key pairs and convert them to the format the firmware reads.

```sh
GUID=$(uuidgen)
for n in PK KEK db; do
    openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
        -subj "/CN=Example Robotics $n/" -keyout $n.key -out $n.crt
    cert-to-efi-sig-list -g $GUID $n.crt $n.esl
done
sign-efi-sig-list -g $GUID -k PK.key  -c PK.crt  PK  PK.esl  PK.auth
sign-efi-sig-list -g $GUID -k PK.key  -c PK.crt  KEK KEK.esl KEK.auth
sign-efi-sig-list -g $GUID -k KEK.key -c KEK.crt db  db.esl  db.auth
```

The extensions are confusing at first. Each file has its own role:

| File | What it is |
|---|---|
| `.key` | The private key. It never goes on the machine |
| `.crt` | The certificate, used to sign images and to check signatures |
| `.esl` | EFI Signature List: the certificate wrapped in the format of a UEFI variable |
| `.auth` | An ESL plus a signature saying "change this variable to this". The only thing accepted in User Mode |

The `-k` of `sign-efi-sig-list` shows the permission structure from part 1: PK is signed by itself, KEK by PK, and db by
KEK. The GUID is a label saying who added the entry, so you can generate any new value. It becomes useful later, when you
want to pick out and delete only your own entries.

You may want RSA 4096 or ECDSA, but what is supported varies between firmwares. RSA 2048 with SHA-256 is the combination
that works everywhere, so check on the real board before you choose anything else.

## A test image

GRUB comes in part 3. Here we only need to see whether signatures work, so we use a UKI (Unified Kernel Image), which packs
the kernel, the initrd and the command line into a single EFI executable. An initramfs that prints the Secure Boot state
and powers off is enough.

```sh
mkdir -p root/bin root/proc root/sys root/dev
cp /bin/busybox root/bin/
cat > root/init <<'EOT'
#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox dmesg | /bin/busybox grep -i 'secure boot'
/bin/busybox poweroff -f
EOT
chmod +x root/init
(cd root && find . | cpio -o -H newc | gzip) > initrd.gz

ukify build --linux=vmlinuz --initrd=initrd.gz \
    --cmdline="console=ttyS0 loglevel=1" --output=test.efi
sbsign --key db.key --cert db.crt --output test.signed.efi test.efi
sbverify --cert db.crt test.signed.efi        # Signature verification OK
```

Only the db key signs images. PK and KEK are used only to change variables, so they never sign an image. Now we put the
signed and unsigned versions each into an ESP image. With mtools this needs neither root nor mounting.

```sh
esp() {
    truncate -s 64M $1
    mformat -i $1 -F ::
    mmd -i $1 ::/EFI ::/EFI/BOOT
    mcopy -i $1 $2 ::/EFI/BOOT/BOOTX64.EFI
}
esp unsigned.img test.efi
esp signed.img test.signed.efi
```

## Enrolling: directly in the file

With OVMF, the quickest way is to write the keys straight into the variable file.

```sh
virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.fd -o vars.fd \
    --set-pk $GUID PK.crt --add-kek $GUID KEK.crt --add-db $GUID db.crt --sb
```

Now we boot.

```sh
boot() {
    qemu-system-x86_64 -machine q35,smm=on -cpu max -m 1024 -nographic -net none -no-reboot \
        -global driver=cfi.pflash01,property=secure,value=on \
        -drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
        -drive if=pflash,format=raw,unit=1,file=vars.fd \
        -drive if=virtio,format=raw,file=$1
}
boot signed.img
boot unsigned.img        # Ctrl-A X to quit
```

`smm=on` and `secure=on` are easy to forget. They make the variable storage writable only by the firmware's SMM code.
Without them, the guest OS can modify the NVRAM flash directly, and enrolling keys means nothing. The signed image gives:

```text
BdsDxe: starting Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
EFI stub: UEFI Secure Boot is enabled.
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
```

With the unsigned one, the kernel doesn't even start.

```text
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

## Enrolling: from Linux

A real machine has no `virt-fw-vars`, so the factory step that installs the keys is usually done through efivarfs, from a
Linux booted in Setup Mode. Booting with an empty NVRAM and running `efi-updatevar` gives:

```console
SetupMode=1
SecureBoot=0
# efi-updatevar -f /keys/db.auth db
# efi-updatevar -f /keys/KEK.auth KEK
# efi-updatevar -f /keys/PK.auth PK
SetupMode=0
SecureBoot=0
```

The order matters. Setup Mode ends the moment PK is written, so db and KEK go first and PK last. The other way round, every
later write needs a correct signature, and if there was a mistake in the `.auth` files you prepared, you have to clear the
keys in the firmware setup and start again. `SecureBoot=0` on the last line is normal too: this value says whether the
current boot was verified, so it only becomes 1 after a reboot.

:::tip If you use efitools in an initramfs
Internally, `efi-updatevar` runs `mount -l` through a shell and creates temporary files in `/tmp`. BusyBox's `mount` has no
`-l`, so it only prints its usage and fails. You need to include the real `mount`, a `/bin/sh`, and a `/tmp` directory.
:::

## What gets refused

With your own keys enrolled, booting different things gives these results.

| What was booted | Result |
|---|---|
| An image signed with the db key | Boots |
| The same image, unsigned | `Access Denied` |
| An image with one character of its command line changed after signing | `Access Denied` |
| Ubuntu's shim, signed by Microsoft | `Access Denied` |
| An image signed with another key that isn't enrolled | `Access Denied` |

The third line is refused because the command line is inside the UKI and was signed along with it. In the distribution setup
from part 1, the same change made in `grub.cfg` would have gone through. The fourth line means that the "normal Ubuntu
installer on USB", the problem left open in part 1, no longer boots.

## Changing keys in User Mode

Keys must still be able to change after the machine has shipped. Trying a few things as root on an enrolled system gives
this.

```console
# efi-updatevar -a -f db2-append.auth db
Failed to update db: Operation not permitted
# lsattr db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
----i----------------- db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
```

It fails even though the update is correctly signed, but it is the kernel that blocked it, not the firmware. To prevent
accidents where an `rm -rf` wipes the NVRAM and bricks the machine, efivarfs sets the immutable attribute on the variable
files. Once you clear it in `/sys/firmware/efi/efivars` and try again, you see what the firmware itself decides.

```console
# chattr -i db-* PK-*
# efi-updatevar -a -e -f db2.esl db              # unsigned ESL
Can't update variable in User Mode without a key
# efi-updatevar -f someone-else.auth PK          # PK signed with someone else's key
Cannot write to PK, wrong filesystem permissions
# efi-updatevar -a -f db2-append.auth db         # addition signed by the KEK
#
```

The second error is confusing because it looks like a file permission problem, but it is how the tool reports that the
firmware checked the signature and refused it. If you look at the NVRAM afterwards, the original PK is still there. The
point is that even root can't change the allow list without the private key of a KEK.

An update that adds an entry is created with `-a`. Be careful: without `-a`, you create an update that replaces the whole
db.

```sh
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt db db2.esl db2-append.auth
```

To rotate a key, you first add the new one, then wait until every machine runs an image signed with it, and only then remove
the old one. This is tied up with A/B updates, so I plan to cover it separately in part 6.

## Revoking with dbx

To make an already signed image unusable, you put its hash in dbx.

```sh
hash-to-efi-sig-list test.signed.efi revoke.esl
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt dbx revoke.esl revoke.auth
```

Once this is applied and the machine rebooted, the signed image that booted fine a moment ago is refused with
`Access Denied`. There is one more thing worth noticing: signing the same image again with the second key we just added to db
doesn't help, and it is still refused. An image with different content signed with that second key boots fine, so the key is
not the problem.

The reason is the Authenticode hash from part 1. Signatures are left out of the calculation, so the unsigned image, the one
signed with the first key and the one signed with the second key all have the same hash. Revoking by hash therefore blocks
"this content", not "this signature", which is exactly what you want for a vulnerable kernel. If a key has leaked, on the
other hand, adding hashes one by one never ends, and you have to put the certificate itself in dbx or remove it from db.

## Moving to a real board

Even when it all works in QEMU, real hardware needs a few more things.

- Firmware setup password: anyone who can enter the firmware setup can turn Secure Boot off or clear the keys. Without a
  password, a keyboard is enough to undo everything above.
- Option ROMs: the firmware drivers on graphics and network cards are also checked by Secure Boot, and most are signed with
  Microsoft's key. If you remove that key from db, the display may stay blank or a card may not work, so first find out
  which devices use an Option ROM. You can also add just the ones you need to db by hash.
- Backup of the original keys: before enrolling, save all four variables, for example with `efi-readvar -v db -o db.old.esl`.
  It is also worth checking whether the firmware has a "restore factory keys" menu.
- Storing the private keys: the `.key` files created above are for testing and have no passphrase. A product's PK and KEK are
  rarely used, so they are usually kept offline, and the db key, used often, goes in an HSM or behind a dedicated signing
  service.

At this point the firmware only runs what we signed. But the UKI used for testing can't choose a slot, so A/B updates need a
bootloader that reads a state and decides, like [GRUB](/posts/unix/boot/grub-ab/). The trouble is that GRUB reads its
configuration from a file, and that file is on the unsigned ESP. Part 3 will build a signed GRUB that carries its own
configuration, and make GRUB verify the kernel.

## References

- [UEFI Specification: Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Linux kernel documentation: efivarfs](https://docs.kernel.org/filesystems/efivarfs.html)
