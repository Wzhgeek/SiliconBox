// Author: Zihan Wang
// <wangzh011031@163.com>
import { useEffect } from "react";
import { Factory, Loader2, ShieldCheck } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useQueryClient } from "@tanstack/react-query";
import { queryKeys } from "@/lib/query-client";
import { useProjectDetail } from "@/hooks/useProjectDetail";
import { scenarioTypeLabel } from "@/components/project/constants";
import { StepPanel } from "@/components/project/StepPanel";
import { OverviewTab } from "@/components/project/OverviewTab";
import { GraphTab } from "@/components/project/GraphTab";
import { TimelineTab } from "@/components/project/TimelineTab";
import { AgentsTab } from "@/components/project/AgentsTab";
import { EvolutionTab } from "@/components/project/EvolutionTab";
import { ReportsTab } from "@/components/project/ReportsTab";
import { HistoryTab } from "@/components/project/HistoryTab";
import { TrustTab } from "@/components/project/TrustTab";
import { PromoteModal } from "@/components/project/PromoteModal";

const TAB_KEYS = [
  "overview",
  "trust",
  "graph",
  "timeline",
  "agents",
  "evolution",
  "reports",
  "history",
];

const TAB_TRIGGER =
  "h-9 rounded-none border-b-2 border-transparent bg-transparent px-3 text-[13px] font-medium text-muted-foreground shadow-none data-[state=active]:border-primary data-[state=active]:bg-transparent data-[state=active]:text-primary data-[state=active]:shadow-none";

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const pid = id!;
  const queryClient = useQueryClient();

  const ctx = useProjectDetail(pid);
  const [searchParams] = useSearchParams();
  const requestedTab = searchParams.get("tab");
  const { setActiveTab } = ctx;

  useEffect(() => {
    if (requestedTab && TAB_KEYS.includes(requestedTab)) setActiveTab(requestedTab);
  }, [requestedTab, setActiveTab]);

  if (!ctx.project)
    return (
      <div role="status" aria-live="polite" className="flex flex-col items-center justify-center gap-3 py-24 text-muted-foreground">
        <Loader2 className="h-6 w-6 animate-spin text-primary" aria-hidden="true" />
        <span className="text-[13px]">正在加载项目…</span>
      </div>
    );

  return (
    <>
      <div className="flex flex-col h-full overflow-hidden">
        <div className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-2 border-b border-border bg-card px-4 py-4 sm:px-6 lg:px-8">
          <div className="min-w-0">
            <p className="bp-kicker truncate">
              {ctx.project.code} · {scenarioTypeLabel(ctx.project.scenario_type)}
            </p>
            <h1 className="mt-1 truncate text-[20px] font-semibold leading-tight tracking-[-0.01em] sm:text-[24px]">
              {ctx.project.name}
            </h1>
          </div>
          <Badge variant="secondary" className="ml-1 text-[10px]">
            {ctx.project.status}
          </Badge>
          <Link
            to={`/projects/${pid}/industry`}
            className="ml-auto inline-flex shrink-0 items-center gap-1.5 rounded-md bg-primary px-3 py-2 text-[12px] font-medium text-primary-foreground transition-colors hover:bg-primary/90"
          >
            <Factory className="h-3.5 w-3.5" aria-hidden="true" />
            工业推演 / 决策工作台
          </Link>
        </div>

        <StepPanel steps={ctx.steps} />

        <Tabs value={ctx.activeTab} onValueChange={ctx.setActiveTab} className="flex-1 flex flex-col overflow-hidden">
            <TabsList className="h-11 w-full flex-nowrap justify-start gap-1 overflow-x-auto overflow-y-hidden whitespace-nowrap rounded-none border-b border-border bg-card px-3 sm:px-6">
              <TabsTrigger value="overview" className={TAB_TRIGGER}>概览</TabsTrigger>
              <TabsTrigger value="trust" className={`${TAB_TRIGGER} gap-1.5`}>
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                可信度
              </TabsTrigger>
              {(ctx.graph != null || ctx.steps.extract.status === "loading") && (
                <TabsTrigger value="graph" className={TAB_TRIGGER}>图谱</TabsTrigger>
              )}
              {(ctx.timeline.length > 0 || ctx.steps.extract.status === "loading") && (
                <TabsTrigger value="timeline" className={TAB_TRIGGER}>时间线</TabsTrigger>
              )}
              <TabsTrigger value="agents" className={TAB_TRIGGER}>角色管理</TabsTrigger>
              <TabsTrigger value="evolution" className={TAB_TRIGGER}>演化</TabsTrigger>
              <TabsTrigger value="reports" className={TAB_TRIGGER}>
                报告
                {ctx.reports.length > 0 && <span className="ml-1 text-muted-foreground font-mono text-[10px]">{ctx.reports.length}</span>}
              </TabsTrigger>
              <TabsTrigger value="history" className={TAB_TRIGGER}>历史</TabsTrigger>
            </TabsList>

            <div ref={ctx.tabBodyScrollRef} className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden">
              <div className="p-[5px]">
                {ctx.activeTab === "overview" && (
                  <OverviewTab
                    project={ctx.project}
                    documents={ctx.documents}
                    entities={ctx.entities}
                    agents={ctx.agents}
                    timeline={ctx.timeline}
                    steps={ctx.steps}
                    extractMaxEntities={ctx.extractMaxEntities}
                    extractMaxRelationships={ctx.extractMaxRelationships}
                    onSetExtractMaxEntities={ctx.setExtractMaxEntities}
                    onSetExtractMaxRelationships={ctx.setExtractMaxRelationships}
                    onImportDemo={ctx.handleImportDemo}
                    onExtract={ctx.handleExtract}
                    onUpload={ctx.handleUpload}
                    onDeleteDocument={ctx.handleDeleteDocument}
                  />
                )}

                {ctx.activeTab === "trust" && <TrustTab pid={pid} />}

                {ctx.activeTab === "graph" && (
                  <GraphTab
                    graph={ctx.graph}
                    steps={ctx.steps}
                    agentInitCountInput={ctx.agentInitCountInput}
                    onSetAgentInitCountInput={ctx.setAgentInitCountInput}
                    onInitAgents={ctx.handleInitAgents}
                    onTapNode={ctx.handleGraphTapNode}
                  />
                )}

                {ctx.activeTab === "timeline" && (
                  <TimelineTab timeline={ctx.timeline} />
                )}

                {ctx.activeTab === "agents" && (
                  <AgentsTab
                    agents={ctx.agents}
                    entityNameById={ctx.entityNameById}
                    steps={ctx.steps}
                    simNarrative={ctx.simNarrative}
                    simRoundsInput={ctx.simRoundsInput}
                    simMode={ctx.simMode}
                    reportMode={ctx.reportMode}
                    selectedAgentId={ctx.selectedAgentId}
                    agentForm={ctx.agentForm}
                    agentSaving={ctx.agentSaving}
                    onSetSimNarrative={ctx.setSimNarrative}
                    onSetSimRoundsInput={ctx.setSimRoundsInput}
                    onSetSimMode={ctx.setSimMode}
                    onSetSelectedAgentId={ctx.setSelectedAgentId}
                    onSetAgentForm={ctx.setAgentForm}
                    onSetActiveTab={ctx.setActiveTab}
                    onSimulate={ctx.handleSimulate}
                    onSaveAgentConfig={ctx.handleSaveAgentConfig}
                    onRefreshSimulations={async () => {
                      const runs = await import("@/lib/api").then((m) => m.api.listSimulations(pid));
                      queryClient.setQueryData(queryKeys.simulationRuns.all(pid), runs);
                    }}
                  />
                )}

                {ctx.activeTab === "evolution" && (
                  <EvolutionTab
                    evolutionGraph={ctx.evolutionGraph}
                    evolutionEntries={ctx.evolutionEntries}
                    evolutionRunning={ctx.evolutionRunning}
                    evolutionCurrentRound={ctx.evolutionCurrentRound}
                    steps={ctx.steps}
                    simMode={ctx.simMode}
                    graphNodeLabelById={ctx.graphNodeLabelById}
                    evoGraphRepaintKey={ctx.evoGraphRepaintKey}
                    graphLayoutKey={`${ctx.runId ?? ""}:${ctx.evolutionCurrentRound ?? 0}`}
                    onTapNode={ctx.handleGraphTapNode}
                    onSelectRound={ctx.handleSelectEvolutionRound}
                    onGoCreateReport={() => ctx.setActiveTab("reports")}
                  />
                )}

                {ctx.activeTab === "reports" && (
                  <ReportsTab
                    reports={ctx.reports}
                    selectedReportId={ctx.selectedReportId}
                    selectedReport={ctx.selectedReport}
                    reportType={ctx.reportType}
                    reportMode={ctx.reportMode}
                    chatMode={ctx.chatMode}
                    chatMessage={ctx.chatMessage}
                    chatLoading={ctx.chatLoading}
                    chatHistory={ctx.chatHistory}
                    chatCitations={ctx.chatCitations}
                    onSetSelectedReportId={ctx.setSelectedReportId}
                    onSetReportType={ctx.setReportType}
                    onSetReportMode={ctx.setReportMode}
                    onSetChatMode={ctx.setChatMode}
                    onSetChatMessage={ctx.setChatMessage}
                    onSetChatCitations={ctx.setChatCitations}
                    onSetChatHistory={ctx.setChatHistory}
                    onSetChatAnswer={ctx.setChatAnswer}
                    onDownloadReport={ctx.handleDownloadReport}
                    onSendReportChat={ctx.handleSendReportChat}
                    onCreateReport={ctx.handleCreateReport}
                  />
                )}

                {ctx.activeTab === "history" && (
                  <HistoryTab
                    simulationRuns={ctx.simulationRuns}
                    simulation={ctx.simulation}
                    runId={ctx.runId}
                    roundNos={ctx.roundNos}
                    selectedRound={ctx.selectedRound}
                    replayRound={ctx.replayRound}
                    replayGraph={ctx.replayGraph}
                    replayPlaying={ctx.replayPlaying}
                    simView={ctx.simView}
                    replayEntries={ctx.replayEntries}
                    replayLoading={ctx.replayLoading}
                    replayCurrentRound={ctx.replayCurrentRound}
                    historyEditingId={ctx.historyEditingId}
                    historyEditingName={ctx.historyEditingName}
                    onSetHistoryEditingId={ctx.setHistoryEditingId}
                    onSetHistoryEditingName={ctx.setHistoryEditingName}
                    onSetReplayRound={ctx.setReplayRound}
                    onSetSelectedRound={ctx.setSelectedRound}
                    onSetReplayCurrentRound={ctx.setReplayCurrentRound}
                    onSetSimView={ctx.setSimView}
                    onSetReplayPlaying={ctx.setReplayPlaying}
                    onOpenHistoryRun={ctx.handleOpenHistoryRun}
                    onReplay={ctx.handleReplay}
                    onDeleteRun={ctx.handleDeleteRun}
                    onRenameRun={ctx.handleRenameRun}
                    onReplayPlay={ctx.handleReplayPlay}
                    pid={pid}
                  />
                )}
              </div>
            </div>
          </Tabs>
      </div>

      <PromoteModal
        promoteOpen={ctx.promoteOpen}
        promoteNode={ctx.promoteNode}
        promoteRoleType={ctx.promoteRoleType}
        promoting={ctx.promoting}
        onSetPromoteRoleType={ctx.setPromoteRoleType}
        onConfirmPromote={ctx.handleConfirmPromote}
        onClose={() => { ctx.setPromoteOpen(false); ctx.setPromoteNode(null); }}
      />
    </>
  );
}
