# Role: `smallstep/ca/root/renew`

Renews the **offline Root CA certificate** created by `smallstep/ca/root/create`, locally on the Ansible controller.

`step ca renew` cannot renew a root certificate, so the role issues a new self-signed certificate with `step certificate create --profile root-ca --key <existing key>`. The **private key and subject are kept**, so intermediate certificates already signed by this Root CA remain valid.

> [!IMPORTANT]
> This is not a key rotation. If the private key is compromised, create a new Root CA instead.

## Behaviour

1. Fails if the certificate or its private key is missing.
2. Runs `step certificate needs-renewal`; does nothing if the certificate is outside the `root_ca_renew_before` window (unless `root_ca_renew_force` is set).
3. Issues the new certificate in a temporary `/dev/shm` directory, which also holds the password file and is always removed.
4. Checks that subject and key are unchanged and that the new certificate is outside the renewal window. On failure, nothing is replaced.
5. Archives the old certificate as `<root_ca_filename>.<start date>.crt`, then installs the new one. The private key is never modified.

`--check` only reports whether a renewal is required.

## Variables

| Variable | Default | Description |
| --- | --- | --- |
| `env` | *(required)* | Environment name, used in task names |
| `root_ca_pwd` | `""` | Password of the existing private key (use Ansible Vault) |
| `root_ca_filename` | `"root_ca"` | Base filename of the certificate and key |
| `root_ca_validity` | `"87600h"` | Validity of the new certificate, from the renewal date |
| `root_ca_renew_before` | `"8760h"` | Renew when expiry is within this window (duration or percentage) |
| `root_ca_renew_force` | `false` | Renew regardless of remaining lifetime |
| `root_ca_local_cert_path` | `"../../../../assets/ca/root/{{ root_ca_filename }}.crt"` | Certificate path, relative to the playbook directory |
| `root_ca_local_key_path` | `"../../../../assets/ca/root/{{ root_ca_filename }}.key"` | Private key path, relative to the playbook directory |

The subject is read from the current certificate; `root_ca_name` is not used.

## Usage

```bash
# Report only
ansible-playbook playbooks/lab-01/smallstep/ca/root/renew.yml -e env=prod --ask-vault-pass --check
# Renew if needed
ansible-playbook playbooks/lab-01/smallstep/ca/root/renew.yml -e env=prod --ask-vault-pass
# Force
ansible-playbook playbooks/lab-01/smallstep/ca/root/renew.yml -e env=prod --ask-vault-pass -e root_ca_renew_force=true
```

## After a renewal

The new certificate has a new fingerprint. This role does not distribute it:

- replace `root_ca.crt` on the `step-ca` server and restart the service;
- install the new certificate in client trust stores before the old one expires;
- update the fingerprint used by `step ca bootstrap`.
