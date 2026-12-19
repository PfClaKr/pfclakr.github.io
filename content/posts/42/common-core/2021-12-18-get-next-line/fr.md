+++
title = "get_next_line : lire un fichier ligne par ligne"
description = "Un reste statique, des read() par blocs de taille fixe, et la comptabilité nécessaire pour renvoyer exactement une ligne par appel, sur un ou plusieurs descripteurs de fichier."
tags = ["42", "c"]
+++

get_next_line a l'air simple : chaque appel renvoie la ligne suivante d'un descripteur de
fichier, saut de ligne compris, et `NULL` à la fin. Le piège, c'est que `read()` ne connaît pas les
lignes. Il renvoie au plus `BUFFER_SIZE` octets, et cette taille est fixée à la compilation
(`-D BUFFER_SIZE=42`) par la personne qui vous évalue. Ça peut être 1, ça peut être 10 millions.

Un seul `read()` peut donc renvoyer une demi-ligne, ou trois lignes et un bout. Tout ce qu'on a lu
après le saut de ligne doit survivre jusqu'à l'appel suivant.

## Un reste statique

C'est exactement le rôle d'une variable locale `static` : elle vit pendant tout le programme, mais
seule cette fonction la voit ([source](https://github.com/PfClaKr/Ecole42Paris_GNL)).

```c
char *get_next_line(int fd)
{
    static char *final_line;   // ce qui reste des lectures précédentes
    ...
    while (!ft_strchr(final_line, '\n') && len_read > 0)
    {
        len_read = read(fd, buffer, BUFFER_SIZE);
        buffer[len_read] = '\0';
        final_line = ft_strjoin(final_line, buffer);
    }
    result_line = ft_result_line(final_line); // copie jusqu'au '\n' inclus
    ft_final_line(&final_line);               // ne garde que ce qui suit
    return (result_line);
}
```

Chaque appel fait trois choses :

1. Remplir. Lire et concaténer tant que le reste ne contient pas de `\n` et que `read()` ne
   renvoie pas 0.
2. Couper. Copier tout ce qui précède le premier `\n`, inclus, dans une nouvelle chaîne. C'est
   la ligne qu'on renvoie.
3. Garder. Remplacer le reste par ce qui suit le `\n`. En fin de fichier, il ne reste rien : on
   le libère et on le remet à `NULL`.

```mermaid
flowchart LR
    A["reste : 'ab'"] -->|"read : 'c\nde'"| B["reste : 'abc\nde'"]
    B -->|couper| C["renvoie 'abc\n'"]
    B -->|garder| D["reste : 'de'"]
```

## Plusieurs descripteurs à la fois

Le bonus demande des appels entrelacés sur différents fd (`gnl(3)`, `gnl(4)`, `gnl(3)`…) sans les
mélanger. Un seul reste ne suffit plus, il devient donc un tableau indexé par le fd :

```c
static char *final_line[257];
if (fd < 0 || BUFFER_SIZE <= 0 || fd > 256)
    return (0);
```

Toutes les fonctions travaillent ensuite sur `final_line[fd]` au lieu d'un pointeur unique.

## Ce que read() renvoie vraiment

`read(fd, buf, n)` lit « au plus n octets », donc il peut en renvoyer moins que n sans être à la fin du fichier. Ce qui revient
dépend de ce à quoi le fd est relié.

| Ce que désigne le fd | Ce que renvoie `read` |
|---|---|
| Un fichier ordinaire | En général les n octets complets, jusqu'à la fin |
| Un terminal | Une ligne à la fois, ce que l'utilisateur a saisi avant d'appuyer sur Entrée |
| Un pipe ou une socket | Ce qui est arrivé à cet instant, en attendant si rien n'est arrivé |

La valeur de retour a trois sens : un nombre positif est le nombre d'octets lus, 0 signale la fin du fichier (pour un pipe, tous les
écrivains ont fermé), et -1 une erreur dont la raison est dans `errno`. Un signal peut le faire échouer avec `EINTR`, et un fd non
bloquant renvoie `EAGAIN` quand il n'y a rien à lire. Conclure « moins de n octets, donc c'est la fin » est donc faux sur un terminal
ou un pipe : la fin est signalée par 0, et seulement par 0.

`BUFFER_SIZE` fixe le nombre d'appels système. À 1, `read` est appelé pour chaque octet, ce qui est très lent, et s'il est trop grand
on remplit un gros tampon même quand une seule ligne suffit. Le vrai `getline(3)` de la libc et stdio lisent en général par blocs de
4 Ko à quelques dizaines de Ko dans un tampon interne et y découpent les lignes, et get_next_line refait en petit exactement cette
structure.

## Là où ça casse

- La mémoire. Chaque `strjoin` alloue une nouvelle chaîne et libère l'ancienne. Un `free`
  oublié, et un long fichier fuit des mégaoctets. Un oubli de remise à `NULL`, et le fichier
  suivant commence avec des déchets.
- Les tailles de buffer extrêmes. Avec `BUFFER_SIZE=1`, c'est un appel système par octet :
  lent mais correct. Avec une valeur énorme, le buffer doit être alloué sur le tas, parce qu'il ne
  tient pas sur la pile.
- La dernière ligne. Un fichier qui ne se termine pas par `\n` a quand même une dernière
  ligne, et il faut la renvoyer sans saut de ligne.
