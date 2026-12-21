from __future__ import annotations

from collections import Counter

from app.simulation.scenario_runtime_registry import get_runtime_scenario_config


class BaseScenarioAdapter:
    scenario_type = "default"
    code = "default_core_v1"
    name = "默认场景模板"
    description = "默认场景模板。"
    initial_metrics: dict[str, float | int] = {"tension_level": 0.1}
    role_round_quota: dict[str, int] = {}
    rule_flags: dict[str, float | int | bool] = {}
    termination_rules: dict[str, float | int | str] = {
        "min_information_gain": 0,
        "low_gain_threshold": 2,
        "low_gain_rounds_to_stop": 3,
        "exploration_trigger_rounds": 2,
        "goal_threshold": 0,
    }

    def to_template(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "initial_metrics": dict(self.initial_metrics),
            "role_round_quota": dict(self.role_round_quota),
            "rule_flags": dict(self.rule_flags),
            "termination_rules": dict(self.termination_rules),
        }

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        return None

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        for entity in entities:
            role_type = self.infer_role(entity.name, entity.entity_type, entity.summary or "")
            if role_type:
                assignments[str(entity.id)] = role_type
        return assignments

    def goals_for_role(self, role_type: str) -> list[str]:
        return []

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        return []

    def traits_for_role(self, role_type: str) -> list[str]:
        return []

    def actions_for_role(self, role_type: str) -> list[str]:
        return []

    def role_directive(self, role_type: str) -> str:
        return "根据角色目标推进情节。"

    def scenario_objective(self, role_type: str) -> dict:
        return {"primary": "advance_role_goal", "secondary": []}

    def hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        return []

    def targeted_session_type(self, participant_count: int) -> str:
        return "targeted_exchange" if participant_count <= 2 else "group_discussion"

    def targeted_session_topic(self) -> str:
        return "围绕关键对象的交互与试探"

    def targeted_session_visibility(self, participant_count: int) -> str:
        return "private" if participant_count <= 2 else "group"

    def public_session_type(self, participant_count: int) -> str:
        return "public_discussion" if participant_count > 2 else "public_statement"

    def public_session_topic(self) -> str:
        return "围绕当前局势的公开讨论"

    def fallback_line(self, role_type: str, action_type: str, info_bits: list[str]) -> str:
        if info_bits:
            return f"{role_type} 透露：{'；'.join(info_bits[:2])}"
        return f"{role_type} 面对当前局势，选择采取「{action_type}」来推进自己的立场。"

    def response_line(self, role_type: str, action_type: str) -> str:
        return f"{role_type} 听完后略微沉吟，给出了自己的回应。"

    def intent_for_action(self, action_type: str) -> str:
        return "inform"

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        return None

    def report_title(self, project_name: str, run_name: str) -> str:
        return f"{project_name} - {run_name} 报告"

    def report_headline(self, *, run_name: str, current_round: int, event_count: int) -> str:
        return f"{run_name} 共推进 {current_round} 轮，产生 {event_count} 个事件。"

    def report_markdown_heading(self, project_name: str) -> str:
        return f"# {project_name} 报告"

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        _ = round_no
        return f"{role_type}：采取「{action_type}」"

    def event_description(
        self,
        *,
        role_type: str,
        action_type: str,
        reason: str,
        decision_summary: str | None,
        decision_rationale: str | None,
        priority_score: float | None,
        risk_score: float | None,
        transcript: list[dict],
    ) -> str:
        parts = [f"{role_type} 采取 `{action_type}` 动作。"]
        if decision_summary:
            parts.append(f"决策总结：{decision_summary}。")
        if decision_rationale:
            parts.append(f"决策理由：{decision_rationale}。")
        else:
            parts.append(f"原因：{reason}")
        if priority_score is not None:
            parts.append(f"优先级评分：{priority_score:.2f}。")
        if risk_score is not None:
            parts.append(f"风险评分：{risk_score:.2f}。")
        if transcript:
            dialogue_excerpt = " ".join(item.get("text", "") for item in transcript[:2] if item.get("text"))
            if dialogue_excerpt:
                parts.append(f"本轮对话：{dialogue_excerpt}")
        return " ".join(parts)

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        return None

    def graph_weight_delta(self, action_type: str) -> float:
        return 0.12

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        return None

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        leading_agents = [
            item for item in agent_summaries[:3]
            if item.get("summary") or item.get("selected_action_type")
        ]
        actor_text = "；".join(
            f"{item.get('display_name') or item.get('agent_label') or item.get('agent_id')} 选择 {item.get('selected_action_type') or 'unknown'}，{item.get('summary') or '暂无总结'}"
            for item in leading_agents
        )
        graph_text = graph_change_explanation.get("summary") or "本轮图谱无明显变化。"
        info_text = (
            f"新增信息点 {information_gain.get('new_information_count', 0)} 个，"
            f"其中节点 {information_gain.get('new_entities_detected', 0)} 个、"
            f"关系 {information_gain.get('new_relations_detected', 0)} 条。"
        )
        return (
            f"第{round_no}轮共执行{accepted_action_count}个动作，生成{event_count}个事件。"
            f"{actor_text if actor_text else '本轮角色行动较为有限。'} "
            f"{graph_text} {info_text}"
        )

    def should_reject_action(
        self,
        *,
        action,
        agent,
        world_state,
        rule_flags: dict,
    ) -> str | None:
        return None

    def should_stop(
        self,
        *,
        current_round: int,
        max_rounds: int,
        accepted_action_count: int,
        information_gain: dict,
    ) -> tuple[bool, str] | None:
        return None

    def select_primary_perpetrator(
        self,
        *,
        entities: list,
        role_assignments: dict[str, str],
        relation_degree: Counter[str],
        timeline_mentions: Counter[str],
    ) -> str | None:
        return None


