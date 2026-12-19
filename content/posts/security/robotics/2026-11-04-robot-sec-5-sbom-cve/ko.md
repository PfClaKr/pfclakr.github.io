+++
title = "로봇 사이버보안 5: Debian 이미지의 SBOM과 CVE"
description = "CI에서 syft로 로봇의 Debian 루트 파일시스템에서 CycloneDX SBOM을 만들고, 릴리스마다 Dependency-Track에 넣고, 돌아오는 결과를 다루는 방법을 정리했습니다. 업스트림 버전 매칭과 Debian의 백포트 수정, 커널 CVE의 양, 이미지에 있으면 안 되는 패키지, 그리고 판단을 VEX로 기록하는 것까지 다룹니다."
tags = ["security", "robotics", "cra", "linux", "debian"]
date = 2026-11-04T20:00:00
+++

[4편](/ko/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)에서 CRA의 취약점 처리는 제품 안에 무엇이 있는지 아는 것에서
시작한다고 했습니다. Debian 기반 로봇에서는 이게 꽤 구체적인 질문이고 답도 구체적인데, 바로 이미지의 패키지 데이터베이스입니다.
이번 편에서는 그 답을 CI 파이프라인에서 누군가 조치할 수 있는 finding 목록까지 따라가 보려고 합니다.

## SBOM은 어디서 오나

이미지는 CI에서 빌드되고([이미지 빌드 시리즈](/ko/posts/architecture/os/image-build/image-3-gitlab-ci/)처럼 Packer와 RAUC 번들로),
SBOM은 현장의 로봇이 아니라 같은 빌드 결과물에서 만듭니다. 그래야 정확히 릴리스된 것을 설명하고, 어느 태그든 다시 만들 수 있습니다.

syft는 OS 이미지에 잘 맞는 도구입니다. 디렉터리를 가리키면 `/var/lib/dpkg/status`를 읽고, `/etc/os-release`로 배포판을 알아보고,
apt 밖에서 설치된 언어 패키지(Python, Node, Go 바이너리)도 찾아냅니다. 이런 잡 하나가 빌드된 루트 파일시스템을 CycloneDX 문서로 바꿔서
Dependency-Track에 넘겨줍니다.

```yaml
sbom:
  stage: release
  needs: [build-image]
  rules:
    - if: $CI_COMMIT_TAG
  script:
    - mkdir -p rootfs && sudo mount -o loop,ro output/rootfs.ext4 rootfs
    - syft scan dir:rootfs --source-name robot-os --source-version "$CI_COMMIT_TAG"
        -o cyclonedx-json=sbom.cdx.json
    - sudo umount rootfs
    - curl --fail -X POST "$DT_URL/api/v1/bom" -H "X-Api-Key: $DT_API_KEY"
        -F "projectName=robot-os" -F "projectVersion=$CI_COMMIT_TAG"
        -F "autoCreate=true" -F "bom=@sbom.cdx.json"
  artifacts:
    paths: [sbom.cdx.json]
```

Debian 패키지마다 Debian 버전과 릴리스를 담은 패키지 URL을 가진 컴포넌트가 나오고, 이게 나중에 정확한 매칭을 가능하게 해 줍니다.

```text
pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64&distro=debian-12
```

SBOM 파일은 릴리스 아티팩트로도 남겨 둡니다. 그 버전의 CRA 기술 문서에 들어가는 것이고, 고객이 요청하면 넘겨줄 것이기 때문입니다.

### 형식과 최소한의 내용

SBOM 형식은 사실상 두 가지로 정리되어 있습니다. Linux Foundation의 SPDX(ISO/IEC 5962로 표준화)와 OWASP의 CycloneDX(ECMA-424로
표준화)인데, 라이선스 준수에서 출발한 SPDX와 보안 분석에서 출발한 CycloneDX가 서로의 기능을 흡수하면서 지금은 둘 다 쓸 만합니다.
Dependency-Track이 CycloneDX를 기본으로 받기 때문에 이 글에서는 CycloneDX를 썼습니다.

형식보다 중요한 건 각 컴포넌트에 무엇이 들어 있느냐인데, 미국 NTIA가 정리한 최소 요소가 흔히 기준으로 쓰입니다. 공급자, 컴포넌트
이름, 버전, 고유 식별자, 의존 관계, SBOM 작성자, 작성 시각입니다. 이 중에서 취약점 매칭의 품질을 정하는 건 고유 식별자로, Debian
패키지라면 `pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64` 같은 purl이 있어야 도구가 "어느 배포판의 어느 빌드인가"를 정확히
알 수 있습니다. 이름과 버전만 있으면 업스트림 버전으로만 비교하게 되어서, Debian이 백포트한 보안 패치를 모르고 거짓 양성을 쏟아
내게 됩니다. CRA용 SBOM에 무엇을 넣을지는 아직 유럽 차원의 세부 규격이 없어서, 독일 BSI의 TR-03183-2 같은 문서를 참고하는 경우가
많습니다.

## Dependency-Track이 그걸로 하는 일

Dependency-Track은 릴리스마다 프로젝트 버전을 하나씩 두고(`robot-os` 3.4.0, 3.4.1, …) 전부를 계속 다시 분석하는데, 이게 핵심입니다.
출고한 날 깨끗했던 릴리스도, 그 안의 패키지 하나에 CVE가 나온 날 아무것도 다시 빌드하지 않고 새 finding을 받게 됩니다. 그러면
대시보드가 CRA가 제조사에게 묻는 질문, 즉 현장에 있는 버전 중 어느 것이 무엇에 영향을 받는지에 답해 줍니다.

