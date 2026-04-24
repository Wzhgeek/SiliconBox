import { useId, useState } from "react";
import { Braces, Table2, Plus, Trash2, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

const JSON_EMPTY = "{}";
const MAX_KEYS_WARN = 64;

type Row = { id: string; key: string; value: string };

let rowId = 0;
function nextRowId() {
  rowId += 1;
  return `kvr-${rowId}`;
}

function tryParseObjectString(text: string): { ok: true; obj: Record<string, unknown> } | { ok: false; message: string } {
  const raw = (text ?? "").trim();
  const toParse = raw.length === 0 ? JSON_EMPTY : raw;
  try {
    const p = JSON.parse(toParse) as unknown;
    if (p === null || typeof p !== "object" || Array.isArray(p)) {
      return { ok: false, message: "根节点须为 JSON 对象 { … }，不能是数组或 null。" };
    }
    return { ok: true, obj: p as Record<string, unknown> };
  } catch (e) {
    return { ok: false, message: `无法解析为 JSON 对象：${String(e)}` };
  }
}

function valueToCellString(v: unknown): string {
  if (v === undefined) return "";
  if (v === null) return "null";
  if (typeof v === "string") return v;
  try {
    return JSON.stringify(v);
  } catch {
    return String(v);
  }
}

function parseCellToJsonValue(s: string): unknown {
  const t = s.trim();
  if (t === "") return "";
  try {
    return JSON.parse(t) as unknown;
  } catch {
    return t;
  }
}

function objectToRows(obj: Record<string, unknown>): Row[] {
  return Object.keys(obj)
    .sort((a, b) => a.localeCompare(b, "en"))
    .map((k) => ({
      id: k,
      key: k,
      value: valueToCellString(obj[k]),
    }));
}

function rowsToObject(rows: Row[]): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const r of rows) {
    const k = r.key.trim();
    if (!k) continue;
    out[k] = parseCellToJsonValue(r.value);
  }
  return out;
}

function buildEditorState(value: string): { rows: Row[]; formError: string | null } {
  const parsed = tryParseObjectString(value);
  if (!parsed.ok) {
    return { rows: [], formError: parsed.message };
  }
  return {
    rows: objectToRows(parsed.obj),
    formError: null,
  };
}

export type JsonKeyValueOrRawEditorProps = {
  id?: string;
  label: string;
  description?: string;
  value: string;
  onChange: (next: string) => void;
  rawMinRows?: number;
  className?: string;
};

/**
 * 双模式 JSON 对象编辑：键值对（易用） + 源码（自由）。
 */
