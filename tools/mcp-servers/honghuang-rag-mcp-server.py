#!/usr/bin/env python3
"""
《佛本是道》中国洪荒流修仙知识库 MCP Server (Stdio JSON-RPC 2.0)
Server Name: honghuang-rag
触发关键词：洪荒、修仙、RAG、佛本是道、法宝、先天灵宝、先天至宝、三清、祖巫、巫妖、杀劫、境界、阵法、神通、周青

严格遵循 Model Context Protocol (MCP) Stdio 通信规范：
- 净化 stdout，任何日志仅输出至 stderr；
- 暴露 3 个标准 MCP 工具：
  1. honghuang_rag_search: 混合向量+倒排余弦+专名实体加权检索，返回设定卡与[第X章《章节名》|chXXX_ckYY]原著证据；
  2. honghuang_lore_lookup: 查询洪荒六大维度（世界观/人物势力/境界/法宝灵宝/功法杀阵/共现图谱）完整设定卡片；
  3. honghuang_chapter_reader: 按章节序号(1~471)读取《佛本是道》原著清洗后章节正文与元数据。
"""

import json
import sys
from pathlib import Path

# 100% 保护 stdout 仅用于 MCP JSON-RPC 帧输出
_REAL_STDOUT = sys.stdout
sys.stdout = sys.stderr

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "honghuang_rag"))

from fobenshidao_rag_system import HonghuangRAGEngine  # noqa: E402

_ENGINE: HonghuangRAGEngine | None = None


def get_engine() -> HonghuangRAGEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = HonghuangRAGEngine()
    return _ENGINE


MCP_TOOLS = [
    {
        "name": "honghuang_rag_search",
        "description": (
            "【自动触发：当用户提问或任务命中“洪荒、修仙、RAG、佛本是道、法宝、灵宝、三清、祖巫、杀劫、境界、神通、阵法”等关键词时必调】"
            "在213万字《佛本是道》洪荒流原著RAG向量知识库中执行混合语义检索，返回命中的核心设定词条与带严格章节溯源([第X章《章节名》|chXXX_ckYY])的原著段落证据，杜绝模型幻觉。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "检索问题或关键词（例如：'混沌钟的威能与来历'、'洪荒修仙境界划分'、'十二都天神煞大阵与盘古真身'）",
                },
                "top_k": {
                    "type": "integer",
                    "description": "返回的原著章节证据块数量（默认 4，范围 1~10）",
                    "default": 4,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "honghuang_lore_lookup",
        "description": (
            "查询《佛本是道》中国洪荒流六大核心维度结构化设定语料库（worldview_and_laws:世界观法则 / "
            "characters_and_factions:人物与大教势力 / cultivation_realms:修炼境界 / treasures_and_artifacts:先天至宝与法宝 / "
            "spells_and_arrays:神通与杀阵 / relations:人物共现关系网），或直接按实体名称（如'太上老君'、'诛仙剑阵'、'大罗金仙'）查询原著引文。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "维度键名（如 'treasures_and_artifacts'、'cultivation_realms'）或具体洪荒实体名（如 '混沌钟'、'准提道人'、'斩三尸'）",
                }
            },
            "required": ["keyword"],
        },
    },
    {
        "name": "honghuang_chapter_reader",
        "description": "按章节序号（1~471）读取《佛本是道》原著指定章节的完整元数据、登场洪荒实体列表与清洗后原文片段。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "chapter_seq": {
                    "type": "integer",
                    "description": "章节序号（1 ~ 471）",
                },
                "max_chars": {
                    "type": "integer",
                    "description": "最多返回的原文字符数（默认 1800）",
                    "default": 1800,
                },
            },
            "required": ["chapter_seq"],
        },
    },
]


