+++
title = "OS 이미지 빌드 3: GitLab CI로 빌드하고 RAUC 번들로 릴리스하기"
description = "Packer 빌드를 GitLab CI 파이프라인으로 옮기는 과정, VirtualBox가 있는 셸 러너, 태그에서 정해지는 버전, 보호된 File 변수로 하는 RAUC 번들 서명, Generic Package Registry와 릴리스, 그리고 서명 키를 만들고 장비에서 번들을 설치해 슬롯이 바뀌는 것까지 정리했습니다."
tags = ["linux", "gitlab", "ci", "packer", "rauc", "ota"]
date = 2026-11-06T15:00:00
+++

[2편](/ko/posts/architecture/os/image-build/image-2-packer/)에서는 `packer build` 한 번으로 OVA와 `rootfs.ext4`가 나오게 만들었고,
이번 글에서는 그걸 GitLab CI에 올려 보려고 합니다. 목표는 이렇습니다.

- 머지 요청마다 템플릿이 올바른지 검사합니다.
- 기본 브랜치에 들어간 커밋은 실제로 빌드하고 번들까지 만들어 봅니다.
- 태그를 달면 그 버전으로 OVA와 서명된 RAUC 번들을 만들어서 릴리스로 올립니다.

| 잡 | 언제 | 어디서 |
|---|---|---|
| `validate` | MR, 기본 브랜치 | Docker |
| `build` | 기본 브랜치, 태그 | 셸 러너 + VirtualBox |
| `bundle` | 기본 브랜치, 태그 | Docker |
| `release` | 태그만 | Docker |

## 러너: 왜 셸 executor인가

`validate`, `bundle`, `release`는 평범한 컨테이너 잡인데, `build`만 다릅니다. VirtualBox는 호스트 커널 모듈(`vboxdrv`)로 동작해서
Docker 컨테이너 안에서는 돌리기가 어렵기 때문에, VirtualBox와 Packer를 설치한 머신에 셸 executor로 러너를 하나 두고 `virtualbox`
태그를 붙였습니다.

러너 머신에서 미리 해 둘 것들은 이렇습니다.

- VirtualBox, Packer, zstd를 설치하고, `gitlab-runner` 사용자를 `vboxusers` 그룹에 넣습니다.
- ISO 캐시로 쓸 `/var/cache/packer` 디렉터리를 만들고 `gitlab-runner`에게 소유권을 줍니다.
- apt-cacher-ng를 설치합니다. 기본 포트 3142에서 돌아가고, 1편의 preseed와 2편의 `apt_proxy` 변수가 이걸 씁니다.

:::note 셸 러너와 작업 디렉터리
셸 executor는 잡마다 깨끗한 컨테이너를 주지 않기 때문에, 이전 잡의 `output/`이 남아 있으면 Packer가 "output directory already
exists"로 멈춥니다. GitLab은 기본적으로 잡을 시작할 때 `git clean`으로 추적하지 않는 파일을 지우는데, `.gitignore`에 `output/`이
있어도 지워지도록 `GIT_CLEAN_FLAGS`의 기본값(`-ffdx`)은 바꾸지 않는 게 좋습니다.
:::

## 버전과 실행 조건

```yaml
stages: [validate, build, bundle, release]

variables:
  COMPATIBLE: pfclakr-debian-amd64
  IMAGE_VERSION: 0.0.0-$CI_COMMIT_SHORT_SHA
  OUT: output/debian-ab-$IMAGE_VERSION

workflow:
  rules:
    - if: $CI_COMMIT_TAG
      variables:
        IMAGE_VERSION: $CI_COMMIT_TAG
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
```

- `workflow:rules`는 파이프라인을 만들지 말지를 정합니다. 태그, 머지 요청, 기본 브랜치에만 파이프라인이 생기고, 기능 브랜치에
  푸시만 한 건 MR이 열리기 전까지 돌지 않습니다.
- 버전은 태그에서 가져옵니다. `1.2.0` 태그를 달면 `IMAGE_VERSION`이 `1.2.0`이 되고, 그 외에는 `0.0.0-<커밋>`이 됩니다. 이 값이
  Packer의 VM 이름, OVA의 `--version`, `/etc/os-image-release`, RAUC 매니페스트의 `version`까지 전부 같은 값으로 들어갑니다.
