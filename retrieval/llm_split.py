"""Generate SkillRet supplemental searches from the original question."""

import json
import os
import time
from pathlib import Path

import requests


RULES = Path(__file__).resolve().parents[1] / "config" / "skillret-llm-split.txt"
MODEL = os.environ.get("SKILLRET_LLM_MODEL", "deepseek-flash")
BASE_URL = os.environ.get("SKILLRET_LLM_BASE_URL", "https://uniapi.thingo.com.cn/v1")


class SplitError(ValueError):
    """A model response that cannot be used as a retrieval plan."""


def checked_branches(payload, question):
    branches = payload.get("branches") if isinstance(payload, dict) else None
    if not isinstance(branches, list) or len(branches) > 3:
        raise SplitError("拆分结果必须包含 0–3 条补查")

    def clean_text(value):
        return isinstance(value, str) and 0 < len(value.strip()) <= 1200

    def normalized(value):
        return " ".join(value.split())

    source = normalized(question)
    queries = {source.casefold()}
    for branch in branches:
        if not isinstance(branch, dict) or set(branch) != {
            "goal", "input", "output", "constraints", "search_query", "evidence"
        }:
            raise SplitError("补查字段不完整")
        if any(not clean_text(branch[key]) for key in ("goal", "input", "output", "search_query")):
            raise SplitError("补查内容缺失或过长")
        constraints = branch["constraints"]
        if not isinstance(constraints, list) or any(not clean_text(item) for item in constraints):
            raise SplitError("补查限制格式无效")
        evidence = branch["evidence"]
        if not isinstance(evidence, list) or not evidence or any(
            not clean_text(quote) or normalized(quote) not in source for quote in evidence
        ):
            raise SplitError("补查证据须来自题干原文")
        query = normalized(branch["search_query"]).casefold()
        if query in queries:
            raise SplitError("补查语句重复")
        queries.add(query)
    return branches


def plan(question):
    started = time.perf_counter()
    key = os.environ.get("SKILLRET_LLM_API_KEY")
    if not key:
        return {"status": "fallback", "model": MODEL, "ms": 0,
                "reason": "后端未配置 LLM 密钥", "branches": []}
    try:
        response = requests.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": RULES.read_text(encoding="utf-8")},
                    {"role": "user", "content": json.dumps({"question": question}, ensure_ascii=False)},
                ],
                "temperature": 0,
                "max_tokens": 2400,
                "response_format": {"type": "json_object"},
                "thinking": {"type": "disabled"},
            },
            timeout=(5, 45),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise SplitError(f"LLM 接口返回 HTTP {response.status_code}")
        body = response.json()
        choice = body["choices"][0]
        if choice.get("finish_reason") == "length":
            raise SplitError("LLM 输出达到长度上限")
        branches = checked_branches(json.loads(choice["message"]["content"]), question)
        return {"status": "ok", "model": body.get("model") or MODEL,
                "ms": round((time.perf_counter() - started) * 1000), "branches": branches}
    except SplitError as error:
        reason = str(error)
    except requests.Timeout:
        reason = "LLM 调用超时"
    except requests.RequestException:
        reason = "LLM 连接失败"
    except (KeyError, IndexError, TypeError, ValueError):
        reason = "LLM 返回格式无效"
    return {"status": "fallback", "model": MODEL, "ms": round((time.perf_counter() - started) * 1000),
            "reason": reason, "branches": []}
