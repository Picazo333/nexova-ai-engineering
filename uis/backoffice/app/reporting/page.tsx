import type { Metadata } from "next";

import { PerformanceScreen } from "@/components/reporting/PerformanceScreen";
import { fetchPerformance, mondayError, type PerformanceReport } from "@/lib/reporting";

export const metadata: Metadata = {
  title: "Informe semanal de oficina y programa · Nexova",
  description:
    "Material Cost per Office/Programme, Kits Delivered, Shortage Frequency y Cost Variance Frequency por oficina y programa. La semana empieza en lunes.",
  robots: { index: false, follow: false },
};

export const dynamic = "force-dynamic";

type Search = { week_start?: string | string[] };

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const params = await searchParams;
  const raw = Array.isArray(params.week_start) ? params.week_start[0] : params.week_start ?? "";
  const week = raw.trim();
  let report: PerformanceReport | null = null;
  let error = "";
  if (!mondayError(week)) {
    try {
      report = await fetchPerformance(week);
    } catch (caught) {
      error = caught instanceof Error ? caught.message : "No se pudo leer el informe.";
    }
  }
  return <PerformanceScreen initialWeek={week} initialReport={report} initialError={error} />;
}
