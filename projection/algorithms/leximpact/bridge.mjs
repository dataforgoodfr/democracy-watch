// Pont entre Python et leximpact-legi-ui : une requête JSON {html, input} par ligne sur stdin,
// une réponse JSON {status, html, reason} par ligne sur stdout.
// Les deux imports sont des alias résolus par build.mjs vers les sources de leximpact.
import { createInterface } from "node:readline"

import { projectAmendmentOnPjlArticle } from "leximpact-amendment-projection"
import { parseAmendment } from "tisseuse-server"

// stdout est réservé aux réponses : Python lit chaque ligne de stdout comme du JSON
// (Bridge.send_amendement dans node.py). Si le code de leximpact ou de Tisseuse fait un console.log
// (trace de debug, avertissement…), ce texte arriverait sur stdout au milieu des réponses,
// json.loads échouerait et l'éval s'arrêterait. On redirige donc console.log vers
// console.error : ces affichages partent sur stderr, que Python ne lit pas et qui s'affiche
// dans le terminal.
console.log = console.error

// Une raison d'échec courte et stable, pour regrouper les erreurs.
function errorReason(error) {
  const message = String(error?.message ?? error)
  // leximpact construit une regex à partir du texte visé : un long texte cité fait déborder la
  // pile du moteur de regex, et le message contient alors toute la regex.
  if (message.startsWith("Invalid regular expression") && message.endsWith("Stack overflow")) {
    return "leximpact error: target text too long for its regular expression (stack overflow)"
  }
  return `leximpact error: ${message.slice(0, 150)}`
}

for await (const line of createInterface({ input: process.stdin })) {
  const { html, input } = JSON.parse(line)
  let answer
  try {
    const result = projectAmendmentOnPjlArticle(html, parseAmendment(input))
    answer = { status: result.status, html: result.html, reason: result.reason ?? null }
  } catch (error) {
    answer = { status: "error", html, reason: errorReason(error) }
  }
  process.stdout.write(`${JSON.stringify(answer)}\n`)
}
