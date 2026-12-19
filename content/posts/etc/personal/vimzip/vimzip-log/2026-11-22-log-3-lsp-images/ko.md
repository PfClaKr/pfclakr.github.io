+++
title = "vimzip 개발 일지 3: 언어 서버, 그림, CP949"
description = ":Lsp 스위치 뒤에 둔 Rust, Python, Go, TypeScript 등의 언어 서버, 작은 Go 도우미로 일반 파일처럼 여는 그림과 PDF, 그리고 GNU libiconv로 CP949 파일을 저장하는 방법에 대한 이야기입니다."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

이번 편에서는 [vimzip](/ko/posts/etc/personal/vimzip/vimzip/)이 다룰 수 있는 파일들, 그러니까 더 많은 언어의 코드와 그림, PDF,
그리고 옛 인코딩으로 된 텍스트에 대한 이야기를 해 보려고 합니다.

## C 말고도 언어 서버

ALE가 이미 언어 서버 프로토콜을 지원하고 있어서, 언어 하나를 지원하는 건 대부분 표에 한 줄을 더하는 정도의 일입니다.
시도할 서버를 순서대로 적고 설치 방법을 붙여 두는데, C/C++은 clangd, 그 외에 rust-analyzer, Python은 pyright나 pylsp,
gopls, Dart와 Flutter는 Dart SDK, tsserver, lua-language-server, bash-language-server, zls가 들어가 있습니다. 설치된 게
있으면 따로 설정하지 않아도 그걸 쓰고, 없으면 tags로 대신합니다.

`:Lsp`(또는 `Space cl`)를 누르면 서버 목록이 나오고, 없는 서버는 어떻게 설치하는지도 같이 보여 줍니다. `Enter`로 켜고 끌
수 있고 `:Lsp rust off`처럼 바로 바꿀 수도 있으며, 선택한 내용은 `~/.config/vimzip/lsp.json`에 저장됩니다. 프로젝트를
바꾸면 서버도 같이 멈춰서 계속 쌓이지 않도록 했습니다.

![:Lsp: pyright와 tsserver는 찾았고, 나머지는 설치 명령과 함께](lsp.webp)

서버가 돌고 있으면 저장할 때의 에러, `gd`, `gr`, `K`, 자동완성을 모두 그 서버에서 받습니다. 아래는 `list[Sample]`이 와야
할 자리에 `Sample` 하나를 넘긴 걸 pyright가 잡아낸 모습이고, `Space ce`를 누르면 메시지 전체를 볼 수 있습니다.

![해당 줄 아래 펼친 pyright 에러 전체](pyerr.webp)

### 언어 서버 프로토콜은 무엇을 주고받나

언어 서버 프로토콜(LSP)은 편집기와 언어 서버가 표준 입출력으로 JSON-RPC 메시지를 주고받는 약속입니다. 메시지마다 HTTP처럼
`Content-Length` 헤더가 붙고, 빈 줄 다음에 JSON 본문이 옵니다.

```text
Content-Length: 151

{"jsonrpc":"2.0","id":1,"method":"textDocument/definition","params":{"textDocument":{"uri":"file:///src/main.c"},"position":{"line":11,"character":4}}}
```

흐름은 대략 이렇습니다. 편집기가 `initialize`로 자기가 할 수 있는 것을 알리면 서버는 자기가 할 수 있는 것으로 답하고, 파일을 열면
`textDocument/didOpen`, 고치면 `didChange`를 보냅니다. 정의로 이동이나 자동완성은 편집기가 묻고 서버가 답하는 요청이고, 에러 목록은
서버가 분석이 끝날 때마다 `textDocument/publishDiagnostics`로 먼저 밀어 주는 알림입니다. 이렇게 편집기와 언어가 분리되어 있어서,
편집기는 프로토콜 하나만 구현하면 서버가 있는 모든 언어를 지원할 수 있게 됩니다.

## 터미널 안의 그림과 PDF

