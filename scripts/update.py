# SPDX-License-Identifier: GPL-2.0-only
"""Build the three public lists, check all sources, and publish only validated results."""
import concurrent.futures as futures
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
SOURCES = json.loads(Path("config/sources.json").read_text())
EXTRA = json.loads(Path("config/extra.json").read_text())
BASE = "https://raw.githubusercontent.com/jaylsq/clash/main/"
SPECS = {"YouTube": ["YouTube"], "Google": ["Google"],
         "Instagram": ["Instagram", "Facebook", "Meta"]}
LIMITS = {"YouTube": 8, "Google": 300, "Instagram": 30, "Facebook": 10, "Meta": 12}
HOSTS = {"raw.githubusercontent.com", "fastly.jsdelivr.net", "ruleset.skk.moe"}
DOMAIN = re.compile(r"[a-zA-Z0-9._-]{1,253}")
KINDS = {"DOMAIN","DOMAIN-SUFFIX","DOMAIN-KEYWORD","DOMAIN-WILDCARD","IP-CIDR",
         "IP-CIDR6","IP-ASN","USER-AGENT","PROCESS-NAME","URL-REGEX","OR","AND","NOT"}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def active(text):
    return [s.strip() for s in text.splitlines()
            if s.strip() and not s.strip().startswith(("#", ";", "//"))]


def validate_entry(line):
    parts = line.split(",")
    kind = parts[0]
    if kind in {"IP-CIDR", "IP-CIDR6"}:
        require(len(parts) == 3 and parts[2] == "no-resolve", "unexpected IP option")
        net = ipaddress.ip_network(parts[1], strict=False)
        require(net.version == (4 if kind == "IP-CIDR" else 6) and
                net.prefixlen >= (8 if net.version == 4 else 24), "unsafe IP range")
    elif kind in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"}:
        require(len(parts) == 2 and DOMAIN.fullmatch(parts[1]) and
                len(parts[1]) >= 3 and not parts[1].startswith(".") and
                (kind != "DOMAIN-SUFFIX" or "." in parts[1] or parts[1] in ("goog", "gle")),
                "invalid domain rule")
    elif kind in {"USER-AGENT", "PROCESS-NAME"}:
        require(len(parts) == 2 and re.fullmatch(r"[a-zA-Z0-9%._*+-]+", parts[1])
                and len(parts[1].strip("*")) >= 3, "invalid client rule")
    else:
        raise ValueError("unexpected rule kind")


def fetch(name):
    url = SOURCES[name]
    if url.startswith(BASE):
        file = url[len(BASE):]
        require(file in {"Emby.list","HKBank-Direct.list","HKBank-Proxy.list"}, "local path")
        data = Path(file).read_bytes()
    else:
        p = urlsplit(url)
        require(p.scheme == "https" and p.netloc in HOSTS and not p.query, "source outside allowlist")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "download"
            subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--retry", "2",
                            "--max-time", "30", "--connect-timeout","10","--max-filesize","3000000",
                            "--output",str(file),url],check=True,timeout=110,capture_output=True)
            data = file.read_bytes()
    text = data.decode("utf-8-sig")
    lines = active(text)
    empty_tw = name == "Media/Taiwan-IP" and "# Size: 0" in text and "Sukka" in text
    require(lines or empty_tw, "empty download")
    require(not re.search(r"(?i)<html|<!doctype|\x00", text), "not a rule file")
    if "/domainset/" in url:
        require(all(DOMAIN.fullmatch(l) for l in lines), "bad domain set")
    else:
        require(all(l.partition(",")[0] in KINDS for l in lines), "bad rule set")
    if name in LIMITS:
        require(len(lines) >= LIMITS[name], "unexpectedly short list")
        for line in lines:
            validate_entry(line)
    return lines


def build(all_rules):
    result = {}
    for name, keys in SPECS.items():
        lines = list(EXTRA[name])
        for key in keys:
            lines.extend(all_rules[key])
        # gvt2 is a shared Google service. Keep it out of the earlier YouTube set.
        if name == "YouTube":
            lines = [x for x in lines if x != "DOMAIN-SUFFIX,gvt2.com"]
        for line in lines:
            validate_entry(line)
        result[name] = list(dict.fromkeys(lines))
    return result


