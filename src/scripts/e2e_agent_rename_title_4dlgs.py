#!/usr/bin/env python3
"""
E2E：admin 登录 → 找到「4D Language Gaussian Splatting」项目 → AI Agent 将 \\title 改为 4D-LGS → 校验 main.tex。

用法（需后端已启动且 LLM 可用）：
  cd backend && uv run --extra dev python scripts/e2e_agent_rename_title_4dlgs.py

环境变量：
  API_BASE   默认 http://127.0.0.1:8000
  ADMIN_EMAIL / ADMIN_PASSWORD  默认与 AuthService.ensure_default_admin 一致
"""
from __future__ import annotations

import json
import os
import re
import sys

import httpx

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@qq.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "abcd1234")
PROJECT_SUBSTR = "4D Language Gaussian Splatting"
QUERY = (
    "请修改论文项目中的主 tex 文件：把 \\title{...} 里的标题改成 **4D-LGS**（LaTeX 中写成 \\title{4D-LGS}），"
    "不要改动正文其它部分。先 read_file 再 edit_file。"
)


def _title_in_tex(content: str) -> str | None:
    m = re.search(r"\\title\{([^}]*)\}", content)
    return m.group(1).strip() if m else None


def main() -> int:
    with httpx.Client(timeout=httpx.Timeout(600.0, connect=30.0)) as client:
        lr = client.post(
            f"{API_BASE}/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        if lr.status_code != 200:
            print("登录失败:", lr.status_code, lr.text)
            return 1
        token = lr.json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        pr = client.get(f"{API_BASE}/api/v1/paper/projects", headers=h)
        pr.raise_for_status()
        projects = pr.json()
        proj = next(
            (p for p in projects if PROJECT_SUBSTR.lower() in (p.get("name") or "").lower()),
            None,
        )
        if not proj:
            print("未找到项目名包含:", PROJECT_SUBSTR)
            print("已有项目:", [p.get("name") for p in projects])
            return 1
        pid = proj["id"]
        print("项目:", pid, proj.get("name"))

        fr = client.get(f"{API_BASE}/api/v1/paper/projects/{pid}/files", headers=h)
        fr.raise_for_status()
        files = fr.json()
        main = next((f for f in files if f.get("filename") == "main.tex"), None)
        if not main:
            print("无 main.tex")
            return 1
        before = _title_in_tex(main["content"])
        print("修改前 \\title 内文字:", repr(before))

        print("调用 Agent 流式接口（可能需数分钟）…")
        events: list[dict] = []
        with client.stream(
            "POST",
            f"{API_BASE}/api/v1/paper/projects/{pid}/agent/chat/stream",
            headers={**h, "Content-Type": "application/json"},
            json={"query": QUERY, "conversation_id": None, "llm_model": None},
        ) as resp:
            if resp.status_code != 200:
                print("Agent HTTP", resp.status_code, resp.read().decode()[:500])
                return 1
            buf = ""
            for chunk in resp.iter_text():
                buf += chunk
                while "\n\n" in buf:
                    part, buf = buf.split("\n\n", 1)
                    for line in part.split("\n"):
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw:
                            continue
                        try:
                            events.append(json.loads(raw))
                        except json.JSONDecodeError:
                            pass
            tail = buf.strip()
            if tail.startswith("data:"):
                try:
                    events.append(json.loads(tail[5:].strip()))
                except json.JSONDecodeError:
                    pass

        err = [e for e in events if e.get("type") == "error"]
        done = [e for e in events if e.get("type") == "done"]
        files_changed = [e for e in events if e.get("type") == "file_changed"]

        for e in err:
            print("SSE error:", e.get("message"))
        if done:
            print("Agent 回答摘要:", (done[-1].get("answer") or "")[:300])
        print("file_changed 事件:", files_changed)

        fr2 = client.get(f"{API_BASE}/api/v1/paper/projects/{pid}/files", headers=h)
        fr2.raise_for_status()
        main2 = next(f for f in fr2.json() if f.get("filename") == "main.tex")
        after = _title_in_tex(main2["content"])
        print("修改后 \\title 内文字:", repr(after))

        if after == "4D-LGS":
            print("结果: 成功，标题已为 4D-LGS")
            return 0
        if err and not done:
            print("结果: 失败（仅有错误事件，未完成）")
            return 2
        print("结果: 未达标（期望 \\title{4D-LGS}）")
        return 3


if __name__ == "__main__":
    sys.exit(main())
