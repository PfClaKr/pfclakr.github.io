+++
title = "RAUC: 서명된 번들이 부팅된 슬롯이 되기까지"
description = "RAUC가 임베디드 Linux에서 A/B 업데이트를 구현하는 방식, system.conf에 슬롯 정의하기, 번들 만들고 서명하기, rauc install이 실제로 하는 일, U-Boot 쪽 설정, 그리고 mark-good 단계를 정리했습니다."
tags = ["linux", "embedded", "ota", "rauc", "yocto"]
+++

[A/B 파티션 글](/ko/posts/architecture/os/ota-update/ab-partitions/)에서는 슬롯 두 개, 부트로더 플래그, 부팅 횟수 카운트, 새
슬롯을 good으로 표시하는 헬스 체크까지 구조를 설명했습니다. 그래도 결국 누군가는 업데이트를 검증하고, 올바른 파티션에 쓰고,
알맞은 순간에 부트로더 상태를 바꿔 줘야 하는데, 임베디드 Linux에서 이 일에 자주 쓰이는 것이 Pengutronix에서 시작한 오픈소스
업데이트 클라이언트인 RAUC(Robust Auto-Update Controller)입니다.

## RAUC가 하는 일과 하지 않는 일

RAUC는 장비 위에서 D-Bus API(`de.pengutronix.rauc.Installer`)를 가진 서비스와 명령줄 도구로 동작하고, 맡은 일은 꽤 좁습니다.

- 업데이트 번들이 신뢰하는 키로 서명되었고 이 장비용이 맞는지 확인합니다.
- 번들 안의 이미지를 비활성 슬롯에 씁니다.
- 부트로더와 통신해서 슬롯을 전환하고, 나중에 슬롯을 good이나 bad로 표시합니다.

언제 업데이트할지 정하거나, 일정에 맞춰 다운로드하거나, 여러 장비를 관리하는 일은 하지 않습니다. 그건 위에 있는 계층의
몫이고, 장비에 `rauc-hawkbit-updater`를 둔 Eclipse hawkBit 같은 서버일 수도, D-Bus API를 호출하는 직접 만든 에이전트일 수도
있습니다.

## 장비 설명하기: `/etc/rauc/system.conf`

RAUC는 루트 파일시스템에 있는 파일 하나로 파티션 구성을 알게 됩니다.

```ini
[system]
compatible=acme-robot-v2
bootloader=uboot
# RAUC가 상태를 저장하는 곳 (예전 버전: statusfile=)
data-directory=/data/rauc
# 예전 "plain" 형식은 받지 않고 verity/crypt 번들만 허용
bundle-formats=-plain

[keyring]
path=/etc/rauc/ca.cert.pem

[slot.rootfs.0]
device=/dev/mmcblk0p2
type=ext4
bootname=A

[slot.rootfs.1]
device=/dev/mmcblk0p3
type=ext4
bootname=B
```

- `compatible`은 제품을 식별하는 값입니다. 매니페스트의 `compatible`이 다른 번들은 거부되기 때문에, 다른 보드용 번들을 실수로
  설치할 일이 없습니다.
- 슬롯 이름은 `slot.<클래스>.<인덱스>` 형식이고, 같은 클래스의 슬롯은 서로 바꿔 쓸 수 있는 복사본입니다. `rootfs.0`과
  `rootfs.1`이 A와 B 루트 파일시스템입니다.
- `bootname`은 부트로더가 그 슬롯을 부르는 이름(`A`, `B`)으로, RAUC의 관점과 부트로더의 `BOOT_ORDER`를 이어 주는 연결
  고리입니다.
- 다른 슬롯은 `parent=`로 루트 슬롯을 따라가게 할 수 있습니다. 예를 들어 항상 rootfs와 함께 업데이트되어야 하는 애플리케이션
  파티션 같은 경우입니다.

## 번들: 배포하는 것

번들(`.raucb`)은 매니페스트와 이미지들을 담은 SquashFS 이미지에 CMS 서명(X.509 인증서)을 붙인 것이고, 매니페스트가 안에 무엇이
들어 있는지 설명합니다.

```ini
[update]
compatible=acme-robot-v2
version=2026.11.0

[bundle]
format=verity

[image.rootfs]
filename=rootfs.ext4
```

번들을 만들고 확인하는 방법은 이렇습니다.

```bash
mkdir bundle && cp rootfs.ext4 manifest.raucm bundle/
rauc bundle --cert=release.cert.pem --key=release.key.pem bundle/ update.raucb
rauc info --keyring=ca.cert.pem update.raucb
```

