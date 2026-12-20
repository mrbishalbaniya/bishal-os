# Deploy Bishal OS Web to the cloud — one step

No public link exists until this runs on a host you own. Muse's sandbox
cannot expose a live screen, and nobody can sign up/pay for a cloud
account on your behalf.

## Pick a host (x86-64, KVM — this decides speed)

| Host | Cost | Notes |
|---|---|---|
| Oracle Cloud trial (x86 E4.Flex 4+ OCPU / 16+ GB) | $300 credit / 30 days | Best free route. Nested virt/KVM availability varies — check `/dev/kvm` after boot; without it, emulation is very slow. Terminate before trial ends. |
| Oracle Always Free A1 (ARM, 2 OCPU / 12 GB) | Free forever | ARM host + amd64 ISO = full emulation. Boots, painfully slow. Not recommended for desktop use. |
| GCP free trial (n2-standard-4+) | $300 / 90 days | Enable nested virtualization on the instance for KVM. |
| Any cheap KVM VPS (Hetzner etc.) | ~€5/mo | Simplest reliable route; nested virt usually on. |

Minimum: 2 vCPU, 4 GB RAM (2 GB Light-only), 25 GB disk.

## The one step

1. Create an **Ubuntu 24.04 x86-64** instance, open **TCP 8080** in the
   cloud security list/firewall.
2. SSH in and paste (replace the ISO link with a direct `.iso` URL —
   GitHub Actions artifacts need login, so upload the ISO to a direct
   host first, or `scp` it to `iso/bishal-os.iso` after cloning):

```bash
curl -fsSL https://raw.githubusercontent.com/mrbishalbaniya/bishal-os/main/web/scripts/deploy-cloud.sh \
  | sudo ISO_URL=<direct-iso-url> bash
```

Or paste `deploy/cloud-init.yaml` as user-data at instance creation —
zero SSH. The script installs Docker, clones the repo, generates a
password, starts the container, and prints `http://<ip>:8080` + login.

## HTTPS before sharing

Basic auth over plain HTTP is for your own testing only. For a public
link, point a domain at the host and put Caddy in front (automatic
Let's Encrypt), proxying to `localhost:8080`, then close 8080 publicly.

## Honest status

Package unit-tested locally; Docker build/boot on a real KVM host is
**not yet proven** — first deploy is the proof. One VM per server.
