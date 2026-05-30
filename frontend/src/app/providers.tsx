"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ThemeProvider } from "@/components/theme-provider";
import { initBrowserTelemetry } from "@/lib/telemetry";

initBrowserTelemetry();

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  // Browser-side MSW bootstrap. Controlled by NEXT_PUBLIC_USE_MOCK.
  useEffect(() => {
    if (typeof window === "undefined") return;
    if (process.env.NEXT_PUBLIC_USE_MOCK !== "true") return;
    void import("@/mocks/browser").then(({ worker }) => {
      worker.start({ onUnhandledRequest: "bypass" });
    });
  }, []);

  return (
    <QueryClientProvider client={client}>
      <ThemeProvider>{children}</ThemeProvider>
    </QueryClientProvider>
  );
}
