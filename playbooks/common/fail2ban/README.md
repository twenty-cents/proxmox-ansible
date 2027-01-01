# Ansible Playbooks — Fail2ban

Ansible playbooks and role to install, configure, and manage the `fail2ban` service (with email alerts via `msmtp` + Gmail) on hosts in the `lab` group.

## Structure

```text
playbooks/
├── fail2ban/
│   ├── README.md
│   ├── install.yml        # Install and configure Fail2ban (+ msmtp/Gmail)
│   ├── start.yml          # Start and enable fail2ban at boot
│   ├── stop.yml           # Stop and disable fail2ban at boot
│   └── status.yml         # Colored display of the service state and status
└── roles/
    └── fail2ban/
        └── install/
            ├── README.md
            ├── defaults/main.yml
            ├── handlers/main.yml
            ├── tasks/main.yml
            └── templates/
                ├── jail.local.j2
                └── msmtprc.j2
```

## Prerequisites

- Inventory configured (e.g., `prod`, `[lab]` group).
- Encrypted `group_vars/vault.yml` file (ignored by Git) defining Gmail credentials when `fail2ban_msmtp_enabled: true`:
  - `fail2ban_gmail_user`
  - `fail2ban_gmail_app_password`
- Callback plugin `callback_plugins/service_status_color.py` enabled in `ansible.cfg` (`callbacks_enabled=service_status_color`) for colored output in `status.yml`.

## Playbooks

Run the commands below from the repository root (`proxmox-ansible/`).

### 1. Install and configure (`install.yml`)

Installs Fail2ban, configures `msmtp` for Gmail alerts, deploys `/etc/fail2ban/jail.local`, starts the service, and enables it at boot.

```bash
ansible-playbook "./playbooks/fail2ban/install.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key \
  --ask-vault-pass
```

Overrides set by `install.yml`:

- `fail2ban_bantime`: `"2h"`
- `fail2ban_maxretry`: `3`
- `fail2ban_jails`:
  - `sshd` (`enabled: true`, `port: "ssh"`, `maxretry: 3`, `bantime: "24h"`)
  - `recidive` (`enabled: true`, `bantime: "1w"`, `findtime: "1d"`, `maxretry: 5`)

The playbook loads `../../group_vars/vault.yml` (path relative to the playbook directory).

### 2. Start (`start.yml`)

Starts `fail2ban` and enables it at boot (`state: started`, `enabled: true`).

```bash
ansible-playbook "./playbooks/fail2ban/start.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key
```

### 3. Stop (`stop.yml`)

Stops `fail2ban` and disables it at boot (`state: stopped`, `enabled: false`).

```bash
ansible-playbook "./playbooks/fail2ban/stop.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key
```

### 4. Check status (`status.yml`)

Queries all hosts in the `lab` group in read-only mode using `ansible.builtin.service_facts` (`gather_facts: false`), then displays `state` and `status` via the `service_status_color` callback:

- **Green**: `state=running`, `status=enabled`
- **Red**: any other value (`stopped`, `disabled`, `unknown`, `service not installed`)

```bash
ansible-playbook "./playbooks/fail2ban/status.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key
```

## Role `../roles/fail2ban/install`

Full role documentation is available in [`playbooks/roles/fail2ban/install/README.md`](../../roles/fail2ban/install/README.md).

### Main variables (`defaults/main.yml`)

| Variable | Default | Description |
| --- | --- | --- |
| `fail2ban_package_name` | `"fail2ban"` | APT package name |
| `fail2ban_service_name` | `"fail2ban"` | systemd service name |
| `fail2ban_service_state` | `"started"` | Desired service state |
| `fail2ban_service_enabled` | `true` | Enable service at boot |
| `fail2ban_bantime` | `"10m"` | Default ban duration |
| `fail2ban_findtime` | `"10m"` | Default failure detection window |
| `fail2ban_maxretry` | `5` | Maximum retries before ban |
| `fail2ban_gmail_user` | `""` | Gmail address used by `msmtp` (set in vault) |
| `fail2ban_gmail_app_password` | `""` | Gmail app password (set in vault) |
| `fail2ban_destemail` | `fail2ban_gmail_user` (or `root@localhost`) | Alert recipient address |
| `fail2ban_sender` | `fail2ban_gmail_user` (or `root@localhost`) | Alert sender address |
| `fail2ban_sendername` | `"Fail2ban ({{ inventory_hostname }})"` | Alert sender display name |
| `fail2ban_mta` | `"sendmail"` | Mail transfer agent |
| `fail2ban_action` | `"%(action_mwl)s"` | Fail2ban action (ban + email + whois + logs) |
| `fail2ban_backend` | `"auto"` | Log monitoring backend |
| `fail2ban_usedns` | `"warn"` | DNS resolution for banned hosts |
| `fail2ban_msmtp_enabled` | `true` | Enable `msmtp` installation and configuration |
| `fail2ban_msmtp_packages` | `["msmtp", "msmtp-mta", "ca-certificates"]` | APT packages for mail alerts |
| `fail2ban_msmtp_host` | `"smtp.gmail.com"` | SMTP host |
| `fail2ban_msmtp_port` | `587` | SMTP port |
| `fail2ban_msmtp_tls` | `true` | Enable TLS |
| `fail2ban_msmtp_starttls` | `true` | Enable STARTTLS |
| `fail2ban_msmtp_ca_file` | `"/etc/ssl/certs/ca-certificates.crt"` | TLS CA bundle path |
| `fail2ban_msmtp_log_path` | `"/var/log/msmtp.log"` | `msmtp` log file path |
| `fail2ban_jails` | `[sshd]` | List of jails to render in `jail.local` |

### Deployed files

- `/etc/fail2ban/jail.local` (`root:root`, `0644`) — notifies the `Restart fail2ban` handler on change.
- `/etc/msmtprc` (`root:root`, `0600`, `no_log: true`) — when `fail2ban_msmtp_enabled: true`.
- `/var/log/msmtp.log` (`root:adm`, `0640`) — when `fail2ban_msmtp_enabled: true`.

### Available tags (`../roles/fail2ban/install`)

| Tag | Tasks covered |
| --- | --- |
| `fail2ban` | All role tasks |
| `fail2ban_install` | Update APT cache and install the `fail2ban` package |
| `fail2ban_mail` | Install `msmtp`, validate Gmail credentials, prepare log file, and deploy `/etc/msmtprc` |
| `fail2ban_config` | Render `/etc/fail2ban/jail.local` |
| `fail2ban_service` | Start and enable the `fail2ban` service |

Example to re-deploy only the jail configuration:

```bash
ansible-playbook "./playbooks/fail2ban/install.yml" \
  -i prod \
  --user=ansible \
  --private-key ~/.ssh/ansible-key \
  --ask-vault-pass \
  --tags fail2ban_config
```
