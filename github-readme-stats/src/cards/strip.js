import { encodeHTML } from "../common/utils.js";

// Each byte is one row of a five-column LED glyph, read left to right.
const glyphs = {
  0: "0e11111111110e",
  1: "040c040404040e",
  2: "0e11010204081f",
  3: "1e01010e01011e",
  4: "02060a121f0202",
  5: "1f10101e01011e",
  6: "0608101e11110e",
  7: "1f010204080808",
  8: "0e11110e11110e",
  9: "0e11110f01020c",
  k: "10101214181412",
  M: "111b1515111111",
  B: "1e11111e11111e",
  A: "0e11111f111111",
  C: "0e11101010110e",
  S: "0f10100e01011e",
  "+": "0004041f040400",
  "-": "0000001f000000",
  ".": "00000000000606",
};

const compact = (value) => {
  if (value < 1000) {
    return String(value);
  }
  for (const [scale, suffix] of [
    [1000, "k"],
    [1e6, "M"],
    [1e9, "B"],
  ]) {
    const count = value / scale;
    const rounded =
      count < 10 ? Math.round(count * 10) / 10 : Math.round(count);
    if (rounded < 1000) {
      return rounded + suffix;
    }
  }
  return "999B+";
};

// Trim blank side columns so a decimal point or a 1 doesn't take a full cell.
const glyph = (char) => {
  const rows = glyphs[char].match(/../g).map((hex) => parseInt(hex, 16));
  const dots = [];
  for (let col = 0; col < 5; col++) {
    rows.forEach((bits, row) => {
      if (bits & (16 >> col)) {
        dots.push([col, row]);
      }
    });
  }
  const left = dots[0][0];
  return {
    width: dots[dots.length - 1][0] - left + 1,
    dots: dots.map(([x, y]) => [x - left, y]),
  };
};

const measure = (value) => {
  const chars = Array.from(value, glyph);
  return { chars, columns: chars.reduce((sum, c) => sum + c.width + 1, -1) };
};

const layout = (cells) => {
  // Reserve label space, then scale every readout together to fit the 356px interior.
  let pitch = 4.05;
  const widths = () =>
    cells.map(({ columns }, i) =>
      Math.max(i === 0 ? 62 : 51, columns * pitch + 18),
    );
  const remaining = () => 356 - widths().reduce((a, b) => a + b, 0);
  while (remaining() < 0) {
    pitch -= 0.025;
  }
  const extra = remaining() / cells.length;
  let x = 7;
  const centers = widths().map((width) => {
    const start = x;
    x += width + extra;
    return (start + x) / 2;
  });
  return { pitch, centers };
};

const positionDots = ({ chars, columns }, center, pitch) => {
  let start = center - ((columns - 1) * pitch) / 2;
  const step = Math.min(4.05, pitch * 1.25);
  const dots = [];
  for (const char of chars) {
    for (const [x, y] of char.dots) {
      dots.push([
        +(start + x * pitch).toFixed(2),
        +(37 + (y - 3) * step).toFixed(2),
      ]);
    }
    start += (char.width + 1) * pitch;
  }
  return dots;
};

/**
 * Share theme-independent LED geometry across both widget renderers.
 *
 * @param {object} stats Fetched GitHub statistics.
 * @returns {object} Pinboard cells in a 370 by 100 view box.
 */
export const pinboardData = (stats) => {
  const metrics = [
    ["Commits", stats.totalCommits],
    ["PRs", stats.totalPRs],
    ["Issues", stats.totalIssues],
    [stats.totalStars === 1 ? "Star" : "Stars", stats.totalStars],
    ["Rank", stats.rank.level],
  ];
  const cells = metrics.map(([label, value]) =>
    measure(label === "Rank" ? value : compact(value)),
  );
  const { pitch, centers } = layout(cells);
  return {
    radius: +(pitch * 0.425).toFixed(2),
    cells: metrics.map(([label, value], i) => ({
      label,
      value,
      center: +centers[i].toFixed(2),
      dots: positionDots(cells[i], centers[i], pitch),
    })),
  };
};

/**
 * Render the compact pinboard with full counts in its accessible title.
 *
 * @param {object} stats Fetched GitHub statistics.
 * @param {string} theme Light or dark profile theme.
 * @returns {string} Inline SVG.
 */
export const renderStatsStrip = (stats, theme) => {
  const dark = theme === "dark";
  const ink = dark ? "#ebf2f6" : "#222c34";
  const accent = dark ? "#8be3aa" : "#116d39";
  const muted = dark ? "#b8c2ca" : "#485965";
  const { radius, cells } = pinboardData(stats);
  const title = cells.map(({ label, value }) => label + " " + value).join(", ");
  const groups = cells.map(
    ({ label, center, dots }) => `<g fill="${label === "Rank" ? accent : ink}">
    ${dots.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="${radius}"/>`).join("")}
    <text x="${center}" y="81" fill="${muted}">${label}</text>
  </g>`,
  );
  return `<svg xmlns="http://www.w3.org/2000/svg" width="370" height="100" viewBox="0 0 370 100" role="img" aria-labelledby="title" font-family="Arial, sans-serif" font-size="11.5" text-anchor="middle">
    <title id="title">EGO STATS™ · ${encodeHTML(title)}</title>
    <defs>
      <linearGradient id="wash" x1="0" y1=".35" x2="1" y2="0">
        <stop stop-color="${accent}" stop-opacity=".035"/>
        <stop offset=".48" stop-color="${accent}" stop-opacity=".075"/>
        <stop offset="1" stop-color="${accent}" stop-opacity=".18"/>
      </linearGradient>
      <pattern id="pins" width="5" height="5" patternUnits="userSpaceOnUse">
        <circle cx="2.5" cy="2.5" r=".72" fill="${accent}" opacity=".12"/>
      </pattern>
    </defs>
    <rect x=".5" y=".5" width="369" height="99" rx="9" fill="url(#wash)" stroke="${accent}" stroke-opacity=".17"/>
    <rect x="7" y="7" width="356" height="55" fill="url(#pins)"/>
    ${groups.join("")}
  </svg>`;
};
