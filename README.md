# Pod Control Room (no Helm)

Needs Docker, kubectl and kind on an EC2 t3.medium (Ubuntu 24.04).
Security group: port 22 and port 80 from **your IP only**. The crash and load buttons have no login.

    sudo apt update && sudo apt install -y docker.io unzip curl
    sudo usermod -aG docker $USER && newgrp docker
    curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
    sudo install -m 0755 kubectl /usr/local/bin/kubectl
    curl -Lo kind https://github.com/kubernetes-sigs/kind/releases/latest/download/kind-linux-amd64
    sudo install -m 0755 kind /usr/local/bin/kind

Copy pod-room.zip to EC2, then `unzip pod-room.zip && cd pod-room`.
If an older kind cluster uses port 80, delete it: `kind # Pod Control Room

A 2-tier DevOps practice app. Each 3D cube on the page is a backend pod, so you can watch scaling, rolling updates and rollbacks happen.

**Stack:** nginx (frontend), Python (backend), Docker, Docker Hub, kind, Traefik Ingress (plain YAML, no Helm), AWS EC2.

    Browser -> EC2:80 -> kind NodePort 30080 -> Traefik -> Ingress
                                                  |-- /     -> frontend (2 pods)
                                                  |-- /api  -> backend  (3 pods)

## Project layout
    backend/            app.py, Dockerfile
    frontend/           index.html, nginx.conf, Dockerfile
    k8s/                namespace, backend, frontend, ingress
    ingress/            traefik.yaml
    kind-cluster.yaml   1 control plane, 2 workers

## 1. EC2 setup
Ubuntu 24.04, t3.medium or larger. Security group: port 22 and port 80 from **your IP only** (the crash and load buttons have no login).

    sudo apt update && sudo apt install -y docker.io git curl
    sudo usermod -aG docker $USER && newgrp docker

    curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
    sudo install -m 0755 kubectl /usr/local/bin/kubectl

    curl -Lo kind https://github.com/kubernetes-sigs/kind/releases/latest/download/kind-linux-amd64
    sudo install -m 0755 kind /usr/local/bin/kind

## 2. Build the images
Set your Docker Hub username (again in every new terminal):

    export DH=your-dockerhub-username
    docker build -t $DH/room-backend:v1 ./backend
    docker build -t $DH/room-frontend:v1 ./frontend

## 3. Test as containers
    docker network create room
    docker run -d --name backend --network room --restart always $DH/room-backend:v1
    docker run -d --name frontend --network room -p 80:80 $DH/room-frontend:v1
    curl http://localhost/api/info

Open `http://EC2_PUBLIC_IP` (one cube). Then free port 80:

    docker rm -f frontend backend && docker network rm room

## 4. Push to Docker Hub
Use a Personal Access Token as the password. Keep both repositories public.

    docker login -u $DH
    docker push $DH/room-backend:v1
    docker push $DH/room-frontend:v1

## 5. Create the cluster
    kind create cluster --name room --config kind-cluster.yaml
    kubectl get nodes