- `COMPATIBLE`도 여기 한 곳에만 둡니다. 이미지 안의 `system.conf`와 번들 매니페스트가 같은 값을 써야 RAUC가 설치를 허락하는데,
  두 곳에 따로 적어 두면 언젠가는 어긋나게 되니까요.

## validate

```yaml
validate:
  stage: validate
  image:
    name: hashicorp/packer:1.16.2
    entrypoint: [""]
  script:
    - packer init .
    - packer fmt -check -diff .
    - packer validate -var root_password=unused .
```

- 공식 이미지는 엔트리포인트가 `packer`라서, GitLab이 스크립트를 실행할 수 있도록 비워 줍니다.
- `fmt -check`는 포맷이 다르면 실패하고, `-diff`로 무엇이 다른지 보여 줍니다.
- `validate`는 필수 변수가 비어 있으면 실패합니다. 비밀번호는 검사에 아무 의미가 없으니 아무 값이나 주는데, 이 단계에 진짜
  비밀값을 줄 필요가 없게 하는 게 요점입니다.

## build

```yaml
build:
  stage: build
  tags: [virtualbox]
  resource_group: virtualbox
  rules:
    - if: $CI_COMMIT_TAG || $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
  variables:
    PACKER_CACHE_DIR: /var/cache/packer
    PKR_VAR_image_version: $IMAGE_VERSION
    PKR_VAR_compatible: $COMPATIBLE
    PKR_VAR_apt_proxy: http://10.0.2.2:3142
  script:
    - packer init .
    - packer build -color=false -timestamp-ui .
    - zstd -T0 --rm "$OUT/rootfs.ext4"
  after_script:
    - VBoxManage unregistervm "debian-ab-$IMAGE_VERSION" --delete 2>/dev/null || true
  artifacts:
    paths:
      - $OUT/
    expire_in: 1 week
```

- `resource_group`: 같은 이름의 리소스 그룹을 가진 잡은 동시에 하나만 돌아갑니다. 그래서 러너의 `concurrent`를 늘려도 VM 빌드끼리
  CPU와 메모리를 다투지 않습니다.
- `PKR_VAR_*`: Packer가 자동으로 읽는 변수입니다. `PKR_VAR_root_password`는 여기 적지 않고 프로젝트의 CI/CD 변수에 마스킹(Masked)해서
  넣어 두고, 2편에서 `sensitive = true`로 선언했으니 Packer 로그에도 나오지 않습니다.
- `PACKER_CACHE_DIR`: 기본값은 작업 디렉터리 안의 `packer_cache`라서 `git clean`에 지워집니다. 러너의 고정 디렉터리로 옮겨 두면
  ISO를 한 번만 받으면 됩니다.
- `-color=false`는 잡 로그에 ANSI 코드가 섞이지 않게 하고, `-timestamp-ui`는 줄마다 시각을 붙여서 어느 단계가 오래 걸리는지 보이게
  해 줍니다.
- zstd 압축: `rootfs.ext4`는 1GB가 넘습니다. GitLab 아티팩트에는 인스턴스 설정으로 정해진 최대 크기 제한이 있고, 아티팩트는 다음
  잡에 전달될 때 업로드와 다운로드를 거치기 때문에 작을수록 빠릅니다. ext4 이미지는 빈 공간이 많아서 잘 줄어듭니다.
- `after_script`: 잡이 취소되거나 러너가 중간에 끊기면 Packer가 VM을 지우지 못하고 VirtualBox에 남게 됩니다. 다음 빌드가 같은
  이름의 VM을 만들다 실패하지 않도록, 성공이든 실패든 관계없이 도는 `after_script`에서 지워 줍니다.

## 서명 키

RAUC 번들은 X.509 인증서로 서명하는데, CA 하나와 그 CA가 발급한 서명용 인증서를 만듭니다.

