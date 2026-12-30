# oceditor-ops

OCEditor 的运维仓（公开：Actions 免费）。这里只放自动化，不放待办、不放私有数据。

## AI PR Watch

`.github/workflows/ai-pr-watch.yml` 每 6 小时（+ 手动 `workflow_dispatch`）跑 `scripts/ai_pr_watch.py`：

- 扫 4 个公开仓（oceditor-webui / oceditor-core / oceditor-server / oceditor-client）发向 `beta` 的 open PR
- 描述里带 🤖🤖（在描述最后）的视为「AI 参与的 PR」纳入管理（见公开仓 `CONTRIBUTING.md` 的 AI PR 政策）
- 未在 PR 描述里补「自证五问」的：
  - 距 14 天期限还剩 7 / 3 / 1 天时各评论提醒一次（靠评论里的 `<!-- ai-remind-N -->` 去重）
  - 满 14 天仍没补 → 评论 + close PR
- 待办 issue 开在私有仓 **oceditor-issues**（assign 给维护者）：
  - 标签 `ai-pr/pending`（待补五问）→ `ai-pr/ready`（已补，待审）
  - PR 被关闭/合并后，对应 issue 自动关闭

凭据：本仓 Secrets 里的 `APP_ID` / `APP_PRIVATE_KEY`（GitHub App `oceditor-issuepr-mgr`，要装在 4 个公开仓 + oceditor-issues 上）。

## 公开仓需要的 PR 模板片段

四个公开仓的 `.github/PULL_REQUEST_TEMPLATE.md` 里用这对标记包住五问（脚本以此判断是否已补）：`<!-- ai-answers:start -->` … `<!-- ai-answers:end -->`，每问写成 `N. 问题 答：`，「答：」后面有内容才算答了。
