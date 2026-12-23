+++
title = "Secure Boot 4: dm-verity로 루트 파일시스템까지 확인하기"
description = "루트 파일시스템 전체를 해시 하나로 묶는 dm-verity의 원리, 해시 트리를 만들고 서명된 커맨드 라인에 루트 해시를 싣는 방법, 블록 하나가 바뀌었을 때 실제로 일어나는 일과 다른 슬롯으로의 복구, 그리고 쓰기 가능한 영역에 남는 틈을 정리했습니다."
tags = ["security", "linux", "secure-boot", "dm-verity"]
date = 2026-12-22T22:00:00
+++

[3편](/ko/posts/security/secure-boot/secure-boot-3-signed-grub/)까지 해서 커널, initrd, 커맨드 라인이 전부 서명으로 확인됩니다. 그런데 루트
파일시스템은 아직 아무도 보지 않기 때문에, 디스크를 꺼내서 `/usr/bin` 안의 파일 하나만 바꿔 놓으면 지금까지 만든 사슬이 그 파일을 그대로
실행해 줍니다. 루트를 읽기 전용으로 마운트해도 마찬가지인데, 읽기 전용은 돌고 있는 시스템이 쓰지 않겠다는 약속일 뿐이고 디스크의 내용이
맞는지와는 상관이 없습니다.

## 부팅할 때 다 읽을 수는 없다

가장 단순한 방법은 부팅할 때마다 루트 이미지 전체의 해시를 계산하는 것입니다. 커널은 이렇게 했지만, 루트는 몇 기가바이트씩 되니까 매번 다
읽으면 부팅이 굉장히 느려집니다. 게다가 확인이 끝난 다음에 디스크가 바뀌면 알 수 없습니다.

dm-verity는 이걸 해시 트리로 풉니다. 이미지를 4096바이트 블록으로 나눠서 블록마다 해시를 구하고, 그 해시들을 모아 다시 블록으로 만들어서
해시를 구하는 걸 하나가 남을 때까지 반복합니다.

```mermaid
flowchart TD
    R[루트 해시] --> H1[해시 블록]
    H1 --> H2[해시 블록]
    H1 --> H3[해시 블록]
    H2 --> D1[데이터 0]
    H2 --> D2[데이터 1]
    H3 --> D3[데이터 2]
    H3 --> D4[데이터 3]
```

맨 위의 루트 해시 하나만 믿을 수 있으면, 어떤 블록이든 읽는 순간에 그 블록에서 꼭대기까지의 해시만 따라가서 맞는지 확인할 수 있습니다.
트리 자체는 믿을 필요가 없어서 데이터 바로 뒤에 붙여 두면 됩니다. 트리를 고치면 루트 해시가 맞지 않게 되니까요.

## 해시 트리 만들기

읽기 전용 이미지라면 파일시스템은 squashfs든 ext4든 상관없습니다. 이미지를 만들고, 그 끝에 트리를 붙입니다.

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

데이터 1984블록에 해시가 17블록이니까 1%도 안 되는 크기입니다. 해시 하나가 32바이트라서 4096바이트 블록 하나에 128개가 들어가기 때문에,
이미지가 커져도 비율은 거의 그대로입니다.

## 루트 해시는 어디에 두나

이 해시 하나가 루트 전체를 대표하니까, 서명된 곳에 있어야 합니다. 3편에서 만든 `slot.cfg`가 바로 그 자리입니다.

```bash
if linux /vmlinuz console=ttyS0 panic=5 ro rauc.slot=$SLOT \
    roothash=d1fbc4dc…3239d7 verity.offset=8126464; then
  if initrd /initrd.img; then
    boot
  fi
fi
```

이걸로 사슬이 이어집니다. 펌웨어가 GRUB을 확인하고, GRUB이 `slot.cfg`를 확인하고, 그 안의 해시가 루트의 모든 블록을 확인합니다. 새
이미지를 만들면 해시가 달라지기 때문에 커널, initrd, `slot.cfg`가 들어 있는 부트 파티션과 루트 파티션은 항상 한 쌍으로 배포되어야 합니다.

## initramfs에서 열기

루트를 마운트하기 전에 verity 장치를 먼저 만들어야 하니까, 이 일은 initramfs가 합니다. 핵심만 남기면 이 정도입니다.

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

실패했을 때 셸을 열어 주지 않고 재부팅하는 것도 중요합니다. 배포판의 initramfs는 루트를 못 찾으면 친절하게 디버그 셸을 띄워 주는데, 여기서는
그 셸이 검증을 건너뛰는 문이 됩니다. initramfs-tools라면 `panic=` 커널 인자가 있을 때 셸 대신 재부팅합니다.

직접 스크립트를 쓰지 않고 systemd가 들어간 initramfs를 쓴다면, `systemd-veritysetup-generator`가 `roothash=`,
`systemd.verity_root_data=`, `systemd.verity_root_hash=`를 읽어서 같은 일을 해 줍니다.

부팅하고 나면 루트가 파티션이 아니라 매핑된 장치에서 올라온 걸 볼 수 있습니다.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

## 블록 하나를 바꾸면

이미지의 4,000,000바이트 위치에서 4바이트만 바꾸고 다시 부팅하면 이렇게 됩니다.

