// True only if every number and profile id in the reply appears in the evidence or the question.
// Same rule as grounded() in floatchat-llm/src/argo_connector.py.
const IDS = /\b\d+_\d+_[AD]D?\b/g;
const NUMBER = /(?<![\w.])\d+(?:\.\d+)?/g;

export function grounded(reply: string, evidence: unknown, question: string): boolean {
  const source = JSON.stringify(evidence) + " " + question;
  const replyIds = new Set(reply.match(IDS) ?? []);
  const sourceIds = new Set(source.match(IDS) ?? []);
  for (const id of replyIds) if (!sourceIds.has(id)) return false;
  const known = (source.replace(IDS, " ").replaceAll("-", " ").match(NUMBER) ?? []).map(Number);
  const found = reply.replace(IDS, " ").replaceAll(",", "").replaceAll("-", " ").match(NUMBER) ?? [];
  for (const text of found) {
    const places = text.includes(".") ? text.split(".")[1].length : 0;
    const value = Number(text);
    if (!known.some((k) => Number(k.toFixed(places)) === value)) return false;
  }
  return true;
}
