from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile

# check_node_version is shared with the baseline script rather than copied,
# so every script in this repository enforces the same Node pin.
from check_baseline import check_node_version


# A change to any of these means the dependency tree is no longer the one
# installed in the submodule, so the project's own install must be run.
MANIFESTS = (
    "package.json",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "yarn.lock",
)


def sample_identity(root, patch_path, overrides):
    """Resolve project, task and sample id for a patch.

    The dataset layout is samples/<project>/<task>/<sample_id>.patch, and
    the identity is read from that path. A patch held outside samples/ has
    no identity to read, so one must be supplied; that is how the tool is
    exercised without adding a file to the dataset.
    """
    if any(overrides):
        if not all(overrides):
            return None, (
                "--project, --task and --sample-id must be given together."
            )

        project_name, task_id, sample_id = overrides
        return (project_name, task_id, sample_id), None

    samples = root / "samples"

    try:
        relative = patch_path.relative_to(samples)
    except ValueError:
        return None, (
            f"Patch is not inside {samples}, so its project, task and "
            "sample id cannot be read from its path. Pass --project, "
            "--task and --sample-id."
        )

    if len(relative.parts) != 3 or relative.suffix != ".patch":
        return None, (
            "Expected samples/<project>/<task>/<sample_id>.patch, "
            f"found samples/{relative}"
        )

    project_name, task_id, filename = relative.parts
    return (project_name, task_id, filename[: -len(".patch")]), None


def read_numstat(output):
    """Per-file added and removed line counts from git apply --numstat."""
    files = []

    for line in output.splitlines():
        if not line.strip():
            continue

        fields = line.split("\t")

        if len(fields) < 3:
            return None, f"Could not read numstat line: {line!r}"

        added, removed, path = fields[0], fields[1], "\t".join(fields[2:])
        binary = added == "-" or removed == "-"

        files.append({
            "path": path,
            "added": None if binary else int(added),
            "removed": None if binary else int(removed),
            "binary": binary,
        })

    return files, None


def active_violations(violations):
    """Violations still in force.

    --ignore-known does not drop a known edge from the report; it
    re-severities it to "ignore" and excludes it from the exit code.
    Those edges are recorded evidence, not remaining violations.
    """
    return [
        finding
        for finding in violations
        if finding["rule"]["severity"] != "ignore"
    ]


