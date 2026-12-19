+++
title = "libft : écrire ma propre bibliothèque standard C"
description = "Le premier projet du tronc commun de 42 : recoder des fonctions de chaînes et de mémoire de la libc, plus une API de listes chaînées, et les détails qui les rendent délicates."
tags = ["42", "c"]
+++

libft est le premier projet du tronc commun de 42. On réécrit une partie de la bibliothèque
standard C, on ajoute quelques fonctions absentes de la libc, et on emballe le tout dans une
bibliothèque statique, `libft.a`. Ensuite, on est censé la réutiliser dans les projets suivants à la
place de la vraie libc. La mienne réapparaît dans `push_swap`, `so_long` et `minishell`.

Le [dépôt](https://github.com/PfClaKr/Ecole42Paris_libft) contient 43 fonctions réparties en trois
groupes.

| Groupe | Fonctions |
|---|---|
| réécritures de la libc | `memset`, `bzero`, `memcpy`, `memmove`, `memchr`, `memcmp`, `strlen`, `strlcpy`, `strlcat`, `strchr`, `strrchr`, `strncmp`, `strnstr`, `atoi`, `calloc`, `strdup`, `isalpha`… |
| fonctions de chaînes en plus | `substr`, `strjoin`, `strtrim`, `split`, `itoa`, `strmapi`, `striteri`, `putstr_fd`… |
| listes chaînées (bonus) | `lstnew`, `lstadd_front`, `lstadd_back`, `lstsize`, `lstlast`, `lstdelone`, `lstclear`, `lstiter`, `lstmap` |

## Les plus délicates

La plupart des fonctions se résument à une boucle, mais quelques-unes apprennent vraiment quelque
chose.

`memmove` contre `memcpy`. Les deux copient `n` octets, mais `memmove` doit fonctionner quand
les deux zones se chevauchent. L’astuce est le sens de copie : si la destination est avant la
source, on copie vers l’avant ; sinon on copie vers l’arrière, pour ne jamais écraser des octets pas
encore lus.

```c
if (dest < src)
    while (n--)
        *new_dest++ = *new_src++;      // du début vers la fin
else
{
    new_dest = (unsigned char *)dest + (n - 1);
    new_src = (unsigned char *)src + (n - 1);
    while (n--)
        *new_dest-- = *new_src--;      // de la fin vers le début
}
```

`strlcpy` et `strlcat`. Elles viennent de BSD et non du C standard. Elles terminent toujours la
chaîne par un NUL et renvoient la longueur de la chaîne qu’elles ont *essayé* de créer : l’appelant
détecte la troncature avec `if (ret >= size)`.

`split`. Elle renvoie un tableau de chaînes nouvellement allouées, donc une allocation peut
échouer en plein milieu. Dans ce cas, tout ce qui a déjà été alloué doit être libéré avant de
renvoyer `NULL` :

```c
new_s[i] = ft_split_strdup(s, c);
if (!new_s[i])
    return (ft_split_free(new_s));   // ne pas perdre les mots déjà copiés
```

`calloc`. `nmemb * size` peut déborder et allouer silencieusement un tout petit buffer : cette
multiplication mérite une vérification.

## Comment tester ses propres fonctions

L'avantage de réécrire la libc, c'est que les bonnes réponses sont déjà sur le système. Un petit test qui donne la même entrée à la
vraie fonction et à la sienne, puis compare les résultats, trouve bien plus de bugs que les cas imaginés à la main.

```c
for (int i = 0; i < 100000; i++) {
    size_t n = rand() % 64;
    fill_random(a, sizeof a);
    memcpy(b, a, sizeof a);
    memmove(a + 3, a, n);          // la vraie
    ft_memmove(b + 3, b, n);       // la mienne
    assert(memcmp(a, b, sizeof a) == 0);
}
```

Certaines choses échappent à la seule comparaison, donc il vaut la peine d'ajouter des outils.

- `-fsanitize=address` : s'arrête sur la ligne même qui lit ou écrit hors d'un tampon, particulièrement utile pour les fonctions au
  calcul de taille délicat comme `strlcat`.
- `-fsanitize=undefined` : signale les comportements indéfinis dont le résultat a l'air juste par hasard, comme un débordement
  d'entier signé. Il se déclenche souvent sur `INT_MIN` dans `atoi` ou `itoa`.
- `valgrind --leak-check=full` : pour les fonctions qui allouent, comme `split` ou `strjoin`, vérifie que le chemin d'échec libère
  ce qui a déjà été alloué.

Les valeurs limites demandent une attention à part : la longueur 0, la chaîne vide, la recherche de `'\0'` (`strchr(s, '\0')` doit
pointer sur le NUL final) et les `char` négatifs (`memchr` et `memcmp` comparent en `unsigned char`) sont les endroits où l'on se
trompe souvent.

## Construire une bibliothèque statique

Une bibliothèque statique n’est qu’une archive de fichiers objets :

```makefile
NAME = libft.a
AR   = ar rc

$(NAME): $(OBJS)
	$(AR) $(NAME) $(OBJS)
```

À l’édition de liens (`-L. -lft`), seuls les fichiers objets réellement utilisés par le programme
sont copiés.
