/// docs/web/vite.config.md
import { defineConfig } from "vite";
import { themeCheck } from "../../UiWork/src/theme/vite";

const here = import.meta.dirname;
const uiwork = here + "/../../UiWork/src";
const assets = here + "/../src/workflow/assets";
const output = here + "/../src/workflow/webui/static";

export default defineConfig({
  plugins: [themeCheck(/themes\.json$/)],
  resolve: {
    alias: { "@uiwork": uiwork, "@assets": assets },
    dedupe: ["react", "react-dom"],
  },
  oxc: { jsx: { runtime: "automatic" } },
  server: { port: 5173, strictPort: true, fs: { allow: [here + "/..", uiwork] } },
  build: { outDir: output, emptyOutDir: true },
});
