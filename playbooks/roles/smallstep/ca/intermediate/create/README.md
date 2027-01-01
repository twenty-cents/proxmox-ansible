# Role: `smallstep/ca/intermediate/create`

Creates an **Intermediate CA** signed by the offline Root CA (`smallstep/ca/root/create`), and runs `step-ca` with an **ACME provisioner restricted to the DNS-01 challenge**.

The provisioner does not issue the Intermediate CA itself: the Root CA signs the Intermediate CA, which `step-ca` then uses to sign the certificates requested through ACME.

```text
Root CA (controller, offline) --signs--> Intermediate CA (ca_server) --ACME DNS-01--> service certificates
```

## Behaviour

1. Checks the passwords and that `step` and `step-ca` are installed on the CA server.
2. Creates the `step` user and `/etc/step-ca`, installs the Root CA certificate and the Intermediate CA password.
3. If there is no Intermediate CA certificate yet:
   - generates the private key and a signing request **on the CA server**;
   - signs the request on the controller with the Root CA key;
   - checks the chain, and that the Intermediate CA does not outlive the Root CA, before installing it.
4. Writes `ca.json` and the systemd unit, starts `step-ca` and waits for the ACME directory to answer.

The Root CA key and password never reach the CA server, and the Intermediate CA key never leaves it.

An existing Intermediate CA is never replaced: changing its name, validity or key type afterwards has no effect on it. Changing `intermediate_ca_filename` makes the role create a **new** Intermediate CA next to the old one, and switch `step-ca` to it. The role fails, without touching the running CA, if `intermediate_ca_pwd` does not decrypt the existing key or if the Root CA certificate did not sign the existing Intermediate CA.

Running the role again after `smallstep/ca/root/renew` deploys the renewed Root CA certificate to the CA server.

> [!WARNING]
> `ca.json` is managed by this role: provisioners added with `step ca provisioner add` are overwritten on the next run (a backup is kept). Declare them in `step_ca_extra_provisioners`.

## Prerequisites

- `step` on the controller; `step` and `step-ca` on the CA server (`smallstep/install/*` roles).
- The Root CA certificate and key on the controller.
- `root_ca_pwd` and `intermediate_ca_pwd` in Ansible Vault, with different values.
- The CA server can resolve the `_acme-challenge.<name>` TXT records of your domain.

## Variables

`env` is required (used in task names).

### Root CA (controller)

| Variable | Default | Description |
| --- | --- | --- |
| `root_ca_pwd` | `""` | Password of the Root CA key, only used when signing |
| `root_ca_filename` | `"root_ca"` | Base filename of the certificate and key |
| `root_ca_local_cert_path` | `"../../../../assets/ca/root/{{ root_ca_filename }}.crt"` | Certificate path, relative to the playbook directory |
| `root_ca_local_key_path` | `"../../../../assets/ca/root/{{ root_ca_filename }}.key"` | Private key path, relative to the playbook directory |
| `root_ca_local_tmp_path` | `"/dev/shm"` | Where the password is briefly written while signing; keep it in memory |

### Intermediate CA

| Variable | Default | Description |
| --- | --- | --- |
| `intermediate_ca_name` | `"Intermediate CA name"` | Common name |
| `intermediate_ca_filename` | `"intermediate_ca"` | Base filename of the certificate (`.crt`) and key (`_key`) on the CA server |
| `intermediate_ca_pwd` | `""` | Password of the Intermediate CA key (**required**) |
| `intermediate_ca_validity` | `"43800h"` | Validity (5 years) |
| `intermediate_ca_path_len` | `0` | Number of CA levels allowed below; `0` = service certificates only |
| `intermediate_ca_kty` | `"EC"` | Key type: `EC`, `OKP` or `RSA` |
| `intermediate_ca_curve` | `"P-256"` | Curve for `EC` (`P-256`, `P-384`, `P-521`) or `OKP` (`Ed25519`) |
| `intermediate_ca_key_size` | `3072` | Key size, `RSA` only |

### ACME provisioner

| Variable | Default | Description |
| --- | --- | --- |
| `step_ca_acme_provisioner_name` | `"acme"` | Name, part of the ACME directory URL |
| `step_ca_acme_challenges` | `["dns-01"]` | Allowed challenges |
| `step_ca_acme_dns_resolver` | `""` | DNS server (`ip:port`) used to check TXT records; empty = system resolver |
| `step_ca_acme_min_cert_duration` | `"5m"` | Minimum certificate lifetime |
| `step_ca_acme_default_cert_duration` | `"24h"` | Default certificate lifetime |
| `step_ca_acme_max_cert_duration` | `"24h"` | Maximum certificate lifetime |
| `step_ca_acme_force_cn` | `false` | Always set a common name |
| `step_ca_acme_options` | `{}` | Provisioner `options` (e.g. X.509 templates), as in `ca.json` |

### step-ca server

| Variable | Default | Description |
| --- | --- | --- |
| `step_ca_dns_names` | `["{{ inventory_hostname }}"]` | Names or IPs clients use to reach the CA |
| `step_ca_address` | `":443"` | Listen address |
| `step_ca_user` / `step_ca_group` | `"step"` | Service account |
| `step_ca_manage_user` | `true` | Create that account |
| `step_ca_path` | `"/etc/step-ca"` | Configuration, keys and database |
| `step_ca_log_format` | `"text"` | `text` or `json` |
| `step_ca_manage_service` | `true` | Install and run the systemd service |
| `step_ca_extra_args` | `[]` | Additional `step-ca` arguments |
| `step_ca_policy` | `{}` | Names the CA may issue (`authority.policy`); empty = no restriction |
| `step_ca_extra_provisioners` | `[]` | Other provisioners, as in `ca.json` |
| `step_ca_config_overrides` | `{}` | Merged recursively over the generated `ca.json` |