```text
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
[    3.879838] device-mapper: verity: sha256 using implementation "sha256-generic"
[    4.884743] Kernel panic - not syncing: dm-verity device corrupted
[    4.891226] Rebooting in 5 seconds..
```

눈여겨볼 점은 부팅 자체는 시작됐다는 것입니다. dm-verity는 읽을 때 확인하기 때문에, 바뀐 블록이 들어 있는 파일을 읽기 전까지는 아무 일도
일어나지 않습니다. 대신 그 파일을 읽는 순간, 잘못된 내용이 프로그램에 전달되기 전에 멈춥니다.

여기서도 A/B 구조가 도움이 됩니다. 부팅 전에 이미 `A_TRY=1`이 저장되어 있고, A는 정상 확인을 받지 못한 채 재부팅됐으니, 다음 부팅은 B로
넘어갑니다.

```text
ab: ORDER=A B A=1/1 B=1/1 -> slot B
rootfs: release 2.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

손상을 발견했을 때의 동작은 고를 수 있습니다.

| 옵션 | 동작 | 언제 |
|---|---|---|
| (기본) | 그 읽기만 I/O 오류 | 반쯤 고장 난 상태로 계속 돌 수 있어서 추천하지 않음 |
| `--restart-on-corruption` | 바로 재부팅 | 로그를 남길 시간이 없음 |
| `--panic-on-corruption` | 커널 패닉 | `panic=5`와 같이 쓰면 메시지를 남기고 재부팅 |
| `--ignore-corruption` | 기록만 하고 계속 | 개발용 |

패닉 메시지가 재부팅 뒤에도 남도록 pstore를 켜 두시는 걸 추천드립니다. [CRA 글](/ko/posts/security/robotics/robot-sec-3-cra-requirements/)에서
본 것처럼 손상은 막는 것뿐만 아니라 보고하는 것까지 요구사항이고, 디스크가 수명을 다해서 비트가 뒤집힌 것과 누가 일부러 바꾼 것을 나중에
구분하려면 기록이 있어야 합니다.

## 업데이트와 엮기

RAUC에서는 부트 파티션을 루트 슬롯의 자식으로 묶으면 둘이 항상 같이 업데이트됩니다.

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

루트 슬롯의 `type`이 `ext4`가 아니라 `raw`인 게 핵심입니다. verity가 붙은 이미지는 한 비트도 바뀌면 안 되는데, ext4는 쓰기 가능하게 한 번
마운트하는 것만으로도 슈퍼블록이 바뀝니다. 설치한 뒤에 슬롯을 마운트해서 설정 파일을 하나 넣어 주는 훅이 있었다면, 그 훅도 없애야 합니다.
기기마다 달라야 하는 값은 데이터 파티션으로 옮기는 수밖에 없습니다.

빌드 순서도 정해집니다.

1. 루트 이미지를 만들고 더 이상 손대지 않습니다.
2. 해시 트리를 붙이고 루트 해시를 얻습니다.
3. 루트 해시를 넣어서 `slot.cfg`를 만듭니다.
4. 커널, initrd, `slot.cfg`에 서명합니다.
5. 부트 이미지와 루트 이미지를 한 번들로 묶어서 RAUC 서명을 합니다.

서명이 두 겹인 게 낭비처럼 보일 수 있는데 역할이 다릅니다. RAUC의 서명은 설치하는 순간에 "이걸 받아도 되나"를, 부트 체인의 서명은 부팅할
때마다 "지금도 그대로인가"를 확인합니다.

## 남는 틈: 쓰기 가능한 영역

루트가 완전히 고정되고 나면, 공격자가 노릴 곳은 쓰기 가능한 영역으로 좁혀집니다. 대표적인 게 `/etc` 오버레이입니다.
[overlayfs 글](/ko/posts/architecture/os/ota-update/overlayfs/)의 구조라면 upper 디렉터리는 데이터 파티션에 있고, 거기에 `/etc/systemd/system`
유닛 하나를 넣어 두면 verity로 검증된 시스템이 다음 부팅 때 그 유닛을 root로 실행합니다. 루트의 블록은 하나도 바뀌지 않았으니 dm-verity는
할 말이 없습니다.

몇 가지 방법으로 줄일 수 있습니다.

- 오버레이를 `/etc` 전체가 아니라 정말 바뀌어야 하는 파일 몇 개로 좁힙니다. 네트워크 설정이나 호스트 이름 같은 것들입니다.
- 데이터 파티션은 `noexec,nosuid,nodev`로 마운트합니다. 스크립트를 인터프리터로 실행하는 것까지 막지는 못하지만 가장 쉬운 길은 닫힙니다.
- 데이터 파티션에서 읽은 설정은 남이 보낸 입력처럼 검사합니다.
- 디스크를 꺼내서 데이터 파티션을 고치는 것 자체를 막으려면 암호화가 필요합니다.

마지막 항목이 다음 글의 주제입니다. 암호화를 하면 키를 어딘가에 둬야 하는데, 사람이 부팅할 때마다 비밀번호를 쳐 줄 수 없는 기기라면 그 키를
맡길 곳이 TPM입니다. [5편](/ko/posts/security/secure-boot/secure-boot-5-tpm/)에서 이어가겠습니다.

## 참조

- [Linux 커널 문서: dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html)
- [RAUC 문서: Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [RAUC 문서: Reference](https://rauc.readthedocs.io/en/latest/reference.html)
