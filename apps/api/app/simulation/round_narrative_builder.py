from __future__ import annotations


class RoundNarrativeBuilder:
    def build(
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
