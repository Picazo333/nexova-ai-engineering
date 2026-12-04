import {
  beginReport,
  failReport,
  formatMaterialCost,
  initialReportView,
  mondayError,
  periodLabel,
  settleReport,
  share,
  weekReading,
  type PerformanceReport,
} from "@/lib/reporting";

const WEEK: PerformanceReport = {
  week_start: "2026-11-09",
  entries: [
    {
      office: "valencia",
      programme_id: "b2b-sales",
      total_material_cost: 1240.5,
      kits_delivered_count: 18,
      shortage_events_count: 1,
      cost_variance_events_count: 0,
      currency: "EUR",
    },
    {
      office: "miami",
      programme_id: "b2b-sales",
      total_material_cost: 50,
      kits_delivered_count: 1,
      shortage_events_count: 3,
      cost_variance_events_count: 0,
      currency: "USD",
    },
  ],
};

describe("informe semanal", () => {
  test("un lunes vacío es válido y un miércoles no", () => {
    expect(mondayError("")).toBe("");
    expect(mondayError("2026-11-09")).toBe("");
    expect(mondayError("2026-11-11")).toMatch(/lunes/);
    expect(mondayError("13-11-2026")).toMatch(/AAAA-MM-DD/);
  });

  test("el periodo nombra el lunes y el domingo", () => {
    expect(periodLabel("2026-11-09")).toBe("Semana del 9 de noviembre de 2026 al 15 de noviembre de 2026");
  });

  test("el coste conserva dos decimales y la moneda", () => {
    expect(formatMaterialCost(1240.5, "EUR")).toBe("1240,50 EUR");
  });

  test("la carga conserva el informe y el fallo no lo borra", () => {
    const ready = settleReport(beginReport(initialReportView(), ""), WEEK);
    expect(ready.phase).toBe("ready");
    const loading = beginReport(ready, "2026-11-09");
    expect(loading.phase).toBe("loading");
    expect(loading.report?.entries).toHaveLength(2);
    const failed = failReport(loading, "No hay conexión con el informe. La semana elegida se conserva.");
    expect(failed.phase).toBe("error");
    expect(failed.report?.entries).toHaveLength(2);
    expect(failed.week).toBe("2026-11-09");
  });

  test("una semana sin filas queda vacía", () => {
    const view = settleReport(initialReportView(), { week_start: "2020-01-06", entries: [] });
    expect(view.phase).toBe("empty");
  });

  test("la lectura no suma EUR con USD", () => {
    const reading = weekReading(WEEK.entries);
    expect(reading.shortage).toContain("Miami");
    expect(reading.shortage).toContain("3");
    expect(reading.costs).toEqual([
      "1240,50 EUR en Valencia, programa b2b-sales.",
      "50,00 USD en Miami, programa b2b-sales.",
    ]);
    expect(share(50, 1240.5)).toBeCloseTo(50 / 1240.5);
    expect(share(0, 10)).toBe(0);
  });
});
