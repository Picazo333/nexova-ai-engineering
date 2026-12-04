import { inventoryApiBase } from "@/lib/http";

export const KPI_FIELDS = [
  {
    field: "total_material_cost",
    name: "Material Cost per Office/Programme",
    reading: "Suma del coste de las entradas de la semana, en la moneda de la oficina.",
  },
  {
    field: "kits_delivered_count",
    name: "Kits Delivered",
    reading: "Número de salidas de kit. La cantidad de unidades de cada salida no se suma.",
  },
  {
    field: "shortage_events_count",
    name: "Shortage Frequency",
    reading: "Veces que el stock cruzó el mínimo.",
  },
  {
    field: "cost_variance_events_count",
    name: "Cost Variance Frequency",
    reading: "Veces que el coste del proveedor se apartó del histórico. No entra en el coste de material.",
  },
] as const;

export type KpiField = (typeof KPI_FIELDS)[number]["field"];

export type PerformanceEntry = {
  office: string;
  programme_id: string;
  total_material_cost: number;
  kits_delivered_count: number;
  shortage_events_count: number;
  cost_variance_events_count: number;
  currency: string;
};

export type PerformanceReport = {
  week_start: string | null;
  entries: PerformanceEntry[];
};

export type ReportPhase = "loading" | "ready" | "empty" | "error";

export type ReportView = {
  phase: ReportPhase;
  report: PerformanceReport | null;
  error: string;
  week: string;
};

const EMPTY_REPORT: PerformanceReport = { week_start: null, entries: [] };

export function initialReportView(): ReportView {
  return { phase: "loading", report: null, error: "", week: "" };
}

export function beginReport(current: ReportView, week: string): ReportView {
  return { phase: "loading", report: current.report, error: "", week };
}

export function settleReport(current: ReportView, report: PerformanceReport): ReportView {
  const empty = report.week_start == null || report.entries.length === 0;
  return { phase: empty ? "empty" : "ready", report, error: "", week: current.week };
}

export function failReport(current: ReportView, error: string): ReportView {
  const kept = current.report && current.report.entries.length > 0 ? current.report : current.report;
  return { phase: "error", report: kept, error, week: current.week };
}

export function mondayError(value: string): string {
  const text = value.trim();
  if (!text) return "";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (!match) return "La semana empieza en lunes, con formato AAAA-MM-DD.";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) {
    return "Esa fecha no existe.";
  }
  if (date.getUTCDay() !== 1) return "Esa fecha no es lunes. El informe agrupa por semana que empieza en lunes.";
  return "";
}

const MONTHS = [
  "enero",
  "febrero",
  "marzo",
  "abril",
  "mayo",
  "junio",
  "julio",
  "agosto",
  "septiembre",
  "octubre",
  "noviembre",
  "diciembre",
];

export function periodLabel(weekStart: string | null): string {
  if (!weekStart || mondayError(weekStart)) return "Semana sin lunes calculado";
  const [year, month, day] = weekStart.split("-").map(Number);
  const start = new Date(Date.UTC(year, month - 1, day));
  const end = new Date(start.getTime() + 6 * 24 * 60 * 60 * 1000);
  return `Semana del ${start.getUTCDate()} de ${MONTHS[start.getUTCMonth()]} de ${start.getUTCFullYear()} al ${end.getUTCDate()} de ${MONTHS[end.getUTCMonth()]} de ${end.getUTCFullYear()}`;
}

export function officeLabel(office: string): string {
  if (office === "valencia") return "Valencia";
  if (office === "miami") return "Miami";
  return office;
}

export function programmeLabel(programmeId: string): string {
  if (programmeId === "unassigned") return "unassigned (sin programa asignado)";
  return programmeId;
}

export function formatMaterialCost(value: number, currency: string): string {
  const formatted = new Intl.NumberFormat("es-ES", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
  return `${formatted} ${currency}`;
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0 }).format(value);
}

