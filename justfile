# justfile - list recipes by using just --list

set shell := ["bash", "-c"]
 
export CRDBOPERATOR := "crdb-operator"

export NAMESPACE := "cockroach-ns"

export OPERATOR_CHART_VERSION := "1.2.0"
 
cluster:

    #!/usr/bin/env bash

    set -euo pipefail

    minikube start --cpus=4 --memory=8192 --driver=docker --nodes=3 \

      --container-runtime=containerd \

      --extra-config=apiserver.service-node-port-range=1-32767

    minikube addons enable volumesnapshots

    minikube addons enable csi-hostpath-driver

    zones=(a b c); i=0

    for n in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do

      kubectl label node "$n" topology.kubernetes.io/region=local --overwrite

      kubectl label node "$n" topology.kubernetes.io/zone=local-${zones[$i]} --overwrite

      i=$((i+1))

    done
 
doctor:

    #!/usr/bin/env bash

    set -euo pipefail

    missing=0

    for tool in docker minikube kubectl helm cockroach jq tilt pre-commit; do

      if p=$(command -v "$tool"); then

        echo "ok    $tool -> $p"

      else

        echo "FAIL  $tool"

        missing=1

      fi

    done

    exit "$missing"
 
operator-install:

    #!/usr/bin/env bash

    set -euo pipefail

    helm repo add cockroachdb-v2 https://charts.cockroachdb.com/v2 --force-update

    helm repo update cockroachdb-v2

    kubectl create namespace {{NAMESPACE}} --dry-run=client -o yaml | kubectl apply -f -

    helm upgrade --install {{CRDBOPERATOR}} cockroachdb-v2/cockroachdb-operator-chart \

      --version {{OPERATOR_CHART_VERSION}} -n {{NAMESPACE}}

    kubectl wait --for=condition=Available deployment --all -n {{NAMESPACE}} --timeout=300s

    kubectl get crds | grep crdb

    kubectl get pods -n {{NAMESPACE}}
 
db-install:

    #!/usr/bin/env bash

    set -euo pipefail

    if ! kubectl get namespace {{NAMESPACE}} >/dev/null 2>&1; then

      echo "namespace {{NAMESPACE}} missing — run 'just operator-install' first"; exit 1

    fi

    test -f k8s/crdb.yaml || { echo "k8s/crdb.yaml missing"; exit 1; }

    kubectl apply -f k8s/crdb.yaml

    kubectl get crdbcluster crdb -n {{NAMESPACE}}

    echo "watch progress: kubectl get pods -n {{NAMESPACE}} -w"
 
certs:

    #!/usr/bin/env bash

    set -euo pipefail

    mkdir -p certs

    kubectl get secret crdb-cockroachdb-root-certs -n {{NAMESPACE}} -o jsonpath='{.data.tls\.crt}' | base64 -d > certs/client.root.crt

    kubectl get secret crdb-cockroachdb-root-certs -n {{NAMESPACE}} -o jsonpath='{.data.tls\.key}' | base64 -d > certs/client.root.key

    kubectl get secret crdb-cockroachdb-self-signed-ca -n {{NAMESPACE}} -o jsonpath='{.data.ca\.crt}' | base64 -d > certs/ca.crt
 
db-ca: certs

    #!/usr/bin/env bash

    set -euo pipefail

    kubectl create secret generic crdb-ca -n default \

      --from-file=ca.crt=certs/ca.crt \

      --dry-run=client -o yaml | kubectl apply -f -

    if kubectl get deployment api -n default >/dev/null 2>&1; then

      kubectl rollout restart deployment api -n default

    fi
 
db-init:

    #!/usr/bin/env bash

    set -euo pipefail

    pkill -f "port-forward svc/crdb" 2>/dev/null || true

    kubectl port-forward svc/crdb -n {{NAMESPACE}} 26257:26257 >/dev/null 2>&1 &

    pf=$!

    trap 'kill $pf 2>/dev/null' EXIT

    sleep 2

    cockroach sql --host=localhost:26257 --certs-dir=certs \

      -e "CREATE USER IF NOT EXISTS app_user WITH PASSWORD 'devpass_app'; CREATE DATABASE IF NOT EXISTS meddb;"

    echo "db objects ready"
 
traefik-install:

    #!/usr/bin/env bash

    set -euo pipefail

    helm repo add traefik https://traefik.github.io/charts

    helm repo update

    helm upgrade --install traefik traefik/traefik \

      -n traefik --create-namespace \

      -f k8s/traefik-values.yaml
 
build:

    #!/usr/bin/env bash

    set -euo pipefail

    docker build -t medscripts/api:latest ./backend

    docker build -t medscripts/frontend:latest ./frontend

    minikube image load medscripts/api:latest

    minikube image load medscripts/frontend:latest
 
verify-images:

    #!/usr/bin/env bash

    set -euo pipefail

    for n in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do

      echo "== $n"

      minikube ssh -n "$n" -- sudo crictl images | grep medscripts \

        || { echo "  MISSING on $n"; exit 1; }

    done
 
apply: db-ca

    kubectl apply -f k8s/
 
deploy: build traefik-install apply

    just verify-images
 
reload:

    kubectl rollout restart deployment api frontend
 
logs:

    kubectl logs deploy/api -f --tail=100
 
endpoints:

    kubectl get endpointslices -n default -l kubernetes.io/service-name=api
 
spread:

    kubectl get pods -n {{NAMESPACE}} -o wide | grep crdb
 
sql:

    #!/usr/bin/env bash

    set -euo pipefail

    pkill -f "port-forward svc/crdb" 2>/dev/null || true

    kubectl port-forward svc/crdb -n {{NAMESPACE}} 26257:26257 &

    pf=$!

    trap 'kill $pf 2>/dev/null' EXIT

    cockroach sql --host=localhost:26257 --certs-dir=certs -d meddb
 
dbui:

    kubectl port-forward svc/crdb -n {{NAMESPACE}} 8080:8080
 
hosts ns="traefik":

    #!/usr/bin/env bash

    set -euo pipefail

    node=$(kubectl get pods -n {{ns}} -o jsonpath='{.items[0].spec.nodeName}')

    ip=$(kubectl get node "$node" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}')

    sudo sed -i.bak '/medscripts.local/d' /etc/hosts

    echo "$ip medscripts.local" | sudo tee -a /etc/hosts
 