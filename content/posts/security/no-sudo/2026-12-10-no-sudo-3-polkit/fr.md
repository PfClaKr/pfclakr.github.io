+++
title = "Se passer de sudo 3 : polkit, « cet appelant a-t-il le droit ? »"
description = "polkit, à qui les services D-Bus confient leurs décisions d'autorisation : les rôles du service, de l'appelant, de polkitd et de l'agent d'authentification, les actions et leurs valeurs par défaut, les règles JavaScript, ce qui a changé dans Debian 12 (.pkla, pkexec séparé, le groupe sudo comme administrateur polkit), et l'historique de sécurité de polkit lui-même."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-10T20:00:00
+++

La [partie 2](/fr/posts/security/no-sudo/no-sudo-2-dbus/) s'est terminée sur un D-Bus qui transmet l'identité de
l'appelant de façon fiable, mais qui ne sait ni décider selon les arguments ni dire « autorisé si vous entrez un mot de
passe ». polkit est l'endroit où ces décisions sont regroupées, pour que chaque service n'ait pas à écrire les siennes.

## Les acteurs

```mermaid
sequenceDiagram
  participant C as Client<br/>systemctl, uid 1001
  participant S as Service<br/>systemd (root)
  participant P as polkitd
  participant A as Agent d'auth.
  C->>S: RestartUnit("hmi.service")
  S->>P: CheckAuthorization(subject=:1.42,<br/>action=manage-units, details)
  P->>P: règles, sinon valeurs par défaut
  opt résultat auth_admin, etc.
    P->>A: demande un mot de passe à cette personne
    A-->>P: résultat de l'authentification
  end
  P-->>S: autorisé / refusé
  S-->>C: résultat ou « Access denied »
```

| Rôle | Qui | Fait |
|---|---|---|
| Mécanisme | Un service qui tourne en root (systemd, logind, timedated…) | Le vrai travail. Interroge polkit avant |
| Sujet | Le processus appelant | Désigné en général par son nom unique D-Bus (`system-bus-name`) |
| Autorité | `polkitd` (`org.freedesktop.PolicyKit1` sur le bus système) | Décide, à partir des actions et des règles |
| Agent d'authentification | Une fenêtre de mot de passe, `pkttyagent` | Demande à un humain quand la décision est « authentification requise » |

Le point clé : polkit n'exécute rien. Il répond à une question ; le service fait le travail dans son propre
processus. Il compte aussi que le service désigne le sujet par son nom de bus plutôt que par son PID. Un PID est
réutilisé après la fin d'un processus, et l'ancienne façon dont `pkcheck --process` désignait un sujet par PID et heure
de démarrage avait une situation de concurrence (CVE-2013-4288). Un nom unique de bus désigne le même pair jusqu'à sa
déconnexion.

## Les actions : ce qui est demandé

Un service déclare à l'avance les questions qu'il posera sous forme d'actions, dans des fichiers XML sous
`/usr/share/polkit-1/actions/`. Réduite, la partie gestion des unités du fichier de systemd donne :

```xml
<action id="org.freedesktop.systemd1.manage-units">
  <description>Manage system services or other units</description>
  <defaults>
    <allow_any>auth_admin</allow_any>
    <allow_inactive>auth_admin</allow_inactive>
    <allow_active>auth_admin_keep</allow_active>
  </defaults>
</action>
```

`pkaction` liste les actions installées et leurs valeurs par défaut :

```sh
pkaction | grep systemd1
pkaction --verbose --action-id org.freedesktop.login1.reboot
```

Les valeurs par défaut sont fixées séparément pour trois situations du sujet :

| Situation | Sens |
|---|---|
| `allow_active` | Une session active sur un poste (seat) local. Quelqu'un connecté devant l'écran |
| `allow_inactive` | Locale, mais pas la session active |
| `allow_any` | Tout le reste. **Les sessions SSH et les services système tombent ici** |

Les valeurs sont `no`, `yes`, `auth_self` (son propre mot de passe), `auth_admin` (le mot de passe d'un
administrateur), et des variantes `_keep` qui ne redemandent pas pendant un moment. Le `reboot` de logind vaut `yes`
pour une session locale active et `auth_admin_keep` sinon : la personne devant le portable redémarre directement,
celle qui arrive en SSH doit fournir un mot de passe administrateur.

