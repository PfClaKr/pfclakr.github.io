+++
title = "Secure Boot 3: 설정까지 품은 서명된 GRUB"
description = "서명되지 않은 ESP에서 grub.cfg를 읽는 문제를, 슬롯 선택기와 공개 키를 이미지 안에 넣은 서명된 GRUB으로 풀고, 커널, initrd, 커맨드 라인까지 서명으로 확인하게 만드는 방법과 그 과정에서 걸리기 쉬운 함정들을 QEMU 실습으로 정리했습니다."
tags = ["security", "linux", "secure-boot", "grub", "boot"]
date = 2026-12-22T21:00:00
+++

[2편](/ko/posts/security/secure-boot/secure-boot-2-own-keys/)까지 해서 펌웨어는 우리가 서명한 실행 파일만 부팅하게 됐습니다. 그런데 A/B
업데이트를 하려면 [슬롯을 고르는 GRUB](/ko/posts/unix/boot/grub-ab/)이 필요하고, GRUB은 해야 할 일을 `grub.cfg`에서 읽습니다. GRUB에
서명을 해도 이 파일이 서명되지 않은 ESP에 있으면, ESP를 고칠 수 있는 사람은 커널 커맨드 라인에 `init=/bin/sh`를 넣는 것만으로 root 셸을
얻게 됩니다.

저도 회사에서 자체 키, 서명된 GRUB과 커널, dm-verity까지는 적용해서 쓰고 있습니다. 다만 이 글의 구성과 설정은 회사 것이 아니라 설명을 위해
QEMU에서 새로 만든 것입니다.

## 무엇을 확인해야 하나

부팅 중에 GRUB이 읽는 것들을 하나씩 보면 이렇습니다.

| 파일 | 고칠 수 있으면 생기는 일 | 그래서 |
|---|---|---|
| 슬롯 선택기 | 원하는 명령을 실행 | GRUB 이미지 안에 넣어서 같이 서명 |
| `grubenv` | 슬롯 순서와 시도 횟수를 바꿈 | 쓰기 가능하게 두고, 읽는 변수를 제한 |
| 슬롯의 부트 설정 | 커널 커맨드 라인을 바꿈 | 서명 확인 |
| `vmlinuz` | 다른 커널을 실행 | 서명 확인 |
| `initrd.img` | 루트를 올리기 전에 원하는 코드를 실행 | 서명 확인 |

`grubenv`만 예외인 이유는 GRUB과 Linux가 둘 다 여기에 써야 하기 때문입니다. 매번 바뀌는 파일에 서명할 수는 없으니, 이걸로 할 수 있는
최악의 일이 "서명된 두 슬롯 중 하나를 고르는 것"에 그치게 만드는 게 목표입니다.

나머지를 확인하는 방법은 크게 두 가지입니다.

| | GPG 서명 확인 | UKI 체인로드 |
|---|---|---|
| 확인하는 쪽 | GRUB이 `.sig` 파일로 | 펌웨어가 db로 |
| 묶는 단위 | 파일마다 | 커널, initrd, 커맨드 라인을 한 파일로 |
| 키 | GRUB에 넣는 GPG 공개 키가 하나 더 필요 | db 키 하나로 충분 |
| 커맨드 라인에 슬롯 이름 넣기 | GRUB 변수로 가능 | 서명할 때 고정됨 |

RAUC처럼 `rauc.slot=A`를 커맨드 라인으로 받는 구조라면 GPG 쪽이 자연스럽게 이어져서, 이번 글은 그쪽을 중심으로 합니다. UKI는 글 뒤쪽에서
따로 보겠습니다.

## 디스크 구성

| 파티션 | 내용 |
|---|---|
| `ESP` | 서명된 GRUB, `grubenv` |
| `boot_A`, `boot_B` | 커널, initrd, 슬롯 설정 `slot.cfg`, 각각의 `.sig` |
| `rootfs_A`, `rootfs_B` | 루트 파일시스템과 해시 트리 |

기존 A/B 글에서는 커널이 루트 파일시스템 안의 `/boot`에 있었는데, 여기서는 따로 뺐습니다. 4편에서 커맨드 라인에 루트 파일시스템의 해시를
넣게 되는데, 루트의 해시를 루트 안에 넣을 수는 없기 때문입니다.

