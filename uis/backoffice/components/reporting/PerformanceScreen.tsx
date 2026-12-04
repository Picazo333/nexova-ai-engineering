"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { EmptyState, ErrorBanner, LoadingState } from "@/components/AsyncStatus";
import {
  KPI_FIELDS,
  beginReport,
  failReport,
  fetchPerformance,
  formatCount,
  formatMaterialCost,
  initialReportView,
  maxByCurrency,
  maxCount,
  mondayError,
  officeLabel,
  periodLabel,
  programmeLabel,
  settleReport,
  share,
  weekReading,
  type KpiField,
  type PerformanceEntry,
  type PerformanceReport,
  type ReportView,
} from "@/lib/reporting";

type ScreenProps = {
  initialWeek?: string;
  initialReport?: PerformanceReport | null;
  initialError?: string;
};

function viewFromInitial(week: string, report: PerformanceReport | null, error: string): ReportView {
  if (mondayError(week)) return { phase: "ready", report: null, error: "", week: "" };
  if (error) return { phase: "error", report, error, week };
  if (!report) return initialReportView();
  const empty = report.week_start == null || report.entries.length === 0;
  return { phase: empty ? "empty" : "ready", report, error: "", week };
}

export function PerformanceScreen({ initialWeek = "", initialReport = null, initialError = "" }: ScreenProps) {
  const weekId = useId();
  const errorTitle = useId();
  const problem = mondayError(initialWeek);
  const [view, setView] = useState<ReportView>(() => viewFromInitial(initialWeek, initialReport, initialError));
  const [draft, setDraft] = useState(initialWeek);
  const [fieldError, setFieldError] = useState(problem);
  const [reload, setReload] = useState(0);
  const [armed, setArmed] = useState(false);

  useEffect(() => {
    if (!armed) return;
    const controller = new AbortController();
    let active = true;
    setView((current) => beginReport(current, current.week));
    fetchPerformance(view.week, controller.signal)
      .then((report) => {
        if (!active) return;
        setView((current) => settleReport(current, report));
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === "AbortError")) return;
        const message = error instanceof Error ? error.message : "No se pudo leer el informe.";
        setView((current) => failReport(current, message));
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [armed, view.week, reload]);

  function rememberWeek(week: string) {
    const params = new URLSearchParams(window.location.search);
    if (week) params.set("week_start", week);
    else params.delete("week_start");
    const query = params.toString();
    window.history.replaceState(null, "", query ? `/reporting?${query}` : "/reporting");
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = mondayError(draft);
    setFieldError(problem);
    if (problem) return;
    const next = draft.trim();
    rememberWeek(next);
    setArmed(true);
    if (next === view.week) {
      setReload((value) => value + 1);
      return;
    }
    setView((current) => ({ ...current, week: next }));
  }

  const report = view.report;
  const entries = report?.entries ?? [];
  const showTable = entries.length > 0;
  const reading = weekReading(entries);
  const costMax = maxByCurrency(entries);

  return (
    <main id="contenido" className="panel">
      <div className="wrap">
        <h1>Informe semanal de oficina y programa</h1>
        <p className="lead">
          Laura y Elena leen aquí el rendimiento de Valencia y Miami. Cada fila es una oficina, un programa y una
          semana. El euro y el dólar no se suman.
        </p>
        <form className="report-form" onSubmit={onSubmit}>
          <div className="field">
            <label htmlFor={weekId}>Semana (lunes)</label>
            <input
              id={weekId}
              name="week_start"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              placeholder="AAAA-MM-DD"
              value={draft}
              aria-invalid={fieldError ? "true" : undefined}
              aria-describedby={fieldError ? `${weekId}-error` : `${weekId}-hint`}
              onChange={(event) => {
                setDraft(event.target.value);
                if (fieldError) setFieldError("");
              }}
            />
            <p id={`${weekId}-hint`} className="note">
              Déjalo vacío para ver la última semana calculada. El lunes es el <span className="mono">week_start</span>.
            </p>
            {fieldError ? (
              <p id={`${weekId}-error`} className="field-error" role="alert">
                {fieldError}
              </p>
            ) : null}
          </div>
          <p className="actions">
            <button type="submit" disabled={view.phase === "loading"}>
              Ver la semana
            </button>
          </p>
        </form>

        <section aria-busy={view.phase === "loading"} aria-labelledby={errorTitle}>
          <h2 id={errorTitle} className="visually-hidden">
            Estado del informe
          </h2>
          {view.phase === "loading" && !showTable ? <LoadingState label="Cargando el informe de la semana." /> : null}
          {view.phase === "loading" && showTable ? (
            <p className="note" role="status">
              Actualizando el informe. Las cifras anteriores siguen a la vista.
            </p>
          ) : null}
          {view.phase === "error" ? (
            <ErrorBanner
              title="No se pudo leer el informe"
              message={view.error}
              onRetry={() => {
                setArmed(true);
                setReload((value) => value + 1);
              }}
              retryLabel="Reintentar esta semana"
            />
          ) : null}
          {view.phase === "empty" ? (
            <EmptyState
              title="Esta semana no tiene cifras"
              message="No hay filas para el lunes pedido. Escribe otro lunes, o deja el campo vacío y pulsa Ver la semana para abrir la última semana calculada."
              href={`#${weekId}`}
              action="Elegir otra semana"
            />
          ) : null}
        </section>

        {showTable && report ? (
          <>
            <p className="period">
              <strong>{periodLabel(report.week_start)}</strong>
              {report.week_start ? (
                <>
                  {" "}
                  <span className="mono">week_start {report.week_start}</span>
                </>
              ) : null}
            </p>
            <aside className="reading">
              <h2>Qué mirar esta semana</h2>
              <p>
                <strong>Shortage Frequency</strong> más alta: {reading.shortage}
              </p>
              <p>
                <strong>Material Cost per Office/Programme</strong> más alto, sin mezclar monedas:
              </p>
              <ul>
                {reading.costs.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </aside>
            <div className="table-scroll" tabIndex={0} aria-label="Tabla del informe semanal. Desplaza en horizontal si no cabe.">
              <table>
                <caption>
                  Material Cost per Office/Programme, Kits Delivered, Shortage Frequency y Cost Variance Frequency
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Oficina</th>
                    <th scope="col">Programa</th>
                    <th scope="col">Moneda</th>
                    {KPI_FIELDS.map((kpi) => (
                      <th key={kpi.field} scope="col">
                        {kpi.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {entries.map((entry) => (
                    <tr key={`${entry.office}-${entry.programme_id}-${entry.currency}`}>
                      <th scope="row">{officeLabel(entry.office)}</th>
                      <td>{programmeLabel(entry.programme_id)}</td>
                      <td>{entry.currency}</td>
                      <td>{formatMaterialCost(entry.total_material_cost, entry.currency)}</td>
                      <td>{formatCount(entry.kits_delivered_count)}</td>
                      <td>{formatCount(entry.shortage_events_count)}</td>
                      <td>{formatCount(entry.cost_variance_events_count)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {KPI_FIELDS.map((kpi) => (
              <section key={kpi.field} className="kpi-block" aria-labelledby={`kpi-${kpi.field}`}>
                <h2 id={`kpi-${kpi.field}`}>{kpi.name}</h2>
                <p className="note">{kpi.reading}</p>
                <ul className="kpi-list">
                  {entries.map((entry) => (
                    <li key={`${kpi.field}-${entry.office}-${entry.programme_id}`}>
                      <p>
                        <span>
                          {officeLabel(entry.office)} · {programmeLabel(entry.programme_id)}
                        </span>
                        <strong>{kpiValue(entry, kpi.field)}</strong>
                      </p>
                      <span className="kpi-track" aria-hidden="true">
                        <span className="kpi-fill" style={{ ["--share" as string]: String(barShare(entry, kpi.field, costMax, entries)) }} />
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </>
        ) : null}
      </div>
    </main>
  );
}

function kpiValue(entry: PerformanceEntry, field: KpiField): string {
  if (field === "total_material_cost") return formatMaterialCost(entry.total_material_cost, entry.currency);
  return formatCount(entry[field]);
}

function barShare(
  entry: PerformanceEntry,
  field: KpiField,
  costMax: Record<string, number>,
  entries: PerformanceEntry[],
): number {
  if (field === "total_material_cost") return share(entry.total_material_cost, costMax[entry.currency] ?? 0);
  return share(entry[field], maxCount(entries, field));
}
