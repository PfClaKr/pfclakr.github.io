+++
title = "Se passer de sudo 5 : une seule unité modèle systemd pour tout"
description = "La conclusion de la série : n'ouvrir qu'une porte polkit, l'action manage-units que systemd a déjà, et regrouper toutes les tâches root dans un seul script lancé par une unité modèle. L'unité, le script, la règle polkit, l'appel depuis l'HMI, les pièges de la règle, et une liste de contrôle pour retirer réellement sudo de l'image."
tags = ["security", "linux", "polkit", "systemd", "sudo"]
date = 2026-12-14T20:00:00
+++

Les deux façons de la [partie 4](/fr/posts/security/no-sudo/no-sudo-4-two-ways/) avaient chacune leur point fort. La
façon A, des règles sur les actions existantes, n'ajoute aucun code root ; la façon B, un démon root, permet de définir
l'unité de permission. Ce qu'on a retenu mélange les deux.

- La porte de décision vient de A. polkit n'ouvre qu'une seule action, que systemd possède déjà :
  `org.freedesktop.systemd1.manage-units`.
- Le code root est en un seul endroit, comme dans B. Mais pas sous forme de démon D-Bus : un script shell que
  systemd lance à chaque demande.

Chaque tâche de maintenance devient le démarrage d'une unité modèle nommée `robot-admin@<tâche>.service`. La règle
polkit dit seulement « ce groupe peut démarrer les unités qui portent ce nom », et ce qui se passe réellement est
décidé par le `case` du script que l'unité exécute.

```mermaid
flowchart LR
  T["technicien maint<br/>SSH"] -->|"systemctl start<br/>robot-admin@reboot"| SD["systemd"]
  H["service HMI"] -->|"D-Bus StartUnit"| SD
  SD -->|"manage-units ?<br/>unit, verb"| PK["polkitd<br/>60-robot-admin.rules"]
  PK -->|"autorisé"| SD
  SD -->|"lance en root"| S["/usr/libexec/robot-admin reboot"]
```

## Quatre fichiers

Tous sous `/usr` : dans la recette de l'image, modifiés seulement par les mises à jour, visibles dans le SBOM.

Le groupe. On met l'utilisateur `maint` dans un groupe `robot-admin`.

```text
# /usr/lib/sysusers.d/robot-admin.conf
g robot-admin -
m maint robot-admin
```

L'unité modèle. Le nom d'instance après `@` arrive au script sous la forme `%i`.

```ini
# /usr/lib/systemd/system/robot-admin@.service
[Unit]
Description=Robot admin operation: %i

[Service]
Type=oneshot
ExecStart=/usr/libexec/robot-admin %i
TimeoutStartSec=15min
PrivateTmp=yes
ProtectHome=yes
```

Le script. La seule entrée pour toutes les tâches de maintenance faites en root. Les tâches inconnues sont
refusées.

```sh
#!/bin/sh
# /usr/libexec/robot-admin
set -eu

case "${1:-}" in
  restart-hmi)
    systemctl restart hmi.service
    ;;
  reboot)
    systemctl --no-block reboot
    ;;
  collect-logs)
    out="/data/export/logs-$(date +%Y%m%d-%H%M%S).tar.zst"
    journalctl --since "2 days ago" -o export > /run/robot-admin-journal
    tar --zstd -cf "$out" /run/robot-admin-journal /var/lib/systemd/coredump
    rm -f /run/robot-admin-journal
    chgrp robot-admin "$out"
    chmod 0640 "$out"
    ;;
  install-update)
    rauc install /data/update/incoming.raucb
    ;;
  *)
    echo "robot-admin: unknown operation '${1:-}'" >&2
    exit 2
    ;;
esac
```

L'installation de mise à jour ne prend que le bundle placé à un chemin fixe. Le technicien peut y déposer un fichier,
mais RAUC vérifie la signature ([article sur RAUC](/fr/posts/architecture/os/ota-update/rauc/)), donc pas n'importe
quel bundle n'est installé. Le redémarrage est en `--no-block` : il met la demande en file et laisse le script se
terminer. L'arrêt du système arrête aussi cette unité, le script n'a donc aucune raison de l'attendre.

La règle polkit.

