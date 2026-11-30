+++
title = "이 블로그는 어떻게 만들어져 있나"
description = "작은 정적 사이트 생성기: 폴더가 곧 URL이고, 마크다운은 빌드할 때 HTML이 되고, 세 언어가 템플릿 한 벌을 나눠 쓰고, 검색은 외부 서비스 없이 돌고, 배경은 4.6 KB짜리 WebAssembly 모듈입니다."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

이 블로그는 이 블로그를 위해 직접 만든 작은 정적 사이트 생성기와 마크다운 폴더 하나로 되어 있습니다. 서버에서
도는 건 없습니다. 빌드가 폴더를 평범한 HTML로 바꾸고, GitHub Pages가 그 파일을 내보냅니다. 이 글은 각 부분이
어떻게 맞물리는지 설명합니다.

```mermaid
flowchart LR
  content["content/<br>마크다운 + TOML"] --> md["마크다운 → HTML<br>하이라이팅, 목차"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, 피드, 검색"]
```

## 폴더가 곧 URL

글 하나는 언어마다 마크다운 파일이 하나씩 든 폴더입니다. 마크다운 파일이 없는 폴더는 카테고리이고 깊이 제한이
없으며, 폴더 경로가 그대로 URL이 됩니다.

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      같은 글의 세 언어
        diagram.png              ![...](diagram.png)로 참조
```

이 글은 `/posts/unix/boot/grub-ab/`, `/fr/posts/unix/boot/grub-ab/`, `/ko/posts/unix/boot/grub-ab/`가 됩니다.
폴더 이름의 날짜가 글의 날짜라서 폴더 목록이 곧 타임라인이고, front matter에 시각을 쓰면(`date = 2026-11-05T09:00:00`)
같은 날 글의 순서가 정해집니다. 그림은 글 옆에 두고, 상대 경로는 글의 에셋 폴더로 바꿔 씁니다. 카테고리마다 하위
폴더의 `tree`를 보여 주는 목록 페이지가 생기고, 글 아래에도 그 카테고리의 트리가 붙습니다.

한 언어로만 있는 글도 다른 언어 목록에 원문 언어 배지와 함께 나와서, 어느 목록에도 빈 곳이 없습니다.

## 빌드할 때 렌더링하는 마크다운

`pulldown-cmark`가 마크다운을 이벤트의 흐름으로 바꾸고, 생성기는 그중 몇 가지를 지나가는 길에 고쳐 씁니다.

- **코드**는 `syntect`와 `two-face`의 추가 문법(TOML, TypeScript, Dockerfile...)으로 하이라이팅합니다. 색을
  인라인으로 박지 않고 CSS 클래스로 쓰기 때문에, 스타일시트 하나로 라이트와 다크 테마를 모두 다루고 자바스크립트도
  필요 없습니다.
- **제목**에는 id와 `#` 앵커가 붙고, 목차에 항목이 생깁니다.
- **알림 상자**는 GitHub식(`> [!WARNING]`)으로도, Docusaurus식(`:::warning 제목`)으로도 쓸 수 있습니다. 둘 다 같은
  상자로 나오고, 기본 제목은 글의 언어로 붙습니다.
- **Mermaid** 블록은 `mermaid.js`가 읽도록 텍스트로 두고, `mermaid.js`는 그런 블록이 있는 페이지에서만 불러옵니다.

결과물은 페이지 안의 평범한 HTML이고, 검색 엔진과 피드 리더가 원하는 것도 그것입니다.

## 세 언어, 템플릿 한 벌

페이지는 [Tera](https://keats.github.io/tera/) 템플릿을 언어마다 한 번씩 렌더링한 것입니다. 메뉴, 날짜, "3분
읽기" 같은 화면의 모든 문자열은 `i18n/en.toml`, `fr.toml`, `ko.toml`에서 옵니다.

| 페이지 | en | fr | ko |
|---|---|---|---|
| 홈 | `/` | `/fr/` | `/ko/` |
| 글 목록 | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| 글 | `/posts/<폴더>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |

페이지마다 `hreflang`으로 번역본을 잇고(영어는 `x-default`도), 언어마다 Atom 피드, 사이트맵 항목, 검색 인덱스가
따로 있습니다. 댓글은 GitHub Discussions 위의 giscus이고, 한 글의 세 번역본이 스레드 하나를 같이 써서 프랑스어로 남긴
질문도 한국어 독자에게 보입니다.

## 외부 서비스 없는 검색

빌드는 언어마다 작은 JSON 인덱스를 하나씩 씁니다. 모든 글의 제목, 태그, 요약, 본문입니다. 검색창(`/` 또는
`Ctrl+K`)은 처음 열 때 그걸 받아서 브라우저 안에서 찾습니다. 제목에 맞으면 점수가 가장 높고, 그다음이 태그, 요약,
본문 순이며, 결과에는 맞은 곳 주변의 본문을 보여 줍니다.

## 배경

페이지 뒤에서 움직이는 ASCII는 4.6 KB짜리 WebAssembly 모듈이고, 의존성 없는 `no_std` Rust로 썼습니다. 200 × 112
격자를 들고 있고, 함수 몇 개를 내보냅니다.

```rust
#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

자바스크립트가 프레임마다 포인터 위치를 넘겨 `step_*` 하나를 부르고, 격자의 문자를 `<pre>`에 복사합니다.
`ripple`은 커서가 흔드는 파동 방정식, `life`는 직접 그려 넣을 수 있는 콘웨이의 생명 게임, `field`는 떠다니는 전하들의
벡터장을 커서가 휘젓는 것입니다. 푸터에서 셋 중 하나를 고르거나 배경을 끌 수 있고, 고른 건 기억합니다. 글 뒤에서는
초당 24프레임으로 돌고, 탭이 가려져 있으면 멈춥니다.

## 쓰고 내보내기

`blog serve`는 사이트를 빌드해서 `std::net`으로 만든 서버로 `localhost:1111`에 띄우고, 400 ms마다 소스를 확인합니다.
바뀐 게 있으면 다시 빌드하고, `/__livereload`를 확인하고 있던 열린 페이지들이 스스로 새로고침합니다.
`blog new unix/bash/my-post ko`는 front matter가 채워진 초안을 만듭니다.

내보내기는 `main`에 push하는 것입니다. GitHub Actions 워크플로가 테스트를 돌리고, 사이트를 빌드하고, `public/`을
GitHub Pages에 배포합니다. 생성기 전체는 crate 열 개 위에 Rust 약 2,800줄이고, 세 언어의 모든 페이지를 빌드하는 데
2초 정도 걸립니다.
