+++
title = "42 Paris"
description = "École 42 Paris에서 통과한 프로젝트를 주제별로 모아 두었습니다. C로 만든 libft에서 시작해서 Rust 커널, BGP-EVPN 실습, Kubernetes까지, 각 프로젝트의 코드와 상세 글로 이어집니다."
in_menu = true
+++

[École 42](https://42.fr)에는 교수도 강의도 없고, 학생들이 프로젝트를 직접 만들면서 배우고, 모든 프로젝트는 다른 학생들이
얼굴을 맞대고 평가하는 방식으로 돌아갑니다. 학비가 없는 대신 입학 전에 4주 동안 매일 과제를 푸는 피신(Piscine)이라는 선발 과정을
거쳐야 하고, 들어간 뒤에는 모두가 같은 순서로 밟는 공통 과정(common core)을 마치고 나서 관심 분야별 심화 과정(outer core)으로
넘어가게 됩니다.

아래는 제가 42 Paris(로그인 `ychun`)에서 통과한 프로젝트를 주제별로 정리한 것입니다. 이름을 누르면 해당 저장소로 이동하고, 전체
목록은 [PfClaKr/Ecole42Paris](https://github.com/PfClaKr/Ecole42Paris)에 있습니다.

<p class="stats-42"><a href="https://42cv.dev/ychun" rel="noopener"><img src="https://42cv.dev/api/badge/cmp1jhhsl00020jt1xrx8atv5/stats?cursusId=21&amp;coalitionId=48" alt="ychun의 42 통계" loading="lazy" decoding="async"></a></p>

## C 기초

표준 라이브러리 없이 메모리와 문자열을 직접 다루는 단계로, 여기서 만든 `libft`를 이후 C 프로젝트에서 쭉 가져다 쓰게 됩니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [libft](https://github.com/PfClaKr/Ecole42Paris_libft) | 문자열·메모리·연결 리스트 함수를 직접 구현한 C 표준 라이브러리. 이후 프로젝트에서 계속 재사용 · [상세 글](/ko/posts/42/common-core/libft/) | C |
| [ft_printf](https://github.com/PfClaKr/Ecole42Paris_ftprintf) | 가변 인자로 `printf` 재구현 · [상세 글](/ko/posts/42/common-core/ft-printf/) | C |
| [get_next_line](https://github.com/PfClaKr/Ecole42Paris_GNL) | static 버퍼로 파일 디스크립터를 한 줄씩 읽기. 보너스는 여러 fd 동시 처리 · [상세 글](/ko/posts/42/common-core/get-next-line/) | C |
| [push_swap](https://github.com/PfClaKr/Ecole42Paris_PushSwap) | 스택 두 개와 제한된 연산만으로 정수를 최소 횟수로 정렬. 피벗 기반 분할 + `checker` 구현 · [상세 글](/ko/posts/42/common-core/push-swap/) | C |
| [so_long](https://github.com/PfClaKr/Ecole42Paris_Solong) | MiniLibX로 렌더링하는 작은 2D 게임 · [상세 글](/ko/posts/42/common-core/so-long/) | C, MiniLibX |

## 유닉스 프로세스와 동시성

시그널, `fork`와 파이프, 스레드와 뮤텍스처럼 운영체제가 프로세스를 다루는 방식을 직접 부딪히면서 배우는 과제들입니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [minitalk](https://github.com/PfClaKr/Ecole42Paris_Minitalk) | `SIGUSR1`/`SIGUSR2` 시그널만으로 문자열을 비트 단위로 주고받는 클라이언트/서버 · [상세 글](/ko/posts/42/common-core/minitalk/) | C, 시그널 |
| [minishell](https://github.com/PfClaKr/Ecole42Paris_MiniShell) | bash를 닮은 셸: 파싱, 파이프, 리다이렉션, heredoc, 환경 변수, 빌트인 (2인 팀) · [상세 글](/ko/posts/42/common-core/minishell/) | C |
| [Philosophers](https://github.com/PfClaKr/Ecole42Paris_Philosophers) | 스레드와 뮤텍스로 푸는 식사하는 철학자 문제 · [상세 글](/ko/posts/42/common-core/philosophers/) | C, pthreads |

## 그래픽스

창을 띄우는 MiniLibX 말고는 따로 기대는 것 없이, 벡터 계산부터 조명까지 레이 트레이서를 처음부터 만드는 과제입니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [miniRT](https://github.com/PfClaKr/Ecole42Paris_miniRT) | 레이 트레이서: 구·평면·원기둥·원뿔, 퐁(Phong) 조명과 그림자. 보너스로 체커보드·범프·이미지 텍스처 · [상세 글](/ko/posts/42/common-core/minirt/) | C, MiniLibX |

## C++

C++98 기준으로 클래스, 상속, 템플릿, STL을 차례로 익히고, 마지막에는 그걸로 실제로 동작하는 HTTP 서버를 만들게 됩니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [CPP 모듈 00–09](https://github.com/PfClaKr/Ecole42Paris_CppModule) | 클래스와 다형성부터 템플릿, STL 컨테이너까지. 마지막은 비트코인 환율 계산기, RPN 계산기, Ford-Johnson 병합 삽입 정렬 · [상세 글](/ko/posts/42/common-core/cpp-modules/) | C++98 |
| [webserv](https://github.com/PfClaKr/Ecole42Paris_Webserv) | nginx 스타일 설정, 논블로킹 I/O, 정적 파일, 업로드, CGI를 지원하는 HTTP/1.1 서버 (팀 프로젝트) · [상세 글](/ko/posts/42/common-core/webserv/) | C++98 |

## 저수준과 커널

어셈블리와 호출 규약에서 시작해서 Linux 커널 모듈, 그리고 아무것도 없는 상태에서 부팅하는 커널까지 내려가는 과제들입니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [libasm](https://github.com/PfClaKr/libasm-x86_64) | System V ABI에 맞춰 x86-64 어셈블리로 작성한 `strlen`, `strcpy`, `strcmp`, `strdup`, `read`, `write` · [상세 글](/ko/posts/42/outer-core/unix/libasm/) | NASM |
| [little-penguin-1](https://github.com/PfClaKr/Ecole42Paris_LittlePenguin) | 리눅스 커널 과제: 커스텀 커널 빌드, 모듈, USB 핫플러그, misc 디바이스, debugfs, procfs · [상세 글](/ko/posts/42/outer-core/unix/little-penguin/) | C, Linux |
| [KFS 1–4](https://github.com/PfClaKr/KFS) | 처음부터 만든 커널: 부팅, GDT/IDT, 인터럽트, 페이징, 힙 할당자, 셸 (2인 팀) · [상세 글](/ko/posts/42/outer-core/unix/kfs-rust-kernel/) | Rust |

## 보안

격리된 가상 머신 안에서 취약한 바이너리와 백도어가 어떻게 동작하는지 들여다보고, 그걸 막는 방법을 이해하는 과제들입니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [RainFall](https://github.com/PfClaKr/Ecole42Paris_Rainfall) | 바이너리 익스플로잇 14단계: 리버스 엔지니어링, 스택·힙 오버플로, 포맷 스트링 · [상세 글](/ko/posts/42/outer-core/security/rainfall/) | GDB, Python |
| [OverRide](https://github.com/PfClaKr/Ecole42Paris_Override) | RainFall의 후속 과제, 익스플로잇 10단계 · [상세 글](/ko/posts/42/outer-core/security/override/) | GDB, Python |
| [ft_shield](https://github.com/PfClaKr/Ecole42Paris_ft_shield) | 격리된 VM 전용 교육용 트로이 목마. 지속성(persistence)과 백도어가 어떻게 동작하고 어떻게 찾아내는지 이해하기 위한 과제 · [상세 글](/ko/posts/42/outer-core/security/ft-shield/) | C, systemd |

## 네트워크

패킷을 직접 만들어 보내는 것부터 데이터센터에서 쓰는 오버레이 네트워크 구성까지 다룹니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [ft_ping](https://github.com/PfClaKr/Ecole42Paris_ft_ping) | raw ICMP 소켓으로 `ping` 재구현: 체크섬, TTL, 타임아웃, RTT 통계 · [상세 글](/ko/posts/42/outer-core/system-administration/ft-ping-raw-sockets/) | C |
| [BADASS](https://github.com/PfClaKr/Ecole42Paris_BADASS) | FRRouting을 쓴 GNS3 실습: 정적·멀티캐스트 VXLAN, 그리고 Route Reflector를 둔 BGP-EVPN 스파인-리프 구조 · [상세 글](/ko/posts/42/outer-core/system-administration/badass-bgp-evpn-vxlan/) | GNS3, FRR, Docker |

## DevOps와 웹

컨테이너, Kubernetes, GitOps로 서비스를 띄우는 방법과, 여럿이 함께 만든 실시간 웹 서비스가 들어 있습니다.

| 프로젝트 | 내용 | 기술 |
|---|---|---|
| [Inception](https://github.com/PfClaKr/Ecole42Paris_Inception) | nginx(TLS), WordPress/PHP-FPM, MariaDB를 각각 직접 작성한 컨테이너로 구성 · [상세 글](/ko/posts/42/common-core/inception/) | Docker Compose |
| [Inception-of-Things](https://github.com/PfClaKr/Ecole42Paris_Inception_of_Things) | Vagrant 위 K3s 클러스터, 호스트 기반 Ingress 라우팅, K3d 위 Argo CD로 GitOps (2인 팀) · [상세 글](/ko/posts/42/outer-core/system-administration/inception-of-things/) | Vagrant, K3s, Argo CD |
| [ft_transcendence](https://github.com/sleepychloe/ft_transcendance) | 42 OAuth, 3D 모드, 토너먼트, ELK 로깅을 갖춘 실시간 멀티플레이 퐁 웹앱 (3인 팀, 125/100) · [상세 글](/ko/posts/42/common-core/ft-transcendence/) | Django, Channels, PostgreSQL, Three.js |
