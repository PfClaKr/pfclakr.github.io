+++
title = "sudo 없애기 4: 기존 action에 규칙 달기 vs root 데몬 만들기"
description = "polkit으로 sudo를 대신하는 두 가지 길, systemd나 logind처럼 이미 polkit에 묻는 서비스의 action에 규칙을 다는 방법과 원하는 작업만 노출하는 root D-Bus 데몬을 직접 만드는 방법을 예제, 빠지기 쉬운 함정, 장단점과 함께 비교했습니다."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-12T20:00:00
+++

[3편](/ko/posts/security/no-sudo/no-sudo-3-polkit/)은 "규칙이 판단할 수 있는 건 서비스가 넘겨준 details까지"라는 말로 끝났습니다.
그러면 sudo가 하던 일을 polkit으로 옮길 때 길은 두 가지가 됩니다. 이미 있는 서비스가 묻는 질문에 답을 다는 것, 아니면 내가 원하는
질문을 묻는 서비스를 직접 만드는 것입니다.

정비 기사 계정(`maint` 그룹)과 HMI가 sudo로 하던 일은 이렇습니다.

| 작업 | 지금까지 | 이미 있는 polkit action |
|---|---|---|
| HMI 재시작 | `sudo systemctl restart hmi.service` | `org.freedesktop.systemd1.manage-units` (`unit`, `verb` details) |
| 재부팅 | `sudo reboot` | `org.freedesktop.login1.reboot` 계열 |
| 로그 묶기 | `sudo /usr/local/bin/collect-logs` | 없음 |
| 업데이트 설치 | `sudo rauc install …` | 없음 |

## 방법 A: 기존 action에 규칙 달기

systemd와 logind는 이미 polkit에 묻고 있기 때문에, 규칙 파일 하나로 첫 두 줄은 해결됩니다.

```js
// /usr/share/polkit-1/rules.d/60-maint.rules
polkit.addRule(function (action, subject) {
    if (!subject.isInGroup("maint")) {
        return polkit.Result.NOT_HANDLED;
    }
    if (action.id == "org.freedesktop.systemd1.manage-units" &&
        action.lookup("unit") == "hmi.service" &&
        action.lookup("verb") == "restart") {
        return polkit.Result.YES;
    }
    if (action.id == "org.freedesktop.login1.reboot" ||
        action.id == "org.freedesktop.login1.reboot-multiple-sessions") {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

이제 `maint`로 로그인한 기사는 `systemctl restart hmi.service`와 `systemctl reboot`를 sudo 없이 실행할 수 있습니다. 새로 쓴 root
코드는 한 줄도 없고, 판단은 polkitd가, 일은 원래 그 일을 하던 systemd와 logind가 합니다. 규칙 파일은 `/usr`에 있으니 업데이트로만
바뀝니다.

### 함정: action은 생각보다 넓다

규칙이 짧아 보이는 만큼 조건 하나를 빠뜨리기도 쉽습니다.

- details를 안 보면 전부 허용됩니다. `action.id == "org.freedesktop.systemd1.manage-units"`만 확인하면 모든 유닛에 대한 모든 동사를
  허용하게 되고, HMI를 재시작하라고 준 권한으로 안전 관련 서비스를 `stop`하거나 `rescue.target`을 `start`할 수 있게 됩니다. 그래서
  `unit`과 `verb`를 둘 다 봐야 합니다.
- details가 없는 action도 있습니다. 서비스마다 details를 얼마나 넘기는지가 달라서, NetworkManager의
  `org.freedesktop.NetworkManager.settings.modify.system`은 시스템 연결 설정 전체를 바꾸는 권한이라 "Wi-Fi 하나만"으로 좁힐 수
  없습니다. timedated의 `set-time`도 아무 시각이나 허용하는데, 인증서 유효 기간과 로그 순서가 시각에 기대는 로봇에서는 가볍지 않은
  권한입니다.
- 비슷한 이름의 다른 action이 있습니다. logind에는 `reboot` 말고도 로봇이 움직이는 동안 걸어 둔 inhibitor lock을 무시하고 재부팅하는
  `reboot-ignore-inhibit`이 있어서, 정규식으로 `reboot`이 들어간 action을 한꺼번에 허용하면 이것까지 주게 됩니다.
- action은 각 서비스의 API입니다. 이름과 details는 버전에 따라 늘거나 바뀌기 때문에, 업데이트로 systemd 버전이 바뀌면 규칙도 다시
  봐야 합니다.

### 한계: action이 없는 작업

남은 두 줄은 방법 A로는 할 수 없습니다. 로그 묶기는 다른 서비스의 로그와 코어 덤프를 읽는 제조사 고유의 스크립트라서, 그런 걸
대신 해 주는 서비스가 없습니다. RAUC는 D-Bus 인터페이스가 있지만 polkit에 묻지 않기 때문에, 버스 정책으로 "이 그룹은 RAUC에
메시지를 보낼 수 있다"까지만 정할 수 있습니다. 결국 방법 A는 누군가 이미 polkit을 쓰는 서비스를 만들어 둔 작업까지만 덮을 수
있습니다.

## 방법 B: root 데몬 만들기

이번에는 그 "누군가"가 직접 되는 방법입니다. 시스템 버스에 `com.example.Robot1`이라는 이름으로 붙는 작은 root 데몬을 만들고,
필요한 작업만 메서드로 노출합니다.

```mermaid
sequenceDiagram
  participant M as maint (uid 1001)
  participant D as robotd (root)
  participant P as polkitd
  M->>D: InstallUpdate("/data/update/incoming.raucb")
  D->>P: CheckAuthorization(system-bus-name=sender,<br/>"com.example.robot.install-update", {})
  P-->>D: 허용
  D->>D: 경로 검증, rauc install
  D-->>M: 결과
