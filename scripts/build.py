#!/usr/bin/env python3
"""Loon 规则构建引擎：拉取上游名单 → 清洗 → 合并 → 输出 Loon 规则。

用法：python3 build.py <规则目录>（如 finance），目录内须有 sources.json。
退出码：0=成功（有变化或无变化），1=构建失败（上游全部拉取失败等）。
"""

import ipaddress
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HKT = timezone(timedelta(hours=8))
DOMAIN_VAL_RE = re.compile(r"^[a-z0-9._-]+$")
BARE_CIDR_RE = re.compile(r"^[0-9a-fA-F:.]+/\d{1,3}$")


def log(msg: str) -> None:
    """带 HKT 时间戳的进度日志。"""
    print(f"[{datetime.now(HKT).isoformat(timespec='seconds')}] {msg}", flush=True)


def fetch(url: str) -> str:
    """拉取上游规则文本，带 UA、30s 超时与轻量重试（仅网络异常/5xx）。"""
    req = urllib.request.Request(url, headers={"User-Agent": "loon-rules-builder/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 or attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("unreachable")


def ip_type(cidr: str) -> str:
    """按地址族返回 Loon 的 IP 规则类型（v4=IP-CIDR，v6=IP-CIDR6）。"""
    return "IP-CIDR6" if ":" in cidr else "IP-CIDR"


def parse(text: str) -> set[tuple[str, str]]:
    """从上游文本提取规则 (类型, 值)。

    兼容 Clash/Loon/Surge classical 行格式、Clash YAML `payload:` 列表项、
    `+.domain`/`.domain` 后缀简写及裸 CIDR；YAML 中带点的裸主机名解析为 DOMAIN；
    USER-AGENT、PROCESS-NAME、DOMAIN-REGEX 等 Loon 不支持或非目标类型丢弃。
    """
    rules: set[tuple[str, str]] = set()
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.lower() in ("payload:", "rules:"):
            continue
        if line == "-" or line.startswith("- "):
            is_yaml = True
            line = line[2:].strip() if line.startswith("- ") else ""
            if len(line) >= 2 and line[0] == line[-1] and line[0] in ("'", '"'):
                line = line[1:-1].strip()
            line = line.rstrip(",").strip()
        else:
            is_yaml = False
            line = line.rstrip(",")
        if not line:
            continue

        fields = [f.strip() for f in line.split(",")]
        if len(fields) >= 2:
            rtype = fields[0].upper()
            if rtype in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"):
                val = fields[1].lower()
                if rtype == "DOMAIN-SUFFIX":
                    val = val.lstrip(".")
                if val and DOMAIN_VAL_RE.match(val):
                    rules.add((rtype, val))
            elif rtype in ("IP-CIDR", "IP-CIDR6"):
                try:
                    net = ipaddress.ip_network(fields[1], strict=False)
                except ValueError:  # 畸形 CIDR 直接丢弃
                    continue
                rules.add((ip_type(str(net)), str(net)))
            continue

        val = fields[0]
        if BARE_CIDR_RE.match(val):
            try:
                net = ipaddress.ip_network(val, strict=False)
            except ValueError:  # 畸形 CIDR 直接丢弃
                continue
            rules.add((ip_type(str(net)), str(net)))
        elif val.startswith("+.") or val.startswith("."):
            domain = (val[2:] if val.startswith("+.") else val[1:]).lower()
            if domain and DOMAIN_VAL_RE.match(domain):
                rules.add(("DOMAIN-SUFFIX", domain))
        elif is_yaml and "." in val and DOMAIN_VAL_RE.match(val.lower()):
            rules.add(("DOMAIN", val.lower()))
    return rules


def excluded(domain: str, excl: set[str]) -> bool:
    """域名命中排除表（含父域匹配，如 appsflyersdk.com 下的子域）。"""
    return any(domain == e or domain.endswith("." + e) for e in excl)


def has_parent(domain: str, parents: set[str]) -> bool:
    """判断域名是否存在被 parents 覆盖的真祖先父域。"""
    idx = domain.find(".")
    while idx != -1:
        if domain[idx + 1:] in parents:
            return True
        idx = domain.find(".", idx + 1)
    return False


def build_lines(
    rules: set[tuple[str, str]],
    policy: str,
    exclude: list[str] | set[str],
    include_ip: bool = True,
) -> list[str]:
    """按排除表过滤、去重并合并 IP 网段，返回 Loon 规则行列表。"""
    excl_domains: set[str] = set()
    excl_exact: set[tuple[str, str]] = set()
    for item in exclude:
        entry = item.strip()
        if not entry:
            continue
        if "," in entry:
            fields = [f.strip() for f in entry.split(",")]
            rtype = fields[0].upper()
            val = fields[1].lower()
            if rtype in ("IP-CIDR", "IP-CIDR6"):
                try:
                    net = ipaddress.ip_network(val, strict=False)
                    rtype, val = ip_type(str(net)), str(net)
                except ValueError:
                    continue
            excl_exact.add((rtype, val))
        else:
            excl_domains.add(entry.lower())

    keywords: set[str] = set()
    domains: set[str] = set()
    exact: set[str] = set()
    v4_nets: list[ipaddress.IPv4Network] = []
    v6_nets: list[ipaddress.IPv6Network] = []

    for rtype, val in rules:
        if (rtype, val) in excl_exact:
            continue
        if rtype == "DOMAIN-KEYWORD":
            keywords.add(val)
        elif rtype in ("DOMAIN", "DOMAIN-SUFFIX"):
            if excluded(val, excl_domains):
                continue
            if rtype == "DOMAIN-SUFFIX":
                domains.add(val)
            else:
                exact.add(val)
        elif include_ip and rtype in ("IP-CIDR", "IP-CIDR6"):
            try:
                net = ipaddress.ip_network(val, strict=False)
            except ValueError:
                continue
            if isinstance(net, ipaddress.IPv4Network):
                v4_nets.append(net)
            else:
                v6_nets.append(net)

    keywords_sorted = sorted(keywords)
    lines = [f"DOMAIN-KEYWORD,{k},{policy}" for k in keywords_sorted]
    # 子域被父域或 keyword 覆盖时去重（含 exact 与 suffix 同名重复）
    lines += [
        f"DOMAIN-SUFFIX,{d},{policy}"
        for d in sorted(domains)
        if not has_parent(d, domains) and not any(k in d for k in keywords_sorted)
    ]
    lines += [
        f"DOMAIN,{d},{policy}"
        for d in sorted(exact)
        if d not in domains and not has_parent(d, domains) and not any(k in d for k in keywords_sorted)
    ]
    if include_ip:
        lines += [f"IP-CIDR,{net},{policy},no-resolve" for net in ipaddress.collapse_addresses(v4_nets)]
        lines += [f"IP-CIDR6,{net},{policy},no-resolve" for net in ipaddress.collapse_addresses(v6_nets)]
    return lines


def main() -> None:
    """构建单条规则：目录名来自 argv[1]，产物写 <目录>/<名字>.list。"""
    if len(sys.argv) != 2:
        sys.exit("用法: build.py <规则目录>")
    rule_dir = Path(__file__).parent.parent / sys.argv[1]
    cfg = json.loads((rule_dir / "sources.json").read_text(encoding="utf-8"))
    name, policy = cfg["name"], cfg["policy"]
    exclude = cfg.get("exclude", [])
    include = cfg.get("include", [])
    include_ip = cfg.get("include_ip", True)

    rules: set[tuple[str, str]] = set()
    ok_sources = 0
    for url in cfg["sources"]:
        try:
            got = parse(fetch(url))
            rules |= got
            ok_sources += 1
            log(f"OK  {url} -> {len(got)} 条")
        except Exception as e:  # 单个上游失败不阻塞其余上游
            log(f"FAIL {url} -> {e}")
    if not ok_sources:
        sys.exit("全部上游拉取失败，保留旧产物不动")

    if include:
        rules |= parse("\n".join(include))

    lines = build_lines(rules, policy, exclude, include_ip=include_ip)
    out = rule_dir / f"{name}.list"
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    old_rules = [l for l in old.splitlines() if l.strip() and not l.startswith("#")]
    if not out.exists() or lines != old_rules:
        header = (
            f"# {name} — Loon 规则（自动生成，勿手改）\n"
            f"# 上游 {ok_sources}/{len(cfg['sources'])} 个源，共 {len(lines)} 条\n"
            f"# 生成时间：{datetime.now(HKT).isoformat(timespec='seconds')}\n"
        )
        out.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
        log(f"已更新 {out}（{len(lines)} 条）")
    else:
        log(f"无变化 {out}（{len(lines)} 条）")


if __name__ == "__main__":
    main()