```js
// /usr/share/polkit-1/rules.d/60-robot-admin.rules
polkit.addRule(function (action, subject) {
    if (action.id != "org.freedesktop.systemd1.manage-units") {
        return polkit.Result.NOT_HANDLED;
    }
    if (!subject.isInGroup("robot-admin") && subject.user != "hmi") {
        return polkit.Result.NOT_HANDLED;
    }
    var unit = action.lookup("unit");
    var verb = action.lookup("verb");
    if (verb == "start" && /^robot-admin@[a-z0-9-]+\.service$/.test(unit)) {
        polkit.log("robot-admin: " + subject.user + " started " + unit);
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

## Utilisation

Un technicien connecté en SSH fait ceci :

```sh
systemctl start robot-admin@restart-hmi.service
systemctl start robot-admin@collect-logs.service
journalctl -u 'robot-admin@*' -n 20          # voir les résultats (groupe systemd-journal)
```

`start` sur une unité `Type=oneshot` attend la fin du script, et si le script échoue, `systemctl` remonte l'échec. La
sortie du script va dans le journal, pas dans le terminal de l'appelant : on lit les résultats avec `journalctl`.

L'HMI n'a même pas besoin de lancer `systemctl`. Il est déjà sur le bus système, il demande donc directement à
systemd :

```sh
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
    org.freedesktop.systemd1.Manager StartUnit ss \
    robot-admin@reboot.service replace
