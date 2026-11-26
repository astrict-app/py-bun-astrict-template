// Vendored from Astrict's UI so this template renders the same user avatars.
// Deterministic, dependency-free "ink seal" avatar generator.
//
// The same name always yields the same seal, so avatars stay recognisable
// across sessions without storing anything. Pigment is printed on paper:
// shapes are overprinted with multiply blending and the finish is modulated
// by SVG turbulence filters, which is why the geometry and the generated
// markup are intentionally kept byte-for-byte stable.
//
// Consumers use `svg()` for inline markup (pass a `uid` when two avatars can
// appear in the same document), `dataUri()` for CSS backgrounds, and
// `resolveInkColor()` / `INK_SEAL_COLORS` for color pickers.

/** Fallback pigment used when no colour, or an unparsable one, is supplied. */
export const DEFAULT_INK_COLOR = "#b6422e";

/** Suggested pigments for pickers. Any valid hex is accepted by the generator. */
export const INK_SEAL_COLORS = [
  { name: "terracotta", value: "#b6422e" },
  { name: "indigo", value: "#335f9b" },
  { name: "jade", value: "#24746b" },
  { name: "plum", value: "#8b3e61" },
  { name: "ochre", value: "#a8721f" },
  { name: "slate", value: "#4b5563" },
  { name: "pine", value: "#2f6b4f" },
  { name: "soot", value: "#3b2a24" },
] as const;

export type InkSealOptions = {
  /** Rendered width and height in pixels. Clamped to a 16px minimum. */
  size?: number;
  /** Paper/pigment finish, 0-1, or `false` to omit texture entirely. */
  texture?: number | false;
  /** Accessible name; defaults to "<name> avatar". */
  label?: string;
  /** Renders the seal as decoration, hiding it from assistive technology. */
  decorative?: boolean;
  /** Disambiguates element ids when several seals share one document. */
  uid?: string;
};

type Rgb = { r: number; g: number; b: number };

/**
 * FNV-1a, 32-bit, over UTF-16 code units. The generator's own hash.
 *
 * Exported because it is also the *composition* rule: see `avatarSubjectFor`.
 * The identity service implements this exact function in Python
 * (`identity/app/domain/avatar.py`), so both derive the same subject from the
 * same address. Changing it changes every avatar's figure and breaks that
 * agreement, on both sides at once.
 */
