+++
title = "Secure Boot 5: TPM으로 데이터 파티션 잠그기"
description = "사람이 비밀번호를 쳐 줄 수 없는 기기에서 디스크 암호화 키를 TPM에 맡기는 방법을 다룹니다. PCR이 무엇을 측정하는지, PCR 7에 봉인했을 때 어떤 변경에 열리고 어떤 변경에 잠기는지를 QEMU와 swtpm으로 확인한 결과와, 도입하기 전에 정해야 할 것들을 정리했습니다."
tags = ["security", "linux", "secure-boot", "tpm", "luks"]
date = 2026-12-22T23:00:00
+++

[4편](/ko/posts/security/secure-boot/secure-boot-4-dm-verity/)까지의 사슬은 기기가 우리 소프트웨어만 실행하게 해 줍니다. 하지만 디스크를
꺼내서 다른 컴퓨터에 꽂는 사람한테는 아무 소용이 없습니다. 루트에는 비밀이 없으니 읽혀도 괜찮지만, 데이터 파티션에는 Wi-Fi 비밀번호,
인증서의 개인 키, 고객 환경의 로그 같은 것들이 들어 있고, 읽는 것뿐만 아니라 고칠 수도 있습니다.

암호화는 LUKS로 하면 되는데, 문제는 키입니다. 사람이 매번 입력할 수 없으니 기기 안 어딘가에 있어야 하고, 디스크에 같이 두면 디스크와 함께
도난당합니다. 이 키를 맡길 곳이 TPM입니다.

이번 글의 결과는 모두 QEMU와 소프트웨어 TPM(swtpm)으로 확인한 것입니다.

## PCR: 지금까지 무엇이 실행됐는가

TPM에는 PCR(Platform Configuration Register)이라는 레지스터가 있습니다. 값을 직접 쓸 수는 없고 "지금 값에 이걸 더해서 다시 해시"만 할 수
있어서, 전원이 켜진 뒤에 일어난 일을 순서대로 다 겪어야만 같은 값이 나옵니다. 부팅의 각 단계는 다음 단계를 실행하기 전에 그 해시를 PCR에
기록합니다.

| PCR | 기록되는 것 |
|---|---|
| 0, 2 | 펌웨어 코드, Option ROM |
| 4 | 부트로더 같은 EFI 실행 파일 |
| 7 | Secure Boot 상태. PK, KEK, db, dbx와, 이미지를 허락한 인증서 |
| 8 | GRUB이 실행한 명령과 커널 커맨드 라인 |
| 9 | GRUB이 읽은 파일, initrd |

Secure Boot와는 하는 일이 다릅니다. Secure Boot는 서명이 틀리면 실행을 막고, TPM은 막지 않고 기록만 합니다. 대신 "PCR이 이 값일 때만 이
비밀을 내준다"는 조건을 걸어서 비밀을 맡길 수 있고, 이걸 봉인(seal)이라고 합니다. 3편의 GRUB이 PCR 8과 9를 기록하게 하려면
`grub-mkstandalone`의 `--modules`에 `tpm`을 추가해야 합니다.

## 봉인하기

systemd에 들어 있는 `systemd-cryptenroll`이 이 과정을 한 줄로 해 줍니다. LUKS2 볼륨에 TPM으로 여는 키 슬롯을 하나 더 추가하는 명령입니다.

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

임의로 만든 키가 TPM 안의 키로 암호화되어 LUKS 헤더에 저장되고, 열 때는 TPM이 PCR을 확인한 다음 풀어 줍니다. 원래 있던 비밀번호는 슬롯 0에
그대로 남아 있습니다.

:::tip initramfs에 넣을 때
TPM 라이브러리(`libtss2-esys`, `libtss2-rc`, `libtss2-mu`, `libtss2-tcti-device`)와
`cryptsetup/libcryptsetup-token-systemd-tpm2.so`는 실행 중에 불러오는 파일이라 `ldd`에 나오지 않습니다. 빠져 있으면
아무 메시지 없이 실패하기도 하는데, `cryptsetup --debug`를 붙이면 어떤 파일을 찾다가 실패했는지 보입니다.
:::