형식은 `verity`를 쓰시는 걸 추천드립니다. 서명은 매니페스트를 덮고, 매니페스트에는 번들 전체에 대한 dm-verity 해시 트리의 루트
해시가 들어 있습니다. 그래서 RAUC는 한 번 검증한 뒤 디스크에서 바뀌었을 수도 있는 번들을 그대로 믿는 대신, 블록을 읽을 때마다
검사할 수 있습니다. 스트리밍이 가능한 것도 이 덕분인데, `rauc install https://…`는 번들을 장비에 먼저 저장하지 않고 HTTP로
읽으면서 설치합니다(커널의 NBD 지원이 필요합니다).

Yocto에서는 `meta-rauc` 레이어가 `bundle` 클래스를 제공하기 때문에 번들도 레시피 하나일 뿐입니다.

```bitbake
inherit bundle

RAUC_BUNDLE_COMPATIBLE = "acme-robot-v2"
RAUC_BUNDLE_FORMAT = "verity"
RAUC_BUNDLE_SLOTS = "rootfs"
RAUC_SLOT_rootfs = "acme-image"
RAUC_KEY_FILE = "${THISDIR}/files/release.key.pem"
RAUC_CERT_FILE = "${THISDIR}/files/release.cert.pem"
```

## `rauc install`이 실제로 하는 일

```bash
rauc install /data/update.raucb
```

1. 키링으로 번들 서명을 검증합니다(체인이 신뢰하는 CA로 이어져야 합니다).
2. 매니페스트의 `compatible`이 `system.conf`와 같은지 확인합니다.
3. 지금 부팅된 슬롯을 찾습니다. 보통은 부트로더가 커널 명령줄에 넣어 준 `rauc.slot=A`로 찾고, 없으면 `root=` 장치를 비교해서
   찾습니다. 대상은 각 클래스의 다른 쪽 슬롯이 됩니다.
4. 쓰기 전에 부트로더에서 대상 슬롯을 bad로 표시합니다. 쓰는 도중에 전원이 나가더라도 반쯤 쓰인 슬롯으로는 절대 부팅되지
   않게 하기 위해서입니다.
5. 각 이미지를 해당 슬롯에 씁니다(`ext4` 슬롯에 `ext4` 이미지라면 블록 복사). 정의해 둔 설치 훅이 있으면 실행합니다.
6. 대상 슬롯을 active로 표시해서 부팅 순서 맨 앞에 두고 시도 횟수를 새로 채웁니다.

RAUC는 스스로 재부팅하지 않고, 언제 재부팅할지는 업데이트 에이전트가 정합니다. 결과는 `rauc status`로 볼 수 있습니다.

```bash
rauc status --detailed
# Compatible:  acme-robot-v2
# Booted from: rootfs.0 (A)
# Activated:   rootfs.1 (B)
# ...
```

## 부트로더 쪽: U-Boot

`bootloader=uboot`이면 RAUC는 Linux에서 `fw_printenv`/`fw_setenv`(libubootenv, 설정은 `/etc/fw_env.config`)로 U-Boot 환경 변수를
읽고 씁니다. 쓰는 변수는 A/B 글에서 본 `BOOT_ORDER`와 `BOOT_<bootname>_LEFT` 그대로이고, 카운트는 U-Boot 쪽 부트 스크립트가
구현합니다.

```bash
test -n "${BOOT_ORDER}" || setenv BOOT_ORDER "A B"
test -n "${BOOT_A_LEFT}" || setenv BOOT_A_LEFT 3
test -n "${BOOT_B_LEFT}" || setenv BOOT_B_LEFT 3

setenv bootargs
for BOOT_SLOT in "${BOOT_ORDER}"; do
  if test "x${bootargs}" != "x"; then
    # 이미 슬롯을 골랐음
  elif test "x${BOOT_SLOT}" = "xA"; then
    if test ${BOOT_A_LEFT} -gt 0; then
      setexpr BOOT_A_LEFT ${BOOT_A_LEFT} - 1
      setenv bootargs "root=/dev/mmcblk0p2 rauc.slot=A"
    fi
  elif test "x${BOOT_SLOT}" = "xB"; then
    if test ${BOOT_B_LEFT} -gt 0; then
      setexpr BOOT_B_LEFT ${BOOT_B_LEFT} - 1
      setenv bootargs "root=/dev/mmcblk0p3 rauc.slot=B"
    fi
  fi
done

if test -n "${bootargs}"; then
  saveenv
else
  echo "No bootable slot left"; reset
fi
```

여기서 `rauc.slot=` 인자가 고리를 완성해 줍니다. Linux가 올라온 뒤 RAUC가 지금 어느 슬롯에서 돌고 있는지 아는 방법이 바로
이것입니다. 다른 백엔드도 저장 위치만 다를 뿐 같은 아이디어를 따르는데, barebox에는 `bootchooser`가 있고, GRUB은 `grubenv`, EFI는
부트 엔트리를 쓰며, `custom`은 직접 만든 스크립트를 호출합니다.

