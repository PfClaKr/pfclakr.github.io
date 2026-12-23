+++
title = "Secure Boot 1: 펌웨어는 무엇을 보고 부팅을 허락하는가"
description = "UEFI Secure Boot의 신뢰 사슬을 실제 바이너리의 서명으로 따라가면서, PK, KEK, db, dbx가 각각 누구의 키이고 무엇을 정하는지, 배포판이 shim을 끼워 넣는 이유, 그리고 이 사슬이 막아 주는 것과 막아 주지 않는 것을 정리했습니다."
tags = ["security", "linux", "secure-boot", "uefi"]
date = 2026-12-21T20:00:00
+++

[업데이트 체인 글](/ko/posts/security/robotics/robot-sec-10-update-chain/)의 마지막 고리는 로봇 자신이었습니다. 번들 서명을 아무리
꼼꼼하게 검사해도, 검사하는 프로그램과 키링이 들어 있는 디스크를 누군가 바꿔 버리면 의미가 없어지는데, 그걸 막으려면 전원이 켜진
직후부터 "지금 실행하려는 게 우리가 만든 것인가"를 확인해야 합니다. x86에서 그 첫 확인을 맡는 게 UEFI Secure Boot입니다.

이 시리즈에서는 Secure Boot를 원리부터 시작해서 자체 키 등록, 서명된 GRUB과 커널, dm-verity, TPM, 그리고 키 관리까지 여섯 편으로
나눠 정리해 보려고 합니다. 이번 글은 명령을 따라 하기보다 사슬이 어떻게 이어지는지를 보는 글입니다. 글에 나오는 출력은 모두 Ubuntu
24.04의 패키지와 QEMU의 UEFI 펌웨어(OVMF)에서 실제로 나온 것들입니다.

## 서명은 파일 안에 있다

[부팅 1편](/ko/posts/unix/boot/boot-1-firmware/)에서 본 것처럼 UEFI의 부트로더는 ESP에 놓인 PE/COFF 실행 파일입니다. Secure Boot의
서명은 별도 파일이 아니라 이 실행 파일의 끝에 붙어 있고, 헤더의 인증서 테이블 항목이 그 위치를 가리킵니다. 그래서 서명된 파일은
`sbverify`로 바로 들여다볼 수 있습니다.

```console
$ sbverify --list shimx64.efi.signed.latest
signature 1
image signature issuers:
 - /C=US/ST=Washington/L=Redmond/O=Microsoft Corporation/CN=Microsoft Corporation UEFI CA 2011
image signature certificates:
 - subject: /C=US/.../CN=Microsoft Windows UEFI Driver Publisher
   issuer:  /C=US/.../CN=Microsoft Corporation UEFI CA 2011
```

서명 대상은 파일 전체의 해시가 아니라 Authenticode 해시입니다. 서명을 붙이면 달라질 수밖에 없는 부분, 즉 헤더의 체크섬과 인증서
테이블 항목, 그리고 인증서 자체를 빼고 계산한 값인데, 덕분에 같은 바이너리는 서명을 하기 전이나 한 뒤나, 누구의 키로 서명하든 해시가
같습니다. 사소해 보이지만 뒤에 나오는 폐기 목록을 이해할 때 중요한 성질입니다.

## 네 개의 변수

펌웨어가 서명을 판단하는 기준은 NVRAM에 있는 UEFI 변수 네 개입니다.

| 변수 | 이름 | 담는 것 | 바꾸려면 |
|---|---|---|---|
| `PK` | Platform Key | 이 기기의 주인. 한 개만 들어감 | 지금 PK의 서명 |
| `KEK` | Key Exchange Key | db와 dbx를 갱신할 수 있는 키들 | PK의 서명 |
| `db` | 허용 목록 | 실행을 허락하는 인증서와 해시 | KEK의 서명 (PK도 가능) |
| `dbx` | 금지 목록 | 실행을 막는 인증서와 해시 | KEK의 서명 (PK도 가능) |

