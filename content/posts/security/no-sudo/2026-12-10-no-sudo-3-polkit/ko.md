+++
title = "sudo 없애기 3: polkit, \"이 호출자가 이걸 해도 되나\""
description = "D-Bus 서비스가 권한 판단을 맡기는 polkit에 대해, 서비스, 호출자, polkitd, 인증 에이전트의 역할, action과 기본값, JavaScript 규칙, Debian 12에서 달라진 점(.pkla, 분리된 pkexec, sudo 그룹을 관리자로 보는 규칙), 그리고 polkit 자체의 보안 이력을 정리했습니다."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-10T20:00:00
+++

[2편](/ko/posts/security/no-sudo/no-sudo-2-dbus/)은 D-Bus가 호출자의 신원은 확실하게 전달하지만, 인자를 보고 판단하거나 "비밀번호를
넣으면 허용" 같은 결정은 하지 못한다는 데서 끝났습니다. 그 판단을 서비스마다 따로 짜지 않도록 한곳에 모아 둔 것이 polkit이고,
이번 글에서는 polkit을 정리해 보려고 합니다.

## 등장인물

```mermaid
sequenceDiagram
  participant C as 클라이언트<br/>systemctl, uid 1001
  participant S as 서비스<br/>systemd (root)
  participant P as polkitd
  participant A as 인증 에이전트
  C->>S: RestartUnit("hmi.service")
  S->>P: CheckAuthorization(subject=:1.42,<br/>action=manage-units, details)
  P->>P: 규칙 실행, 없으면 action 기본값
  opt 결과가 auth_admin 등
    P->>A: 이 사람에게 비밀번호를 물어봐 줘
    A-->>P: 인증 결과
  end
  P-->>S: 허용 / 거부
  S-->>C: 결과 또는 "Access denied"
```

| 역할 | 누구 | 하는 일 |
|---|---|---|
| 메커니즘 | root로 도는 서비스(systemd, logind, timedated…) | 실제 작업. 하기 전에 polkit에 물어봄 |
| 주체(subject) | 호출한 프로세스 | 보통 D-Bus 고유 이름(`system-bus-name`)으로 지칭 |
| 권한 기관 | `polkitd` (시스템 버스의 `org.freedesktop.PolicyKit1`) | action과 규칙으로 판단 |
| 인증 에이전트 | 데스크톱의 비밀번호 창, `pkttyagent` | 판단이 "인증 필요"일 때 사람에게 물어봄 |

중요한 건 polkit은 아무것도 실행하지 않는다는 점입니다. 질문에 답만 하고, 실제 일은 서비스가 자기 프로세스에서 합니다. 서비스가
polkit에 물을 때 주체를 PID가 아니라 버스 이름으로 넘기는 것에도 의미가 있습니다. PID는 프로세스가 끝나면 재사용될 수 있고, 예전에
`pkcheck --process`가 PID와 시작 시각으로 주체를 가리키던 방식에는 경쟁 조건(CVE-2013-4288)이 있었습니다. 반면 버스 고유 이름은
연결이 끊길 때까지 같은 대상을 가리킵니다.

## action: 무엇을 묻는가

서비스는 자기가 물어볼 질문들을 action으로 미리 선언해 두는데, `/usr/share/polkit-1/actions/`에 있는 XML 파일입니다. systemd의
파일에서 유닛 관리 부분만 줄여 보면 이렇습니다.

```xml
<action id="org.freedesktop.systemd1.manage-units">
  <description>Manage system services or other units</description>
  <defaults>
    <allow_any>auth_admin</allow_any>
    <allow_inactive>auth_admin</allow_inactive>
    <allow_active>auth_admin_keep</allow_active>
  </defaults>
</action>
```

`pkaction`으로 설치된 action 목록과 기본값을 볼 수 있습니다.

```sh
pkaction | grep systemd1
pkaction --verbose --action-id org.freedesktop.login1.reboot
```

기본값은 주체의 상황 세 가지에 대해 따로 정해집니다.

| 상황 | 뜻 |
|---|---|
| `allow_active` | 로컬 좌석(seat)의 활성 세션. 모니터 앞에 앉아 로그인한 사람 |
| `allow_inactive` | 로컬이지만 활성 세션이 아님 |
| `allow_any` | 그 밖의 전부. **SSH 세션과 시스템 서비스가 여기에 해당** |

