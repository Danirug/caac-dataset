import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


PROBE_NAME = "__caac_rule_probe__.ts"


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
    root = Path(__file__).resolve().parent.parent
    catalogue_path = root / "scripts" / "projects.json"

    if not catalogue_path.is_file():
        print(f"Project catalogue not found: {catalogue_path}")
        return 1

    catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))

    def usage(message):
        """Explain how to call the script and which projects are known."""
        print(message)
        print("\nUsage: python3 scripts/test_dependency_rules.py <project>")
        print("\nKnown projects:")

        for known in catalogue:
            print(f"  {known}")

        return 1

    if len(sys.argv) != 2:
        return usage("Exactly one project name is required.")

    project_name = sys.argv[1]

    if project_name not in catalogue:
        return usage(f"Unknown project: {project_name}")

    if not check_node_version(root):
        return 1

    project = root / "projects" / project_name
    checker = root / "node_modules" / ".bin" / "depcruise"
    config = root / "rules" / (
        f"{project_name}.dependency-cruiser.cjs"
    )
    probes_path = root / "rules" / f"{project_name}.probes.json"

    # A project whose aliases point outside src needs those roots copied
    # too, or its imports cannot resolve in the probe workspace.
    source_roots = catalogue[project_name].get("source_roots") or ["src"]

    # Pre-existing violations recorded once and committed. This script
    # never writes this file; regenerating it is a reviewed, manual step.
    known_path = root / "rules" / f"{project_name}.known-violations.json"
    known_sha256 = None
    ignore_known = []

    if known_path.is_file():
        known_sha256 = hashlib.sha256(known_path.read_bytes()).hexdigest()
        ignore_known = ["--ignore-known", str(known_path)]

    if not (project / "package.json").is_file():
        print(f"Project package.json not found in {project}")
        return 1

    if not config.is_file():
        print(f"Dependency-cruiser configuration not found: {config}")
        return 1

    if not probes_path.is_file():
        print(f"Probe cases not found: {probes_path}")
        return 1

    if not checker.is_file():
        print(f"depcruise is not installed: {checker}")
        print("Run npm ci in the dataset root.")
        return 1

    if not (project / "node_modules").is_dir():
        print(f"Project dependencies are not installed: {project}")
        print(f"Run the install command for {project_name} first.")
        return 1

    for source_root in source_roots:
        if not (project / source_root).is_dir():
            print(f"Source root does not exist: {project / source_root}")
            return 1

    cases = json.loads(probes_path.read_text(encoding="utf-8"))

    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    )
    sha = revision.stdout.strip()[:7]

    architecture = (
        root / "baseline-reports" / project_name / f"architecture-{sha}"
    )
    output = architecture / "configuration-tests"
    output.mkdir(parents=True, exist_ok=True)

    print(f"Project: {project}")
    print(f"Baseline commit: {sha}")
    print(f"Results: {output}", flush=True)

    if known_sha256 is None:
        print("Known violations: none recorded", flush=True)
    else:
        print(f"Known violations: {known_path.name}", flush=True)
        print(f"  sha256 {known_sha256}", flush=True)

    def active_rule_names(violations):
        """Rule names still in force.

        --ignore-known does not drop a known edge from the report; it
        re-severities it to "ignore" and excludes it from the exit code.
        Those edges are recorded evidence, not remaining violations.
        """
        return {
            finding["rule"]["name"]
            for finding in violations
            if finding["rule"]["severity"] != "ignore"
        }

    def cruise(workspace):
        """Run the configured dependency check over the workspace source."""
        return subprocess.run(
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

    results = []

    with tempfile.TemporaryDirectory(prefix="caac-rule-check-") as directory:
        workspace = Path(directory)
        for source_root in source_roots:
            shutil.copytree(project / source_root, workspace / source_root)

        shutil.copy2(project / "package.json", workspace / "package.json")

        for tsconfig in sorted(project.glob("tsconfig*.json")):
            shutil.copy2(tsconfig, workspace / tsconfig.name)

        (workspace / "node_modules").symlink_to(
            project / "node_modules",
            target_is_directory=True,
        )

        # Record the unmodified source before any probe is written, so the
        # probe results are read against a known baseline.
        baseline = cruise(workspace)

        (architecture / "dependencies.json").write_text(
            baseline.stdout, encoding="utf-8"
        )
        (architecture / "dependencies.stderr.txt").write_text(
            baseline.stderr, encoding="utf-8"
        )

        try:
            report = json.loads(baseline.stdout)
            summary = report["summary"]
            baseline_rules = sorted(
                active_rule_names(summary["violations"])
            )
            baseline_ignored = len(summary["violations"]) - len(
                [
                    finding
                    for finding in summary["violations"]
                    if finding["rule"]["severity"] != "ignore"
                ]
            )
            print(f"\nBaseline modules: {summary['totalCruised']}")
            print(
                "Baseline dependencies: "
                f"{summary['totalDependenciesCruised']}"
            )
            print(f"Baseline violations: {baseline_rules}")
            print(
                f"Baseline known violations ignored: {baseline_ignored}",
                flush=True,
            )
        except (ValueError, KeyError, TypeError) as exception:
            print(f"\nCould not read the baseline report: {exception}")
            print(baseline.stderr)
            return 1

        for case in cases:
            name = case["case"]
            directory_name = case["directory"]
            code = case["code"]
            expected = set(case["expected_rules"])

            probe = workspace / directory_name / PROBE_NAME

            if not probe.parent.is_dir():
                print(f"Probe directory does not exist: {probe.parent}")
                return 1

            if probe.exists():
                raise RuntimeError(f"Probe filename already exists: {probe}")

            probe.write_text(code, encoding="utf-8")

            try:
                run = cruise(workspace)
            finally:
                probe.unlink()

            (output / f"{name}.json").write_text(
                run.stdout, encoding="utf-8"
            )
            (output / f"{name}.stderr.txt").write_text(
                run.stderr, encoding="utf-8"
            )

            actual = set()
            analysed = False
            error = None

            try:
                report = json.loads(run.stdout)
                violations = report["summary"]["violations"]
                actual = active_rule_names(violations)
                analysed = any(
                    module["source"].endswith(PROBE_NAME)
                    for module in report["modules"]
                )
            except (ValueError, KeyError, TypeError) as exception:
                error = str(exception)

            # For these JSON reports, check violations in the report itself.
            expected_exit = 0
            passed = (
                error is None
                and analysed
                and actual == expected
                and run.returncode == expected_exit
            )

            results.append({
                "case": name,
                "probe_directory": directory_name,
                "known_violations_sha256": known_sha256,
                "probe_code": code,
                "expected_rules": sorted(expected),
                "actual_rules": sorted(actual),
                "probe_analysed": analysed,
                "exit_code": run.returncode,
                "parse_error": error,
                "passed": passed,
            })

            print(
                f"{name}: {'PASS' if passed else 'FAIL'} "
                f"(detected: {sorted(actual)})"
            )

    (output / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"\nResults saved in {output}")

    passed_count = sum(1 for result in results if result["passed"])
    print(f"{passed_count} of {len(results)} cases passed")

    if baseline_rules:
        print("The unmodified source violates the configured rules.")
        return 1

    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
