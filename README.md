# Loon_Rules

Loon 代理规则订阅仓库 —— CoffeeOwl 维护，多上游自动聚合。

## 规则列表

| 规则 | 订阅链接 | 说明 |
|------|----------|------|
| [finance](finance/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/finance/finance.list` | 加密货币全量聚合（主流交易所 Binance / OKX / Bybit / Bitget / Coinbase / Kraken / HTX / Gate / MEXC / KuCoin 等、主流钱包、DeFi / DEX、行情与区块浏览器，已剔除第三方、广告追踪与 IP 段） |
| [1password](1password/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/1password/1password.list` | 1Password / AgileBits 核心服务（已剔除第三方营销客服域） |
| [cloudflare](cloudflare/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/cloudflare/cloudflare.list` | Cloudflare 官方服务与 IPv4/IPv6 段（已剔除 PaaS 与统计追踪域） |
| [meta](meta/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/meta/meta.list` | Meta 旗下服务（Facebook / Instagram / WhatsApp / Threads / Oculus / Meta AI，已剔除广告追踪域） |
| [microsoft](microsoft/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/microsoft/microsoft.list` | Microsoft 核心服务（Azure / Office / Xbox / GitHub / Bing 等，已剔除广告遥测与宽泛 CDN 域） |
| [google](google/) | `https://raw.githubusercontent.com/EncoTime/Loon_Rules/main/google/google.list` | Google 核心服务（含 YouTube / Firebase / Gemma 等，已剔除广告与追踪域） |

## 工作方式

- 每天北京时间凌晨 5 点（GitHub Actions，`cron 0 21 * * *` UTC）自动运行，先执行自检再构建全部规则
- 支持 Loon / Surge / Clash YAML（含 `+.domain` 与精确主机名）及裸 CIDR 等多格式上游，拉取失败时自动重试（仅网络异常/5xx）
- 流程：拉取各上游名单 → 按 `exclude` 清洗（支持父域匹配与按类型精确排除）并合入 `include` → 关键字/父域/精确域名去重及 IP-CIDR 网段合并 → 生成 Loon 格式 `.list`
- 仅在规则内容真正变化时更新文件并提交（忽略时间戳）；单个上游或单条规则失败不阻塞其余规则更新，CI 仍会汇总并报告失败状态
- Loon 中添加远程规则，指向上面的订阅链接，策略组自选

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