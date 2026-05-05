import path from "path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/**
 * 与外部 silicon-sandbox-ui 一致：使用经典 PostCSS + Tailwind 3.4。
 * 保留本地特有：端口 3001、proxy 指向 218.199.1.231:8000、manualChunks 拆分。
 */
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
        target: "http://218.199.1.231:8000",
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
