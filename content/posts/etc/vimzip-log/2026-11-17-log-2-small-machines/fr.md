+++
title = "Journal de vimzip 2 : petites machines et gros fichiers (13–17 novembre)"
description = "Lire le quota CPU et la limite mémoire d'un conteneur pour décider de la quantité de travail en arrière-plan, un cache qui se nettoie seul, et les gels cachés derrière une ligne JSON de 6 Mo, un gros commit et une flèche maintenue."
tags = ["vim", "linux", "tools"]
date = 2026-11-17T10:00:00
+++

Tout l'intérêt de [vimzip](/fr/posts/etc/vimzip/), c'est de tourner sur des machines qui ne sont pas
les miennes, et elles sont souvent petites : un runner de CI, un conteneur avec un demi-CPU, une VM
avec 1 Go de RAM. Après la [partie 1](/fr/posts/etc/vimzip-log/log-1-vscode-look/), qui a ajouté
beaucoup de travail en arrière-plan, cette période a appris à vimzip à mesurer la place dont il dispose.

## Combien de CPU a « cette machine » ?

Sur l'hôte d'un conteneur, `nproc` peut répondre 64 alors que le conteneur a droit à la moitié d'un CPU.
vimzip fait le calcul en deux temps. D'abord les CPU sur lesquels ce processus peut tourner, lus dans
`Cpus_allowed_list` de `/proc/self/status`. Puis ce nombre est plafonné par le quota du cgroup :
`cpu.max` en cgroup v2, ou `cfs_quota_us / cfs_period_us` en v1. La mémoire suit la même logique :
`MemAvailable` de `/proc/meminfo`, plafonné par la limite du cgroup moins ce qu'il utilise déjà.

```vim
let quota = split(s:FirstLine(a:cg . '/cpu.max'))          " "50000 100000" = un demi-CPU
if len(quota) == 2 && quota[0] =~# '^\d\+$'
  let cpus = min([cpus, str2float(quota[0]) / str2float(quota[1])])
endif
...
if l =~# '^\d\+$' && str2float(l) < 1.0e15   " une vraie limite, pas 'max' ni le « sans limite » de la v1
  let mem = min([mem, float2nr((str2float(l) - str2float(s:FirstLine(a:cg . used))) / 1048576.0)])
```

Deux choses découlent de ces chiffres. `rg` reçoit autant de threads que de CPU utilisables par vimzip,
pas tous les cœurs de l'hôte. Et sous 2 CPU ou 1 Go libre, vimzip passe en mode **léger** : le blame de
ligne démarre éteint (`Space gb` l'allume), les fichiers sont vérifiés à l'enregistrement plutôt qu'aussi
à l'ouverture, les marques git se rafraîchissent moins souvent, la liste de mots de complétion se construit
à la première utilisation, clangd tourne sans son index d'arrière-plan, et sous 1 Go libre les serveurs de
langage démarrent éteints. `:VimzipInfo` montre ce qu'il a trouvé et choisi, et `g:vimzip_lite = 1` (ou `0`)
force le choix.

![:VimzipInfo sur une machine à 4 CPU : mode complet, threads de rg, serveurs de langage, taille du cache](info.png)

## Un cache qui se nettoie seul

L'historique d'annulation, les sessions, les tags et les listes de mots vivent tous dans
`~/.cache/vimzip`, et sur une machine utilisée pendant des mois ce dossier ne fait que grossir. Depuis le
16 novembre, vimzip le nettoie au plus une fois par jour. Les tags et les listes de mots, qu'on peut
reconstruire, partent après 90 jours sans usage. L'historique d'annulation et les sessions partent après
un an, ou un mois quand leur fichier ou leur dossier n'existe plus. Les chemins trop longs pour un nom de
fichier sont rangés sous un hash, impossible à relier à leur fichier : ceux-là ne font que vieillir.

## Les gels, un par un

Le reste de ces jours a servi à des gels qui n'apparaissent que sur de vrais projets :

- **Une ligne de 6 Mo.** Dans les fichiers minifiés ou générés (une ligne de JSON, un `.js` empaqueté),
  chaque touche prenait des secondes, parce que le retour à la ligne par mots et la recherche de la
  parenthèse correspondante parcourent toute la ligne à chaque affichage. Les deux sont désormais coupés
  dans ces fichiers.
- **Beaucoup de symboles.** Le plan demande à ctags les symboles du fichier, et un fichier qui en compte
  des milliers prenait des secondes à chaque fois. Il en montre maintenant 1 000 au plus, et aucun pour les
  fichiers de plus de 3 Mo, que ctags met déjà des secondes à lire.
- **Rouvrir une grosse session.** Au démarrage, gitgutter fait le diff de chaque buffer listé, y compris
  les fichiers d'une session restaurée qui ne sont pas encore chargés. Ceux-là se lisent vides, donc chaque
  diff couvrait tout le fichier : 30 gros fichiers gelaient vim 4 secondes. Seuls les visibles sont
  maintenant comparés, les autres quand ils s'affichent.
- **Un gros commit.** La popup de commit (`Space gc`) lançait `git show --stat`, qui calcule le diff de
  chaque fichier : 12 secondes pour un commit qui importait 190 000 fichiers. Elle ne liste plus que les
  premiers fichiers.
- **Une flèche maintenue.** À côté de l'arbre de fichiers, défiler d'une ligne redessinait toute la
  fenêtre, cinq fois la sortie d'un défilement normal, et le terminal prenait du retard tant que la touche
  restait enfoncée. vimzip demande maintenant si le terminal gère les marges gauche/droite, pour ne faire
  défiler que les colonnes de l'éditeur.

Ce dernier problème revient sous une forme bien plus grande dans la [partie 5](/fr/posts/etc/vimzip-log/log-5-pixels-keys-scroll/).
Ensuite : [partie 3](/fr/posts/etc/vimzip-log/log-3-lsp-images/), serveurs de langage et images.
