+++
title = "libft: writing my own C standard library"
description = "The first project of the 42 common core: re-implementing libc string and memory functions plus a linked-list API, and the details that make them subtle."
tags = ["42", "c"]
+++

libft is the first project of the 42 common core. You rewrite a slice of the C standard
library, add a few helpers that libc lacks, and package everything as a static library,
`libft.a`. From then on you are expected to reuse it in later projects instead of the real libc.
Mine shows up again in `push_swap`, `so_long` and `minishell`.

The [repository](https://github.com/PfClaKr/Ecole42Paris_libft) contains 43 functions in three
groups.

| Group | Functions |
|---|---|
| libc rewrites | `memset`, `bzero`, `memcpy`, `memmove`, `memchr`, `memcmp`, `strlen`, `strlcpy`, `strlcat`, `strchr`, `strrchr`, `strncmp`, `strnstr`, `atoi`, `calloc`, `strdup`, `isalpha`… |
| extra string helpers | `substr`, `strjoin`, `strtrim`, `split`, `itoa`, `strmapi`, `striteri`, `putstr_fd`… |
| linked list (bonus) | `lstnew`, `lstadd_front`, `lstadd_back`, `lstsize`, `lstlast`, `lstdelone`, `lstclear`, `lstiter`, `lstmap` |

## The subtle ones

Most functions are a loop, but a few teach something real.

`memmove` vs `memcpy`. Both copy `n` bytes, but `memmove` must work when the two regions
overlap. The trick is the copy direction: if the destination comes before the source, copy forward;
otherwise copy backward, so you never overwrite bytes you haven't read yet.

```c
if (dest < src)
    while (n--)
        *new_dest++ = *new_src++;      // front to back
else
{
    new_dest = (unsigned char *)dest + (n - 1);
    new_src = (unsigned char *)src + (n - 1);
    while (n--)
        *new_dest-- = *new_src--;      // back to front
}
```

`strlcpy` and `strlcat`. They come from BSD rather than standard C. They always NUL-terminate
and return the length of the string they *tried* to create, so the caller can detect truncation
with `if (ret >= size)`.

`split`. It returns an array of freshly allocated strings, so any allocation can fail halfway
through. When that happens, everything allocated so far must be freed before returning `NULL`:

```c
new_s[i] = ft_split_strdup(s, c);
if (!new_s[i])
    return (ft_split_free(new_s));   // don't leak the words already copied
```

`calloc`. `nmemb * size` can overflow and silently allocate a tiny buffer, so that
multiplication deserves a check.

## How to test your own functions

The nice thing about reimplementing libc is that the right answers are already on the system. A small test that feeds the same input
to the real function and to yours and compares the results finds far more bugs than thinking up cases by hand.

```c
for (int i = 0; i < 100000; i++) {
    size_t n = rand() % 64;
    fill_random(a, sizeof a);
    memcpy(b, a, sizeof a);
    memmove(a + 3, a, n);          // the real one
    ft_memmove(b + 3, b, n);       // mine
    assert(memcmp(a, b, sizeof a) == 0);
}
```

Some things comparison alone does not catch, so it is worth adding tools.

- `-fsanitize=address`: stops on the very line that reads or writes outside a buffer, particularly useful for functions with tricky
  size arithmetic such as `strlcat`.
- `-fsanitize=undefined`: reports undefined behaviour whose result happens to look right, such as signed integer overflow. It often
  fires on `INT_MIN` in `atoi` or `itoa`.
- `valgrind --leak-check=full`: for allocating functions such as `split` or `strjoin`, checks that the failure path frees what was
  already allocated.

Boundary values need their own attention: length 0, the empty string, searching for `'\0'` (`strchr(s, '\0')` must point at the final
NUL), and negative `char` values (`memchr` and `memcmp` compare as `unsigned char`) are where mistakes are common.

## Building a static library

A static library is just an archive of object files:

```makefile
NAME = libft.a
AR   = ar rc

$(NAME): $(OBJS)
	$(AR) $(NAME) $(OBJS)
```

Linking against it (`-L. -lft`) copies only the object files a program actually uses.
