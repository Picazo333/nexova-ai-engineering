"use client";

import styles from "./PerformanceScreen.module.css";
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
    <main id="contenido" className={`panel ${styles.report}`}>
      <div className="wrap">
        <p className={styles.eyebrow}>Nexova · Operaciones</p>
        <h1>Informe semanal de oficina y programa</h1>
        <p className="lead">
          Compara costes, entregas y faltantes por programa. Los importes se muestran por separado en euros y dólares.
        </p>
        <form className="report-form" onSubmit={onSubmit}>
          <div className="field">
            <label htmlFor={weekId}>Semana (lunes)</label>
            <input
              id={weekId}
              name="week_start"
              type="text"
              inputMode="text"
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
              Usa AAAA-MM-DD o deja el campo vacío para ver la última semana disponible.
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
                  <span className={styles.date}>{report.week_start}</span>
                </>
              ) : null}
            </p>
            <aside className="reading">
              <h2>Qué mirar esta semana</h2>
              <p>
                <strong>Mayor frecuencia de faltantes</strong><br />{reading.shortage}
              </p>
              <p>
                <strong>Mayor coste de materiales por moneda</strong>
              </p>
              <ul>
                {reading.costs.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </aside>
            <div className="table-scroll">
              <table role="table">
                <caption>Resultados por oficina y programa</caption>
                <thead role="rowgroup">
                  <tr role="row">
                    <th role="columnheader" scope="col">Oficina</th>
                    <th role="columnheader" scope="col">Programa</th>
                    <th role="columnheader" scope="col">Moneda</th>
                    {KPI_FIELDS.map((kpi) => (
                      <th role="columnheader" key={kpi.field} scope="col">
                        {kpi.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {entries.map((entry) => (
                    <tr role="row" key={`${entry.office}-${entry.programme_id}-${entry.currency}`}>
                      <th role="rowheader" scope="row">{officeLabel(entry.office)}</th>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Programa</span><span>{programmeLabel(entry.programme_id)}</span></td>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Moneda</span><span>{entry.currency}</span></td>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Materiales</span><span>{formatMaterialCost(entry.total_material_cost, entry.currency)}</span></td>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Kits entregados</span><span>{formatCount(entry.kits_delivered_count)}</span></td>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Faltantes</span><span>{formatCount(entry.shortage_events_count)}</span></td>
                      <td role="cell"><span className={styles.key} aria-hidden="true">Variaciones de coste</span><span>{formatCount(entry.cost_variance_events_count)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className={styles.charts}>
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
            </div>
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
