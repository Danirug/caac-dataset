from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys


def check_node_version(root):
    """Stop unless the local Node matches the pinned major version."""
    pin_path = root / ".nvmrc"

    if not pin_path.is_file():
        print(f"Node version pin not found: {pin_path}")
        return False

    required = pin_path.read_text(encoding="utf-8").strip()

    try:
        found = subprocess.run(
            ["node", "--version"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exception:
        print(f"Could not read the Node version: {exception}")
        return False

    if found.lstrip("v").split(".")[0] != required.split(".")[0]:
        print("The pinned Node version is not active.")
        print(f"  Node version found:    {found}")
        print(f"  Node version required: v{required}")
        print(f"Run nvm use in the dataset root, which reads {pin_path}.")
        return False

    return True


def main():
    dataset_root = Path(__file__).resolve().parent.parent
    catalogue_path = dataset_root / "scripts" / "projects.json"

    if not catalogue_path.is_file():
        print(f"Project catalogue not found: {catalogue_path}")
        return 1

    catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))

    def usage(message):
        """Explain how to call the script and which projects are known."""
        print(message)
        print("\nUsage: python3 scripts/check_baseline.py <project>")
        print("\nKnown projects:")

        for known in catalogue:
            print(f"  {known}")

        return 1

    if len(sys.argv) != 2:
        return usage("Exactly one project name is required.")

    project_name = sys.argv[1]

    if project_name not in catalogue:
        return usage(f"Unknown project: {project_name}")

    entry = catalogue[project_name]
    install = entry["install"]
    checks = entry["checks"]
    known_failures = entry.get("known_failures") or {}
    manager = install[0]

    # A typo here would silently disable the record of a known failure.
    unknown = [name for name in known_failures if name not in checks]

    if unknown:
        print(f"known_failures names checks that do not exist: {unknown}")
        return 1

    project = dataset_root / "projects" / project_name

    if not (project / "package.json").is_file():
        print(f"Project package.json not found in {project}")
        return 1

    for tool in ("node", manager, "git"):
        if shutil.which(tool) is None:
            print(f"Required command is unavailable: {tool}")
            return 1

    if not check_node_version(dataset_root):
        return 1

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    logs = (
        dataset_root
        / "baseline-reports"
        / project_name
        / timestamp
    )
    logs.mkdir(parents=True, exist_ok=False)

    print(f"Project: {project}")
    print(f"Logs: {logs}", flush=True)

    def run(name, command):
        """Run a command and display and save its output."""
        print(f"\nRunning {name}...", flush=True)

        log_path = logs / f"{name}.log"

        with log_path.open("w", encoding="utf-8") as log:
            log.write(f"Command: {' '.join(command)}\n")
            log.write(f"Working directory: {project}\n\n")
            log.flush()

            with subprocess.Popen(
                command,
                cwd=project,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            ) as process:
                for line in process.stdout:
                    print(line, end="", flush=True)
                    log.write(line)
                    log.flush()

                exit_code = process.wait()

            log.write(f"\nExit code: {exit_code}\n")

        print(f"{name}: exit code {exit_code}", flush=True)
        return exit_code

    def working_tree_status():
        """Return whether the project is clean, and the porcelain output."""
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=project,
            capture_output=True,
            text=True,
            check=True,
        )

        return not status.stdout.strip(), status.stdout

    environment_checks = [
        ("node-version", ["node", "--version"]),
        (f"{manager}-version", [manager, "--version"]),
        ("baseline-sha", ["git", "rev-parse", "HEAD"]),
        ("initial-git-status", ["git", "status", "--short"]),
    ]

    for name, command in environment_checks:
        if run(name, command) != 0:
            print(f"\nStopped because {name} failed.")
            print(f"Logs saved in {logs}")
            return 1

    # Record the current project state before installing dependencies.
    # A baseline run requires a clean tracked and untracked working tree.
    clean, status_output = working_tree_status()

    if not clean:
        print("\nThe project has local changes. Review them before running.")
        print(status_output)
        print(f"Logs saved in {logs}")
        return 1

    if run("install", install) != 0:
        print("\nDependency installation failed. Checks were not run.")
        print(f"Logs saved in {logs}")
        return 1

    results = {}

    # A check with no command is recorded as unavailable, never as a pass.
    for name, command in checks.items():
        if command is None:
            print(f"\nSkipping {name}: this project cannot run it.")
            results[name] = None
            continue

        results[name] = run(name, command)

    status_exit_code = run(
        "final-git-status",
        ["git", "status", "--short"],
    )

    # The checks must leave the project untouched, because samples are
    # diffed against this baseline.
    clean, status_output = working_tree_status()

    summary_lines = ["BASELINE CHECK SUMMARY"]
    recovered = []

    for name, exit_code in results.items():
        reason = known_failures.get(name)

        if exit_code is None:
            outcome = "UNAVAILABLE"
        elif reason and exit_code != 0:
            # A documented pre-existing failure does not invalidate the run.
            outcome = f"FAIL (known: {reason})"
        elif reason:
            # The project no longer fails, so the record is out of date.
            outcome = "PASS (was known failure)"
            recovered.append(name)
        else:
            outcome = "PASS" if exit_code == 0 else "FAIL"

        summary_lines.append(f"{name}: {outcome}")

    summary_lines.append(f"working-tree: {'CLEAN' if clean else 'CHANGED'}")
    summary_lines.append(f"Logs saved in {logs}")
    summary = "\n".join(summary_lines)

    (logs / "summary.txt").write_text(
        summary + "\n",
        encoding="utf-8",
    )

    print(f"\n{summary}", flush=True)

    if not clean:
        print("\nThe checks changed the project working tree.")
        print(status_output, flush=True)

    if recovered:
        print(
            f"\nThese checks no longer fail: {', '.join(recovered)}.\n"
            f"Remove them from known_failures in {catalogue_path}."
        )

    failed = any(
        code not in (0, None) and name not in known_failures
        for name, code in results.items()
    )

    if failed or recovered or status_exit_code != 0 or not clean:
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