class CaseReasoningAdapter(BaseScenarioAdapter):
    scenario_type = "case_reasoning"
    code = "case_reasoning_core_v1"
    name = "案件推理基础模板"
    description = "强调调查推进、证词可信度和嫌疑暴露度的基础规则模板。"
    initial_metrics = {
        "tension_level": 0.1,
        "suspicion_score": 0.0,
        "investigation_progress": 0,
        "witness_cooperation": 0.15,
    }
    role_round_quota = {
        "investigator": 3,
        "witness": 2,
        "suspect": 2,
    }
    rule_flags = {
        "witness_requires_progress_to_speak": True,
        "suspect_hide_window_closes_at_progress": 4,
    }
    termination_rules = {
        "min_information_gain": 0,
        "low_gain_threshold": 1,
        "low_gain_rounds_to_stop": 2,
        "exploration_trigger_rounds": 1,
        "goal_metric": "investigation_progress",
        "goal_threshold": 8,
    }

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        people = [entity for entity in entities if entity.entity_type == "person"]
        investigator_candidates = [
            entity
            for entity in people
            if self._has_keyword(entity.name, entity.summary, ["调查者", "调查员", "警官", "侦探", "民警", "办案"])
        ]
        witness_candidates = [
            entity
            for entity in people
            if self._has_keyword(entity.name, entity.summary, ["证人", "目击", "旁观", "同事", "邻居", "朋友"])
        ]
        if investigator_candidates:
            assignments[str(investigator_candidates[0].id)] = "investigator"
        elif people:
            assignments[str(people[0].id)] = "investigator"

        for entity in witness_candidates:
            assignments.setdefault(str(entity.id), "witness")

        for entity in people:
            assignments.setdefault(str(entity.id), "suspect")
        return assignments

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        if self._has_keyword(name, summary, ["调查者", "调查员", "警官", "侦探", "民警", "办案"]):
            return "investigator"
        if self._has_keyword(name, summary, ["证人", "目击", "旁观"]):
            return "witness"
        if entity_type == "person":
            return "suspect"
        return None

    def goals_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["collect_evidence", "cross_check_timeline", "narrow_suspects", "identify_perpetrator"],
            "witness": ["provide_partial_testimony", "protect_self", "decide_whom_to_trust"],
            "suspect": ["avoid_detection", "protect_secret", "shape_narrative", "reduce_exposure"],
        }
        return mapping.get(role_type, [])

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        mapping = {
            "investigator": ["current_clues_are_incomplete", "timeline_conflicts_hide_truth", "suspect_ranking_is_unstable"],
            "witness": ["revealing_all_information_has_risk", "some_people_cannot_be_fully_trusted"],
            "suspect": ["investigation_is_progressing", "small_contradictions_can_trigger_exposure"],
        }
        beliefs = list(mapping.get(role_type, []))
        if role_type == "suspect" and is_perpetrator:
            beliefs.extend(["i_know_the_core_truth", "revealing_real_timeline_will_expose_me"])
        return beliefs

    def traits_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["methodical", "persistent", "skeptical"],
            "witness": ["cautious", "impressionistic"],
            "suspect": ["defensive", "self_protective"],
        }
        return mapping.get(role_type, [])

    def actions_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["collect", "verify", "question", "cross_examine", "surveil"],
            "witness": ["speak", "withhold", "clarify", "corroborate", "deflect"],
            "suspect": ["hide", "deny", "contact", "counter_claim", "mislead"],
        }
        return mapping.get(role_type, [])

    def role_directive(self, role_type: str) -> str:
        mapping = {
            "investigator": "持续缩小嫌疑范围，优先寻找可验证的新证据和时间线冲突。",
            "witness": "基于风险判断决定透露多少信息，必要时补充澄清但不应轻易全盘托出。",
            "suspect": "优先保护自身不被锁定，谨慎管理暴露风险并影响他人判断。",
        }
        return mapping.get(role_type, "根据角色目标推进情节。")

    def scenario_objective(self, role_type: str) -> dict:
        mapping = {
            "investigator": {"primary": "identify_perpetrator", "secondary": ["validate_evidence", "resolve_timeline"]},
            "witness": {"primary": "survive_interrogation", "secondary": ["share_partial_truth"]},
            "suspect": {"primary": "avoid_detection", "secondary": ["distort_timeline", "protect_secret"]},
        }
        return mapping.get(role_type, {"primary": "advance_role_goal", "secondary": []})

    def hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        if role_type == "suspect" and is_perpetrator:
            return [
                f"{entity_name}掌握案件核心真相，并知道自己与关键事件存在直接关联。",
                "如果时间线被完整核对，隐藏事实会提高被锁定的概率。",
            ]
        if role_type == "witness":
            return ["部分记忆并不完整，且对公开全部信息保持顾虑。"]
        return []

    def fallback_line(self, role_type: str, action_type: str, info_bits: list[str]) -> str:
        if info_bits:
            return f"{role_type} 表示：{'；'.join(info_bits[:2])}"
        mapping = {
            "collect": "我需要继续收集线索，暂时不下结论。",
            "verify": "这些细节还需要进一步核验。",
            "question": "你的说法里还有关键点没有解释清楚。",
            "cross_examine": "等一下，你刚才说的和之前对不上——你能再解释一遍吗？",
            "surveil": "让我先观察一下情况，不急于表态。",
            "speak": "我可以补充一些目前看到的信息。",
            "clarify": "我需要澄清刚才那段信息的上下文。",
            "corroborate": "我这边也有类似的信息可以佐证这个说法。",
            "respond": "我会对当前问题做出回应，但有所保留。",
            "hide": "这件事我现在不方便展开。",
            "deny": "我不认可这个指向和判断。",
            "withhold": "我暂时只说到这里。",
            "deflect": "你提到的这些和当前讨论似乎关系不大吧？",
            "mislead": "这件事其实没那么简单——我看到的版本不太一样。",
            "counter_claim": "你的判断我不同意，我有相反的证据链可以说明问题。",
            "contact": "我需要先与相关人沟通后再回应。",
            "coordinate": "我们需要统一一下当前的应对方式。",
        }
        return mapping.get(action_type, super().fallback_line(role_type, action_type, info_bits))

    def response_line(self, role_type: str, action_type: str) -> str:
        mapping = {
            "question": f"{role_type} 回应得很谨慎，只透露了部分细节。",
            "cross_examine": f"{role_type} 被追问后面露难色，停顿了一会儿才开口。",
            "surveil": f"{role_type} 没有直接回应，而是先观察四周。",
            "collect": f"{role_type} 对被持续关注表现出明显戒备。",
            "verify": f"{role_type} 试图重述先前的事实链。",
            "hide": f"{role_type} 的态度变得更封闭。",
            "deny": f"{role_type} 继续否认相关指控。",
            "deflect": f"{role_type} 试图把话题引向别的方向。",
            "mislead": f"{role_type} 的回应听起来有些矛盾，似乎有所保留。",
            "counter_claim": f"{role_type} 提出了一个完全不同的解释。",
            "corroborate": f"{role_type} 点头表示认同，并补充了一些细节。",
        }
        return mapping.get(action_type, super().response_line(role_type, action_type))

    def intent_for_action(self, action_type: str) -> str:
        mapping = {
            "collect": "probe",
            "verify": "probe",
            "question": "probe",
            "cross_examine": "probe",
            "surveil": "probe",
            "speak": "inform",
            "clarify": "clarify",
            "corroborate": "inform",
            "respond": "respond",
            "hide": "conceal",
            "deny": "defend",
            "withhold": "conceal",
            "deflect": "conceal",
            "mislead": "deceive",
            "counter_claim": "defend",
            "contact": "coordinate",
            "coordinate": "coordinate",
        }
        return mapping.get(action_type, "inform")

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "suspect":
            hidden_actions = {"hide", "deny", "withhold", "deflect", "mislead", "counter_claim"}
            return "protect_self" if action_type in hidden_actions else "shape_narrative"
        if role_type == "investigator":
            return "surface_inconsistency"
        if role_type == "witness":
            return "control_exposure"
        return None

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        if action_type in {"speak", "clarify", "respond", "corroborate"}:
            return "informs"
        if action_type in {"collect", "verify", "question", "cross_examine", "surveil"}:
            return "investigates"
        if action_type in {"hide", "deny", "withhold", "deflect", "mislead", "counter_claim"}:
            return "withholds_from" if role_type in {"suspect", "witness"} else "pressure_up"
        if action_type in {"contact", "coordinate"}:
            return "contacts"
        return None

    def graph_weight_delta(self, action_type: str) -> float:
        if action_type in {"collect", "verify", "question", "cross_examine", "surveil"}:
            return 0.2
        if action_type in {"speak", "clarify", "respond", "corroborate"}:
            return 0.18
        if action_type in {"hide", "deny", "withhold", "deflect", "mislead", "counter_claim"}:
            return 0.14
        return 0.12

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        if action.action_type not in {"collect", "verify"}:
            return None
        node_type = "clue" if action.action_type == "collect" else "inference"
        reason = str(getattr(action, "reason", "") or "").strip()
        if reason:
            # 避免在节点标签里出现“round_xxx / actor_id”等机械信息
            label = f"线索：{reason[:60]}".strip()
        else:
            label = "线索"
        return (
            label,
            node_type,
            {
                "source_type": "graph_judge_rule",
                "created_from_action": action.action_type,
                "reason": action.reason,
            },
        )

    def should_reject_action(
        self,
        *,
        action,
        agent,
        world_state,
        rule_flags: dict,
    ) -> str | None:
        investigation_progress = float(world_state.metrics.get("investigation_progress", 0))
        if (
            rule_flags.get("witness_requires_progress_to_speak")
            and agent.role_type == "witness"
            and action.action_type == "speak"
            and investigation_progress < 1
        ):
            return "witness_not_ready_to_speak"
        if (
            agent.role_type == "suspect"
            and action.action_type == "hide"
            and investigation_progress >= float(rule_flags.get("suspect_hide_window_closes_at_progress", 4))
        ):
            return "suspect_hide_window_closed"
        return None

    def select_primary_perpetrator(
        self,
        *,
        entities: list,
        role_assignments: dict[str, str],
        relation_degree: Counter[str],
        timeline_mentions: Counter[str],
    ) -> str | None:
        suspect_entities = [entity for entity in entities if role_assignments.get(str(entity.id)) == "suspect"]
        if not suspect_entities:
            return None
        ranked = sorted(
            suspect_entities,
            key=lambda entity: (
                self._suspicion_score(entity, relation_degree.get(str(entity.id), 0), timeline_mentions.get(str(entity.id), 0)),
                str(entity.id),
            ),
            reverse=True,
        )
        return str(ranked[0].id)

    def _suspicion_score(self, entity, relation_degree: int, timeline_mentions: int) -> float:
        score = 1.0 + relation_degree * 0.3 + timeline_mentions * 0.2
        summary = (entity.summary or "").lower()
        name = (entity.name or "").lower()
        suspicious_keywords = ["嫌疑", "争执", "冲突", "隐瞒", "威胁", "欠债", "可疑", "异常", "逃离", "动机"]
        for keyword in suspicious_keywords:
            if keyword in summary or keyword in name:
                score += 1.0
        if self._has_keyword(entity.name, entity.summary, ["调查者", "警官", "侦探", "证人", "目击"]):
            score -= 1.5
        return score

    def _has_keyword(self, name: str, summary: str | None, keywords: list[str]) -> bool:
        haystack = f"{name} {summary or ''}"
        return any(keyword in haystack for keyword in keywords)


