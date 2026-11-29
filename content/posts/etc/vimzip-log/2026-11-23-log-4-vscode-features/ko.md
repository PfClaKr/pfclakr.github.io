+++
title = "vimzip 개발 일지 4: VSCode 기능을 하루에 (11월 23일)"
description = "VSCode Dark+ 색, 프로젝트를 건드리지 않는 CMake include 경로, 이름 바꾸기, 포맷, 빠른 수정, 문제 패널, 여러 곳 동시 편집, sticky scroll, 괄호 색, 마크다운 미리보기, 그리고 더 빨라진 시작. 전부 11월 23일."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

11월 23일은 [vimzip](/ko/posts/etc/vimzip/) 역사에서 가장 바쁜 날입니다. [3편](/ko/posts/etc/vimzip-log/log-3-lsp-images/)을
마무리한 수정들로 시작해서, VSCode에서 vim으로 넘어온 사람이 아쉬워하는 것 대부분으로 끝났습니다.

![main.c: Dark+ 색, 깊이별 괄호 색, 들여쓰기 안내선, 맨 위에 고정된 함수 첫 줄, 줄 blame](code.png)

## VSCode처럼 보이는 코드

vimzip은 이제 자체 색 구성표 `colors/vimzip.vim`을 담고 있습니다. VSCode의 Dark+를 본떠서 키워드와 문자열만이
아니라 함수, 변수, 타입, 상수에 각각 다른 색을 줍니다. vimrc에 `colorscheme habamax`(다른 것도 됨)를 넣으면 vim
고유의 모습으로 돌아가고, 상태바 테마는 이것과 따로 갑니다.

## 프로젝트를 건드리지 않는 CMake

C와 C++에서 clangd는 include 경로와 define을 알아야 하고, 보통 프로젝트의 `compile_commands.json`에서 얻습니다.
그런데 그 파일이 없는 프로젝트가 많습니다. 이제 vimzip은 C/C++ 파일을 처음 열 때, 그리고 `CMakeLists.txt`를
저장한 뒤에 CMake 프로젝트를 백그라운드에서 직접 configure합니다. 빌드 결과는 vimzip 캐시에 들어가니 프로젝트
폴더는 그대로입니다. CMake가 실패하거나(패키지가 없을 때) 프로젝트가 CMake를 아예 쓰지 않으면, VSCode의 기본
include 경로처럼 헤더가 든 프로젝트 폴더들로 대신합니다. 프로젝트 자체의 `compile_commands.json`이 있으면 항상
그게 먼저입니다. 같은 날 `CMakeLists.txt` 편집용으로 `cmake-language-server`도 들어왔습니다.

## VSCode처럼 편집하기

풀 리퀘스트 두 개가 오후 한나절에 VSCode 편집기 기능 대부분을 들여왔습니다.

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

두 번째 묶음은 입력보다 읽기를 위한 것입니다. 저절로 닫히는 괄호와 따옴표, 커서 아래 단어가 다른 곳에도 있으면
표시, 들여쓰기 안내선, 마우스 아래의 문제나 문서를 보여 주는 팝업, 정의 미리 보기(`Alt+F12`), 언어 서버의 프로젝트
심볼(`Space fS`), sticky scroll, 깊이별 괄호 색, 마크다운 미리보기입니다.

이 중 몇 개는 생각보다 코드가 적습니다. 들여쓰기 안내선은 vim 자체의 `listchars`입니다. `│` 뒤에 파일의 들여쓰기
폭만큼 공백을 붙인 `leadmultispace`와, 탭용 `leadtab`을 쓰면 vim이 글자와 함께 그려 줍니다. sticky scroll은 창의 맨
윗줄이 속한 함수·클래스·블록을 여는 줄들을 담은 팝업을 창 위쪽에 띄운 것입니다.

![Space cv: 그림까지 그려진 마크다운 미리보기 옆의 README](md.png)

## 같이 따라온 버그

수천 줄짜리 vimrc 하나에 하루 만에 이만큼 더하면 예상되는 대가가 있습니다. 이름이 겹친 것입니다. `Ctrl+s` 뒤의
함수가 세션을 저장하는 함수의 이름을 가져가 버려서, 종료할 때 세션이 조용히 저장되지 않았습니다. 새 스크롤 보조
기능의 autocmd 그룹이 그림 뷰어의 그룹과 이름이 같아서, 그 `autocmd!`가 뷰어 그룹을 비워 그림이 열리지 않았습니다.
둘 다 그날 안에 찾아 고쳤습니다.

## 그리고 더 빠른 시작

그날 마지막 커밋들은 시작 시간에 관한 것이었습니다. `vim .`이 142 ms에서 103 ms가 됐습니다. 시작하는 동안 상태바를
한 번만 그리고, 브랜치는 git에 묻지 않고 `.git/HEAD`에서 바로 읽고, 디버거와
언어 서버 설정은 처음 쓸 때 불러오고, 트리가 더 이상 화면 전체를 다시 그리게 하지 않습니다. 파일 하나를 여는 건
첫 검사와 CMake 확인을 첫 화면 바로 뒤로 미뤄서 126 ms에서 89 ms가 됐습니다.

다음: [5편](/ko/posts/etc/vimzip-log/log-5-pixels-keys-scroll/), 진짜 픽셀, 찾을 수 있는 단축키, 부드러운 스크롤.