Un service peut joindre des details à sa question. Quand systemd demande pour une opération sur une unité, il
ajoute `unit` (le nom de l'unité) et `verb` (`start`, `stop`, `restart`…). Le « décider selon les arguments » que la
politique du bus ne permettait pas dans la partie 2 devient possible ici.

## Les règles : changer les valeurs par défaut

Les valeurs par défaut se changent avec des règles, des fichiers JavaScript lus dans `/usr/share/polkit-1/rules.d/`
et dans `/etc/polkit-1/rules.d/`. Les fichiers des deux répertoires sont exécutés ensemble dans l'ordre de leur nom ; à
nom égal, celui de `/etc` l'emporte.

```js
// /usr/share/polkit-1/rules.d/60-example.rules
polkit.addRule(function (action, subject) {
    if (action.id == "org.freedesktop.login1.reboot" &&
        subject.isInGroup("maint")) {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

- Les fonctions enregistrées avec `polkit.addRule` sont appelées tour à tour, et la première qui renvoie autre chose
  que `NOT_HANDLED` décide. Si aucune ne répond, la valeur par défaut de l'action s'applique.
- `action.id` est le nom de l'action ; `action.lookup("unit")` lit les details joints par le service.
- `subject` a des propriétés comme `user`, `groups`, `pid`, `local`, `active`, `session`, et `isInGroup()`.
- `polkit.log()` écrit une ligne dans le log de polkitd (le journal).

`subject.groups` n'est pas la liste des groupes supplémentaires réels du processus, mais les groupes de
l'utilisateur dans la base des utilisateurs. Un groupe ajouté à un service systemd avec `SupplementaryGroups=` est
invisible pour polkit. On y revient dans la partie 5.

## Points d'attention sous Debian 12

Debian est longtemps restée sur polkit 0.105, qui utilisait des fichiers `.pkla` au format INI au lieu de règles
JavaScript. Le passage à polkit 122 dans Debian 12 (bookworm) a changé plusieurs choses.

- Les règles sont des `.rules`. Les anciens `.pkla` ne sont lus que si le paquet `polkitd-pkla` est installé. De
  vieux exemples trouvés sur internet, copiés tels quels, ne font silencieusement rien.
- `pkexec` est un paquet séparé. On peut installer `polkitd` et laisser `pkexec` de côté. L'historique de sécurité
  plus bas montre pourquoi c'est bienvenu.
- Le groupe `sudo` est l'administrateur polkit. Debian modifie `/usr/share/polkit-1/rules.d/50-default.rules` ainsi
  (en amont, c'est `unix-user:0`, c'est-à-dire root) :

  ```js
  polkit.addAdminRule(function (action, subject) {
      return ["unix-group:sudo"];
  });
  ```

  Cette règle décide qui est « l'administrateur » de `auth_admin`. Même une fois le paquet sudo supprimé, un compte
  resté dans le groupe `sudo` peut passer les actions `auth_admin` avec son propre mot de passe. Retirer sudo, c'est
  aussi nettoyer les appartenances au groupe.

## Vérifier une décision soi-même

Une fois une règle écrite, il faut vérifier que les décisions la suivent vraiment, et quelques outils évitent d'appeler chaque
service à la main.

```sh
pkaction --verbose --action-id org.freedesktop.systemd1.manage-units   # valeurs par défaut et description de l'action
pkcheck --action-id org.freedesktop.systemd1.manage-units --process $$ ; echo $?
journalctl -u polkit -f                                               # erreurs de chargement des règles et sortie de polkit.log()
```

`pkcheck` demande à polkitd si le processus indiqué (ici le shell courant) peut obtenir l'action et répond par son code de sortie :
0 veut dire autorisé, toute autre valeur veut dire refusé ou authentification requise. Il n'envoie pas les détails qu'un service
ajoute (`unit`, `verb`, etc.), donc les règles qui regardent ces détails ne se vérifient qu'en passant par le vrai service.

Les fichiers de règles sont du JavaScript : une erreur de syntaxe fait ignorer tout le fichier, et polkitd consigne l'erreur dans
le journal. Après avoir changé une règle, mieux vaut prendre l'habitude de vérifier dans `journalctl -u polkit` que le fichier a été
relu sans erreur.

## Quand il n'y a pas d'agent d'authentification

Sur un résultat `auth_*`, polkitd demande à l'agent enregistré pour la session du sujet de réclamer un mot de passe.
Sur un bureau, une fenêtre s'ouvre ; dans un terminal, des programmes comme `systemctl` peuvent lancer `pkttyagent`
eux-mêmes. Sans agent, le résultat est un refus, et `systemctl` affiche « Interactive authentication required ».

Sur un robot, c'est justement ce qu'on veut. Personne n'est là pour taper un mot de passe pour le service HMI, et on ne
veut pas non plus distribuer un mot de passe administrateur commun aux techniciens. Les règles de cette série ne
renvoient donc que `YES` ou `NOT_HANDLED`, et il n'y a aucun administrateur. Ce qu'aucune règle n'autorise retombe
sur le `auth_admin` par défaut et, faute d'administrateur pour s'authentifier, est refusé.

## L'historique de sécurité de polkit

polkit est lui aussi du code root, et il a connu des incidents.

| CVE | Quoi |
|---|---|
| CVE-2021-3560 | Si l'appelant se déconnectait pendant que polkitd attendait une réponse, l'échec de la recherche d'identité était traité comme UID 0. Des utilisateurs locaux pouvaient faire passer des opérations D-Bus de niveau root (polkit 0.113 et suivants) |
| CVE-2021-4034 (PwnKit) | `pkexec` gérait mal un `argv` vide, ce qui permettait d'injecter des variables d'environnement. Toutes les versions depuis 2009, root pour tout utilisateur local |

La seconde est du même ordre que sudo dans la partie 1. `pkexec` est un sudo setuid qui s'appuie sur polkit pour
décider, avec la même faiblesse : un programme root qui démarre dans l'environnement de son appelant. Cette série
utilise la capacité de décision de polkit, pas `pkexec`, donc `pkexec` quitte l'image avec sudo.

La première est un coût inévitable. polkitd et le bus forment un cœur commun par lequel passent toutes les décisions,
et un bug à cet endroit touche tous les services au-dessus. En contrepartie, toutes les distributions utilisent ce
cœur et le corrigent ensemble. Pour un robot qui peut recevoir des mises à jour
([partie 10](/fr/posts/security/robotics/robot-sec-10-update-chain/)), c'est une meilleure position qu'un code de
décision écrit seul.

## En résumé

- D-Bus dit de façon fiable *qui*, polkit répond à *cette personne a-t-elle le droit*, et le service fait le travail.
- Les services définissent les questions par des actions et des details ; les règles changent les réponses.
- Une règle ne peut décider que sur ce que le service a transmis dans ses details.

Cette dernière ligne est la bifurcation de la partie suivante : écrire des règles pour les actions des services
existants, ou construire un service qui pose exactement la question voulue.

Suite : [partie 4](/fr/posts/security/no-sudo/no-sudo-4-two-ways/), deux façons.
