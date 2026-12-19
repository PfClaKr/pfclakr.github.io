+++
title = "sudo 없애기 5: systemd 템플릿 유닛 하나로 모으기"
description = "시리즈의 결론으로, polkit의 문은 systemd가 이미 가진 manage-units action 하나만 쓰고 root로 하는 일은 템플릿 유닛이 실행하는 스크립트 하나에 모은 방법을 정리했습니다. 유닛, 스크립트, polkit 규칙, HMI에서 부르는 법, 규칙의 함정, 그리고 sudo를 이미지에서 실제로 빼는 체크리스트까지 다룹니다."
tags = ["security", "linux", "polkit", "systemd", "sudo"]
date = 2026-12-14T20:00:00
+++

[4편](/ko/posts/security/no-sudo/no-sudo-4-two-ways/)의 두 방법은 각자 좋은 점이 달랐습니다. 기존 action에 규칙을 다는 방법 A는
새 root 코드가 없고, root 데몬을 만드는 방법 B는 허용 단위를 원하는 대로 정할 수 있었습니다. 결국 제가 고른 건 둘을 섞은
방식입니다.

- 판단의 문은 A에서 가져왔습니다. polkit에는 systemd가 이미 갖고 있는 action 하나, `org.freedesktop.systemd1.manage-units`만 엽니다.
- root 코드는 B처럼 한곳에 모았습니다. 다만 D-Bus 데몬이 아니라, systemd가 요청마다 실행하는 셸 스크립트 하나입니다.

그래서 정비 작업은 전부 `robot-admin@<작업>.service`라는 템플릿 유닛을 시작하는 것이 됩니다. polkit 규칙은 "이 그룹은 이 이름의
유닛을 시작해도 된다"까지만 말하고, 무엇을 할지는 유닛이 실행하는 스크립트의 `case` 문이 정합니다.

```mermaid
flowchart LR
  T["maint 기사<br/>SSH"] -->|"systemctl start<br/>robot-admin@reboot"| SD["systemd"]
  H["HMI 서비스"] -->|"D-Bus StartUnit"| SD
  SD -->|"manage-units?<br/>unit, verb"| PK["polkitd<br/>60-robot-admin.rules"]
  PK -->|"허용"| SD
  SD -->|"root로 실행"| S["/usr/libexec/robot-admin reboot"]
```

## 파일 네 개

모두 `/usr` 아래에 있어서, 이미지 레시피에 들어가고, 업데이트로만 바뀌고, SBOM에도 드러납니다.

그룹: `maint` 사용자를 `robot-admin` 그룹에 넣습니다.

```text
# /usr/lib/sysusers.d/robot-admin.conf
g robot-admin -
m maint robot-admin
```

템플릿 유닛: `@` 뒤의 인스턴스 이름이 `%i`로 스크립트에 넘어갑니다.

```ini
# /usr/lib/systemd/system/robot-admin@.service
[Unit]
Description=Robot admin operation: %i

[Service]
Type=oneshot
ExecStart=/usr/libexec/robot-admin %i
TimeoutStartSec=15min
PrivateTmp=yes
ProtectHome=yes
```

스크립트: root로 하는 모든 정비 작업의 유일한 입구이고, 모르는 작업은 거부합니다.

```sh
#!/bin/sh
# /usr/libexec/robot-admin
set -eu

case "${1:-}" in
  restart-hmi)
    systemctl restart hmi.service
    ;;
  reboot)
    systemctl --no-block reboot
    ;;
  collect-logs)
    out="/data/export/logs-$(date +%Y%m%d-%H%M%S).tar.zst"
    journalctl --since "2 days ago" -o export > /run/robot-admin-journal
    tar --zstd -cf "$out" /run/robot-admin-journal /var/lib/systemd/coredump
    rm -f /run/robot-admin-journal
    chgrp robot-admin "$out"
    chmod 0640 "$out"
    ;;
  install-update)
    rauc install /data/update/incoming.raucb
    ;;
  *)
    echo "robot-admin: unknown operation '${1:-}'" >&2
    exit 2
    ;;
esac
```

