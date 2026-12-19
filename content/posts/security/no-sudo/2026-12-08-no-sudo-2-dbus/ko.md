+++
title = "sudo 없애기 2: D-Bus, 권한 경계가 되는 버스"
description = "권한 없는 프로세스가 root 서비스에 일을 부탁하는 통로인 D-Bus에 대해, 시스템 버스와 세션 버스, 이름, 객체, 인터페이스, 메서드, 버스가 호출자를 위조할 수 없게 식별하는 방법, 그리고 버스 정책이 정할 수 있는 것과 정할 수 없는 것을 정리했습니다."
tags = ["security", "linux", "dbus"]
date = 2026-12-08T20:00:00
+++

[1편](/ko/posts/security/no-sudo/no-sudo-1-sudoers/)은 sudo가 호출자를 root로 바꿔 주는 도구라서 생기는 문제들로 끝났습니다. 그
반대 모양, 그러니까 이미 root로 도는 프로세스에 일을 부탁하는 모양에서 부탁이 오가는 통로가 D-Bus입니다. 이번 글에서는 D-Bus를
권한 경계라는 관점에서 보면서, 어떻게 생겼는지, 받는 쪽이 보내는 쪽을 어떻게 알아보는지, 그리고 버스 자체가 막을 수 있는 건
어디까지인지를 정리해 보려고 합니다.

## 버스 두 개

D-Bus는 프로세스 사이에 메시지를 주고받는 IPC입니다. 프로세스끼리 직접 연결하는 대신 모두 버스라는 중계 프로세스에 붙고, 버스가
메시지를 목적지로 전달해 주는 구조입니다.

| 버스 | 누구의 것 | 소켓 |
|---|---|---|
| 시스템 버스 | 시스템 전체. systemd, logind, NetworkManager 같은 시스템 서비스 | `/run/dbus/system_bus_socket` |
| 세션 버스 | 로그인한 사용자 한 명. 데스크톱 프로그램끼리 | `/run/user/<uid>/bus` |

권한 경계는 시스템 버스에 있습니다. 서비스는 root로 돌고, 클라이언트는 아무 사용자나 될 수 있습니다. 버스 구현으로는 전통적인
`dbus-daemon`과, 같은 프로토콜을 더 작고 빠르게 구현한 `dbus-broker`가 있고, Debian 12의 기본은 `dbus-daemon`입니다.

## 이름, 객체, 인터페이스, 메서드

`systemctl reboot`가 결국 호출하는 logind의 메서드로 각 개념을 보면 이렇습니다.

| 개념 | 예 | 뜻 |
|---|---|---|
| 잘 알려진 이름 | `org.freedesktop.login1` | 서비스가 버스에 등록한 이름. 클라이언트는 이 이름으로 목적지를 정함 |
| 고유 이름 | `:1.42` | 버스가 연결마다 붙이는 이름. 연결이 끊길 때까지 바뀌지 않고 재사용되지 않음 |
| 객체 경로 | `/org/freedesktop/login1` | 서비스 안의 객체 |
| 인터페이스 | `org.freedesktop.login1.Manager` | 메서드·시그널·속성의 묶음 |
| 메서드 | `Reboot(b interactive)` | 호출할 수 있는 함수. `b`는 인자 타입(불리언) |

`busctl`로 직접 확인해 볼 수 있습니다.

```sh
busctl list                                    # 버스에 붙은 이름들
busctl introspect org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager | grep -i reboot
```

`introspect` 결과에서 `.Reboot  method  b  -  -` 같은 줄이 그 메서드이고, 직접 호출할 수도 있습니다.

```sh
busctl call org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager Reboot b false
```

`systemctl reboot`가 하는 일이 사실상 이것입니다. `systemctl restart hmi.service`도 마찬가지로 `org.freedesktop.systemd1`의
`RestartUnit` 메서드를 부릅니다. 이 명령들은 sudo 없이 실행해도 버스로 부탁을 보내는 데까지는 문제가 없고, 들어줄지 말지는 받는
쪽이 정합니다.

## 받는 쪽은 보내는 쪽을 어떻게 아는가

권한 경계로서 D-Bus의 가장 중요한 성질은 클라이언트가 자기가 누구인지 스스로 주장하지 않는다는 점입니다.

1. 클라이언트가 버스의 유닉스 소켓에 연결하면, 커널이 연결 상대의 UID, GID, PID를 버스에 알려 줍니다(`SO_PEERCRED`). 클라이언트가
   바꿀 수 있는 값이 아닙니다.
2. 버스는 그 연결에 고유 이름(`:1.42`)을 붙이고 자격 증명을 기억해 둡니다.
3. 버스가 메시지를 전달할 때 보낸 쪽 필드(`sender`)는 버스가 직접 채웁니다. 클라이언트가 다른 이름을 적어 보내도 덮어씁니다.
4. 서비스는 `sender`를 가지고 버스에 묻습니다. `org.freedesktop.DBus.GetConnectionCredentials(":1.42")`는 그 연결의
   `UnixUserID`, `ProcessID` 등을 돌려줍니다.