값은 `no`, `yes`, `auth_self`(자기 비밀번호), `auth_admin`(관리자 비밀번호), 그리고 한동안 다시 묻지 않는 `_keep` 변형이 있습니다.
logind의 `reboot`는 활성 로컬 세션에는 `yes`, 나머지에는 `auth_admin_keep`인데, 노트북 앞에 앉은 사람은 그냥 재부팅할 수 있고 SSH로
들어온 사람은 관리자 비밀번호를 대야 한다는 뜻입니다.

서비스는 질문에 details를 붙일 수 있습니다. systemd는 유닛 작업을 물을 때 `unit`(유닛 이름)과 `verb`(`start`, `stop`, `restart` 등)를
넣어 주는데, 2편에서 버스 정책이 할 수 없었던 "인자를 보고 판단하기"가 여기서 가능해집니다.

## 규칙: 기본값을 바꾸는 곳

기본값을 바꾸는 건 규칙입니다. 규칙은 JavaScript 파일이고, `/usr/share/polkit-1/rules.d/`와 `/etc/polkit-1/rules.d/` 두 곳에서
읽습니다. 두 디렉터리의 파일을 합쳐서 파일명 순서로 실행하고, 같은 이름이면 `/etc` 쪽이 이깁니다.

```js
// /usr/share/polkit-1/rules.d/60-example.rules
polkit.addRule(function (action, subject) {
    if (action.id == "org.freedesktop.login1.reboot" &&
        subject.isInGroup("maint")) {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

- `polkit.addRule`로 등록한 함수들이 차례로 불리고, `NOT_HANDLED`가 아닌 답을 처음 돌려준 규칙이 결정합니다. 아무 규칙도 답하지
  않으면 action의 기본값을 씁니다.
- `action.id`는 action 이름이고, `action.lookup("unit")`은 서비스가 붙여 준 details입니다.
- `subject`에는 `user`, `groups`, `pid`, `local`, `active`, `session` 같은 속성과 `isInGroup()`이 있습니다.
- `polkit.log()`로 polkitd의 로그(journal)에 한 줄 남길 수 있습니다.

여기서 `subject.groups`는 프로세스의 실제 보조 그룹이 아니라 사용자 데이터베이스에서 그 사용자가 속한 그룹이라는 점을 알아 두셔야
합니다. systemd 서비스에 `SupplementaryGroups=`로 붙인 그룹은 polkit 눈에 보이지 않는데, 이 이야기는 5편에서 다시 나옵니다.

## Debian 12에서 볼 것

Debian은 오랫동안 polkit 0.105에 머물러 있었고, 이 버전은 JavaScript 규칙이 아니라 `.pkla`라는 INI 형식 파일을 썼습니다. Debian
12(bookworm)에서 polkit 122로 올라가면서 바뀐 것들이 있습니다.

- 규칙은 `.rules`입니다. 예전 `.pkla` 파일은 `polkitd-pkla` 패키지를 깔아야만 읽히기 때문에, 인터넷의 오래된 예제를 그대로 쓰면
  아무 일도 일어나지 않습니다.
- `pkexec`가 별도 패키지가 되었습니다. `polkitd`만 설치하고 `pkexec`는 빼 둘 수 있는데, 아래 보안 이력을 보면 이게 왜 반가운지
  알 수 있습니다.
- `sudo` 그룹이 polkit 관리자입니다. Debian은 `/usr/share/polkit-1/rules.d/50-default.rules`를 이렇게 바꿔 두었는데, 업스트림에서는
  `unix-user:0`, 즉 root입니다.

  ```js
  polkit.addAdminRule(function (action, subject) {
      return ["unix-group:sudo"];
  });
  ```

  `auth_admin`의 "관리자"가 누구인지 정하는 규칙입니다. sudo 패키지를 지워도 계정이 `sudo` 그룹에 남아 있으면 그 계정의 비밀번호로
  `auth_admin` action을 통과할 수 있기 때문에, sudo를 없앨 때는 그룹 멤버십까지 정리해야 합니다.

## 판단을 직접 확인하기

규칙을 만들고 나면 실제로 그 규칙대로 판단되는지 확인해야 하는데, 서비스를 하나하나 불러 보지 않아도 되는 도구들이 있습니다.

```sh
pkaction --verbose --action-id org.freedesktop.systemd1.manage-units   # action의 기본값과 설명
pkcheck --action-id org.freedesktop.systemd1.manage-units --process $$ ; echo $?
journalctl -u polkit -f                                               # 규칙 로딩 오류와 polkit.log() 출력
```

`pkcheck`는 지정한 프로세스(여기서는 지금 셸)가 그 action을 얻을 수 있는지 polkitd에 물어보고 종료 코드로 돌려주는데, 0이면 허용이고
그 밖의 값은 거부나 인증이 필요한 경우입니다. 다만 `pkcheck`는 서비스가 붙여 주는 details(`unit`, `verb` 같은 것)를 같이 보내지
않기 때문에, details를 보는 규칙까지 확인하려면 결국 실제 서비스를 통해 불러 봐야 합니다.

규칙 파일은 JavaScript라서 문법 오류가 나면 그 파일 전체가 무시되고, polkitd가 journal에 오류를 남깁니다. 규칙을 바꾼 뒤에는
`journalctl -u polkit`에서 그 파일이 오류 없이 다시 읽혔는지 한 번 확인하는 습관을 들이는 게 좋습니다.

## 인증 에이전트가 없을 때

`auth_*` 결과가 나오면 polkitd는 주체의 세션에 등록된 인증 에이전트에게 비밀번호를 물어 달라고 합니다. 데스크톱에서는 비밀번호
창이 뜨고, 터미널에서는 `systemctl` 같은 프로그램이 직접 `pkttyagent`를 띄우기도 합니다. 에이전트가 없으면 결과는 거부이고,
`systemctl`은 "Interactive authentication required"라고 알려 줍니다.

로봇에서는 이게 오히려 원하는 동작입니다. HMI 서비스에는 비밀번호를 칠 사람이 없고, 정비 기사에게도 공용 관리자 비밀번호를 나눠
주고 싶지 않으니까요. 그래서 이 시리즈의 규칙들은 `YES` 아니면 `NOT_HANDLED`만 돌려주고, 관리자는 아무도 없게 둡니다. 규칙이
허용하지 않은 것은 기본값의 `auth_admin`으로 떨어지고, 인증해 줄 관리자가 없으니 거부됩니다.

## polkit 자체의 보안 이력

polkit도 root로 도는 코드이고, 실제로 사고가 있었습니다.

| CVE | 내용 |
|---|---|
| CVE-2021-3560 | 응답을 기다리는 사이에 호출자가 연결을 끊으면 polkitd가 신원 조회 실패를 UID 0으로 처리. 로컬 사용자가 root 권한의 D-Bus 작업을 통과시킬 수 있었음 (polkit 0.113부터) |
| CVE-2021-4034 (PwnKit) | `pkexec`가 인자 없는 `argv`를 잘못 처리해 환경 변수를 주입할 수 있었음. 2009년부터 모든 버전, 모든 로컬 사용자가 root |

두 번째는 1편의 sudo 이야기와 같은 종류입니다. `pkexec`는 polkit으로 판단하는 setuid sudo라서, 호출자의 환경 안에서 root로 시작하는
프로그램이라는 약점을 그대로 가지고 있습니다. 이 시리즈에서 쓰려는 건 polkit의 판단 기능이지 `pkexec`가 아니기 때문에, `pkexec`는
sudo와 함께 이미지에서 뺍니다.

첫 번째는 피할 수 없는 비용입니다. polkitd와 버스는 모든 판단이 지나가는 공통 코어라서, 여기에 생긴 버그는 그 위의 모든 서비스에
영향을 줍니다. 대신 그 코어는 모든 배포판이 같이 쓰고 같이 고치기 때문에, 업데이트를 받을 수 있는 로봇이라면
([10편](/ko/posts/security/robotics/robot-sec-10-update-chain/)) 혼자 짠 판단 코드보다는 나은 위치에 있습니다.

## 정리

- D-Bus가 "누가"를 확실히 알려 주고, polkit이 "이 사람이 이걸 해도 되나"에 답하고, 서비스가 실제 일을 합니다.
- 서비스가 action과 details로 질문을 정의하고, 규칙이 그 답을 바꿉니다.
- 규칙이 판단할 수 있는 건 서비스가 넘겨준 details까지입니다.

이 마지막 줄이 다음 편의 갈림길이 됩니다. 이미 있는 서비스의 action에 규칙을 달 것인지, 원하는 질문을 정의하는 서비스를 직접
만들 것인지입니다.

다음 [4편](/ko/posts/security/no-sudo/no-sudo-4-two-ways/)에서는 이 두 가지 방법을 비교해 보겠습니다.
