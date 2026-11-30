+++
title = "vimzip 개발 일지 3: 언어 서버, 그림, CP949"
description = ":Lsp 스위치 뒤의 Rust·Python·Go·TypeScript 등 언어 서버, 작은 Go 도우미로 일반 파일처럼 여는 그림과 PDF, 그리고 GNU libiconv로 CP949 파일 저장하기."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

이번 편은 [vimzip](/ko/posts/etc/personal/vimzip/vimzip/)이 다룰 수 있는 파일 이야기입니다. 더 많은 언어의 코드, 그림과 PDF,
그리고 옛 인코딩으로 된 텍스트입니다.

## C 말고도 언어 서버

ALE가 이미 언어 서버 프로토콜을 말할 줄 알아서, 언어 하나를 지원하는 건 대부분 표에 한 줄을 더하는 일입니다.
시도할 서버를 순서대로 적고 설치 방법을 붙입니다. C/C++은 clangd, rust-analyzer, Python은 pyright나 pylsp,
gopls, Dart와 Flutter는 Dart SDK, tsserver, lua-language-server, bash-language-server, zls입니다. 설치된 게 있으면
설정 없이 그걸 쓰고, 없으면 tags로 대신합니다.

`:Lsp`(또는 `Space cl`)는 서버 목록을, 없는 건 어떻게 설치하는지와 함께 보여 줍니다. `Enter`로 켜고 끄고,
`:Lsp rust off`처럼 바로 바꿀 수도 있고, 선택은 `~/.config/vimzip/lsp.json`에 저장됩니다. 프로젝트를 바꾸면
서버도 멈춰서 쌓이지 않습니다.

![:Lsp: pyright와 tsserver는 찾았고, 나머지는 설치 명령과 함께](lsp.webp)

서버가 돌면 저장할 때 에러, `gd`, `gr`, `K`, 자동완성을 그 서버에서 받습니다. 여기서는 `list[Sample]`이
와야 할 자리에 `Sample` 하나를 넘긴 것을 pyright가 잡았고, `Space ce`가 메시지 전체를 보여 줍니다.

![해당 줄 아래 펼친 pyright 에러 전체](pyerr.webp)

## 터미널 안의 그림과 PDF

vim에서 `logo.png`를 열면 보통 바이너리가 한 화면 쏟아집니다. vimzip에서는 그림과 PDF가 트리, `Ctrl+p`, `:e`
어디서든 일반 파일처럼 읽기 전용 탭으로 열립니다. vim은 픽셀을 그릴 수 없으니 작은 Go 프로그램 `vimzip-view`가
디코딩을 맡습니다. 그림을 창의 셀에 맞춰 줄이고, 행마다 **반 블록**의 연속으로 출력합니다. `▀` 문자의 글자색을
위 픽셀로, 배경색을 아래 픽셀로 칠해서 셀 하나에 정사각형 픽셀 두 개를 담는 방식입니다. vim은 그 연속을
하이라이트로 바꾸고, 창 크기가 바뀌면 그림을 다시 그립니다. PDF는 텍스트로 열려서(`pdftotext`가 있으면 그걸로)
읽고 찾고 복사할 수 있습니다. `o`는 시스템 뷰어로 엽니다.

![반 블록으로 그린 og.png: 셀 하나에 픽셀 둘, 어디서나 되는 기본 방식](image.webp)

색마다 하이라이트 그룹이 하나씩 필요한데 vim에는 약 2만 개까지만 들어가서(넘으면 `E849`로 실패), 색이 화려한 그림
몇 장을 풀 컬러로 열면 그룹이 바닥납니다. 그래서 색은 채널마다 16단계로 줄이고, 셀의 위 절반과 아래 절반에 텍스트
프로퍼티를 하나씩 붙여 vim이 합치게 합니다. 색 쌍마다가 아니라 색마다 그룹 하나면 됩니다. git에 있는
그림(타임라인, 또는 `Space gd`로 마지막 커밋과 비교)은 diff처럼 나란히 그립니다.

## CP949 파일 저장하기

윈도우에서 만든 한글 파일은 CP949나 EUC-KR인 경우가 많습니다. musl에 링크된 정적 vim은 그런 파일을 잘 열어 놓고는
저장할 때 `E213: Cannot convert`로 거부합니다. musl의 `iconv`는 CJK 인코딩을 *읽을* 수는 있어도 쓸 수는 없기
때문입니다. 그래서 vimzip의 빌드는 GNU libiconv를 정적으로 컴파일해서 vim에 링크하고, ftp.gnu.org가 응답하지 않으면
GNU 미러 목록을 차례로 씁니다. CP949, EUC-KR, Shift-JIS, GBK 파일이 원래 인코딩 그대로 저장됩니다.

## 작은 것들

- 정규식으로는 올바르지 않은 텍스트(`foo(`, `a[i]`)도 입력한 그대로 찾습니다.
- 트리에서 파일 이름을 바꾸거나 지우면 그 탭도 따라가고, 지운 파일이 탭으로 되살아나지 않습니다.
- quickfix와 location 목록은 탭 바에 끼지 않습니다.
- 타임라인은 ASCII가 아닌 파일 이름도 다루고, 자동 저장이 실패하면 알려 줍니다.

다음: [4편](/ko/posts/etc/personal/vimzip/vimzip-log/log-4-vscode-features/), VSCode의 편집 기능.
