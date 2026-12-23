+++
title = "로봇 사이버보안 9: ANSSI 권고로 Linux 로봇 단단하게 만들기"
description = "ANSSI의 GNU/Linux 설정 가이드(BP-028 v2.0)를 서버가 아니라 임베디드 로봇의 눈으로 읽으면서, 읽기 전용 A/B 루트가 이미 주는 것, 적용되어 있는 방화벽, systemd 샌드박스, sysctl, 하드닝 설정이 오버레이된 /etc가 아니라 /usr에 있어야 하는 이유, 그리고 다음 단계인 AppArmor와 부팅 옵션을 정리했습니다."
tags = ["security", "robotics", "linux", "anssi"]
date = 2026-11-26T20:00:00
+++

CRA는 공격 표면을 줄이고 악용을 완화하라고 하고([3편](/ko/posts/security/robotics/robot-sec-3-cra-requirements/)의 (j)와 (k)), IEC
62443은 시스템 무결성과 데이터 흐름 제한을 요구합니다([8편](/ko/posts/security/robotics/robot-sec-8-iec-62443/)). 그런데 둘 다 Linux
시스템에서 그걸 어떻게 하는지는 말해 주지 않습니다. 프랑스에서 그 기준이 되는 건 ANSSI의 가이드 *Recommandations de configuration
d'un système GNU/Linux*(ANSSI-BP-028)이고, 2.0 버전이 2022년 10월에 나왔습니다.

## 가이드, 그리고 로봇으로 읽는 법

가이드는 하드웨어와 부팅, 커널, 파티션, 계정, 서비스, 접근 제어, 로그 같은 주제별로 묶인 권고 목록이고, 권고마다 네 단계 중 하나가
붙어 있습니다.

| 단계 | 대상 |
|---|---|
| 최소(Minimal) | 모든 시스템 |
| 중간(Intermediate) | 모든 시스템, 조금 더 노력해서 |
| 강화(Enhanced) | 보안 요구나 노출이 큰 시스템 |
| 높음(High) | 요구가 강하고 실제 운영 비용을 감수하는 시스템 |

서버와 워크스테이션을 염두에 두고 쓴 가이드라서, 로봇으로 읽는다는 건 권고를 세 무더기로 나누는 일이 됩니다. 로봇의 설계가 이미
공짜로 주는 것, 쓰인 그대로 적용되는 것, 그리고 존재하지도 않는 사용자를 위한 별도 `/home` 파티션처럼 적용되지 않는 것입니다. 이
분류를 "적용되지 않음"마다 이유를 달아서 적어 두면, 감사관이 원할 문서의 대부분이 됩니다.

## 설계가 이미 주는 것

가이드의 권고 몇 개는 설정이 아니라 시스템 구조가 답해 주는데, 로봇을 이렇게 만들 좋은 이유이기도 합니다.

- 읽기 전용 루트: 루트 파일시스템은 A/B 쌍의 한 슬롯이고, 읽기 전용으로 마운트되며, 업데이트가 통째로 바꿉니다. 그래서 실행 파일과
  라이브러리를 그 자리에서 고칠 수 없고, 잘못된 변경은 슬롯과 함께 롤백됩니다.
- 최소 설치: 이미지는 돌고 있는 시스템에서 손으로 키운 게 아니라 패키지 목록으로 빌드되기 때문에, 패키지를 빼는 건 레시피의 변경이고
  SBOM에도 드러납니다([5편](/ko/posts/security/robotics/robot-sec-5-sbom-cve/)).
- 분리된 데이터: 로그, 지도, 사이트 설정은 자기 파티션에 있고, 거기서는 아무것도 실행될 일이 없으니 `nodev,nosuid,noexec`로 마운트할
  수 있습니다.

## 적용되어 있는 것: 방화벽, 샌드박스, sysctl

이미지에는 이미 설정 세 겹이 들어 있습니다.

기본 차단 방화벽: `nftables`가 명시적으로 허용한 것 말고는 들어오는 트래픽을 버립니다. HMI는 로컬에서만 듣고 기사는 정비 경로로
들어오니, input 체인은 굉장히 짧습니다.

```text
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif lo accept
    iifname "maint0" tcp dport 22 accept    # 기사, 정비 인터페이스에서만
    icmp type echo-request limit rate 5/second accept
  }
}
```

systemd 샌드박스: 제조사가 만든 서비스는 각자 견딜 수 있는 만큼의 제한을 걸고 돌아갑니다. 이런 drop-in 하나가, HMI 프로세스를 장악한
공격자가 쓸 수 있는 것 대부분을 걷어 냅니다.

```ini
# /usr/lib/systemd/system/hmi.service.d/hardening.conf
[Service]
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
RestrictNamespaces=yes
SystemCallFilter=@system-service
CapabilityBoundingSet=
```

`systemd-analyze security hmi.service`가 결과에 점수를 매기고 아직 열려 있는 걸 나열해 주기 때문에, 서비스마다 조여 가면서 진척을
보여 주기 쉽습니다.

커널 설정: 가이드는 권한 없는 프로세스가 알아내거나 할 수 있는 걸 줄이는 `sysctl` 값들을 권합니다. 커널 포인터와 커널 로그 숨기기,
`ptrace` 제한, 권한 없는 BPF 끄기, 심볼릭 링크와 하드 링크 보호, 그리고 네트워크 쪽에서 ICMP 리다이렉트와 소스 라우팅 거부 같은
것들입니다.

```ini
# /usr/lib/sysctl.d/90-hardening.conf
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.yama.ptrace_scope = 2
kernel.unprivileged_bpf_disabled = 1
kernel.sysrq = 0
fs.protected_symlinks = 1
fs.protected_hardlinks = 1
fs.suid_dumpable = 0
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.all.rp_filter = 1
```

