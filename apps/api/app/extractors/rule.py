import re
from collections import OrderedDict

from app.extractors.base import BaseExtractor


class RuleExtractor(BaseExtractor):
    provider_name = "rule"

    def extract(self, *, scenario_type: str, documents: list[dict]) -> dict:
        text = "\n".join(doc.get("content_text") or "" for doc in documents).strip()
        if not text:
            return {
                "entities": [],
                "relationships": [],
                "timeline_events": [],
                "meta": {"provider": self.provider_name, "document_count": len(documents)},
            }

        if scenario_type == "social_opinion":
            entities = self._extract_social_entities(text)
            relationships = self._extract_social_relationships(entities, text)
            timeline_events = self._extract_social_timeline_events(entities, text)
        else:
            entities = self._extract_case_entities(text)
            relationships = self._extract_case_relationships(entities, text)
            timeline_events = self._extract_case_timeline_events(entities, text)

        return {
            "entities": entities,
            "relationships": relationships,
            "timeline_events": timeline_events,
            "meta": {"provider": self.provider_name, "document_count": len(documents)},
        }

    def _extract_case_entities(self, text: str) -> list[dict]:
        entities: list[dict] = []
        seen: OrderedDict[str, dict] = OrderedDict()

        # 第一步：提取带角色前缀的人名（如 "证人王某"、"保安刘某"）
        role_person_map: dict[str, str] = {}  # name -> role
        role_prefixes = r"证人|学生|保安|室友|同学|实验员|秘书|经理|老师|教授"
        role_person_matches = re.findall(rf"({role_prefixes})([一-龥]{{1,2}}某)", text)
        for role, name in role_person_matches:
            if name not in role_person_map:
                role_person_map[name] = role

        # 第二步：匹配独立人名（姓氏1-2字 + 某），排除前面紧跟汉字的情况
        person_matches = re.findall(r"(?<![一-龥])([一-龥]{1,2}某)", text)
        # 合并：独立人名 + 角色前缀人名（确保 "保安刘某" 中的 "刘某" 也被收录）
        all_person_names = list(dict.fromkeys(list(person_matches) + list(role_person_map.keys())))
        for name in all_person_names:
            if len(name) < 2:
                continue
            # 跳过角色类通用词（由 case_terms 处理）
            if name in ("调查者", "证人"):
                continue
            role_hint = role_person_map.get(name)
            seen[f"person:{name}"] = {
                "entity_type": "person",
                "name": name,
                "summary": f"案件人物（{role_hint}）" if role_hint else "案件人物",
                "attrs_json": {"source_method": "rule", **({"role_hint": role_hint} if role_hint else {})},
                "confidence_score": 0.82,
            }

        case_terms = {
            "调查者": ("person", "调查角色"),
            "证人": ("person", "目击或证言提供者"),
            "监控": ("evidence", "监控相关证据"),
            "监控录像": ("evidence", "监控相关证据"),
            "可疑车辆": ("resource", "案件关键物证线索"),
            "教学楼": ("place", "关键地点"),
            "失踪": ("event", "核心案件事件"),
            "争吵": ("event", "冲突事件"),
        }
        for term, (entity_type, summary) in case_terms.items():
            if term in text:
                seen[f"{entity_type}:{term}"] = {
                    "entity_type": entity_type,
                    "name": term,
                    "summary": summary,
                    "attrs_json": {"source_method": "rule"},
                    "confidence_score": 0.75,
                }

        entities.extend(seen.values())
        return entities

    def _extract_case_relationships(self, entities: list[dict], text: str) -> list[dict]:
        by_name = {item["name"]: item for item in entities}
        relationships: list[dict] = []

        if "调查者" in by_name and "监控" in by_name:
            relationships.append(
                {"from_name": "调查者", "to_name": "监控", "relation_type": "suggests", "weight": 0.8}
            )
        if "证人" in by_name and "争吵" in by_name:
            relationships.append(
                {"from_name": "证人", "to_name": "争吵", "relation_type": "suggests", "weight": 0.72}
            )
        if "失踪" in by_name and "教学楼" in by_name:
            relationships.append(
                {"from_name": "失踪", "to_name": "教学楼", "relation_type": "located_at", "weight": 0.91}
            )
        if "监控" in by_name and "可疑车辆" in by_name:
            relationships.append(
                {"from_name": "监控", "to_name": "可疑车辆", "relation_type": "suggests", "weight": 0.86}
            )

        person_names = [item["name"] for item in entities if item["entity_type"] == "person" and item["name"].endswith("某")]
        if len(person_names) >= 2:
            relationships.append(
                {"from_name": person_names[0], "to_name": person_names[1], "relation_type": "knows", "weight": 0.58}
            )
        return relationships

    def _extract_case_timeline_events(self, entities: list[dict], text: str) -> list[dict]:
        entity_names = {item["name"] for item in entities}
        events: list[dict] = []
        if "失踪" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "林某失踪",
                    "description": "文本提到学生林某在教学楼附近失去联系。",
                    "happened_at_label": "案发当晚",
                    "importance_score": 0.95,
                    "related_entity_names": [name for name in ["学生林某", "失踪", "教学楼"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        if "监控" in entity_names and "可疑车辆" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "监控发现可疑车辆",
                    "description": "调查者在监控线索中发现可疑车辆经过。",
                    "happened_at_label": "案发后调查阶段",
                    "importance_score": 0.88,
                    "related_entity_names": [name for name in ["调查者", "监控", "可疑车辆"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        if "证人" in entity_names and "争吵" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "证人听到争吵",
                    "description": "证人称在案发当晚曾听到激烈争吵。",
                    "happened_at_label": "案发当晚",
                    "importance_score": 0.79,
                    "related_entity_names": [name for name in ["证人", "证人王某", "争吵"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        return events

    def _extract_social_entities(self, text: str) -> list[dict]:
        seen: OrderedDict[str, dict] = OrderedDict()
        social_terms = {
            "新政策": ("event", "政策发布事件"),
            "媒体": ("org", "传播主体"),
            "自媒体": ("org", "传播主体"),
            "公众账号": ("org", "传播主体"),
            "官方账号": ("org", "官方发声主体"),
            "核心意见领袖": ("person", "高影响力传播者"),
            "政策公平性": ("resource", "争议焦点"),
            "解释声明": ("evidence", "官方回应内容"),
        }
        for term, (entity_type, summary) in social_terms.items():
            if term in text:
                seen[f"{entity_type}:{term}"] = {
                    "entity_type": entity_type,
                    "name": term,
                    "summary": summary,
                    "attrs_json": {"source_method": "rule"},
                    "confidence_score": 0.76,
                }
        return list(seen.values())

    def _extract_social_relationships(self, entities: list[dict], text: str) -> list[dict]:
        by_name = {item["name"]: item for item in entities}
        relationships: list[dict] = []
        pairs = [
            ("媒体", "新政策", "participates_in", 0.74),
            ("自媒体", "新政策", "participates_in", 0.74),
            ("公众账号", "新政策", "participates_in", 0.74),
            ("核心意见领袖", "政策公平性", "suggests", 0.82),
            ("官方账号", "解释声明", "owns", 0.80),
            ("解释声明", "新政策", "supports", 0.66),
        ]
        for from_name, to_name, relation_type, weight in pairs:
            if from_name in by_name and to_name in by_name:
                relationships.append(
                    {"from_name": from_name, "to_name": to_name, "relation_type": relation_type, "weight": weight}
                )
        return relationships

    def _extract_social_timeline_events(self, entities: list[dict], text: str) -> list[dict]:
        entity_names = {item["name"] for item in entities}
        events: list[dict] = []
        if "新政策" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "新政策发布",
                    "description": "文本提到某地新政策发布后引发传播。",
                    "happened_at_label": "政策发布后",
                    "importance_score": 0.92,
                    "related_entity_names": [name for name in ["新政策"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        if "核心意见领袖" in entity_names and "政策公平性" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "意见领袖提出质疑",
                    "description": "核心意见领袖对政策公平性提出质疑。",
                    "happened_at_label": "舆情发酵阶段",
                    "importance_score": 0.84,
                    "related_entity_names": [name for name in ["核心意见领袖", "政策公平性"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        if "官方账号" in entity_names and "解释声明" in entity_names:
            events.append(
                {
                    "event_type": "extracted",
                    "title": "官方发布解释声明",
                    "description": "官方账号发布了解释声明作为回应。",
                    "happened_at_label": "官方回应阶段",
                    "importance_score": 0.81,
                    "related_entity_names": [name for name in ["官方账号", "解释声明"] if name in entity_names],
                    "payload_json": {"source_method": "rule"},
                }
            )
        return events