```bash
# CA: 장비의 /etc/rauc/ca.cert.pem에 들어간다. 키는 오프라인 보관.
openssl req -x509 -newkey rsa:4096 -nodes -days 3650 \
  -keyout ca.key.pem -out ca.cert.pem -subj "/O=pfclakr/CN=pfclakr os-image CA"

# 서명용: CI가 번들을 서명할 때 쓴다.
openssl req -newkey rsa:4096 -nodes \
  -keyout signing.key.pem -out signing.csr -subj "/O=pfclakr/CN=pfclakr os-image signing"
openssl x509 -req -in signing.csr -CA ca.cert.pem -CAkey ca.key.pem -CAcreateserial \
  -days 1825 -out signing.cert.pem
```

- 공개 인증서인 `ca.cert.pem`은 저장소의 `files/`에 넣고 이미지에 구워 넣습니다.
- `signing.cert.pem`과 `signing.key.pem`은 프로젝트의 CI/CD 변수로 넣는데, 타입은 File로 하고 Protected를 켭니다. File 타입이면 잡
  안에서 변수 값이 내용이 아니라 내용을 담은 임시 파일의 경로가 되어서 `--key=`에 그대로 줄 수 있습니다. Protected는 보호된
  브랜치와 태그의 파이프라인에만 변수를 넘겨주는데, MR 브랜치에서 `.gitlab-ci.yml`을 고쳐서 키를 출력하는 걸 막는 장치입니다.
  태그도 보호(Protected tags)해 두어야 합니다.
- CA 키는 CI에 넣지 않습니다. 서명 키가 새면 CA로 그 인증서를 폐기하고 새 서명 인증서를 발급하면 되지만, CA 키가 새면 모든 장비의
  키링을 바꿔야 하기 때문입니다. RAUC 키링 파일에는 인증서를 여러 개 넣을 수 있어서, CA를 교체할 때는 새 CA를 먼저 업데이트로
  배포해 두는 방식으로 넘어가면 됩니다.

## bundle

```yaml
bundle:
  stage: bundle
  image: debian:trixie
  needs: [build]
  rules:
    - if: $CI_COMMIT_TAG || $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
  before_script:
    - apt-get update -q
    - apt-get install -y -q --no-install-recommends rauc squashfs-tools zstd
  script:
    - mkdir bundle
    - zstd -d "$OUT/rootfs.ext4.zst" -o bundle/rootfs.ext4
    - sed -e "s/@COMPATIBLE@/$COMPATIBLE/" -e "s/@VERSION@/$IMAGE_VERSION/"
        rauc/manifest.raucm.in > bundle/manifest.raucm
    - rauc bundle --cert="$RAUC_CERT" --key="$RAUC_KEY" bundle "$OUT/debian-ab-$IMAGE_VERSION.raucb"
    - rauc info --keyring=files/ca.cert.pem "$OUT/debian-ab-$IMAGE_VERSION.raucb"
  artifacts:
    paths:
      - $OUT/*.raucb
    expire_in: 1 week
```

매니페스트 템플릿은 이렇습니다.

```ini
[update]
compatible=@COMPATIBLE@
version=@VERSION@

[bundle]
format=verity

[image.rootfs]
filename=rootfs.ext4
```

- `needs: [build]`는 build 잡의 아티팩트를 받아 옵니다.
- `rauc bundle`은 디렉터리를 squashfs로 묶어서 서명하기 때문에 `squashfs-tools`(`mksquashfs`)가 필요합니다.
- `format=verity`는 번들에 dm-verity 해시 트리를 넣습니다. 장비가 번들을 통째로 내려받지 않고 HTTP로 필요한 부분만 읽으면서
  (스트리밍) 설치해도 블록마다 검증되고, 2편의 `system.conf`에 `bundle-formats=-plain`을 둔 것과 짝을 이룹니다.
- 마지막 `rauc info`는 저장소의 CA로 방금 만든 번들의 서명을 다시 확인합니다. CI 변수에 다른 CA로 발급한 인증서를 넣는 실수를 해도
  장비가 아니라 여기서 실패하게 됩니다.

## release

