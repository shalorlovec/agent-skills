# Agent Skills

可复用的 AI Agent 技能集合，适用于 **Antigravity**、**Codex**、**Claude Code** 等支持 `SKILL.md` 规范的客户端。

## 技能列表

| Skill | 说明 | 目录 |
| :--- | :--- | :--- |
| **wufan-demand-submit** | 通过悟帆确定性 Webhook 通道向简道云产品需求库提交高质量产品需求（SHA-256 防改写校验、自动路由补全、默认 Dry-Run 安全锁） | [skills/wufan-demand-submit](skills/wufan-demand-submit/SKILL.md) |

---

## 快速安装

### 方式 1：直接下载 Release ZIP（推荐，无需 Git）
1. 前往 [Releases](https://github.com/shalorlovec/agent-skills/releases) 下载 `wufan-demand-submit.zip`；
2. 解压后把 `wufan-demand-submit/` 放到你的全局技能目录：
   - **Antigravity**：`~/.gemini/config/skills/wufan-demand-submit/`（或 `~/.agents/skills/wufan-demand-submit/`）
   - **Codex / Claude Code**：`~/.agents/skills/wufan-demand-submit/`

### 方式 2：Git Clone（方便后续一键更新）
```bash
git clone https://github.com/shalorlovec/agent-skills.git
cp -r agent-skills/skills/wufan-demand-submit ~/.agents/skills/
```

---

## 首次使用配置（粘贴一次，永久自动记住）

`wufan-demand-submit` 不在仓库中硬编码任何 Webhook 地址或凭证。首次使用时只需粘贴一次管理员提供的 Webhook 地址，脚本会自动保存到本机 `~/.config/wufan-demand-submit/config.json`（权限 `600`），**无需折腾 `~/.zshrc`**：

```bash
python3 ~/.agents/skills/wufan-demand-submit/scripts/submit_via_webhook.py \
  --set-webhook-url "<管理员提供的悟帆 Webhook 地址>"
```

*(如果直接在交互式终端运行 `--input demand.json` 且尚未配置，脚本也会自动提示你粘贴一次并记住；同时依然兼容 `WUFAN_DEMAND_WEBHOOK_URL` 环境变量。)*

详细用法见 [skills/wufan-demand-submit/SKILL.md](skills/wufan-demand-submit/SKILL.md)。
