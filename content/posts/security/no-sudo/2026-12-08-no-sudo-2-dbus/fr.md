+++
title = "Se passer de sudo 2 : D-Bus, le bus comme frontière de privilèges"
description = "D-Bus, le canal par lequel des processus non privilégiés demandent du travail à des services root : bus système et bus de session, noms, objets, interfaces et méthodes, comment le bus identifie l'appelant sans possibilité de falsification, et ce que la politique du bus peut et ne peut pas décider."
tags = ["security", "linux", "dbus"]
date = 2026-12-08T20:00:00
+++

La [partie 1](/fr/posts/security/no-sudo/no-sudo-1-sudoers/) s'est terminée sur les problèmes qui viennent de ce que
sudo transforme son appelant en root. Dans la forme inverse, où l'on demande à un processus qui tourne déjà en root,
les demandes passent par D-Bus. Cet article regarde D-Bus comme une frontière de privilèges : à quoi il ressemble,
comment le côté qui reçoit reconnaît l'expéditeur, et jusqu'où le bus peut bloquer lui-même.

## Deux bus

D-Bus est un système d'IPC. Au lieu de se connecter directement les uns aux autres, les processus se connectent tous
à un relais, le bus, qui livre les messages à leur destination.

| Bus | Appartient à | Socket |
|---|---|---|
| Bus système | Tout le système. Services système comme systemd, logind, NetworkManager | `/run/dbus/system_bus_socket` |
| Bus de session | Un utilisateur connecté. Programmes de bureau entre eux | `/run/user/<uid>/bus` |

La frontière de privilèges est sur le bus système : les services tournent en root, les clients peuvent être n'importe
quel utilisateur. Il existe deux implémentations : le classique `dbus-daemon`, et `dbus-broker`, une implémentation
plus petite et plus rapide du même protocole. Debian 12 utilise `dbus-daemon` par défaut.

## Noms, objets, interfaces, méthodes

Avec la méthode de logind qu'appelle finalement `systemctl reboot` :

| Concept | Exemple | Sens |
|---|---|---|
| Nom connu | `org.freedesktop.login1` | Le nom qu'un service enregistre. Les clients l'utilisent comme destination |
| Nom unique | `:1.42` | Un nom que le bus donne à chaque connexion. Fixe jusqu'à la déconnexion, jamais réutilisé |
| Chemin d'objet | `/org/freedesktop/login1` | Un objet dans le service |
| Interface | `org.freedesktop.login1.Manager` | Un ensemble de méthodes, signaux et propriétés |
| Méthode | `Reboot(b interactive)` | Une fonction appelable. `b` est le type de l'argument (booléen) |

`busctl` permet de tout voir :

```sh
busctl list                                    # les noms sur le bus
busctl introspect org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager | grep -i reboot
```

Dans la sortie d'`introspect`, une ligne comme `.Reboot  method  b  -  -` est cette méthode. On peut aussi l'appeler :

```sh
busctl call org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager Reboot b false
```

C'est en substance ce que fait `systemctl reboot`. De même, `systemctl restart hmi.service` appelle la méthode
`RestartUnit` de `org.freedesktop.systemd1`. Lancées sans sudo, ces commandes n'ont aucun mal à *envoyer* la demande
sur le bus. L'accorder ou non, c'est au destinataire de le décider.

## Comment le destinataire connaît l'expéditeur

C'est la propriété la plus importante de D-Bus comme frontière de privilèges : les clients ne déclarent pas qui ils
sont.

1. Quand un client se connecte à la socket Unix du bus, le noyau donne au bus l'UID, le GID et le PID du pair
   (`SO_PEERCRED`). Le client ne peut pas changer ces valeurs.
2. Le bus donne à la connexion un nom unique (`:1.42`) et retient ses identifiants.
3. Quand le bus livre un message, c'est le bus qui remplit le champ de l'expéditeur. Si le client y écrit un autre
   nom, il est écrasé.
4. Le service interroge le bus sur ce `sender`. `org.freedesktop.DBus.GetConnectionCredentials(":1.42")` renvoie le
   `UnixUserID`, le `ProcessID`, etc. de la connexion.

