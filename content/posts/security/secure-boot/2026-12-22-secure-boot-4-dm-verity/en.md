+++
title = "Secure Boot 4: verifying the root filesystem with dm-verity"
description = "How dm-verity ties a whole root filesystem to a single hash: building the hash tree, carrying the root hash on a signed command line, what really happens when one block changes and how the other slot takes over, and the gap left in the writable areas."
tags = ["security", "linux", "secure-boot", "dm-verity"]
date = 2026-12-22T22:00:00
+++

After [part 3](/posts/security/secure-boot/secure-boot-3-signed-grub/), the kernel, the initrd and the command line are all checked
by signature. But nobody looks at the root filesystem yet. If someone takes the disk out and replaces a single file in `/usr/bin`, the
chain we built will happily run it. Mounting the root read-only doesn't change that: read-only is only a promise that the running
system won't write to it, and says nothing about whether what is on the disk is right.

## You can't read everything at boot

The simplest method would be to hash the whole root image at every boot. That is what we do for the kernel, but a root is several
gigabytes, and reading all of it each time makes booting very slow. And if the disk changes after the check, you never know.

dm-verity solves this with a hash tree. The image is split into 4096-byte blocks and each block is hashed. Those hashes are packed into
blocks and hashed again, and so on until only one is left.

```mermaid
flowchart TD
    R[Root hash] --> H1[Hash block]
    H1 --> H2[Hash block]
    H1 --> H3[Hash block]
    H2 --> D1[Data 0]
    H2 --> D2[Data 1]
    H3 --> D3[Data 2]
    H3 --> D4[Data 3]
```

If you can trust the single root hash at the top, you can check any block at the moment it is read, by following the hashes from that
block to the top. The tree itself doesn't have to be trusted, so it can sit right after the data: modify the tree and the root hash no
longer matches.

## Building the hash tree

For a read-only image, the filesystem can be squashfs or ext4, it doesn't matter. We build the image and append the tree to it.

```sh
mksquashfs rootfs/ root.img -noappend -all-root
offset=$(stat -c %s root.img)
veritysetup format --hash-offset=$offset --root-hash-file=root.hash root.img root.img
```

```text
VERITY header information for root.img
Hash type:              1
Data blocks:            1984
Data block size:        4096
Hash blocks:            17
Hash block size:        4096
Hash algorithm:         sha256
Salt:                   d77744840f36dab8a4fa090ed5afdcb0379531ffd72734a37a3328c311a08493
Root hash:              d1fbc4dc1ebff91c97c21a0008fad5ddc63931c4962d8a302d9184f75c3239d7
```

17 hash blocks for 1984 data blocks is less than 1%. A hash is 32 bytes, so a 4096-byte block holds 128 of them, and the ratio stays
about the same for larger images.

## Where the root hash goes

This one hash stands for the whole root, so it has to be somewhere signed. The `slot.cfg` from part 3 is exactly the place.

```bash
if linux /vmlinuz console=ttyS0 panic=5 ro rauc.slot=$SLOT \
    roothash=d1fbc4dc…3239d7 verity.offset=8126464; then
  if initrd /initrd.img; then
    boot
  fi
fi
```

This completes the chain. The firmware checks GRUB, GRUB checks `slot.cfg`, and the hash inside it checks every block of the root. A new
image has a different hash, so the boot partition, with the kernel, the initrd and `slot.cfg`, must always ship as a pair with the root
partition.

## Opening it in the initramfs

The verity device has to exist before the root is mounted, so this is the initramfs's job. Reduced to the essentials:

```sh
for x in $(cat /proc/cmdline); do case $x in
    rauc.slot=*)     slot=${x#*=};;
    roothash=*)      hash=${x#*=};;
    verity.offset=*) off=${x#*=};;
esac; done

modprobe dm-verity
dev=/dev/disk/by-partlabel/rootfs_$slot
if veritysetup open $dev root $dev $hash --hash-offset=$off --panic-on-corruption &&
   mount -o ro /dev/mapper/root /mnt; then
    exec switch_root /mnt /sbin/init
fi
reboot -f
```