네 개나 되는 이유는 역할이 다르기 때문입니다. 부팅할 때 실제로 쓰이는 건 db와 dbx뿐이고, PK와 KEK는 "누가 이 목록을 고칠 수
있는가"를 정하는 키입니다. PC에서는 보통 PK가 기기 제조사, KEK가 제조사와 마이크로소프트의 것이라서, 마이크로소프트가 제조사를 거치지
않고도 폐기 목록을 갱신할 수 있습니다.

이 규칙은 PK가 등록되어 있을 때만 적용됩니다. PK가 비어 있으면 펌웨어는 Setup Mode이고, 이때는 누구나 키를 써넣을 수 있습니다. PK를
쓰는 순간 User Mode로 바뀌면서 그 뒤로는 서명된 갱신만 받습니다. 2편에서 이 전환을 직접 보게 됩니다.

말로만 보면 추상적이니 일반 PC처럼 마이크로소프트 키가 들어 있는 OVMF의 변수 파일을 열어 보겠습니다.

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

(읽기 쉽게 해당 변수의 subject 줄만 남겼습니다.) db의 인증서들은 용도가 나뉘어 있습니다. 이름에 Windows가 들어간 것은 Windows
부트로더용이고, UEFI CA는 마이크로소프트가 다른 회사의 바이너리에 서명해 줄 때 쓰는 키입니다. Linux의 shim이 여기에 해당합니다.

## 판단 순서

펌웨어가 실행 파일 하나를 받으면 이런 순서로 판단합니다.

```mermaid
flowchart TD
    A[EFI 실행 파일] --> B{dbx에 해시나<br/>인증서가 있나}
    B -- 있음 --> X[거부]
    B -- 없음 --> C{db에 해시가 있거나<br/>db의 인증서로 이어지는 서명인가}
    C -- 아님 --> X
    C -- 맞음 --> R[실행]
```

dbx가 항상 db를 이깁니다. 서명이 유효하더라도 금지 목록에 있으면 실행되지 않는데, 이미 서명해서 내보낸 바이너리에서 취약점이
나왔을 때 되돌릴 방법이 이것뿐이기 때문입니다.

정말로 내용까지 확인하는지 보기 위해, 위의 shim 파일에서 코드 영역의 비트 하나만 뒤집은 다음 부팅해 보면 이렇게 됩니다.

```text
BdsDxe: loading Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

서명이 아예 없는 파일을 넣어도 결과는 똑같이 `Access Denied`입니다. 펌웨어 입장에서는 둘 다 허락할 근거가 없는 파일일 뿐입니다.

## 왜 shim이 필요한가

db에 마이크로소프트 키만 있다면, Linux 배포판은 커널이나 GRUB을 업데이트할 때마다 마이크로소프트의 서명을 받아야 합니다. 보안
업데이트를 그렇게 내보낼 수는 없기 때문에, 배포판은 거의 바뀌지 않는 작은 프로그램인 shim만 마이크로소프트에 보내서 서명을 받습니다.
그리고 shim 안에 배포판 자신의 인증서를 넣어 두고, 그 뒤부터는 shim이 배포판 키로 검사를 이어받습니다. Ubuntu의 shim에서 이 인증서를
꺼내 보면 이렇습니다.

```console
$ openssl x509 -inform DER -in vendor.der -noout -subject
subject=C = GB, ST = Isle of Man, L = Douglas, O = Canonical Ltd., CN = Canonical Ltd. Master Certificate Authority
```

GRUB과 커널에 붙은 서명의 발급자가 바로 이 인증서입니다. 정리하면 사슬은 이렇게 이어집니다.

| 실행되는 것 | 서명한 쪽 | 검사하는 쪽 | 검사 기준 |
|---|---|---|---|
| `shimx64.efi` | Microsoft UEFI CA | 펌웨어 | `db`, `dbx` |
| `grubx64.efi` | Canonical | shim | shim에 내장된 인증서, MOK, `db` |
| `vmlinuz` | Canonical | GRUB이 shim에 부탁 | 위와 같음 |
| 커널 모듈 | 커널 빌드 때의 키, 또는 MOK | 커널 | 커널 키링 |

shim 뒤에 서명되지 않은 GRUB을 놓으면, 이번에는 펌웨어가 아니라 shim이 거부합니다. 펌웨어 로그에는 shim이 정상적으로 시작됐다고
나오고, 화면에는 shim이 그린 오류 상자가 뜹니다. 부팅 문제를 볼 때 어느 단계가 거부했는지 구분하는 단서가 됩니다.

```text
                    ERROR
