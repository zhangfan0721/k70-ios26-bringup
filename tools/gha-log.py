#!/usr/bin/env python3
"""Extract the *runtime output* of a GitHub Actions job, skipping the echoed script."""
import argparse, json, os, re, subprocess, sys

TOKEN = open(os.path.expanduser("~/.70/gh_token.txt")).read().strip()
REPO = os.environ.get("GH_REPO", "zhangfan0721/k70-ios26-bringup")

def curl(url):
    p = subprocess.run(["curl","-sSL",
                        "-H","Authorization: token " + TOKEN,
                        "-H","Accept: application/vnd.github+json",
                        url], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("curl failed: " + p.stderr)
    return p.stdout

def job_and_log(run_id):
    jobs = json.loads(curl(f"https://api.github.com/repos/{REPO}/actions/runs/{run_id}/jobs"))["jobs"]
    if not jobs:
        raise SystemExit("no jobs")
    job = jobs[0]
    log = curl(f"https://api.github.com/repos/{REPO}/actions/jobs/{job['id']}/logs")
    return job, log

ANSI = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z\s?")

def split_steps(text):
    out, cur, body, in_group = [], None, [], False
    for raw in text.splitlines():
        line = STAMP.sub("", ANSI.sub("", raw))
        m = re.match(r"##\[group\]Run (.*)", line)
        if m:
            if cur is not None:
                out.append((cur, body))
            cur, body, in_group = m.group(1).strip()[:70], [], True
            continue
        if line.startswith("##[endgroup]"):
            in_group = False; continue
        if line.startswith("##[error]"):
            body.append("!! " + line[10:].strip()); continue
        if line.startswith("##["):
            continue
        if in_group:
            continue          # echoed script body
        body.append(line)
    if cur is not None:
        out.append((cur, body))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id", type=int)
    ap.add_argument("--step"); ap.add_argument("--grep")
    ap.add_argument("--errors-only", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true", help="just list the step names")
    a = ap.parse_args()
    job, text = job_and_log(a.run_id)
    print(f"# {job['name']}  {job['status']} {job.get('conclusion') or ''}")
    steps = split_steps(text)
    if a.list:
        for n, b in steps:
            print(f"  {len([l for l in b if l.strip()]):5d} lines  {n}")
        return
    pat = re.compile(a.grep) if a.grep else None
    for name, body in steps:
        if a.step and a.step.lower() not in name.lower():
            continue
        keep = [l for l in body if l.strip()]
        if a.errors_only:
            keep = [l for l in keep if l.startswith("!!")]
        if pat:
            keep = [l for l in keep if pat.search(l)]
        if not keep and not a.all:
            continue
        print(f"\n=== {name} ===")
        for l in keep:
            print("  " + l)

if __name__ == "__main__":
    main()