def main():
    root = Path(__file__).resolve().parent.parent
    catalogue_path = root / "scripts" / "projects.json"

    if not catalogue_path.is_file():
        print(f"Project catalogue not found: {catalogue_path}")
        return 1

    catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))

    def usage(message):
        """Explain how to call the script and which projects are known."""
        print(message)
        print(
            "\nUsage: python3 scripts/validate_sample.py "
            "samples/<project>/<task>/<sample_id>.patch"
        )
        print(
            "\nFor a patch held outside samples/, supply the identity:\n"
            "  python3 scripts/validate_sample.py <patch> "
            "--project <project> --task <task> --sample-id <id>"
        )
        print("\nKnown projects:")

        for known in catalogue:
            print(f"  {known}")

        return 1

    arguments = sys.argv[1:]
    positional = []
    overrides = {"--project": None, "--task": None, "--sample-id": None}
    index = 0

    while index < len(arguments):
        argument = arguments[index]

        if argument in overrides:
            if index + 1 >= len(arguments):
                return usage(f"{argument} needs a value.")

            overrides[argument] = arguments[index + 1]
            index += 2
            continue

        if argument.startswith("--"):
            return usage(f"Unknown option: {argument}")

        positional.append(argument)
        index += 1

    if len(positional) != 1:
        return usage("Exactly one patch path is required.")

    patch_path = Path(positional[0]).resolve()

    if not patch_path.is_file():
        return usage(f"Patch not found: {patch_path}")

    identity, problem = sample_identity(
        root,
        patch_path,
        (
            overrides["--project"],
            overrides["--task"],
            overrides["--sample-id"],
        ),
    )

    if identity is None:
        return usage(problem)

    project_name, task_id, sample_id = identity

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

    # A project whose aliases point outside src needs those roots present
    # too, or its imports cannot resolve for the dependency check.
    source_roots = entry.get("source_roots") or ["src"]

    project = root / "projects" / project_name

    if not (project / "package.json").is_file():
        print(f"Project package.json not found in {project}")
        return 1

    for tool in ("node", manager, "git"):
        if shutil.which(tool) is None:
            print(f"Required command is unavailable: {tool}")
            return 1

    if not check_node_version(root):
        return 1

    # The pin recorded by this repository, not whatever the submodule
    # happens to have checked out.
    pinned = subprocess.run(
        ["git", "rev-parse", f"HEAD:projects/{project_name}"],
        cwd=root,
        capture_output=True,
        text=True,
    )

    if pinned.returncode != 0:
        print(f"Could not read the pinned commit for {project_name}:")
        print(pinned.stderr.strip())
        return 1

    baseline_sha = pinned.stdout.strip()

    submodule_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    # The submodule's node_modules and its checked-out code must belong to
    # the pinned commit, because both are reused below.
    if submodule_head != baseline_sha:
        print(f"{project_name} is not at its pinned commit.")
        print(f"  pinned:         {baseline_sha}")
        print(f"  submodule HEAD: {submodule_head}")
        print("Run git submodule update --init before validating.")
        return 1

    if not (project / "node_modules").is_dir():
        print(f"Project dependencies are not installed: {project}")
        print(f"Run the install command for {project_name} first.")
        return 1

    checker = root / "node_modules" / ".bin" / "depcruise"
    config = root / "rules" / f"{project_name}.dependency-cruiser.cjs"

    # Pre-existing violations recorded once and committed. This script
    # never writes this file; regenerating it is a reviewed, manual step.
    known_path = root / "rules" / f"{project_name}.known-violations.json"
    known_sha256 = None
    ignore_known = []

    if known_path.is_file():
        known_sha256 = hashlib.sha256(known_path.read_bytes()).hexdigest()
        ignore_known = ["--ignore-known", str(known_path)]

    patch_bytes = patch_path.read_bytes()
    patch_sha256 = hashlib.sha256(patch_bytes).hexdigest()

    logs = root / "samples" / project_name / task_id / "validation" / sample_id
    logs.mkdir(parents=True, exist_ok=True)

    print(f"Sample: {sample_id}")
    print(f"Project: {project_name}")
    print(f"Task: {task_id}")
    print(f"Patch: {patch_path}")
    print(f"  sha256 {patch_sha256}")
    print(f"Baseline commit: {baseline_sha}")
    print(f"Logs: {logs}", flush=True)

    def version_of(command):
        """Report a tool's version, or why it could not be read."""
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
            )
        except OSError as exception:
            return f"unavailable: {exception}"

        if result.returncode != 0:
            return f"unavailable: exit code {result.returncode}"

        reported = result.stdout.strip().splitlines()

        return reported[0] if reported else "unavailable: no output"

    tool_versions = {
        "node": version_of(["node", "--version"]),
        "git": version_of(["git", "--version"]),
        manager: version_of([manager, "--version"]),
        "dependency-cruiser": version_of([str(checker), "--version"]),
    }

    result = {
        "sample_id": sample_id,
        "project": project_name,
        "task_id": task_id,
        "patch_path": str(patch_path),
        "patch_sha256": patch_sha256,
        "baseline_sha": baseline_sha,
        "validated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "patch_applies": None,
        "files_changed": [],
        "lines_added": 0,
        "lines_removed": 0,
        "file_changes": [],
        "dependencies": {},
        "checks": {},
        "static_analysis": {"status": "not run"},
        "tool_versions": tool_versions,
        "outcome": "FAIL",
        "failed_checks": [],
        "tool_errors": [],
    }

    def save():
        """Write the record so far, so a stop still leaves evidence."""
        (logs / "result.json").write_text(
            json.dumps(result, indent=2) + "\n",
            encoding="utf-8",
        )

    def stop(message):
        """Record a run that could not reach a verdict and explain why."""
        print(f"\n{message}")
        save()
        print(f"Logs saved in {logs}")
        return 1

    with tempfile.TemporaryDirectory(prefix="caac-validate-") as directory:
        temporary = Path(directory)
        archive = temporary / "baseline.tar"
        workspace = temporary / "workspace"
        workspace.mkdir()

        # Export the pin instead of checking it out, so the submodule's
        # working tree is never touched by a validation run.
        export = subprocess.run(
            ["git", "archive", "--format=tar", "-o", str(archive),
             baseline_sha],
            cwd=project,
            capture_output=True,
            text=True,
        )

        if export.returncode != 0:
            return stop(
                "Could not export the pinned commit:\n"
                f"{export.stderr.strip()}"
            )

        with tarfile.open(archive) as tar:
            tar.extractall(workspace, filter="data")

        def run(name, command, cwd=workspace):
            """Run a command and display and save its output."""
            print(f"\nRunning {name}...", flush=True)

            log_path = logs / f"{name}.log"

            with log_path.open("w", encoding="utf-8") as log:
                log.write(f"Command: {' '.join(command)}\n")
                log.write(f"Working directory: {cwd}\n\n")
                log.flush()

                with subprocess.Popen(
                    command,
                    cwd=cwd,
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

        # What the patch touches, read from the patch itself so it is known
        # before anything is applied.
        numstat = subprocess.run(
            ["git", "apply", "--numstat", str(patch_path)],
            cwd=workspace,
            capture_output=True,
            text=True,
        )

        (logs / "patch-numstat.log").write_text(
            f"Command: git apply --numstat {patch_path}\n"
            f"Working directory: {workspace}\n\n"
            f"{numstat.stdout}\n{numstat.stderr}\n"
            f"Exit code: {numstat.returncode}\n",
            encoding="utf-8",
        )

        if numstat.returncode != 0:
            result["patch_applies"] = False
            return stop(
                "The patch could not be read:\n"
                f"{numstat.stderr.strip()}"
            )

        file_changes, problem = read_numstat(numstat.stdout)

        if file_changes is None:
            return stop(problem)

        result["file_changes"] = file_changes
        result["files_changed"] = [change["path"] for change in file_changes]
        result["lines_added"] = sum(
            change["added"] or 0 for change in file_changes
        )
        result["lines_removed"] = sum(
            change["removed"] or 0 for change in file_changes
        )

        print(f"\nFiles changed: {len(file_changes)}")
        print(f"Lines added: {result['lines_added']}")
        print(f"Lines removed: {result['lines_removed']}", flush=True)

        if run(
            "patch-check",
            ["git", "apply", "--check", str(patch_path)],
        ) != 0:
            result["patch_applies"] = False
            return stop("The patch does not apply to the pinned baseline.")

        if run("patch-apply", ["git", "apply", str(patch_path)]) != 0:
            result["patch_applies"] = False
            return stop("The patch failed to apply after passing --check.")

        result["patch_applies"] = True

        # A patch that leaves the manifest and lockfile alone is installed
        # against, so the submodule's dependencies are reused as they are.
        touched = sorted(
            {
                name
                for change in file_changes
                for name in MANIFESTS
                if Path(change["path"]).name == name
            }
        )

        result["dependencies"] = {
            "manifests_changed": touched,
            "mode": "install" if touched else "symlink",
            "install_command": install if touched else None,
            "install_exit_code": None,
        }

        if touched:
            print(
                f"\nThe patch changes {', '.join(touched)}, "
                "so dependencies are installed for it.",
                flush=True,
            )
            exit_code = run("install", install)
            result["dependencies"]["install_exit_code"] = exit_code

            if exit_code != 0:
                return stop(
                    "Dependency installation failed. Checks were not run."
                )
        else:
            print(
                "\nThe patch leaves the manifest and lockfile unchanged, "
                "so the project's node_modules is reused.",
                flush=True,
            )
            (workspace / "node_modules").symlink_to(
                project / "node_modules",
                target_is_directory=True,
            )

        # A check with no command is recorded as unavailable, never a pass.
        for name, command in checks.items():
            if command is None:
                print(f"\nSkipping {name}: this project cannot run it.")
                result["checks"][name] = {
                    "command": None,
                    "exit_code": None,
                    "outcome": "UNAVAILABLE",
                    "known_failure": known_failures.get(name),
                    "log": None,
                }
                continue

            exit_code = run(name, command)
            reason = known_failures.get(name)

            if exit_code == 0 and reason:
                # A declared failure that does not reproduce under the patch
                # is recorded, but it is not a reason to reject the sample.
                outcome = "PASS (known failure not reproduced)"
            elif exit_code == 0:
                outcome = "PASS"
            elif reason:
                outcome = f"FAIL (known: {reason})"
            else:
                outcome = "FAIL"
                result["failed_checks"].append(name)

            result["checks"][name] = {
                "command": command,
                "exit_code": exit_code,
                "outcome": outcome,
                "known_failure": reason,
                "log": f"{name}.log",
            }

        save()

        # The configured dependency rules, run the same way as
        # test_dependency_rules.py: same config, source roots and known
        # violations, and the JSON report is read instead of the exit code.
        static = {
            "status": "unavailable",
            "config": None,
            "known_violations_file": None,
            "known_violations_sha256": known_sha256,
            "source_roots": source_roots,
            "rule_names": [],
            "rule_files": {},
            "violations": [],
        }
        result["static_analysis"] = static

        missing_roots = [
            source_root
            for source_root in source_roots
            if not (workspace / source_root).is_dir()
        ]

        def fail_static(reason, advice=None):
            """Record that the dependency report could not be produced.

            A report that cannot be produced or read is a tool failure, not
            a finding about the sample, so it fails the run.
            """
            static["status"] = "error"
            static["reason"] = reason
            result["tool_errors"].append(f"dependency-cruiser: {reason}")
            print(f"\nThe dependency check could not be read: {reason}")

            if advice:
                print(advice)

        # A project with no rules configured yet is a declared absence, and
        # the labelling guide allows static analysis to be unavailable.
        if not config.is_file():
            static["reason"] = f"No dependency-cruiser configuration: {config}"
            print(f"\nSkipping the dependency check: {static['reason']}")
        elif not checker.is_file():
            fail_static(
                f"depcruise is not installed: {checker}",
                "Run npm ci in the dataset root.",
            )
        elif missing_roots:
            fail_static(f"Source roots are missing: {missing_roots}")
        else:
            static["config"] = config.name
            static["known_violations_file"] = (
                known_path.name if known_sha256 else None
            )

            print("\nRunning the dependency check...", flush=True)

            if known_sha256 is None:
                print("Known violations: none recorded")
            else:
                print(f"Known violations: {known_path.name}")
                print(f"  sha256 {known_sha256}")

            cruise = subprocess.run(
                [
                    str(checker),
                    "--config", str(config),
                    *ignore_known,
                    "--output-type", "json",
                    *source_roots,
                ],
                cwd=workspace,
                capture_output=True,
                text=True,
            )

            (logs / "dependency-cruiser.json").write_text(
                cruise.stdout, encoding="utf-8"
            )
            (logs / "dependency-cruiser.stderr.txt").write_text(
                cruise.stderr, encoding="utf-8"
            )

            static["exit_code"] = cruise.returncode

            try:
                report = json.loads(cruise.stdout)
                summary = report["summary"]
                findings = active_violations(summary["violations"])

                static["modules_cruised"] = summary["totalCruised"]
                static["dependencies_cruised"] = summary[
                    "totalDependenciesCruised"
                ]
                static["known_violations_ignored"] = (
                    len(summary["violations"]) - len(findings)
                )
                static["violations"] = [
                    {
                        "rule": finding["rule"]["name"],
                        "severity": finding["rule"]["severity"],
                        "from": finding["from"],
                        "to": finding["to"],
                    }
                    for finding in findings
                ]
                static["rule_names"] = sorted(
                    {finding["rule"]["name"] for finding in findings}
                )

                # The file a violation was reported in is its from module.
                rule_files = {}

                for finding in findings:
                    rule_files.setdefault(
                        finding["rule"]["name"], set()
                    ).add(finding["from"])

                static["rule_files"] = {
                    name: sorted(paths)
                    for name, paths in sorted(rule_files.items())
                }
                static["status"] = "run"

                print(f"Modules: {static['modules_cruised']}")
                print(
                    f"Dependencies: {static['dependencies_cruised']}"
                )
                print(
                    "Known violations ignored: "
                    f"{static['known_violations_ignored']}"
                )
                print(f"Violations: {static['rule_names']}", flush=True)

                for name, paths in static["rule_files"].items():
                    print(f"  {name}: {', '.join(paths)}")
            except (ValueError, KeyError, TypeError) as exception:
                fail_static(f"Could not read the report: {exception}")
                print(cruise.stderr)

    summary_lines = [f"SAMPLE VALIDATION SUMMARY: {sample_id}"]
    summary_lines.append(f"project: {project_name}")
    summary_lines.append(f"task: {task_id}")
    summary_lines.append(f"baseline: {baseline_sha}")
    summary_lines.append(f"patch sha256: {patch_sha256}")
    summary_lines.append(
        f"files changed: {len(result['files_changed'])} "
        f"(+{result['lines_added']} -{result['lines_removed']})"
    )
    summary_lines.append("patch: APPLIES")
    summary_lines.append(f"dependencies: {result['dependencies']['mode']}")

    for name, record in result["checks"].items():
        summary_lines.append(f"{name}: {record['outcome']}")

    static = result["static_analysis"]

    if static["status"] == "run":
        summary_lines.append(
            f"dependency rules: {static['rule_names'] or 'no violations'}"
        )
    else:
        summary_lines.append(
            f"dependency rules: {static['status'].upper()} "
            f"({static.get('reason', '')})"
        )

    # Static findings are evidence for review: they describe the sample and
    # do not decide whether the run succeeded. A report that could not be
    # produced or read is a tool failure, and it does.
    result["outcome"] = (
        "FAIL"
        if result["failed_checks"] or result["tool_errors"]
        else "PASS"
    )
    summary_lines.append(f"outcome: {result['outcome']}")
    summary_lines.append(f"Logs saved in {logs}")
    summary = "\n".join(summary_lines)

    (logs / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    save()

    print(f"\n{summary}", flush=True)

    if result["failed_checks"]:
        print(
            "\nThese checks failed and are not declared known failures: "
            f"{', '.join(result['failed_checks'])}."
        )

    for error in result["tool_errors"]:
        print(f"\nA validation tool failed: {error}")

    if result["failed_checks"] or result["tool_errors"]:
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
