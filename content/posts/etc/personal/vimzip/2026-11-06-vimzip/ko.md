+++
title = "vimzip: 압축만 풀면 쓰는 vim 개발 환경"
description = "정적 링크된 tarball 하나로, root도 패키지 매니저도 glibc 버전 걱정도 없이 어떤 x86-64 리눅스든 제 vim 환경으로 바꿔 주는 vimzip을 어떻게 만들었고, 각 조각이 왜 거기 들어 있는지 정리했습니다."
tags = ["vim", "linux", "tools"]
updated = 2026-11-29
+++

> [!NOTE]
> 이 글을 쓴 뒤로 vimzip은 많이 바뀌었습니다. 지금의 기능은 [vimzip 개발 일지](/ko/posts/etc/personal/vimzip/vimzip-log/log-1-vscode-look/)에서, 지금의 단축키는 [단축키 글](/ko/posts/etc/personal/vimzip/vimzip-keymap/)에서 보실 수 있습니다.

저는 제 것이 아닌 머신에서 보내는 시간이 꽤 많습니다. 갓 만든 VM, 42 클러스터의 한 자리, SSH로 들어간 고객 서버 같은 곳들인데, 매번 같은 불편함이 있었습니다. 시스템 vim은 낡았고, `clangd`도 없고, `apt install`은 할 수 없고, `pip`이나 `npm`은 프록시 뒤에서 거의 지뢰밭입니다. 그래서 만들게 된 게 vimzip입니다. 홈 디렉터리에 tarball 하나만 풀면 제 편집기 전체가 생기도록 했습니다.

```sh
curl -fsSL https://github.com/PfClaKr/vimzip/releases/latest/download/vimzip-linux-x86_64.tar.gz | tar -xz -C ~
~/vimzip/install.sh
vim .
```

root 권한도 필요 없고, 시스템 패키지도 건드리지 않습니다. `~/.local/bin/vim` 심볼릭 링크를 걸고 `EDITOR=vim`을 설정하는 게 전부이고, 지우고 싶으면 폴더만 삭제하면 됩니다.

![vim . 은 트리와 마지막 파일, 편집기를 함께 엽니다](layout.webp)

