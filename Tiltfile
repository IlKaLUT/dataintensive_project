### AI GENERATED
custom_build(
    "medscripts/api",
    "bash -c 'docker build -t $EXPECTED_REF ./backend && minikube image load $EXPECTED_REF'",
    ["./backend"],
    live_update=[sync("./backend/app", "/app/app")],
    skips_local_docker=True,
)
 
custom_build(
    "medscripts/frontend",
    "bash -c 'docker build -t $EXPECTED_REF ./frontend && minikube image load $EXPECTED_REF'",
    ["./frontend"],
    live_update=[sync("./frontend/src", "/app/src")],
    skips_local_docker=True,
)
 
# Tilt owns the app dev-loop resources only — the database cluster is
# platform state, owned by `just db-install`
k8s_yaml([
    "k8s/api.yaml",
    "k8s/frontend.yaml",
    "k8s/ingress.yaml",
])
k8s_resource("api", port_forwards="8000")