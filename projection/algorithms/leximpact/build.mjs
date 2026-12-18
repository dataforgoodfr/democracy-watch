// Construit le pont : bundle bridge.mjs avec les sources de leximpact-legi-ui, sans les copier,
// grâce au bundler (rolldown) que leximpact installe déjà.
// Usage : node build.mjs <dossier leximpact-legi-ui> <fichier de sortie>
import path from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"

const [leximpact, output] = process.argv.slice(2).map((p) => path.resolve(p))
const rolldown = path.join(leximpact, "node_modules/rolldown/dist/index.mjs")
const { build } = await import(pathToFileURL(rolldown).href)

await build({
  input: fileURLToPath(new URL("bridge.mjs", import.meta.url)),
  platform: "node",
  cwd: leximpact,
  logLevel: "warn",
  resolve: {
    alias: {
      "#lib": path.join(leximpact, "src/lib"),
      "leximpact-amendment-projection": path.join(leximpact, "src/lib/pjl/amendment_projection.ts"),
      "tisseuse-server": path.join(leximpact, "node_modules/@tricoteuses/tisseuse/dist/server.js"),
    },
  },
  output: { file: output, format: "esm" },
})
