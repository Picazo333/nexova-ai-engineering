import { readFileSync } from "node:fs";
import path from "node:path";

import Ajv from "ajv";
import addFormats from "ajv-formats";

import {
  beginTelemetrySession,
  flushTelemetry,
  resetTelemetryForTests,
  track,
} from "@/lib/telemetry";

const FIXTURES_DIR = path.resolve(__dirname, "../../../docs/telemetry/examples/valid");
const SCHEMA = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../docs/telemetry/event-schemas.json"), "utf8"),
) as object;
const ajv = new Ajv({ allErrors: true, strict: false });
addFormats(ajv);
const validate = ajv.compile(SCHEMA);

const EVENT_NAMES = [
  "inbound_order_created",
  "outbound_order_created",
  "stock_threshold_triggered",
  "direct_stock_edit_rejected",
  "kit_cost_variance_detected",
  "login_failed",
  "login_succeeded",
  "session_expired",
  "credential_rejected",
  "password_reset_requested",
  "api_latency_recorded",
  "page_load_recorded",
  "frontend_exception_recorded",
  "api_response_failed",
  "section_viewed",
  "flow_abandoned",
  "order_validation_failed",
  "asset_created",
  "catalogue_gap_recorded",
  "web_vital_recorded",
];

const memory = new Map<string, string>();
Object.defineProperty(global, "sessionStorage", {
  value: {
    getItem: (k: string) => memory.get(k) ?? null,
    setItem: (k: string, v: string) => memory.set(k, v),
    removeItem: (k: string) => memory.delete(k),
  },
  configurable: true,
});

process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT = "https://example.invalid/telemetry/events";

type SentBatch = { events: Array<{ event_type: string; properties: Record<string, unknown> }> };

describe("N45 TelemetryService fail-closed sealProperties (20 positive + 13 negative)", () => {
  let calls: SentBatch[] = [];
  const origFetch = global.fetch;

  beforeEach(() => {
    calls = [];
    memory.clear();
    resetTelemetryForTests();
    beginTelemetrySession("e0f6be91-9430-4f26-a02c-c810c4f6978e");
    global.fetch = (async (_url: unknown, opt?: RequestInit) => {
      calls.push(JSON.parse(String(opt?.body ?? "{}")) as SentBatch);
      return { ok: true, status: 200 } as Response;
    }) as typeof fetch;
  });

  afterAll(() => {
    global.fetch = origFetch;
    resetTelemetryForTests();
  });

  const fixtures = EVENT_NAMES.map((name) =>
    JSON.parse(readFileSync(path.join(FIXTURES_DIR, `${name}.json`), "utf8")) as {
      event_type: string;
      properties: Record<string, unknown>;
    },
  );
  const fixturesMap = Object.fromEntries(fixtures.map((f) => [f.event_type, f.properties]));

  test("preserves all 20 canonical catalogue events and passes JSON Schema", async () => {
    for (const fx of fixtures) {
      track(fx.event_type, fx.properties);
    }
    await flushTelemetry();
    const sent = calls.flatMap((b) => b.events);
    expect(sent).toHaveLength(20);
    for (let i = 0; i < fixtures.length; i += 1) {
      expect(sent[i].event_type).toBe(fixtures[i].event_type);
      expect(sent[i].properties).toEqual(fixtures[i].properties);
      expect(validate(sent[i])).toBe(true);
    }
  });

  test("omits optional undefined keys cleanly", async () => {
    track("inbound_order_created", { ...fixturesMap.inbound_order_created, supplier: undefined });
    await flushTelemetry();
    const sent = calls.flatMap((b) => b.events);
    expect(sent).toHaveLength(1);
    expect("supplier" in sent[0].properties).toBe(false);
  });

  test("blocks all 12 leak/malformed negative cases and freezes queued snapshot against mutation", async () => {
    let getterCalls = 0;
    const cases: Array<[string, () => Record<string, unknown>, string, ((p: Record<string, unknown>) => void)?]> = [
      ["top_email", () => ({ failure_code: "invalid_credentials", email: "qa@example.invalid" }), "login_failed"],
      ["nested_unknown", () => ({ failure_code: "invalid_credentials", nested: { email: "qa@example.invalid" } }), "login_failed"],
      ["case_password", () => ({ failure_code: "invalid_credentials", Password: "SYNTHETIC" }), "login_failed"],
      ["nested_known", () => ({ failure_code: { email: "qa@example.invalid" } }), "login_failed"],
      ["array_known", () => ({ failure_code: ["qa@example.invalid"] }), "login_failed"],
      ["unknown_key_scalar", () => ({ failure_code: "invalid_credentials", unknown: "SYNTHETIC" }), "login_failed"],
      ["unknown_event", () => ({ failure_code: "invalid_credentials" }), "made_up_event"],
      ["missing_required", () => ({}), "login_failed"],
      ["null_known", () => ({ failure_code: null }), "login_failed"],
      ["nonfinite_known", () => ({ ...fixturesMap.api_latency_recorded, duration_ms: Number.POSITIVE_INFINITY }), "api_latency_recorded"],
      [
        "mutate_after_queue",
        () => ({ failure_code: "invalid_credentials" }),
        "login_failed",
        (p) => {
          p.failure_code = "qa@example.invalid";
          p.Password = "SYNTHETIC";
        },
      ],
      [
        "hidden_data_property",
        () => Object.defineProperty({ failure_code: "invalid_credentials" }, "failure_code", { value: "SYNTHETIC", enumerable: false }),
        "login_failed",
      ],
      [
        "getter",
        () =>
          Object.defineProperty({}, "failure_code", {
            enumerable: true,
            get() {
              getterCalls += 1;
              return "invalid_credentials";
            },
          }),
        "login_failed",
      ],
    ];

    for (const [name, mk, eventType, mutate] of cases) {
      calls = [];
      resetTelemetryForTests();
      beginTelemetrySession("e0f6be91-9430-4f26-a02c-c810c4f6978e");
      const props = mk();
      const prevGetters = getterCalls;
      track(eventType, props);
      if (mutate) mutate(props);
      await flushTelemetry();
      const sent = calls.flatMap((b) => b.events);
      const serialized = JSON.stringify(sent);
      expect(serialized).not.toContain("qa@example.invalid");
      expect(serialized).not.toContain("SYNTHETIC");
      if (name === "mutate_after_queue") {
        expect(sent).toHaveLength(1);
      } else {
        expect(sent).toHaveLength(0);
        expect(getterCalls - prevGetters).toBe(0);
      }
    }
  });
});
