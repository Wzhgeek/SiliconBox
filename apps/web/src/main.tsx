import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { queryClient } from "@/lib/query-client";
import App from "./App";
import { ThemeProvider } from "@/components/theme/ThemeProvider";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { ConfirmHost } from "@/lib/confirm";
import appFavicon from "./assets/logo/SS_logo.png";
import "./index.css";

{
  const link = document.querySelector<HTMLLinkElement>("link[rel~='icon']");
  if (link) {
    link.href = appFavicon;
    link.type = "image/png";
  } else {
    const el = document.createElement("link");
    el.rel = "icon";
    el.type = "image/png";
    el.href = appFavicon;
    document.head.appendChild(el);
  }
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <App />
          {/* 全局基础设施：toast / confirm。挂在 App 外以免随路由卸载 */}
          <Toaster position="top-right" richColors closeButton />
          <ConfirmHost />
        </ThemeProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  </StrictMode>,
);