```yaml
release:
  stage: release
  image: alpine:3.22
  needs: [build, bundle]
  rules:
    - if: $CI_COMMIT_TAG
  variables:
    PKG: $CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/debian-ab/$CI_COMMIT_TAG
  script:
    - apk add --no-cache curl jq
    - cd "$OUT"
    - sha256sum ./*.ova ./*.raucb > SHA256SUMS
    - |
      for f in *.ova *.raucb SHA256SUMS; do
        curl --fail-with-body -H "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file "$f" "$PKG/$f"
      done
    - |
      jq -n --arg tag "$CI_COMMIT_TAG" --arg pkg "$PKG" '{
        tag_name: $tag, name: $tag,
        assets: { links: [
          { name: "OVA",         url: "\($pkg)/debian-ab-\($tag).ova",   link_type: "image" },
          { name: "RAUC bundle", url: "\($pkg)/debian-ab-\($tag).raucb", link_type: "package" },
          { name: "SHA256SUMS",  url: "\($pkg)/SHA256SUMS",              link_type: "other" }
        ] } }' |
      curl --fail-with-body -H "JOB-TOKEN: $CI_JOB_TOKEN" -H "Content-Type: application/json" \
        --data @- "$CI_API_V4_URL/projects/$CI_PROJECT_ID/releases"
```

- 아티팩트는 보관용이 아닙니다. `expire_in`이 지나면 사라지고 크기 제한도 작기 때문에, 릴리스 파일은 Generic Package Registry에
  올립니다. `패키지이름/버전/파일이름` 경로로 PUT하면 되고, 잡 토큰(`CI_JOB_TOKEN`)으로 인증합니다.
- 그다음 Releases API로 태그에 릴리스를 만들고 레지스트리의 파일을 링크로 붙이면, 프로젝트의 Releases 페이지에 OVA, 번들, 체크섬이
  함께 보입니다.
- `--fail-with-body`: HTTP 오류가 나면 curl이 실패 코드로 끝나고 서버의 오류 메시지를 출력합니다. 그냥 `curl`은 404나 413에도 0으로
  끝나서 잡이 성공한 것처럼 보이기 때문입니다.

## 장비에서

OVA를 VirtualBox로 가져와서 켜면 슬롯 A로 부팅하고, 새 릴리스의 번들을 받아 설치하면 RAUC가 슬롯 B에 쓰고 grubenv를 바꿉니다.

```bash
rauc install debian-ab-1.1.0.raucb
reboot
# 다시 접속해서
rauc status
cat /etc/os-image-release
```

확인은 2편에서 만든 디스크를 QEMU로 부팅해서 했습니다. 1.1.0 번들은 같은 빌드의 `rootfs.ext4`에서 `/etc/os-image-release`만
1.1.0으로 바꾼 뒤, 위의 `bundle` 잡과 같은 명령과 테스트용 CA로 만들었고, 1.0GB ext4 이미지가 446MB 번들이 되었습니다.

```text
# rauc install /data/debian-ab-1.1.0.raucb
installing
 10% Checking bundle
 20% Verifying signature done.
 30% Checking manifest contents done.
 40% Determining target install group done.
 46% Checking slot rootfs.1 (B) done.
 99% Copying image to rootfs.1 done.
100% Installing done.
Installing `/data/debian-ab-1.1.0.raucb` succeeded

# grub-editenv /boot/efi/EFI/BOOT/grubenv list
ORDER=B A
A_OK=1
A_TRY=0
B_OK=1
B_TRY=0
```

RAUC가 슬롯 B에 이미지를 쓰고 `system.conf`의 `resize=true`대로 파일시스템을 늘린 다음, grubenv에서 B를 앞에 두고 `B_OK=1`로
표시했습니다. 설치는 41초가 걸렸고, 재부팅하면 선택기가 B를 고릅니다.

```text
ab: ORDER=B A A=1/0 B=1/1 -> slot B

# cat /etc/os-image-release
IMAGE_VERSION=1.1.0
# df -h /
/dev/sda3       2.8G  726M  2.0G  27% /
# rauc status
Booted from: rootfs.1 (B)
Activated: rootfs.1 (B)
⏺ [rootfs.1] (/dev/disk/by-partlabel/rootfs_B, ext4, booted)
      boot status: good
○ [rootfs.0] (/dev/disk/by-partlabel/rootfs_A, ext4, inactive)
      boot status: good
```

