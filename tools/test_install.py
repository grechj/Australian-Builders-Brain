"""Check a new install the way a builder meets it: set-up that goes wrong says so in plain
words, the welcome stays out of other projects, and Claude's skill list has room for every skill.

Usage:
    python tools/test_install.py            # offline
    python tools/test_install.py --zip      # also build the release zip and run the tools from it
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
failures = 0


def expect(name: str, got, want=True) -> None:
    global failures
    ok = got == want
    failures += not ok
    print(f"OK   {name}" if ok else f"FAIL {name}: got {got!r}, want {want!r}")


def session(folder: Path, data: Path, **env) -> str:
    """What the session-start hook tells Claude."""
    folder.mkdir(parents=True, exist_ok=True)
    e = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT), "CLAUDE_PLUGIN_DATA": str(data), "CLAUDE_PROJECT_DIR": str(folder), **env}
    p = subprocess.run(["/bin/bash", str(ROOT / "hooks/session_start.sh")], capture_output=True, text=True, env=e)
    return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""


def ready(data: Path) -> Path:
    """A plugin data folder whose Python is already set up (this one)."""
    (data / "venv/bin").mkdir(parents=True)
    run = data / "venv/bin/python"
    run.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    run.chmod(0o755)
    shutil.copy(ROOT / "hooks/requirements_runtime.txt", data / "venv/.requirements.txt")
    return data


def test_setup(tmp: Path) -> None:
    tools = tmp / "bin"
    tools.mkdir()
    for name in ("bash", "cat", "cp", "cmp", "dirname", "uname", "mkdir", "rm", "mv"):
        (tools / name).symlink_to(shutil.which(name))
    jobs = tmp / "a/Jobs"
    jobs.mkdir(parents=True)
    (jobs / "profile.yaml").write_text("business: {business_name: Test}\n")
    said = session(jobs, tmp / "none", PATH=str(tools))
    expect("no Python: says so and where to get it", "Python isn't installed" in said and "python.org" in said and "first reply" in said)
    said = session(tmp / "a/other", tmp / "none", PATH=str(tools))
    expect("no Python, not a jobs folder: only if asked", "Only mention it if" in said)

    # A python3 with none of the packages, and nowhere to download them from.
    fake = tools / "python3"
    fake.write_text(f'#!/bin/sh\ncase "$*" in *"import docx"*) exit 1;; esac\nexec "{sys.executable}" "$@"\n')
    fake.chmod(0o755)
    (tools / "xcode-select").write_text("#!/bin/sh\nexit 0\n")
    (tools / "xcode-select").chmod(0o755)
    data = tmp / "offline"
    said = session(jobs, data, PATH=str(tools), PIP_INDEX_URL="http://127.0.0.1:9/", PIP_CONFIG_FILE=os.devnull, PIP_RETRIES="0")
    expect("no internet: says so", "internet connection" in said)
    expect("no internet: nothing half made is left", list(data.iterdir()), [])

    data = ready(tmp / "upgraded")
    (data / "venv/bin/python").unlink()
    (data / "venv/bin/python").symlink_to("/nonexistent/python3")
    said = session(jobs, data, PATH=str(tools), PIP_INDEX_URL="http://127.0.0.1:9/", PIP_CONFIG_FILE=os.devnull, PIP_RETRIES="0")
    expect("Python removed since set-up: tries again instead of going quiet", "internet connection" in said)


def test_welcome(tmp: Path) -> None:
    data = ready(tmp / "w1")
    expect("a new user is welcomed", "isn't set up yet" in session(tmp / "new_thing", data))
    expect("but not again in the next project", session(tmp / "next_thing", data), "")
    expect("a folder called Jobs always gets the offer", "isn't set up yet" in session(tmp / "Smith Jobs", data))
    for name in ("website", "client_app", "network_tools", "composite"):
        expect(f"'{name}' isn't taken for a jobs folder", session(tmp / name, data), "")
    brain = tmp / "builders brain"
    (brain / "repo/.claude-plugin").mkdir(parents=True)
    (brain / "repo/.claude-plugin/plugin.json").write_text("{}")
    expect("quiet in a folder holding a plugin's source", session(brain, data), "")

    jobs = tmp / "My Work"
    subprocess.run([sys.executable, str(ROOT / "tools/start.py"), "setup", str(jobs), "--trade", "tiler", "--state", "WA",
                    "--business-name", "Tidy Tiles"], check=True, capture_output=True)
    data = ready(tmp / "w2")
    expect("the jobs folder gets its briefing", "Tidy Tiles" in session(jobs, data))
    expect("after that, no welcome anywhere else", session(tmp / "Other Jobs", data), "")
    shutil.rmtree(jobs)
    expect("unless the jobs folder has gone", "isn't set up yet" in session(tmp / "Other Jobs", data))


def test_skill_list() -> None:
    """Claude keeps about 8,000 characters (1% of a 200,000-token model) for every skill a person
    has, and drops descriptions that don't fit. Ours must leave room for others."""
    listed = {}
    for f in [*ROOT.glob("skills/*/SKILL.md"), *ROOT.glob("commands/*.md")]:
        front = yaml.safe_load(f.read_text().split("---", 2)[1])
        if not front.get("disable-model-invocation"):
            listed[str(f.relative_to(ROOT))] = front["description"]
    expect(f"skill descriptions fit in 5,000 characters (now {sum(map(len, listed.values()))})", sum(map(len, listed.values())) <= 5000)
    expect("no single description is over 350", [n for n, d in listed.items() if len(d) > 350], [])


