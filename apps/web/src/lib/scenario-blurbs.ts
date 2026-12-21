/**
 * 场景库展示的价值说明：内置场景以这套文案展示，让界面聚焦"能做什么"。
 * 场景的实际配置（阶段、角色、规则）仍以接口返回的 scenario 为准。
 */
const SCENARIO_BLURBS: Record<string, string> = {
  case_reasoning: "围绕案件材料梳理证据链，按规则推进调查与结论复核。",
  industrial_delivery: "围绕订单、资源与预算，比较可核算的交付方案。",
  peer_review: "模拟投稿、审稿与程序会议，帮助团队梳理评审意见与修回节奏。",
  social_opinion: "追踪关注度、回应时机与传播链路，辅助研判舆情走势。",
  three_kingdoms: "以演义叙事为底本，推演纵横、计策与军情变化。",
  world_cup_sim: "围绕赛前态与媒体叙事，展开赛会故事线推演。",
};

export function scenarioBlurb(scenarioType: string, fallback?: string | null): string {
  return SCENARIO_BLURBS[scenarioType] ?? fallback ?? "点击查看场景的阶段、角色与规则配置。";
}