업데이트 설치는 정해진 경로의 번들만 받습니다. 기사는 그 경로에 파일을 놓을 수 있지만, 서명 검증은 RAUC가 하기 때문에
([RAUC 글](/ko/posts/architecture/os/ota-update/rauc/)) 아무 번들이나 설치되지는 않습니다. 재부팅은 `--no-block`으로 요청만 넣고
스크립트를 끝내는데, 종료 과정에서 이 유닛도 멈추게 되니 스크립트가 그걸 기다릴 이유가 없기 때문입니다.

polkit 규칙은 이렇습니다.

```js
// /usr/share/polkit-1/rules.d/60-robot-admin.rules
polkit.addRule(function (action, subject) {
    if (action.id != "org.freedesktop.systemd1.manage-units") {
        return polkit.Result.NOT_HANDLED;
    }
    if (!subject.isInGroup("robot-admin") && subject.user != "hmi") {
        return polkit.Result.NOT_HANDLED;
    }
    var unit = action.lookup("unit");
    var verb = action.lookup("verb");
    if (verb == "start" && /^robot-admin@[a-z0-9-]+\.service$/.test(unit)) {
        polkit.log("robot-admin: " + subject.user + " started " + unit);
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

## 쓰는 법

기사는 SSH로 들어와서 이렇게 씁니다.

```sh
systemctl start robot-admin@restart-hmi.service
systemctl start robot-admin@collect-logs.service
journalctl -u 'robot-admin@*' -n 20          # 결과 보기 (systemd-journal 그룹)
```

`Type=oneshot` 유닛의 `start`는 스크립트가 끝날 때까지 기다리고, 스크립트가 실패하면 `systemctl`도 실패를 돌려줍니다. 스크립트의
출력은 호출자의 터미널이 아니라 journal로 가기 때문에, 결과는 `journalctl`로 확인합니다.

HMI는 `systemctl`을 실행할 필요도 없습니다. 이미 시스템 버스에 붙어 있으니 systemd에 바로 부탁하면 됩니다.

```sh
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
    org.freedesktop.systemd1.Manager StartUnit ss \
    robot-admin@reboot.service replace
