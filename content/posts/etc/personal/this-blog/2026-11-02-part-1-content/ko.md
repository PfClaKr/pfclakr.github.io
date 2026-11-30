+++
title = "이 블로그 만들기 1: 폴더에서 HTML까지"
description = "마크다운 폴더가 페이지가 되는 과정: 폴더가 곧 글이고, 오타를 거부하는 TOML front matter, 폴더 이름에서 오는 날짜, 그리고 빌드할 때 코드를 하이라이팅하고 제목에 앵커를 달고 그림 경로를 고치고 Mermaid는 쓰는 곳에서만 그리는 마크다운 처리."
tags = ["rust", "tools"]
date = 2026-11-02T20:00:00
+++

이 블로그는 이 블로그를 위해 만든 작은 정적 사이트 생성기와 마크다운 폴더 하나로 되어 있습니다. 서버에서 도는 건
없습니다. 빌드가 폴더를 평범한 HTML로 바꾸고, GitHub Pages가 그 파일을 내보냅니다. 이 시리즈는 그 동작을 세 편에
나눠 설명합니다.

1. 폴더에서 HTML까지 (이번 편)
2. [세 언어, 검색, 피드](/ko/posts/etc/personal/this-blog/part-2-languages/)
3. [배경과 작업 흐름](/ko/posts/etc/personal/this-blog/part-3-background/)

```mermaid
flowchart LR
  content["content/<br>마크다운 + TOML"] --> md["마크다운 → HTML<br>하이라이팅, 목차"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, 피드, 검색"]
```

## 글 하나는 폴더 하나

생성기는 `content/posts/`를 훑습니다. `en.md`, `fr.md`, `ko.md` 중 하나가 든 디렉터리는 글이고, 나머지 디렉터리는
폴더입니다. 폴더는 깊이 제한이 없고, 폴더 경로가 그대로 URL이 됩니다.

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      글 하나, 언어 셋
        diagram.png              어느 파일에서든 ![...](diagram.png)
```

한 폴더의 세 파일은 서로의 번역본이라서, 따로 맞춰 둘 표가 없습니다. 같은 폴더에 있다는 것 자체가 연결입니다. 이
글은 `/posts/unix/boot/grub-ab/`가 되고, 그 위의 폴더마다 목록 페이지가 생깁니다. `_dir.toml`은 선택이고, 폴더에
언어별 이름과 같은 단계 폴더 사이의 순서(`weight`)를 줍니다. 폴더 이름에는 공백이 들어갈 수 없고, 들어가면 빌드가
그 파일 이름과 함께 멈춥니다.

## 오타를 거부하는 front matter

모든 파일은 `+++` 줄 사이의 TOML로 시작합니다.

```toml
title = "GRUB A/B 부팅"
description = "검색 결과와 링크 미리보기에 쓰이는 요약"
date = 2026-11-05T09:00:00
tags = ["linux", "boot"]
```

이걸 읽어 들이는 구조체에는 `#[serde(deny_unknown_fields)]`가 붙어 있어서, `tittle = ...`이나 `tag = [...]`는 조용히
무시되는 필드가 아니라 파일 이름을 알려 주는 빌드 에러가 됩니다. 나머지 필드는 선택입니다. `updated`, `draft`
(`--drafts` 없이는 빌드에서 빠짐), 링크 미리보기용 `image`, 한 언어의 URL만 바꾸는 `slug`, 그리고 기본으로 켜져 있는
`toc`와 `comments`입니다. `title`이 비어 있어도 에러입니다.

날짜는 생략할 수 있습니다. 폴더 이름 `2026-11-05-grub-ab`에 이미 들어 있고, slug는 폴더 이름에서 날짜를 뺀
것입니다. 시각(`T09:00:00`)은 같은 날 올린 글의 순서만 정합니다. 그래서 폴더를 이름순으로 정렬하면 디스크에서도
사이트에서도 그대로 타임라인이 됩니다.

## 번역이 없을 때

`config.toml`은 언어를 순서대로 적습니다(`en`, `fr`, `ko`). 이 순서는 언어 전환 메뉴의 순서이자 대체 순서입니다.
한국어로만 쓴 글도 영어와 프랑스어 목록에 원문 언어 배지와 함께 나와서, 어느 목록에도 빈 곳이 없습니다. 검색
인덱스도 같은 방식으로 담습니다.

