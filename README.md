# wspace

**Workspace Multiplexer** — One config, many tools.

wspace generates configuration files for multiple tools from a single YAML source. Define your workspaces once, get tmuxinator sessions, editor configs, desktop launchers, and more.

## Features

- **Tmuxinator** — Generate session configs with project-specific layouts
- **Emacs/Spacemacs** — Per-workspace editor profiles and desktop launchers
- **Desktop files** — Application launchers for each workspace
- **AIChat** — AI assistant sessions per project
- **Qutebrowser** — Browser profiles per workspace
- **Window managers** — Workspace definitions for i3, XMonad, Sway
- **Kubernetes** — Namespace management per workspace (k3d)

## Quick Start

1. Clone the repo:
   ```bash
   git clone https://github.com/ezeike/wspace.git
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Add to PATH:
   ```bash
   ln -s $(pwd)/wspace/wspace.py ~/.local/bin/wspace
   chmod +x wspace/wspace.py
   ```

4. Create your config:
   ```bash
   cp config.example.yaml config.yaml
   # Edit to add your workspaces
   ```

5. Generate configs:
   ```bash
   wspace
   ```

## Usage

```bash
wspace                    # Process all workspaces
wspace list               # List all workspaces
wspace switch <name>      # Switch to specific workspace
wspace --verbose, -v      # Enable verbose output
wspace --help, -h         # Show help
```

## Configuration

See `config.example.yaml` for a complete example.

### Workspace Properties

| Property | Type | Description |
|----------|------|-------------|
| `name` | string | Workspace identifier (required) |
| `display_name` | string | Human-readable name |
| `working_directory` | string | Project root path |
| `description` | string | Workspace description |
| `project` | string | Project grouping |
| `spacemacs` | bool | Generate Emacs profile (default: true) |
| `tmuxinator` | bool | Generate tmuxinator session |
| `qutebrowser` | bool | Generate Qutebrowser profile |
| `aichat` | object | AIChat session configuration |
| `k3d` | bool | Enable Kubernetes namespace |
| `wm_workspaces` | object | Window manager workspace config |

### Minimal Example

```yaml
environments:
  - name: "myproject"
    display_name: "My Project"
    working_directory: "~/projects/myproject"
    tmuxinator: true
```

### Full Example

```yaml
environments:
  - name: "webapp"
    display_name: "Web Application"
    working_directory: "~/projects/webapp"
    description: "Full-stack web application"

    spacemacs: true
    tmuxinator: true
    qutebrowser: true

    aichat:
      model: claude:claude-sonnet-4-5-20250929
      session: true

    wm_workspaces:
      1:
        name: "www"
        apps:
          - qutebrowser
      2:
        name: "term"
        apps:
          - wezterm -e tmuxinator webapp
      3:
        name: "code"
        apps:
          - emacsclient -s webapp --create-frame
```

## Integrations

| Integration | Output Location |
|-------------|-----------------|
| Tmuxinator | `~/.config/tmuxinator/<name>.yml` |
| Spacemacs | `~/env/<name>/emacs/` |
| Desktop files (Emacs) | `~/.local/share/applications/emacs-<name>.desktop` |
| Desktop files (Tmuxinator) | `~/.local/share/applications/tmuxinator-<name>.desktop` |
| Qutebrowser | `~/env/<name>/qutebrowser/` |
| AIChat | `~/.config/aichat/sessions/<name>.yaml` |
| K3d | `./k8s/<name>/namespace.yaml` |

## Templates

wspace uses Jinja2 templates to generate configuration files. Templates are located in the `templates/` directory and can be customized:

- `tmuxinator.yml` — Tmuxinator session template
- `emacs.desktop` — Emacs desktop file template
- `tmuxinator.desktop` — Tmuxinator desktop file template
- `qutebrowser.desktop` — Qutebrowser desktop file template
- `aichat_session.yaml` — AIChat session template
- `k3d/namespace.yaml` — Kubernetes namespace template

### Template Variables

All templates receive these context variables:

- `env` — Full environment dictionary
- `global` — Global configuration
- `name` — Environment name
- `display_name` — Human-readable name
- `working_dir` — Working directory path
- `description` — Environment description
- `project` — Project grouping
- `env_dir` — Environment directory path (`~/env/<name>`)

## Requirements

- Python 3.8+
- Jinja2
- PyYAML

## License

MIT
