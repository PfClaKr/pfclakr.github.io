+++
title = "Se passer de sudo 1 : ce que fait sudoers, et où il s'arrête"
description = "Première partie d'une série sur le retrait de sudo d'un robot Linux : ce que sudo fait réellement en tant que binaire setuid, ce qu'une règle sudoers autorise et ce qu'elle ne peut pas empêcher, l'historique de sécurité d'un programme root qui tourne dans l'environnement de son appelant, et pourquoi il ne peut pas fonctionner depuis un service sous NoNewPrivileges."
tags = ["security", "linux", "sudo"]
date = 2026-12-06T20:00:00
+++

Dans la [partie 9 de la cybersécurité des robots](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/), le service
HMI est passé dans une sandbox systemd. Le robot a pourtant encore quelques opérations à faire en root : redémarrer
l'HMI, redémarrer le robot, collecter les logs, installer un bundle de mise à jour. Jusqu'ici, la réponse était de
donner `sudo` au compte du technicien.

Cette série retire `sudo` de l'image. Elle tient en cinq parties.

1. Ce que font sudo et sudoers, et pourquoi on veut s'en débarrasser (cet article)
2. [D-Bus](/fr/posts/security/no-sudo/no-sudo-2-dbus/) : le canal pour *demander* à un processus privilégié
3. [polkit](/fr/posts/security/no-sudo/no-sudo-3-polkit/) : là où se décide la réponse à cette demande
4. [Deux façons](/fr/posts/security/no-sudo/no-sudo-4-two-ways/) : des règles sur les actions polkit fournies avec le système, ou son propre démon root
5. [Le choix](/fr/posts/security/no-sudo/no-sudo-5-choice/) : ce qu'on a retenu et à quoi ça ressemble

## Ce que fait sudo

`sudo` est un exécutable setuid root.

```text
$ ls -l /usr/bin/sudo
-rwsr-xr-x 1 root root ... /usr/bin/sudo
```

À cause du `s` dans les droits, quel que soit l'utilisateur qui le lance, le programme démarre avec l'UID effectif 0.
Ensuite, en gros :

