"""Run a project's Foundry tests against one mutant at a time."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .mutate import Site, apply_site, find_sites

COPY_SKIP = {".git", "out", "cache", "broadcast"}
SCAN_SKIP = COPY_SKIP | {"lib", "node_modules", "build"}


@dataclass
class Result:
    mutants: int = 0
    killed: int = 0
    survived: int = 0
    timeouts: int = 0
    skipped: int = 0
    survivors: List[str] = field(default_factory=list)
    project: str = ""
    forge: str = ""

    @property
    def score(self) -> float:
        total = self.killed + self.survived
        return round(self.killed / total * 100, 1) if total else 0.0

    def as_dict(self) -> dict:
        return {
            "project": self.project,
            "forge": self.forge,
            "mutants": self.mutants,
            "killed": self.killed,
            "survived": self.survived,
            "timeouts": self.timeouts,
            "skipped_unbuildable": self.skipped,
            "score_percent": self.score,
            "survivors": self.survivors,
        }


def solidity_files(root: Path) -> List[Path]:
    return sorted(
        p for p in root.rglob("*.sol")
        if not (set(p.parts) & SCAN_SKIP)
    )


def forge_available() -> Optional[str]:
    exe = shutil.which("forge")
    if exe:
        return exe
    local = Path.home() / ".foundry" / "bin" / "forge"
    return str(local) if local.exists() else None


def _builds(work: Path, forge: str, timeout: int) -> bool:
    """True when the project still compiles. A mutant that does not build is not
    a kill: counting it as one would claim coverage the tests do not have."""
    try:
        proc = subprocess.run(
            [forge, "build", "--quiet"],
            cwd=str(work), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, OSError):
        return False
    return proc.returncode == 0


def _run_tests(work: Path, forge: str, timeout: int) -> str:
    """'pass', 'fail' or 'timeout' for the suite in this copy."""
    try:
        proc = subprocess.run(
            [forge, "test", "--quiet"],
            cwd=str(work), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError:
        return "fail"
    return "pass" if proc.returncode == 0 else "fail"


def run(project: str, src: str = "src", test: str = "test",
        timeout: int = 180, limit: int = 0) -> Result:
    root = Path(project).resolve()
    forge = forge_available()
    if forge is None:
        raise RuntimeError("forge not found: install Foundry and put it on PATH")
    if not (root / "foundry.toml").exists():
        raise RuntimeError(f"{root} has no foundry.toml")

    result = Result(project=root.name, forge=forge)
    work = Path(tempfile.mkdtemp(prefix="solmut-")) / root.name
    shutil.copytree(root, work, ignore=shutil.ignore_patterns(*COPY_SKIP))

    baseline = _run_tests(work, forge, timeout)
    if baseline != "pass":
        shutil.rmtree(work.parent, ignore_errors=True)
        raise RuntimeError("the suite does not pass before mutation; nothing to measure")

    for path in solidity_files(work / src):
        relative = path.relative_to(work).as_posix()
        original = path.read_text()
        for site in find_sites(relative, original):
            if limit and result.mutants >= limit:
                break
            mutant = apply_site(original, site)
            if mutant is None or mutant == original:
                continue
            path.write_text(mutant)
            builds = _builds(work, forge, timeout)
            outcome = _run_tests(work, forge, timeout) if builds else "unbuildable"
            path.write_text(original)
            if outcome == "unbuildable":
                result.skipped += 1
                continue
            result.mutants += 1
            if outcome == "pass":
                result.survived += 1
                result.survivors.append(site.key())
            elif outcome == "timeout":
                result.timeouts += 1
                result.killed += 1
            else:
                result.killed += 1
    shutil.rmtree(work.parent, ignore_errors=True)
    return result
