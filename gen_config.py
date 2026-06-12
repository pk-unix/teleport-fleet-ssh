#!/usr/bin/env python3
"""
gen_config.py — Generate Teleport SSH ProxyCommand configs for large node fleets.

Reads a YAML cluster definition and writes a dedicated `ssh -F`-compatible
config file — one Host block per cluster. Using a separate config keeps the
global ~/.ssh/config untouched and makes the config reproducible from YAML.

Usage:
    python gen_config.py --config clusters.yaml --proxy proxy.example.com --user alice
    python gen_config.py --config clusters.yaml --proxy proxy.example.com --user alice \\
        --out ~/.config/teleport/fleet.config

Then connect:
    ssh -F ~/.config/teleport/fleet.config alice@cluster-01-head

Or use in scripts:
    SSH_CONFIG=~/.config/teleport/fleet.config
    ssh -F "$SSH_CONFIG" alice@cluster-01-login "sinfo -R"
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import yaml


def load_clusters(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def generate(clusters: dict, proxy: str, user: str, tsh: str) -> str:
    known_hosts = "~/.tsh/known_hosts"
    identity = f"~/.tsh/keys/{proxy}/{user}"
    cert = f"~/.tsh/keys/{proxy}/{user}-ssh/{proxy}-cert.pub"

    lines = [
        "# AUTO-GENERATED — do not edit by hand.",
        f"# Teleport fleet SSH config  (proxy: {proxy}  user: {user})",
        "# Regenerate: python gen_config.py --help",
        "",
    ]

    for name, cluster in clusters.get("clusters", {}).items():
        if cluster.get("ignore"):
            continue
        teleport_label = cluster.get("teleport_cluster", name)
        proxycmd = (
            f"{tsh} proxy ssh "
            f"--cluster={proxy} --proxy={proxy}:443 "
            f"%r@cluster={teleport_label},hostname=%h"
        )
        lines += [
            f"# ── {name}  (teleport cluster: {teleport_label}) ──",
            f"Host {name}-*",
            f"  ProxyCommand   {proxycmd}",
            f"  User           {user}",
            f"  IdentityFile   {identity}",
            f"  CertificateFile {cert}",
            f"  UserKnownHostsFile {known_hosts}",
            f"  StrictHostKeyChecking no",
            f"  ServerAliveInterval 30",
            "",
        ]

    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(
        description="Generate Teleport SSH config for a fleet of clusters",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--config", default="clusters.yaml",
                    help="Cluster YAML file (default: clusters.yaml)")
    ap.add_argument("--proxy", required=True,
                    help="Teleport proxy hostname (e.g. teleport.example.com)")
    ap.add_argument("--user", required=True,
                    help="Your SSH username")
    ap.add_argument("--tsh", default=shutil.which("tsh") or "tsh",
                    help="Path to tsh binary (default: auto-detect)")
    ap.add_argument("--out", default="fleet_ssh.config",
                    help="Output path (default: fleet_ssh.config)")
    args = ap.parse_args()

    clusters = load_clusters(args.config)
    content = generate(clusters, args.proxy, args.user, args.tsh)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content)

    count = sum(1 for c in clusters.get("clusters", {}).values()
                if not c.get("ignore"))
    print(f"Wrote {out}  ({count} clusters)")
    print(f"\nUsage:  ssh -F {out} {args.user}@<cluster-name>-<node>")
    print(f"Login:  tsh login --proxy={args.proxy} --auth=entra {args.proxy}")


if __name__ == "__main__":
    main()
