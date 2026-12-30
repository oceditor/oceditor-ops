#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI PR watch —— 在 oceditor-private 的 GitHub Actions 里运行。

用 GitHub App 安装 token 轮询 4 个公开仓的 beta PR：
  * 描述里带 🤖🤖（= AI 参与）的 PR 纳入管理
  * 截止前 7 / 3 / 1 天各提醒一次（评论里放去重标记）
  * 提交 14 天内没在描述里补「自证五问」→ 评论并按政策关闭
  * 在 oceditor-private 开 issue 当维护者待办（assign 给 ASSIGNEE）

约定：PR 描述里用下面这对标记包住五问回答：
  <!-- ai-answers:start -->
  1. ...
  ...
  5. ...
  <!-- ai-answers:end -->
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

OWNER = "oceditor"
REPOS = ("oceditor-webui", "oceditor-core", "oceditor-server", "oceditor-client")
PRIVATE_REPO = os.environ.get("PRIVATE_REPO", "oceditor/oceditor-issues")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
ASSIGNEE = os.environ.get("ASSIGNEE", "xiaodi001-01")

DEADLINE_DAYS = 14
REMIND_DAYS = (7, 3, 1)
LABEL_PENDING = "ai-pr/pending"
LABEL_READY = "ai-pr/ready"
ANS_START = "<!-- ai-answers:start -->"
ANS_END = "<!-- ai-answers:end -->"
API = "https://api.github.com"

if not TOKEN:
    sys.exit("GH_TOKEN 为空：检查 workflow 里 create-github-app-token 那步")


def call(method, path, body=None, ok=(200, 201, 204)):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "oceditor-ai-pr-watch",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if e.code not in ok:
            print("[warn] %s %s -> %s %r" % (method, path, e.code, e.read()[:200]))
        return None


def paged(path, query=""):
    sep = "&" if "?" in path else "?"
    out, page = [], 1
    while True:
        chunk = call("GET", "%s%sper_page=100&page=%d%s" % (path, sep, page, query))
        if not chunk:
            break
        out.extend(chunk)
        if len(chunk) < 100:
            break
        page += 1
    return out