## Usage

```bash
ansible-playbook -i playbooks/lab-01/prod playbooks/lab-01/smallstep/ca/intermediate/create.yml -e env=prod --ask-vault-pass
```

Typical lab settings:

```yaml
step_ca_acme_dns_resolver: "192.168.1.1:53"
step_ca_acme_default_cert_duration: "720h"
step_ca_acme_max_cert_duration: "2160h"
step_ca_policy:
  x509:
    allow:
      dns: ["*.intra.home.lab"]
    allowWildcardNames: true
```

ACME clients use `https://<step_ca_dns_names[0]>/acme/<step_ca_acme_provisioner_name>/directory` and must trust the Root CA certificate, for example:

```bash
REQUESTS_CA_BUNDLE=root_ca.crt certbot certonly --manual --preferred-challenges dns \
  --server https://ca.intra.home.lab/acme/acme/directory -d app.intra.home.lab
```

## Checking the result

The playbook succeeded if the recap shows `failed=0` and its last message is the ACME directory URL. Running it again must report `changed=0`.

The commands below run **on the CA server**. Set these variables first (values for `lab-01` in `prod`, see `playbooks/lab-01/vars/`):

```bash
CA_URL=https://ca.intra.home.lab
ROOT=/etc/step-ca/certs/homelab-projects.root_ca.crt
CRT=/etc/step-ca/certs/homelab-01.intermediate_ca.crt
KEY=/etc/step-ca/secrets/homelab-01.intermediate_ca_key
PWD_FILE=/etc/step-ca/secrets/password
```

### Intermediate CA certificate

```bash
# Subject, issuer (must be the Root CA) and validity dates
step certificate inspect "$CRT" --short

# Signed by the Root CA: no output, prints OK
step certificate verify "$CRT" --roots "$ROOT" && echo OK

# The private key matches the certificate, and the password decrypts it
sudo step crypto key public "$KEY" --password-file "$PWD_FILE" | diff - <(step certificate key "$CRT") && echo OK

# Files belong to step:step, keys and password are 0600
sudo ls -l /etc/step-ca/certs /etc/step-ca/secrets
```

Check that the CA server uses your Root CA: both fingerprints must be identical.

```bash
# On the CA server
step certificate fingerprint "$ROOT"
# On the controller, from the repository root
step certificate fingerprint playbooks/assets/ca/root/homelab-projects.root_ca.crt
```

### Service and ACME provisioner

```bash
# "active (running)" and "enabled"
systemctl status step-ca --no-pager

# Prints "ok"
step ca health --ca-url "$CA_URL" --root "$ROOT"

# The "acme" provisioner must list only the "dns-01" challenge
step ca provisioner list --ca-url "$CA_URL" --root "$ROOT"

# Returns the ACME URLs (newNonce, newAccount, newOrder...)
curl --cacert "$ROOT" "$CA_URL/acme/acme/directory"
```

## Logs

`step-ca` logs to the systemd journal:

```bash
# Follow live
sudo journalctl -u step-ca -f

# Last 100 lines
sudo journalctl -u step-ca -n 100 --no-pager

# Since the last boot, or over a period
sudo journalctl -u step-ca -b
sudo journalctl -u step-ca --since "1 hour ago"
```

After a successful start, the log contains `The primary server URL is https://...`, the Root CA fingerprint and `Serving HTTPS on ...`.

Useful filters:

```bash
# Requests refused by the CA (e.g. name outside step_ca_policy)
sudo journalctl -u step-ca -o cat | grep -E 'status=[45][0-9]{2}'

# ACME errors, including failed DNS-01 challenges
sudo journalctl -u step-ca -o cat | grep 'urn:ietf:params:acme:error'

# Certificate requests that reached the final step
sudo journalctl -u step-ca -o cat | grep -E 'path=[^ ]*/finalize '
```

> [!NOTE]
> A failed DNS-01 challenge is logged with `level=info` and `status=200`: the error is only in the `response` field. Filtering on the level or status misses it.

These filters match the `text` format. With `step_ca_log_format: "json"`, search for `"status":4` or use `jq`.

From the controller, without opening a session on the server:

```bash
ansible ca_server -i playbooks/lab-01/prod -b -m command -a "journalctl -u step-ca -n 50 --no-pager"
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Service `inactive`, with no error in the log | `systemctl status step-ca` shows an unmet condition: `ca.json` or the password file is missing or empty |
| `error decrypting ...: decryption password incorrect` | `intermediate_ca_pwd` is not the password the key was created with |
| `address already in use` | `sudo ss -ltnp 'sport = :443'` shows which process holds the port |
| `start request repeated too quickly` | Fix the cause shown in the log, then `sudo systemctl reset-failed step-ca && sudo systemctl start step-ca` |
| DNS-01 challenge stays `pending` | From the CA server, `dig +short TXT _acme-challenge.app.intra.home.lab` must return the value given by the ACME client. Add `@<ip>` to query `step_ca_acme_dns_resolver` |
| `dns name "..." not allowed` | The name is not allowed by `step_ca_policy` |
| `certificate signed by unknown authority` on a client | The Root CA certificate is not in the client's trust store |