class SocialOpinionAdapter(BaseScenarioAdapter):
    scenario_type = "social_opinion"
    code = "social_opinion_core_v1"
    name = "社会舆情基础模板"
    description = "强调舆情关注度、官方响应时机和传播链路的基础规则模板。"
    initial_metrics = {
        "tension_level": 0.1,
        "public_sentiment": 0.0,
        "attention_level": 0,
    }
    role_round_quota = {
        "official": 2,
        "opinion_leader": 2,
        "spreader": 3,
    }
    rule_flags = {
        "official_response_min_sentiment": 0.15,
    }
    termination_rules = {
        "min_information_gain": 0,
        "low_gain_threshold": 1,
        "low_gain_rounds_to_stop": 3,
        "exploration_trigger_rounds": 2,
        "goal_metric": "attention_level",
        "goal_threshold": 12,
    }

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        if "官方" in name:
            return "official"
        if "意见领袖" in name:
            return "opinion_leader"
        if entity_type in {"person", "org"}:
            return "spreader"
        return None

    def goals_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "official": ["stabilize_public_opinion", "issue_response"],
            "opinion_leader": ["shape_narrative", "challenge_policy"],
            "spreader": ["amplify_information", "increase_attention"],
        }
        return mapping.get(role_type, [])

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        mapping = {
            "official": ["public_pressure_is_rising"],
            "opinion_leader": ["audience_is_responsive"],
            "spreader": ["viral_content_gets_more_attention"],
        }
        return mapping.get(role_type, [])

    def traits_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "official": ["controlled"],
            "opinion_leader": ["influential"],
            "spreader": ["reactive"],
        }
        return mapping.get(role_type, [])

    def actions_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "official": ["announce", "clarify"],
            "opinion_leader": ["comment", "question", "broadcast"],
            "spreader": ["repost", "comment"],
        }
        return mapping.get(role_type, [])

    def targeted_session_topic(self) -> str:
        return "围绕传播链路和立场博弈的定向交流"

    def public_session_topic(self) -> str:
        return "围绕热点议题的公开传播与表态"

    def fallback_line(self, role_type: str, action_type: str, info_bits: list[str]) -> str:
        if info_bits:
            return f"{role_type} 表示：{'；'.join(info_bits[:2])}"
        mapping = {
            "announce": "我需要对当前局势作出正式表态。",
            "clarify": "我需要澄清外界对当前事件的误解。",
            "comment": "这件事值得进一步讨论和放大。",
            "question": "目前的说法仍有关键问题没有解释清楚。",
            "broadcast": "这条信息适合公开扩散。",
            "repost": "我会让更多人看到这件事。",
        }
        return mapping.get(action_type, super().fallback_line(role_type, action_type, info_bits))

    def intent_for_action(self, action_type: str) -> str:
        mapping = {
            "announce": "broadcast",
            "clarify": "clarify",
            "comment": "persuade",
            "question": "probe",
            "broadcast": "broadcast",
            "repost": "amplify",
        }
        return mapping.get(action_type, "inform")

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "official":
            return "stabilize_narrative"
        if role_type == "opinion_leader":
            return "shift_public_attention"
        if role_type == "spreader":
            return "maximize_reach"
        return None

    def report_title(self, project_name: str, run_name: str) -> str:
        return f"{project_name} - {run_name} 舆情演化报告"

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        _ = round_no
        return f"{role_type}：舆情动作「{action_type}」"

    def event_description(
        self,
        *,
        role_type: str,
        action_type: str,
        reason: str,
        decision_summary: str | None,
        decision_rationale: str | None,
        priority_score: float | None,
        risk_score: float | None,
        transcript: list[dict],
    ) -> str:
        base = super().event_description(
            role_type=role_type,
            action_type=action_type,
            reason=reason,
            decision_summary=decision_summary,
            decision_rationale=decision_rationale,
            priority_score=priority_score,
            risk_score=risk_score,
            transcript=transcript,
        )
        return f"舆情场景中，{base}"

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        if action_type in {"announce", "clarify"}:
            return "official_signal"
        if action_type in {"comment", "question"}:
            return "stance_shift"
        if action_type in {"broadcast", "repost"}:
            return "amplifies"
        return None

    def graph_weight_delta(self, action_type: str) -> float:
        if action_type in {"broadcast", "repost"}:
            return 0.22
        if action_type in {"comment", "question"}:
            return 0.16
        return 0.14

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        leading_agents = [
            item for item in agent_summaries[:3]
            if item.get("summary") or item.get("selected_action_type")
        ]
        actor_text = "；".join(
            f"{item.get('display_name') or item.get('agent_label') or item.get('agent_id')} 触发 {item.get('selected_action_type') or 'unknown'}，{item.get('summary') or '暂无总结'}"
            for item in leading_agents
        )
        return (
            f"第{round_no}轮舆情演化中共出现{accepted_action_count}次关键动作，形成{event_count}个传播事件。"
            f"{actor_text if actor_text else '本轮传播动作较少。'} "
            f"{graph_change_explanation.get('summary') or '传播网络暂无显著变化。'} "
            f"新增传播信息 {information_gain.get('new_information_count', 0)} 条。"
        )

    def should_reject_action(
        self,
        *,
        action,
        agent,
        world_state,
        rule_flags: dict,
    ) -> str | None:
        public_sentiment = float(world_state.metrics.get("public_sentiment", 0))
        if (
            agent.role_type == "official"
            and action.action_type == "respond"
            and public_sentiment < float(rule_flags.get("official_response_min_sentiment", 0.15))
        ):
            return "response_too_early"
        return None


