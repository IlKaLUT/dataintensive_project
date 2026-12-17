docker_build(
    "medscripts/api",
    "backend",
    live_update=[sync("./backend/app","/app/app")],
)
docker_build(
    "medscripts/frontend",
    "frontend",
    live_update=[sync("./frontend/src","/app/src")],
)
k8s_yaml(["k8s/api.yaml","k8s/frontend.yaml","k8s/ingress.yaml"])
k8s_resource("api", port_forwards="8000")