sudo와 비교하면 차이가 분명합니다. sudo는 호출자의 프로세스 안에서 시작해서 그 환경을 하나하나 의심해야 했지만, D-Bus 서비스는
자기 환경에서 이미 돌고 있고 호출자에게서 받는 건 타입이 정해진 메시지와 커널이 보증한 신원뿐입니다.

| | sudo | D-Bus 서비스 |
|---|---|---|
| 권한 있는 코드가 도는 곳 | 호출자가 만든 프로세스 | 처음부터 따로 떠 있는 프로세스 |
| 호출자에게서 물려받는 것 | 환경 변수, fd, 리소스 제한, 터미널 | 없음. 메시지 인자만 |
| 호출자 신원 | 자기 UID를 보고 판단 | 버스가 커널에서 받아 전달 |
| `NoNewPrivileges` 아래에서 | 동작하지 않음 | 메시지일 뿐이라 상관없음 |
| 허용 단위 | 실행 파일과 인자 | 서비스가 정의한 메서드 |

## 버스 정책

버스는 메시지를 전달하기 전에 자기 정책도 확인합니다. 시스템 버스의 정책은 XML 파일로, Debian에서는 `/usr/share/dbus-1/system.d/`
(관리자용으로는 `/etc/dbus-1/system.d/`)에 있습니다. 기본 정책(`/usr/share/dbus-1/system.conf`)은 이름을 소유하는 것과 메서드
호출을 막아 두고, 서비스마다 자기 파일에서 필요한 만큼만 엽니다.

```xml
<!-- /usr/share/dbus-1/system.d/com.example.Robot1.conf -->
<busconfig>
  <policy user="root">
    <allow own="com.example.Robot1"/>
  </policy>
  <policy group="maint">
    <allow send_destination="com.example.Robot1"/>
  </policy>
</busconfig>
```

root만 이 이름을 가질 수 있고(그래서 다른 프로세스가 서비스인 척 이름을 가로챌 수 없고), `maint` 그룹만 메시지를 보낼 수 있다는
뜻입니다. `send_interface`, `send_member`로 인터페이스나 메서드 단위까지 좁힐 수도 있습니다.

그런데 버스 정책이 볼 수 있는 건 딱 여기까지입니다.

- 인자는 보지 못합니다. `RestartUnit("hmi.service")`는 허용하고 `RestartUnit("ssh.service")`는 막는 식의 규칙은 쓸 수 없습니다.
- 상황을 모릅니다. 호출자가 로컬 콘솔 앞에 앉은 사람인지, SSH로 들어왔는지, 데스크톱 세션이 활성 상태인지 같은 건 정책의 재료가
  되지 못합니다.
- 사람에게 물어볼 수 없습니다. "비밀번호를 입력하면 허용" 같은 결정은 버스가 할 수 없습니다.

그래서 systemd나 logind의 정책 파일은 사실상 누구에게나 메시지를 보낼 수 있게 열어 두고, 메서드마다 허용할지는 서비스가 직접
판단합니다. 그리고 서비스마다 그 판단 코드를 따로 짜는 대신 물어보는 곳이 하나 있는데, 그게 polkit입니다.

## 확인해 볼 것들

```sh
busctl status org.freedesktop.systemd1           # 그 이름을 가진 프로세스와 자격 증명
busctl tree org.freedesktop.systemd1             # 객체 트리
busctl monitor org.freedesktop.login1            # 오가는 메시지 (root로)
```

`busctl monitor`가 root를 요구하는 것도 같은 이야기입니다. 남의 메시지를 엿듣는 것 자체가 권한 있는 작업이니까요.

### 메서드를 직접 불러 보기

객체와 메서드라는 말이 추상적으로 느껴진다면 `busctl`로 직접 불러 보는 게 가장 빨리 감을 잡는 방법입니다. 일반 사용자로도
읽기는 대부분 허용되어 있습니다.

```sh
busctl introspect org.freedesktop.hostname1 /org/freedesktop/hostname1      # 인터페이스, 메서드, 속성 목록
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
  org.freedesktop.systemd1.Manager GetUnit s ssh.service
# o "/org/freedesktop/systemd1/unit/ssh_2eservice"
busctl get-property org.freedesktop.systemd1 /org/freedesktop/systemd1/unit/ssh_2eservice \
  org.freedesktop.systemd1.Unit ActiveState
# s "active"
```

`call` 뒤의 `s`는 인자의 타입 시그니처로, 문자열 하나를 넘긴다는 뜻입니다. 돌아온 `o`는 객체 경로라는 뜻이고, 유닛 이름의 `.`이
`_2e`로 이스케이프된 것도 볼 수 있습니다. 같은 방식으로 `StartUnit`처럼 상태를 바꾸는 메서드를 일반 사용자로 부르면 이번에는
"Interactive authentication required" 같은 오류가 돌아오는데, systemd가 이 요청을 그냥 거절한 게 아니라 polkit에 물어보고 받은
답입니다. 그 질문이 어떻게 판단되는지가 다음 글의 주제입니다.

다음 [3편](/ko/posts/security/no-sudo/no-sudo-3-polkit/)에서는 polkit을 다뤄 보겠습니다.