class WorldCupSimAdapter(BaseScenarioAdapter):
    """叙事向虚构赛会推演：媒体张力、声量与教练表态；非现实预测。"""

    scenario_type = "world_cup_sim"
    code = "world_cup_sim_core_v1"
    name = "世界杯叙事推演基础模板"
    description = "虚构赛会故事线：强调赛前态、媒体回旋与看台风浪；数值仅为叙事服务，不承诺真实赛果或版权赛事映射。"
    initial_metrics = {
        "tension_level": 0.1,
        "match_tension": 0.2,
        "broadcast_heat": 0,
    }
    role_round_quota = {
        "coach": 2,
        "media": 3,
        "supporter": 2,
    }
    rule_flags = {
        "narrative_only": True,
    }
    termination_rules = {
        "min_information_gain": 0,
        "low_gain_threshold": 1,
        "low_gain_rounds_to_stop": 2,
        "exploration_trigger_rounds": 1,
        "goal_metric": "broadcast_heat",
        "goal_threshold": 10,
    }

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        people = [e for e in entities if e.entity_type == "person"]
        for entity in people:
            n, s = entity.name, entity.summary or ""
            if self._has_keyword(n, s, ["教练", "主帅", "国家队", "教头"]):
                assignments.setdefault(str(entity.id), "coach")
            elif self._has_keyword(n, s, ["记者", "媒体", "电视台", "解说", "名嘴"]):
                assignments.setdefault(str(entity.id), "media")
            elif self._has_keyword(n, s, ["球迷", "观众", "支持者", "看台上的"]):
                assignments.setdefault(str(entity.id), "supporter")
        order = ("coach", "media", "supporter")
        idx = 0
        for entity in people:
            eid = str(entity.id)
            if eid in assignments:
                continue
            assignments[eid] = order[idx % len(order)]
            idx += 1
        return assignments

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        n, s = name, summary or ""
        if self._has_keyword(n, s, ["教练", "主帅", "教头"]):
            return "coach"
        if self._has_keyword(n, s, ["记者", "媒体", "解说"]):
            return "media"
        if self._has_keyword(n, s, ["球迷", "观众", "支持"]):
            return "supporter"
        if entity_type == "person":
            return "supporter"
        return None

    def goals_for_role(self, role_type: str) -> list[str]:
        m = {
            "coach": ["set_tactic_narrative", "manage_dressing_room_message", "control_lineup_story"],
            "media": ["shape_headlines", "hunt_for_quotes", "amplify_angles"],
            "supporter": ["rally_crowd_story", "travel_lore", "emotional_swings"],
        }
        return m.get(role_type, [])

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        m = {
            "coach": ["press_says_everything", "momentum_shifts_bring_questions"],
            "media": ["narrative_beats_sell_ads", "contrast_sells"],
            "supporter": ["tribe_identity_over_scoreline"],
        }
        return m.get(role_type, [])

    def traits_for_role(self, role_type: str) -> list[str]:
        m = {
            "coach": ["tactical", "cautious_public_voice"],
            "media": ["loud", "cynical"],
            "supporter": ["loyal", "volatile"],
        }
        return m.get(role_type, [])

    def actions_for_role(self, role_type: str) -> list[str]:
        m = {
            "coach": ["adjust", "press_conference", "substitute"],
            "media": ["hype", "interview", "headline"],
            "supporter": ["chant", "react", "travel_story"],
        }
        return m.get(role_type, [])

    def role_directive(self, role_type: str) -> str:
        m = {
            "coach": "用赛场叙述稳住军心、解释战术取舍，不承诺真实赛果。",
            "media": "抢时间线、拼标题、放大冲突与金句。",
            "supporter": "在人群情绪与旅途故事里体现忠诚与戏谑。",
        }
        return m.get(role_type, "推进虚构赛会叙事，避免绑定真实世界比分。")

    def hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        if role_type == "coach":
            return [f"{entity_name} 内部掌握若干未公开的伤病与布阵信息（虚构），对外叙述需有取舍。"]
        return []

    def targeted_session_topic(self) -> str:
        return "围绕赛会前采访、更衣室口径与看台风向的私域试探"

    def public_session_topic(self) -> str:
        return "赛会观感的公开站队、口号与名场面重述"

    def report_title(self, project_name: str, run_name: str) -> str:
        return f"{project_name} - {run_name} 赛会叙事纪要"

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        return f"{role_type}：赛会叙事动作「{action_type}」"

    def event_description(
        self,
        *,
        role_type: str,
        action_type: str,
        reason: str,
        decision_summary: str | None,
        decision_rationale: str | None,
        priority_score: float | None,
        risk_score: float | None,
        transcript: list[dict],
    ) -> str:
        b = super().event_description(
            role_type=role_type,
            action_type=action_type,
            reason=reason,
            decision_summary=decision_summary,
            decision_rationale=decision_rationale,
            priority_score=priority_score,
            risk_score=risk_score,
            transcript=transcript,
        )
        return f"赛会叙事场景中，{b}"

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        lead = "；".join(
            f"{item.get('display_name') or item.get('agent_label')}->{item.get('selected_action_type') or '—'}"
            for item in agent_summaries[:3]
        )
        return (
            f"第{round_no}轮虚构赛会叙事：有效动作{accepted_action_count}，形成事件{event_count}。"
            f" {lead or '各方仍在酝酿表态。'}"
            f" {graph_change_explanation.get('summary') or '声量与立场图谱轻微摆动。'}"
        )

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        m = {
            "headline": "hypes",
            "hype": "hypes",
            "interview": "quotes",
            "press_conference": "sets_tone",
            "chant": "amplifies",
        }
        if action_type in m:
            return m[action_type]
        if action_type in {"adjust", "substitute"}:
            return "signals"
        return "relates_narrative"

    def graph_weight_delta(self, action_type: str) -> float:
        if action_type in {"headline", "hype", "interview", "press_conference"}:
            return 0.18
        if action_type in {"chant", "react", "travel_story"}:
            return 0.14
        return 0.12

    def intent_for_action(self, action_type: str) -> str:
        m = {
            "adjust": "coordinate",
            "press_conference": "broadcast",
            "substitute": "narrate",
            "hype": "persuade",
            "interview": "probe",
            "headline": "broadcast",
            "chant": "amplify",
            "react": "persuade",
            "travel_story": "inform",
        }
        return m.get(action_type, "inform")

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "media":
            return "maximize_noise"
        if role_type == "coach":
            return "control_dressing_room_story"
        if role_type == "supporter":
            return "strengthen_belonging"
        return None

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        if action.action_type not in {"headline", "stratagem", "hype"}:
            return None
        r = (getattr(action, "reason", "") or "").strip()
        label = f"名场面：{r[:56]}" if r else "赛会名场面"
        return (label, "narrative_beat", {"source": "world_cup_sim", "action": action.action_type})

    def _has_keyword(self, name: str, summary: str | None, keywords: list[str]) -> bool:
        hay = f"{name} {summary or ''}"
        return any(k in hay for k in keywords)


