+++
title = "이 블로그 만들기 3: 배경과 작업 흐름"
description = "페이지 뒤에서 움직이는 ASCII: 커서로 움직이는 시뮬레이션 세 개를 담은 4.6 KB짜리 no_std Rust WebAssembly 모듈, 페이지가 그걸 조용히 돌리는 방법, 그리고 사이트 전체를 둘러싼 개발 서버와 배포."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

[1편](/ko/posts/etc/personal/this-blog/part-1-content/)의 콘텐츠와 [2편](/ko/posts/etc/personal/this-blog/part-2-languages/)의 페이지에
이어, 이번 편은 유일하게 움직이는 것인 ASCII 배경과, 사이트를 쓰고 내보내는 방법을 다룹니다.

## 4.6 KB짜리 모듈

배경은 `no_std` Rust로 쓴 WebAssembly 모듈이 계산하는 문자 격자입니다. 표준 라이브러리도, 할당자도, 의존성도,
`wasm-bindgen`도 없습니다. 상태는 정적 배열에 두고, 모듈은 평범한 함수를 내보냅니다.

```rust
#![no_std]
#![no_main]

const GW: usize = 200;          // 열
const GH: usize = 112;          // 행
const OW: usize = GW + 1;       // 행마다 '\n' 하나

static mut OUT: [u8; OW * GH] = [0; OW * GH];

#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

페이지는 배경을 처음 고를 때 모듈을 불러오고, 모듈 메모리 위의 `OUT`을 `Uint8Array`로 감쌉니다. 그리고 프레임마다
포인터가 있는 셀을 넘겨 `step_*` 하나를 부르고, 바이트를 문자열로 바꿔 콘텐츠 뒤의 `<canvas>`에 한 줄씩 그립니다. 모듈은
4.6 KB입니다.

텍스트를 담은 `<pre>`가 아니라 canvas인 이유는 두 가지입니다. 화면만 한 텍스트 덩어리는 페이지의 "가장 큰 콘텐츠"로
잡혀서, 배경이 그려질 때까지 페이지가 느린 것처럼 측정됩니다. canvas는 거기에 잡히지 않습니다. 그리고 canvas는
스크립트가 크기와 위치를 잡기 전까지 숨겨 두기 때문에, 위치를 잡는 일이 레이아웃 이동으로 집계되지 않습니다.

## 시뮬레이션 셋

**ripple**은 버퍼 두 개로 푸는 파동 방정식입니다. 각 셀은 네 이웃의 평균에 2를 곱하고 자기의 이전 값을 뺀 값이 되고,
0.965를 곱해 파동이 잦아들게 합니다. 포인터는 그 아래에 높이를 더하고(클릭하면 더 많이), 가끔 무작위로 물방울이
떨어지고, 높이에 따라 `" .:-=+*oO#@"` 중 한 글자를 고릅니다.

**life**는 가장자리가 반대편으로 이어지는 판 위의 콘웨이 생명 게임입니다. 포인터를 움직이면 살아 있는 셀을 그리고,
클릭하면 글라이더를 떨어뜨립니다. 셀은 나이를 세서 어린 셀은 `o`, 오래된 셀은 `#`으로 보이고, 죽은 셀은 몇 세대 동안
흔적(`:` 다음 `.`)을 남깁니다. 세대는 다섯 프레임마다 한 번 넘어가고, 판이 너무 조용해지면 작은 무작위 조각을 다시
심습니다.

**field**는 벡터장 그림입니다. 전하 네 개가 격자 위를 떠다니며 튕기고, 세 번째 열과 두 번째 행마다 그 전하들이 만든
장의 방향을 `-`, `|`, `/`, `\`로, 약한 곳은 점으로 보여 줍니다. 포인터는 주변 화살표를 휘게 하는 소용돌이를 더하고,
클릭하면 회전 방향이 바뀝니다. 문자 셀은 너비보다 높이가 크기 때문에, 세로 거리에 셀의 종횡비를 곱해 장이 둥글게
보이도록 합니다.

시뮬레이션마다 라이트와 다크 테마용 색이 따로 있고, CSS 변수로 정해서 테마가 바뀌어도 다시 시작하지 않고 색만
바뀝니다.

## 조용히 돌리기

배경이 독자에게 비용이 되면 안 되니까, 페이지가 이걸 억눌러 둡니다.

- 홈에서는 화면 주사율대로, 글 뒤에서는 초당 24프레임으로 돕니다.
- 탭이 가려져 있으면 멈춥니다.
- `prefers-reduced-motion`이면 애니메이션 루프가 아예 없고, 포인터가 움직일 때만 다시 그립니다.
- 링크나 버튼을 클릭할 때는 배경에 물결이 일지 않습니다.
- 글 페이지에서는 푸터에서 배경을 고르기(`bg: ripple life field off`) 전까지 꺼져 있습니다. 고른 값은
  `localStorage`에 저장하고, 테마처럼 `<head>`에서 읽습니다.

## 쓰기: `blog serve`

생성기는 명령이 세 개인 바이너리 하나입니다. `blog build`는 `public/`을 씁니다. `blog new unix/bash/sed ko`는 폴더와
front matter가 채워진 파일을 만듭니다. 그리고 글을 쓰는 동안 쓰는 게 `blog serve`입니다.

- 사이트를 빌드하고, `std::net::TcpListener`와 연결마다 스레드 하나로 만든 작은 HTTP 서버로 `public/`을
  `localhost:1111`에 띄웁니다.
- 감시 스레드가 `content/`, `templates/`, `static/`, `i18n/`, `config.toml` 아래의 가장 최근 수정 시각을 400 ms마다
  확인하고, 바뀌면 다시 빌드하고 버전 번호를 올립니다.
- `serve`용으로 빌드한 페이지에는 `/__livereload`를 확인하다가 버전이 바뀌면 새로고침하는 스크립트가 들어갑니다.

마크다운 파일을 저장하면 1초 안에 브라우저에 보입니다. Rust 코드를 바꿨을 때만 다시 시작해야 합니다.

## 내보내기

내보내기는 `main`에 push하는 것입니다. GitHub Actions 워크플로가 `cargo test --locked`를 돌리고, 사이트를 빌드하고,
`public/`을 Pages 아티팩트로 올려 배포합니다. 풀 리퀘스트에서도 같은 테스트와 빌드를 돌리지만 배포는 하지 않아서,
글이나 템플릿이 깨지면 머지하기 전에 실패한 체크로 드러납니다.

생성기는 crate 열 개(`pulldown-cmark`, `syntect`, `two-face`, `tera`, `serde`, `toml`, `chrono`, `walkdir`, `anyhow`,
`serde_json`) 위에 Rust 약 2,800줄이고, 세 언어의 모든 페이지를 빌드하는 데 2초 정도 걸립니다.