## 어떤 PCR에 묶을까

PCR을 많이 묶을수록 안전할 것 같지만, 정상적인 업데이트에도 값이 바뀌면 그때마다 기기가 자기 데이터를 못 엽니다. 조건을 하나씩 바꿔서
부팅하면 이렇게 됩니다.

| 바꾼 것 | PCR 4 | PCR 7 | PCR 7에 봉인 | PCR 4+7에 봉인 |
|---|---|---|---|---|
| 없음 | 같음 | 같음 | 열림 | 열림 |
| GRUB을 새 버전으로 (같은 키로 서명) | 바뀜 | 같음 | 열림 | 잠김 |
| db에 키 하나 추가 | 같음 | 바뀜 | 잠김 | 잠김 |
| 같은 GRUB을 db의 다른 키로 서명 | 같음 | 바뀜 | 잠김 | 잠김 |
| Secure Boot 끔 | 같음 | 바뀜 | 잠김 | 잠김 |
| 디스크를 다른 TPM이 있는 기기로 옮김 | 같음 | 같음 | 잠김 | 잠김 |

(4+7 열의 아래 네 줄은 PCR 7 결과에서 따라 나오는 것이고, 나머지는 실제로 부팅해서 나온 결과입니다.) 잠겼을 때는 이런 메시지가 나옵니다.

```text
Failed to unseal secret using TPM2: Operation not permitted
```

PCR 8과 9는 더 자주 바뀝니다. 커맨드 라인에 슬롯 이름과 루트 해시가 들어 있으니, 업데이트는 물론이고 A에서 B로 넘어가기만 해도 값이
달라집니다.

그래서 이런 기기라면 PCR 7이 현실적인 선택입니다. systemd-cryptenroll의 기본값이기도 합니다. 이 조건은 "Secure Boot가 켜져 있고, 등록된 키가
그대로이고, 그 키로 서명된 것이 부팅됐다"는 뜻이라서, 같은 키로 서명하기만 하면 GRUB이나 커널을 업데이트해도 계속 열립니다.

## 자체 키가 여기서 빛을 본다

PCR 7에만 묶는 게 약하다는 이야기를 들어 보셨을 수도 있습니다. 배포판의 기본 구성에서는 맞는 말입니다. db에 마이크로소프트 키가 있고 shim이
배포판이 서명한 걸 다 믿는다면, 같은 배포판의 설치 USB로 부팅해도 PCR 7이 같을 수 있습니다. 그러면 TPM은 공격자의 USB에도 키를 내줄 수 있습니다.

자체 키를 쓰면 상황이 달라집니다. 부팅될 수 있는 건 우리가 서명한 것뿐이고, 그건 3편의 GRUB이고, 그 GRUB은 서명된 커널과 initrd, 그리고 4편의
루트만 올립니다. 결국 PCR 7이 맞다는 건 우리 소프트웨어가 떴다는 뜻이 됩니다. 앞의 네 편이 갖춰진 다음에 TPM을 넣는 순서가 자연스러운 이유이기도
한데, 반대로 TPM부터 넣으면 자물쇠는 있는데 아무한테나 열어 주는 상태가 됩니다.

같은 이유로, 우리가 서명한 옛 버전도 조건을 통과합니다. 취약점이 있는 옛 GRUB이나 커널을 가져다 놓아도 PCR 7은 같습니다. 이걸 막는 건 TPM이
아니라 dbx와 키 교체이고, 6편에서 다룹니다.

## TPM이 막아 주지 못하는 것

