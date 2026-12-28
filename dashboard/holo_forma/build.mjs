// Produce an isolated build of Forma. The phone/site build and its env stay untouched.
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../forma");
const local = createRequire(path.join(root, "package.json"));
const { build } = await import(pathToFileURL(local.resolve("vite")));
process.chdir(root);
await build({
  root,
  envDir: false,
  mode: "holo",
  logLevel: "warn",
  resolve: { dedupe: ["react", "react-dom", "react/jsx-runtime"] },
  plugins: [
    {
      name: "forma-desktop",
      enforce: "pre",
      resolveId(id, importer) {
        if (
          !importer ||
          !importer.replaceAll("\\", "/").includes("/forma/src/")
        )
          return;
        if (id === "./cloud" || id === "./Account" || id === "./updates")
          return path.join(here, "panel.jsx");
      },
      transformIndexHtml(html) {
        return html.replace(/<link rel="manifest".*?>/, "");
      },
    },
  ],
  build: {
    outDir: "outputs/holo",
    emptyOutDir: true,
    target: "es2023",
    sourcemap: false,
  },
});