```

9편의 샌드박스(`NoNewPrivileges=yes`, `ProtectSystem=strict`, `CapabilityBoundingSet=` 비움)는 그대로 유지됩니다. HMI는 권한을 얻지
않고, 버스로 메시지를 보낼 뿐입니다.

규칙에서 HMI만 그룹이 아니라 사용자 이름으로 허용한 데는 이유가 있습니다. HMI는 `DynamicUser=yes`로 돌아서 `/etc/group`에 적을
고정 사용자가 없고, [3편](/ko/posts/security/no-sudo/no-sudo-3-polkit/#규칙-기본값을-바꾸는-곳)에서 본 것처럼 polkit은 프로세스의
보조 그룹이 아니라 사용자 데이터베이스의 그룹을 봅니다. 그래서 `SupplementaryGroups=robot-admin`을 붙여도 polkit에는 보이지
않습니다. 동적 사용자의 이름은 `nss-systemd`가 유닛 이름(`hmi`)으로 풀어 주기 때문에, 이름으로 맞추는 편이 확실했습니다.

## systemd가 공짜로 주는 것

데몬 대신 유닛을 쓰면, 4편에서 데몬이 직접 챙겨야 했던 것들을 systemd가 이미 해 줍니다.

| 데몬이라면 직접 할 일 | 템플릿 유닛에서는 |
|---|---|
| 호출자 확인, polkit 호출 | systemd가 `StartUnit`을 받을 때 이미 함 |
| 같은 작업의 동시 실행 막기 | 실행 중인 유닛을 다시 `start`하면 진행 중인 작업에 합류 |
| 시간 제한 | `TimeoutStartSec=` |
| 로그 | 유닛 단위로 journal에, 시작·종료·종료 코드 포함 |
| 샌드박스 | 유닛 옵션. 작업마다 다르게 하려면 `robot-admin@collect-logs.service.d/` 같은 인스턴스 drop-in |
| 늘 떠 있는 root 프로세스 | 없음. 요청이 올 때만 실행 |

새로 쓴 root 코드는 `case` 문 하나뿐이고, 리뷰할 곳도 작업을 추가할 곳도 거기 하나입니다.

## 규칙의 함정

규칙은 짧지만 한 글자 한 글자에 이유가 있습니다.

- 정규식의 `^`와 `$`: 이게 빠지면 `xrobot-admin@a.service`나 `robot-admin@a.service.d` 같은 이름도 맞아 버립니다.
- 인스턴스 문자 집합 `[a-z0-9-]`: 유닛 이름의 이스케이프(`\x2d` 같은 것)를 스크립트가 신경 쓰지 않아도 되게 합니다. `%I`가 아니라
  `%i`를 쓰는 것도 같은 이유인데, `%I`는 `-`를 `/`로 되돌립니다.
- `verb == "start"`만 허용: `stop`, `kill`, `set-property` 같은 다른 동사는 주지 않습니다.
- 임시 유닛: `systemd-run`으로 임시(transient) 유닛을 만드는 요청도 같은 `manage-units` action으로 들어옵니다. 사용자가 임시 유닛
  이름을 `robot-admin@x.service`로 지어서 자기 명령을 root로 돌릴 수 있으면 안 되니까요. Debian 12의 systemd 252는 이 요청에 `unit`
  details를 붙이지 않아서 정규식이 `"undefined"`를 검사하게 되고, 맞지 않습니다. systemd 257(Debian 13)부터는 임시 유닛에도 `unit`과
  `verb = "start"`가 붙어서 규칙에 맞을 수 있지만, 그 단계 전에 systemd가 막아 줍니다. 이미 유닛 파일이 있는 이름으로는 임시 유닛을
  만들 수 없고, `robot-admin@x.service`는 템플릿 `robot-admin@.service`가 그 파일이기 때문입니다. 템플릿 파일이 규칙의 일부인
  셈이라, 이 경로는 테스트로 남겨 두었습니다.
- 허용은 시작까지만: 규칙을 통과하더라도 모르는 작업 이름은 스크립트가 `exit 2`로 거부하기 때문에, 판단이 두 겹으로 되어 있습니다.

```sh
# maint로
systemctl start robot-admin@restart-hmi.service   # 성공
systemctl restart ssh.service                     # 거부: 규칙이 답하지 않고, 인증할 관리자가 없음
systemctl start robot-admin@shell.service         # polkit은 통과, 스크립트가 거부해서 유닛 실패
systemd-run --unit=robot-admin@x.service /bin/sh  # 거부: 템플릿이 있는 이름
```

## 규칙 파일을 두는 곳과 순서

polkitd는 `/etc/polkit-1/rules.d`와 `/usr/share/polkit-1/rules.d` 두 디렉터리를 함께 읽고, 디렉터리와 상관없이 파일 이름 순서로 한 줄로
세웁니다. 같은 이름의 파일이 양쪽에 있으면 `/etc` 쪽이 이기고, 요청이 들어오면 앞에서부터 규칙을 실행해서 처음으로 결과를 돌려준
규칙의 답을 씁니다. 그래서 파일 이름 앞의 숫자가 곧 우선순위입니다.

이 로봇에서 규칙을 `/usr/share` 쪽에 둔 것도 이 순서와 관계가 있습니다. `/usr`는 읽기 전용 슬롯의 일부라서 업데이트로만 바뀌고, 롤백하면
규칙도 같이 돌아갑니다. 반대로 `/etc`는 overlay라서 한 번 쓰인 파일이 업데이트를 넘어 살아남는데, 누군가 `/etc/polkit-1/rules.d`에 더
작은 숫자의 규칙을 넣으면 제조사 규칙보다 먼저 실행됩니다. 그 디렉터리는 root만 쓸 수 있으니 직접적인 위험은 아니지만, 정기 점검에서
`/etc/polkit-1/rules.d`에 이미지에 없던 파일이 생기지 않았는지 확인해 두면 누군가 손으로 남긴 예외를 빨리 찾을 수 있습니다.
[ANSSI 글](/ko/posts/security/robotics/robot-sec-9-anssi-hardening/)에서 설정을 `/etc`가 아니라 `/usr`에 둔 것과 같은 이유입니다.

## 잃은 것

- 인자: 인스턴스 이름은 짧은 문자열 하나라서, 시간대 설정처럼 값을 넘겨야 하는 작업은 미리 정한 변형으로 만들거나, 정해진 위치에
  값을 놓고 스크립트가 검증하게 해야 합니다. 그런 작업이 많아지면 4편의 데몬이 맞는 답이 됩니다.
- 호출자 정보: 스크립트는 누가 시작했는지 모릅니다. 규칙의 `polkit.log()`가 polkitd의 journal에 사용자와 유닛을 남기고, 유닛의
  journal에 결과가 남기 때문에, 둘을 시각으로 이어서 봅니다.
- 즉흥적인 root 셸: 기사는 이제 root 셸을 얻을 수 없습니다. 현장에서 root가 필요한 상황이 생기면 스크립트에 빠진 작업이 있다는
  뜻으로 보고, `case`를 하나 추가해서 다음 업데이트로 내보냅니다.

systemd 256의 `run0`이 같은 생각을 일반 명령으로 넓힌 도구입니다. setuid 없이 systemd에 임시 유닛을 부탁하고 polkit으로 판단하는데,
Debian 12의 systemd는 252이고, 무엇보다 이 로봇에서 원하는 건 "root로 아무 명령이나"가 아니라 정해진 작업 네 개입니다.

## sudo 빼기

마지막으로 이미지 레시피에서 실제로 빼는 것들입니다.

```sh
apt-get purge -y sudo
dpkg -s pkexec >/dev/null 2>&1 && apt-get purge -y pkexec   # polkitd만 남김
gpasswd -d maint sudo || true      # sudo 그룹 = polkit 관리자 (3편)
passwd -l root                     # su로 갈 길도 닫음
find / -xdev -perm -4000 -type f   # 남은 setuid 바이너리 목록
```

`sudo` 그룹이 비면 Debian의 `50-default.rules`가 가리키는 관리자는 아무도 없게 되고, 규칙이 허용하지 않은 모든 `auth_admin`은
거부됩니다. root 계정이 잠겨 있으니 `su`가 남아 있어도 쓸 수 없습니다. 마지막 `find` 결과는 문서로 남겨 두는 걸 추천드립니다.
로봇에 남은 setuid 바이너리 목록과 각각이 왜 필요한지는 [3편](/ko/posts/security/robotics/robot-sec-3-cra-requirements/)의 "공격 표면
줄이기"에 대한 좋은 증거가 됩니다.

## 정리

- sudo는 호출자를 root로 바꾸는 setuid 프로그램이라, 규칙을 잘 써도 호출자의 환경과 sudo 자체의 버그를 떠안게 되고, 샌드박스한
  서비스에서는 쓸 수도 없습니다.
- D-Bus는 호출자의 신원을 커널에서 받아 전달하고, polkit은 서비스가 묻는 질문에 규칙으로 답합니다.
- 기존 action에 규칙을 다는 방법은 코드가 없지만 남이 정한 질문의 크기에 묶이고, root 데몬은 질문을 직접 정하는 대신 그 코드를
  책임져야 합니다.
- 그 사이에서 polkit의 문은 systemd의 `manage-units` 하나로, root 코드는 템플릿 유닛이 실행하는 스크립트 하나로 모았고, sudo,
  pkexec, `sudo` 그룹은 이미지에서 빠졌습니다.
