+++
title = "Secure Boot 2: 자체 PK, KEK, db를 만들어 등록하기"
description = "QEMU와 OVMF에서 자체 Secure Boot 키를 만들고 등록하면서, 키 파일 형식, 등록 순서, Setup Mode에서 User Mode로 넘어가는 순간, 서명된 이미지와 서명 안 된 이미지의 부팅 결과, db 갱신과 dbx 폐기까지 실제 출력으로 정리했습니다."
tags = ["security", "linux", "secure-boot", "uefi", "qemu"]
date = 2026-12-22T20:00:00
+++

[1편](/ko/posts/security/secure-boot/secure-boot-1-chain/)에서 배포판의 기본 구성은 마이크로소프트와 배포판이 서명한 모든 것을 믿는다는
이야기를 했습니다. 정해진 이미지 하나만 돌아야 하는 기기라면 db에 자기 키만 있는 게 맞는데, 이번 글에서는 그 키를 만들어서 등록하고,
정말로 다른 건 전부 거부되는지 확인해 보려고 합니다.

실제 보드에서 처음부터 시도하면 키를 잘못 넣었을 때 굉장히 곤란해지기 때문에, QEMU에서 먼저 해 보시는 걸 추천드립니다. QEMU의 UEFI
펌웨어인 OVMF는 NVRAM이 그냥 파일이라서, 잘못되면 파일을 다시 복사하면 됩니다.

## 준비

Ubuntu 24.04 기준이고, 필요한 패키지는 이렇습니다.

```sh
sudo apt install ovmf qemu-system-x86 openssl efitools sbsigntool uuid-runtime \
    systemd-ukify systemd-boot-efi busybox-static cpio mtools python3-virt-firmware
sudo install -m 644 /boot/vmlinuz-$(uname -r) vmlinuz
```

OVMF는 코드와 변수가 두 파일로 나뉘어 있습니다.

| 파일 | 내용 |
|---|---|
| `OVMF_CODE_4M.secboot.fd` | Secure Boot를 지원하는 펌웨어 코드. 읽기 전용으로 씀 |
| `OVMF_VARS_4M.fd` | 빈 NVRAM. PK가 없으니 Setup Mode |
| `OVMF_VARS_4M.ms.fd` | 마이크로소프트 키가 들어 있는 NVRAM. 일반 PC와 비슷한 상태 |

## 키 만들기

키 세 쌍을 만들고, 펌웨어가 읽는 형식으로 바꿉니다.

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

처음 보면 확장자가 헷갈리는데, 각각의 역할은 이렇습니다.

| 파일 | 무엇인가 |
|---|---|
| `.key` | 개인 키. 기기에는 절대 들어가지 않음 |
| `.crt` | 인증서. 이미지에 서명하거나 서명을 확인할 때 씀 |
| `.esl` | EFI Signature List. 인증서를 UEFI 변수의 형식으로 감싼 것 |
| `.auth` | ESL에 "이 변수를 이렇게 바꿔라"라는 서명을 붙인 것. User Mode에서는 이것만 통과 |

`sign-efi-sig-list`의 `-k`를 보면 1편의 권한 구조가 그대로 드러납니다. PK는 자기 자신으로, KEK는 PK로, db는 KEK로 서명합니다. GUID는 이
목록을 누가 넣었는지 표시하는 이름표라서 아무 값이나 새로 만들어 쓰면 되고, 나중에 자기 항목만 골라 지울 때 쓸모가 있습니다.

RSA 4096이나 ECDSA를 쓰고 싶을 수도 있는데, 펌웨어마다 지원하는 범위가 다릅니다. RSA 2048과 SHA-256은 어디서나 되는 조합이라, 다른
걸 쓰려면 실제 보드에서 먼저 확인해 보셔야 합니다.

## 시험용 이미지

GRUB은 3편에서 다루기로 하고, 여기서는 서명이 통하는지만 보면 되니까 커널, initrd, 커맨드 라인을 EFI 실행 파일 하나로 묶은
UKI(Unified Kernel Image)를 씁니다. Secure Boot 상태만 출력하고 꺼지는 initramfs면 충분합니다.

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

서명은 db 키로만 합니다. PK와 KEK는 변수를 고칠 때만 쓰는 키라서 이미지에 서명할 일이 없습니다. 이제 서명된 것과 안 된 것을 각각 ESP
이미지에 넣습니다. mtools를 쓰면 root 권한이나 마운트 없이 만들 수 있습니다.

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

## 등록하기: 파일에 직접

OVMF에서는 변수 파일에 바로 키를 써넣는 게 가장 빠릅니다.

```sh
virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.fd -o vars.fd \
    --set-pk $GUID PK.crt --add-kek $GUID KEK.crt --add-db $GUID db.crt --sb
```

이제 부팅해 봅니다.