```

La sandbox de la partie 9 (`NoNewPrivileges=yes`, `ProtectSystem=strict`, `CapabilityBoundingSet=` vide) reste
exactement la même. L'HMI ne gagne aucun privilège ; il envoie seulement un message sur le bus.

Si la règle autorise l'HMI par son nom d'utilisateur plutôt que par un groupe, c'est pour une raison. L'HMI tourne avec
`DynamicUser=yes`, il n'y a donc pas d'utilisateur fixe à inscrire dans `/etc/group`, et comme on l'a vu dans la
[partie 3](/fr/posts/security/no-sudo/no-sudo-3-polkit/#les-règles-changer-les-valeurs-par-défaut), polkit regarde les
groupes de la base des utilisateurs, pas les groupes supplémentaires du processus. Ajouter
`SupplementaryGroups=robot-admin` serait invisible pour polkit. `nss-systemd` résout l'utilisateur dynamique sous le
nom de l'unité (`hmi`), donc comparer le nom est l'option fiable.

## Ce que systemd apporte gratuitement

Avec une unité au lieu d'un démon, systemd fait déjà ce que le démon de la partie 4 devait gérer lui-même.

| Un démon devrait | Avec une unité modèle |
|---|---|
| Identifier l'appelant, appeler polkit | systemd le fait en recevant `StartUnit` |
| Éviter de lancer deux fois la même tâche en même temps | `start` sur une unité en cours rejoint le job existant |
| Gérer un délai maximal | `TimeoutStartSec=` |
| Journaliser | Par unité, dans le journal, avec début, fin et code de sortie |
| Se mettre en sandbox | Options de l'unité. Pour des différences par tâche, un drop-in d'instance comme `robot-admin@collect-logs.service.d/` |
| Tourner en permanence en root | Pas du tout. Il ne tourne que sur demande |

Le nouveau code root tient en un `case`. C'est le seul endroit à relire, et le seul où ajouter une tâche.

## Les pièges de la règle

La règle est courte, mais chaque caractère a sa raison d'être.

- Le `^` et le `$` de la regex. Sans eux, des noms comme `xrobot-admin@a.service` ou `robot-admin@a.service.d`
  correspondent aussi.
- Les caractères d'instance `[a-z0-9-]`. Le script n'a jamais à se soucier de l'échappement des noms d'unités
  (`\x2d` et compagnie). C'est aussi pourquoi il utilise `%i` et non `%I` : `%I` retransforme `-` en `/`.
- Seulement `verb == "start"`. Pas de `stop`, `kill`, `set-property` ni d'autres verbes.
- Les unités transitoires. Une demande de création d'unité transitoire avec `systemd-run` arrive par la même action
  `manage-units`. Un utilisateur ne doit pas pouvoir nommer une unité transitoire `robot-admin@x.service` pour lancer
  sa propre commande en root. systemd 252, dans Debian 12, ne joint aucun detail `unit` à cette demande : la regex teste
  `"undefined"` et ne correspond pas. À partir de systemd 257 (Debian 13), les unités transitoires portent aussi `unit`
  et `verb = "start"` et pourraient correspondre à la règle, mais systemd les arrête plus tôt : il refuse de créer une
  unité transitoire sous un nom qui a déjà un fichier d'unité, et pour `robot-admin@x.service`, ce fichier est le
  modèle `robot-admin@.service`. Le modèle fait en quelque sorte partie de la règle ; ce chemin reste donc dans les
  tests.
- La permission s'arrête au démarrage. Même après la règle, un nom de tâche inconnu est refusé par le script avec
  `exit 2`. La décision a deux couches.

```sh
# en tant que maint
systemctl start robot-admin@restart-hmi.service   # fonctionne
systemctl restart ssh.service                     # refusé : aucune règle ne répond, aucun administrateur
systemctl start robot-admin@shell.service         # polkit autorise, le script refuse, l'unité échoue
systemd-run --unit=robot-admin@x.service /bin/sh  # refusé : le nom a un modèle
```

## Où vivent les fichiers de règles, et dans quel ordre

polkitd lit deux répertoires, `/etc/polkit-1/rules.d` et `/usr/share/polkit-1/rules.d`, et range leurs fichiers par nom, quel que
soit le répertoire. Un fichier présent sous le même nom aux deux endroits est pris dans `/etc`. Pour chaque requête, les règles
s'exécutent dans cet ordre et la première qui renvoie un résultat décide : le nombre en tête du nom de fichier est donc sa priorité.

Placer la règle sous `/usr/share` sur ce robot tient à cet ordre. `/usr` fait partie du slot en lecture seule, il ne change qu'avec
une mise à jour et revient en arrière avec elle. `/etc`, au contraire, est un overlay où un fichier écrit une fois survit aux mises
à jour, et une règle au numéro plus petit déposée dans `/etc/polkit-1/rules.d` passerait avant celle du fabricant. Seul root peut y
écrire, ce n'est donc pas un risque direct, mais vérifier lors des inspections régulières qu'aucun fichier absent de l'image n'est apparu dans
`/etc/polkit-1/rules.d` permet de repérer vite une exception laissée à la main. C'est le même raisonnement que garder les réglages dans `/usr` plutôt que
`/etc` dans l'[article sur l'ANSSI](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/).

## Ce qu'on a abandonné

- Les arguments. Un nom d'instance est une courte chaîne, donc les tâches qui prennent une valeur (régler le fuseau
  horaire, par exemple) doivent devenir des variantes prédéfinies, ou lire une valeur à un emplacement fixe que le
  script valide. Si beaucoup de tâches en ont besoin, le démon de la partie 4 devient la bonne réponse.
- L'identité de l'appelant. Le script ne sait pas qui l'a lancé. Le `polkit.log()` de la règle enregistre
  l'utilisateur et l'unité dans le journal de polkitd, et le résultat est dans le journal de l'unité ; on les relie par
  l'heure.
- Le shell root improvisé. Les techniciens ne peuvent plus en obtenir. Quand une situation sur le terrain exige
  root, on la lit comme une tâche manquante dans le script, on ajoute un `case`, et on le livre dans la mise à jour
  suivante.

Le `run0` de systemd 256 étend la même idée à des commandes arbitraires : pas de setuid, une unité transitoire demandée
à systemd, polkit pour la décision. Mais Debian 12 a systemd 252 et, surtout, ce dont ce robot a besoin, ce n'est pas
« n'importe quelle commande en root » mais quatre tâches précises.

## Retirer sudo

Enfin, ce qui sort réellement dans la recette de l'image :

```sh
apt-get purge -y sudo
dpkg -s pkexec >/dev/null 2>&1 && apt-get purge -y pkexec   # ne garder que polkitd
gpasswd -d maint sudo || true      # le groupe sudo est l'administrateur polkit (partie 3)
passwd -l root                     # fermer aussi la voie su
find / -xdev -perm -4000 -type f   # binaires setuid restants
```

Avec le groupe `sudo` vide, les administrateurs que désigne le `50-default.rules` de Debian ne sont personne, et tout
`auth_admin` qu'aucune règle n'autorise devient un refus. Le compte root étant verrouillé, `su` peut rester présent mais
ne sert à rien. Gardez la sortie du dernier `find` dans la documentation : la liste des binaires setuid restant sur le
robot, avec la raison de chacun, est une bonne preuve pour la « limitation des surfaces d'attaque » de la
[partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) de la série sur les robots.

## En résumé

- sudo est un programme setuid qui transforme son appelant en root. Même avec de bonnes règles, il porte
  l'environnement de l'appelant et ses propres bugs, et il est inutilisable depuis un service en sandbox.
- D-Bus transmet l'identité de l'appelant depuis le noyau, et polkit répond par des règles aux questions que posent les
  services.
- Les règles sur les actions existantes ne demandent aucun code mais restent limitées à la taille des questions des
  autres ; un démon root définit les questions mais oblige à assumer son code.
- Entre les deux : la porte polkit est l'unique action `manage-units` de systemd, et le code root est un seul script
  lancé par une unité modèle. sudo, pkexec et le groupe `sudo` ont quitté l'image.