글이 폴더 안으로 옮겨져도 예전 주소(`/posts/<slug>/`)는 계속 동작합니다. 빌드가 그 자리에 새 주소를 가리키는
`canonical` 링크, `noindex`, 그리고 즉시 이동하는 작은 페이지를 써 둡니다.

## 마크다운 처리

마크다운은 [`pulldown-cmark`](https://github.com/pulldown-cmark/pulldown-cmark)를 거치고, 표, 각주, 체크리스트,
취소선, 제목 속성, GitHub 알림을 켜 둡니다. 파서는 이벤트의 흐름(제목 시작, 텍스트, 제목 끝...)을 내놓고, 생성기는
HTML로 가는 길에 그중 몇 가지를 고쳐 씁니다.

**코드 블록**은 통째로 모아서 [`syntect`](https://github.com/trishume/syntect)에 넘기고, `two-face`의 추가
문법(TOML, TypeScript, Dockerfile...)도 씁니다. 결과는 색이 아니라 CSS 클래스입니다.

```html
<pre class="code hl-code"><code><span class="hl-source hl-rust">...</span></code></pre>
```

빌드는 짝이 되는 스타일시트를 테마 두 개로 만듭니다. 기본은 One Half Light, `[data-theme="dark"]` 아래는 One Half
Dark입니다. 그래서 테마를 바꾸면 HTML은 그대로 두고 코드 색만 바뀌고, 자바스크립트 하이라이터는 불러오지 않습니다.

**제목**에는 그 텍스트로 만든 id가 붙습니다. slug는 어떤 문자든 글자는 남기기 때문에, 한국어 제목은 한국어 앵커가
되고(`러스트 소유권 이해하기` → `#러스트-소유권-이해하기`) 프랑스어 제목은 악센트를 지킵니다. 같은 제목이 반복되면
`-1`, `-2`가 붙습니다. 제목마다 `#` 링크가 달리고, `h2`와 `h3`로 목차를 만듭니다.

**그림**의 상대 경로는 글의 에셋 폴더로 고쳐 쓰고 `loading="lazy"`를 붙입니다. 그래서 그림은 그걸 쓰는 글 옆에 두면
되고, 스크롤해서 닿을 때 받아집니다. 생성기는 파일 헤더(PNG, WebP, JPEG, GIF)에서 크기를 읽어 `width`와 `height`도
적어서, 브라우저가 미리 자리를 잡아 두고 그림이 도착해도 글자가 밀리지 않습니다. 스크린샷은 무손실 WebP라서 같은
PNG의 3분의 1 정도 크기입니다.

**알림 상자**는 GitHub식으로도 Docusaurus식으로도 쓸 수 있습니다.

```markdown
> [!WARNING]
> GitHub 문법.

:::warning 재부팅 전에
Docusaurus 문법, 제목은 선택.
:::
```

`:::` 블록은 파싱하기 전에 줄 단위로 펼칩니다. 줄 맨 앞에 있을 때만, 코드 펜스 안은 건드리지 않고, 중첩도 됩니다. 두
형식 모두 같은 상자가 되고, 제목이 없으면 글의 언어에 따라 "주의", "Attention", "Warning"이 붙습니다.

**Mermaid** 블록은 `<pre class="mermaid">` 안에 텍스트로 두고, 페이지는 그런 블록이 있을 때만, 그것도 다이어그램이
화면 근처에 왔을 때 `mermaid.js`를 불러옵니다. 휴대폰에서는 왼쪽에서 오른쪽으로 가는 흐름도가 본문보다 넓은 경우가 많아서, 위에서 아래 방향으로도 그려
보고 더 좁은 쪽을 씁니다. 테마가 바뀌면 다시 그립니다.

## 처리하면서 함께 나오는 것들

이벤트가 지나가는 동안 생성기는 평범한 텍스트도 모읍니다.

- **첫 문단**을 160자로 자른 것. front matter에 description이 없으면 이게 설명이 됩니다.
- 코드를 뺀 **전체 텍스트**. 검색 인덱스에 들어갑니다.
- **단어 수**. 분당 220단어로 읽기 시간을 계산합니다.

그래서 파일마다 한 번 훑으면 HTML, 목차, 요약, 검색용 텍스트가 한꺼번에 나옵니다. 다음 편은 그걸 세 언어의 페이지로
만드는 이야기입니다. [2편, 세 언어, 검색, 피드](/ko/posts/etc/personal/this-blog/part-2-languages/).