- 1.0GB였던 이미지가 2.8GB 파티션을 다 쓰고 있는데, `resize=true` 덕분입니다.
- 선택기가 부팅 전에 `B_TRY=1`을 저장했고, `rauc-mark-good.service`가 이걸 0으로 돌려놓았습니다.

롤백도 확인해 봤습니다. 슬롯 B에서 `rauc-mark-good.service`를 꺼서 헬스 체크가 실패한 상황을 만들고 두 번 재부팅했습니다.

```text
ab: ORDER=B A A=1/0 B=1/1 -> slot B     # 재부팅 1: B로 부팅, mark-good 없음 → B_TRY=1이 남음
ab: ORDER=B A A=1/1 B=1/1 -> slot A     # 재부팅 2: B는 이미 시도함 → A

# cat /etc/os-image-release
IMAGE_VERSION=1.0.0
# rauc status
Booted from: rootfs.0 (A)
Activated: rootfs.0 (A)
○ [rootfs.1] (/dev/disk/by-partlabel/rootfs_B, ext4, inactive)
      boot status: bad
⏺ [rootfs.0] (/dev/disk/by-partlabel/rootfs_A, ext4, booted)
      boot status: good
```

mark-good이 실행되지 않은 슬롯은 `B_TRY=1`인 채로 남아서, 다음 부팅에서 선택기가 건너뜁니다. 그래서 1.0.0이 들어 있는 슬롯 A로
돌아왔고, RAUC는 B를 bad로 보고합니다. 이 모든 게 사람이 아무것도 하지 않아도 일어납니다.

## 파이프라인을 오래 돌리다 보면

처음 몇 번은 잘 돌던 파이프라인도 시간이 지나면 다른 이유로 실패하기 시작하는데, 대부분 이미지 빌드라는 작업의 성격 때문입니다.
한 번에 수십 분이 걸리고, 큰 파일을 만들고, 셸 executor라서 러너 장비의 상태가 그대로 남기 때문입니다.

- 작업 시간 제한: GitLab의 기본 작업 시간 제한은 1시간이라서, 설치와 내보내기를 합친 빌드가 그 근처라면 가끔 시간 초과로 끝나게
  됩니다. 작업에 `timeout: 2h`처럼 따로 지정하고, 러너 쪽 최대값도 그보다 크게 맞춰 둡니다.
- 일시적인 실패 다시 시도: 러너 문제처럼 코드와 상관없는 실패는 `retry: { max: 1, when: [runner_system_failure, stuck_or_timeout_failure] }`
  로 한 번만 자동으로 다시 돌리면 충분합니다. 모든 실패를 다시 시도하면 진짜 오류까지 가려지니 조건을 좁히는 게 좋습니다.
- 남은 VM과 디스크: 빌드가 도중에 실패하면 VirtualBox에 VM이나 디스크 파일이 남을 수 있고, 셸 executor에서는 이게 다음 빌드의
  이름 충돌로 이어집니다. `after_script`에서 `VBoxManage list vms`로 이번 빌드의 VM이 남았는지 확인하고 지워 주면 안전합니다.
- 러너 디스크 용량: OVA와 rootfs 이미지는 빌드마다 수 GB씩 생기니, 아티팩트의 `expire_in`과 별개로 러너의 작업 디렉터리와
  `packer_cache`를 주기적으로 정리하는 작업을 두는 게 좋습니다.

## 정리

세 편에 걸쳐 만든 흐름을 정리하면 이렇습니다.

1. preseed가 netinst를 사람 없이 A/B 파티션 구조로 설치합니다.
2. Packer가 그 설치를 VM에서 돌리고, A/B 부팅과 RAUC를 넣고, 빌드 VM에만 맞는 값을 지운 다음 OVA와 rootfs 이미지를 함께 꺼냅니다.
3. GitLab CI가 태그 하나로 그 빌드를 돌리고, rootfs를 서명된 RAUC 번들로 만들어서 OVA와 함께 릴리스합니다.

공장에서는 OVA를 굽고, 현장의 장비는 같은 빌드에서 나온 번들을 받습니다. 두 산출물이 한 빌드에서 나오기 때문에 "공장 이미지
1.1"과 "업데이트 1.1"의 내용이 다를 일이 없습니다.
