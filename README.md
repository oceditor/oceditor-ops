# oceditor-private

OCEditor 的私有运维仓：放不在公开仓里跑的自动化。

## AI PR Watch

`.github/workflows/ai-pr-watch.yml` 每 6 小时（+ 手动 `workflow_dispatch`）跑 `scripts/ai_pr_watch.py`：

- 扫 4 个公开仓（oceditor-webui / oceditor-core / oceditor-server / oceditor-client）发向 `beta` 的 open PR
- 描述里带 🤖🤖 的视为「AI 参与的 PR」纳入管理（见公开仓 `CONTRIBUTING.md` 的 AI PR 政策）
- 未在 PR 描述里补「自证五问」的：
  - 距 14 天期限还剩 7 / 3 / 1 天时各评论提醒一次（靠评论里的 `<!-- ai-remind-N -->` 去重）
  - 满 14 天仍没补 → 评论 + close PR
- 在**本仓**开 issue 当维护者待办（assign 给维护者）：
  - 标签 `ai-pr/pending`（待补五问） → `ai-pr/ready`（已补，待审）
  - PR 被关闭/合并后，对应 issue 自动关闭
- 需要凭据：本仓 Secrets 里的 `APP_ID` / `APP_PRIVATE_KEY`（GitHub App `oceditor-issuepr-mgr`，装在本仓 + 4 个公开仓上）

## 公开仓需要的 PR 模板片段

4 个公开仓的 `.github/PULL_REQUEST_TEMPLATE.md` 里要有这段（脚本按这对标记判断五问是否已补）：

```markdown
<!-- 用了 AI 工具（写代码/写测试/写文档都算）就在描述最后加 🤖🤖，并在下面补全自证五问 -->
<!-- ai-answers:start -->
1. 现在是否已有解决方法？
2. 改了什么文件？
3. 是否改了契约，为什么？
4. 加了什么依赖，为什么加，测过有没有恶意代码了吗？
5. 你测了吗（测试脚本是什么）？复现了吗（复现过程是什么，跑复现开调试了吗）？
<!-- ai-answers:end -->
```

（回答直接写在每个问题后面即可，不要留占位。）