## GRUB 안에 넣을 설정

선택기 자체는 A/B 글의 것과 거의 같습니다.

```bash
# embedded.cfg: 서명된 GRUB 이미지 안에 들어간다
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

이걸 GPG 공개 키와 함께 GRUB 이미지 하나로 묶고, db 키로 서명합니다. `grub-mkstandalone`은 설정과 모듈을 이미지 안의 memdisk에 넣어
주는데, memdisk는 이미지와 함께 이미 서명된 것이라 GRUB이 따로 검사하지 않습니다.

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

`--pubkey`로 키를 넣으면 GRUB은 설정을 읽기 전부터 `check_signatures=enforce` 상태가 되고, 그 뒤로 여는 모든 파일에 `.sig`를 요구합니다.
`--install-modules`로 모듈을 필요한 것만 넣은 건 크기 때문이기도 하지만, 쓰지 않는 코드를 부팅 경로에서 빼는 의미가 더 큽니다.

## 슬롯에 서명하기

슬롯마다 들어가는 파일은 세 개이고, 각각에 분리된 서명을 만듭니다.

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

커널에는 서명이 두 개 들어갑니다. `.sig`는 GRUB이 파일을 읽을 때 확인하고, 파일 안의 db 서명은 GRUB이 커널을 시작시키려고 펌웨어에 넘길
때 확인합니다. 하나만 빠져도 부팅되지 않습니다.

이대로 부팅하면 이렇게 나옵니다.

```text
BdsDxe: starting Boot0001 "UEFI Misc Device" from PciRoot(0x0)/Pci(0x2,0x0)
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
```

## 걸리기 쉬운 것들

여기까지가 정답이고, 정답에 이르기 전에 걸리는 부분들이 있습니다. 하나하나가 작아 보여도 그냥 두면 서명을 한 의미가 없어지는 것들입니다.

### `load_env`에는 변수 이름을 꼭 적는다

`--skip-sig`는 grubenv만 서명 없이 읽게 하는 옵션이라 필요합니다. 문제는 변수 이름을 안 적었을 때인데, 그러면 grubenv에 있는 모든 변수가
그대로 GRUB 변수가 됩니다. grubenv는 누구나 고칠 수 있는 파일이라, 여기에 `check_signatures=no` 한 줄을 넣어 두면 서명 확인이 꺼집니다.

실제로 이름을 뺀 설정으로 실험해 보면, 서명이 맞지 않는 `slot.cfg`가 거부되지 않고 실행됩니다. 이때는 Secure Boot가 켜져 있으면 GRUB이
스스로 들어가는 lockdown 상태가 커널 로딩 단계에서 한 번 더 막아 주긴 했습니다.

```text
error: verification requested but nobody cares: /vmlinuz.
```

그래도 공격자의 GRUB 명령이 실행된 다음이니, 이 방어선에 기대지 말고 이름을 적는 게 맞습니다. 이름을 적은 설정에서는 같은 grubenv로
부팅해도 아무 영향이 없습니다.

### GRUB 스크립트는 실패해도 다음 줄로 간다

`linux`, `initrd`, `boot`를 세 줄로 그냥 적으면, initrd의 서명이 틀렸을 때 GRUB은 오류를 출력하고 다음 줄의 `boot`를 실행합니다. 결과는
initrd 없이 부팅된 커널입니다. 위의 `slot.cfg`가 `if`로 감싸져 있는 건 이것 때문이고, 감싸고 나면 원하는 대로 멈춥니다.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
error: bad signature.
No bootable slot, rebooting
```

### `--disable-shim-lock`이 없으면 커널을 못 읽는다

Secure Boot가 켜져 있으면 GRUB은 기본적으로 shim에게 커널 검증을 부탁하려고 합니다. 자체 키를 쓰면서 shim을 뺐으니 부탁할 상대가 없고,
이런 오류가 납니다.

```text
error: shim_lock protocol not found.
```

shim 없이 쓰겠다고 이미지에 표시하는 게 이 옵션입니다. 대신 `--pubkey`까지 빼면 검증할 주체가 아무도 없게 되는데, 이때는 GRUB이 커널을
읽지 않습니다. 위에서 본 `nobody cares`가 그 메시지입니다.

### `search --file`도 서명을 요구한다

