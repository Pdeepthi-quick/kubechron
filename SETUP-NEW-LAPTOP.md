# Setting up KubeChron on a new laptop (Ubuntu 22.04 / 24.04)

Needs: 8 GB RAM or more (16 GB is better with Jenkins), about 30 GB free disk,
and good internet for the first setup (it downloads 2-3 GB). Do the first setup
at home or on a mobile hotspot, not on college Wi-Fi.

## 1. Put the project in place

Option A - you will push to GitHub from this laptop (Jenkins demo): clone your repo.
It has your newest commits and the Git history.

```bash
git clone https://github.com/<your-github-user>/kubechron.git ~/kubechron
```

Option B - you only need to run the project: unzip this folder to `~/kubechron`.

```bash
unzip kubechron.zip -d ~
```

Either way, `ansible/secrets.yml` is NOT included (it is never shared or committed).
Copy it from the old laptop by pendrive into `~/kubechron/ansible/`, and keep
your Vault password ready. Check:

```bash
cd ~/kubechron
ls ansible/secrets.yml
git check-ignore ansible/secrets.yml   # Option A only: must print ansible/secrets.yml
```

## 2. Install the tools (Docker, kubectl, minikube, Ansible)

```bash
bash scripts/setup.sh
```

Then log out and log back in (or reboot), and check that `docker ps` works without sudo.

## 3. Docker network setting (needed on college Wi-Fi)

College Wi-Fi uses 172.17.x.x, the same range as Docker's default network.
Do NOT add a "dns" line here.

```bash
echo '{ "bip": "172.31.0.1/16" }' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
```

## 4. Deploy everything (Docker Hub images + Jenkins, as in the report)

```bash
source ~/.kubechron-venv/bin/activate
cd ~/kubechron/ansible
ansible-playbook site.yml --ask-vault-pass \
  -e image_builder=dockerhub -e dockerhub_user=prabha04 \
  -e git_repo_url=https://github.com/<your-github-user>/kubechron \
  -e jenkins_enabled=true -e frontend_node_port=30081
```

The first run takes 15-30 minutes and must end with `failed=0`.
With 16 GB RAM and 4+ cores, add `-e minikube_cpus=4 -e minikube_memory=6144`
to the FIRST run (it only applies when minikube is created).
Without Jenkins: `ansible-playbook site.yml --ask-vault-pass -e frontend_node_port=30081`

## 5. Shortcuts (always deploy with the same options)

Replace `<your-github-user>` first, then:

```bash
cat >> ~/.bashrc <<'EOF'
alias kc-deploy='source ~/.kubechron-venv/bin/activate && cd ~/kubechron/ansible && ansible-playbook site.yml --ask-vault-pass -e image_builder=dockerhub -e dockerhub_user=prabha04 -e git_repo_url=https://github.com/<your-github-user>/kubechron -e jenkins_enabled=true -e frontend_node_port=30081'
alias dashboard='bash ~/kubechron/scripts/dashboard.sh'
EOF
source ~/.bashrc
```

## 6. Check

```bash
kubectl get pods -n kubechron       # all Running, seed Job Completed
kubectl get cronjobs -n kubechron   # 8 CronJobs, results-processor suspended
```

- KubeChron dashboard: `dashboard` or http://192.168.49.2:30081
- Jenkins: http://192.168.49.2:32000 (user `admin`, password = `jenkins_admin_password` in secrets.yml)
- Kubernetes Dashboard: `minikube addons enable metrics-server` then `minikube dashboard`

## 7. Pushing to GitHub

```bash
git config --global user.name  "Your Name"
git config --global user.email "you@example.com"
git config --global credential.helper store
```

On the first `git push`, give your GitHub username and paste a personal access
token as the password (GitHub does not accept the account password).

## Good to know

- Run history, e-mails and reports start from zero and fill up within an hour (demo mode).
  The 60 students are the same, because the seed data uses a fixed random seed.
- Jenkins starts again at build #1; the old builds stay on the old laptop.
- Run Jenkins on one laptop only (both poll GitHub every 2 minutes): `minikube stop` on the old one.

| Problem | Fix |
|---|---|
| `permission denied ... docker.sock` | Log out and back in after step 2 |
| `Decryption failed` | Wrong Vault password |
| `Could not resolve host` inside minikube/Jenkins | Remove the "dns" line from /etc/docker/daemon.json, `sudo systemctl restart docker && minikube start` |
| Pods in `ImagePullBackOff` | Slow internet: wait, or run `kc-deploy` again |
| Port 30081 already in use | Use another, e.g. `-e frontend_node_port=30082` |
