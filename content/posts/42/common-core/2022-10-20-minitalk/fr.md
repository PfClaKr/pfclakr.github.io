+++
title = "minitalk : envoyer du texte un signal à la fois"
description = "Un client et un serveur qui ne communiquent qu'avec SIGUSR1 et SIGUSR2 : coder les octets en bits, pourquoi des signaux se perdent, et l'accusé de réception qui règle le problème."
tags = ["42", "c", "unix"]
+++

minitalk, c'est un petit couple client/serveur avec une contrainte : le client ne peut parler au
serveur qu'avec deux signaux, `SIGUSR1` et `SIGUSR2`. Pas de pipe, pas de socket, pas de fichier. Le
serveur affiche son PID, et `./client <pid> "hello"` doit lui faire afficher `hello`
([source](https://github.com/PfClaKr/Ecole42Paris_Minitalk)).

Deux signaux, deux symboles : le message part donc en bits, `SIGUSR1` pour 0, `SIGUSR2` pour 1, huit
signaux par octet, bit de poids fort en premier.

## Le serveur : reconstruire les octets

Le handler pousse chaque bit reçu dans un accumulateur et écrit un octet tous les huit signaux. L'état
doit être `static`, parce qu'un handler de signal n'a pas d'autre endroit où le garder entre deux
appels.

```c
static void bit_to_str(int sig, siginfo_t *info, void *context)
{
    static int data;
    static int cnt;

    cnt++;
    data <<= 1;
    if (sig == SIGUSR2)
        data += 1;
    if (cnt == 8)
    {
        write(1, &data, 1);
        data = 0;
        cnt = 0;
    }
    kill(info->si_pid, SIGUSR1);   // accusé de réception : « reçu, envoie le bit suivant »
}
```

Il est installé avec `sigaction` et `SA_SIGINFO` plutôt qu'avec `signal()`, parce que c'est le seul
moyen de savoir qui a envoyé le signal (`info->si_pid`), et le serveur en a besoin pour répondre.

## Pourquoi des signaux se perdent

Le client naïf enchaîne huit `kill()` par octet le plus vite possible. Ça marche pour « hello », puis
ça brouille un long message. La raison : les signaux standards ne sont pas mis en file. Tant
qu'un signal est en attente, renvoyer le même est fusionné en une seule livraison. Si le client envoie
deux `SIGUSR1` avant que le serveur ait exécuté son handler une fois, le serveur voit un seul 0 au lieu
de deux, et tous les octets suivants sont décalés.

Un `usleep(100)` entre les bits masque le problème sur une machine au repos et échoue sous charge. La
vraie solution, c'est d'arrêter de deviner :

```mermaid
sequenceDiagram
    participant C as client
    participant S as serveur
    C->>S: SIGUSR2 (bit 1)
    S-->>C: SIGUSR1 (ack)
    C->>S: SIGUSR1 (bit 0)
    S-->>C: SIGUSR1 (ack)
    Note over C,S: un seul bit en vol à la fois
```

## Le client : attendre l'accusé de réception

Le client envoie un bit, puis attend que l'accusé de réception du serveur lève un drapeau :

```c
while (cnt >= 0)
{
    if ((ch >> cnt & 1) == 0)
        kill(pid, SIGUSR1);
    else
        kill(pid, SIGUSR2);
    while (g_cnt == 0)      // mis à 1 par le handler de SIGUSR1
        usleep(1);
    g_cnt = 0;
    cnt--;
}
```

Avec un seul bit en vol, rien ne peut être fusionné. Avant le message, le client envoie aussi huit
bits à zéro en guise de poignée de main : si `kill()` échoue ou qu'aucun accusé ne revient, le PID est
mauvais et il s'arrête là.

## Signaux standard et signaux temps réel

Les signaux standard comme `SIGUSR1` ne s'accumulent pas parce que le noyau ne garde qu'un seul bit « en attente » par signal. Si le
même signal arrive deux fois avant d'être traité, le bit est déjà levé et le second disparaît tout simplement.

POSIX prévoit aussi des signaux temps réel, qui n'ont pas ce problème. Sous Linux ils vont de `SIGRTMIN` à `SIGRTMAX`, et ils diffèrent
des signaux standard sur trois points.

| | Signaux standard | Signaux temps réel |
|---|---|---|
| Même signal envoyé plusieurs fois | Fusionné en un seul | Mis en file, un par envoi |
| Ordre | Non spécifié | Le plus petit numéro d'abord, et pour un même numéro l'ordre d'envoi |
| Transporter une valeur | Impossible | `sigqueue` envoie un entier ou un pointeur avec le signal |

Avec les signaux temps réel et `sigqueue`, un octet entier pourrait donc voyager comme valeur d'un seul signal au lieu d'un bit à la
fois. La file est cependant bornée par une limite par utilisateur (`ulimit -i`, `RLIMIT_SIGPENDING`), donc elle ne grandit pas sans
fin, et au-delà `sigqueue` échoue avec `EAGAIN`. Dans tous les cas, les signaux servent à dire « il s'est passé quelque chose », et
pour déplacer beaucoup de données, les pipes et les sockets sont le bon outil.

## Ce que je changerais aujourd'hui

- Le drapeau partagé avec le handler devrait être un `volatile sig_atomic_t`, pas un simple `int`.
  Sans `volatile`, le compilateur peut sortir la lecture de la boucle et tourner à l'infini.
- `write()` et `kill()` sont async-signal-safe ; `printf` et `malloc` ne le sont pas. C'est parce
  que le handler se limite à ces deux appels qu'il est correct, et ça mérite d'être écrit en
  commentaire.
