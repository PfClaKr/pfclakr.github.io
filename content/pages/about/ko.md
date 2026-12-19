+++
title = "소개"
description = "저는 누구이고, 무엇을 하며, 어떻게 연락할 수 있는지."
in_menu = true
+++

## 안녕하세요 👋

**전유건**(YuGeon JEON, PfClaKr)입니다. 프랑스 파리에서 일하는 임베디드 리눅스 엔지니어입니다.
BALYO에서 자율주행 지게차의 OS 계층을 맡아, 부트 체인부터 플릿 배포까지 다룹니다.

로봇의 임베디드 OS를 처음부터 다시 만들고 레거시 부트를 UEFI로 옮겼으며, 절차가 없던 곳에
재현 가능한 자동화 OS 빌드를 세웠습니다. 지금은 그 위에서 보안 유지보수 파이프라인(빌드·패치·배포 자동화)이 돌아갑니다.

일 밖에서는 저수준을 파고드는 걸 좋아합니다. [Rust로 만든 32비트 x86 커널](/ko/posts/42/outer-core/unix/kfs-rust-kernel/),
[x86-64 어셈블리로 다시 짠 libc 함수](/ko/posts/42/outer-core/unix/libasm/) 같은 것들입니다.

개발 전에는 샹젤리제의 레스토랑을 운영했습니다(팀, 회계, 운영).
책임감, 그리고 실제 운영 환경의 제약 속에서 일하는 법을 그때 배웠습니다.

## 경력

**임베디드 리눅스 엔지니어 — R&D System Interface**, BALYO · 2026년 4월 – 현재

- OS 보안 유지보수 파이프라인: 빌드 → 보안 패치 → OS 이미지 자동화(빌드당 약 40분), Ansible 기반 플릿 배포 진행 중.
- 10년 된 로보틱스 SDK 20여 개 버전(TinyCore, Ubuntu 14–16, Debian 11)을 Debian 13으로 포팅.
- RAUC 기반 A/B 파티션 OTA 업데이트 설계: 영속 데이터와 시스템 분리, 안전이 중요한 로봇에서의 안전한 롤백.

**리눅스 시스템 엔지니어 인턴 — R&D System Interface**, BALYO · 2025년 9월 – 2026년 3월

- 로봇 임베디드 OS를 처음부터 재구축하고 레거시 부트를 UEFI로 마이그레이션.
- 수년간 손으로 고쳐 오던 OS를 완전 자동화·재현 가능한 빌드(CI/CD)로 교체.
- 구형 산업용 PC 플랫폼을 새 OS에 맞추고, 여러 로봇의 로그를 한 서버로 모아 플릿 디버깅.
- 핵심 로보틱스 도구의 C 저수준 디버깅.

**레스토랑 매니저**, Restaurant Soon (샹젤리제)

- 56석 레스토랑 운영: 팀 관리, 회계, 유지보수, 서비스.

## 학력

**42 Paris** · 2021 – 2026년 10월 —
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