def test(groups):
    def route(host):
        for name, lines in groups.items():
            for line in lines:
                typ, value = line.split(",")[:2]
                if ((typ == "DOMAIN" and host == value) or
                    (typ == "DOMAIN-SUFFIX" and (host == value or host.endswith("." + value))) or
                    (typ == "DOMAIN-KEYWORD" and value in host)):
                    return name
    examples = {
        "YouTube": "www.youtube.com music.youtube.com youtubei.googleapis.com youtube.googleapis.com "
                   "i.ytimg.com yt3.googleusercontent.com yt3.ggpht.com r1.googlevideo.com youtu.be",
        "Google": "www.google.com accounts.google.com mail.google.com drive.google.com "
                  "gemini.google.com deepmind.com ai.studio aistudio.google.com notebooklm.google.com "
                  "translate.googleapis.com beacons.gvt2.com photos.google.com maps.google.com play.google.com",
        "Instagram": "instagram.com cdninstagram.com graph.facebook.com fbcdn.net developer.meta.com "
                     "meta.ai www.whatsapp.com threads.net threads.com messenger.com",
        None: "chatgpt.com claude.ai www.netflix.com api.telegram.org"
    }
    for name, hosts in examples.items():
        for host in hosts.split():
            require(route(host) == name, "wrong route: " + host)
    rules = active(Path("config/Surge.dconf").read_text())
    mapping = {x.split(",")[1]: x.split(",")[2] for x in rules
               if x.startswith(("DOMAIN-SET,", "RULE-SET,"))}
    expected = {v for k,v in SOURCES.items() if k not in LIMITS}
    for name, policy in [("YouTube","YouTube"),("Google","Proxy"),("Instagram","Instagram")]:
        url = BASE + "rules/" + name + ".list"
        expected.add(url)
        require(mapping.get(url) == policy, "unexpected group: " + name)
    require(set(mapping) == expected and len(mapping) == 45, "check source coverage")
    require(list(mapping)[1:4] == [BASE+"rules/"+n+".list" for n in SPECS]
            and rules[-1] == "FINAL,Final,dns-failed", "rule priority changed")


def main():
    fetched = {}
    failures = []
    with futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {pool.submit(fetch, key): key for key in SOURCES}
        for task in futures.as_completed(jobs):
            key = jobs[task]
            try:
                fetched[key] = task.result()
            except Exception as exc:
                failures.append(key)
                print("ERROR", key, str(exc)[:200])
    critical = sorted(set(failures) & set(LIMITS))
    require(not critical, "keeping previous files: " + ", ".join(critical))
    groups = build(fetched)
    test(groups)
    previous = Path("sources.lock.json")
    prior = json.loads(previous.read_text()) if previous.exists() else {}
    stats = {}
    for key in SOURCES:
        if key in failures:
            if key in prior:
                stats[key] = prior[key]
            print("::warning::Source unavailable: " + key)
            continue
        lines = fetched[key]
        stats[key] = {"count": len(lines), "sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest()}
    for key, row in prior.items():
        if key in stats and row["count"] >= 20 and stats[key]["count"] < row["count"] * .60:
            require(key not in LIMITS, "large deletion: " + key)
            print("::warning::Check source size: " + key)
            stats[key] = row
    output = {previous: json.dumps(stats, indent=2) + "\n"}
    for name, lines in groups.items():
        old = Path("rules", name+".list")
        existing = set(active(old.read_text())) if old.exists() else set()
        print(f"{name}: +{len(set(lines)-existing)} -{len(existing-set(lines))}")
        header = [f"# {name} | jaylsq/clash | {len(lines)} rules",
                  "# Generated by scripts/update.py from config/extra.json and:"]
        header += ["# " + SOURCES[k] for k in SPECS[name]]
        if name == "Google":
            header += ["# Modified from blackmatrix7/ios_rule_script. GPL-2.0; see licenses/Google-GPL-2.0.txt"]
        output[Path("rules", name+".list")] = "\n".join(header + lines) + "\n"
    for path, text in output.items():
        path.write_text(text)
    print("Validated",len(fetched),"sources.",{k:len(v) for k,v in groups.items()})


if __name__ == "__main__":
    main()
