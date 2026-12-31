// Requests per minute per client. In memory, so it is per server instance: a brake, not a guarantee.
const hits = new Map<string, number[]>();
export const PER_MINUTE = 12;

export function allow(client: string, now = Date.now()): boolean {
  const recent = (hits.get(client) ?? []).filter((t) => now - t < 60_000);
  if (recent.length >= PER_MINUTE) { hits.set(client, recent); return false; }
  recent.push(now);
  hits.set(client, recent);
  if (hits.size > 5000) for (const [k, v] of hits) if (!v.some((t) => now - t < 60_000)) hits.delete(k);
  return true;
}