```

필요한 파일은 세 가지입니다.

1. 버스 정책: root만 `com.example.Robot1`을 소유하고, `maint` 그룹만 메시지를 보낼 수 있게 합니다. [2편](/ko/posts/security/no-sudo/no-sudo-2-dbus/#버스-정책)에서 본 파일 그대로입니다.
2. polkit action: 작업마다 하나씩 두고, 기본값은 전부 `no`로 합니다.

   ```xml
   <!-- /usr/share/polkit-1/actions/com.example.robot.policy -->
   <policyconfig>
     <action id="com.example.robot.install-update">
       <description>Install a robot update bundle</description>
       <defaults>
         <allow_any>no</allow_any>
         <allow_inactive>no</allow_inactive>
         <allow_active>no</allow_active>
       </defaults>
     </action>
     <!-- restart-hmi, reboot, collect-logs도 같은 모양 -->
   </policyconfig>
   ```

3. 규칙: `com.example.robot.`으로 시작하는 action을 `maint`에게 `YES`로 줍니다.

데몬이 하는 판단의 핵심은 polkitd의 메서드 하나입니다.

```text
org.freedesktop.PolicyKit1.Authority.CheckAuthorization(
    (sa{sv}) subject,          # ("system-bus-name", {"name": <":1.42">})
    s        action_id,        # "com.example.robot.install-update"
    a{ss}    details,          # 규칙에 넘길 추가 정보
    u        flags,            # 0: 사람에게 묻지 않음
    s        cancellation_id)
  → (b is_authorized, b is_challenge, a{ss} details)