export function share(value: number, max: number): number {
  if (!Number.isFinite(value) || !Number.isFinite(max) || max <= 0 || value <= 0) return 0;
  return Math.min(1, value / max);
}

export function maxByCurrency(entries: PerformanceEntry[]): Record<string, number> {
  const maxes: Record<string, number> = {};
  for (const entry of entries) {
    const current = maxes[entry.currency] ?? 0;
    if (entry.total_material_cost > current) maxes[entry.currency] = entry.total_material_cost;
  }
  return maxes;
}

export function maxCount(entries: PerformanceEntry[], field: Exclude<KpiField, "total_material_cost">): number {
  let max = 0;
  for (const entry of entries) {
    if (entry[field] > max) max = entry[field];
  }
  return max;
}

export type WeekReading = {
  shortage: string;
  costs: string[];
};

export function weekReading(entries: PerformanceEntry[]): WeekReading {
  if (entries.length === 0) {
    return { shortage: "No hay filas que leer.", costs: [] };
  }
  const shortage = [...entries].sort((a, b) => {
    if (b.shortage_events_count !== a.shortage_events_count) {
      return b.shortage_events_count - a.shortage_events_count;
    }
    return `${a.office}${a.programme_id}`.localeCompare(`${b.office}${b.programme_id}`);
  })[0];
  const byCurrency = new Map<string, PerformanceEntry>();
  for (const entry of entries) {
    const current = byCurrency.get(entry.currency);
    if (!current || entry.total_material_cost > current.total_material_cost) {
      byCurrency.set(entry.currency, entry);
    }
  }
  const costs = [...byCurrency.values()]
    .sort((a, b) => a.currency.localeCompare(b.currency))
    .map(
      (entry) =>
        `${formatMaterialCost(entry.total_material_cost, entry.currency)} en ${officeLabel(entry.office)}, programa ${programmeLabel(entry.programme_id)}.`,
    );
  return {
    shortage: `${officeLabel(shortage.office)}, programa ${programmeLabel(shortage.programme_id)}: ${formatCount(shortage.shortage_events_count)}.`,
    costs,
  };
}

export function reportPath(week: string): string {
  const text = week.trim();
  if (!text) return "/reporting/weekly-office-program-performance";
  return `/reporting/weekly-office-program-performance?week_start=${encodeURIComponent(text)}`;
}

function detailOf(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) return detail.trim();
  }
  if (status === 0) return "No hay conexión con el informe. La semana elegida se conserva.";
  return `El informe respondió ${status} sin un mensaje legible.`;
}

export function isPerformanceReport(value: unknown): value is PerformanceReport {
  if (!value || typeof value !== "object") return false;
  const record = value as { week_start?: unknown; entries?: unknown };
  if (record.week_start !== null && typeof record.week_start !== "string") return false;
  if (!Array.isArray(record.entries)) return false;
  return record.entries.every((entry) => {
    if (!entry || typeof entry !== "object") return false;
    const row = entry as PerformanceEntry;
    return (
      typeof row.office === "string" &&
      typeof row.programme_id === "string" &&
      typeof row.currency === "string" &&
      typeof row.total_material_cost === "number" &&
      typeof row.kits_delivered_count === "number" &&
      typeof row.shortage_events_count === "number" &&
      typeof row.cost_variance_events_count === "number"
    );
  });
}

export async function fetchPerformance(week: string, signal?: AbortSignal): Promise<PerformanceReport> {
  let response: Response;
  try {
    response = await fetch(`${inventoryApiBase()}${reportPath(week)}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new Error("No hay conexión con el informe. La semana elegida se conserva.");
  }
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text) as unknown;
    } catch {
      body = null;
    }
  }
  if (!response.ok) throw new Error(detailOf(body, response.status));
  if (!isPerformanceReport(body)) throw new Error("El informe no trae las cuatro cifras esperadas.");
  return body ?? EMPTY_REPORT;
}
