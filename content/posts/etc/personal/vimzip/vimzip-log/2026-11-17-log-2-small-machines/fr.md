+++
title = "Journal de vimzip 2 : petites machines et gros fichiers"
description = "Lire le quota CPU et la limite mémoire d'un conteneur pour décider de la quantité de travail en arrière-plan, un cache qui se nettoie seul, et ce qui empêche une ligne JSON de 6 Mo, un gros commit ou une flèche maintenue de geler l'éditeur."
tags = ["vim", "linux", "tools"]
date = 2026-11-17T10:00:00
+++

Tout l'intérêt de [vimzip](/fr/posts/etc/personal/vimzip/vimzip/), c'est de tourner sur des machines qui ne sont pas
les miennes, et elles sont souvent petites : un runner de CI, un conteneur avec un demi-CPU, une VM
avec 1 Go de RAM. vimzip fait beaucoup de choses en arrière-plan, il doit donc savoir de combien de place
il dispose. Cette partie traite de ça, et des garde-fous pour les gros fichiers et les gros projets.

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
pas tous les cœurs de l'hôte. Et sous 2 CPU ou 1 Go libre, vimzip passe en mode léger : le blame de
ligne démarre éteint (`Space gb` l'allume), les fichiers sont vérifiés à l'enregistrement plutôt qu'aussi
à l'ouverture, les marques git se rafraîchissent moins souvent, la liste de mots de complétion se construit
à la première utilisation, clangd tourne sans son index d'arrière-plan, et sous 1 Go libre les serveurs de
langage démarrent éteints. `:VimzipInfo` montre ce qu'il a trouvé et choisi, et `g:vimzip_lite = 1` (ou `0`)
force le choix.

![:VimzipInfo sur une machine à 4 CPU : mode complet, threads de rg, serveurs de langage, taille du cache](info.webp)

### Où est mon cgroup ?

Pour lire `cpu.max` comme plus haut, il faut d'abord le chemin du cgroup auquel appartient le processus, et `/proc/self/cgroup` le
donne. Avec cgroup v2, c'est une seule ligne comme `0::/user.slice/user-1000.slice/session-3.scope`, et ce chemin se place sous
`/sys/fs/cgroup`. Dans un conteneur, l'espace de noms cgroup fait en général apparaître le chemin comme `0::/`, et c'est alors
`/sys/fs/cgroup` lui-même qui est votre cgroup.

| Fichier (v2) | Contenu | Sans limite |
|---|---|---|
| `cpu.max` | `quota période`, en microsecondes | `max 100000` |
| `memory.max` | Limite mémoire, en octets | `max` |
| `memory.current` | Mémoire utilisée en ce moment | |
| `cpuset.cpus.effective` | Les numéros de CPU disponibles | |

En v1, chaque contrôleur a sa propre hiérarchie, donc `/proc/self/cgroup` affiche plusieurs lignes, et l'absence de limite n'apparaît
pas comme `max` mais comme un nombre énorme, par exemple `9223372036854771712`. La comparaison avec `1.0e15` dans le code plus haut
écarte ce cas. Les outils qui comptent les CPU ne comptent pas non plus la même chose : `nproc` et `sched_getaffinity` comptent les CPU
sur lesquels le processus peut tourner, mais la prise en compte d'un quota dépend de l'outil et de sa version.

## Un cache qui se nettoie seul

L'historique d'annulation, les sessions, les tags et les listes de mots vivent tous dans
`~/.cache/vimzip`, et sur une machine utilisée pendant des mois ce dossier ne ferait que grossir. vimzip
le nettoie au plus une fois par jour. Les tags et les listes de mots, qu'on peut reconstruire, partent
après 90 jours sans usage. L'historique d'annulation et les sessions partent après un an, ou un mois quand
leur fichier ou leur dossier n'existe plus. Les chemins trop longs pour un nom de fichier sont rangés sous
un hash, impossible à relier à leur fichier : ceux-là ne font que vieillir.

## Gros fichiers, gros projets

Certaines choses ne sont lentes que sur de vrais projets, alors vimzip les surveille :

- Une ligne de 6 Mo. Dans les fichiers minifiés ou générés (une ligne de JSON, un `.js` empaqueté), le
  retour à la ligne par mots et la recherche de la parenthèse correspondante parcourraient toute la ligne à
  chaque affichage, et chaque touche prendrait des secondes. vimzip coupe les deux dans ces fichiers.
- Beaucoup de symboles. Le plan demande à ctags les symboles du fichier, et un fichier qui en compte
  des milliers prend des secondes à chaque fois. Le plan en montre 1 000 au plus, et aucun pour les
  fichiers de plus de 3 Mo, que ctags met déjà des secondes à lire.
- Rouvrir une grosse session. Au démarrage, gitgutter fait le diff de chaque buffer listé, y compris
  les fichiers d'une session restaurée qui ne sont pas encore chargés. Ceux-là se lisent vides, donc chaque
  diff couvrirait tout le fichier, et 30 gros fichiers bloqueraient vim 4 secondes. vimzip ne compare que
  les visibles, et les autres quand ils s'affichent.
- Un gros commit. `git show --stat` calcule le diff de chaque fichier, soit 12 secondes pour un commit
  qui importe 190 000 fichiers. La popup de commit (`Space gc`) ne liste que les premiers fichiers.
- Une flèche maintenue. À côté de l'arbre de fichiers, Vim défile d'une ligne en redessinant toute la
  fenêtre, cinq fois la sortie d'un défilement normal, et le terminal prend du retard tant que la touche
  reste enfoncée. vimzip demande si le terminal gère les marges gauche/droite, pour ne faire défiler que
  les colonnes de l'éditeur.

Ensuite : [partie 3](/fr/posts/etc/personal/vimzip/vimzip-log/log-3-lsp-images/), serveurs de langage et images.
