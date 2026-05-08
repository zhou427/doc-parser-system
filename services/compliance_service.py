from __future__ import annotations

from typing import Any

from models.schemas import RiskItem


class ComplianceService:
    def review(self, analysis: dict[str, Any], visual_elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
        risks: list[RiskItem] = []
        key_information = analysis.get("key_information") or []
        field_text = " ".join(f"{item.get('label', '')}:{item.get('value', '')}" for item in key_information)

        for keyword, title, suggestion in self._expected_requirements(analysis.get("document_type", "")):
            if keyword not in field_text and keyword not in analysis.get("summary", ""):
                risks.append(
                    RiskItem(
                        id=f"missing_{keyword}",
                        level="medium",
                        title=f"{title}不足",
                        detail=f"动态关键信息中未明显覆盖“{keyword}”相关内容。",
                        suggestion=suggestion,
                        related_fields=[keyword],
                    )
                )

        if self._looks_like_contract(analysis) and not self._has_stamp(visual_elements):
            risks.append(
                RiskItem(
                    id="stamp_absent",
                    level="high",
                    title="未检测到明显公章",
                    detail="合同/协议类文件通常需要签章确认，视觉检测未发现明显红色公章区域。",
                    suggestion="请核对签署页是否完整，或重新上传包含签章页的扫描件。",
                    related_fields=["签章", "主体"],
                )
            )

        clauses = analysis.get("key_clauses") or []
        if self._looks_like_specification(analysis) and not any("必须" in item.get("text", "") or "应当" in item.get("text", "") for item in clauses):
            risks.append(
                RiskItem(
                    id="mandatory_clause_weak",
                    level="low",
                    title="强制性条款证据不足",
                    detail="工程管养规范类文件中未抽取到足够的强制性条款。",
                    suggestion="建议复核 OCR 质量，并检查版面分析是否覆盖参数表和条文页。",
                    related_fields=["key_clauses"],
                )
            )

        llm_risks = analysis.get("risks") or []
        for index, item in enumerate(llm_risks, start=1):
            if not item.get("title"):
                continue
            risks.append(
                RiskItem(
                    id=item.get("id") or f"llm_risk_{index}",
                    level=item.get("level") if item.get("level") in {"high", "medium", "low", "info"} else "info",
                    title=item.get("title", "模型审查提示"),
                    detail=item.get("detail", ""),
                    suggestion=item.get("suggestion", "请人工复核该提示。"),
                    related_fields=item.get("related_fields") or [],
                )
            )

        if not risks:
            risks.append(
                RiskItem(
                    id="no_obvious_risk",
                    level="info",
                    title="未发现明显规则风险",
                    detail="系统规则未发现核心要素缺失或明显签章异常。",
                    suggestion="仍建议在归档前完成一次人工抽检。",
                    related_fields=[],
                )
            )
        return [risk.model_dump() for risk in risks]

    @staticmethod
    def _expected_requirements(document_type: str) -> list[tuple[str, str, str]]:
        if "合同" in document_type or "协议" in document_type or "法律" in document_type:
            return [
                ("主体", "法律主体信息", "请核对当事人、签署方或责任主体是否已被抽取。"),
                ("日期", "关键日期信息", "请补充签署日期、生效日期或履行期限。"),
                ("义务", "权利义务信息", "请复核关键义务、违约责任或争议解决条款。"),
            ]
        if "金融" in document_type or "风控" in document_type or "报表" in document_type:
            return [
                ("金额", "金额/指标信息", "请核对授信额度、余额、比率或核心财务指标。"),
                ("风险", "风险等级信息", "请补充风险等级、预警级别或异常指标。"),
                ("期间", "报告期间信息", "请确认报表期间、交易日期或统计周期。"),
            ]
        if "规范" in document_type or "管养" in document_type or "工程" in document_type:
            return [
                ("指标", "技术指标信息", "请核对技术参数、检测频率或阈值要求。"),
                ("必须", "强制性条款信息", "请复核必须、应当、严禁等强制性要求。"),
                ("范围", "适用范围信息", "请补充规范适用对象、章节或场景。"),
            ]
        return [("关键信息", "核心信息", "请人工确认是否存在遗漏的重要字段。")]

    @staticmethod
    def _has_stamp(visual_elements: list[dict[str, Any]]) -> bool:
        return any("公章" in item.get("label", "") for item in visual_elements)

    @staticmethod
    def _looks_like_contract(analysis: dict[str, Any]) -> bool:
        return "合同" in analysis.get("document_type", "") or "协议" in analysis.get("document_type", "")

    @staticmethod
    def _looks_like_specification(analysis: dict[str, Any]) -> bool:
        return "规范" in analysis.get("document_type", "") or "管养" in analysis.get("document_type", "")


compliance_service = ComplianceService()
