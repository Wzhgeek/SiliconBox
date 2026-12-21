import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Loader2,
  Pause,
  Play,
  ScrollText,
  Database,
  Info,
  OctagonX,
  RefreshCw,
} from "lucide-react";
import { api, type LLMCallTraceItem } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";

const LS_LOGS_KEY = "silicon-sandbox-logs-v1";
const POLL_MS = 4000;
const FETCH_LIMIT = 400;

type LogLevel = "info" | "warn" | "error";

function isTraceSuccessStatus(status: string | null | undefined): boolean {
  const s = String(status || "").toLowerCase();
  return s === "ok" || s === "success" || s === "info";
}

function traceLogLevel(t: LLMCallTraceItem): LogLevel {
  const status = String(t.status || "").toLowerCase();
  if (!isTraceSuccessStatus(status)) return "error";
  if (t.fallback_used || status === "warn" || status === "warning") return "warn";
  return "info";
}

function mergeByIdPreferNewer(server: LLMCallTraceItem[], local: LLMCallTraceItem[]): LLMCallTraceItem[] {
  const map = new Map<string, LLMCallTraceItem>();
  for (const t of local) map.set(t.id, t);
  for (const t of server) map.set(t.id, t);
  return Array.from(map.values()).sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  );
}

function loadLocalSnapshot(): LLMCallTraceItem[] {
  try {
    const raw = localStorage.getItem(LS_LOGS_KEY);
    if (!raw) return [];
    const p = JSON.parse(raw) as { traces?: LLMCallTraceItem[] };
    return Array.isArray(p.traces) ? p.traces : [];
  } catch {
    return [];
  }
}

function saveLocalSnapshot(traces: LLMCallTraceItem[]) {
  try {
    const cap = traces.slice(0, 800);
    localStorage.setItem(LS_LOGS_KEY, JSON.stringify({ updatedAt: Date.now(), traces: cap }));
  } catch {
    /* quota / private mode */
  }
}