([소스](https://github.com/PfClaKr/vimzip))

## 핵심은 정적 링크

"그냥 내 vim을 복사해 가면 되지 않나" 하는 방법이 보통 실패하는 이유는 공유 라이브러리입니다. Ubuntu 24.04에서 빌드한 vim은 그 머신의 glibc와 ncurses에 링크되어 있어서, CentOS 7에 올리면 `GLIBC_2.34 not found`로 죽어 버립니다. 그래서 vimzip은 vim을 glibc가 아니라 musl로 정적 빌드하도록 했습니다.

```sh
PKG_CONFIG=false ./configure CC="$CC" \
  CPPFLAGS="-I$W/nc/include -I$W/nc/include/ncursesw" \
  LDFLAGS="-static -L$W/nc/lib" \
  --with-features=huge --with-tlib=ncursesw --enable-multibyte \
  --disable-gui --without-x --disable-gpm ...
```

ncurses를 먼저, 이것도 정적으로(`--without-shared`) 컴파일하고, `--with-fallbacks` 목록(`xterm-256color`, `screen`, `tmux-256color`…)을 넉넉히 넣어 두어서 `/usr/share/terminfo`가 없는 곳에서도 터미널이 동작하게 했습니다. 그렇게 나온 결과물은 공유 라이브러리 의존성이 전혀 없는 `vim` 바이너리 하나라서, Alpine이든 오래된 Debian이든 scratch 컨테이너든 똑같이 돌아갑니다. 같이 들어가는 도구들도 같은 방식으로, `ctags`, `fzf`, `ripgrep`, `shellcheck`는 호스트에서 가져오지 않고 업스트림의 정적 릴리스 바이너리를 버전을 고정해서 가져옵니다.

### glibc로는 왜 정적 링크가 어려운가

glibc도 `-static`으로 링크할 수는 있지만, 링크할 때 경고가 나오고 실제로 돌려 보면 몇몇 기능이 이상하게 동작합니다. glibc는
사용자 이름 조회(`getpwnam`)나 호스트 이름 조회(`getaddrinfo`)를 NSS라는 구조로 처리하는데, 이게 실행 중에 `libnss_*.so`를
`dlopen`으로 불러오는 방식이라 정적 바이너리라도 결국 그 시스템의 공유 라이브러리를, 그것도 같은 glibc 버전의 것을 찾게 됩니다.
문자 인코딩 변환(`iconv`)도 gconv 모듈을 같은 방식으로 불러오고, 로케일 데이터도 시스템 파일을 읽습니다.

musl은 처음부터 정적 링크를 염두에 두고 만들어져서 이런 동적 로딩이 없고, 그래서 정적 바이너리가 정말로 혼자 돕니다. 대신 차이도
있는데, 로케일 지원이 단순하고, 기본 메모리 할당자가 glibc보다 느린 편이고, DNS 리졸버의 동작도 glibc와 조금 다릅니다. 편집기처럼
네트워크를 거의 쓰지 않는 프로그램에서는 대부분 문제가 되지 않는 차이들입니다.

## 플러그인 매니저 없이 `pack/`만

Vim 8부터는 네이티브 패키지 레이아웃이 있어서 vim-plug나 Lazy 같은 플러그인 매니저가 필요 없습니다. 플러그인을 `pack/vimzip/start/` 아래에 두기만 하면 자동으로 로드되고, 저장소에서는 git 서브모듈로 관리하고, 릴리스에는 `.git`과 테스트를 걷어 낸 체크아웃 복사본만 담습니다. 구성은 일부러 작게 잡았고, Node나 Python 호스트 없이 전부 네이티브 Vimscript로만 되어 있습니다.

- ALE는 린팅과 LSP 클라이언트를 맡습니다. 호스트에 `clangd`가 있으면 그걸 쓰고, 없으면 시스템 컴파일러로 대신합니다.
- gutentags와 tagbar로 ctags를 자동으로 만들고 심볼 아웃라인을 보여 줍니다.
- 그 밖에 fzf.vim, nerdtree(+git), gitgutter, fugitive, gv.vim, lightline(+bufferline)이 들어 있습니다.

여기에 사람들이 있는 줄 잘 모르는 vim 내장 기능들인 `comment`, `editorconfig`, `matchit`, `termdebug`, `osc52`도 켜 두었습니다.

## 제가 특히 신경 쓴 설정들

어디서나 돌아가는 바이너리는 절반일 뿐이고, 나머지 절반은 이미 손에 익은 편집기처럼 동작해야 한다는 점이었습니다.

`vim .`은 파일이 아니라 프로젝트를 엽니다. 디렉터리에서 시작하면 폴더별 세션(열려 있던 분할, 마지막으로 만진 파일)을 복원하고 트리를 열어 주고, `Space p`(또는 `:Project 경로`)로 vim 안에서 다른 프로젝트로 바로 넘어갈 수 있습니다. 넘어갈 때는 지금 프로젝트의 탭을 저장하고 터미널을 닫은 다음, 다른 프로젝트의 탭을 복원합니다. 트리는 VSCode 탐색기처럼 지금 보고 있는 파일을 따라가고 `.gitignore`에 걸린 항목은 흐리게 보여 주며, `:q`는 현재 탭만 닫고 마지막 탭에서만 vim을 종료합니다. 세션을 비롯해 실행 취소 기록, swap, tags까지 모든 상태는 `~/.cache/vimzip`에 모아 두어서 프로젝트 안에 흩어지지 않게 했습니다.

저장은 자동으로 됩니다. 제가 자꾸 잊어버리기 때문입니다. 편집 모드를 나가거나, 포커스를 잃거나, 버퍼를 바꾸면 조용히 `update`가 돌고, 일반 모드에서 연달아 고친 것은 마지막 수정 1초 뒤에 한 번에 저장합니다. 여기에 영속 실행 취소(`undofile`)까지 더하면 고전적인 vim보다는 요즘 편집기에 더 가깝게 느껴집니다.

SSH 너머에서도 클립보드가 됩니다. 복사(`y`)를 하면 OSC 52 이스케이프로 시스템 클립보드에도 같이 보내기 때문에, 원격 머신에서 `y`를 해도 터미널이 지원하기만 하면 로컬 클립보드에 들어갑니다. X 포워딩도 `xclip`도 필요 없습니다.

정의로 이동하는 기능은 상황에 맞게 한 단계씩 물러서도록 했습니다. `clangd`가 있으면 진짜 LSP로 점프하고, 없으면 프로젝트 tags를 쓰고, 그것마저 없으면 현재 파일이 include한 시스템 헤더의 tags를 그 자리에서 만들어 냅니다(`cc -M`을 훑는데, `compile_commands.json`이 있으면 빌드와 같은 include 옵션을 씁니다). 그래서 `malloc` 위에서 `gd`를 눌러도 libc 헤더로 들어가게 됩니다.

읽고 있는 줄의 blame도 보여 줍니다. 커서를 잠시 멈추면 그 줄의 마지막 커밋(작성자, 얼마 전인지, 메시지)이 GitLens처럼 줄 끝에 흐리게 나옵니다. `CursorHold`에서 `git blame --porcelain -L n,n`을 백그라운드 작업으로 돌리고 결과를 vim의 텍스트 프로퍼티로 그리기 때문에, 타이핑을 막지 않고 커서가 움직이면 바로 사라집니다. `Space gc`는 커밋 전체를 팝업으로 열고, `Space gh`와 `Space gl`은 gv.vim으로 파일 히스토리나 전체 커밋 그래프를 보여 줍니다. 트리에서 무시된 파일을 흐리게 보여 주는 데는 작은 요령을 썼는데, git의 "ignored" 표시를 줄바꿈 없는 공백(no-break space)으로 바꿔서 화면에는 빈칸으로 보이지만 문법 규칙은 잡아낼 수 있게 했습니다.

자동완성은 프로젝트 전체에서 됩니다. `Ctrl+n`을 누르면 아직 열지 않은 파일까지 포함해서 저장소 소스 파일에 있는 단어도 제안해 줍니다. ripgrep이 백그라운드에서 단어를 정렬된 파일 하나로 모아 두고, 자동완성할 때마다 그 파일을 grep하는 방식이라 아주 큰 프로젝트에서도 메모리가 늘지 않습니다.

오른쪽에는 AI 에이전트 패널(`Space a`)도 있어서 `claude`, `codex`, `gemini`, `aider`, `opencode` 중 먼저 찾은 것을 띄워 줍니다. 단축키 전체는 [스크린샷과 함께 별도 글](/ko/posts/etc/personal/vimzip/vimzip-keymap/)로 정리해 두었습니다.

## 작고, 큰 프로젝트에서도 빠르게

| | vimzip | VSCode + C/C++ 확장 |
|---|---|---|
| 다운로드 | 21 MB | 357 MB (215 + 142) |
| 설치 후 크기 | 74 MB | 1,033 MB (632 + 401) |
| SSH 서버에 올라가는 것 | 74 MB 전부 | VS Code Server 283 MB + 확장 |
| 서버 요구 사항 | x86-64 리눅스면 어디나 | glibc 2.28 이상 |

VSCode 쪽은 같은 소스로 빌드한 VSCodium 1.143과 cpptools 1.35의 크기입니다. 릴리스에서는 여기서 쓰지 않는 vim 튜터와 UTF-8이 아닌 맞춤법 파일도 빼고, `gzip -9`로 압축했습니다.

트리, 에러 검사, git 표시를 모두 켠 채로 C 파일을 열면 약 70 ms, 메모리는 약 30 MB 정도입니다. 더 어려운 시험은 파일이 약 19만 개인 LLVM이었는데, 처음 버전은 이걸 버티지 못했습니다. 고친 방법은 결국 전부 일을 덜 하는 쪽이었습니다.

- 소스 파일만 인덱싱하도록 했습니다. tags는 소스 언어로 거른 `rg --files` 목록으로 만들고, 파일이 3만 개를 넘으면 테스트 디렉터리는 빼서, LLVM의 tags가 474 MB에서 140 MB로 줄었습니다.
- tags를 이진 탐색하게 했습니다. `tagcase=match`로 두면 vim이 정렬된 tags 파일을 처음부터 훑지 않고 이진 탐색을 하는데, 덕분에 LLVM에서 `gd`가 540 ms에서 1 ms가 되었습니다.
- 트리는 항목마다 키를 하나씩만 계산해서 정렬하게 했습니다. NERDTree는 Vimscript 비교 함수로 폴더를 정렬해서 비교 호출이 `N log N`번 일어났고, 파일 5,500개짜리 폴더를 여는 데 14초나 걸렸습니다. vimzip은 항목마다 키를 한 번 계산해서 vim 내장 정렬을 쓰고, 트리 출력도 문자열 하나를 계속 늘리는 대신 리스트에 모으도록 바꿨습니다.
- 시작을 막지 않게 했습니다. gitgutter의 첫 git 호출은 첫 화면이 그려진 다음에 돌고, 프로젝트 단어 목록은 전부 백그라운드에서 만듭니다.

이렇게 해서 LLVM에서도 `vim .`이 약 0.14초에 뜨고, 메모리는 약 31 MB 정도가 되었습니다.

## 손 안 대고 최신 유지하기

도구 버전은 `versions.env` 파일 하나에 고정해 두었습니다. 매주 도는 GitHub Action이 업스트림의 최신 태그를 확인하고, 뭔가 바뀌었으면 tarball 전체를 다시 빌드해서 스모크 테스트(vim을 헤드리스로 띄워서 플러그인 로드 확인, 도움말 태그 생성)를 돌린 다음 PR을 엽니다. PR을 머지하면 새 릴리스가 올라가기 때문에, 따로 신경 쓰지 않아도 최신으로 유지되고 모든 릴리스는 실제로 떠 보는 데 성공한 것들입니다.

## 이걸 좋아하는 이유

생각은 일부러 단순하게 잡았습니다. 파일 하나, 압축 푸는 것 말고는 설치 단계 없음, 폴더 두 개 바깥에는 상태를 남기지 않고, 지우면 흔적도 없습니다. 모든 걸 갖춘 Neovim이 되려는 게 아니라, 남의 리눅스 머신을 내 머신처럼 느끼게 해 주는 가장 작은 도구를 만들고 싶었고, 그 머신이 2014년 것이든 어제 것이든 똑같이 동작한다는 점이 제일 마음에 듭니다.
