#!/usr/bin/env python3
"""build.py 解析与构建逻辑自检：python3 test_build.py，全过即退出码 0。"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))

from build import build_lines, excluded, parse

# DOMAIN-SUFFIX 原样保留；DOMAIN 精确行原样保留；KEYWORD 保留；UA 等不支持类型丢弃
assert parse("DOMAIN-SUFFIX,a.com") == {("DOMAIN-SUFFIX", "a.com")}
assert parse("DOMAIN,a.com,P") == {("DOMAIN", "a.com")}
assert parse("DOMAIN-KEYWORD,microsoft,P") == {("DOMAIN-KEYWORD", "microsoft")}
assert parse("USER-AGENT,Microsoft*,P") == set()
assert parse("IP-CIDR,1.2.3.0/24,no-resolve") == {("IP-CIDR", "1.2.3.0/24")}
assert parse("IP-CIDR6,2606:4700::/32") == {("IP-CIDR6", "2606:4700::/32")}
assert parse("104.16.0.0/13") == {("IP-CIDR", "104.16.0.0/13")}
assert parse("2606:4700::/32") == {("IP-CIDR6", "2606:4700::/32")}
# 畸形 CIDR / 垃圾行丢弃，主机位规范化
assert parse("999.1.1.1/8") == set()
assert parse("IP-CIDR,999.1.1.1/8") == set()
assert parse("IP-CIDR,1.2.3.4/24") == {("IP-CIDR", "1.2.3.0/24")}
assert parse("") == set()
assert parse("# 全是注释") == set()
# 大小写与逗号周围空格归一化
assert parse("DOMAIN-SUFFIX, Example.COM , Proxy") == {("DOMAIN-SUFFIX", "example.com")}
# Clash YAML 格式解析
yaml_sample = """
payload:
  - +.bitget.com # 注释
  - '+.bitkeep.com'
  - 20007249l4s.my-imcloud.com
  - 104.16.0.0/13
  - DOMAIN-SUFFIX,bgstatic.com
  - PROCESS-NAME,com.bitget.exchange
"""
assert parse(yaml_sample) == {
    ("DOMAIN-SUFFIX", "bitget.com"),
    ("DOMAIN-SUFFIX", "bitkeep.com"),
    ("DOMAIN", "20007249l4s.my-imcloud.com"),
    ("IP-CIDR", "104.16.0.0/13"),
    ("DOMAIN-SUFFIX", "bgstatic.com"),
}
# exclude 含父域匹配
assert excluded("x.mgid.com", {"mgid.com"})
assert not excluded("notmgid.com", {"mgid.com"})
# build_lines：精确/子域/keyword 去重、类型精确排除、IP 开关与网段合并
sample_rules = {
    ("DOMAIN", "a.com"),
    ("DOMAIN-SUFFIX", "a.com"),
    ("DOMAIN-SUFFIX", "sub.a.com"),
    ("DOMAIN", "deep.sub.a.com"),
    ("DOMAIN-KEYWORD", "onedrive"),
    ("DOMAIN-SUFFIX", "onedrive.com"),
    ("DOMAIN-KEYWORD", "microsoft"),
    ("DOMAIN-SUFFIX", "microsoft"),
    ("IP-CIDR", "10.0.0.1/32"),
    ("IP-CIDR", "10.0.0.0/24"),
    ("IP-CIDR", "10.0.1.0/24"),
    ("IP-CIDR6", "2606:4700::/32"),
}
assert build_lines(sample_rules, "P", ["DOMAIN-KEYWORD,microsoft"], include_ip=True) == [
    "DOMAIN-KEYWORD,onedrive,P",
    "DOMAIN-SUFFIX,a.com,P",
    "DOMAIN-SUFFIX,microsoft,P",
    "IP-CIDR,10.0.0.0/23,P,no-resolve",
    "IP-CIDR6,2606:4700::/32,P,no-resolve",
]
assert build_lines(sample_rules, "P", ["DOMAIN-KEYWORD,microsoft"], include_ip=False) == [
    "DOMAIN-KEYWORD,onedrive,P",
    "DOMAIN-SUFFIX,a.com,P",
    "DOMAIN-SUFFIX,microsoft,P",
]
assert build_lines(
    {("DOMAIN-SUFFIX", "a.com"), ("DOMAIN", "a.com"), ("DOMAIN-SUFFIX", "com")},
    "P",
    [],
) == ["DOMAIN-SUFFIX,com,P"]
# 裸域名排除仅作用于 DOMAIN/DOMAIN-SUFFIX，不误伤 DOMAIN-KEYWORD
assert build_lines(
    {("DOMAIN-KEYWORD", "onedrive"), ("DOMAIN-SUFFIX", "onedrive"), ("DOMAIN-SUFFIX", "onedrive.com")},
    "P",
    ["onedrive"],
) == ["DOMAIN-KEYWORD,onedrive,P"]
print("selfcheck ok")
