import { describe, expect, it } from "@jest/globals";
import { renderStatsStrip } from "../src/cards/strip.js";

const render = (count, level) => {
  const svg = renderStatsStrip(
    {
      totalCommits: count,
      totalPRs: count,
      totalIssues: count,
      totalStars: count,
      rank: { level },
    },
    "dark",
  );
  return new DOMParser().parseFromString(svg, "image/svg+xml");
};

describe("Pinboard", () => {
  it.each(["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"])(
    "draws rank %s",
    (level) => {
      const doc = render(1, level);
      expect(doc.querySelector("title").textContent).toContain(
        "Star 1, Rank " + level,
      );
      expect(
        doc.querySelectorAll("g:last-child circle").length,
      ).toBeGreaterThan(0);
    },
  );
  it.each([0, 107, 1000, 8800, 999500, 8888888, 888888888, 999999999])(
    "keeps all columns apart for %i",
    (count) => {
      const doc = render(count, "A+");
      expect(doc.querySelector("title").textContent).toContain(
        "Commits " + count + ",",
      );
      const groups = doc.querySelectorAll("g");
      expect(groups).toHaveLength(5);
      let edge = 0;
      groups.forEach((group) => {
        const dots = Array.from(group.querySelectorAll("circle"));
        const coords = dots.map((dot) => Number(dot.getAttribute("cx")));
        expect(Math.min(...coords) - edge).toBeGreaterThan(6);
        edge = Math.max(...coords);
      });
      expect(edge).toBeLessThan(364);
    },
  );
});
