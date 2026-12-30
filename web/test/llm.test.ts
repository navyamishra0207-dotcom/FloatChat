import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { narrate } from "../lib/llm";

const evidence = { profile_id: "2902_14_AD", score: 9.87 };
const reply = (content: string, ok = true) =>
  vi.fn().mockResolvedValue({ ok, json: async () => ({ choices: [{ message: { content } }] }) });

describe("narrate", () => {
  beforeEach(() => { vi.stubEnv("NVIDIA_API_KEY", "test-key"); });
  afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); });

  it("returns nothing without a key and never calls the network", async () => {
    vi.stubEnv("NVIDIA_API_KEY", "");
    const f = vi.fn(); vi.stubGlobal("fetch", f);
    expect(await narrate("why", evidence)).toBeNull();
    expect(f).not.toHaveBeenCalled();
  });
  it("returns a reply that only uses evidence numbers, sending the key as a bearer token", async () => {
    const f = reply("Profile 2902_14_AD scored 9.87."); vi.stubGlobal("fetch", f);
    expect(await narrate("why", evidence)).toBe("Profile 2902_14_AD scored 9.87.");
    const [url, init] = f.mock.calls[0];
    expect(url).toBe("https://integrate.api.nvidia.com/v1/chat/completions");
    expect(init.headers.authorization).toBe("Bearer test-key");
    expect(JSON.parse(init.body).chat_template_kwargs).toEqual({ enable_thinking: false });
  });
  it("drops think blocks, and rejects invented numbers or provider errors", async () => {
    vi.stubGlobal("fetch", reply("<think>maybe 55</think>It scored 9.87.")); expect(await narrate("why", evidence)).toBe("It scored 9.87.");
    vi.stubGlobal("fetch", reply("It scored 12.5.")); expect(await narrate("why", evidence)).toBeNull();
    vi.stubGlobal("fetch", reply("It scored 9.87.", false)); expect(await narrate("why", evidence)).toBeNull();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("timeout"))); expect(await narrate("why", evidence)).toBeNull();
  });
});