- 실행 중인 시스템: 부팅이 끝나고 나면 데이터 파티션은 열려 있습니다. 서비스의 취약점으로 들어온 공격자는 그냥 읽을 수 있습니다.
- 버스 도청: 메인보드에 따로 붙어 있는 TPM이라면 CPU와 TPM 사이의 신호를 엿볼 수 있습니다. BitLocker 키를 몇 달러짜리 보드로 1분 안에
  빼낸 시연이 널리 알려져 있습니다. 통신을 암호화하는 세션을 쓰는지, 아니면 CPU 안에 있는 펌웨어 TPM(fTPM)을 쓸지 확인해야 합니다. PIN을 같이
  쓰는 것도 방법이지만, 혼자 켜져야 하는 기기에는 맞지 않습니다.
- 고장: TPM은 메인보드에 붙어 있어서, 메인보드를 교체하면 키도 같이 사라집니다.

## 복구 키는 처음부터

마지막 항목 때문에 복구 수단은 선택이 아닙니다. 메인보드 교체, 펌웨어 초기화, 예상하지 못한 db 변경처럼 PCR 7이 바뀌는 일은 언젠가 생기고, 그때
데이터를 열 방법이 하나뿐이면 그대로 잃게 됩니다.

```sh
systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/data
```

나온 복구 키는 기기 일련번호와 함께 사내의 안전한 곳에 보관하고, 모든 기기에 같은 값을 쓰지 않아야 합니다. 그 뒤에 처음에 쓴 비밀번호 슬롯은
`--wipe-slot=password`로 지웁니다. 공장에서 쓴 공용 비밀번호가 슬롯 0에 그대로 남아 있으면 TPM은 장식이 됩니다.

반대로 생각해 볼 것도 있습니다. 데이터 파티션의 내용이 설정과 로그뿐이고 언제든 다시 채울 수 있다면, 복구하는 대신 지우고 새로 만드는 게 더
단순하고 안전할 수도 있습니다.

## 도입하기 전에 정할 것

실제 기기에 넣기 전에 답이 있어야 하는 질문들입니다.

| 질문 | 이유 |
|---|---|
| 실제 보드의 TPM이 별도 칩인가 fTPM인가 | 버스 도청과 메인보드 교체 시의 대응이 달라짐 |
| 펌웨어 업데이트가 PCR 7을 바꾸는가 | 제조사가 키 목록을 건드리면 모든 기기가 잠김 |
| 등록은 언제 하는가 | 자체 키를 등록하고 재부팅한 다음이어야 함. 그 전에는 PCR 7이 다른 값 |
| 잠겼을 때 기기는 어떻게 행동하는가 | 데이터 없이 최소 기능으로 뜰지, 멈추고 기사를 부를지 |
| 복구 키는 누가, 어디서 꺼내는가 | 현장에서 필요한 순간에 쓸 수 있어야 함 |
| 이미 나가 있는 기기는 어떻게 옮기는가 | 평문 데이터 파티션을 암호화로 바꾸는 과정이 필요함 |

세 번째 질문이 특히 놓치기 쉽습니다. 2편에서 본 것처럼 키를 등록한 그 부팅에서는 아직 `SecureBoot=0`이라서, 그 자리에서 바로 봉인하면 다음
부팅 때 열리지 않습니다.

이렇게 되면 키가 꽤 많아집니다. PK, KEK, db, GPG 키, RAUC 키에 기기마다 다른 복구 키까지 있고, 위의 표에서 본 것처럼 db 키를 바꾸는 순간 TPM이
잠깁니다. 마지막 [6편](/ko/posts/security/secure-boot/secure-boot-6-key-management/)에서는 이 키들을 어디에 두고, 어떤 순서로 바꿔야 하는지
정리하겠습니다.

## 참조

- [UAPI Group: Linux TPM PCR Registry](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- [systemd-cryptenroll 매뉴얼](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html)
- [Hackaday: Beating BitLocker in 43 seconds](https://hackaday.com/2024/02/06/beating-bitlocker-in-43-seconds)
- [Dell: TPM 버스 도청 연구에 대한 답변](https://dell.com/support/kbdoc/en-ca/000222428/dell-response-to-tpm-interposer-bitlocker-research)
