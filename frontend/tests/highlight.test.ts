import { describe, expect, it } from "vitest";
import { nextId, segments } from "../lib/highlight";
import type { Finding } from "../lib/types";

const f = (id: string, start: number, end: number, severity: Finding["severity"] = "minor") =>
  ({ id, severity, location: { start, end } }) as Finding;

describe("segments", () => {
  it("never loses or duplicates text", () => {
    const text = "abcdefghij";
    const s = segments(text, [f("a", 2, 6), f("b", 4, 8, "critical"), f("c", 9, 99)]);
    expect(s.map((x) => x.text).join("")).toBe(text);
  });
  it("keeps all ids on overlaps and uses the highest severity", () => {
    const s = segments("abcdefghij", [f("a", 2, 6), f("b", 4, 8, "critical")]);
    expect(s.find((x) => x.text === "ef")).toEqual({ text: "ef", ids: ["b", "a"], severity: "critical" });
  });
  it("cycles through findings on the same span", () => {
    expect(nextId(["b", "a"], null)).toBe("b");
    expect(nextId(["b", "a"], "b")).toBe("a");
    expect(nextId(["b", "a"], "a")).toBe("b");
  });
});