### 적용됐는지 확인하기

설정 파일이 이미지에 들어 있다고 해서 실제로 적용됐다는 보장은 없어서, 돌고 있는 로봇에서 직접 확인하는 습관을 들이는 게 좋습니다.
아래 명령들은 그대로 릴리스 시험 스크립트에 넣을 수도 있습니다.

| 확인할 것 | 명령 | 기대하는 결과 |
|---|---|---|
| 방화벽 규칙이 올라와 있는지 | `nft list ruleset` | input 체인의 `policy drop`과 허용 규칙 몇 줄 |
| 열려 있는 포트 | `ss -tulpn` | 문서에 적은 서비스만 |
| sysctl 값 | `sysctl kernel.kptr_restrict kernel.yama.ptrace_scope` | 파일에 적은 값과 같음 |
| 커널 커맨드 라인 | `cat /proc/cmdline` | 의도한 옵션이 들어 있고 디버그 옵션은 없음 |
| 마운트 옵션 | `findmnt -o TARGET,OPTIONS` | 루트는 `ro`, 데이터 파티션은 `nodev,nosuid,noexec` |
| 서비스 샌드박스 | `systemd-analyze security` | 서비스별 노출 점수, 지난 릴리스보다 나빠지지 않음 |
| AppArmor를 쓴다면 | `aa-status` | 프로필이 enforce 모드로 올라와 있음 |

sysctl 값이 파일과 다르게 나온다면 더 나중에 읽힌 파일이 덮어쓴 경우가 많은데, `systemd-sysctl`은 같은 이름의 파일이면 `/etc`를
`/usr/lib`보다 우선하고, 이름이 다르면 사전 순으로 나중 파일의 값이 이깁니다. `systemd-analyze cat-config sysctl.d`로 실제로 읽히는
순서를 볼 수 있습니다.

## 왜 `/etc`가 아니라 `/usr`인가

위의 두 파일은 `/usr/lib` 아래에 있는데, 일부러 그렇게 했습니다. 이 로봇들에서 `/etc`는 슬롯의 읽기 전용 `/etc` 위에 영구적인 쓰기
레이어를 얹은 오버레이이고, [OverlayFS 글](/ko/posts/architecture/os/ota-update/overlayfs/)에서 봤듯이 upper 레이어에 한 번 쓰인 파일은
이후 업데이트가 내보내는 그 파일의 모든 버전을 가려 버립니다.

하드닝에서는 이게 양쪽으로 함정이 됩니다. 기사가 `/etc/sysctl.d/`를 고치면 그 변경은 앞으로의 모든 업데이트를 넘어 살아남고, 반대로
업데이트로 내보낸 더 엄격한 값은 누군가 그 파일을 건드린 로봇에서는 영영 적용되지 않습니다. systemd와 `sysctl`은 `/etc/...`뿐만 아니라
`/usr/lib/...`도 읽기 때문에, 제조사가 소유하는 설정은 업데이트만 바꿀 수 있는 읽기 전용 `/usr`에 두고, `/etc`는 정말 사이트마다 다른
것을 위해 남겨 두는 게 좋습니다.

## 다음 단계

가이드의 중간, 강화 단계 권고가 아직 빠져 있는 것들을 가리킵니다.

- 강제 접근 제어: Debian은 기본으로 AppArmor를 켜 두는데, 빠져 있는 건 제조사 자체 서비스 각각의 프로파일입니다. 이게 있어야 장악당한
  프로세스가 필요한 파일과 권한 안에 갇히게 됩니다. 보통은 새 프로파일을 테스트 로봇에서 complain 모드로 돌리고, 로그를 보며 다듬은
  뒤 enforce로 바꿉니다.
- 커널 부팅 옵션: 가이드는 비용이 적게 드는 커널 하드닝 부팅 파라미터를 나열합니다. IOMMU를 엄격하게 켜기, 할당과 해제 때 메모리
  지우기(`init_on_alloc=1 init_on_free=1`), slab 병합과 옛 `vsyscall` 페이지 끄기 같은 것들인데, 일부는 성능을 깎거나 오래된 드라이버를
  깨뜨릴 수 있어서 하나하나 실제 하드웨어에서 확인해야 합니다.
- 이동식 저장 장치: 공개된 창고에 있는 로봇의 USB 포트는 그 자체로 인터페이스입니다. 정비 외에는 아무것도 꽂힐 일이 없다면, USB 저장
  장치를 기본으로 거부할 수 있습니다.

가이드의 하드웨어와 부팅 장은 UEFI Secure Boot와 부트로더 보호로 시작합니다. 이게 없으면 위의 모든 것은 root를 한
번 얻은 사람이나 디스크를 손에 쥔 사람이 되돌릴 수 있고, 이 시리즈 마지막 편의 주제가 바로 이것입니다. Secure Boot와 dm-verity는 이미
들어가 있고, 만드는 방법은 [Secure Boot 시리즈](/ko/posts/security/secure-boot/secure-boot-1-chain/)에 정리했습니다.

ANSSI 권고는 자동 점검으로도 나와 있는데, SCAP Security Guide 프로젝트가 BP-028 v2.0을 OpenSCAP 프로파일로 옮겨 두었습니다. 다만 그
프로파일은 주로 기업용 배포판을 대상으로 해서, Debian 로봇에서는 그대로 돌릴 스캔이라기보다는 맞춰 쓸 체크리스트에 가깝습니다.

다음 [10편](/ko/posts/security/robotics/robot-sec-10-update-chain/)에서는 업데이트 체인을 보호하는 방법을 다뤄 보겠습니다.