def test_zip(tmp: Path) -> None:
    z = tmp / "abb.zip"
    subprocess.run(["git", "archive", "--format=zip", "--worktree-attributes", "-o", str(z), "HEAD"], cwd=ROOT, check=True)
    app = tmp / "app"
    zipfile.ZipFile(z).extractall(app)
    size = z.stat().st_size / 1e6
    expect(f"release zip is under 5 MB ({size:.1f} MB)", size < 5)
    expect("the icon is in it", (app / json.loads((app / ".claude-plugin/plugin.json").read_text())["icon"]).exists())
    ws = tmp / "zipjobs"
    runs = [["start.py", "setup", ws, "--trade", "builder", "--state", "NSW"], ["start.py", "demo", ws], ["start.py", "cards", ws],
            ["start.py", "brief", ws], ["home.py", ws / "projects.yaml"], ["projects.py", "inbox", ws / "demo/projects.yaml"],
            ["profile.py", "show", "--trade", "tiler", "--state", "QLD"], ["compute.py", "gst", "--param", "amount_ex_gst=100"],
            ["ncc_lookup.py", "search", "balustrade height", "--state", "VIC"], ["ncc_lookup.py", "guides", "deck balustrade height"],
            ["ncc_lookup.py", "--edition", "2022", "clause", "H5D2"],
            ["fill_template.py", app / "templates/word/Priced_Variation_Notice_TEMPLATE.docx", "--project", app / "examples/project_example.yaml",
             "--spec", app / "examples/var_001_spec.yaml", "--out", tmp / "v.docx"],
            ["plan_estimate.py", "estimate", app / "examples/plan_example.yaml", "--out", tmp / "plan"],
            ["dashboard.py", app / "examples/projects_example.yaml", "--as-at", "31/10/2026", "--out", tmp / "dash"],
            ["finance.py", "--help"], ["price_list.py", "--help"], ["catalogue.py", "--help"], ["usage.py", "--help"], ["bunnings.py", "--help"], ["xero.py", "--help"]]
    for r in runs:
        p = subprocess.run([sys.executable, str(app / "tools" / r[0]), *map(str, r[1:])], capture_output=True, text=True, cwd=tmp)
        expect(f"from the zip: {r[0]} {r[1] if isinstance(r[1], str) else ''}", p.returncode, 0)
        if p.returncode:
            print(p.stderr[-400:])


def main() -> None:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t).resolve()
        test_setup(tmp)
        test_welcome(tmp)
        test_skill_list()
        if "--zip" in sys.argv:
            test_zip(tmp)
    print(f"\n{'all install checks passed' if not failures else f'{failures} failed'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
