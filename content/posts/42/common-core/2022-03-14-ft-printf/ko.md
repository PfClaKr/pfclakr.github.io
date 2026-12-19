+++
title = "ft_printf: 마법 없이 가변 인자 함수 이해하기"
description = "%c %s %p %d %i %u %x %X %%를 지원하는 printf를 다시 만들면서, 형식 문자열을 훑고, va_arg로 인자를 꺼내고, 출력한 바이트를 하나도 빠짐없이 세는 과정을 정리했습니다."
tags = ["42", "c"]
+++

libft 다음 과제는 ft_printf입니다. `%c`, `%s`, `%p`, `%d`, `%i`, `%u`, `%x`, `%X`, `%%` 변환을 지원하는 `printf`를 다시 만들고,
진짜 `printf`처럼 출력한 문자 수를 돌려줘야 합니다. 서식을 맞추는 것보다는 C 함수가 개수가 정해지지 않은 인자를 어떻게 받는지
배우는 게 핵심인 과제였습니다([소스](https://github.com/PfClaKr/Ecole42Paris_ftprintf)).

## 가변 인자

C는 `format` 뒤에 인자가 몇 개 왔는지 모릅니다. `<stdarg.h>`는 그 인자들을 가리키는 커서를 줄 뿐이고, 얼마나 움직이고 어떤
타입으로 읽을지는 형식 문자열만 알려 줍니다.

```c
int ft_printf(const char *format, ...)
{
    va_list ap;
    int     len = 0;
    int     i = 0;

    va_start(ap, format);          // 마지막 이름 있는 매개변수 바로 뒤에서 시작
    while (format[i])
    {
        if (format[i] == '%')
            len += ft_type(ap, format[++i]);
        else
            len += ft_putchar(format[i]);
        i++;
    }
    va_end(ap);
    return (len);
}
```

`ft_type`은 변환 문자에 따라 분기할 뿐이고, 각 분기는 호출한 쪽이 약속한 타입으로 `va_arg`를 부릅니다.

```c
if (format == 'c')
    len += ft_putchar(va_arg(ap, int));          // char는 int로 승격되어 들어옴
else if (format == 'p')
    len += ft_putpointer(va_arg(ap, unsigned long));
else if (format == 'x' || format == 'X')
    len += ft_puthex(va_arg(ap, unsigned int), format);
```

여기에는 두 가지가 숨어 있습니다.

- 기본 인자 승격: `...`로 넘긴 `char`는 `int`로, `float`는 `double`로 도착하기 때문에, `va_arg(ap, char)`는 정의되지 않은
  동작이 됩니다.
- 아무것도 검사하지 않음: 형식은 `%s`인데 `int`를 넘기면 `va_arg`는 그걸 그대로 포인터로 해석합니다. 컴파일러가 형식 문자열을
  경고해 주는 이유이고, `printf(user_input)`이 보안 취약점이 되는 이유이기도 합니다([RainFall](/ko/posts/42/outer-core/security/rainfall/) 참고).

### va_list는 실제로 무엇인가

`va_list`가 무엇인지는 플랫폼마다 다른데, x86-64 Linux(System V ABI)에서는 꽤 구체적인 구조체입니다. 인자는 먼저 레지스터로
넘어가기 때문에, 가변 인자 함수는 시작할 때 인자 레지스터를 스택의 저장 영역에 쏟아 두고, `va_list`는 그 영역과 스택에서 넘어온
나머지 인자를 어디까지 읽었는지를 기억합니다.

```c
typedef struct {
    unsigned int gp_offset;       // 다음 정수 레지스터 인자의 위치
    unsigned int fp_offset;       // 다음 부동소수점 레지스터 인자의 위치
    void *overflow_arg_area;      // 스택으로 넘어온 인자
    void *reg_save_area;          // 레지스터를 쏟아 둔 영역
} va_list[1];
```

`va_arg(ap, int)`는 `gp_offset`이 아직 레지스터 영역 안이면 거기서 읽고, 다 썼으면 `overflow_arg_area`에서 읽습니다. `double`은
따로 `fp_offset`을 따라가기 때문에, 정수와 실수가 섞여 있어도 순서대로 꺼낼 수 있습니다. 그리고 `va_list`가 배열 타입이라 다른 함수에
넘기면 포인터로 넘어가는데, 받은 함수가 `va_arg`로 읽으면 원래 쪽의 위치도 같이 움직입니다. 같은 인자를 두 번 훑어야 한다면
`va_copy`로 복사해 두고 쓰셔야 하는 이유가 이것입니다.

## 숫자 출력

숫자는 모두 같은 재귀 아이디어로 출력하는데, 윗자리를 먼저 출력하고 마지막 자리를 출력하는 방식입니다. 16진수는 진법 문자열만
바꾸면 됩니다.

```c
int ft_puthex(unsigned int x, char format)
{
    if (x >= 16)
    {
        ft_puthex(x / 16, format);
        ft_puthex(x % 16, format);
    }
    else
        write(1, &(format == 'x' ? "0123456789abcdef" : "0123456789ABCDEF")[x], 1);
    return (ft_puthex_len(x, 0));
}
```

`%p`는 `unsigned long`에 `0x` 접두사를 붙이는 같은 작업이고, 평가 테스트는 주로 아래 같은 특수한 경우들을 노립니다.

| 입력 | 출력 |
|---|---|
| `NULL`을 `%s`로 | `(null)` |
| `INT_MIN`을 `%d`로 | `-2147483648`. `int` 안에서는 부호를 바꿀 수 없음 |
| `NULL`을 `%p`로 | macOS는 `0x0`, glibc는 `(nil)` |
| `-1`을 `%u`로 | `4294967295` |

## 반환값

보기보다 까다로웠던 건 반환값이었습니다. 모든 도우미 함수가 몇 바이트를 썼는지 알려 줘야 하고, 재귀를 거쳐도 합이 정확해야
합니다. 저는 타입마다 길이를 미리 계산하는 `*_len` 함수를 따로 두었는데, 재귀 안으로 카운터를 넘기는 것보다 맞게 만들기가
훨씬 쉬웠습니다.