def handle_tool_call(name: str, arguments: dict) -> str:
    eng = get_engine()
    if name == "honghuang_rag_search":
        q = str(arguments.get("query", "")).strip()
        top_k = max(1, min(10, int(arguments.get("top_k", 4))))
        if not q:
            return "请提供有效的检索词 `query`。"
        return eng.answer_with_strict_citations(q, top_k=top_k)

    elif name == "honghuang_lore_lookup":
        kw = str(arguments.get("keyword", "")).strip()
        dims = eng.lore_corpus.get("dimensions", {})
        if kw in dims:
            items = dims[kw]
            lines = [f"### 📚 洪荒设定维度：`{kw}`（共 {len(items)} 项）"]
            for it in items:
                lines.append(
                    f"- **【{it['name']}】** (`{it['category']}` | 提及 {it['total_mentions']} 次 / {it['chapter_count']} 章 | 首登场：{it['first_appearance']})\n"
                    f"  - 设定：{it['lore_summary']}\n"
                    f"  - 代表章节：{', '.join(it['top_chapters'][:3])}"
                )
            return "\n".join(lines)
        if kw == "relations":
            rels = eng.lore_corpus.get("character_co_occurrence_network", [])
            return "### 🕸️ 洪荒人物共现关系网 Top 25\n" + "\n".join(
                f"- **{r['source']} ↔ {r['target']}**：共现 `{r['co_occurrence_chapters']}` 章" for r in rels
            )
        # 实体模糊匹配
        matched = []
        for d_name, d_list in dims.items():
            for it in d_list:
                if kw in it["name"] or any(kw in al for al in it.get("aliases", [])) or kw in it["lore_summary"]:
                    matched.append((d_name, it))
        if not matched:
            return eng.answer_with_strict_citations(kw, top_k=3)
        out = [f"### 🎴 洪荒设定实体卡检索：`{kw}`（命中 {len(matched)} 项）"]
        for d_name, it in matched[:6]:
            out.append(
                f"#### 【{it['name']}】（维度：`{d_name}` | 分类：`{it['category']}`）\n"
                f"- **原著统计**：全书提及 `{it['total_mentions']}` 次，横跨 `{it['chapter_count']}` 章，首次登场于 `{it['first_appearance']}`\n"
                f"- **核心设定**：{it['lore_summary']}\n"
                f"- **高频章节**：{', '.join(it['top_chapters'])}\n"
                f"- **原著证据引文**："
            )
            for q_obj in it.get("canonical_quotes", [])[:3]:
                out.append(f"  > [第{q_obj['chapter_seq']}章《{q_obj['chapter_title']}》] “{q_obj['quote']}”")
        return "\n".join(out)

    elif name == "honghuang_chapter_reader":
        seq = max(1, min(471, int(arguments.get("chapter_seq", 1))))
        max_c = max(300, min(8000, int(arguments.get("max_chars", 1800))))
        ch_chunks = [ck for ck in eng.chunks_cache if ck["chapter_seq"] == seq]
        if not ch_chunks:
            return f"未找到第 {seq} 章。"
        first_ck = ch_chunks[0]
        all_ents = sorted({e for ck in ch_chunks for e in ck["entities"]})
        full_txt = "\n\n".join(ck["text"] for ck in ch_chunks)
        if len(full_txt) > max_c:
            full_txt = full_txt[:max_c] + f"\n\n……（本章共 {len(ch_chunks)} 个语义块，已截取前 {max_c} 字）"
        return (
            f"### 📖 《佛本是道》第 {seq} 章：{first_ck['chapter_title']}\n"
            f"- **叙事阶段**：`{first_ck['narrative_stage']}`\n"
            f"- **本章语义块数**：`{len(ch_chunks)} Chunks`\n"
            f"- **本章登场洪荒实体**：`{', '.join(all_ents) or '无特定专名'}`\n\n"
            f"#### 原文内容：\n{full_txt}"
        )

    raise ValueError(f"Unknown tool: {name}")


def send_jsonrpc_response(msg_obj: dict) -> None:
    raw = json.dumps(msg_obj, ensure_ascii=False)
    _REAL_STDOUT.write(raw + "\n")
    _REAL_STDOUT.flush()


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line or line.lower().startswith("content-length:"):
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue

        method = req.get("method", "")
        req_id = req.get("id")

        if method == "initialize":
            client_proto = (req.get("params") or {}).get("protocolVersion", "2024-11-05")
            send_jsonrpc_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": client_proto,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "honghuang-rag",
                        "version": "1.0.0",
                    },
                },
            })
        elif method.startswith("notifications/"):
            continue
        elif method == "ping":
            send_jsonrpc_response({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send_jsonrpc_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": MCP_TOOLS},
            })
        elif method == "tools/call":
            params = req.get("params") or {}
            t_name = params.get("name", "")
            t_args = params.get("arguments") or {}
            try:
                text_out = handle_tool_call(t_name, t_args)
                send_jsonrpc_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": text_out}],
                        "isError": False,
                    },
                })
            except Exception as e:
                send_jsonrpc_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error executing {t_name}: {e}"}],
                        "isError": True,
                    },
                })
        elif req_id is not None:
            send_jsonrpc_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {},
            })


if __name__ == "__main__":
    main()
