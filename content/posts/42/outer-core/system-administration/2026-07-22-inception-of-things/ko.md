+++
title = "Inception-of-Things: VM 위 Kubernetes에서 GitOps까지"
description = "2인 팀으로 만든 세 파트짜리 Kubernetes 과제에서, Vagrant VM 위의 K3s 클러스터, 호스트 기반 Ingress로 앱 세 개 라우팅하기, 그리고 Git 저장소에서 동기화하는 K3d 위 Argo CD GitOps를 정리했습니다."
tags = ["42", "kubernetes", "devops"]
+++

Inception-of-Things(IoT)는 42의 Kubernetes 과제로, [Inception](/ko/posts/42/common-core/inception/)에서 했던 Docker 작업을 잇는
후속 과제라고 보면 됩니다. VM 위의 멀티 노드 클러스터, 그 안으로의 라우팅, 그리고 마지막으로 Git 저장소가 실행 상태의 기준이 되는
GitOps까지 세 파트로 쌓아 올리고, 2인 팀으로 진행했습니다([소스](https://github.com/PfClaKr/Ecole42Paris_Inception_of_Things)).

처음부터 끝까지 배포판은 K3s를 썼습니다. Rancher가 만든 단일 바이너리 Kubernetes로, 1 GB VM에서 돌 만큼 가벼워서 이 과제를
노트북에서도 할 수 있게 만들어 주는 핵심입니다.

## P1: Vagrant로 두 노드 클러스터

파트 1은 Vagrant로 VirtualBox VM 두 대를 띄워서, K3s 서버(컨트롤 플레인)와 K3s 에이전트(워커)를 사설 네트워크에 둡니다.

```mermaid
flowchart LR
    A["schaehunSW · 192.168.56.111<br/>K3s 에이전트<br/>토큰으로 합류"] -->|"합류 :6443"| S["ychunS · 192.168.56.110<br/>K3s 서버<br/>node-token 공개"]
```

진짜 문제는 합류 토큰 하나였습니다. 에이전트가 합류하려면 서버의 node-token이 필요한데 두 VM이 함께 올라오기 때문에, 제 서버는
토큰을 파일에 쓰고 일회용 HTTP 서버로 서빙하고, 에이전트는 토큰이 생길 때까지 폴링하다가 서버를 가리키며 K3s를 설치하게
했습니다.

```ruby
# 서버: K3s가 토큰을 쓰고 나면 공개
NODE_TOKEN="/var/lib/rancher/k3s/server/node-token"
while [ ! -e ${NODE_TOKEN} ]; do sleep 2; done
cd /tmp/token-share && python3 -m http.server 8080 &

# 에이전트: 토큰을 기다렸다가 합류
while [ -z "$NODE_TOKEN" ]; do
  NODE_TOKEN=$(curl -sf http://192.168.56.110:8080/node-token); sleep 2
done
curl -sfL https://get.k3s.io | K3S_URL=https://192.168.56.110:6443 K3S_TOKEN=${NODE_TOKEN} sh -
```

둘 다 `--flannel-iface eth1`로 설치해서, 클러스터 네트워크가 Vagrant가 SSH에 쓰는 NAT 인터페이스가 아니라 사설 인터페이스로 돌게
합니다. 이걸 틀리면 노드가 "합류"는 하지만 서로 통신하지 못하는데, 이 과제에서 만난 여러 네트워크 문제 중 첫 번째였습니다.

## P2: Ingress 하나 뒤의 앱 세 개

파트 2는 K3s 서버 한 대가 작은 웹 앱 세 개를 돌리고 호스트 이름으로 라우팅합니다. K3s는 기본 Ingress 컨트롤러로 Traefik을 함께
담고 있어서, 라우팅은 `Ingress` 객체 하나면 됩니다.

```yaml
rules:
- host: app1.com
  http: { paths: [{ path: /, backend: { service: { name: app1, port: { number: 80 }}}}]}
- host: app2.com
  http: { paths: [{ path: /, ... app2 ... }]}
- http:            # 호스트 없음 → 기본 백엔드
    paths: [{ path: /, ... app3 ... }]
```

서버 IP에 `Host: app1.com`으로 curl하면 app1에, `app2.com`이면 app2에 닿고, 나머지는 전부 기본값인 app3으로 떨어집니다. Inception의
nginx 설정에서 본 가상 호스트 아이디어와 같은데, 이번에는 선언적으로 표현하고 손으로 쓴 서버 블록 대신 클러스터가 처리해 줍니다.
한 앱은 레플리카를 세 개 돌려서 Service가 파드들 사이로 부하를 분산합니다.

### 객체들은 레이블로 서로를 찾는다

Kubernetes 객체들은 서로를 직접 가리키지 않고 대부분 레이블로 찾습니다. 앱 하나가 요청을 받기까지의 연결을 따라가 보면 이렇습니다.

```mermaid
flowchart LR
  I["Ingress<br>host: app1.com"] -->|서비스 이름| S["Service app1<br>selector: app=app1"]
  S -->|레이블 선택| P1["Pod<br>app=app1"]
  S -->|레이블 선택| P2["Pod<br>app=app1"]
  D["Deployment app1"] -->|ReplicaSet을 거쳐 생성| P1
  D --> P2
```

Ingress만 Service를 이름으로 가리키고, Service와 Deployment는 `selector`의 레이블과 일치하는 Pod를 찾습니다. 그래서 Pod 템플릿의 레이블에
오타가 있으면 Deployment가 만들기는 해도 Service가 찾지 못해서 요청이 503으로 돌아오게 됩니다. 이럴 때는
`kubectl get endpoints app1`이나 `kubectl get pods -l app=app1`로 Service가 실제로 어떤 Pod를 잡고 있는지 보면 원인이 바로 드러납니다.

## P3: Argo CD로 GitOps

파트 3이 과제 전체의 핵심입니다. `kubectl apply`를 손으로 돌리는 대신 컨트롤러가 Git 저장소를 지켜보면서 클러스터를 그 내용에
맞추는데, 이게 GitOps입니다. 저장소가 원하는 상태이고, 클러스터는 계속 그쪽으로 수렴합니다.

설정 스크립트(멱등하고 다시 돌릴 수 있음)는 Docker, K3d(Docker 컨테이너 안의 K3s라 이번에는 VM이 없음), `kubectl`을 설치한 다음
이렇게 진행합니다.

```bash
k3d cluster create iot --servers 1 --agents 2 --api-port 6550 -p "8080:80@loadbalancer"
kubectl create namespace argocd && kubectl create namespace dev
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl apply -f argocd.yaml      # Git 저장소를 가리키는 우리의 Application
```

`Application` 객체 하나에 아이디어 전체가 담겨 있습니다.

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

`selfHeal`과 `prune`이 있으면 Argo CD는 한 번 배포하고 끝나지 않습니다. Git의 매니페스트를 바꾸면 클러스터가 따라오고, Git에서
무언가를 지우면 Argo CD가 클러스터에서도 지우고, 클러스터를 직접 바꾸면 Argo CD가 Git에 맞게 되돌립니다. 앱의 배포 버전은 오직
저장소가 말하는 것뿐입니다.

```mermaid
flowchart LR
    G["Git 저장소<br/>(원하는 상태)"] -->|감시| A["Argo CD"]
    A -->|sync / self-heal / prune| K["K3d 클러스터<br/>(dev 네임스페이스)"]
    D["수동 kubectl 변경"] -.->|되돌림| K
    A -->|재조정| K
```