export default function LogsPage() {
  const [traces, setTraces] = useState<LLMCallTraceItem[]>(() => loadLocalSnapshot());
  const [errors, setErrors] = useState<unknown[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [live, setLive] = useState(true);
  const [levelFilter, setLevelFilter] = useState<"all" | LogLevel>("all");
  const mounted = useRef(true);

  const fetchOnce = useCallback(async (opts?: { quiet?: boolean }) => {
    if (!opts?.quiet) setRefreshing(true);
    try {
      const [t, e] = await Promise.all([
        api.listLLMCalls(FETCH_LIMIT).catch(() => [] as LLMCallTraceItem[]),
        api.listScenarioErrors(100).catch(() => [] as unknown[]),
      ]);
      if (!mounted.current) return;
      const merged = mergeByIdPreferNewer(t, loadLocalSnapshot());
      setTraces(merged);
      saveLocalSnapshot(merged);
      setErrors(e);
    } finally {
      if (!opts?.quiet) setRefreshing(false);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void fetchOnce();
    return () => {
      mounted.current = false;
    };
  }, [fetchOnce]);

  useEffect(() => {
    if (!live) return;
    const id = window.setInterval(() => { void fetchOnce({ quiet: true }); }, POLL_MS);
    return () => window.clearInterval(id);
  }, [live, fetchOnce]);

  const filteredTraces = useMemo(() => {
    if (levelFilter === "all") return traces;
    return traces.filter((t) => traceLogLevel(t) === levelFilter);
  }, [traces, levelFilter]);

  const totalTokens = traces.reduce((s, t) => s + (t.total_tokens ?? 0), 0);
  const avgLatency = traces.length > 0 ? Math.round(traces.reduce((s, t) => s + t.latency_ms, 0) / traces.length) : 0;
  const errorCount = traces.filter((t) => !isTraceSuccessStatus(t.status)).length;
  const warnCount = traces.filter((t) => isTraceSuccessStatus(t.status) && t.fallback_used).length;

  if (loading && traces.length === 0) {
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin text-emerald-500" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="mb-6 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold flex items-center gap-2">
            <ScrollText className="w-5 h-5 text-emerald-500" />
            日志
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-2xl leading-relaxed">
            <span className="text-foreground/90">数据来源：服务端数据库中的 LLM 调用审计表，每次推理写入一条，可按时间与项目回看。</span>
            本页会将最近 N 条合并写入浏览器本地缓存，刷新后仍可快速看到上次拉取结果；开启「自动刷新」后与数据库保持轮询同步。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            type="button"
            variant={live ? "default" : "outline"}
            size="sm"
            className={live ? "bg-emerald-600 hover:bg-emerald-700" : ""}
            onClick={() => setLive((v) => !v)}
          >
            {live ? <><Pause className="w-3.5 h-3.5 mr-1.5" /> 自动刷新 · {POLL_MS / 1000}s</> : <><Play className="w-3.5 h-3.5 mr-1.5" /> 已暂停</>}
          </Button>
          <Button type="button" variant="outline" size="sm" disabled={refreshing} onClick={() => void fetchOnce()}>
            <RefreshCw className={cn("w-3.5 h-3.5 mr-1.5", refreshing && "animate-spin")} />
            立即刷新
          </Button>
          <Select value={levelFilter} onValueChange={(v) => setLevelFilter(v as typeof levelFilter)}>
            <SelectTrigger className="w-[140px] h-9 text-xs">
              <SelectValue placeholder="等级" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部等级</SelectItem>
              <SelectItem value="info">INFO</SelectItem>
              <SelectItem value="warn">WARN</SelectItem>
              <SelectItem value="error">ERROR</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <StatCard icon={Database} label="记录条数（已过滤 / 总计）" value={`${filteredTraces.length} / ${traces.length}`} />
        <StatCard icon={Info} label="平均延迟" value={`${avgLatency}ms`} />
        <StatCard icon={ScrollText} label="总 Token" value={totalTokens > 1000 ? `${(totalTokens / 1000).toFixed(1)}k` : String(totalTokens)} />
        <StatCard
          icon={OctagonX}
          label="错误 / 降级"
          value={`${errorCount} / ${warnCount}`}
          color={errorCount > 0 ? "text-destructive" : warnCount > 0 ? "text-amber-500" : undefined}
        />
      </div>

      <Tabs defaultValue="traces">
        <TabsList className="mb-4">
          <TabsTrigger value="traces">LLM 调用 ({filteredTraces.length})</TabsTrigger>
          <TabsTrigger value="errors">场景错误 ({errors.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="traces">
          <ScrollArea className="h-[calc(100dvh-340px)] min-h-[420px]">
            <div className="space-y-2 pr-2">
              {filteredTraces.map((t) => {
                const lvl = traceLogLevel(t);
                return (
                  <Card key={t.id} className={cn(lvl === "error" && "border-destructive/35")}>
                    <CardContent className="p-3 flex items-start gap-3">
                      <LogLevelStripe level={lvl} />
                      <div className="flex-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2 mb-0.5">
                          <LogLevelBadge level={lvl} />
                          <Badge variant="outline" className="text-[9px] font-mono">{t.task_type}</Badge>
                          <Badge variant="secondary" className="text-[9px]">{t.mode}</Badge>
                          {t.provider_code && <span className="text-[10px] text-muted-foreground font-mono">{t.provider_code}</span>}
                          {t.model_code && <span className="text-[10px] text-muted-foreground font-mono">{t.model_code}</span>}
                        </div>
                        <div className="flex flex-wrap items-center gap-3 text-[10px] text-muted-foreground font-mono">
                          <span>{t.latency_ms}ms</span>
                          {t.total_tokens != null && <span>{t.total_tokens} tok</span>}
                          {t.cache_hit && <Badge variant="outline" className="text-[8px] text-emerald-500 border-emerald-500/30">CACHE</Badge>}
                          {t.fallback_used && <Badge variant="outline" className="text-[8px] text-amber-500 border-amber-500/30">FALLBACK</Badge>}
                          <span className="ml-auto">{formatDate(t.created_at)}</span>
                        </div>
                        {t.error_message && (
                          <div className="text-[11px] text-destructive mt-2 whitespace-pre-wrap break-words">{t.error_message}</div>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
              {filteredTraces.length === 0 && (
                <p className="text-center text-muted-foreground py-12 text-sm">暂无符合条件的记录 · 可先跑一次图谱抽取或仿真后再查看</p>
              )}
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="errors">
          {errors.length === 0 ? (
            <p className="text-center text-muted-foreground py-10">暂无错误记录</p>
          ) : (
            <ScrollArea className="h-[calc(100dvh-340px)] min-h-[320px]">
              <div className="space-y-2 pr-2">
                {errors.map((e, i) => (
                  <Card key={i} className="border-destructive/25">
                    <CardContent className="p-3 text-xs font-mono whitespace-pre-wrap break-words">{JSON.stringify(e, null, 2)}</CardContent>
                  </Card>
                ))}
              </div>
            </ScrollArea>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}

function LogLevelStripe({ level }: { level: LogLevel }) {
  const cls =
    level === "error" ? "bg-destructive" : level === "warn" ? "bg-amber-500" : "bg-emerald-500/90";
  return <div className={cn("w-1.5 h-10 rounded-full shrink-0 mt-0.5", cls)} />;
}

function LogLevelBadge({ level }: { level: LogLevel }) {
  if (level === "error") {
    return (
      <Badge variant="destructive" className="text-[9px] font-mono px-1.5">
        ERROR
      </Badge>
    );
  }
  if (level === "warn") {
    return (
      <Badge className="text-[9px] font-mono px-1.5 bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/30">
        WARN
      </Badge>
    );
  }
  return (
    <Badge variant="secondary" className="text-[9px] font-mono px-1.5 border-border">
      INFO
    </Badge>
  );
}

function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: typeof Info;
  label: string;
  value: string;
  color?: string;
}) {
  return (
    <Card>
      <CardContent className="p-3 flex items-center gap-3">
        <Icon className="w-4 h-4 text-muted-foreground shrink-0" />
        <div className="min-w-0">
          <div className={cn("text-lg font-semibold font-mono truncate", color || "")}>{value}</div>
          <div className="text-[10px] text-muted-foreground leading-snug">{label}</div>
        </div>
      </CardContent>
    </Card>
  );
}
