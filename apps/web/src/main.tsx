import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "@/lib/query-client";
import App from "./App";
import { ThemeProvider } from "@/components/theme/ThemeProvider";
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
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <App />
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>,
);