Par rapport à sudo, la différence est nette. sudo démarre dans le processus de l'appelant et doit se méfier de son
environnement élément par élément. Un service D-Bus tourne déjà dans son propre environnement, et tout ce qu'il reçoit
de l'appelant est un message typé et une identité garantie par le noyau.

| | sudo | Service D-Bus |
|---|---|---|
| Où tourne le code privilégié | Un processus créé par l'appelant | Un processus séparé, déjà lancé |
| Hérité de l'appelant | Environnement, fd, limites, terminal | Rien. Seulement les arguments du message |
| Identité de l'appelant | Lue dans ses propres UID | Transmise par le bus, depuis le noyau |
| Sous `NoNewPrivileges` | Ne fonctionne pas | Sans effet, ce n'est qu'un message |
| Unité de permission | Exécutable et arguments | Méthodes définies par le service |

## La politique du bus

Avant de livrer un message, le bus vérifie aussi sa propre politique. Celle du bus système est en XML ; sous Debian
elle se trouve dans `/usr/share/dbus-1/system.d/` (et `/etc/dbus-1/system.d/` pour l'administrateur). La politique par
défaut (`/usr/share/dbus-1/system.conf`) interdit de posséder des noms et d'appeler des méthodes, et chaque service
ouvre ce dont il a besoin dans son propre fichier.

```xml
<!-- /usr/share/dbus-1/system.d/com.example.Robot1.conf -->
<busconfig>
  <policy user="root">
    <allow own="com.example.Robot1"/>
  </policy>
  <policy group="maint">
    <allow send_destination="com.example.Robot1"/>
  </policy>
</busconfig>
```

Seul root peut posséder ce nom (aucun autre processus ne peut le prendre pour se faire passer pour le service), et
seul le groupe `maint` peut lui envoyer des messages. `send_interface` et `send_member` permettent de restreindre à une
interface ou à une méthode.

Mais la politique du bus ne voit pas plus loin.

- Elle ne voit pas les arguments. Impossible d'écrire « autoriser `RestartUnit("hmi.service")` mais pas
  `RestartUnit("ssh.service")` ».
- Elle ne connaît pas la situation. Que l'appelant soit devant la console locale, connecté en SSH ou dans une
  session de bureau active, la politique ne peut pas s'en servir.
- Elle ne peut pas demander à un humain. Une décision du type « autorisé si vous tapez un mot de passe » dépasse le
  bus.

Les fichiers de politique de systemd ou de logind laissent donc en pratique tout le monde leur envoyer des messages,
et chaque service décide méthode par méthode. Plutôt que chaque service écrive ce code de décision lui-même, il y a un
seul endroit à interroger : polkit.

## À essayer

```sh
busctl status org.freedesktop.systemd1           # le processus qui possède ce nom, avec ses identifiants
busctl tree org.freedesktop.systemd1             # l'arbre d'objets
busctl monitor org.freedesktop.login1            # les messages qui passent (en root)
```

Que `busctl monitor` demande root relève de la même logique : écouter les messages des autres est en soi une
opération privilégiée.

### Appeler une méthode soi-même

Si les objets et les méthodes restent abstraits, en appeler une avec `busctl` est le moyen le plus rapide de s'en faire une idée. La
plupart des lectures sont permises à un utilisateur ordinaire.

```sh
busctl introspect org.freedesktop.hostname1 /org/freedesktop/hostname1      # interfaces, méthodes, propriétés
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
  org.freedesktop.systemd1.Manager GetUnit s ssh.service
# o "/org/freedesktop/systemd1/unit/ssh_2eservice"
busctl get-property org.freedesktop.systemd1 /org/freedesktop/systemd1/unit/ssh_2eservice \
  org.freedesktop.systemd1.Unit ActiveState
# s "active"
```

Le `s` après le nom de la méthode est la signature de type des arguments : une chaîne. Le `o` renvoyé signifie un chemin d'objet,
et on voit le `.` du nom d'unité échappé en `_2e`. Appelez de la même façon, en utilisateur ordinaire, une méthode qui change
l'état, comme `StartUnit`, et vous obtenez cette fois une erreur du type « Interactive authentication required ». systemd n'a pas
simplement refusé : il a demandé à polkit et transmis sa réponse. La manière dont cette question est tranchée est le sujet de
l'article suivant.

Suite : [partie 3](/fr/posts/security/no-sudo/no-sudo-3-polkit/), polkit.