Rebooting on failure instead of opening a shell matters too. When a distribution's initramfs can't find the root, it kindly drops you
into a debug shell, and here that shell would be a door around the verification. With initramfs-tools, the `panic=` kernel argument makes
it reboot instead of opening a shell.

If you use an initramfs with systemd rather than your own script, `systemd-veritysetup-generator` reads `roothash=`,
`systemd.verity_root_data=` and `systemd.verity_root_hash=` and does the same job.

After booting, you can see that the root comes from a mapped device and not from a partition.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

## When one block changes

Change just 4 bytes at offset 4,000,000 of the image and boot again:

```text
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
[    3.879838] device-mapper: verity: sha256 using implementation "sha256-generic"
[    4.884743] Kernel panic - not syncing: dm-verity device corrupted
[    4.891226] Rebooting in 5 seconds..
```

Notice that the boot itself did start. dm-verity checks on read, so nothing happens until something reads the file containing the
changed block. But the moment that file is read, the system stops before the wrong content reaches the program.

The A/B design helps here as well. `A_TRY=1` was saved before booting, and A rebooted without being confirmed as good, so the next boot
goes to B.

```text
ab: ORDER=A B A=1/1 B=1/1 -> slot B
rootfs: release 2.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

You can choose what happens when corruption is found.

| Option | Behaviour | When |
|---|---|---|
| (default) | Only that read fails with an I/O error | Not recommended: the system may keep running half broken |
| `--restart-on-corruption` | Reboots at once | Leaves no time to log anything |
| `--panic-on-corruption` | Kernel panic | With `panic=5`, leaves a message and then reboots |
| `--ignore-corruption` | Logs it and carries on | Development |

I recommend enabling pstore so the panic message survives the reboot. As we saw in the
[CRA post](/posts/security/robotics/robot-sec-3-cra-requirements/), the requirement is not only to block corruption but also to report it,
and you need a record to tell a bit flipped by a worn-out disk from a deliberate change.

## Fitting it into updates

In RAUC, making the boot partition a child of the root slot means the two are always updated together.

```ini
[slot.rootfs.0]
device=/dev/disk/by-partlabel/rootfs_A
type=raw
bootname=A

[slot.boot.0]
device=/dev/disk/by-partlabel/boot_A
type=raw
parent=rootfs.0
```

The key point is that the root slot's `type` is `raw` and not `ext4`. An image with verity must not change by a single bit, and simply
mounting ext4 read-write once already changes its superblock. If you had a hook that mounts the slot after installation to drop in a
configuration file, that hook has to go too. Values that must differ between machines can only move to the data partition.

The build order is fixed as well.

1. Build the root image and never touch it again.
2. Append the hash tree and get the root hash.
3. Generate `slot.cfg` with the root hash in it.
4. Sign the kernel, the initrd and `slot.cfg`.
5. Pack the boot and root images into one bundle and sign it for RAUC.

Two layers of signatures may look wasteful, but they do different jobs. RAUC's signature answers "may I accept this?" at installation time,
and the boot chain's signatures answer "is it still the same?" at every boot.

## The gap that remains: writable areas

Once the root is completely fixed, what is left for an attacker is the writable areas. The typical one is the `/etc` overlay. With the setup
from the [overlayfs post](/posts/architecture/os/ota-update/overlayfs/), the upper directory is on the data partition, and if a unit is
placed there under `/etc/systemd/system`, the system verified by verity runs it as root at the next boot. Not one block of the root has
changed, so dm-verity has nothing to say.

There are several ways to reduce this.

- Narrow the overlay from the whole of `/etc` to the few files that really have to change, such as network settings or the hostname.
- Mount the data partition with `noexec,nosuid,nodev`. This doesn't stop a script being run through its interpreter, but it closes the
  easiest way.
- Validate configuration read from the data partition as if a stranger had sent it.
- Preventing someone from taking the disk out and modifying the data partition requires encryption.

That last item is the subject of the next post. Encryption needs a key kept somewhere, and on a machine where nobody can type a password at
each boot, the place to keep it is the TPM. We continue in [part 5](/posts/security/secure-boot/secure-boot-5-tpm/).

## References

- [Linux kernel documentation: dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html)
- [RAUC documentation: Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [RAUC documentation: Reference](https://rauc.readthedocs.io/en/latest/reference.html)