Verification failed: (0x1A) Security Violation
```

표에 나온 MOK(Machine Owner Key)는 shim이 따로 관리하는 허용 목록입니다. 펌웨어의 db를 건드리지 않고도 사용자가 자기 키를 추가할 수
있게 해 주는 것으로, DKMS로 직접 빌드한 모듈에 서명할 때 쓰는 게 이 키입니다. `mokutil --import`로 신청하면 다음 부팅 때
MokManager 화면에서 직접 승인해야 등록되는데, 원격에서 root를 얻은 사람이 혼자서는 키를 넣지 못하게 하려는 장치입니다.

## 커널이 뜬 다음

커널까지 검증했다고 끝나는 건 아닙니다. root가 서명 안 된 모듈을 넣거나 `/dev/mem`으로 커널 메모리를 고칠 수 있다면, 검증된 커널이
금방 검증되지 않은 커널로 바뀌기 때문입니다. 그래서 Ubuntu와 Debian 같은 배포판의 커널은 Secure Boot가 켜져 있으면 스스로 lockdown
상태로 들어갑니다.

```console
$ dmesg | grep -i 'secure boot'
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
$ cat /sys/kernel/security/lockdown
none [integrity] confidentiality
$ insmod unsigned.ko
insmod: can't insert 'unsigned.ko': Key was rejected by service
```

:::note 직접 빌드한 커널이라면
Secure Boot를 감지해서 자동으로 lockdown을 켜는 건 배포판 커널의 패치이고, 메인라인 커널에는 없는 동작입니다. Ubuntu 커널 설정의
`CONFIG_LOCK_DOWN_IN_SECURE_BOOT=y`가 그 스위치입니다. 메인라인 커널을 직접 빌드해서 쓴다면 커맨드 라인에 `lockdown=integrity`를
넣어서 켜야 합니다.
:::

## 폐기는 생각보다 어렵다

2020년에 공개된 BootHole(CVE-2020-10713)은 GRUB이 `grub.cfg`를 읽는 코드의 버퍼 오버플로였습니다. `grub.cfg`는 서명되지 않은 파일이라서,
ESP에 쓸 수 있는 사람이 정상적으로 서명된 GRUB을 통해 원하는 코드를 실행할 수 있었습니다. 고친 GRUB을 내보내는 것만으로는 부족한데,
공격자가 취약한 옛날 버전을 다시 가져다 놓으면 서명은 여전히 유효하기 때문입니다.

그래서 dbx에 옛 바이너리들을 넣어야 했는데, 배포판마다 버전마다 해시가 하나씩 필요하다 보니 이 사건 하나로 해시가 150개 정도 추가됐습니다.
dbx가 들어가는 NVRAM은 몇십 KB밖에 안 되는 공간이라 계속 이렇게 할 수는 없었습니다. 이걸 계기로 shim에 들어간 게 SBAT입니다. 바이너리마다
구성 요소의 이름과 세대 번호를 넣어 두고, "grub은 몇 세대 이상만 허용"처럼 숫자 하나로 옛 버전을 한꺼번에 막는 방식입니다.

```console
$ objcopy -O binary --only-section=.sbat grubx64.efi.signed sbat.csv && head -3 sbat.csv
sbat,1,SBAT Version,sbat,1,https://github.com/rhboot/shim/blob/main/SBAT.md
grub,5,Free Software Foundation,grub,2.12,https://www.gnu.org/software/grub/
grub.ubuntu,2,Ubuntu,grub2,2.12-1ubuntu7.3,https://www.ubuntu.com/
```

SBAT을 검사하는 건 펌웨어가 아니라 shim이라는 점은 기억해 두시는 걸 추천드립니다. shim을 빼고 자체 키로 부트로더를 직접 서명하면 이
폐기 방식도 같이 없어지고, 옛 버전을 막는 일은 dbx나 키 교체로 직접 해결해야 합니다.

## 2011년 인증서가 만료됐다

마이크로소프트의 2011년 인증서들은 2026년에 만료됐습니다. KEK CA 2011이 6월 24일, UEFI CA 2011이 6월 27일, Windows Production PCA
2011이 10월 19일입니다. 그렇다고 그날부터 부팅이 안 되는 건 아닌데, 펌웨어는 보통 부팅할 때 인증서의 만료일을 따지지 않기 때문입니다.
위의 shim은 2011년 CA로만 서명되어 있고, 만료 뒤인 12월에 OVMF에서 부팅해도 문제없이 GRUB까지 올라갔습니다.

달라지는 건 앞으로 나올 바이너리입니다. 새 shim은 2023년 키로만 서명할 수 있으니, db에 2023년 인증서가 없는 오래된 기기는 언젠가 새
shim을 받아들이지 못하게 되고, 반대로 2023년 인증서만 들어 있는 새 기기는 옛 shim을 거부합니다. 오래 쓰는 제품이라면 db에 무엇이 들어
있는지 확인해 둘 만합니다.

```sh
mokutil --db | grep -E 'Subject:|Not After'
```

## 막아 주는 것과 막아 주지 않는 것

| 상황 | Secure Boot만으로 |
|---|---|
| ESP의 부트로더를 다른 걸로 교체 | 막음 |
| 서명 안 된 커널로 부팅 | 막음 |
| USB로 서명 안 된 OS 부팅 | 막음 |
| USB로 배포판의 정상 설치 이미지 부팅 | 못 막음. 마이크로소프트 키가 db에 있으면 그것도 정상 서명 |
| initrd나 `grub.cfg`를 고쳐서 커맨드 라인 변경 | 못 막음. 배포판 구성에서는 서명 대상이 아님 |
| 루트 파일시스템의 파일을 수정 | 못 막음 |
| 디스크를 꺼내서 읽기 | 못 막음. 암호화는 다른 문제 |
| 이미 실행 중인 서비스의 취약점 | 못 막음 |

가운데 있는 두 줄이 제품을 만드는 입장에서는 가장 중요합니다. 배포판의 기본 구성은 어떤 하드웨어에서도 설치가 되게 하려고 만든 것이라서,
마이크로소프트가 서명한 모든 것과 배포판이 서명한 모든 것을 믿습니다. 노트북이라면 적절한 선택이지만, 정해진 이미지 하나만 돌아야 하는
로봇이나 키오스크라면 너무 넓습니다. 디스크를 손에 쥔 사람이 Ubuntu 설치 USB로 부팅해서 루트 파티션을 고칠 수 있다면, Secure Boot가
켜져 있다는 사실이 별로 도움이 되지 않습니다.

그래서 남은 글에서는 두 방향으로 이 틈을 좁혀 보려고 합니다. 하나는 db에서 남의 키를 빼고 자기 키만 넣어서 "누가 서명한 걸 믿을
것인가"를 좁히는 것이고, 다른 하나는 initrd, 커맨드 라인, 루트 파일시스템까지 서명 안으로 끌어들여서 "어디까지 확인할 것인가"를 넓히는
것입니다. [2편](/ko/posts/security/secure-boot/secure-boot-2-own-keys/)에서는 앞의 것부터, QEMU 안에서 직접 키를 만들고 등록해
보겠습니다.

## 참조

- [UEFI 사양: Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Red Hat: 2026 Secure Boot certificate changes](https://access.redhat.com/node/7128933)
- [Debian Wiki: SecureBoot/CAChanges](https://wiki.debian.org/SecureBoot/CAChanges)
- [LWN: 2011년 UEFI CA 만료](https://lwn.net/Articles/1079808/)
- [Ubuntu: BootHole](https://ubuntu.com/security/vulnerabilities/boothole)
- [Oracle: CVE-2020-10713 (BootHole)](https://blogs.oracle.com/linux/post/an-inside-look-at-cve-2020-10713-aka-the-grub2-boothole)
- [shim: SBAT](https://github.com/rhboot/shim/blob/main/SBAT.md)
