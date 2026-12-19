+++
title = "vimzip 개발 일지 4: VSCode의 편집 기능"
description = "VSCode Dark+ 색, 프로젝트를 건드리지 않는 CMake include 경로, 이름 바꾸기, 포맷, 빠른 수정, 문제 패널, 여러 곳 동시 편집, sticky scroll, 괄호 색, 마크다운 미리보기, 그리고 빠른 시작에 대한 이야기입니다."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

이번 편은 편집기 자체에 대한 이야기로, VSCode에서 vim으로 넘어온 분들이 가장 아쉬워하는 것들과 [vimzip](/ko/posts/etc/personal/vimzip/vimzip/)이
그걸 어떻게 채우고 있는지를 정리해 보려고 합니다.

![main.c: Dark+ 색, 깊이별 괄호 색, 들여쓰기 안내선, 맨 위에 고정된 함수 첫 줄, 줄 blame](code.webp)

## VSCode처럼 보이는 코드

vimzip에는 `colors/vimzip.vim`이라는 자체 색 구성표가 들어 있습니다. VSCode의 Dark+를 본떠서 키워드와 문자열뿐만 아니라
함수, 변수, 타입, 상수에도 각각 다른 색을 주고 있습니다. vimrc에 `colorscheme habamax`(다른 것도 됩니다)를 넣으면 vim
고유의 모습으로 돌아가고, 상태바 테마는 이것과 따로 움직입니다.

## 프로젝트를 건드리지 않는 CMake

C와 C++에서 clangd는 include 경로와 define을 알아야 하고, 보통은 프로젝트의 `compile_commands.json`에서 그 정보를 얻습니다.
그런데 실제로는 이 파일이 없는 프로젝트가 많아서, vimzip은 C/C++ 파일을 처음 열 때와 `CMakeLists.txt`를 저장한 뒤에
CMake 프로젝트를 백그라운드에서 직접 configure하도록 했습니다. 빌드 결과는 vimzip 캐시에 들어가기 때문에 프로젝트 폴더는
그대로 유지됩니다. 패키지가 없어서 CMake가 실패하거나 프로젝트가 CMake를 아예 쓰지 않는 경우에는, VSCode의 기본 include
경로처럼 헤더가 들어 있는 프로젝트 폴더들로 대신합니다. 프로젝트 자체의 `compile_commands.json`이 있으면 항상 그게 먼저이고,
`CMakeLists.txt`를 편집할 때는 `cmake-language-server`가 도와줍니다.

### compile_commands.json에는 무엇이 있나

`compile_commands.json`은 "이 파일은 어느 폴더에서 어떤 명령으로 컴파일되는가"를 파일마다 적어 둔 목록이고, clangd는 여기서 include
경로, define, 언어 표준을 그대로 가져갑니다.

```json
[
  {
    "directory": "/src/app/build",
    "file": "/src/app/src/main.c",
    "arguments": ["cc", "-I../include", "-DDEBUG=1", "-std=c11", "-c", "../src/main.c"]
  }
]
```

빌드 도구마다 만드는 방법이 다른데, CMake는 `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`으로 configure하면 빌드 폴더에 만들어 주고, Meson은
따로 설정하지 않아도 빌드 폴더에 둡니다. 그냥 Makefile인 프로젝트라면 `bear -- make`처럼 빌드를 한 번 감싸서 실제로 실행된 컴파일러
명령을 모으는 방법이 흔히 쓰입니다. clangd는 소스 파일의 상위 폴더들과 그 아래 `build/`에서 이 파일을 찾기 때문에, 빌드 폴더에
생긴 파일을 프로젝트 루트로 링크해 두는 경우가 많습니다.

## VSCode처럼 편집하기