## 슬롯을 good으로 표시하기

업데이트 직후 새 슬롯에는 시도 횟수가 몇 번밖에 남아 있지 않기 때문에, 사용자 공간의 무언가가 시스템이 정상인지 확인하고 다음을
호출해 줘야 합니다.

```bash
rauc status mark-good      # 지금 부팅된 슬롯의 시도 횟수를 다시 채움
rauc status mark-bad       # 지금 바로 포기 (다음 부팅에서 롤백)
rauc status mark-active other
```

중요한 서비스들 다음에 실행되는 systemd 유닛으로 간단하게 할 수 있습니다.

```ini
[Unit]
Description=Mark the booted slot good once the robot is healthy
After=robot-core.service network-online.target
Requires=robot-core.service

[Service]
Type=oneshot
ExecStartPre=/usr/bin/robot-healthcheck --timeout 300
ExecStart=/usr/bin/rauc status mark-good

[Install]
WantedBy=multi-user.target
```

`robot-healthcheck`가 실패하면 `mark-good`은 실행되지 않습니다. 여기에 멈춤에 대비한 하드웨어 워치독까지 있으면, 부트로더가
결국 알아서 이전 슬롯으로 돌아가게 됩니다.

## 훅으로 설치 과정 다듬기

이미지를 슬롯에 그대로 쓰는 것만으로 부족할 때는 번들에 훅 스크립트를 넣을 수 있습니다. 매니페스트에서 어떤 시점에 실행할지를
정하면, RAUC가 그 시점에 스크립트를 첫 번째 인자로 시점 이름을 넘기면서 실행합니다.

```ini
[hooks]
filename=hook.sh
hooks=install-check

[image.rootfs]
filename=rootfs.ext4
hooks=post-install
```

| 시점 | 실행되는 때 | 흔한 용도 |
|---|---|---|
| `install-check` | 설치를 시작하기 전 | 이 장비에 설치해도 되는지 추가로 확인 (0이 아닌 값으로 끝나면 거부) |
| `slot-pre-install` | 슬롯에 쓰기 직전 | 슬롯을 쓰기 전에 필요한 준비 |
| `slot-post-install` | 슬롯에 쓴 직후, 새 슬롯이 마운트된 상태 | 새 슬롯 안의 파일을 장비에 맞게 고치기 |
| `slot-install` | 기본 쓰기 대신 | 특수한 저장장치에 직접 쓰는 방식 구현 |

스크립트는 `RAUC_MF_VERSION`(번들 버전), `RAUC_SYSTEM_COMPATIBLE`(장비의 compatible), `RAUC_SLOT_MOUNT_POINT`(post-install에서
새 슬롯이 마운트된 경로) 같은 환경 변수를 받아서 동작합니다. 예를 들어 `install-check`에서 번들 버전을 지금 버전과 비교해서
다운그레이드를 막을 수도 있고, `slot-post-install`에서 장비마다 다른 값을 새 슬롯에 써 넣을 수도 있습니다.

다만 훅을 쓰기 시작하면 "같은 버전의 장비는 슬롯 내용이 비트 단위로 같다"는 성질이 조금씩 깨집니다. 장비마다 다른 값은 되도록
데이터 파티션에 두고, 훅은 정말 필요한 경우에만 짧게 쓰는 편이 좋습니다.

## 장비가 많아지면 중요해지는 것들

- 키 관리: 개발용과 릴리스용 인증서를 분리하고, 릴리스 키는 오프라인이나 HSM에 둡니다. 키링에는 CA를 여러 개 넣을 수 있어서,
  장비를 고립시키지 않고도 키를 교체할 수 있습니다.
- 정상 경로만이 아니라 실패 경로도 테스트하기: 설치 도중에 전원을 뽑아 보고, 일부러 헬스 체크에 실패하는 테스트 번들을 배포해서
  장비가 옛 슬롯으로 돌아오는지 확인합니다. 가능하면 실제 하드웨어에서 CI로 돌리시는 걸 추천드립니다.
- 데이터와 롤백: RAUC는 슬롯을 바꿀 뿐 데이터 파티션은 건드리지 않기 때문에, 마이그레이션은 옛 버전이 다시 실행되어도 견딜 수
  있어야 합니다.
- 대역폭: `verity` 번들과 스트리밍을 쓰면 adaptive 업데이트(매니페스트의 `adaptive=block-hash-index`)로 장비에 이미 있는 블록은
  재사용하고 나머지만 받아 올 수 있는데, 셀룰러 회선에서는 이 차이가 굉장히 큽니다.
- 훅은 업데이트 중에 root로 실행되는 코드라서, 작고 여러 번 실행해도 안전하게 만들고, 업데이트의 나머지 부분과 같은 테스트로
  검증해야 합니다.