ESP를 찾을 때 `search --file /EFI/BOOT/grubenv`를 쓰면 파일을 실제로 열어 보기 때문에, `.sig`가 없다고 실패합니다. 파일을 열지 않는
`--label`을 쓰면 됩니다. 라벨은 누구나 흉내 낼 수 있지만, 가짜 디스크를 찾아가더라도 그 안의 파일은 어차피 서명을 통과해야 합니다.

### 셸로 떨어지지 않게 한다

GRUB 셸을 쓸 수 있는 사람은 `set check_signatures=no`를 칠 수 있습니다. 설정이 끝까지 실행되고 나면 GRUB은 메뉴나 셸로 넘어가기 때문에
마지막 줄을 `reboot`로 막아 두었고, 거기에 더해 `superusers`를 지정했습니다. 비밀번호를 정하지 않은 사용자를 지정하면 아무도 로그인할 수
없습니다. `reboot`를 일부러 빼고 비교해 보면 차이가 보입니다.

| 설정 | 부팅할 슬롯이 없을 때 |
|---|---|
| `superusers` 없음 | `grub>` 셸이 그대로 열림 |
| `superusers=nobody` | `Enter username:`에서 멈춤 |

## 공격해 보기

완성된 디스크에서 하나씩만 바꾸면 이렇게 됩니다.

| 바꾼 것 | 결과 |
|---|---|
| `slot.cfg`에 `init=/bin/sh` 추가 | 실행되지 않고 재부팅 |
| `initrd.img` 끝에 1바이트 추가 | `bad signature` |
| GPG 서명은 맞지만 db 서명이 없는 커널 | `cannot load image` |
| `grubenv`에 `check_signatures=no` 추가 | 무시됨 |

시도할 때마다 `A_TRY=1`이 먼저 저장되기 때문에, 슬롯 A가 이렇게 거부되면 다음 부팅은 B로 넘어갑니다. 공격을 막는 장치와 업데이트 실패를
복구하는 장치가 같은 길을 쓰는 셈입니다.

## 다른 길: UKI

GRUB은 슬롯만 고르고, 나머지는 2편에서 만든 UKI에 맡기는 방법도 있습니다. `chain` 모듈을 추가하고 `slot.cfg`를 이렇게 바꿉니다.

```bash
if chainloader /uki.efi; then boot; fi
```

이 경우 UKI를 검사하는 건 펌웨어의 db이고, db 서명이 없는 UKI는 `cannot load image`로 거부됩니다. 묶는 단위가 하나라서 initrd만 빠지는 식의
실수가 생길 수 없다는 게 큰 장점입니다. 대신 커맨드 라인이 서명할 때 고정되기 때문에, 같은 이미지를 A와 B 양쪽에 쓰려면 initramfs가 자기
슬롯을 다른 방법으로 알아내야 합니다. 새로 시작하면서 RAUC와 엮을 필요가 없다면 이쪽이 더 단순합니다.

:::note GRUB 자체의 업데이트
이 글의 구성에서 ESP의 GRUB은 슬롯에 속하지 않습니다. 업데이트가 거의 필요 없도록 작게 유지하되, 바꿔야 할 때의 순서는 6편에서 다룹니다.
:::

여기까지 해서 전원이 켜진 순간부터 커널과 initrd, 커맨드 라인까지 전부 서명으로 이어졌습니다. 하지만 정작 우리 프로그램이 들어 있는 루트
파일시스템은 아직 아무도 확인하지 않습니다. [4편](/ko/posts/security/secure-boot/secure-boot-4-dm-verity/)에서는 위의 커맨드 라인에 해시
하나를 더해서 루트 전체를 이 사슬에 연결해 보겠습니다.

## 참조

- [GRUB 매뉴얼: Using digital signatures](https://www.gnu.org/software/grub/manual/grub/html_node/Using-digital-signatures.html)
- [GRUB 매뉴얼: UEFI secure boot and shim](https://www.gnu.org/software/grub/manual/grub/html_node/UEFI-secure-boot-and-shim.html)
- [GRUB 매뉴얼: Lockdown](https://www.gnu.org/software/grub/manual/html_node/Lockdown.html)
- [RAUC 문서: Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [UAPI Group: Unified Kernel Images](https://uapi-group.org/specifications/specs/unified_kernel_image/)
