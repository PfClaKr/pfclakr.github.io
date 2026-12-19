+++
title = "Inception-of-Things: Kubernetes from VMs to GitOps"
description = "A three-part Kubernetes project, built as a team of two: a K3s cluster on Vagrant VMs, host-based Ingress routing to three apps, and GitOps with Argo CD on K3d syncing from a Git repo."
tags = ["42", "kubernetes", "devops"]
+++

Inception-of-Things (IoT) is 42's Kubernetes project, the follow-up in spirit to
[Inception](/posts/42/common-core/inception/)'s Docker work. It builds up in three parts: a multi-node cluster on
VMs, host-based routing into it, and finally GitOps, where a Git repository is the source of truth for
what runs. We did it as a team of two
([source](https://github.com/PfClaKr/Ecole42Paris_Inception_of_Things)).

Throughout, the distribution is K3s, a single-binary Kubernetes from Rancher that's light enough to
run in a 1 GB VM, which is the whole reason the project is approachable on a laptop.

## P1: a two-node cluster with Vagrant

Part 1 provisions two VirtualBox VMs with Vagrant: a K3s server (control plane) and a K3s agent
(worker), on a private network.

```mermaid
flowchart LR
    A["schaehunSW · 192.168.56.111<br/>K3s agent<br/>joins with the token"] -->|"join :6443"| S["ychunS · 192.168.56.110<br/>K3s server<br/>publishes node-token"]
```

The one real problem is the join token. An agent needs the server's node-token to join, but both VMs
come up together. My server writes the token to a file and serves it over a throwaway HTTP server; the
agent polls until it's there, then installs K3s pointing at the server:

```ruby
# server: publish the token once K3s has written it
NODE_TOKEN="/var/lib/rancher/k3s/server/node-token"
while [ ! -e ${NODE_TOKEN} ]; do sleep 2; done
cd /tmp/token-share && python3 -m http.server 8080 &

# agent: wait for it, then join
while [ -z "$NODE_TOKEN" ]; do
  NODE_TOKEN=$(curl -sf http://192.168.56.110:8080/node-token); sleep 2
done
curl -sfL https://get.k3s.io | K3S_URL=https://192.168.56.110:6443 K3S_TOKEN=${NODE_TOKEN} sh -
```

Both install with `--flannel-iface eth1` so the cluster network runs over the private interface, not the
NAT interface Vagrant uses for SSH. Getting that wrong means nodes that "join" but can't talk to each
other, the first of several networking lessons.

## P2: three apps behind one Ingress

Part 2 is a single K3s server running three small web apps, routed by hostname. K3s ships Traefik as
its default Ingress controller, so routing is just an `Ingress` object:

```yaml
rules:
- host: app1.com
  http: { paths: [{ path: /, backend: { service: { name: app1, port: { number: 80 }}}}]}
- host: app2.com
  http: { paths: [{ path: /, ... app2 ... }]}
- http:            # no host → default backend
    paths: [{ path: /, ... app3 ... }]
```

Curling the server IP with `Host: app1.com` reaches app1, `app2.com` reaches app2, and anything else
falls through to app3 as the default. It's the same virtual-host idea as the nginx config in Inception,
now expressed declaratively and handled by the cluster instead of a hand-written server block. One app
also runs three replicas, so the Service load-balances across pods.

### Objects find each other by label

Kubernetes objects mostly do not point at each other directly; they find each other through labels. Following the chain until one
app receives a request looks like this.

```mermaid
flowchart LR
  I["Ingress<br>host: app1.com"] -->|service name| S["Service app1<br>selector: app=app1"]
  S -->|label selection| P1["Pod<br>app=app1"]
  S -->|label selection| P2["Pod<br>app=app1"]
  D["Deployment app1"] -->|created via a ReplicaSet| P1
  D --> P2
```

Only the Ingress names its Service; the Service and the Deployment find Pods whose labels match their `selector`. So a typo in the Pod
template's labels lets the Deployment create Pods that the Service never finds, and requests come back as 503. Then
`kubectl get endpoints app1` or `kubectl get pods -l app=app1` shows which Pods the Service actually holds, and the cause is plain.

## P3: GitOps with Argo CD

Part 3 is the point of the whole project. Instead of running `kubectl apply` by hand, a controller
watches a Git repository and makes the cluster match it. This is GitOps: the repo is the desired
state, and the cluster continuously reconciles toward it.

The setup script (idempotent, re-runnable) installs Docker, K3d (K3s inside Docker containers, so no
VM this time), and `kubectl`, then:

```bash
k3d cluster create iot --servers 1 --agents 2 --api-port 6550 -p "8080:80@loadbalancer"
kubectl create namespace argocd && kubectl create namespace dev
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl apply -f argocd.yaml      # our Application, pointing at the Git repo
```

The `Application` is the whole idea in one object:

```yaml
spec:
  source:
    repoURL: https://github.com/.../ychun_iot_chaehun.git
    path: .
    targetRevision: HEAD
  destination: { namespace: dev }
  syncPolicy:
    automated: { selfHeal: true, prune: true }
```

With `selfHeal` and `prune`, Argo CD doesn't just deploy once. Change the manifest in Git and the cluster
follows; delete something from Git and Argo CD removes it from the cluster; change something directly
in the cluster and Argo CD reverts it to match Git. The app's deployed version is whatever the repo says,
and nothing else.

```mermaid
flowchart LR
    G["Git repo<br/>(desired state)"] -->|watches| A["Argo CD"]
    A -->|sync / self-heal / prune| K["K3d cluster<br/>(dev namespace)"]
    D["manual kubectl change"] -.->|reverted| K
    A -->|reconcile| K
```