1. Il lit et analyse `/etc/sudoers` (et ce qu'il inclut, en général `/etc/sudoers.d/`).
2. Il compare l'utilisateur appelant, l'hôte, la commande et ses arguments aux règles.
3. Si la règle le demande, il vérifie le mot de passe de l'utilisateur via PAM.
4. Il journalise l'appel dans syslog (le journal).
5. Il nettoie l'environnement, passe l'UID, le GID et les groupes supplémentaires à ceux de l'utilisateur cible
   (en général root), puis fait un `exec` de la commande.

Autrement dit, le code privilégié démarre dans un processus créé par l'appelant. C'est la racine de la plupart des
problèmes qui suivent.

## Une règle sudoers

Une règle ressemble à ceci :

```text
qui     hôte = (en tant que) tags:      commande
%maint  ALL  = (root)        NOPASSWD:  /usr/bin/systemctl restart hmi.service
```

| Champ | Sens |
|---|---|
| `%maint` | Un utilisateur, ou un groupe s'il commence par `%` |
| `ALL` | Hôte. Prévu pour partager un fichier entre plusieurs machines ; sur un robot, toujours `ALL` |
| `(root)` | Sous quel utilisateur exécuter |
| `NOPASSWD:` etc. | Tags : pas de mot de passe, `NOEXEC`, `SETENV`… |
| commande | Chemin absolu de l'exécutable et, éventuellement, ses arguments |

Les règles du robot étaient courtes au départ : redémarrer l'HMI, `reboot`, un script de collecte de logs,
`rauc install`. Le problème, c'est qu'une règle courte n'est pas forcément une petite permission.

## Modifier sudoers sans risque

Avant les limites, voici les bases à connaître si l'on garde sudo. Une seule erreur de syntaxe dans sudoers et sudo refuse de
s'exécuter du tout, donc une mauvaise modification sur un appareil distant peut couper d'un coup l'accès administrateur.

- Modifier avec `visudo` : il vérifie la syntaxe avant d'enregistrer, et `visudo -c -f /etc/sudoers.d/maint` vérifie un seul
  fichier. Si un script de construction d'image génère des fichiers sudoers, mettre cette vérification dans la construction est le
  choix prudent.
- Les noms de fichiers dans `/etc/sudoers.d` : un fichier dont le nom contient un `.` ou se termine par `~` est ignoré sans
  avertissement. Créer `maint.conf` puis chercher longtemps pourquoi la règle ne fait rien est un classique.
- Vérifier ses propres droits : `sudo -l` liste ce que l'utilisateur courant peut exécuter. C'est la première commande à lancer
  après avoir changé une règle.
- Les Defaults qui vont avec : `secure_path` fige le `PATH` des commandes lancées par sudo, `use_pty` exécute la commande sur son
  propre pseudo-terminal pour qu'un processus resté en arrière-plan ne puisse pas écrire dans le terminal de l'utilisateur, et
  `logfile` enregistre l'utilisation de sudo dans un fichier à part.

Même avec tout cela en place, certains problèmes demeurent : ce sont les quatre limites qui suivent.

## Limite 1 : les règles autorisent des exécutables et des arguments, pas des tâches

Tout ce que sudoers voit, c'est un chemin et une chaîne d'arguments. Il ne sait pas ce que ce programme peut faire en
root.

- Les jokers dans les arguments. Le manuel de sudoers donne l'exemple : `/bin/cat /var/log/messages*` correspond
  aussi à `cat /var/log/messages /etc/shadow`, parce que `*` accepte n'importe quoi, espaces compris.
- Les programmes qui permettent de sortir vers un shell. `less`, `vi`, `find`, `tar`, `awk` et bien d'autres
  peuvent lancer d'autres commandes ou écrire n'importe quel fichier. [GTFOBins](https://gtfobins.github.io/) recense
  ces évasions programme par programme. Donner `sudo less` « juste pour lire les logs », c'est donner un shell root.
- Sans arguments, tous les arguments. Une règle comme `/usr/bin/systemctl` sans arguments les autorise tous.

Le tag `NOEXEC` empêche le programme autorisé d'en lancer d'autres, mais pas d'agir lui-même en root (un éditeur qui
enregistre le fichier qu'il veut). C'est pourquoi le guide de l'ANSSI consacre plusieurs recommandations à sudo :
préciser les arguments, ne pas utiliser de négation (`!`), éditer les fichiers avec `sudoedit`. On peut utiliser sudo
de façon stricte, mais toute la rigueur repose sur celui qui écrit les règles.

## Limite 2 : un programme root dans l'environnement de l'appelant

Dès son lancement, un programme setuid reçoit beaucoup d'entrées choisies par l'attaquant : arguments, variables
d'environnement, descripteurs de fichiers ouverts, limites de ressources, signaux, terminal, répertoire courant. sudo
doit se méfier de tout cela en analysant un fichier de configuration complexe en root. L'historique de sécurité de sudo
porte donc surtout sur sudo lui-même, pas sur des règles mal écrites.

| CVE | Quoi |
|---|---|
| CVE-2019-14287 | Avec une règle qui exclut root, comme `(ALL, !root)`, `sudo -u#-1` s'exécutait en UID 0 |
| CVE-2021-3156 (Baron Samedit) | Débordement de tas dans le traitement des arguments. Des utilisateurs *absents* de sudoers pouvaient obtenir root |
| CVE-2023-22809 | `sudoedit` acceptait des noms de fichiers supplémentaires cachés dans `EDITOR` et variables voisines, et permettait d'éditer des fichiers non autorisés |

La deuxième est la plus importante. Aussi étroit que soit le fichier sudoers, le simple fait que sudo soit installé
était une surface d'attaque ouverte à tous les utilisateurs locaux du robot. Sans sudo dans l'image, toute cette classe
de bugs ne concerne plus le robot.

## Limite 3 : inutilisable depuis un service en sandbox

Dans la partie 9, le service HMI a reçu `NoNewPrivileges=yes`. Un processus avec ce drapeau, et tous ses enfants, ne
peut jamais gagner de privilèges par `exec`. Le noyau ignore le bit setuid : si l'HMI lance `sudo reboot`, sudo ne
devient pas root et échoue.

Ce n'est pas un bug, c'est le but : le drapeau est là pour qu'un attaquant qui prend l'HMI ne puisse pas monter en
privilèges par un programme setuid. Mais cela veut dire que le bouton « Redémarrer » de l'écran HMI ne peut pas
reposer sur sudo. Le durcissement des services et sudo ne vont pas ensemble, et le travail privilégié doit passer par
un autre chemin.

## Limite 4 : les règles vivent dans `/etc`

sudo part de `/etc/sudoers` et ne lit que ce que ce fichier inclut. Des règles du fabricant dans `/etc/sudoers.d/`
tombent dans le piège décrit dans [la partie 9, à propos de `/usr`](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/) :
`/etc` est un overlay inscriptible, donc une règle modifiée une fois sur le terrain masque toutes les versions que les
mises à jour livreront ensuite. Les règles qui distribuent des privilèges sont justement les fichiers qui ne devraient
changer que par une mise à jour.

## Une autre forme : demander

Les quatre limites viennent d'une seule chose : sudo est un outil qui transforme l'appelant en root. Retournons
le problème. Un processus root tourne déjà, et l'appelant non privilégié se contente de lui demander : « redémarre
l'HMI, s'il te plaît ». Le processus qui reçoit la demande vérifie qui la fait, décide si c'est permis, et fait le
travail dans son propre environnement.

- Le code privilégié n'hérite ni des variables d'environnement ni des descripteurs de l'appelant.
- Ce qui est autorisé, c'est une « tâche » définie par le côté qui reçoit, pas un exécutable et ses arguments.
- La demande n'est qu'un message sur une socket, donc `NoNewPrivileges` n'entre pas en jeu.

Sous Linux, le canal de ces demandes est D-Bus, et l'endroit qui répond à « cet appelant a-t-il le droit ? » est
polkit. C'est d'ailleurs déjà ce qui se passe quand on lance `systemctl` sans être root.

Suite : [partie 2](/fr/posts/security/no-sudo/no-sudo-2-dbus/), D-Bus.
