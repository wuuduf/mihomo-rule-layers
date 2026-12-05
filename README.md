# mihomo 分层规则

将 12 份公开订阅按匹配条件拆分，供 mihomo 配置先匹配域名，再处理已有目标 IP、进程和地区兜底。另将 Adobe 域名表转换为适合 mihomo 域名索引的格式。所有下载地址均在 [sources.json](sources.json) 中。

| 文件 | mihomo 格式 | 内容 |
| --- | --- | --- |
| `rules/<来源>/domain.list` | `classical / text` | 上游的域名、域名关键词和 GEOSITE 条目 |
| `rules/<来源>/ip.list` | `classical / text` | 目标 IP、网段、ASN 等规则，按原条目保留 `no-resolve` |
| `rules/ProxyMedia/process.list` | `classical / text` | 上游的进程和 URL 条件，匹配取决于内核支持 |
| `rules/adobe/domain.list` | `domain / text` | 原表中的精确域名保持精确匹配，域名后缀以 `+.` 表示 |

例如，Google FCM 同时使用 [domain.list](https://raw.githubusercontent.com/wuuduf/mihomo-rule-layers/main/rules/GoogleFCM/domain.list) 和 [ip.list](https://raw.githubusercontent.com/wuuduf/mihomo-rule-layers/main/rules/GoogleFCM/ip.list)。在配置里将两份文件设为独立的 HTTP rule-provider，指向相同的策略，分别排列在域名段和 IP 段。需要每天检查更新时，将 provider 的 `interval` 设为 `86400`。

## 每日构建

[GitHub Actions](https://github.com/wuuduf/mihomo-rule-layers/actions/workflows/update.yml) 计划在北京时间 08:47（UTC 00:47）更新。工作流运行测试、下载全部上游、解析并生成分类文件，有变化时提交。遇到下载失败、空源或无法处理的规则类型时，已发布的版本继续可用。合法来源删光某一层的条目时，该层会发布为空。GitHub 的实际启动时间可能晚于计划时间。

本地可在 Python 3 虚拟环境内执行：

```sh
python -m pip install 'PyYAML>=6,<7'
python -m unittest discover -s tests
python build.py
```

## 数据来源

- ACL4SSR 提供局域网、Google FCM、Apple、Telegram、Netflix、国外媒体、代理与中国域名规则，使用 CC BY-SA 4.0。此处对原表作了分类。[上游项目](https://github.com/ACL4SSR/ACL4SSR) · [许可证](licenses/CC-BY-SA-4.0.txt)
- OverseasAI 来源于 viewer12 整理的公开规则，项目内记录了 blackmatrix7 等原始来源。[上游项目](https://github.com/viewer12/OverseasAI.list) · [许可证](licenses/OverseasAI-LICENSE.txt)
- ClaudeCode 取自 wuuduf 的规则库。CMBlog 与 Adobe 取自 cmliu 的 ACL4SSR 规则库，Adobe 列表标注了 a-dove-is-dumb 上游。[ClaudeCode](https://github.com/wuuduf/ruleset/blob/main/claude-code.yaml) · [cmliu 规则库](https://github.com/cmliu/ACL4SSR) · [Adobe 上游许可](licenses/Adobe-upstream-LICENSE.txt)
- MergedAdOther 取自 wuuduf 的去广告合并仓库。完整域名表可直接订阅该仓库的 `domains.txt`。[合并规则与来源](https://github.com/wuuduf/mihomo-adblock-merged) · [Sukka 许可](licenses/AGPL-3.0.txt) · [ACL4SSR 许可](licenses/CC-BY-SA-4.0.txt)
