# Loon_Rules

[![update-rules](https://github.com/EncoTime/Loon_Rules/actions/workflows/update.yml/badge.svg)](https://github.com/EncoTime/Loon_Rules/actions/workflows/update.yml)

Loon 代理规则订阅仓库 —— CoffeeOwl 维护，多上游自动聚合、清洗与去重。

## 规则列表

| 规则 | 策略组 | 覆盖范围 | 订阅 |
|------|--------|----------|:----:|
| [finance](finance/) | `Finance` | 加密货币全量聚合（主流交易所、钱包、DeFi / DEX、行情与浏览器，无 IP 段） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/finance/finance.list) |
| [1password](1password/) | `1Password` | 1Password / AgileBits 核心服务（已剔除第三方客服域） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/1password/1password.list) |
| [cloudflare](cloudflare/) | `Cloudflare` | Cloudflare 官方服务与 IPv4 / IPv6 段（已剔除 PaaS 与统计追踪域） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/cloudflare/cloudflare.list) |
| [meta](meta/) | `Meta` | Facebook / Instagram / WhatsApp / Threads / Oculus / Meta AI（已剔除广告追踪域） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/meta/meta.list) |
| [microsoft](microsoft/) | `Microsoft` | Azure / Office / Xbox / GitHub / Bing 等核心服务（已剔除广告遥测与宽泛 CDN） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/microsoft/microsoft.list) |
| [google](google/) | `Google` | Google 核心服务（含 YouTube / Firebase / Gemma，已剔除广告与追踪域） | [Raw](https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/google/google.list) |

> [!TIP]
> 在 Loon 中添加远程规则时建议将 `finance` 放在 `microsoft` 与 `cloudflare` 之前，确保 `bybit-exchange.github.io` 与 `okx.com.cdn.cloudflare.net` 等专属子域优先命中 `Finance`。

## 订阅地址

可直接点击代码块右上角复制所需链接，在 Loon 中添加远程规则并自选策略组：

```text
# finance (加密货币全量聚合)
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/finance/finance.list

# 1password
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/1password/1password.list

# cloudflare (含 IPv4 / IPv6)
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/cloudflare/cloudflare.list

# meta
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/meta/meta.list

# microsoft
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/microsoft/microsoft.list

# google
https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/google/google.list
```

## 工作方式

- **自动更新**：每天北京时间 05:00（`cron 0 21 * * *` UTC）由 GitHub Actions 自动运行，先执行自检再构建全部规则
- **多格式兼容**：支持 Loon / Surge / Clash YAML（含 `+.domain` 与精确主机名）及裸 CIDR，拉取失败时自动重试（网络异常 / 5xx）
- **清洗与合并**：按 `exclude` 剔除噪声（支持父域匹配与按类型精确排除）并合入 `include` → 关键字 / 父域 / 精确域名去重 → IP-CIDR 网段合并
- **幂等提交**：仅在规则内容实际变化时更新并提交（忽略时间戳）；单个上游或单条规则失败不阻塞其余更新，CI 会汇总并报告失败状态

## 本地构建与自检

```bash
# 运行解析与构建逻辑自检
python3 scripts/test_build.py

# 构建指定规则（如 finance）
python3 scripts/build.py finance

# 批量构建全部规则
for dir in */sources.json; do
  python3 scripts/build.py "$(dirname "$dir")"
done
```