class PeerReviewAdapter(BaseScenarioAdapter):
    """叙事向同行评议：多轮 rebuttal 与程序裁决（沙盒、非真实发表）。"""

    scenario_type = "peer_review"
    code = "peer_review_core_v1"
    name = "论文审稿叙事推演基础模板"
    description = "虚构的投稿—审稿—程序会议叙事；用于讨论意见分歧与修回节奏，不替代真实同行评议结论。"
    initial_metrics = {
        "tension_level": 0.1,
        "friction_index": 0.15,
        "review_depth": 0,
    }
    role_round_quota = {
        "author": 2,
        "reviewer": 3,
        "area_chair": 2,
    }
    rule_flags = {"sandbox": True}
    termination_rules = {
        "min_information_gain": 0,
        "low_gain_threshold": 1,
        "low_gain_rounds_to_stop": 2,
        "exploration_trigger_rounds": 1,
        "goal_metric": "review_depth",
        "goal_threshold": 9,
    }

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        people = [e for e in entities if e.entity_type == "person"]
        for entity in people:
            n, s = entity.name, entity.summary or ""
            if self._has_keyword(n, s, ["一作", "作者", "通信作者", "Corresponding", "提交稿"]):
                assignments.setdefault(str(entity.id), "author")
            if self._has_keyword(n, s, ["审稿", "Reviewer", "外审", "小同行"]):
                assignments.setdefault(str(entity.id), "reviewer")
            if self._has_keyword(n, s, ["领域主席", "AC", "PC chair", "程序", "元审稿"]):
                assignments.setdefault(str(entity.id), "area_chair")
        order = ("area_chair", "reviewer", "author")
        i = 0
        for entity in people:
            eid = str(entity.id)
            if eid in assignments:
                continue
            assignments[eid] = order[i % len(order)]
            i += 1
        return assignments

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        n, s = name, summary or ""
        if self._has_keyword(n, s, ["作者", "一作", "Corresponding", "团队"]):
            return "author"
        if self._has_keyword(n, s, ["审稿", "Reviewer", "评审"]):
            return "reviewer"
        if self._has_keyword(n, s, ["AC", "主席", "元审稿", "程序委"]):
            return "area_chair"
        return "reviewer" if entity_type == "person" else None

    def goals_for_role(self, role_type: str) -> list[str]:
        m = {
            "author": ["address_weaknesses", "keep_claim_scope", "manage_rebuttal_pacing"],
            "reviewer": ["assess_merit", "raise_questions", "suggest_citations_or_controls"],
            "area_chair": ["balance_factions", "synthesize", "settle_meta_decision"],
        }
        return m.get(role_type, [])

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        m = {
            "author": ["rebuttals_shape_final_score"],
            "reviewer": ["noise_and_signal_mixed", "citations_are_weapons_and_shields"],
            "area_chair": ["outliers_need_managed_visibility"],
        }
        return m.get(role_type, [])

    def traits_for_role(self, role_type: str) -> list[str]:
        m = {
            "author": ["defensive", "iterative"],
            "reviewer": ["skeptical", "precise"],
            "area_chair": ["neutral", "summary_minded"],
        }
        return m.get(role_type, [])

    def actions_for_role(self, role_type: str) -> list[str]:
        m = {
            "author": ["revise", "rebut", "acknowledge"],
            "reviewer": ["score", "question_merit", "suggest_cite"],
            "area_chair": ["synthesize", "ruling", "escalate"],
        }
        return m.get(role_type, [])

    def role_directive(self, role_type: str) -> str:
        m = {
            "author": "在虚构流程里解释修改与边界，不宣称真实可发表结论。",
            "reviewer": "把质疑指向论据链与可重复性，避免做人身攻击。",
            "area_chair": "统筹分歧、给出程序化裁决口径。",
        }
        return m.get(role_type, "按学术沙盒规范推进审阅叙事。")

    def targeted_session_topic(self) -> str:
        return "审稿人之间或作者与审稿人之间的有限可见交锋"

    def public_session_topic(self) -> str:
        return "可公开的共识稿面与总体态势（不泄露盲审身份）"

    def report_title(self, project_name: str, run_name: str) -> str:
        return f"{project_name} - {run_name} 审稿沙盒叙事纪要"

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        return f"{role_type}：审阅程序动作「{action_type}」"

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        lead = "；".join(
            f"{item.get('display_name') or item.get('agent_label')}->{item.get('selected_action_type') or '—'}"
            for item in agent_summaries[:3]
        )
        return (
            f"第{round_no}轮审稿沙盒：程序事件{event_count}，可执行审阅类动作{accepted_action_count}。"
            f" {lead or '各方仍在字斟句酌。'}"
        )

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        m = {
            "score": "assesses",
            "question_merit": "criticizes",
            "suggest_cite": "cites_suggestion",
            "rebut": "responds_to",
            "revise": "updates",
            "ruling": "binds",
            "synthesize": "merges",
        }
        if action_type in m:
            return m[action_type]
        return "peer_opinion"

    def graph_weight_delta(self, action_type: str) -> float:
        if action_type in {"ruling", "synthesize", "rebut"}:
            return 0.2
        if action_type in {"score", "question_merit", "suggest_cite", "revise"}:
            return 0.16
        return 0.12

    def intent_for_action(self, action_type: str) -> str:
        m = {
            "revise": "inform",
            "rebut": "defend",
            "acknowledge": "acknowledge",
            "score": "judge",
            "question_merit": "probe",
            "suggest_cite": "inform",
            "synthesize": "integrate",
            "ruling": "decide",
            "escalate": "escalate",
        }
        return m.get(action_type, "inform")

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "author":
            return "protect_narrative_scope" if action_type in {"rebut", "acknowledge"} else "signal_cooperation"
        if role_type == "reviewer":
            return "stress_test_claims"
        if role_type == "area_chair":
            return "close_procedural_tension"
        return None

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        if action.action_type not in {"question_merit", "ruling", "synthesize"}:
            return None
        r = (getattr(action, "reason", "") or "").strip()
        return (
            f"争点：{r[:50]}" if r else "审稿争点",
            "peer_issue",
            {"source": "peer_review", "action": action.action_type},
        )

    def _has_keyword(self, name: str, summary: str | None, keywords: list[str]) -> bool:
        hay = f"{name} {summary or ''}"
        return any(k in hay for k in keywords)


