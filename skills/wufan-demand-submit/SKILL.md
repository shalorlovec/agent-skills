---
name: wufan-demand-submit
description: >-
  通过悟帆确定性 Webhook 通道向简道云产品需求库提交高质量产品需求。保留本地上下文整理的完整需求场景（SHA-256 逐字节防改写校验），并自动调用服务端字典表补齐产品经理/研发/UED 及归属模块路由字段。适用于“提产品需求”“提交需求到简道云”“把整理好的需求录进需求库”等场景。
---

# 悟帆产品需求确定性直提（wufan-demand-submit）

本技能用于将本地整理好的高质量产品需求，通过悟帆「确定性提单工作流」安全、原样地提交到简道云产品需求库：
- **零二次改写**：脚本自动计算 `bugtitle_sha256` 与 `bugscene_sha256`，服务端工作流写入前强制校验，防止任何中间环节改写或压缩正文。
- **自动路由防卡单**：服务端查「产品经理字典表」自动补齐 `product_create`、`product_yt`、`productline_yt`、`module_yt`、`rd_yt`、`ued_yt`、`product_module` 等全部路由字段，提交即路由到对应产品经理。
- **默认只读安全锁**：默认仅执行 `dry_run=true`（0 写入），必须用户明确确认后才加 `--submit --confirm` 正式建单。

## 首次使用配置（粘贴一次，永久自动记住）

脚本按以下顺序自动读取悟帆 Webhook 地址：`--webhook-url` > 环境变量 `WUFAN_DEMAND_WEBHOOK_URL` > 本机配置文件 `~/.config/wufan-demand-submit/config.json`（权限 `600`）。

- **首次使用**：直接运行脚本若返回 `webhook_url_missing`（退出码 `2`），请向用户索取管理员提供的悟帆 Webhook 地址一次，并执行下方命令持久化保存（之后无需配置 `~/.zshrc` 或重复粘贴）：
  ```bash
  python3 scripts/submit_via_webhook.py --set-webhook-url "<管理员提供的悟帆 Webhook 地址>"
  ```
- **安全约束**：切勿将真实 Webhook 地址写入项目仓库、文档或聊天公开记录中。

## 标准执行流程（严格遵守）

### 第 1 步：撰写场景与核对受控字段

在生成提交 JSON 前，**务必先读取以下两份参考规范**：
- 撰写 `bugscene` 正文前 → 读取 [references/bugscene-guide.md](references/bugscene-guide.md)（五维度高质量模板、禁止编造数字、排除方案类问题、原话保真原则）。
- 选择 `productline_create` / `module_create` 前 → 读取 [references/module-catalog.md](references/module-catalog.md)（全产品线受控模块目录与易错边界说明）。

核对以下字段：

| 字段 | 必填 | 说明 |
| :--- | :---: | :--- |
| `bugtitle` | 是 | 简明需求标题 |
| `bugscene` | 是 | 完整需求场景（建议覆盖业务场景、功能操作、痛点影响、需求价值、竞品分析；保留原始细节，不压缩） |
| `productline_create` | 是 | 对外产品线（如 `FineBI Cloud`、`简道云`） |
| `module_create` | 是 | 对外模块（必须匹配字典表受控枚举；若不确定可先跑 `dry_run`，错误回执会返回合法候选列表） |
| `origin_type_show` | 是 | 数组：`["常规客户需求"]` / `["共创客户需求"]` / `["帆软内部需求"]`。**只要涉及具体客户，禁止选 `帆软内部需求`** |
| `com_name` | 客户需求必填 | 客户全称 |
| `com_id` | 选填 | 客户 ID（未传时服务端会尝试按 `com_name` 精确反查历史单，若不唯一会拒绝并提示补填） |
| `demand_block` | 选填 | 数组：`["不阻塞"]` 或 `["阻塞上线/推广"]` |
| `product_form` | 选填 | 数组：`["公有云"]` / `["私有化部署（独享版）"]` / `["Jodoo/全球化场景"]` |
| `creator_id` | 是 | **提交人自己的企业英文账号**（服务端自动查通讯录核验在职状态并补齐部门） |
| `pm_override` | 选填 | 如需指定特定负责 PM，传其英文账号 |

样例格式见 [references/payload-example.json](references/payload-example.json)。

### 第 2 步：先执行 Dry-Run 校验（强制，0 写入）
将整理好的字段写入临时 JSON 文件（如 `demand.json`），执行：

```bash
python3 scripts/submit_via_webhook.py --input demand.json
```

向用户展示：
1. 即将提交的完整标题、产品线/模块、需求来源、客户信息、提交人账号；
2. 完整的 `bugscene` 正文；
3. Dry-Run 触发回执（`HTTP 200` + `run_id`）及在悟帆自动化日志中的校验状态（`dry_run_validated`、命中的负责 PM）。

### 第 3 步：用户明确确认后正式提交
**仅当用户明确回复同意提交后**，再追加 `--submit --confirm` 执行真实写入：

```bash
python3 scripts/submit_via_webhook.py --input demand.json --submit --confirm
```

- 禁止在用户未确认时跳过 Dry-Run 直接带 `--submit --confirm`。
- 同一需求重跑会自动使用确定性 `idempotency_key` 防止重复建单。
- 正式提交后约 5~10 秒可在悟帆自动化日志或简道云需求库查回新生成的 `jdy_bugid` 与直达链接。