vim에서 `logo.png`를 열면 보통은 바이너리가 한 화면 가득 쏟아지는데, vimzip에서는 그림과 PDF가 트리, `Ctrl+p`, `:e`
어디서 열든 일반 파일처럼 읽기 전용 탭으로 열립니다. vim은 픽셀을 그릴 수 없기 때문에 디코딩은 `vimzip-view`라는 작은 Go
프로그램이 맡고 있습니다. 그림을 창의 셀 크기에 맞춰 줄인 다음 행마다 반 블록 문자를 이어서 출력하는데, `▀` 문자의
글자색은 위 픽셀로, 배경색은 아래 픽셀로 칠해서 셀 하나에 정사각형 픽셀 두 개를 담는 방식입니다. vim은 그걸 하이라이트로
바꿔서 보여 주고, 창 크기가 바뀌면 그림을 다시 그립니다. PDF는 텍스트로 열려서(`pdftotext`가 있으면 그걸로) 읽고 찾고
복사할 수 있고, `o`를 누르면 시스템 뷰어로 열 수 있습니다.

![반 블록으로 그린 og.png: 셀 하나에 픽셀 둘, 어디서나 되는 기본 방식](image.webp)

문제는 색마다 하이라이트 그룹이 하나씩 필요한데 vim에는 약 2만 개까지만 들어간다는 점이었습니다(넘으면 `E849`로
실패합니다). 색이 화려한 그림 몇 장을 풀 컬러로 열면 금방 그룹이 바닥나 버려서, 색은 채널마다 16단계로 줄이고 셀의 위
절반과 아래 절반에 텍스트 프로퍼티를 하나씩 붙여서 vim이 합치게 했습니다. 이렇게 하면 색 쌍마다가 아니라 색마다 그룹
하나면 충분합니다. git에 있는 그림을 타임라인에서 열거나 `Space gd`로 마지막 커밋과 비교하면 diff처럼 나란히 그려 줍니다.

## CP949 파일 저장하기

윈도우에서 만든 한글 파일은 CP949나 EUC-KR인 경우가 많은데, musl에 링크된 정적 vim은 이런 파일을 잘 열어 놓고도 저장할
때는 `E213: Cannot convert`로 거부합니다. musl의 `iconv`가 CJK 인코딩을 *읽을* 수는 있어도 쓸 수는 없기 때문입니다.
그래서 vimzip은 빌드할 때 GNU libiconv를 정적으로 컴파일해서 vim에 링크하고, ftp.gnu.org가 응답하지 않으면 GNU 미러 목록을
차례로 시도하도록 했습니다. 덕분에 CP949, EUC-KR, Shift-JIS, GBK 파일이 원래 인코딩 그대로 저장됩니다.

### CP949와 EUC-KR은 무엇이 다른가

EUC-KR은 KS X 1001 문자 집합을 담는 인코딩이라 한글 음절이 자주 쓰는 2,350자밖에 없고, 그래서 "똠"이나 "햏" 같은 글자는 표현할
수 없습니다. 현대 한글 음절은 초성, 중성, 종성의 조합으로 모두 11,172자인데, 마이크로소프트가 나머지 8,822자를 EUC-KR이 쓰지 않던
바이트 영역에 채워 넣은 게 CP949(통합형 한글 코드, UHC)입니다.

그래서 CP949는 EUC-KR을 포함하는 관계이고, EUC-KR로 된 파일은 CP949로 열어도 똑같이 읽힙니다. 반대로 CP949에만 있는 글자가 하나라도
들어간 파일을 EUC-KR로 읽으면 그 글자에서 변환이 실패합니다. 한국어 Windows에서 "ANSI"라고 표시되는 인코딩이 바로 CP949라서,
윈도우에서 만든 한글 파일을 열 때는 `:e ++enc=cp949`처럼 CP949로 읽는 쪽이 안전합니다.

## 작은 것들

- 정규식으로는 올바르지 않은 텍스트(`foo(`, `a[i]`)도 입력한 그대로 찾습니다.
- 트리에서 파일 이름을 바꾸거나 지우면 그 탭도 따라가고, 지운 파일이 탭으로 되살아나지 않습니다.
- quickfix와 location 목록은 탭 바에 끼지 않습니다.
- 타임라인은 ASCII가 아닌 파일 이름도 다루고, 자동 저장이 실패하면 알려 줍니다.

다음 [4편](/ko/posts/etc/personal/vimzip/vimzip-log/log-4-vscode-features/)에서는 VSCode의 편집 기능들을 다뤄 보겠습니다.
