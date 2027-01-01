# Role: `smallstep/ca/root/create`

Generates an **offline Smallstep (`step`) Root Certificate Authority (CA)** locally on the Ansible controller without ever placing the Root CA private key or password on a CA server.

The generated certificate and encrypted private key match the default input paths expected by `smallstep/step-ca/create-intermediate-ca`, allowing the CA server to run solely with an Intermediate CA key and its own separate password.

## Overview

All tasks run on `localhost` (`delegate_to: localhost`, `become: false`, `run_once: true`):

1. Checks whether `{{ root_ca_local_cert_path }}` and `{{ root_ca_local_key_path }}` already exist.
2. Asserts consistency: fails if only one of the two files exists (to avoid mismatched pairs or accidental overwrites).
3. When both files are absent:
   - Asserts that `root_ca_pwd` is defined, non-empty, and not set to the placeholder value `'changeIt'` (`no_log: true`).
   - Checks that the `step` CLI is available on the Ansible controller.
   - Creates the output directory(ies) with mode `"0700"`.
   - Inside a `block` / `always`:
     - Creates a temporary file in RAM (`/dev/shm`, `mode: "0600"`, `no_log: true`) via `ansible.builtin.tempfile`.
     - Renders `templates/password.j2` into that in-memory file (`no_log: true`).
     - Runs `step certificate create --profile root-ca --not-after {{ root_ca_validity }} --password-file <tmp>` using `argv:` (`no_log: true`) so the password is never exposed on the command line, in Ansible logs, or on disk.
     - Sets permissions to `0600` on the private key and `0644` on the certificate.
     - **Always** deletes the temporary password file from `/dev/shm`, even if generation fails.

## Role Structure

```text
playbooks/roles/smallstep/ca/root/create/
├── README.md
├── defaults/
│   └── main.yaml
├── files/
│   └── step-ca.service      # Legacy / unused by this offline role
├── handlers/
│   └── main.yaml            # Legacy / unused by this offline role
├── tasks/
│   └── main.yaml
├── templates/
│   └── password.j2
└── vars/
    └── main.yaml
```

> [!NOTE]
> Under this offline Root CA architecture, `files/step-ca.service` and `handlers/main.yaml` are no longer executed by `smallstep/ca/root/create`. Server deployment belongs to `smallstep/step-ca/create-intermediate-ca`.

## Prerequisites

- The `step` CLI installed on the Ansible controller.
- `/dev/shm` available as a writable `tmpfs` mount on the Ansible controller.
- Required variables defined:
  - `env`: environment name used in `step_ca_task_prefix` and default output paths (`assets/ca/{{ env | lower }}/...`).
  - `root_ca_pwd`: non-empty, non-default passphrase protecting the Root CA private key (recommended via Ansible Vault).

## Variables

### Role defaults (`defaults/main.yaml`)

| Variable | Default | Description |
| --- | --- | --- |
| `step_ca_task_prefix` | `"=== [{{ env }}] STEP CA (ROOT) ==="` | Prefix prepended to task display names |
| `root_ca_name` | `"Root CA name"` | Common name / display name of the Root CA |
| `root_ca_filename` | `"root_ca"` | Base filename (without `.crt` / `.key`) for the generated files |
| `root_ca_validity` | `"87600h"` | Root CA validity duration (default: 10 years) |
| `root_ca_pwd` | `""` | Password protecting the Root CA private key (required; override via Ansible Vault) |
| `root_ca_local_cert_path` | `"assets/ca/{{ env \| lower }}/{{ root_ca_filename }}.crt"` | Local path for the Root CA certificate on the controller |
| `root_ca_local_key_path` | `"assets/ca/{{ env \| lower }}/{{ root_ca_filename }}.key"` | Local path for the encrypted Root CA private key on the controller |

### Required external variables

| Variable | Used in | Description |
| --- | --- | --- |
| `env` | `step_ca_task_prefix`, default output paths | Environment name (lowercased in `assets/ca/{{ env \| lower }}/...`) |

## Generated Artifacts

| Path | Location | Mode | Notes |
| --- | --- | --- | --- |
| `{{ root_ca_local_cert_path }}` | Ansible controller | `0644` | Self-signed Root CA certificate (public) |
| `{{ root_ca_local_key_path }}` | Ansible controller | `0600` | Encrypted Root CA private key — **keep offline and never commit to Git** |

> [!WARNING]
> Ensure `*.key` (or `assets/ca/`) is excluded in `.gitignore` before committing changes, and back up `root_ca.key` in encrypted offline storage.

## Security Guarantees

- Neither the Root CA private key nor its password is copied to or stored on the CA server by this role.
- The Root CA password is written only to an ephemeral `0600` file in `/dev/shm` (RAM) during key generation and is removed in an `always:` block.
- All tasks touching the password use `no_log: true`.
- `step certificate create` receives `--password-file` via `argv:`, so the password never appears in process arguments (`/proc/*/cmdline`).

## Usage Example

```yaml
---
- name: Create offline Smallstep Root CA
  hosts: localhost
  connection: local
  gather_facts: false

  vars_files:
    - "../../group_vars/vault.yml"

  vars:
    env: "lab"

  roles:
    - role: "../roles/smallstep/ca/root/create"
      vars:
        root_ca_name: "Home Lab Root CA"
        root_ca_pwd: "{{ vault_root_ca_pwd }}"
        root_ca_filename: "root_ca"
        root_ca_validity: "87600h"
```

After generating the offline Root CA, run `smallstep/step-ca/create-intermediate-ca` to issue an Intermediate CA signed by this Root CA and deploy only the Intermediate CA to the server.
