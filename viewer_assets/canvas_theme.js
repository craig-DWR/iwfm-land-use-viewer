function tokenValue(name) {
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(`--${name}`)
    .trim();
  if (!value) throw new Error(`Missing presentation token --${name}`);
  return value;
}

function tokenColor(name) {
  return tokenValue(`colors-${name}`);
}

function tokenNumber(name) {
  const value = Number.parseFloat(tokenValue(name));
  if (!Number.isFinite(value)) throw new Error(`Presentation token ${name} is not numeric`);
  return value;
}

function tokenDashPattern(name) {
  const pattern = tokenValue(name).split(/\s+/).map(Number.parseFloat);
  if (!pattern.length || pattern.some((value) => !Number.isFinite(value) || value <= 0)) {
    throw new Error(`Presentation token ${name} is not a valid dash pattern`);
  }
  return pattern;
}

function tokenFont(name, weight = "") {
  const family = tokenValue("type-font-family");
  return `${weight ? weight + " " : ""}${tokenNumber(`type-${name}`)}px ${family}`;
}

function tokenColorChannels(name) {
  const match = tokenColor(name).match(/^#([0-9a-f]{6})$/i);
  if (!match) throw new Error(`Presentation color ${name} is not a six-digit hex value`);
  return [0, 2, 4].map((offset) => Number.parseInt(match[1].slice(offset, offset + 2), 16));
}

function tokenRampColor(amount) {
  const low = tokenColorChannels("map-fill-low");
  const high = tokenColorChannels("map-fill-high");
  const channel = (index) => Math.round(low[index] - (low[index] - high[index]) * amount);
  return `rgb(${channel(0)},${channel(1)},${channel(2)})`;
}
