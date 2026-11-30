+++
title = "이 블로그 만들기 2: 세 언어, 검색, 피드"
description = "언어마다 한 번씩 렌더링하는 Tera 템플릿 한 벌, 검색 엔진을 위한 hreflang과 구조화 데이터, 언어별 피드와 사이트맵, 번역본끼리 나눠 쓰는 댓글, 브라우저 안에서 도는 검색, 그리고 깜빡이지 않는 테마와 폰트."
tags = ["rust", "web", "tools"]
date = 2026-11-03T20:00:00
+++

[1편](/ko/posts/etc/personal/this-blog/part-1-content/)에서 마크다운 파일이 HTML이 됐습니다. 이번 편은 그 주변의 페이지
이야기입니다. 템플릿 한 벌로 만드는 세 언어, 빌드가 검색 엔진과 피드 리더를 위해 쓰는 것들, 그리고 브라우저에서
도는 부분들입니다.

## 템플릿 한 벌, 언어 셋

페이지는 [Tera](https://keats.github.io/tera/) 템플릿(`base.html`, `post.html`, `posts.html`...)을 언어마다 한 번씩
렌더링한 것입니다. 메뉴부터 "3분 읽기"까지 화면의 모든 문자열은 `i18n/en.toml`, `fr.toml`, `ko.toml`에서 오고, 날짜
형식도 여기 있습니다.

```toml
# i18n/ko.toml
newer_post = "다음 글"
older_post = "이전 글"
reading_time = "{n}분 읽기"
```

기본 언어인 영어는 루트에, 나머지는 언어 코드 아래에 둡니다.

| 페이지 | en | fr | ko |
|---|---|---|---|
| 홈 | `/` | `/fr/` | `/ko/` |
| 글 목록 | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| 폴더 | `/posts/<폴더>/` | `/fr/posts/<폴더>/` | `/ko/posts/<폴더>/` |
| 글 | `/posts/<폴더>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |
| 태그 | `/tags/<tag>/` | `/fr/tags/<tag>/` | `/ko/tags/<tag>/` |

헤더의 언어 전환 메뉴는 다른 언어로 된 같은 페이지가 있으면 그리로, 없으면 그 언어의 홈으로 갑니다.

## 검색 엔진이 보는 것

페이지마다 크롤러가 아무것도 실행하지 않고 이해할 수 있도록 필요한 걸 담습니다.

- `canonical` URL, 그리고 번역본마다 `hreflang` 링크 하나와 영어를 가리키는 `x-default`. 검색 엔진이 독자마다 그
  사람의 언어로 보여 주게 합니다.
- 링크 미리보기용 Open Graph와 Twitter Card 태그. 기본 이미지나 글의 이미지를 씁니다.
- JSON-LD. 날짜, 태그, 단어 수를 담은 `BlogPosting`과, 페이지의 언어로 된 폴더 이름으로 만든 `BreadcrumbList`.

페이지 옆에는 모든 URL이 자신의 번역본을 함께 적은 `sitemap.xml`, `robots.txt`, 그리고 최근 글 20개를 본문까지 담은
언어별 Atom 피드를 씁니다.

## 번역본끼리 나눠 쓰는 댓글

댓글은 GitHub Discussions에 저장하는 [giscus](https://giscus.app)입니다. 페이지마다 정해진 키로 스레드를 찾는데,
그 키가 날짜를 뺀 글의 폴더 경로(`unix/boot/grub-ab`)라서 한 글의 세 번역본이 같은 스레드로 모입니다. 프랑스어 글
아래 남긴 질문에 대한 답이 한국어 독자에게도 보이고, 댓글 위젯 자체는 페이지의 언어를 따릅니다. `config.toml`에
저장소 id를 넣기 전까지 댓글 영역은 숨겨져 있습니다.

## 브라우저 안의 검색

빌드는 언어마다 약 250 KB짜리 JSON 인덱스를 하나씩 씁니다. 목록에 나오는 모든 글의 제목, URL, 날짜, 태그, 폴더,
설명, 평범한 텍스트(1편에서 모은 것)이고, 번역되지 않은 글이면 원문 언어도 담습니다. 검색창을 열기(`/` 또는
`Ctrl+K`) 전까지는 아무것도 받지 않고, 열면 인덱스를 한 번 받아서 로컬에서 찾습니다.

검색어와 인덱스는 둘 다 소문자로 바꾸고 라틴 문자의 악센트를 떼서, `elegant`로 `élégant`을 찾을 수 있습니다.
검색어의 단어마다 점수가 더해집니다.

| 단어가 있는 곳 | 점수 |
|---|---|
| 제목, 맨 앞 | 14 |
| 제목, 그 밖 | 10 |
| 태그 | 6 |
| 설명 | 3 |
| 본문 | 1, 반복될 때마다 조금씩 더 |

결과는 점수순으로 정렬하고, 맞은 단어는 `<mark>`로 감싸고, 미리보기는 설명이 아니라 첫 번째로 맞은 곳 주변의 본문
150자입니다. 방향키로 목록을 옮겨 다니고 `Enter`로 엽니다.

## 깜빡이지 않는 테마

테마 버튼은 고른 값을 `localStorage`에 저장합니다. 문제는 시점입니다. CSS보다 늦게 읽으면 다크 모드 독자에게 잠깐
하얀 페이지가 보입니다. 그래서 `<head>` 안, 어떤 스타일시트보다 앞에 있는 몇 줄이 `<html>`에 테마를 먼저 정합니다.

```js
var t; try { t = localStorage.getItem("theme"); } catch (e) {}
if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
document.documentElement.dataset.theme = t;
```

저장된 값이 없으면 시스템 설정을 따릅니다. 1편의 코드 색도 같은 속성에 걸려 있습니다.

## 글자를 움직이지 않는 폰트

본문은 [Pretendard](https://github.com/orioncactus/pretendard), 코드는
[JetBrains Mono](https://www.jetbrains.com/lp/mono/)이고, 둘 다 사이트에서 직접 내보냅니다. Pretendard의 공식
파일은 굵기마다 약 267 KB라서, 스타일시트가 쓰는 굵기 네 개를 받으면 휴대폰이 글자를 보여 주기 전에 1 MB가 됩니다.
그래서 파일 하나를 씁니다. Pretendard 가변 폰트를 `tools/subset-font.py`(fontTools)로 글, 템플릿, 화면 문자열에 나오는
글자와 굵기 400–800만 남게 자른 것입니다. 모든 굵기를 담고도 약 160 KB이고, 모든 페이지가 같은 파일이라 첫 페이지
뒤로는 캐시에 있습니다. 페이지마다 자르면 더 작겠지만, 그러면 새 페이지마다 새로 받아야 합니다. 배포 워크플로가 빌드
전에 이 스크립트를 돌려서 새 글의 한글은 항상 파일에 들어갑니다. 글을 쓰는 동안 아직 파일에 없는 글자는 공식 굵기별
파일이 대신 그리는데, 한글로만 제한한 `unicode-range` 덕분에 그 밖의 경우에는 받지 않습니다. 사이트 폰트와 JetBrains
Mono는 `<head>`에서 미리 불러오고, CSS 전부(폰트 정의, 스타일, 코드 색)는 빌드 때 파일 하나로 합쳐서 페이지가 기다리는
스타일시트가 하나뿐입니다. 폴더 트리의
선 문자는 JetBrains Mono에서 오기 때문에 가지가 이름과 줄을 맞춥니다.

다음: [3편, 배경과 작업 흐름](/ko/posts/etc/personal/this-blog/part-3-background/).