```sh
boot() {
    qemu-system-x86_64 -machine q35,smm=on -cpu max -m 1024 -nographic -net none -no-reboot \
        -global driver=cfi.pflash01,property=secure,value=on \
        -drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
        -drive if=pflash,format=raw,unit=1,file=vars.fd \
        -drive if=virtio,format=raw,file=$1
}
boot signed.img
boot unsigned.img        # 끝낼 때는 Ctrl-A X
```

`smm=on`과 `secure=on`은 빼먹기 쉬운데, 변수 영역을 펌웨어의 SMM 코드만 쓸 수 있게 하는 설정입니다. 이게 없으면 게스트의 OS가 NVRAM
플래시를 직접 고칠 수 있어서 키를 등록하는 의미가 없습니다. 서명된 쪽은 이렇게 나옵니다.

```text
BdsDxe: starting Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
EFI stub: UEFI Secure Boot is enabled.
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
```

서명 안 된 쪽은 커널이 시작조차 하지 못합니다.

```text
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

## 등록하기: Linux에서

실제 기기에는 `virt-fw-vars`가 없으니, 공장에서 키를 넣는 절차는 보통 Setup Mode로 부팅한 Linux에서 efivarfs를 통해 이루어집니다. 빈
NVRAM으로 부팅해서 `efi-updatevar`를 실행하면 이렇게 됩니다.

```console
SetupMode=1
SecureBoot=0
# efi-updatevar -f /keys/db.auth db
# efi-updatevar -f /keys/KEK.auth KEK
# efi-updatevar -f /keys/PK.auth PK
SetupMode=0
SecureBoot=0
```

순서가 중요합니다. PK를 쓰는 순간 Setup Mode가 끝나기 때문에 db와 KEK를 먼저 넣고 PK를 마지막에 넣습니다. 반대로 하면 그 뒤로는 매번
올바른 서명이 있어야 하고, 준비한 `.auth`에 실수가 있었다면 펌웨어 설정에서 키를 지우고 다시 시작해야 합니다. 마지막 줄의
`SecureBoot=0`도 정상인데, 이 값은 이번 부팅이 검증을 거쳤는지를 나타내는 것이라 재부팅해야 1이 됩니다.

:::tip initramfs에서 efitools를 쓴다면
`efi-updatevar`는 내부에서 `mount -l`을 셸로 실행하고 `/tmp`에 임시 파일을 만듭니다. BusyBox의 `mount`에는 `-l`이 없어서 그대로
쓰면 사용법만 출력하고 실패하기 때문에, 진짜 `mount`와 `/bin/sh`, 그리고 `/tmp` 디렉터리를 같이 넣어야 합니다.
:::

## 무엇이 거부되는가

자체 키를 등록한 상태에서 여러 가지를 부팅하면 결과는 이렇습니다.

| 부팅한 것 | 결과 |
|---|---|
| db 키로 서명한 이미지 | 부팅됨 |
| 서명 안 된 같은 이미지 | `Access Denied` |
| 서명한 뒤 커맨드 라인의 글자 하나를 바꾼 이미지 | `Access Denied` |
| 마이크로소프트가 서명한 Ubuntu shim | `Access Denied` |
| 등록하지 않은 다른 키로 서명한 이미지 | `Access Denied` |

세 번째 줄은 커맨드 라인이 UKI 안에 들어 있어서 같이 서명됐기 때문에 나온 결과입니다. 1편에서 본 배포판 구성이라면 `grub.cfg`를 고쳐서
그대로 통과했을 변경입니다. 네 번째 줄은 1편에서 문제로 남겨 둔 "정상적인 Ubuntu 설치 USB"가 더 이상 부팅되지 않는다는 뜻입니다.

## User Mode에서 키 바꾸기

기기를 내보낸 뒤에도 키는 바뀔 수 있어야 합니다. 등록이 끝난 시스템에서 root로 이것저것 시도해 보면 이렇습니다.

```console
# efi-updatevar -a -f db2-append.auth db
Failed to update db: Operation not permitted
# lsattr db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
----i----------------- db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
```

올바르게 서명한 갱신인데도 실패하는데, 이건 펌웨어가 거부한 게 아니라 커널이 막은 것입니다. efivarfs는 `rm -rf`로 NVRAM을 날려 기기를
못 쓰게 만드는 사고를 막으려고 변수 파일에 변경 금지(immutable) 속성을 걸어 둡니다. `/sys/firmware/efi/efivars`에서 속성을 풀고 다시
해 보면 그제야 펌웨어의 판단이 나옵니다.

```console
# chattr -i db-* PK-*
# efi-updatevar -a -e -f db2.esl db              # 서명 없는 ESL
Can't update variable in User Mode without a key
# efi-updatevar -f someone-else.auth PK          # 다른 사람의 키로 서명한 PK
Cannot write to PK, wrong filesystem permissions
# efi-updatevar -a -f db2-append.auth db         # KEK로 서명한 추가
#
```

두 번째 오류는 메시지가 파일 권한 문제처럼 보여서 헷갈리지만, 펌웨어가 서명을 확인하고 거부한 것을 도구가 그렇게 옮긴 것입니다. 이후에
NVRAM을 열어 보면 PK는 원래 것 그대로 남아 있습니다. 결국 root 권한이 있어도 KEK의 개인 키가 없으면 허용 목록을 바꿀 수 없다는 게
핵심입니다.

추가용 갱신은 `-a`를 붙여서 만듭니다. `-a` 없이 만들면 기존 db를 통째로 바꾸는 갱신이 되니까 주의하셔야 합니다.

```sh
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt db db2.esl db2-append.auth
```

키를 교체할 때는 새 키를 먼저 추가하고, 새 키로 서명한 이미지가 모든 기기에 퍼진 다음에 옛 키를 빼는 순서가 됩니다. 이 과정은 A/B
업데이트와 얽혀 있어서 6편에서 따로 다룰 생각입니다.

## dbx로 폐기하기

이미 서명한 이미지를 못 쓰게 하려면 그 해시를 dbx에 넣습니다.

```sh
hash-to-efi-sig-list test.signed.efi revoke.esl
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt dbx revoke.esl revoke.auth
```

적용하고 재부팅하면, 조금 전까지 잘 뜨던 서명된 이미지가 `Access Denied`로 거부됩니다. 그런데 여기서 한 가지 더 볼 만한 게 있는데,
방금 db에 추가한 두 번째 키로 같은 이미지에 다시 서명해도 역시 거부됩니다. 내용이 다른 이미지를 두 번째 키로 서명하면 잘 부팅되니 키가
잘못된 건 아닙니다.

이유는 1편에서 본 Authenticode 해시입니다. 해시를 계산할 때 서명을 빼기 때문에 서명 전, 첫 번째 키로 서명한 것, 두 번째 키로 서명한 것이
모두 같은 해시를 갖게 됩니다. 그래서 해시로 하는 폐기는 "이 서명"이 아니라 "이 내용"을 막는 것이고, 취약한 커널을 막을 때는 바로 이게 원하는
동작입니다. 반대로 키가 유출됐다면 해시를 하나하나 넣는 걸로는 끝이 없으니, 인증서 자체를 dbx에 넣거나 db에서 빼야 합니다.

## 실제 보드로 옮길 때

QEMU에서 되는 걸 확인했더라도 실제 하드웨어에서는 몇 가지를 더 챙기셔야 합니다.

- 펌웨어 설정 비밀번호: 펌웨어 설정 화면에 들어갈 수 있는 사람은 Secure Boot를 끄거나 키를 지울 수 있습니다. 비밀번호를 걸지 않으면
  지금까지 한 일이 키보드 하나로 무력화됩니다.
- Option ROM: 그래픽 카드나 네트워크 카드에 들어 있는 펌웨어 드라이버도 Secure Boot의 검사를 받는데, 대부분 마이크로소프트의 키로 서명되어
  있습니다. db에서 그 키를 빼면 화면이 안 나오거나 카드가 동작하지 않을 수 있으니, 어떤 장치가 Option ROM을 쓰는지 먼저 확인해야 합니다.
  필요한 것만 해시로 db에 넣는 방법도 있습니다.
- 원래 키 백업: 등록하기 전에 `efi-readvar -v db -o db.old.esl`처럼 네 변수를 모두 저장해 둡니다. 펌웨어에 "공장 초기 키 복원" 메뉴가
  있는지도 확인해 두시면 좋습니다.
- 개인 키 보관: 위에서 만든 `.key`는 암호도 걸려 있지 않은 시험용입니다. 제품의 PK와 KEK는 거의 쓸 일이 없으니 오프라인에 두고, 자주
  쓰는 db 키는 HSM이나 서명 전용 서비스 뒤에 두는 게 일반적입니다.

여기까지 하면 펌웨어는 우리가 서명한 것만 실행합니다. 하지만 시험용으로 쓴 UKI는 슬롯을 고르지 못하기 때문에, A/B 업데이트를 하려면
[GRUB](/ko/posts/unix/boot/grub-ab/)처럼 상태를 읽고 판단하는 부트로더가 필요합니다. 그런데 GRUB은 설정을 파일에서 읽고, 그 파일은 서명되지
않은 ESP에 있습니다. 3편에서는 설정까지 품은 서명된 GRUB을 만들고, GRUB이 커널을 검증하게 하는 방법을 다뤄 보겠습니다.

## 참조

- [UEFI 사양: Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Linux 커널 문서: efivarfs](https://docs.kernel.org/filesystems/efivarfs.html)