export function hashString(value: string) {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function randomFrom(seed: number) {
  let state = seed >>> 0;
  return function random() {
    state += 0x6d2b79f5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function number(random: () => number, minimum: number, maximum: number) {
  return minimum + random() * (maximum - minimum);
}

function hexToRgb(color: string | null | undefined): Rgb {
  const raw = String(color || "").trim().replace(/^#/, "");
  const expanded = raw.length === 3
    ? raw.split("").map((character) => character + character).join("")
    : raw;

  if (!/^[0-9a-f]{6}$/i.test(expanded)) return hexToRgb(DEFAULT_INK_COLOR);

  return {
    r: parseInt(expanded.slice(0, 2), 16),
    g: parseInt(expanded.slice(2, 4), 16),
    b: parseInt(expanded.slice(4, 6), 16),
  };
}

function rgbToHex({ r, g, b }: Rgb) {
  return `#${[r, g, b]
    .map((channel) => Math.round(channel).toString(16).padStart(2, "0"))
    .join("")}`;
}

function mix(colorA: Rgb, colorB: Rgb, amount: number) {
  return rgbToHex({
    r: colorA.r + (colorB.r - colorA.r) * amount,
    g: colorA.g + (colorB.g - colorA.g) * amount,
    b: colorA.b + (colorB.b - colorA.b) * amount,
  });
}

/**
 * Builds the four paper/pigment tones a seal is printed with.
 * Also available to consumers as `palette`-style access via `createPalette`.
 */
export function createPalette(color: string | null | undefined = DEFAULT_INK_COLOR) {
  const base = hexToRgb(color);
  const white = { r: 255, g: 252, b: 246 };
  const black = { r: 19, g: 17, b: 16 };

  return {
    paper: mix(base, white, 0.84),
    pale: mix(base, white, 0.48),
    ink: mix(base, black, 0.1),
    deep: mix(base, black, 0.34),
  };
}

/** Normalises any input to a `#rrggbb` pigment, falling back to the default. */
export function resolveInkColor(color: string | null | undefined): string {
  return rgbToHex(hexToRgb(color));
}

function escapeAttribute(value: string) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function ellipse(random: () => number, fill: string, scale = 1) {
  const cx = number(random, 22, 78);
  const cy = number(random, 20, 80);
  const rx = number(random, 22, 36) * scale;
  const ry = number(random, 16, 30) * scale;
  const rotation = number(random, -72, 72);
  return `<ellipse cx="${cx.toFixed(2)}" cy="${cy.toFixed(2)}" rx="${rx.toFixed(2)}" ry="${ry.toFixed(2)}" fill="${fill}" transform="rotate(${rotation.toFixed(2)} ${cx.toFixed(2)} ${cy.toFixed(2)})"/>`;
}

function bar(random: () => number, fill: string, vertical = false) {
  const width = vertical ? number(random, 20, 32) : number(random, 62, 88);
  const height = vertical ? number(random, 68, 94) : number(random, 20, 32);
  const x = number(random, -8, 100 - width + 8);
  const y = number(random, -8, 100 - height + 8);
  const radius = number(random, 3, 12);
  const rotation = number(random, -28, 28);
  return `<rect x="${x.toFixed(2)}" y="${y.toFixed(2)}" width="${width.toFixed(2)}" height="${height.toFixed(2)}" rx="${radius.toFixed(2)}" fill="${fill}" transform="rotate(${rotation.toFixed(2)} 50 50)"/>`;
}

function halfMoon(random: () => number, fill: string) {
  const radius = number(random, 35, 53);
  const depth = number(random, 16, 34);
  const rotation = number(random, -165, 165);
  const d = [
    `M ${(-radius).toFixed(2)} 0`,
    `A ${radius.toFixed(2)} ${radius.toFixed(2)} 0 0 1 ${radius.toFixed(2)} 0`,
    `L ${radius.toFixed(2)} ${depth.toFixed(2)}`,
    `Q 0 ${(depth * 0.36).toFixed(2)} ${(-radius).toFixed(2)} ${depth.toFixed(2)}`,
    "Z",
  ].join(" ");
  return `<path d="${d}" fill="${fill}" transform="translate(50 50) rotate(${rotation.toFixed(2)})"/>`;
}

function arch(random: () => number, fill: string) {
  const outerWidth = number(random, 54, 76);
  const outerHeight = number(random, 58, 82);
  const stroke = number(random, 14, 22);
  const x = -outerWidth / 2;
  const top = -outerHeight / 2;
  const innerWidth = Math.max(10, outerWidth - stroke * 2);
  const innerTop = top + stroke;
  const d = [
    `M ${x.toFixed(2)} ${(outerHeight / 2).toFixed(2)}`,
    `V ${(top + outerWidth / 2).toFixed(2)}`,
    `A ${(outerWidth / 2).toFixed(2)} ${(outerWidth / 2).toFixed(2)} 0 0 1 ${(outerWidth / 2).toFixed(2)} ${(top + outerWidth / 2).toFixed(2)}`,
    `V ${(outerHeight / 2).toFixed(2)}`,
    `H ${(outerWidth / 2 - stroke).toFixed(2)}`,
    `V ${(innerTop + innerWidth / 2).toFixed(2)}`,
    `A ${(innerWidth / 2).toFixed(2)} ${(innerWidth / 2).toFixed(2)} 0 0 0 ${(-innerWidth / 2).toFixed(2)} ${(innerTop + innerWidth / 2).toFixed(2)}`,
    `V ${(outerHeight / 2).toFixed(2)}`,
    "Z",
  ].join(" ");
  return `<path d="${d}" fill="${fill}" transform="translate(${number(random, 42, 58).toFixed(2)} ${number(random, 42, 58).toFixed(2)}) rotate(${number(random, -65, 65).toFixed(2)})"/>`;
}

function slab(random: () => number, fill: string) {
  const width = number(random, 50, 78);
  const height = number(random, 40, 68);
  const notch = number(random, 10, 22);
  const points = [
    [-width / 2, -height / 2],
    [width / 2, -height / 2],
    [width / 2, height / 2 - notch],
    [width / 2 - notch, height / 2],
    [-width / 2, height / 2],
  ].map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`).join(" ");
  return `<polygon points="${points}" fill="${fill}" transform="translate(${number(random, 38, 62).toFixed(2)} ${number(random, 38, 62).toFixed(2)}) rotate(${number(random, -55, 55).toFixed(2)})"/>`;
}

function createComposition(random: () => number, palette: ReturnType<typeof createPalette>, variant: number) {
  const layers: string[] = [];

  switch (variant) {
    case 0:
      layers.push(halfMoon(random, palette.ink));
      layers.push(bar(random, palette.pale, true));
      layers.push(ellipse(random, palette.deep, 0.62));
      break;
    case 1:
      layers.push(slab(random, palette.ink));
      layers.push(bar(random, palette.pale));
      layers.push(ellipse(random, palette.deep, 0.52));
      break;
    case 2:
      layers.push(arch(random, palette.deep));
      layers.push(bar(random, palette.ink));
      layers.push(ellipse(random, palette.pale, 0.55));
      break;
    case 3:
      layers.push(ellipse(random, palette.ink, 1.18));
      layers.push(halfMoon(random, palette.pale));
      layers.push(bar(random, palette.deep, true));
      break;
    case 4:
      layers.push(bar(random, palette.ink, true));
      layers.push(bar(random, palette.pale));
      layers.push(halfMoon(random, palette.deep));
      break;
    default:
      layers.push(arch(random, palette.ink));
      layers.push(slab(random, palette.pale));
      layers.push(ellipse(random, palette.deep, 0.48));
  }

  return layers;
}

// The reference is printed pigment, not flecks laid over a flat fill.
// Modulate ink coverage at two scales, then gently break up its outline.
// User-space coordinates make texture density independent of shape bounds.
function inkFilter(id: string, seed: number, amount: number) {
  const noiseSeed = seed % 65521;
  return `<filter id="${id}" filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse" x="-12" y="-12" width="124" height="124" color-interpolation-filters="sRGB">
<feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="3" seed="${noiseSeed}" result="edgeNoise"/>
<feDisplacementMap in="SourceGraphic" in2="edgeNoise" scale="${(2.1 * amount).toFixed(3)}" xChannelSelector="R" yChannelSelector="G" result="roughInk"/>
<feTurbulence type="fractalNoise" baseFrequency="1.35" numOctaves="3" seed="${noiseSeed + 1}" result="grain"/>
<feColorMatrix in="grain" type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 ${(0.45 * amount).toFixed(3)} ${(1 - 0.32 * amount).toFixed(3)}" result="grainCoverage"/>
<feTurbulence type="fractalNoise" baseFrequency="0.055 0.075" numOctaves="2" seed="${noiseSeed + 2}" result="wash"/>
<feColorMatrix in="wash" type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 ${(0.35 * amount).toFixed(3)} ${(1 - 0.23 * amount).toFixed(3)}" result="washCoverage"/>
<feComposite in="grainCoverage" in2="washCoverage" operator="in" result="coverage"/>
<feComposite in="roughInk" in2="coverage" operator="in"/>
</filter>`;
}

function paperFilter(id: string, seed: number, amount: number) {
  return `<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="100" height="100" color-interpolation-filters="sRGB">
<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="3" seed="${seed % 65521}"/>
<feColorMatrix type="saturate" values="0"/>
<feComponentTransfer><feFuncR type="linear" slope="${(0.08 * amount).toFixed(3)}" intercept="${(1 - 0.055 * amount).toFixed(3)}"/><feFuncG type="linear" slope="${(0.08 * amount).toFixed(3)}" intercept="${(1 - 0.055 * amount).toFixed(3)}"/><feFuncB type="linear" slope="${(0.08 * amount).toFixed(3)}" intercept="${(1 - 0.055 * amount).toFixed(3)}"/><feFuncA type="linear" slope="0" intercept="1"/></feComponentTransfer>
<feBlend in2="SourceGraphic" mode="multiply"/>
<feComposite in2="SourceGraphic" operator="in"/>
</filter>`;
}

/**
 * Renders a seal as standalone `<svg>` markup.
 *
 * `uid` only salts the definition ids, so a page can host the same person's
 * seal twice (two lists, a hover card) without duplicate ids. Omitting it
 * reproduces the exact markup of the original generator.
 */
export function svg(name: string, color: string | null = DEFAULT_INK_COLOR, options: InkSealOptions = {}) {
  const cleanName = String(name || "Anonymous").normalize("NFKC").replace(/\s+/g, " ").trim() || "Anonymous";
  const seed = hashString(cleanName.toLowerCase());
  const random = randomFrom(seed);
  const palette = createPalette(color);
  const variant = seed % 6;
  const size = Math.max(16, Number(options.size) || 96);
  const requestedTexture = options.texture === false ? 0 : Number(options.texture ?? 0.78);
  const texture = Math.max(0, Math.min(1, Number.isFinite(requestedTexture) ? requestedTexture : 0.78));
  // Include the finish in IDs so flat/textured versions can coexist inline.
  const uid = typeof options.uid === "string" ? options.uid.trim() : "";
  const clipId = uid && /^[a-z0-9_-]+$/i.test(uid)
    ? `ink-seal-${seed.toString(36)}-${hashString(`${color}:${texture}`).toString(36)}-${hashString(`${uid}:${seed}`).toString(36)}`
    : `ink-seal-${seed.toString(36)}-${hashString(`${color}:${texture}`).toString(36)}`;
  const paperId = `${clipId}-paper`;
  const label = options.label || `${cleanName} avatar`;
  const role = options.decorative ? "presentation" : "img";
  const aria = options.decorative ? 'aria-hidden="true"' : `aria-label="${escapeAttribute(label)}"`;
  const layers = createComposition(random, palette, variant);
  const textureDefinition = texture > 0 ? paperFilter(paperId, seed, texture) + layers.map((_, index) =>
    inkFilter(`${clipId}-ink-${index}`, hashString(`${seed}:ink:${index}`), texture)
  ).join("") : "";
  const composition = layers.map((layer, index) => texture > 0
    ? `<g filter="url(#${clipId}-ink-${index})" style="mix-blend-mode:multiply">${layer}</g>`
    : layer).join("");
  const paperFinish = texture > 0 ? ` filter="url(#${paperId})"` : "";

  // The pixel size is carried twice on purpose: as width/height attributes for
  // standalone use (a saved file, an `<img>`, a CSS background) and in the
  // inline style. The attributes are only presentation hints, so a wrapper that
  // sizes descendant svgs — the icon rule `[&_svg]:size-4` carried by
  // `SidebarMenuButton` and `Button` — overrides them with CSS. A seal asked
  // for 80px then draws at 16px, adrift inside a frame that is the right size.
  // Inline style outranks those class rules, so the size a caller asks for is
  // the size that renders.
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 100 100" role="${role}" ${aria} style="display:block;isolation:isolate;width:${size}px;height:${size}px"><defs><clipPath id="${clipId}"><circle cx="50" cy="50" r="50"/></clipPath>${textureDefinition}</defs><g clip-path="url(#${clipId})"><circle cx="50" cy="50" r="50" fill="${palette.paper}"${paperFinish}/>${composition}</g></svg>`;
}

/** Encodes `svg()` for use in `background-image` and `<img src>`. */
export function dataUri(name: string, color?: string | null, options?: InkSealOptions) {
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg(name, color, options))}`;
}

/* ---------------------------------------------------------------------------
 * Avatar colour and composition helpers.
 *
 * Everything ABOVE this line is the generator: deterministic drawing, copied
 * from the author's reference implementation and kept byte-for-byte stable.
 * Everything BELOW is product-layer policy about which colour and which seed a
 * person's account holds — it configures the generator and never touches how
 * it draws. Keeping both here means the whole drawing contract is one
 * dependency-free unit with no imports to resolve.
 * ------------------------------------------------------------------------ */

/** One suggested ink. */
export type InkSealSuggestion = (typeof INK_SEAL_COLORS)[number];

/**
 * Read a stored avatar colour defensively.
 *
 * The identity service always writes a canonical lowercase `#rrggbb`, so this
 * only covers a row that predates avatar storage or a hand-edited value. It
 * must never throw: an unreadable colour would otherwise cost a person their
 * avatar entirely.
 */
export function avatarColorFor(color: string | null | undefined): string {
  if (typeof color === "string" && /^#[0-9a-fA-F]{6}$/.test(color.trim())) {
    return color.trim().toLowerCase();
  }
  return DEFAULT_INK_COLOR;
}

/**
 * Build a person's composition subject: the one input the seal draws from.
 *
 * The figure is keyed on the account's address *hashed*, plus the stored seed.
 * The stored seed is the only part that changes when someone asks for a
 * different avatar; the address is always part of what draws them, and the
 * hash is what lets a surface that must not hold the address still draw the
 * same person. The identity service computes this identically in Python, so a
 * directory row with the address hidden and the account menu with it shown
 * produce the same figure.
 *
 * Without a seed (a row from before avatar storage) the hashed address alone
 * still yields a personal, stable figure rather than a shared default.
 */
export function avatarSubjectFor(email: string, seed?: string | null): string {
  const address = email.trim().toLowerCase();
  if (!address) return "";
  const digest = hashString(address).toString(36);
  const trimmedSeed = seed?.trim();
  return trimmedSeed ? `${digest}:${trimmedSeed}` : digest;
}

/**
 * A fresh random ink, for "shuffle" affordances.
 *
 * The identity service generates the colour a new account starts with; this is
 * for previewing a change in the browser. Hue spans the full wheel, while
 * saturation and lightness stay mid-tone because the generator mixes the ink
 * with paper white and near-black to build its four-tone palette — a very pale
 * or very vivid choice loses the figure. The bounds match the service's
 * (`identity/app/domain/avatar.py`) so a shuffled colour looks like a
 * generated one.
 */
export function randomInkColor(): string {
  const hue = Math.random() * 360;
  const saturation = 0.34 + Math.random() * 0.28;
  const lightness = 0.3 + Math.random() * 0.22;

  const channel = (offset: number) => {
    const k = (offset + hue / 30) % 12;
    const a = saturation * Math.min(lightness, 1 - lightness);
    const raw = lightness - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.max(0, Math.min(255, Math.round(raw * 255)));
  };

  const hex = (value: number) => value.toString(16).padStart(2, "0");
  return `#${hex(channel(0))}${hex(channel(8))}${hex(channel(4))}`;
}