class ThreeKingdomsAdapter(BaseScenarioAdapter):
    """叙事向三国体演义：立场合纵、用计与使节；偏小说腔亦可。"""

    scenario_type = "three_kingdoms"
    code = "three_kingdoms_core_v1"
    name = "三国演义叙事推演基础模板"
    description = "势力叙事的沙盘：纵横、计策、军情与说辞，强调演义笔调与反事实可能，非正史考据器。"
    initial_metrics = {
        "tension_level": 0.1,
        "realm_tension": 0.2,
        "plot_momentum": 0,
    }
    role_round_quota = {
        "warlord": 2,
        "advisor": 3,
        "envoy": 2,
    }
    rule_flags = {"narrative_romance": True}
    termination_rules = {
        "min_information_gain": 0,
        "low_gain_threshold": 1,
        "low_gain_rounds_to_stop": 3,
        "exploration_trigger_rounds": 2,
        "goal_metric": "plot_momentum",
        "goal_threshold": 10,
    }

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        people = [e for e in entities if e.entity_type == "person"]
        for entity in people:
            n, s = entity.name, entity.summary or ""
            if self._has_keyword(n, s, ["公", "侯", "将军", "主公", "丞相", "刺史", "太守"]):
                assignments.setdefault(str(entity.id), "warlord")
            if self._has_keyword(
                n,
                s,
                ["军师", "策士", "先生", "谋士", "中郎", "司马", "祭酒"],
            ):
                assignments.setdefault(str(entity.id), "advisor")
            if self._has_keyword(n, s, ["使", "来使", "说客", "使者", "行人间"]):
                assignments.setdefault(str(entity.id), "envoy")
        order = ("warlord", "advisor", "envoy")
        i = 0
        for entity in people:
            eid = str(entity.id)
            if eid in assignments:
                continue
            assignments[eid] = order[i % len(order)]
            i += 1
        return assignments

    def infer_role(self, name: str, entity_type: str, summary: str = "") -> str | None:
        n, s = name, summary or ""
        if self._has_keyword(n, s, ["军师", "谋士", "策士", "先生"]):
            return "advisor"
        if self._has_keyword(n, s, ["使", "说客", "使者", "来使"]):
            return "envoy"
        if self._has_keyword(n, s, ["公", "将军", "主公"]):
            return "warlord"
        if entity_type == "person":
            return "advisor"
        return None

    def goals_for_role(self, role_type: str) -> list[str]:
        m = {
            "warlord": ["secure_territory_story", "manage_loyalty", "signal_strength_or_weakness"],
            "advisor": ["choose_stratagem", "deceive_or_clarify", "sequence_moves"],
            "envoy": ["alliance", "deter", "intelligence_parsing"],
        }
        return m.get(role_type, [])

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        m = {
            "warlord": ["fog_of_war_is_thick", "lone_genius_is_myth", "logistics_bites"],
            "advisor": ["cunning_has_cost", "rhetoric_shapes_reality_a_little"],
            "envoy": ["treaty_language_is_flexible"],
        }
        return m.get(role_type, [])

    def traits_for_role(self, role_type: str) -> list[str]:
        m = {
            "warlord": ["ambitious", "paranoid_tinge"],
            "advisor": ["cunning", "literate"],
            "envoy": ["suave", "fearful"],
        }
        return m.get(role_type, [])

    def actions_for_role(self, role_type: str) -> list[str]:
        m = {
            "warlord": ["march", "parley", "fortify"],
            "advisor": ["stratagem", "briefing", "dissuade"],
            "envoy": ["alliance", "truce", "intelligence"],
        }
        return m.get(role_type, [])

    def role_directive(self, role_type: str) -> str:
        m = {
            "warlord": "在演义语气下权衡扩张与自守，不机械重复史书原文。",
            "advisor": "献可执行之计，可虚可实，为叙事张目。",
            "envoy": "合纵连横，在唇舌间搬弄利害与礼法。",
        }
        return m.get(role_type, "推进三国体叙事，允许反事实，勿当严谨编年。")

    def hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        if role_type == "advisor" and is_perpetrator:
            return [f"{entity_name} 私下保留一条可翻转局势的机谋（ fiction ），可择机抛出。"]
        if role_type == "warlord":
            return [f"{entity_name} 帐后尚有未宣明的粮道隐忧。"]
        return []

    def targeted_session_topic(self) -> str:
        return "两军/两党之间的密议与说辞互探"

    def public_session_topic(self) -> str:
        return "会盟/阵前可公开表露的节义与机锋"

    def report_title(self, project_name: str, run_name: str) -> str:
        return f"{project_name} - {run_name} 三分叙事纪要"

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        return f"{role_type}：演义向动作「{action_type}」"

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        lead = "；".join(
            f"{item.get('display_name') or item.get('agent_label')}->{item.get('selected_action_type') or '—'}"
            for item in agent_summaries[:3]
        )
        return (
            f"第{round_no}轮：演义事端{event_count}，可执行权谋/行军类动作{accepted_action_count}。"
            f" {lead or '山河依旧，风云未发。'}"
        )

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        m = {
            "alliance": "allies",
            "truce": "truce_with",
            "intelligence": "learns",
            "stratagem": "plots",
            "march": "threatens",
            "parley": "negotiates",
        }
        if action_type in m:
            return m[action_type]
        return "historical_tie"

    def graph_weight_delta(self, action_type: str) -> float:
        if action_type in {"march", "alliance", "stratagem"}:
            return 0.2
        if action_type in {"truce", "intelligence", "parley", "fortify", "briefing", "dissuade"}:
            return 0.16
        return 0.12

    def intent_for_action(self, action_type: str) -> str:
        m = {
            "march": "threaten",
            "parley": "persuade",
            "fortify": "defend",
            "stratagem": "deceive",
            "briefing": "inform",
            "dissuade": "deter",
            "alliance": "coordinate",
            "truce": "negotiate",
            "intelligence": "probe",
        }
        return m.get(action_type, "inform")

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "advisor":
            return "outwit_opponent" if action_type in {"stratagem", "dissuade"} else "frame_choices"
        if role_type == "warlord":
            return "secure_throne_narrative"
        if role_type == "envoy":
            return "bargain_treaty_surface"
        return None

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        if action.action_type not in {"stratagem", "march", "alliance"}:
            return None
        r = (getattr(action, "reason", "") or "").strip()
        return (
            f"机谋/行军：{r[:48]}" if r else "演义机变",
            "romance_beat",
            {"source": "three_kingdoms", "action": action.action_type},
        )

    def _has_keyword(self, name: str, summary: str | None, keywords: list[str]) -> bool:
        hay = f"{name} {summary or ''}"
        return any(k in hay for k in keywords)


