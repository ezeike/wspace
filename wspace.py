#!/usr/bin/env python3
"""
wspace - Workspace Multiplexer

A workspace multiplexer that generates configuration files for multiple tools
from a single YAML source. Define your workspaces once, get tmuxinator sessions,
editor configs, desktop launchers, and more.

https://github.com/ezeike/wspace
"""

import json
import os
import subprocess
import sys
import yaml
from pathlib import Path
from typing import Dict, List, Any

try:
    from jinja2 import Environment, FileSystemLoader, Template
except ImportError:
    print("Error: jinja2 not found. Install with: pip install jinja2")
    sys.exit(1)


class EnvironmentProcessor:
    """Processes environment configurations and executes corresponding actions."""

    def __init__(self, config_file: str = "config.yaml", verbose: bool = False):
        """Initialize with the path to the environments configuration file."""
        self.script_dir = Path(__file__).resolve().parent
        self.config_file = self.script_dir / config_file
        self.environments = []
        self.global_config = {}
        self.templates = {}
        self.verbose = verbose

    def load_config(self) -> None:
        """Load the environments configuration from YAML file."""
        try:
            with open(self.config_file, "r") as file:
                config = yaml.safe_load(file)

            self.environments = config.get("environments", [])
            self.global_config = config.get("global", {})
            self.templates = config.get("templates", {})

            print(
                f"Loaded {len(self.environments)} environments from {self.config_file}"
            )

        except FileNotFoundError:
            print(f"Error: Configuration file {self.config_file} not found")
            sys.exit(1)
        except yaml.YAMLError as e:
            print(f"Error parsing YAML file: {e}")
            sys.exit(1)

    def cleanup_emacs_desktop_files(self) -> None:
        """Remove all existing emacs desktop files before regeneration."""
        desktop_dir = Path.home() / ".local" / "share" / "applications"

        if not desktop_dir.exists():
            return

        # Find and remove all emacs-*.desktop files
        for desktop_file in desktop_dir.glob("emacs-*.desktop"):
            try:
                desktop_file.unlink()
            except Exception as e:
                print(f"Warning: Could not remove {desktop_file.name}: {e}")

    def cleanup_tmuxinator_configs(self) -> None:
        """Remove tmuxinator configs for configured environments before regeneration."""
        tmuxinator_dir = Path.home() / ".config" / "tmuxinator"

        if not tmuxinator_dir.exists():
            return

        # Only remove configs matching configured environment names
        for env in self.environments:
            env_name = env.get("name")
            if not env_name:
                continue

            config_file = tmuxinator_dir / f"{env_name}.yml"
            if config_file.exists():
                try:
                    config_file.unlink()
                except Exception as e:
                    print(f"Warning: Could not remove {config_file.name}: {e}")

    def process_spacemacs_action(self, env: Dict[str, Any]) -> None:
        """Process the spacemacs property by generating emacs desktop file from template and creating emacs profile directory."""
        # Default to True (opt-out) - must explicitly set to False to skip
        if not env.get("spacemacs", True):
            return

        # Validate required fields
        env_name = env.get("name")
        if not env_name:
            print("  ✗ Spacemacs: Environment missing 'name' field")
            return

        working_dir = env.get("working_directory")
        if not working_dir:
            if self.verbose:
                print(f"  ! Spacemacs: '{env_name}' missing 'working_directory', using home")
            working_dir = str(Path.home())

        if self.verbose:
            print(f"  Processing spacemacs for: {env_name}")

        # Create emacs profile directory
        emacs_profiles_dir = Path.home() / "env" / env_name / "emacs"
        emacs_profiles_dir.mkdir(parents=True, exist_ok=True)

        if self.verbose:
            print(f"    Profile dir: {emacs_profiles_dir}")

        # Generate desktop file using Jinja2
        template_path = self.script_dir / "templates" / "emacs.desktop"
        output_dir = Path.home() / ".local" / "share" / "applications"
        output_file = output_dir / f"emacs-{env_name}.desktop"

        if not template_path.exists():
            print(f"  ✗ Spacemacs: Template {template_path} not found")
            return

        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            if self.verbose:
                print(f"    Template: {template_path}")
                print(f"    Desktop file: {output_file}")

            # Load template
            with open(template_path, "r") as f:
                template_content = f.read()

            # Create Jinja2 environment
            jinja_env = Environment(
                trim_blocks=True,
                lstrip_blocks=True
            )

            # Create template
            template = jinja_env.from_string(template_content)

            # Create template context with full environment access
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "name": env_name,
                "display_name": env.get("display_name", env_name),
                "working_dir": working_dir,
                "description": env.get("description", ""),
                "project": env.get("project", ""),
                "env_dir": str(Path.home() / "env" / env_name),
            }

            # Render template
            rendered_content = template.render(**context)

            if self.verbose:
                print(f"    Rendered content preview:")
                print(f"      {rendered_content[:200]}...")

            # Write output file
            with open(output_file, "w") as f:
                f.write(rendered_content)

            print(f"  ✓ Spacemacs: {env_name}")

        except Exception as e:
            print(f"  ✗ Spacemacs error: {env_name} ({e})")

    def process_tmuxinator_action(self, env: Dict[str, Any]) -> None:
        """Process the tmuxinator property by generating tmuxinator config from template."""
        if not env.get("tmuxinator", False):  # Default to True if not specified
            return

        env_name = env["name"]
        template_path = self.script_dir / "templates" / "tmuxinator.yml"
        output_dir = Path.home() / ".config" / "tmuxinator"
        output_file = output_dir / f"{env_name}.yml"

        # Check if template exists
        if not template_path.exists():
            print(
                f"Warning: Template {template_path} not found, skipping tmuxinator action for {env_name}"
            )
            return

        # Ensure output directory exists
        output_dir.mkdir(exist_ok=True)

        try:
            # Load template
            with open(template_path, "r") as f:
                template_content = f.read()

            # Create Jinja2 environment with custom filters and whitespace control
            jinja_env = Environment(
                trim_blocks=True,  # Remove newlines after block tags
                lstrip_blocks=True,  # Remove leading whitespace before block tags
            )

            def yaml_filter(value):
                """Convert Python object to YAML string."""
                return yaml.dump(value, default_flow_style=False).rstrip()

            jinja_env.filters["toyaml"] = yaml_filter

            # Create Jinja2 template
            template = jinja_env.from_string(template_content)

            aichat_config = env.get("aichat", {})
            # Create template context with full environment access
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "name": env["name"],
                "display_name": env.get("display_name", env["name"]),
                "working_dir": env.get("working_directory", "~/"),
                "language": env.get("language", ""),
                "description": env.get("description", ""),
                "project": env.get("project", ""),
                "aichat": aichat_config,
                "aichat_model": aichat_config.get("model", "openai:gpt-4o"),
                "tmuxinator_windows_start": env.get("tmuxinator_windows_start", []),
                "tmuxinator_windows": env.get("tmuxinator_windows", []),
                "tmuxinator_windows_end": env.get("tmuxinator_windows_end", []),
                "wm_workspace_names": env.get("wm_workspace_names", {}),
                "env_dir": str(Path.home() / "env" / env["name"]),
            }

            # Render template
            rendered_content = template.render(**context)

            # Write output file
            with open(output_file, "w") as f:
                f.write(rendered_content)

            # Generate desktop file for tmuxinator session
            self._generate_tmuxinator_desktop_file(env, context)

            print(f"  ✓ Tmuxinator: {env_name}")

        except Exception as e:
            print(f"  ✗ Tmuxinator error: {env_name} ({e})")

    def _generate_tmuxinator_desktop_file(
        self, env: Dict[str, Any], context: Dict[str, Any]
    ) -> None:
        """Generate desktop file for tmuxinator session."""
        env_name = env["name"]
        desktop_template_path = self.script_dir / "templates" / "tmuxinator.desktop"
        desktop_output_dir = Path.home() / ".local" / "share" / "applications"
        desktop_output_file = desktop_output_dir / f"tmuxinator-{env_name}.desktop"

        # Check if desktop template exists
        if not desktop_template_path.exists():
            return  # Silently skip if template doesn't exist

        try:
            # Load desktop template
            with open(desktop_template_path, "r") as f:
                desktop_template_content = f.read()

            # Create Jinja2 environment
            jinja_env = Environment(trim_blocks=True, lstrip_blocks=True)

            # Create desktop template
            desktop_template = jinja_env.from_string(desktop_template_content)

            # Render desktop template with same context
            desktop_rendered_content = desktop_template.render(**context)

            # Ensure output directory exists
            desktop_output_dir.mkdir(parents=True, exist_ok=True)

            # Write desktop file
            with open(desktop_output_file, "w") as f:
                f.write(desktop_rendered_content)

        except Exception:
            # Silently ignore desktop file generation errors
            pass

    def process_chromium_datadir_action(self, env: Dict[str, Any]) -> None:
        """Process the chromium-datadir property by generating chromium desktop file from template."""
        if not env.get("chromium-datadir", False):  # Default to False if not specified
            return

        env_name = env["name"]
        template_path = self.script_dir / "templates" / "chromium-datadir.desktop"
        output_dir = Path.home() / ".local" / "share" / "applications"
        output_file = output_dir / f"chromium-{env_name}.desktop"

        # Check if template exists
        if not template_path.exists():
            print(
                f"Warning: Template {template_path} not found, skipping chromium-datadir action for {env_name}"
            )
            return

        # Ensure output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Load template
            with open(template_path, "r") as f:
                template_content = f.read()

            # Create Jinja2 environment with custom filters and whitespace control
            jinja_env = Environment(
                trim_blocks=True,  # Remove newlines after block tags
                lstrip_blocks=True,  # Remove leading whitespace before block tags
            )

            def yaml_filter(value):
                """Convert Python object to YAML string."""
                return yaml.dump(value, default_flow_style=False).rstrip()

            jinja_env.filters["toyaml"] = yaml_filter

            # Create Jinja2 template
            template = jinja_env.from_string(template_content)

            # Create template context with full environment access
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "name": env["name"],
                "display_name": env.get("display_name", env["name"]),
                "working_dir": env.get("working_directory", "~/"),
                "description": env.get("description", ""),
                "language": env.get("language", ""),
                "project": env.get("project", ""),
                "wm_workspace_names": env.get("wm_workspace_names", {}),
                "env_dir": str(Path.home() / "env" / env["name"]),
            }

            # Render template
            rendered_content = template.render(**context)

            # Write output file
            with open(output_file, "w") as f:
                f.write(rendered_content)

            print(f"  ✓ Chromium: {env_name}")

        except Exception as e:
            print(f"  ✗ Chromium error: {env_name} ({e})")

    def process_qutebrowser_action(self, env: Dict[str, Any]) -> None:
        """Process the qutebrowser property by creating qutebrowser environment directory and desktop file."""
        if not env.get("qutebrowser", False):
            return

        env_name = env["name"]
        
        # Create qutebrowser environment directory
        qutebrowser_dir = Path.home() / "env" / env_name / "qutebrowser"
        qutebrowser_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate desktop file for qutebrowser
        self._generate_qutebrowser_desktop_file(env)
        
        print(f"  ✓ Qutebrowser: {env_name}")

    def _generate_qutebrowser_desktop_file(self, env: Dict[str, Any]) -> None:
        """Generate desktop file for qutebrowser."""
        env_name = env['name']
        desktop_template_path = self.script_dir / 'templates' / 'qutebrowser.desktop'
        desktop_output_dir = Path.home() / '.local' / 'share' / 'applications'
        desktop_output_file = desktop_output_dir / f'qutebrowser-{env_name}.desktop'

        # Check if desktop template exists
        if not desktop_template_path.exists():
            return  # Silently skip if template doesn't exist

        try:
            # Load desktop template
            with open(desktop_template_path, 'r') as f:
                desktop_template_content = f.read()

            # Create Jinja2 environment
            jinja_env = Environment(
                trim_blocks=True,
                lstrip_blocks=True
            )

            # Create desktop template
            desktop_template = jinja_env.from_string(desktop_template_content)

            # Create template context with full environment access
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "name": env["name"],
                "display_name": env.get("display_name", env["name"]),
                "working_dir": env.get("working_directory", "~/"),
                "description": env.get("description", ""),
                "language": env.get("language", ""),
                "project": env.get("project", ""),
                "wm_workspace_names": env.get("wm_workspace_names", {}),
                "env_dir": str(Path.home() / "env" / env["name"]),
            }

            # Render desktop template
            desktop_rendered_content = desktop_template.render(**context)
            
            # Ensure output directory exists
            desktop_output_dir.mkdir(parents=True, exist_ok=True)
            
            # Write desktop file
            with open(desktop_output_file, 'w') as f:
                f.write(desktop_rendered_content)
                
        except Exception:
            # Silently ignore desktop file generation errors
            pass

    def process_aichat_action(self, env: Dict[str, Any]) -> None:
        """Process the aichat property by generating aichat session config from template."""
        # Check if aichat property exists (any truthy value triggers session creation)
        if not env.get("aichat", False):
            return

        env_name = env["name"]
        template_path = self.script_dir / "templates" / "aichat_session.yaml"
        output_dir = Path.home() / ".config" / "aichat" / "sessions"
        output_file = output_dir / f"{env_name}.yaml"

        # Check if template exists
        if not template_path.exists():
            print(
                f"Warning: Template {template_path} not found, skipping aichat action for {env_name}"
            )
            return

        # Ensure output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Load template
            with open(template_path, "r") as f:
                template_content = f.read()

            # Create Jinja2 environment with custom filters and whitespace control
            jinja_env = Environment(
                trim_blocks=True,  # Remove newlines after block tags
                lstrip_blocks=True,  # Remove leading whitespace before block tags
            )

            def yaml_filter(value):
                """Convert Python object to YAML string."""
                return yaml.dump(value, default_flow_style=False).rstrip()

            jinja_env.filters["toyaml"] = yaml_filter

            # Create Jinja2 template
            template = jinja_env.from_string(template_content)

            # Create template context with full environment access
            aichat_config = env.get("aichat", {})
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "name": env["name"],
                "display_name": env.get("display_name", env["name"]),
                "working_dir": env.get("working_directory", "~/"),
                "description": env.get("description", ""),
                "language": env.get("language", ""),
                "project": env.get("project", ""),
                "aichat": aichat_config,
                "aichat_model": aichat_config.get("model", "openai:gpt-4o"),
                "wm_workspace_names": env.get("wm_workspace_names", {}),
                "env_dir": str(Path.home() / "env" / env["name"]),
            }

            # Render template
            rendered_content = template.render(**context)

            # Write output file
            with open(output_file, "w") as f:
                f.write(rendered_content)

            print(f"  ✓ AIChat: {env_name}")

        except Exception as e:
            print(f"  ✗ AIChat error: {env_name} ({e})")

    def process_k3d_action(self, env: Dict[str, Any]) -> None:
        """Process k3d configuration for environment."""
        if not env.get("k3d", False):
            return

        env_name = env["name"]

        # Get namespace name (default to env name)
        namespace = env.get("k3d_namespace", env_name)

        # Generate namespace manifest from template
        template_path = self.script_dir / "templates" / "k3d" / "namespace.yaml"
        if not template_path.exists():
            print(f"Warning: k3d template not found at {template_path}")
            return

        # Create output directory for k8s manifests
        output_dir = self.script_dir / "k8s" / env_name
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Load template
            with open(template_path, "r") as f:
                template_content = f.read()

            # Create Jinja2 environment
            jinja_env = Environment(
                trim_blocks=True,
                lstrip_blocks=True
            )

            # Create Jinja2 template
            template = jinja_env.from_string(template_content)

            # Create template context
            context = {
                "env": env,
                "global": self.global_config,
                "templates": self.templates,
                "namespace": namespace,
                "name": env_name,
                "display_name": env.get("display_name", env_name),
                "working_dir": env.get("working_directory", "~/"),
                "description": env.get("description", ""),
                "project": env.get("project", ""),
            }

            # Render template
            rendered_content = template.render(**context)

            # Write output file
            output_file = output_dir / "namespace.yaml"
            with open(output_file, "w") as f:
                f.write(rendered_content)

            print(f"  ✓ K3d namespace: {namespace}")

            # Optional: Apply the namespace
            if env.get("k3d_auto_apply", False):
                try:
                    subprocess.run(
                        ["kubectl", "apply", "-f", str(output_file)],
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    print(f"  ✓ Applied namespace: {namespace}")
                except subprocess.CalledProcessError as e:
                    print(f"  ✗ Failed to apply namespace: {e.stderr}")
                except FileNotFoundError:
                    print(f"  ✗ kubectl not found, skipping auto-apply")

        except Exception as e:
            print(f"  ✗ K3d error: {env_name} ({e})")

    def switch_to_environment(self, env: Dict[str, Any]) -> None:
        """Switch to an environment by executing environment-specific tasks."""
        env_name = env.get("name", "unknown")

        if not env_name or env_name == "unknown":
            print("  ✗ Error: Environment missing required 'name' field")
            return

        # Rename workspaces if wm_workspace_names is defined
        self.rename_workspaces(env)

    def get_current_workspaces(self) -> List[Dict[str, Any]]:
        """Get current i3 workspace information using i3-msg and jq."""
        try:
            cmd = "i3-msg -t get_workspaces"
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, check=True
            )

            # Parse the JSON array directly
            workspaces_data = json.loads(result.stdout)

            # Extract only the fields we need: name, visible, focused
            workspaces = []
            for ws in workspaces_data:
                workspaces.append(
                    {
                        "name": ws["name"],
                        "visible": ws["visible"],
                        "focused": ws["focused"],
                    }
                )
            return workspaces

        except subprocess.CalledProcessError as e:
            return []
        except json.JSONDecodeError as e:
            return []
        except Exception as e:
            return []

    def rename_workspaces(self, env: Dict[str, Any]) -> None:
        """Rename i3 workspaces based on wm_workspace_names mapping."""
        workspace_names = env.get("wm_workspace_names", {})

        if not workspace_names:
            return

        env_name = env["name"]

        # Get current workspace state
        current_workspaces = self.get_current_workspaces()

        for workspace_num, workspace_name in workspace_names.items():
            try:
                # Find current workspace name that matches this number
                current_name = None
                for ws in current_workspaces:
                    ws_name = ws["name"]
                    # Check if workspace name starts with our target number or equals the number
                    if ws_name.startswith(f"{workspace_num}:") or ws_name == str(
                        workspace_num
                    ):
                        current_name = ws_name
                        break

                # Use current name if found, otherwise fallback to number
                source_name = current_name if current_name else str(workspace_num)
                target_name = f"{workspace_num}:{workspace_name}"

                # Skip if already correctly named
                if source_name == target_name:
                    continue

                # Execute rename command using current name
                cmd = f'i3-msg \'rename workspace "{source_name}" to "{target_name}"\''
                result = subprocess.run(
                    cmd, shell=True, capture_output=True, text=True, check=True
                )

                print(f"  ✓ Workspace {workspace_num}: {workspace_name}")

            except subprocess.CalledProcessError as e:
                print(f"  ✗ Workspace {workspace_num} failed: {e}")
            except Exception as e:
                print(f"  ✗ Workspace {workspace_num} error: {e}")

    def process_environment(self, env: Dict[str, Any]) -> None:
        """Process a single environment configuration."""
        env_name = env.get("name", "unknown")

        # Validate required fields
        if not env_name or env_name == "unknown":
            print("  ✗ Error: Environment missing required 'name' field")
            return

        # Process spacemacs action
        self.process_spacemacs_action(env)

        # Process tmuxinator action
        self.process_tmuxinator_action(env)

        # Process chromium-datadir action
        self.process_chromium_datadir_action(env)

        # Process qutebrowser action
        self.process_qutebrowser_action(env)

        # Process aichat action
        self.process_aichat_action(env)

        # Process k3d action
        self.process_k3d_action(env)

    def process_all_environments(self) -> None:
        """Process all environments in the configuration."""
        if not self.environments:
            print("No environments found to process")
            return

        # Clean up old emacs desktop files before generating new ones
        self.cleanup_emacs_desktop_files()

        # Clean up tmuxinator configs for configured environments
        self.cleanup_tmuxinator_configs()

        for env in self.environments:
            self.process_environment(env)

    def switch_environment(self, env_name: str) -> None:
        """Switch to a specific environment by name."""
        # Find the environment
        target_env = None
        for env in self.environments:
            if env.get("name") == env_name:
                target_env = env
                break

        if not target_env:
            print(f"Error: Environment '{env_name}' not found")
            print("Available environments:")
            for env in self.environments:
                print(f"  - {env.get('name', 'unknown')}")
            return

        print(f"Switching to: {env_name}")
        self.switch_to_environment(target_env)

    def list_environments(self) -> None:
        """List all available environments."""
        if not self.environments:
            print("No environments found")
            return

        print("Available environments:")
        print("-" * 75)
        print(f"{'Name':20} | {'Project':12} | {'Language':10} | {'Display Name'}")
        print("-" * 75)

        for env in self.environments:
            name = env.get("name", "unknown")
            display_name = env.get("display_name", name)
            language = env.get("language", "")
            project = env.get("project", "unknown")

            print(f"{name:20} | {project:12} | {language:10} | {display_name}")