## 6. Deploy the app
    sed -i "s|image: .*/room-|image: $DH/room-|" k8s/*-deployment.yaml
    grep image: k8s/*-deployment.yaml      # check the username BEFORE applying

    kubectl apply -f k8s/namespace.yaml
    kubectl apply -f k8s/backend-deployment.yaml -f k8s/frontend-deployment.yaml
    kubectl get pods -n control-room -w    # wait for 1/1 Running, then Ctrl+C

## 7. Ingress
    kubectl apply -f ingress/traefik.yaml
    kubectl rollout status -n traefik deploy/traefik
    kubectl apply -f k8s/ingress.yaml
    curl http://localhost/api/info

Open `http://EC2_PUBLIC_IP`. You should see three cubes.

## 8. Practice
Scale:

    kubectl scale -n control-room deploy/backend --replicas=5

Rolling update (teal v1 cubes become pink v2):

    docker build --build-arg VERSION=v2 -t $DH/room-backend:v2 ./backend
    docker push $DH/room-backend:v2
    kubectl set image -n control-room deploy/backend backend=$DH/room-backend:v2
    kubectl rollout status -n control-room deploy/backend

Go back to v1:

    kubectl set image -n control-room deploy/backend backend=$DH/room-backend:v1

Stuck rollout (old pods keep serving), then fix:

    kubectl set env -n control-room deploy/backend FAIL_READY=true
    kubectl get pods -n control-room
    kubectl set env -n control-room deploy/backend FAIL_READY-

Crash: press the button, then watch RESTARTS in `kubectl get pods -n control-room -w`.

## Problems I hit and how I fixed them

### `unknown shorthand flag: 't' in -t`
Typed `docker built`. The command is `docker build`.

### "The backend did not answer"
The backend container was not running. Check, then recreate it:

    docker ps -a
    docker logs backend
    docker rm -f backend
    docker run -d --name backend --network room --restart always $DH/room-backend:v1
    docker restart frontend

### Pods show `InvalidImageName`
The image name in the YAML was malformed, most likely because `DH` was empty. Set `DH`, rerun the `sed` command in step 6, check with `grep`, and apply again.

### Username did not change
I ran `export $DH=name`. Use `$` only to read a variable:

    export DH=name      # correct
    echo $DH

### `curl` returns `404 page not found`
Traefik was working but had no ready pods (`no endpoints found` in its log). Fix the pods first.

    kubectl get pods,endpointslices -n control-room
    kubectl logs -n traefik deploy/traefik --tail=20

### Rollout stuck: `3 out of 5 new replicas have been updated`
It looked like low memory, but memory and disk were fine. The new pods returned 503 on `/api/ready` because `FAIL_READY=true` was still set.

    kubectl get events -n control-room --sort-by=.lastTimestamp | tail -15
    kubectl set env -n control-room deploy/backend FAIL_READY-

### Warning after `kubectl rollout undo`
Harmless here: the cluster no longer matches the YAML file. `undo` goes back one revision, which may not be v1, so check:

    kubectl get deploy backend -n control-room -o wide

## Cleanup
    kind delete cluster --name roomlete cluster --name notes`

## 1. Build the images
    export DH=your-dockerhub-username
    docker build -t $DH/room-backend:v1 ./backend
    docker build -t $DH/room-frontend:v1 ./frontend

## 2. Test as containers
    docker network create room
    docker run -d --name backend --network room --restart always $DH/room-backend:v1
    docker run -d --name frontend --network room -p 80:80 $DH/room-frontend:v1
    curl http://localhost/api/info

Open http://EC2_PUBLIC_IP (one cube). Then free port 80:

    docker rm -f frontend backend && docker network rm room

## 3. Push to Docker Hub
    docker login -u $DH
    docker push $DH/room-backend:v1
    docker push $DH/room-frontend:v1

## 4. Create the cluster
    kind create cluster --name room --config kind-cluster.yaml
    kubectl get nodes

## 5. Deploy the app
    sed -i "s/DOCKERHUB_USER/$DH/g" k8s/*.yaml
    kubectl apply -f k8s/namespace.yaml
    kubectl apply -f k8s/backend-deployment.yaml
    kubectl apply -f k8s/frontend-deployment.yaml
    kubectl get pods -n control-room -o wide

## 6. Ingress controller and Ingress
    kubectl apply -f ingress/traefik.yaml
    kubectl rollout status -n traefik deploy/traefik
    kubectl apply -f k8s/ingress.yaml
    curl http://localhost/api/info

Open http://EC2_PUBLIC_IP. You should see three cubes.

## 7. Practice
Scale:

    kubectl scale -n control-room deploy/backend --replicas=5

Rolling update (cubes change colour), then rollback:

    docker build --build-arg VERSION=v2 -t $DH/room-backend:v2 ./backend
    docker push $DH/room-backend:v2
    kubectl set image -n control-room deploy/backend backend=$DH/room-backend:v2
    kubectl rollout undo -n control-room deploy/backend

Stuck rollout (old pods keep serving), then fix:

    kubectl set env -n control-room deploy/backend FAIL_READY=true
    kubectl get pods -n control-room
    kubectl rollout undo -n control-room deploy/backend

Crash: press the button, then watch RESTARTS rise in `kubectl get pods -n control-room -w`.

## If something fails
    kubectl describe pod -n control-room POD_NAME
    kubectl logs -n traefik deploy/traefik

Cleanup: `kind delete cluster --name room`
