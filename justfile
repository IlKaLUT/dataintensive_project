### original by AI, i added some recipes and added some comments
# justfile - list recipes by using just --list
set shell := ["bash", "-c"]
 
export CRDBOPERATOR := "crdb-operator"
export NAMESPACE := "cockroach-ns"
export OPERATOR_CHART_VERSION := "1.2.0"

# creates the cluster needed for the application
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

# checks if the system has the tools needed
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

# installs cockroachDB operators 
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

# applies k8s file for db nodes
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

# grabs certs from the db
certs: 
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p certs
    kubectl get secret crdb-cockroachdb-root-certs -n {{NAMESPACE}} -o jsonpath='{.data.tls\.crt}' | base64 -d > certs/client.root.crt
    kubectl get secret crdb-cockroachdb-root-certs -n {{NAMESPACE}} -o jsonpath='{.data.tls\.key}' | base64 -d > certs/client.root.key
    kubectl get secret crdb-cockroachdb-self-signed-ca -n {{NAMESPACE}} -o jsonpath='{.data.ca\.crt}' | base64 -d > certs/ca.crt

# gives the certs to other nodes
db-ca: certs 
    #!/usr/bin/env bash
    set -euo pipefail
    kubectl create secret generic crdb-ca -n default \
      --from-file=ca.crt=certs/ca.crt \
      --dry-run=client -o yaml | kubectl apply -f -
    if kubectl get deployment api -n default >/dev/null 2>&1; then
      kubectl rollout restart deployment api -n default
    fi

# generates basic db or runs the given sql file 
db-init file="docs/schema.sql":
    #!/usr/bin/env bash
    set -euo pipefail
    pkill -f "port-forward svc/crdb" 2>/dev/null || true
    sleep 1
    kubectl port-forward svc/crdb -n {{NAMESPACE}} 26257:26257 >/dev/null 2>&1 &
    pf=$!
    trap 'kill $pf 2>/dev/null || true' EXIT
    sleep 2
    cockroach sql --host=localhost:26257 --certs-dir=certs -f {{file}}
    echo "applied {{file}} to db"

# adds dev account with full access
db-dev-init: db-init
    just db-init docs/schema.dev.sql

# adds ai generated data to db
db-seed: db-init
    just db-init docs/seed.sql

# installs traefik-ingress controller
traefik-install: 
    #!/usr/bin/env bash
    set -euo pipefail
    helm repo add traefik https://traefik.github.io/charts
    helm repo update
    helm upgrade --install traefik traefik/traefik \
      -n traefik --create-namespace \
      -f helm/traefik-values.yaml

# builds docker images and sends them to the clusternodes
build: 
    #!/usr/bin/env bash
    set -euo pipefail
    docker build -t medscripts/api:latest ./backend
    docker build -t medscripts/frontend:latest ./frontend
    minikube image load medscripts/api:latest
    minikube image load medscripts/frontend:latest

# verifies that the nodes have images
verify-images: 
    #!/usr/bin/env bash
    set -euo pipefail
    for n in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do
      echo "== $n"
      minikube ssh -n "$n" -- sudo crictl images | grep medscripts \
        || { echo "  MISSING on $n"; exit 1; }
    done

# applies all node rules
apply: db-ca 
    kubectl apply -f k8s/

# calls build, traefik-install apply and verify-images
deploy: build traefik-install apply 
    just verify-images

# sends order to rotate the nodes for api and front end
reload: 
    kubectl rollout restart deployment api frontend

# shows k8 logs
logs: 
    kubectl logs deploy/api -f --tail=100

# show endpoints
endpoints: 
    kubectl get endpointslices -n default -l kubernetes.io/service-name=api

# shows the db pods and their nodes
spread: 
    kubectl get pods -n {{NAMESPACE}} -o wide | grep crdb

# opens sql terminal
sql: 
    #!/usr/bin/env bash
    set -euo pipefail
    pkill -f "port-forward svc/crdb" 2>/dev/null || true
    sleep 1
    kubectl port-forward svc/crdb -n {{NAMESPACE}} 26257:26257 &
    pf=$!
    trap 'kill $pf 2>/dev/null || true' EXIT
    cockroach sql --host=localhost:26257 --certs-dir=certs -d meddb
 
dbui:
    kubectl port-forward svc/crdb -n {{NAMESPACE}} 8080:8080

# adds path to hosts file so the app works through browser 
hosts ns="traefik": 
    #!/usr/bin/env bash
    set -euo pipefail
    node=$(kubectl get pods -n {{ns}} -o jsonpath='{.items[0].spec.nodeName}')
    ip=$(kubectl get node "$node" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}')
    sudo sed -i.bak '/medscripts.local/d' /etc/hosts
    echo "$ip medscripts.local" | sudo tee -a /etc/hosts

# checks that the db has initialized
db-wait: 
    #!/usr/bin/env bash
    set -euo pipefail
    echo "waiting for CockroachDB (first start pulls images — allow several minutes)..."
    for i in $(seq 1 120); do
      ready=$(kubectl get pods -n {{NAMESPACE}} --no-headers 2>/dev/null | awk '$1 ~ /^crdb-/ && $2 == "2/2"' | wc -l || true)
      secret_ok=false
      kubectl get secret crdb-cockroachdb-root-certs -n {{NAMESPACE}} >/dev/null 2>&1 && secret_ok=true
      if [ "$ready" -ge 3 ] && [ "$secret_ok" = true ]; then
        echo "cockroachdb ready"
        exit 0
      fi
      echo -n "."
      sleep 5
    done
    echo "TIMED OUT waiting for CockroachDB — current state:"
    kubectl get pods -n {{NAMESPACE}}
    exit 1
 
# acceptance gate: the rebuild is done when this passes
verify:
    #!/usr/bin/env bash
    set -euo pipefail
    curl -sf http://medscripts.local/
    curl -sf http://medscripts.local/api/health
    curl -sf http://medscripts.local/api/test
    echo "stack verified end-to-end"
 
# full converge: everything, in dependency order, safe to re-run
fullinstall: doctor cluster operator-install db-install db-wait db-ca db-init deploy hosts verify
    echo "rebuild complete"

# she bang and if test by ai rest by me
# run pytests
pytest:
    #!/usr/bin/env bash
    if (echo > /dev/tcp/127.0.0.1/26257) 2>/dev/null; then
        echo "port already forwarded"
    else
        kubectl port-forward svc/crdb -n cockroach-ns 26257:26257 &
        sleep 5
    fi
    cd backend
    uv run pytest -v