class IndustrialDeliveryAdapter(BaseScenarioAdapter):
    """Hubei supply-delivery drill template.

    The deterministic delivery engine lives in ``app.simulation.industry``;
    this adapter only registers the scenario type with the existing template
    and registry machinery. Its numeric metrics intentionally avoid calibrated
    probability/risk scores.
    """

    scenario_type = "industrial_delivery"
    code = "industrial_delivery_hubei_v1"
    name = "产业决策演练"
    description = "围绕订单、资源、预算与突发事件，比较可核算的供应交付方案。"
    initial_metrics: dict[str, float | int] = {"shortfall_units": 0, "incremental_cost_fen": 0}
    role_round_quota = {"planner": 1, "procurement": 1, "quality": 1, "delivery": 1}
    rule_flags: dict[str, float | int | bool] = {"deterministic_rules": True, "external_models_optional": True}


def get_builtin_scenario_adapter(scenario_type: str) -> BaseScenarioAdapter:
    registry = {
        "case_reasoning": CaseReasoningAdapter(),
        "social_opinion": SocialOpinionAdapter(),
        "world_cup_sim": WorldCupSimAdapter(),
        "peer_review": PeerReviewAdapter(),
        "three_kingdoms": ThreeKingdomsAdapter(),
        "industrial_delivery": IndustrialDeliveryAdapter(),
    }
    return registry.get(scenario_type, BaseScenarioAdapter())


