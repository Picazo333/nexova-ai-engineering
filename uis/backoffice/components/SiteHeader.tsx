"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";

import { TelemetryStatus } from "@/components/TelemetryStatus";
import { apiOrigin, portalUrl } from "@/lib/public-urls";
import { installTelemetryRuntime, trackSection } from "@/lib/telemetry";

const LINKS = [
  { href: "/", label: "Panel", match: (path: string) => path === "/" },
  {
    href: "/reporting",
    label: "Informe",
    match: (path: string) => path === "/reporting" || path.startsWith("/reporting/"),
  },
  {
    href: "/backoffice/inventory/products",
    label: "Inventario",
    match: (path: string) => path.startsWith("/backoffice/inventory"),
  },
  { href: "/login", label: "Entrar", match: (path: string) => path === "/login" },
];

export function SiteHeader() {
  const pathname = usePathname() || "/";
  const portal = portalUrl();
  const api = apiOrigin();
  useEffect(() => {
    installTelemetryRuntime();
  }, []);
  useEffect(() => {
    trackSection(pathname);
  }, [pathname]);
  return (
    <header className="site-header">
      <div className="wrap header-inner">
        <p className="product">Nexova · panel interno</p>
        <nav className="nav" aria-label="Secciones">
          {LINKS.map((link) => {
            const current = link.match(pathname);
            return (
              <a key={link.href} href={link.href} aria-current={current ? "page" : undefined}>
                {link.label}
              </a>
            );
          })}
          <a href={portal}>Portal</a>
          <a href={`${api}/incidencias`}>Gestor en la API</a>
        </nav>
        <TelemetryStatus />
      </div>
    </header>
  );
}
