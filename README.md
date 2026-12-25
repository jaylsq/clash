# 分流规则

按表格顺序使用。YouTube 的部分 API 和图片使用 Google 域名，优先匹配可防止它们进入通用代理组。

| 订阅原文 | 策略组 | 覆盖范围 |
| --- | --- | --- |
| [YouTube.list](https://raw.githubusercontent.com/jaylsq/clash/main/rules/YouTube.list) | `YouTube` | YouTube、Music、视频、缩略图、字幕接口 |
| [Google.list](https://raw.githubusercontent.com/jaylsq/clash/main/rules/Google.list) | `Proxy` | 搜索、Gmail、地图、翻译、Gemini、AI Studio、DeepMind、Google Cloud、共享下载服务 |
| [Instagram.list](https://raw.githubusercontent.com/jaylsq/clash/main/rules/Instagram.list) | `Instagram` | Instagram、Facebook、Meta AI、Messenger、WhatsApp、Threads |

## 只接入这三组

将下面三行放在 Surge 的 `[Rule]` 下，放在 AI、流媒体、通用代理和兜底规则之前。替换已有的同类规则，保留设备专用例外。组名可按实际配置修改。Egern 可在规则集中分别引用上表的原文地址并选择相应策略。

```ini
RULE-SET,https://raw.githubusercontent.com/jaylsq/clash/main/rules/YouTube.list,YouTube,extended-matching
RULE-SET,https://raw.githubusercontent.com/jaylsq/clash/main/rules/Google.list,Proxy,extended-matching
RULE-SET,https://raw.githubusercontent.com/jaylsq/clash/main/rules/Instagram.list,Instagram,extended-matching
```

## 接入完整的公共分流

[查看分流顺序](config/Surge.dconf) · [47 个来源](config/sources.json) · [各来源条数和内容摘要](sources.lock.json)

完整分流已包含以上三组，并按用途整理了银行、媒体、Telegram、AI、支付、Apple、Microsoft、CDN、下载、局域网和国内 IP 等规则。使用 Surge 时把个人规则写在引用之前。文件末尾有 `FINAL`，引用之后的规则不会生效。请勿将其作为带节点的完整配置导入。

```ini
[Rule]
#!include https://raw.githubusercontent.com/jaylsq/clash/main/config/Surge.dconf
```

需要预先定义的策略组为 `Proxy`、`YouTube`、`Instagram`、`HK`、`Emby`、`TikTok`、`Spotify`、`Netflix`、`Telegram`、`AI`、`US`、`Apple`、`Microsoft` 和 `Final`。分流策略与节点选择分开管理，订阅凭据和证书留在设备上。

## 维护

每天北京时间 04:17 计划检查一次。检查 47 个来源，其中 5 份上游列表与[补充规则](config/extra.json)合并为 3 份订阅，另外 42 项继续由客户端直接引用。域名集与普通规则集保持各自格式。Google 共享的 `gvt2.com` 归入 Proxy。原有根目录的列表和 SRS 订阅路径保持不变。新列表使用 Surge 规则格式。

[运行记录与手动检查](https://github.com/jaylsq/clash/actions/workflows/sync-rules.yml) · [更新脚本](scripts/update.py)

在仓库根目录运行 `python3 scripts/update.py` 可复现检查。需要 Python 3.9+ 和 curl。三组订阅的来源下载失败、格式异常、条目异常减少或分流测试失败时不会发布本轮结果。其他外部链接异常时保留该项上次的摘要并在运行记录中警告。台湾流媒体 IP 允许上游明确标注的空集合。仅注释和日期变化不会产生提交。编辑来源时同步核对公共分流文件，避免直接编辑自动生成的三份列表。

## 来源

- [Rabbit-Spec/Surge](https://github.com/Rabbit-Spec/Surge) 提供 YouTube、Instagram、Facebook 和 Meta 等域名与地址数据。生成时加入补充域名、去重并调整共享域名归属。
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) 提供 Google 规则。修改版及对应生成脚本按 [GPL-2.0](licenses/Google-GPL-2.0.txt) 提供。
- [Sukka](https://ruleset.skk.moe/)、[QuixoticHeart](https://github.com/QuixoticHeart/rule-set) 等其余远程列表保留来源链接。具体地址见来源清单。
