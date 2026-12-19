+++
title = "소개"
description = "파리에서 임베디드 리눅스 엔지니어로 일하고 있는 전유건의 소개, 경력, 연락처입니다."
in_menu = true
+++

## 안녕하세요

안녕하세요, 저는 BALYO라는 회사에서 일하고 있는 **전유건**(YuGeon JEON, PfClaKr)입니다. 현재 파리에서 생활하고 있고,
42 Paris에서 석사급 과정을 마친 뒤 쭉 이곳에 정착하게 되었습니다.

회사에서는 무인 지게차에 들어가는 Linux OS 관련 업무를 주로 맡고 있습니다. OS를 빌드하고 배포하는 일뿐만 아니라,
실제 하드웨어와의 호환, 회사에서 쓰는 SDK 관리까지 하고 있는 중입니다. 오래된 로봇 프로그램이 지금의 OS 위에서도
그대로 돌아가게 하면서, OS 자체는 깨끗하게 지키는 방법을 요즘 가장 많이 고민하고 있습니다.

일 밖에서는 저수준 쪽을 파고드는 걸 좋아해서, [Rust로 32비트 x86 커널](/ko/posts/42/outer-core/unix/kfs-rust-kernel/)을
만들어 보기도 했고 [libc 함수를 x86-64 어셈블리로](/ko/posts/42/outer-core/unix/libasm/) 다시 짜 보기도 했습니다.

파리에서 공부하는 동안에는 한식당에서 아르바이트를 했습니다. 파리는 집세가 비싼 도시라 공부를 이어가려면 일을
해야 했고, 한 가게에서 오래 일하다 보니 매니저 역할까지 맡게 되었습니다. 개발과는 다른 일이지만 그때 배운 게 많아서
경력란에도 적어 두었습니다.

## 이 블로그에서 다루는 것

일하면서 부딪힌 것들과 개인적으로 만들어 본 것들을 정리하고 있고, 저처럼 Linux OS를 다루는 엔지니어분들께 조금이라도 도움이 되었으면
하는 마음으로 쓰고 있습니다. 주제별로 시작하기 좋은 글을 모아 보면 이렇습니다.

- Linux 부팅과 셸 도구: 펌웨어에서 부트로더, initramfs까지 이어지는 [부팅 과정](/ko/posts/unix/boot/boot-1-firmware/), 그리고
  [sed](/ko/posts/unix/bash/sed/)와 [awk, xargs, find](/ko/posts/unix/bash/awk-xargs-find/)
- OS 업데이트와 이미지 빌드: [A/B 파티션](/ko/posts/architecture/os/ota-update/ab-partitions/),
  [OverlayFS](/ko/posts/architecture/os/ota-update/overlayfs/), [RAUC](/ko/posts/architecture/os/ota-update/rauc/), 그리고 preseed와
  Packer, GitLab CI로 이어지는 [OS 이미지 빌드](/ko/posts/architecture/os/image-build/image-1-preseed/)
- 보안: D-Bus와 polkit으로 권한을 나누는 [sudo 없애기](/ko/posts/security/no-sudo/no-sudo-1-sudoers/)와, CRA에서 IEC 62443까지 로봇에
  걸리는 규제를 정리한 [로봇 사이버보안](/ko/posts/security/robotics/robot-sec-1-map/) 시리즈
- 42 Paris: 과제마다 쓴 상세 글은 [42 Paris 페이지](/ko/42/)에서 찾으실 수 있습니다.
- 개인 프로젝트: 압축만 풀면 쓰는 vim 환경 [vimzip](/ko/posts/etc/personal/vimzip/vimzip/), 서버 없이 동기화되는 메모 앱
  [Ymemo](/ko/posts/etc/personal/ymemo/ymemo-1-architecture/), 그리고 [이 블로그를 만든 과정](/ko/posts/etc/personal/this-blog/part-1-content/)과
  새 Linux 머신에서 쓰는 [setting_linux](/ko/posts/etc/setting-linux/)

## 경력

**임베디드 리눅스 엔지니어, R&D System Interface**, BALYO · 2026년 4월 – 현재

- OS 빌드부터 보안 패치, 이미지 생성까지 자동으로 돌아가는 파이프라인을 만들었습니다. 빌드 한 번에 40분 정도 걸리고,
  Ansible로 여러 로봇에 배포하는 작업을 진행하고 있습니다.
- 10년 넘게 TinyCore, Ubuntu 14–16, Debian 11 위에서 쓰던 로보틱스 SDK 20여 개 버전을 Debian 13으로 옮겼습니다.
- RAUC로 A/B 파티션 OTA 업데이트를 설계했습니다. 데이터는 시스템과 분리해 두고, 업데이트가 잘못되면 이전 상태로
  안전하게 돌아갈 수 있게 했습니다.

**리눅스 시스템 엔지니어 인턴, R&D System Interface**, BALYO · 2025년 9월 – 2026년 3월

- 로봇에 들어가는 OS를 처음부터 다시 만들고, 예전 방식의 부팅을 UEFI로 바꿨습니다.
- 몇 년 동안 손으로 고쳐 가며 쓰던 OS를, 누가 빌드해도 같은 결과가 나오는 자동 빌드(CI/CD)로 바꿨습니다.
- 오래된 산업용 PC들도 새 OS에서 돌아가게 맞추고, 여러 로봇의 로그를 서버 한 곳에 모아 디버깅할 수 있게 했습니다.
- 핵심 로봇 도구들을 C 수준에서 디버깅했습니다.

**레스토랑 매니저 (학업 병행 아르바이트)**, Restaurant Soon (샹젤리제)

- 56석 한식당에서 직원 관리, 회계, 가게 관리, 서비스를 맡았습니다.

## 학력

**42 Paris** · 2021 – 2026년 10월

RNCP 레벨 7(석사급) *Expert en architecture informatique*, 정보 시스템 및 네트워크 옵션.
프로젝트 전체 목록은 [42 Paris 페이지](/ko/42/)에 있습니다.

## 기술 스택

| 분야        | 도구                                                 |
|-------------|------------------------------------------------------|
| 언어        | C, Rust, x86 어셈블리, C++, Python, Bash             |
| 시스템      | 임베디드 리눅스, 리눅스 커널, UEFI, systemd, Debian  |
| 빌드·배포   | GitLab CI, Ansible, RAUC (A/B OTA), Docker           |
| 저수준      | 커널 개발, 리버스 엔지니어링, 디버깅                 |

언어: 한국어(모국어), 프랑스어(업무 능숙), 영어(업무 가능).

## 연락처

- GitHub: [@PfClaKr](https://github.com/PfClaKr)
- LinkedIn: [pfclakr](https://www.linkedin.com/in/pfclakr)