class RuntimeScenarioAdapter(BaseScenarioAdapter):
    def __init__(self, scenario_type: str, config: dict, base_adapter: BaseScenarioAdapter | None = None):
        self.scenario_type = scenario_type
        self._config = config or {}
        self._base = base_adapter or BaseScenarioAdapter()
        self.code = str(self._config.get("code") or f"{scenario_type}_runtime_v1")
        self.name = str(self._config.get("name") or self._config.get("display_name") or scenario_type)
        self.description = str(self._config.get("description") or "")
        self.initial_metrics = dict(self._config.get("initial_metrics") or {"tension_level": 0.1})
        self.role_round_quota = dict(self._config.get("role_round_quota") or getattr(self._base, "role_round_quota", {}) or {})
        self.rule_flags = dict(self._config.get("rule_flags") or getattr(self._base, "rule_flags", {}) or {})
        self.termination_rules = dict(self._config.get("termination_rules") or getattr(self._base, "termination_rules", {}) or {"min_information_gain": 0})

    def _role_config(self, role_type: str) -> dict:
        role_templates = self._config.get("role_templates") or []
        for item in role_templates:
            if item.get("role_type") == role_type:
                return item
        return {}

    def _pick_template(self, key: str, code_field: str, default_code: str = "default") -> dict:
        items = list(self._config.get(key) or [])
        for item in items:
            if item.get(code_field) == default_code:
                return item
        return items[0] if items else {}

    def _pick_graph_policy(self) -> dict:
        return self._pick_template("graph_policies", "policy_code")

    def _pick_report_template(self) -> dict:
        return self._pick_template("report_templates", "template_code")

    def _pick_interaction_template(self) -> dict:
        return self._pick_template("interaction_templates", "template_code")

    def build_role_assignments(self, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        role_templates = self._config.get("role_templates") or []
        people = [entity for entity in entities if entity.entity_type == "person"]
        assigned_ids: set[str] = set()
        for role in role_templates:
            role_type = role.get("role_type")
            match_rules = role.get("match_rules") or {}
            keywords = [str(item) for item in (match_rules.get("keywords") or []) if str(item).strip()]
            entity_type = match_rules.get("entity_type")
            fallback_people = bool(role.get("fallback_people", False))
            max_count = int(role.get("max_count") or 0)
            matched = []
            for entity in entities:
                entity_id = str(entity.id)
                if entity_id in assigned_ids:
                    continue
                if entity_type and entity.entity_type != entity_type:
                    continue
                haystack = f"{entity.name} {entity.summary or ''}"
                if keywords and not any(keyword in haystack for keyword in keywords):
                    continue
                matched.append(entity)
            if not matched and fallback_people:
                matched = [item for item in people if str(item.id) not in assigned_ids]
            if max_count > 0:
                matched = matched[:max_count]
            for entity in matched:
                assignments[str(entity.id)] = role_type
                assigned_ids.add(str(entity.id))
        default_role = self._config.get("default_person_role")
        if default_role:
            for entity in people:
                assignments.setdefault(str(entity.id), str(default_role))
        if assignments:
            return assignments
        return self._base.build_role_assignments(entities)

    def goals_for_role(self, role_type: str) -> list[str]:
        values = list(self._role_config(role_type).get("goals") or [])
        return values or self._base.goals_for_role(role_type)

    def beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        beliefs = list(self._role_config(role_type).get("beliefs") or [])
        if is_perpetrator:
            beliefs.extend(self._role_config(role_type).get("perpetrator_beliefs") or [])
        return beliefs or self._base.beliefs_for_role(role_type, is_perpetrator=is_perpetrator)

    def traits_for_role(self, role_type: str) -> list[str]:
        values = list(self._role_config(role_type).get("traits") or [])
        return values or self._base.traits_for_role(role_type)

    def actions_for_role(self, role_type: str) -> list[str]:
        values = list(self._role_config(role_type).get("action_space") or [])
        return values or self._base.actions_for_role(role_type)

    def role_directive(self, role_type: str) -> str:
        return str(self._role_config(role_type).get("role_directive") or super().role_directive(role_type))

    def scenario_objective(self, role_type: str) -> dict:
        return dict(self._role_config(role_type).get("scenario_objective") or super().scenario_objective(role_type))

    def hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        role = self._role_config(role_type)
        items = list(role.get("hidden_facts") or [])
        if is_perpetrator:
            items.extend(role.get("perpetrator_hidden_facts") or [])
        return [str(item).replace("{entity_name}", entity_name) for item in items]

    def targeted_session_type(self, participant_count: int) -> str:
        return str(self._pick_interaction_template().get("targeted_session_type") or self._base.targeted_session_type(participant_count))

    def targeted_session_topic(self) -> str:
        return str(self._pick_interaction_template().get("targeted_session_topic") or self._base.targeted_session_topic())

    def targeted_session_visibility(self, participant_count: int) -> str:
        return str(self._pick_interaction_template().get("targeted_session_visibility") or self._base.targeted_session_visibility(participant_count))

    def public_session_type(self, participant_count: int) -> str:
        return str(self._pick_interaction_template().get("public_session_type") or self._base.public_session_type(participant_count))

    def public_session_topic(self) -> str:
        return str(self._pick_interaction_template().get("public_session_topic") or self._base.public_session_topic())

    def fallback_line(self, role_type: str, action_type: str, info_bits: list[str]) -> str:
        template = self._pick_interaction_template()
        role_lines = (template.get("fallback_lines") or {}).get(role_type) or {}
        line = role_lines.get(action_type) or (template.get("fallback_lines") or {}).get(action_type)
        if line:
            return str(line)
        return self._base.fallback_line(role_type, action_type, info_bits)

    def response_line(self, role_type: str, action_type: str) -> str:
        template = self._pick_interaction_template()
        role_lines = (template.get("response_lines") or {}).get(role_type) or {}
        line = role_lines.get(action_type) or (template.get("response_lines") or {}).get(action_type)
        if line:
            return str(line)
        return self._base.response_line(role_type, action_type)

    def intent_for_action(self, action_type: str) -> str:
        template = self._pick_interaction_template()
        intent = (template.get("intent_mapping") or {}).get(action_type)
        if intent:
            return str(intent)
        return self._base.intent_for_action(action_type)

    def hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        template = self._pick_interaction_template()
        role_map = (template.get("hidden_intents") or {}).get(role_type) or {}
        intent = role_map.get(action_type) or role_map.get("*")
        if intent:
            return str(intent)
        return self._base.hidden_intent_for_role(role_type, action_type)

    def report_title(self, project_name: str, run_name: str) -> str:
        template = str(self._pick_report_template().get("title_template") or "")
        if template:
            return template.format(project_name=project_name, run_name=run_name)
        return self._base.report_title(project_name, run_name)

    def report_headline(self, *, run_name: str, current_round: int, event_count: int) -> str:
        template = str(self._pick_report_template().get("headline_template") or "")
        if template:
            return template.format(run_name=run_name, current_round=current_round, event_count=event_count)
        return self._base.report_headline(run_name=run_name, current_round=current_round, event_count=event_count)

    def report_markdown_heading(self, project_name: str) -> str:
        template = str(self._pick_report_template().get("heading_template") or "")
        if template:
            return template.format(project_name=project_name)
        return self._base.report_markdown_heading(project_name)

    def event_title(self, *, role_type: str, action_type: str, round_no: int) -> str:
        template = str(self._pick_interaction_template().get("event_title_template") or "")
        if template:
            return template.format(role_type=role_type, action_type=action_type, round_no=round_no)
        return self._base.event_title(role_type=role_type, action_type=action_type, round_no=round_no)

    def event_description(
        self,
        *,
        role_type: str,
        action_type: str,
        reason: str,
        decision_summary: str | None,
        decision_rationale: str | None,
        priority_score: float | None,
        risk_score: float | None,
        transcript: list[dict],
    ) -> str:
        template = str(self._pick_interaction_template().get("event_description_template") or "")
        if template:
            transcript_text = " ".join(item.get("text", "") for item in transcript[:2] if item.get("text"))
            return template.format(
                role_type=role_type,
                action_type=action_type,
                reason=reason,
                decision_summary=decision_summary or "",
                decision_rationale=decision_rationale or "",
                priority_score=priority_score if priority_score is not None else "",
                risk_score=risk_score if risk_score is not None else "",
                transcript=transcript_text,
            )
        return self._base.event_description(
            role_type=role_type,
            action_type=action_type,
            reason=reason,
            decision_summary=decision_summary,
            decision_rationale=decision_rationale,
            priority_score=priority_score,
            risk_score=risk_score,
            transcript=transcript,
        )

    def graph_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        policy = self._pick_graph_policy()
        relation = ((policy.get("relation_mapping") or {}).get(role_type) or {}).get(action_type)
        if relation is None:
            relation = (policy.get("relation_mapping") or {}).get(action_type)
        if relation:
            return str(relation)
        return self._base.graph_relation_type(role_type=role_type, action_type=action_type)

    def graph_weight_delta(self, action_type: str) -> float:
        policy = self._pick_graph_policy()
        delta = (policy.get("weight_deltas") or {}).get(action_type)
        if delta is not None:
            return float(delta)
        return self._base.graph_weight_delta(action_type)

    def inferred_graph_node(self, action) -> tuple[str, str, dict] | None:
        policy = self._pick_graph_policy()
        node_mapping = (policy.get("node_inference") or {}).get(action.action_type)
        if node_mapping:
            node_type = str(node_mapping.get("node_type") or "inference")
            node_code = str(node_mapping.get("node_code_template") or f"{action.action_type}_{{actor_id}}")
            node_code = node_code.format(actor_id=action.actor_entity_id[:6], round_no=action.parameters.get("round_no", "x"))
            attrs = {
                "source_type": "runtime_graph_policy",
                "created_from_action": action.action_type,
                "reason": action.reason,
                **(node_mapping.get("attrs") or {}),
            }
            return (node_code, node_type, attrs)
        return self._base.inferred_graph_node(action)

    def round_narrative(
        self,
        *,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        template = str(self._pick_report_template().get("round_narrative_template") or "")
        if template:
            lead = "；".join(
                f"{item.get('display_name') or item.get('agent_label') or item.get('agent_id')}->{item.get('selected_action_type') or 'unknown'}"
                for item in agent_summaries[:3]
            )
            return template.format(
                round_no=round_no,
                accepted_action_count=accepted_action_count,
                event_count=event_count,
                graph_summary=graph_change_explanation.get("summary") or "",
                info_count=information_gain.get("new_information_count", 0),
                lead_agents=lead,
            )
        return self._base.round_narrative(
            round_no=round_no,
            agent_summaries=agent_summaries,
            accepted_action_count=accepted_action_count,
            event_count=event_count,
            graph_change_explanation=graph_change_explanation,
            information_gain=information_gain,
        )


def get_scenario_adapter(scenario_type: str) -> BaseScenarioAdapter:
    runtime_config = get_runtime_scenario_config(scenario_type)
    if runtime_config is not None:
        base_adapter = get_builtin_scenario_adapter(str(runtime_config.get("base_adapter") or scenario_type))
        return RuntimeScenarioAdapter(scenario_type, runtime_config, base_adapter=base_adapter)
    return get_builtin_scenario_adapter(scenario_type)
