from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from core.config import settings


class LLMService:
    def analyze_document(
        self,
        text: str,
        visual_elements: list[dict[str, Any]],
        model_config: dict[str, Any] | None = None,
        blocks: list[Any] | None = None,
    ) -> dict[str, Any]:
        fallback = self._rule_based_extract(text, blocks or [])
        client, model = self._client_for(model_config or {})
        if not client or not text.strip():
            return fallback

        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是复杂版式文档解析与合规审查专家。只输出合法 JSON，不输出 Markdown。",
                    },
                    {"role": "user", "content": self._build_prompt(text, visual_elements)},
                ],
                temperature=0.1,
            )
            parsed = json.loads(self._strip_json(response.choices[0].message.content or "{}"))
            return self._normalize_llm_result(parsed, fallback)
        except Exception as exc:
            fallback["llm_error"] = str(exc)
            return fallback

    def _client_for(self, model_config: dict[str, Any]) -> tuple[OpenAI | None, str]:
        mode = model_config.get("mode", "none")
        model = model_config.get("model", "")
        api_key = model_config.get("api_key", "")
        if not settings.ENABLE_LLM or mode in {"none", "rule", ""}:
            return None, ""
        if mode == "deepseek":
            key = api_key or settings.DEEPSEEK_API_KEY
            if key:
                return OpenAI(api_key=key, base_url=settings.DEEPSEEK_BASE_URL), model or "deepseek-v4-flash"
        if mode == "qwen":
            key = api_key or settings.QWEN_API_KEY
            if key:
                return OpenAI(api_key=key, base_url=settings.QWEN_BASE_URL), model or "qwen3.6-plus"
        if mode == "compatible":
            key = api_key or settings.OPENAI_COMPATIBLE_API_KEY
            if key and settings.OPENAI_COMPATIBLE_BASE_URL:
                return OpenAI(api_key=key, base_url=settings.OPENAI_COMPATIBLE_BASE_URL), model or "custom"
        return None, ""

    def _build_prompt(self, text: str, visual_elements: list[dict[str, Any]]) -> str:
        return f"""
请对 OCR 文本和视觉要素进行结构化解析，输出严格 JSON：
{{
  "document_type": "法律合同/金融风控材料/工程管养规范/政务文件/其他",
  "summary": "150字以内摘要",
  "key_information": [
    {{
      "id": "field_1",
      "label": "动态字段名",
      "value": "字段值",
      "type": "general|amount|date|identifier|clause|risk|technical|organization|person|location",
      "confidence": 0.0,
      "evidence": "支撑该字段的原文片段",
      "block_id": ""
    }}
  ],
  "entities": {{}},
  "key_clauses": [{{"id": "clause_1", "text": "条款原文", "reason": "为什么重要"}}],
  "tables": [{{"name": "表格或参数区名称", "raw": "原始内容"}}],
  "risks": [{{"id": "risk_1", "level": "high|medium|low|info", "title": "风险标题", "detail": "风险说明", "suggestion": "处理建议", "related_fields": ["field_1"]}}]
}}

要求：
1. 不要固定抽取“甲方、乙方、金额”，必须根据文档类型动态选择重要字段。
2. 法律文档关注主体、义务、期限、金额、违约责任、争议解决、签章。
3. 金融文档关注机构、期间、金额、财务指标、风险等级、预警指标、整改要求。
4. 管养规范关注章节层级、适用范围、强制性条款、技术参数、频率阈值、检测对象。
5. 不确定信息不要编造，降低 confidence，并在 evidence 中说明依据。
6. 只输出 JSON。

OCR 文本：
{text[:14000]}

视觉要素：
{json.dumps(visual_elements[:30], ensure_ascii=False)}
"""

    def _rule_based_extract(self, text: str, blocks: list[Any]) -> dict[str, Any]:
        key_information = self._extract_key_information(text, blocks)
        clauses = self._extract_clauses(text)
        tables = self._extract_table_lines(text)
        document_type = self._guess_document_type(text)
        return {
            "document_type": document_type,
            "summary": self._make_summary(document_type, key_information, clauses),
            "key_information": key_information,
            "entities": {item["label"]: item["value"] for item in key_information if item.get("value")},
            "key_clauses": clauses,
            "tables": tables,
            "risks": [],
        }

    def _extract_key_information(self, text: str, blocks: list[Any]) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()

        def add(label: str, value: str, field_type: str, evidence: str, confidence: float = 0.72, block_id: str = "") -> None:
            clean_label = label.strip(" ：:，,。;；")
            clean_value = value.strip(" ：:，,。;；")
            if not clean_label or not clean_value or len(clean_label) > 24 or len(clean_value) > 160:
                return
            key = (clean_label, clean_value)
            if key in seen:
                return
            seen.add(key)
            items.append(
                {
                    "id": f"field_{len(items) + 1}",
                    "label": clean_label,
                    "value": clean_value,
                    "type": field_type,
                    "confidence": confidence,
                    "evidence": evidence[:220],
                    "block_id": block_id,
                }
            )

        for block in blocks:
            line = getattr(block, "text", "").strip().lstrip("\ufeff")
            if not line:
                continue
            match = re.match(r"^([\u4e00-\u9fa5A-Za-z0-9（）()《》/\-]{2,24})\s*[:：]\s*(.{1,160})$", line)
            if match:
                add(match.group(1), match.group(2), self._guess_field_type(match.group(1), match.group(2)), line, 0.86, getattr(block, "id", ""))

        patterns = [
            ("金额/数值", r"((?:(?:人民币|¥|￥)\s*)?[0-9,.]+\s*(?:万元|亿元|元|%|km|m|mm|MPa|吨|项|次|日))", "amount"),
            ("日期/期间", r"(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{4}年(?:第[一二三四1-4]季度|上半年|下半年))", "date"),
            ("编号/文号", r"((?:合同编号|编号|文号|标准号)[:：\s]*[A-Za-z0-9\-〔〕\[\]号第]+)", "identifier"),
            ("风险/等级", r"((?:风险等级|信用等级|预警级别)[:：\s]*[\u4e00-\u9fa5A-Za-z0-9]+)", "risk"),
        ]
        for label, pattern, field_type in patterns:
            for match in re.finditer(pattern, text):
                add(label, match.group(1), field_type, match.group(1), 0.68)
                if len(items) >= 18:
                    break

        for line in text.splitlines():
            clean = line.strip().lstrip("\ufeff")
            if len(items) >= 22:
                break
            if any(keyword in clean for keyword in ("必须", "应当", "不得", "严禁", "技术指标", "违约", "期限", "整改要求")):
                add("关键条款/指标", clean, "clause", clean, 0.74)

        return items[:22]

    def _extract_clauses(self, text: str) -> list[dict[str, Any]]:
        keywords = ("必须", "应当", "不得", "严禁", "违约", "付款", "验收", "保密", "强制", "整改")
        clauses: list[dict[str, Any]] = []
        for index, line in enumerate(text.splitlines(), start=1):
            clean = line.strip()
            if clean and any(keyword in clean for keyword in keywords):
                clauses.append({"id": f"clause_{len(clauses) + 1}", "line": index, "text": clean[:260], "reason": "包含强制、风险或履约约束"})
            if len(clauses) >= 12:
                break
        return clauses

    def _extract_table_lines(self, text: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for line in text.splitlines():
            clean = line.strip()
            hits = sum(keyword in clean for keyword in ("序号", "项目", "金额", "指标", "参数", "单位", "数量", "合计", "频率", "阈值"))
            if hits >= 2 or "\t" in clean or "|" in clean:
                rows.append({"name": "候选表格行/参数区", "raw": clean[:220]})
            if len(rows) >= 10:
                break
        return rows

    def _guess_document_type(self, text: str) -> str:
        if any(keyword in text for keyword in ("甲方", "乙方", "合同", "协议", "违约", "争议解决")):
            return "合同/法律文档"
        if any(keyword in text for keyword in ("财务报表", "资产负债", "利润表", "风控", "授信", "风险等级", "预警指标")):
            return "金融风控类文档"
        if any(keyword in text for keyword in ("公路", "桥梁", "养护", "规范", "技术指标", "检测频率", "裂缝宽度")):
            return "工程管养规范类文档"
        return "通用复杂版式文档"

    @staticmethod
    def _make_summary(document_type: str, key_information: list[dict[str, Any]], clauses: list[dict[str, Any]]) -> str:
        return f"系统识别该文件为{document_type}，抽取到 {len(key_information)} 个动态关键信息、{len(clauses)} 条关键条款，可进入人工校验与合规复核。"

    def _normalize_llm_result(self, parsed: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
        merged = fallback | parsed
        key_info = parsed.get("key_information") or fallback.get("key_information", [])
        normalized = []
        for index, item in enumerate(key_info, start=1):
            if not isinstance(item, dict) or not item.get("label") or item.get("value") in {None, ""}:
                continue
            normalized.append(
                {
                    "id": item.get("id") or f"field_{index}",
                    "label": str(item.get("label", "")),
                    "value": str(item.get("value", "")),
                    "type": item.get("type") or "general",
                    "confidence": float(item.get("confidence") or 0.78),
                    "evidence": str(item.get("evidence") or item.get("value") or "")[:220],
                    "block_id": item.get("block_id") or "",
                }
            )
        merged["key_information"] = normalized[:28]
        merged["entities"] = parsed.get("entities") or {item["label"]: item["value"] for item in merged["key_information"]}
        merged.pop("knowledge_graph", None)
        return merged

    @staticmethod
    def _guess_field_type(label: str, value: str) -> str:
        text = f"{label}{value}"
        if any(keyword in text for keyword in ("金额", "价款", "费用", "总价", "授信", "余额", "额度")):
            return "amount"
        if any(keyword in text for keyword in ("日期", "期限", "期间", "时间")):
            return "date"
        if any(keyword in text for keyword in ("编号", "文号", "标准号")):
            return "identifier"
        if any(keyword in text for keyword in ("风险", "等级", "预警")):
            return "risk"
        if any(keyword in text for keyword in ("指标", "参数", "单位", "标准", "频率", "阈值", "裂缝")):
            return "technical"
        if any(keyword in text for keyword in ("机构", "单位", "公司", "银行")):
            return "organization"
        if any(keyword in text for keyword in ("条款", "义务", "要求", "整改")):
            return "clause"
        return "general"

    @staticmethod
    def _strip_json(content: str) -> str:
        content = content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?", "", content).strip()
            content = re.sub(r"```$", "", content).strip()
        start = content.find("{")
        end = content.rfind("}")
        return content[start : end + 1] if start >= 0 and end >= 0 else content


llm_service = LLMService()