def main():
    """Main entry point."""
    # Change to script's directory to ensure relative paths work
    # Resolve symlinks first to get actual script location
    os.chdir(Path(__file__).resolve().parent)

    # Parse verbose flag
    verbose = False
    args = [arg for arg in sys.argv[1:] if not arg.startswith('-')]
    flags = [arg for arg in sys.argv[1:] if arg.startswith('-')]

    if '--verbose' in flags or '-v' in flags:
        verbose = True

    processor = EnvironmentProcessor(verbose=verbose)

    # Handle command line arguments
    if len(args) > 0:
        command = args[0].lower()

        if command in ["help"] or "--help" in flags or "-h" in flags:
            print("wspace - Workspace Multiplexer")
            print("")
            print("Usage:")
            print("  wspace                    # Process all workspaces")
            print("  wspace list               # List all workspaces")
            print("  wspace switch <name>      # Switch to specific workspace")
            print("  wspace --verbose, -v      # Enable verbose output")
            print("  wspace --help, -h         # Show this help")
            return

        elif command == "list":
            processor.load_config()
            processor.list_environments()
            return

        elif command == "switch":
            if len(args) < 2:
                print("Error: switch command requires an environment name")
                print("Usage: envman switch <env_name>")
                return

            env_name = args[1]
            processor.load_config()
            processor.switch_environment(env_name)
            return
        else:
            print(f"Unknown command: {command}")
            print("Use 'wspace --help' for usage information")
            return

    # Check if only flags were passed (e.g., just --help)
    elif len(flags) > 0 and ("--help" in flags or "-h" in flags):
        print("wspace - Workspace Multiplexer")
        print("")
        print("Usage:")
        print("  wspace                    # Process all workspaces")
        print("  wspace list               # List all workspaces")
        print("  wspace switch <name>      # Switch to specific workspace")
        print("  wspace --verbose, -v      # Enable verbose output")
        print("  wspace --help, -h         # Show this help")
        return

    # Default action: process all environments
    processor.load_config()
    processor.process_all_environments()


if __name__ == "__main__":
    main()
