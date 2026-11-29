+++
title = "vimzip 개발 일지 3: 언어 서버, 그림, CP949 (11월 22일)"
description = "하루 동안: :Lsp 스위치 뒤의 Rust·Python·Go·TypeScript 등 언어 서버, 작은 Go 도우미로 일반 파일처럼 여는 그림과 PDF, GNU libiconv로 CP949 파일 저장하기, 그리고 길게 이어진 버그 수정."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

[2편](/ko/posts/etc/vimzip-log/log-2-small-machines/) 이후 저장소는 나흘 동안 조용했다가, 11월 22일 하루에
풀 리퀘스트 열한 개가 머지됐습니다. 그날 들어온 것 중 세 가지를 자세히 보겠습니다.

## C 말고도 언어 서버

그때까지 [vimzip](/ko/posts/etc/vimzip/)이 아는 언어 서버는 clangd 하나였고, 나머지 언어에서는 tags로
버텼습니다. ALE가 이미 LSP를 말할 줄 알아서, 일은 대부분 표 하나였습니다. 언어마다 시도할 서버를 순서대로
적고 설치 방법을 붙였습니다. C/C++은 clangd, rust-analyzer, Python은 pyright나 pylsp, gopls, Dart와 Flutter는
Dart SDK, tsserver, lua-language-server, bash-language-server, zls, 그리고 나중에 cmake-language-server.
설치된 게 있으면 설정 없이 그걸 씁니다.

`:Lsp`(또는 `Space cl`)는 서버 목록을, 없는 건 어떻게 설치하는지와 함께 보여 줍니다. `Enter`로 켜고 끄고,
`:Lsp rust off`처럼 바로 바꿀 수도 있고, 선택은 `~/.config/vimzip/lsp.json`에 저장됩니다. 프로젝트를 바꾸면
서버도 멈춰서 쌓이지 않습니다.

![:Lsp: pyright와 tsserver는 찾았고, 나머지는 설치 명령과 함께](lsp.png)

서버가 돌면 저장할 때 에러, `gd`, `gr`, `K`, 자동완성을 그 서버에서 받습니다. 여기서는 `list[Sample]`이
와야 할 자리에 `Sample` 하나를 넘긴 것을 pyright가 잡았고, `Space ce`가 메시지 전체를 보여 줍니다.

![해당 줄 아래 펼친 pyright 에러 전체](pyerr.png)

다음 날에는 서버가 없을 때의 대안도 넓어졌습니다. Ruby, PHP, Kotlin, C# 같은 프로젝트에서도 ctags로 `gd`, 심볼
검색, 프로젝트 단어가 동작합니다.

## 터미널 안의 그림과 PDF

vim에서 `logo.png`를 열면 보통 바이너리가 한 화면 쏟아집니다. 이제 그림과 PDF는 트리, `Ctrl+p`, `:e` 어디서든
일반 파일처럼 읽기 전용 탭으로 열립니다. vim은 픽셀을 그릴 수 없으니 작은 Go 프로그램 `vimzip-view`가
디코딩을 맡습니다. 그림을 창의 셀에 맞춰 줄이고, 행마다 **반 블록**의 연속으로 출력합니다. `▀` 문자의 글자색을
위 픽셀로, 배경색을 아래 픽셀로 칠해서 셀 하나에 정사각형 픽셀 두 개를 담는 방식입니다. vim은 그 연속을
하이라이트로 바꾸고, 창 크기가 바뀌면 그림을 다시 그립니다. PDF는 텍스트로 열려서(`pdftotext`가 있으면 그걸로)
읽고 찾고 복사할 수 있습니다. `o`는 시스템 뷰어로 엽니다.

![반 블록으로 그린 og.png: 셀 하나에 픽셀 둘, 어디서나 되는 기본 방식](image.png)

색마다 하이라이트 그룹이 하나씩 필요한데 vim에는 약 2만 개까지만 들어가서, 색이 화려한 그림 몇 장을 풀 컬러로
열면 그룹이 바닥나 `E849`로 실패했습니다. 이제 색은 채널마다 16단계로 줄이고, 셀의 위 절반과 아래 절반에 텍스트
프로퍼티를 하나씩 붙여 vim이 합치게 합니다. 색 쌍마다가 아니라 색마다 그룹 하나면 됩니다. git에 있는 그림(타임라인, 또는 `Space gd`로
마지막 커밋과 비교)은 diff처럼 나란히 그립니다.

이건 첫 버전입니다. 이틀 뒤 [5편](/ko/posts/etc/vimzip-log/log-5-pixels-keys-scroll/)에서 진짜 픽셀을 그리게 됩니다.

## CP949 파일 저장하기

윈도우에서 만든 한글 파일은 CP949나 EUC-KR인 경우가 많습니다. vimzip은 그런 파일을 잘 열어 놓고는 저장할 때
`E213: Cannot convert`로 거부했습니다. 원인은 정적 빌드였습니다. vimzip은 musl에 링크되는데, musl의 `iconv`는
CJK 인코딩을 *읽을* 수는 있어도 쓸 수는 없습니다. 이제 빌드가 GNU libiconv를 정적으로 컴파일해서 vim에 링크하고,
ftp.gnu.org가 응답하지 않으면 GNU 미러 목록을 차례로 씁니다. CP949, EUC-KR, Shift-JIS, GBK 파일이 원래 인코딩
그대로 저장됩니다.

## 길게 이어진 수정들

22일과 23일 오전의 풀 리퀘스트 대부분은 직접 써 보면서 찾은 버그 수정이었습니다. 몇 개만 꼽으면:

- 정규식으로는 올바르지 않은 텍스트(`foo(`, `a[i]`)도 입력한 그대로 찾습니다.
- 트리에서 파일 이름을 바꾸거나 지우면 그 탭도 따라가고, 지운 파일이 탭으로 되살아나지 않습니다.
- 마지막 줄바꿈이 없는 파일은 없는 채로 저장하고, 다시 연 파일은 떠났던 위치에서 시작합니다.
- `Tab`과 `>>`는 파일이 이미 쓰는 방식(공백이나 탭)대로 들여씁니다.
- `007`에서 `Ctrl+a`를 누르면 8진수 `010`이 아니라 `008`이 됩니다.
- quickfix와 location 목록은 탭 바에 끼지 않고, 폴더를 `:e`로 열면 트리에서 열립니다.

다음: [4편](/ko/posts/etc/vimzip-log/log-4-vscode-features/), VSCode 편집 기능 대부분이 들어온 날.