| VSCode | vimzip |
|---|---|
| F2 이름 바꾸기 | `Space cr`, 언어 서버로, 없으면 이 파일 안의 단어로 |
| 문서 포맷, 저장 시 포맷 | `Space cf`, 프로젝트에 포매터 설정(`.clang-format`, `.prettierrc`, `rustfmt.toml`, `[tool.ruff.format]`...)이 있으면 저장할 때도 |
| `Ctrl+.` 빠른 수정 | `Ctrl+.` / `Space ca` |
| 문제 패널 | `Space cp`, 또는 상태바의 `E` / `W` 클릭 |
| `Ctrl+Shift+b` 빌드 | `Ctrl+Shift+b` / `Space cb`: CMake, make, cargo, go, zig, npm, 에러는 문제 목록으로 |
| 여러 파일에서 바꾸기 | `Ctrl+Shift+h` / `Space fc`: 바뀔 곳을 먼저 모두 보여 주고, `Enter`로 바꾸고 `dd`로 하나 건너뜀 |
| `Ctrl+d`, 멀티 커서 | `Ctrl+n`(vim의 `Ctrl+d`는 반 페이지 아래로 그대로), 그다음 `c`로 모두 다시 입력 |
| 병합 충돌 버튼 | `Space mc` / `mi` / `mb`로 현재·들어오는 쪽·둘 다 선택, `]x` / `[x`로 충돌 사이 이동 |
| 브랜치 선택, push, pull | `Space go`(또는 브랜치 클릭), `Space gP`, `Space gF` |

여기에 더해 입력보다는 읽기를 돕는 기능들도 들어가 있습니다. 저절로 닫히는 괄호와 따옴표, 커서 아래 단어가 다른 곳에도
있으면 표시해 주는 기능, 들여쓰기 안내선, 마우스 아래의 문제나 문서를 보여 주는 팝업, 정의 미리 보기(`Alt+F12`), 언어
서버의 프로젝트 심볼(`Space fS`), sticky scroll, 깊이별 괄호 색, 마크다운 미리보기 같은 것들입니다.

이 중 몇 개는 생각보다 코드가 굉장히 적습니다. 들여쓰기 안내선은 vim 자체의 `listchars`를 쓴 것인데, `│` 뒤에 파일의
들여쓰기 폭만큼 공백을 붙인 `leadmultispace`와 탭용 `leadtab`을 넣어 두면 vim이 글자와 함께 알아서 그려 줍니다. sticky
scroll은 창의 맨 윗줄이 속한 함수나 클래스, 블록을 여는 줄들을 팝업에 담아서 창 위쪽에 띄운 것입니다.

![Space cv: 그림까지 그려진 마크다운 미리보기 옆의 README](md.webp)

## 작은 것들

- 언어 서버가 없어도 Ruby, PHP, Kotlin, C# 같은 프로젝트에서 ctags로 `gd`, 심볼 검색, 프로젝트 단어가 동작합니다.
- 마지막 줄바꿈이 없는 파일은 없는 채로 저장합니다.
- `Tab`과 `>>`는 파일이 이미 쓰고 있는 방식(공백이나 탭)대로 들여씁니다.
- `007`에서 `Ctrl+a`를 누르면 8진수 `010`이 아니라 `008`이 됩니다.
- 폴더를 `:e`로 열면 트리에서 열립니다.

## 빠른 시작

이만큼 담고도 vim이 느리게 뜨지 않도록 신경을 썼고, 현재 `vim .`은 약 0.1초 만에 뜹니다. 시작하는 동안 상태바는 한 번만
그리고, 브랜치는 git에 묻지 않고 `.git/HEAD`에서 바로 읽고, 디버거와 언어 서버 설정은 처음 쓸 때 불러오고, 트리는 화면
전체를 다시 그리지 않게 했습니다. 파일 하나만 열 때는 첫 검사와 CMake 확인을 첫 화면이 뜬 바로 뒤로 미뤄서 조금 더
빠릅니다.

다음 [5편](/ko/posts/etc/personal/vimzip/vimzip-log/log-5-pixels-keys-scroll/)에서는 진짜 픽셀, 찾을 수 있는 단축키, 부드러운 스크롤 이야기를 하겠습니다.
