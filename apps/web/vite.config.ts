import path from "path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/**
 * 使用经典 PostCSS + Tailwind 3.4。
 * 端口 3001，默认代理 /api/v1 到本机后端；可用 VITE_API_PROXY_TARGET 覆盖。
 */
const apiProxyTarget = process.env.VITE_API_PROXY_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    host: "0.0.0.0",
    port: 3001,
    strictPort: false,
    proxy: {
      "/api/v1": {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          const normalized = id.replaceAll("\\", "/");
          if (!normalized.includes("/node_modules/")) return undefined;
          if (
            normalized.includes("/cytoscape-cose-bilkent/") ||
            normalized.includes("/cose-base/") ||
            normalized.includes("/layout-base/")
          ) {
            return "graph-layout-vendor";
          }
          if (normalized.includes("/cytoscape/")) return "graph-vendor";
          if (normalized.includes("/@radix-ui/")) return "radix-vendor";
          if (
            normalized.includes("/react/") ||
            normalized.includes("/react-dom/") ||
            normalized.includes("/react-router") ||
            normalized.includes("/@tanstack/react-query/")
          ) {
            return "react-vendor";
          }
          if (
            normalized.includes("/react-markdown/") ||
            normalized.includes("/remark-") ||
            normalized.includes("/rehype-") ||
            normalized.includes("/mermaid/")
          ) {
            return "markdown-vendor";
          }
          if (normalized.includes("/recharts/")) return "charts-vendor";
          if (normalized.includes("/lucide-react/")) return "icons-vendor";
          return undefined;
        },
      },
    },
  },
});
