# teleport-fleet-ssh

Generate Teleport SSH `ProxyCommand` configs for large HPC/GPU cluster fleets from a single YAML definition. Keeps `~/.ssh/config` untouched — all routing lives in a dedicated file used with `ssh -F`.

![Python](https://img.shields.io/badge/python-3.10+-blue) ![Teleport](https://img.shields.io/badge/auth-Teleport-purple)

---

## Problem

Managing SSH access to dozens of clusters via Teleport means writing (and maintaining) repetitive `Host` blocks. One change — new cluster, different proxy, renamed label — means editing a sprawling `~/.ssh/config`.

## Solution

Define your fleet once in `clusters.yaml`. Generate the SSH config from it. Regenerate any time the topology changes.

```
clusters.yaml  →  gen_config.py  →  fleet_ssh.config
                                         ↓
                              ssh -F fleet_ssh.config user@cluster-01-head
```

## Quick start

```bash
git clone https://github.com/pk-unix/teleport-fleet-ssh
cd teleport-fleet-ssh
pip install pyyaml

# 1. Define your clusters
cp clusters.example.yaml clusters.yaml
$EDITOR clusters.yaml

# 2. Generate the SSH config
python gen_config.py \
  --config clusters.yaml \
  --proxy  teleport.example.com \
  --user   yourusername \
  --out    ~/.config/teleport/fleet.config

# 3. Log in to Teleport (once per session)
tsh login --proxy=teleport.example.com --auth=entra teleport.example.com

# 4. Connect to any node in the fleet
ssh -F ~/.config/teleport/fleet.config yourusername@gpu-cluster-east-head01
ssh -F ~/.config/teleport/fleet.config yourusername@gpu-cluster-west-login01
```

## clusters.yaml format

```yaml
clusters:
  my-cluster:
    display_name: "My GPU Cluster"
    teleport_cluster: "my-cluster"    # label from: tsh ls
    nodes:
      head:
        - hostname: head01.my-cluster.internal
      login:
        - hostname: login01.my-cluster.internal
    ignore: false     # set true to exclude from generated config
```

## Generated output

For each non-ignored cluster:

```
# ── my-cluster  (teleport cluster: my-cluster) ──
Host my-cluster-*
  ProxyCommand   tsh proxy ssh --cluster=teleport.example.com --proxy=teleport.example.com:443 %r@cluster=my-cluster,hostname=%h
  User           yourusername
  IdentityFile   ~/.tsh/keys/teleport.example.com/yourusername
  CertificateFile ~/.tsh/keys/teleport.example.com/yourusername-ssh/teleport.example.com-cert.pub
  UserKnownHostsFile ~/.tsh/known_hosts
  StrictHostKeyChecking no
  ServerAliveInterval 30
```

## Use in scripts

```bash
FLEET_SSH="ssh -F ~/.config/teleport/fleet.config"

# Run sinfo on multiple clusters in parallel
for cluster in gpu-cluster-east gpu-cluster-west; do
  $FLEET_SSH yourusername@${cluster}-login01 "sinfo -R" &
done
wait
```

## Requirements

- Python 3.10+, PyYAML
- `tsh` (Teleport CLI) installed and on PATH
- Active Teleport session (`tsh login`)