```

직접 만들 때 지켜야 할 것들은 이렇습니다.

- 주체는 메시지의 `sender`로 만듭니다. 클라이언트가 인자로 넘긴 PID나 UID를 믿으면 안 됩니다.
- 허용된 뒤에도 인자는 코드로 검증합니다. 경로라면 정해진 디렉터리 밖을 가리키지 않는지, 이름이라면 허용 목록에 있는지를 봅니다.
- 데몬도 9편처럼 systemd 샌드박스로 묶습니다. root라도 필요 없는 건 걷어 낼 수 있습니다.
- D-Bus 활성화(`SystemdService=`)로 띄우면 호출이 올 때만 시작되기 때문에, 늘 떠 있는 root 프로세스가 되지 않습니다.

이렇게 만들면 허용 단위가 정확히 원하는 모양이 됩니다. 기사가 받는 권한은 "업데이트 설치"이지 "`rauc`에 아무 인자나"가 아니고,
감사할 곳도 데몬 하나뿐입니다. 대신 새 root 코드가 생깁니다. 버스 처리, polkit 호출, 인자 검증, 에러 처리를 직접 짜고, 테스트하고,
패키징하고, 취약점이 나오면 고쳐서 내보내야 합니다. 3편의 CVE-2021-3560이 polkitd 안의 버그였다는 걸 떠올려 보면, 같은 종류의
실수를 내 데몬이 하지 않으리라는 보장은 없습니다.

## 어느 방법이든 확인해야 할 것

A든 B든 "허용한 것만 되는가"를 확인하는 테스트는 같은 모양입니다. 허용 범위를 넓게 잡는 실수는 평소에는 아무 문제가 없어 보이기
때문에, 거부되어야 하는 경우를 일부러 테스트에 넣어 두는 게 중요합니다.

| 누가 | 무엇을 | 기대 결과 |
|---|---|---|
| 기사 계정 | 허용한 작업 | 성공 |
| 기사 계정 | 허용하지 않은 다른 작업 (다른 유닛, 다른 메서드) | 거부 |
| 기사 계정 | 허용한 작업에 이상한 인자 (빈 값, `../`가 들어간 경로, 아주 긴 문자열) | 거부 |
| 다른 일반 계정 | 허용한 작업 | 거부 |
| 기사 계정, SSH가 아닌 다른 경로 | 허용한 작업 | 정책에 따라 성공 또는 거부 |

이 표를 이미지 빌드 뒤에 VM에서 자동으로 돌려 두면, Debian 업데이트로 업스트림 action이 바뀌거나(A), 데몬 코드를 고치다 인자 검사를
빠뜨리는(B) 회귀를 릴리스 전에 잡을 수 있습니다. 결과는 성공과 거부만 보지 말고, 거부되었을 때 로그에 누가 무엇을 시도했는지가
남는지까지 같이 확인해 두는 게 좋습니다.

## 비교

| | A: 기존 action + 규칙 | B: 자체 root 데몬 |
|---|---|---|
| 새로 쓰는 root 코드 | 없음 | 데몬 전체 |
| 허용 단위 | 서비스가 정한 action과 details | 내가 정한 메서드와 인자 |
| 덮는 작업 | polkit을 쓰는 서비스가 있는 것만 | 무엇이든 |
| 인자 검증 | details가 있는 만큼 | 코드로 원하는 만큼 |
| 감사할 곳 | 규칙 파일 + 서비스마다의 로그 | 데몬 하나 |
| 업데이트 때 | 업스트림 action이 바뀌었는지 확인 | 내 코드의 테스트와 릴리스 |
| 실수하면 | 규칙이 생각보다 넓어짐 | root 프로세스의 버그 |

A는 코드가 없는 대신 남이 정한 질문의 크기에 묶이고, B는 질문을 마음대로 정할 수 있는 대신 그 질문에 답하는 root 코드를 책임져야
합니다. 그런데 둘 중 하나를 고르기보다, A에서 가져올 것과 B에서 가져올 것을 나눌 수도 있습니다. 판단은 이미 검증된 문에 맡기고,
root로 하는 일은 내가 쓴 코드 한곳에 모으는 방식입니다. 그렇다면 그 코드가 꼭 D-Bus 데몬이어야 할까요?

다음 [5편](/ko/posts/security/no-sudo/no-sudo-5-choice/)에서는 systemd 템플릿 유닛 하나로 이걸 모은 방법을 정리하겠습니다.