그 답이 압도적이지 않고 의미 있으려면 두 가지가 필요합니다.

현장의 버전을 알아야 합니다. 인터넷 없는 사이트의 로봇은 자동으로 아무것도 보고하지 않으니, 어떤 릴리스가 어디서 도는지의 기록은
배포 자체에서 나와야 합니다. 번들을 설치하는 Ansible 실행 하나하나가 사이트, 로봇, 버전을 적을 순간이고, 이 기록이 없으면 3.2.0에
생긴 finding을 연락할 고객 목록으로 바꿀 수가 없습니다.

오래된 버전은 은퇴시켜야 합니다. 더는 어느 로봇도 돌리지 않는 프로젝트 버전은 비활성으로 표시해 두지 않으면, 그 finding들이 중요한
것들을 덮어 버립니다.

## 첫 보고서가 시끄러운 이유

Debian 이미지를 처음 취약점 스캐너에 돌려 보면 finding 수에 대개 놀라게 되는데, 대부분 네 곳에서 옵니다.

업스트림 버전과 Debian 버전: Debian은 stable의 보안 문제를 수정이 들어 있는 업스트림 버전으로 올리는 게 아니라 패치를 백포트해서
고칩니다. 그래서 `openssl 3.0.15-1~deb12u1`에는 업스트림이 나중의 3.0.x에서야 낸 수정이 들어 있을 수 있는데, NVD처럼 업스트림 버전
범위와 CPE 이름으로 매칭하는 데이터베이스는 그래도 걸어 버립니다. 해결책은 Debian 패키지를 Debian 버전을 기준으로 말하는 데이터와
맞추는 것입니다. Debian 자체 보안 트래커가 그 데이터이고, OSV 데이터베이스가 Debian 생태계용으로 이걸 다시 내놓고 있습니다.
Dependency-Track에서는 OSV 소스에서 Debian 생태계를 켜고, `deb` 패키지에 대한 CPE 기반 NVD 매칭은 의심하며 보면 됩니다.

Debian이 stable에서 고치지 않기로 한 문제: 보안 트래커는 일부 문제를 사소함("no-dsa", "unimportant")이나 보류로 표시합니다. 패키지에
대한 진짜 CVE이지만 Debian이 업데이트할 만하지 않다고 판단한 것들이라, 로봇 쪽에서도 하나하나 판단이 필요하고, 대개는 Debian과 같은
판단을 적어 두게 됩니다.

커널: Linux 커널 프로젝트가 2024년에 자체 CVE 발급 기관이 된 뒤로, 보안과 관련 있을 수 있는 거의 모든 수정에 일주일에 수십 개씩
CVE를 내고 있어서 커널 패키지에는 늘 긴 목록이 붙습니다. 현실적인 답은 커널을 업데이트 흐름(Debian 커널 업데이트, 또는 이미지가
따르는 stable 브랜치)으로 추적하고, 서브시스템별로 분류하는 것입니다. 로봇이 한 번도 올리지 않는 파일시스템이나 드라이버의 CVE는
네트워크 스택의 CVE와 같은 무게가 아니니까요.

있으면 안 되는 패키지: 빌드할 때나 개발자가 한 번 필요했던 컴파일러, 헤더, 문서 도구, 디버깅 유틸리티 같은 것들입니다. 하나하나가
finding을 늘리고, 더 중요하게는 공격 표면을 늘립니다. 이런 것의 가장 좋은 분류 방법은 이미지 레시피의 `apt-get purge`이고, SBOM이
이걸 찾기 쉽게 해 줍니다.

## 판단 기록하기

남는 것들에 대해 CRA는 위험에 근거한 판단을 기대하고, Dependency-Track은 finding마다 그걸 위한 분석 상태를 줍니다. *exploitable*,
*in triage*, *not affected*("코드에 도달할 수 없음"이나 "특정 설정이 필요함" 같은 근거와 함께), *false positive*, *resolved*입니다.
이 판단은 컴포넌트에 붙어서 릴리스를 넘어 이어지고, CycloneDX VEX 문서로 내보낼 수 있는데, "이 CVE는 우리 SBOM에 있지만 로봇에 영향을
주지 않고, 이유는 이렇다"고 고객에게 말하는 표준 방식입니다.

릴리스 관문은 자연스럽게 따라옵니다. 태그를 출고하기 전에 높음이나 치명적 심각도의 finding이 분류되지 않은 채 남아 있으면 안 되는데,
Annex I의 "알려진 악용 가능한 취약점 없음"에 파이프라인이 확인할 수 있는 가장 가까운 형태가 이것입니다.

## 유지되는 리듬

도구가 갖춰지고 나면 이 일은 프로젝트라기보다 일과가 됩니다.

- 릴리스마다 SBOM을 올리고 관문을 돌립니다.
- 매주 현장 버전의 새 finding을 분류하고, 그 결과로 다음 보안 번들이 평소 일정까지 기다려도 되는지 정합니다.
- 이미지에 닿는 Debian 포인트 릴리스와 보안 업데이트마다 현장의 릴리스 라인에서 보안 전용 번들을 빌드합니다.

SBOM과 스캐너가 로봇을 안전하게 만들어 주지는 않습니다. 대신 "우리도 해당되나?"라는, 일주일 동안 grep 해야 하는 질문을 1분짜리
질문으로 바꿔 주고, CRA의 기한을 지키려면 그게 꼭 필요합니다.

다음 [6편](/ko/posts/security/robotics/robot-sec-6-machinery/)에서는 기계류 규정을 다뤄 보겠습니다.
