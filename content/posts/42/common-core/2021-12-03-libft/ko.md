+++
title = "libft: 나만의 C 표준 라이브러리 만들기"
description = "42 공통 과정의 첫 프로젝트로, libc의 문자열, 메모리 함수와 연결 리스트 API를 직접 구현하면서 만났던 까다로운 부분들을 정리했습니다."
tags = ["42", "c"]
+++

libft는 42 공통 과정의 첫 프로젝트입니다. C 표준 라이브러리의 일부를 직접 다시 작성하고, libc에 없는 도우미 함수를 몇 개
더한 다음, 정적 라이브러리 `libft.a`로 묶는 과제인데, 이후 프로젝트에서는 진짜 libc 대신 이걸 계속 가져다 써야 합니다. 저도
이렇게 만든 libft를 `push_swap`, `so_long`, `minishell`에서 다시 쓰게 되었습니다.

[저장소](https://github.com/PfClaKr/Ecole42Paris_libft)에는 함수 43개가 세 묶음으로 나뉘어 들어 있습니다.

| 묶음 | 함수 |
|---|---|
| libc 재구현 | `memset`, `bzero`, `memcpy`, `memmove`, `memchr`, `memcmp`, `strlen`, `strlcpy`, `strlcat`, `strchr`, `strrchr`, `strncmp`, `strnstr`, `atoi`, `calloc`, `strdup`, `isalpha`… |
| 추가 문자열 함수 | `substr`, `strjoin`, `strtrim`, `split`, `itoa`, `strmapi`, `striteri`, `putstr_fd`… |
| 연결 리스트 (보너스) | `lstnew`, `lstadd_front`, `lstadd_back`, `lstsize`, `lstlast`, `lstdelone`, `lstclear`, `lstiter`, `lstmap` |

## 까다로운 함수들

대부분은 반복문 하나면 끝나는데, 몇 개는 제대로 배울 거리가 있었습니다.

`memmove`와 `memcpy`: 둘 다 `n`바이트를 복사하지만, `memmove`는 두 영역이 겹쳐도 제대로 동작해야 합니다. 핵심은 복사 방향인데,
목적지가 원본보다 앞에 있으면 앞에서부터, 아니면 뒤에서부터 복사해서 아직 읽지 않은 바이트를 덮어쓰지 않게 합니다.

```c
if (dest < src)
    while (n--)
        *new_dest++ = *new_src++;      // 앞에서 뒤로
else
{
    new_dest = (unsigned char *)dest + (n - 1);
    new_src = (unsigned char *)src + (n - 1);
    while (n--)
        *new_dest-- = *new_src--;      // 뒤에서 앞으로
}
```

`strlcpy`와 `strlcat`: 표준 C가 아니라 BSD에서 온 함수들입니다. 항상 NUL로 끝내 주고, 만들려고 했던 문자열의 길이를 돌려주기
때문에, 호출하는 쪽에서 `if (ret >= size)`로 잘렸는지를 알 수 있습니다.

`split`: 새로 할당한 문자열들의 배열을 돌려주는 함수라서 중간에 할당이 실패할 수 있고, 그때는 `NULL`을 돌려주기 전에 그때까지
할당한 걸 전부 해제해야 합니다.

```c
new_s[i] = ft_split_strdup(s, c);
if (!new_s[i])
    return (ft_split_free(new_s));   // 이미 복사한 단어들이 새지 않게
```

`calloc`: `nmemb * size`가 오버플로하면 아주 작은 버퍼가 조용히 할당될 수 있으니, 이 곱셈은 꼭 검사해 두는 게 좋습니다.

## 직접 만든 함수를 시험하는 법

libc를 다시 만드는 과제의 좋은 점은 정답이 이미 시스템에 있다는 것입니다. 같은 입력을 진짜 함수와 내 함수에 넣고 결과를 비교하는
작은 테스트를 만들면, 손으로 경우를 떠올리는 것보다 훨씬 많은 버그를 찾을 수 있습니다.

```c
for (int i = 0; i < 100000; i++) {
    size_t n = rand() % 64;
    fill_random(a, sizeof a);
    memcpy(b, a, sizeof a);
    memmove(a + 3, a, n);          // 진짜 함수
    ft_memmove(b + 3, b, n);       // 내 함수
    assert(memcmp(a, b, sizeof a) == 0);
}
```

비교만으로는 잡히지 않는 것들도 있어서, 도구를 같이 쓰시는 걸 추천드립니다.

- `-fsanitize=address`: 버퍼 밖을 읽거나 쓰는 순간 그 줄에서 멈춰 줍니다. `strlcat`처럼 크기 계산이 까다로운 함수에서 특히 유용합니다.
- `-fsanitize=undefined`: 부호 있는 정수 오버플로처럼 결과가 우연히 맞아 보이는 정의되지 않은 동작을 알려 줍니다. `atoi`나 `itoa`에서
  `INT_MIN`을 다룰 때 자주 걸립니다.
- `valgrind --leak-check=full`: `split`이나 `strjoin`처럼 메모리를 할당하는 함수에서, 실패 경로에서 이미 할당한 걸 해제하는지 확인할 수
  있습니다.

경계값은 따로 챙겨야 하는데, 길이 0, 빈 문자열, 찾는 문자가 `'\0'`인 경우(`strchr(s, '\0')`는 끝의 NUL을 가리켜야 합니다), 그리고
`char`가 음수인 경우(`memchr`과 `memcmp`는 `unsigned char`로 비교합니다)가 흔히 틀리는 곳입니다.

## 정적 라이브러리 만들기

정적 라이브러리는 사실 오브젝트 파일을 모아 둔 아카이브일 뿐입니다.

```makefile
NAME = libft.a
AR   = ar rc

$(NAME): $(OBJS)
	$(AR) $(NAME) $(OBJS)
```

링크할 때(`-L. -lft`)는 프로그램이 실제로 쓰는 오브젝트 파일만 복사됩니다.
