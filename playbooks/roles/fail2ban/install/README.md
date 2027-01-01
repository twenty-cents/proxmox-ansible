# Role: `fail2ban/install`

Installs and configures **Fail2ban** on Debian/Ubuntu hosts, optionally with SMTP email alerts via **msmtp** and Gmail.

## Overview

When executed, the role performs the following steps in order:

1. Updates the APT cache (if older than 1 hour) and installs the `fail2ban` package.
2. When `fail2ban_msmtp_enabled` is `true`:
   - Installs `msmtp`, `msmtp-mta`, and `ca-certificates`.
   - Asserts that `fail2ban_gmail_user` and `fail2ban_gmail_app_password` are non-empty (`no_log: true`).
   - Ensures the `msmtp` log file exists with `root:adm` ownership and mode `0640` (preserving timestamps).
   - Renders `/etc/msmtprc` from `templates/msmtprc.j2` with `root:root` ownership and mode `0600` (`no_log: true`).
3. Renders `/etc/fail2ban/jail.local` from `templates/jail.local.j2` with `root:root` ownership and mode `0644`, notifying the `Restart fail2ban` handler on change.
4. Ensures the `fail2ban` service is in the desired state and boot enablement setting.

## Role Structure

```text
playbooks/roles/fail2ban/install/
├── README.md
├── defaults/main.yml
├── handlers/main.yml
├── tasks/main.yml
└── templates/
    ├── jail.local.j2
    └── msmtprc.j2
```

## Prerequisites

- Debian/Ubuntu target host with APT and privilege escalation (`become: true`).
- When `fail2ban_msmtp_enabled: true` (default), provide Gmail credentials (recommended via an Ansible Vault file such as `group_vars/vault.yml`):
  - `fail2ban_gmail_user`
  - `fail2ban_gmail_app_password`

## Variables

### General package and service settings

| Variable | Default | Description |
| --- | --- | --- |
| `fail2ban_package_name` | `"fail2ban"` | APT package name to install |
| `fail2ban_service_name` | `"fail2ban"` | Service name managed by `ansible.builtin.service` |
| `fail2ban_service_state` | `"started"` | Desired service state |
| `fail2ban_service_enabled` | `true` | Whether to enable the service at boot |

### Global `[DEFAULT]` settings (`jail.local`)

| Variable | Default | Description |
| --- | --- | --- |
| `fail2ban_bantime` | `"10m"` | Default ban duration |
| `fail2ban_findtime` | `"10m"` | Default failure detection window |
| `fail2ban_maxretry` | `5` | Default retry threshold before ban |
| `fail2ban_destemail` | `fail2ban_gmail_user` (fallback: `'root@localhost'`) | Alert recipient email address |
| `fail2ban_sender` | `fail2ban_gmail_user` (fallback: `'root@localhost'`) | Alert sender email address |
| `fail2ban_sendername` | `"Fail2ban ({{ inventory_hostname }})"` | Alert sender display name |
| `fail2ban_mta` | `"sendmail"` | Mail transfer agent used by Fail2ban |
| `fail2ban_action` | `"%(action_mwl)s"` | Ban action (ban + email + whois + log lines) |
| `fail2ban_backend` | `"auto"` | Log monitoring backend |
| `fail2ban_usedns` | `"warn"` | DNS lookup behavior for hostnames |

### `msmtp` + Gmail integration

| Variable | Default | Description |
| --- | --- | --- |
| `fail2ban_msmtp_enabled` | `true` | Enables `msmtp` installation and Gmail configuration |
| `fail2ban_msmtp_packages` | `["msmtp", "msmtp-mta", "ca-certificates"]` | APT packages required for `msmtp` |
| `fail2ban_gmail_user` | `""` | Gmail account address (required when `msmtp` is enabled) |
| `fail2ban_gmail_app_password` | `""` | Gmail app password (required when `msmtp` is enabled) |
| `fail2ban_msmtp_host` | `"smtp.gmail.com"` | SMTP server hostname |
| `fail2ban_msmtp_port` | `587` | SMTP server port |
| `fail2ban_msmtp_tls` | `true` | Enable TLS |
| `fail2ban_msmtp_starttls` | `true` | Enable STARTTLS |
| `fail2ban_msmtp_ca_file` | `"/etc/ssl/certs/ca-certificates.crt"` | Trusted CA certificate bundle |
| `fail2ban_msmtp_log_path` | `"/var/log/msmtp.log"` | Path to the `msmtp` log file |

### Jails (`fail2ban_jails`)

Default value:

```yaml
fail2ban_jails:
  - name: "sshd"
    enabled: true
    port: "ssh"
    filter: "sshd"
    logpath: "/var/log/auth.log"
    maxretry: 3
    bantime: "1h"
```

Supported keys per jail entry (rendered by `templates/jail.local.j2`):

| Key | Required | Description |
| --- | --- | --- |
| `name` | Yes | Jail section name (`[name]`) |
| `enabled` | Yes | Boolean rendered as `true` or `false` |
| `port` | No | Port or service name to ban |
| `filter` | No | Filter name |
| `logpath` | No | Path to monitored log file |
| `maxretry` | No | Jail-specific retry threshold |
| `bantime` | No | Jail-specific ban duration |
| `findtime` | No | Jail-specific detection window |
| `action` | No | Jail-specific action override |

## Deployed Files

| Path | Owner / Group | Mode | Condition | Handler |
| --- | --- | --- | --- | --- |
| `/etc/fail2ban/jail.local` | `root:root` | `0644` | Always | `Restart fail2ban` |
| `/etc/msmtprc` | `root:root` | `0600` | `fail2ban_msmtp_enabled: true` | — |
| `{{ fail2ban_msmtp_log_path }}` (`/var/log/msmtp.log`) | `root:adm` | `0640` | `fail2ban_msmtp_enabled: true` | — |

## Handlers

- **`Restart fail2ban`**: restarts `{{ fail2ban_service_name }}` via `ansible.builtin.service` when `/etc/fail2ban/jail.local` changes.

## Tags

| Tag | Tasks |
| --- | --- |
| `fail2ban` | All tasks in the role |
| `fail2ban_install` | Update APT cache and install Fail2ban |
| `fail2ban_mail` | Install `msmtp`, validate Gmail credentials, prepare log file, deploy `/etc/msmtprc` |
| `fail2ban_config` | Generate `/etc/fail2ban/jail.local` |
| `fail2ban_service` | Ensure Fail2ban service is started and enabled at boot |

## Usage Examples

### Standard installation (with Gmail alerts from vault)

```yaml
---
- name: Fail2ban - Install
  hosts: lab
  become: true

  vars_files:
    - "../../group_vars/vault.yml"

  roles:
    - role: "../roles/fail2ban/install"
      vars:
        fail2ban_bantime: "2h"
        fail2ban_maxretry: 3
        fail2ban_jails:
          - name: "sshd"
            enabled: true
            port: "ssh"
            maxretry: 3
            bantime: "24h"
          - name: "recidive"
            enabled: true
            bantime: "1w"
            findtime: "1d"
            maxretry: 5
```

### Installation without `msmtp` / Gmail

```yaml
  roles:
    - role: "../roles/fail2ban/install"
      vars:
        fail2ban_msmtp_enabled: false
```

### Run only the jail configuration

```bash
ansible-playbook "./playbooks/fail2ban/install.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key \
  --ask-vault-pass \
  --tags fail2ban_config
```