def parse_dt(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def declares_no_ai(body):
    """PR 模板里的「- [x] 本 PR 未使用 AI 工具」勾上了 = 声明没使用 AI。"""
    return re.search(r"^\s*[-*]\s*\[[xX]\]\s*本 PR 未使用 AI 工具", body, re.M) is not None


def has_answers(body):
    """模板里的每问写成 `N. 问题 答：……`；「答：」后面有内容（非占位）才算答了。"""
    if ANS_START not in body or ANS_END not in body:
        return False
    block = body.split(ANS_START, 1)[1].split(ANS_END, 1)[0]
    got = set()
    for line in block.splitlines():
        m = re.match(r"^\s*([1-5])[.、:：)）]\s*(.*)$", line.strip())
        if not m or "答：" not in m.group(2):
            continue
        ans = m.group(2).split("答：", 1)[1].strip()
        if ans and ans not in ("（未填）", "(未填)", "未填", "-", "...", "<在这里写>"):
            got.add(m.group(1))
    return len(got) == 5


def has_comment_marker(repo, num, marker):
    for c in paged("/repos/%s/%s/issues/%d/comments" % (OWNER, repo, num)):
        if marker in (c.get("body") or ""):
            return True
    return False


def ensure_label(name, color, desc):
    call("POST", "/repos/%s/labels" % PRIVATE_REPO,
         {"name": name, "color": color, "description": desc}, ok=(201, 422))


def find_todo(issues, repo, num):
    marker = "<!-- ai-pr:%s#%d -->" % (repo, num)
    for i in issues:
        if marker in (i.get("body") or ""):
            return i
    return None


def answers_block(body):
    if ANS_START in body and ANS_END in body:
        return body.split(ANS_START, 1)[1].split(ANS_END, 1)[0].strip()
    return "（未填）"


def main():
    now = datetime.now(timezone.utc)
    ensure_label(LABEL_PENDING, "d4c5f9", "AI PR：待补自证五问")
    ensure_label(LABEL_READY, "0e8a16", "AI PR：五问已补，待审")

    todo_issues = paged("/repos/%s/issues" % PRIVATE_REPO, "&state=all")
    touched = set()

    for repo in REPOS:
        prs = paged("/repos/%s/%s/pulls" % (OWNER, repo), "&state=open&base=beta")
        for pr in prs:
            body = pr.get("body") or ""
            # fail-closed：除非明确勾了「未使用 AI 工具」，否则都按 AI PR 处理
            is_ai = body.rstrip().endswith("🤖🤖") or not declares_no_ai(body)
            if not is_ai:
                continue
            num = pr["number"]
            touched.add((repo, num))
            created = parse_dt(pr["created_at"])
            deadline = created + timedelta(days=DEADLINE_DAYS)
            left = (deadline - now).total_seconds() / 86400.0
            answered = has_answers(body)

            todo = find_todo(todo_issues, repo, num)

            if answered:
                # 待办 issue：建/更新为「待审」
                if todo is None:
                    payload = {
                        "title": "[AI PR 待审] %s#%d %s" % (repo, num, pr["title"]),
                        "body": ("<!-- ai-pr:%s#%d -->\n"
                                 "- 仓库：%s\n- PR：%s\n- 作者：@%s\n- 提交：%s\n- 截止：%s\n"
                                 "\n## 自证五问\n%s\n"
                                 % (repo, num, repo, pr["html_url"], pr["user"]["login"],
                                    pr["created_at"], deadline.isoformat(), answers_block(body))),
                        "labels": [LABEL_READY],
                        "assignees": [ASSIGNEE],
                    }
                    call("POST", "/repos/%s/issues" % PRIVATE_REPO, payload)
                elif todo.get("state") == "open":
                    call("PATCH", "/repos/%s/issues/%d" % (PRIVATE_REPO, todo["number"]),
                         {"labels": [LABEL_READY],
                          "title": "[AI PR 待审] %s#%d %s" % (repo, num, pr["title"]),
                          "body": ("<!-- ai-pr:%s#%d -->\n- 仓库：%s\n- PR：%s\n- 作者：@%s\n- 提交：%s\n- 截止：%s\n"
                                   "\n## 自证五问（已补）\n%s\n"
                                   % (repo, num, repo, pr["html_url"], pr["user"]["login"],
                                      pr["created_at"], deadline.isoformat(), answers_block(body)))})
                continue

            # 未答
            if left <= 0:
                # 14 天到期：回到期评论 + close PR
                marker = "<!-- ai-close-14 -->"
                if not has_comment_marker(repo, num, marker):
                    call("POST", "/repos/%s/%s/issues/%d/comments" % (OWNER, repo, num),
                         {"body": "⏰ 已超过 14 天仍未在 PR 描述里补「自证五问」（也没有勾「本 PR 未使用 AI 工具」），按《AI PR Policy》关闭。补全后欢迎重新开 PR。\n\n" + marker})
                call("PATCH", "/repos/%s/%s/pulls/%d" % (OWNER, repo, num), {"state": "closed"})
                if todo is not None and todo.get("state") == "open":
                    call("PATCH", "/repos/%s/issues/%d" % (PRIVATE_REPO, todo["number"]), {"state": "closed"})
                continue

            due = next((d for d in sorted(REMIND_DAYS) if left <= d), None)
            if due is not None:
                marker = "<!-- ai-remind-%d -->" % due
                if not has_comment_marker(repo, num, marker):
                    call("POST", "/repos/%s/%s/issues/%d/comments" % (OWNER, repo, num),
                         {"body": "⏰ 提醒：这个 PR 还没有在 PR 描述里补「自证五问」（或者没用 AI 的话，请勾上 PR 模板里的「本 PR 未使用 AI 工具」并保留模板）。\n"
                                  "距 14 天期限还有 **%d 天**（截止 %s UTC）。请编辑 PR 描述，在 %s / %s 之间补全 5 个回答；到期未补将按政策关闭。\n\n%s"
                                  % (due, deadline.strftime("%Y-%m-%d %H:%M"), ANS_START, ANS_END, marker)})

            if todo is None:
                payload = {
                    "title": "[AI PR 待补] %s#%d %s" % (repo, num, pr["title"]),
                    "body": ("<!-- ai-pr:%s#%d -->\n"
                             "- 仓库：%s\n- PR：%s\n- 作者：@%s\n- 提交：%s\n- 截止：%s\n"
                             "\n自证五问还没补（到期会自动关闭 PR）。\n"
                             % (repo, num, repo, pr["html_url"], pr["user"]["login"],
                                pr["created_at"], deadline.isoformat())),
                    "labels": [LABEL_PENDING],
                    "assignees": [ASSIGNEE],
                }
                call("POST", "/repos/%s/issues" % PRIVATE_REPO, payload)

    # 收尾：待办 issue 对应的 PR 已经被关/合并 → 把 issue 也关掉
    for i in todo_issues:
        if i.get("state") != "open":
            continue
        m = re.search(r"<!-- ai-pr:([a-z-]+)#(\d+) -->", i.get("body") or "")
        if not m:
            continue
        repo, num = m.group(1), int(m.group(2))
        if (repo, num) in touched:
            continue
        pr = call("GET", "/repos/%s/%s/pulls/%d" % (OWNER, repo, num))
        if not pr or pr.get("state") != "open":
            call("PATCH", "/repos/%s/issues/%d" % (PRIVATE_REPO, i["number"]), {"state": "closed"})

    print("done: scanned %d repos" % len(REPOS))


if __name__ == "__main__":
    main()