export function JsonKeyValueOrRawEditor({
  id: baseId,
  label,
  description,
  value,
  onChange,
  rawMinRows = 10,
  className,
}: JsonKeyValueOrRawEditorProps) {
  const uid = useId();
  const initialState = buildEditorState(value);
  const [tab, setTab] = useState<"visual" | "raw">("visual");
  const [rows, setRows] = useState<Row[]>(initialState.rows);
  const [formError, setFormError] = useState<string | null>(initialState.formError);

  const addRow = () => {
    setRows((prev) => {
      const row: Row = { id: nextRowId(), key: "", value: "" };
      const next = [...prev, row];
      onChange(JSON.stringify(rowsToObject(next), null, 2));
      return next;
    });
  };

  const removeRow = (rid: string) => {
    setRows((prev) => {
      const next = prev.filter((r) => r.id !== rid);
      onChange(JSON.stringify(rowsToObject(next), null, 2));
      setFormError(null);
      return next;
    });
  };

  const handleTabChange = (v: string) => {
    if (v === "raw") {
      setTab("raw");
      return;
    }
    setTab("visual");
    const p = tryParseObjectString(value);
    if (p.ok) {
      setRows(objectToRows(p.obj));
      setFormError(null);
    } else {
      setFormError(p.message ?? "解析失败");
    }
  };

  const tooManyKeys = rows.length > MAX_KEYS_WARN;
  const rawId = baseId ? `${baseId}-raw` : undefined;
  const showVisualError = formError && tab === "visual";

  return (
    <div className={cn("space-y-2", className)}>
      <div>
        <Label className="text-sm">{label}</Label>
        {description ? (
          <p className="text-[11px] text-muted-foreground mt-0.5 leading-relaxed max-w-prose">
            {description}
          </p>
        ) : null}
      </div>

      <Tabs value={tab} onValueChange={handleTabChange} className="w-full">
        <TabsList className="grid w-full max-w-sm grid-cols-2 h-8 p-0.5 bg-muted/60 rounded-md border border-border/80">
          <TabsTrigger
            value="visual"
            className="text-xs gap-1.5 data-[state=active]:bg-emerald-500/15 data-[state=active]:text-emerald-700 dark:data-[state=active]:text-emerald-300"
          >
            <Table2 className="h-3.5 w-3.5 opacity-80" />
            键值
          </TabsTrigger>
          <TabsTrigger
            value="raw"
            className="text-xs gap-1.5 data-[state=active]:bg-emerald-500/15 data-[state=active]:text-emerald-700 dark:data-[state=active]:text-emerald-300"
          >
            <Braces className="h-3.5 w-3.5 opacity-80" />
            JSON
          </TabsTrigger>
        </TabsList>

        <TabsContent value="visual" className="mt-2 space-y-2 outline-none">
          {showVisualError && (
            <div className="flex items-start gap-2 rounded-md border border-amber-500/35 bg-amber-500/10 px-2.5 py-2 text-[11px] text-amber-900 dark:text-amber-100/95">
              <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>
                {formError}
                <span className="block mt-1 text-muted-foreground">请用「JSON」模式修正，或把根节点改成对象 {`{ }`}。</span>
              </span>
            </div>
          )}
          {tooManyKeys && (
            <p className="text-[10px] text-amber-700 dark:text-amber-200/90">
              键较多（&gt;{MAX_KEYS_WARN}），可改用「JSON」模式。
            </p>
          )}
          <div className="rounded-lg border border-border/90 bg-card/30 overflow-hidden">
            <div className="grid grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)_auto] gap-1.5 text-[10px] uppercase tracking-wide text-muted-foreground px-2.5 py-1.5 border-b border-border/80 bg-muted/20">
              <span>Key</span>
              <span>Value</span>
              <span className="sr-only">op</span>
            </div>
            <div className="max-h-56 overflow-y-auto p-1.5 space-y-1.5">
              {rows.length === 0 && !formError && (
                <p className="text-xs text-muted-foreground px-1 py-2 text-center">空对象。可添加键，或切到 JSON 粘贴整段配置。</p>
              )}
              {rows.map((r) => (
                <div
                  key={r.id}
                  className="grid grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)_auto] gap-1.5 items-start"
                >
                  <Input
                    className="h-8 text-xs font-mono border-emerald-500/20 focus-visible:ring-emerald-500/30"
                    placeholder="name"
                    value={r.key}
                    onChange={(e) => {
                      const nk = e.target.value;
                      setRows((prev) => {
                        const next = prev.map((x) => (x.id === r.id ? { ...x, key: nk } : x));
                        queueMicrotask(() => {
                          onChange(JSON.stringify(rowsToObject(next), null, 2));
                          setFormError(null);
                        });
                        return next;
                      });
                    }}
                  />
                  <Textarea
                    className="min-h-8 text-xs font-mono resize-y min-w-0 border-emerald-500/20 focus-visible:ring-emerald-500/30 py-1.5"
                    rows={2}
                    placeholder="true、数字、引号字符串或 { } 片段"
                    value={r.value}
                    onChange={(e) => {
                      const nv = e.target.value;
                      setRows((prev) => {
                        const next = prev.map((x) => (x.id === r.id ? { ...x, value: nv } : x));
                        queueMicrotask(() => {
                          onChange(JSON.stringify(rowsToObject(next), null, 2));
                          setFormError(null);
                        });
                        return next;
                      });
                    }}
                    spellCheck={false}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 shrink-0 text-muted-foreground hover:text-destructive"
                    onClick={() => removeRow(r.id)}
                    title="删除本行"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))}
            </div>
            <div className="px-1.5 pb-1.5">
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-7 text-xs w-full border-dashed"
                onClick={addRow}
              >
                <Plus className="h-3.5 w-3.5 mr-1" />
                添加键
              </Button>
            </div>
          </div>
          <p className="text-[10px] text-muted-foreground leading-snug">
            Value 支持布尔/数字/引号 JSON 或普通文字。深层嵌套建议用「JSON」用格式化后的源码编辑。
          </p>
        </TabsContent>

        <TabsContent value="raw" className="mt-2 space-y-2">
          <Textarea
            id={rawId ?? uid}
            className="font-mono text-xs min-h-0 leading-relaxed border-emerald-500/20 focus-visible:ring-emerald-500/30"
            rows={rawMinRows}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            spellCheck={false}
            placeholder="{}"
          />
          <p className="text-[10px] text-muted-foreground">完整对象 JSON。切到「键值」时会解析为表格行。</p>
        </TabsContent>
      </Tabs>
    </div>
  );
}
