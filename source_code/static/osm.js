// OSM-derived geometries use a common metric scale on both axes.
function offlineMap(g, selected, nearby) {
  const base = g.basemap;
  const node = new Map(g.nodes.map((n) => [n.id, n]));
  const colors = { water: "#b6d9e6", green: "#c9dfbf", building: "#e3dbca" };
  const polygon = (pts) => pts.map(([x, y]) => x + "," + y).join(" ");
  const land = base.shapes
    .map(
      ([kind, pts]) => kind==="lake" ?
        `<path d="${pts.map(ring=>"M"+polygon(ring)+"Z").join(" ")}" fill-rule="evenodd" fill="#b6d9e6" stroke="#a2c7d7"/>` :
        `<polygon fill="${colors[kind]}" stroke="${kind === "building" ? "#cec5ae" : "none"}" points="${polygon(pts)}"/>`,
    )
    .join("");
  const links = new Set(g.edges.map((e) => e.u + "," + e.v));
  let roads = "",
    vehicles = "";
  for (const e of g.edges) {
    if (e.u > e.v && links.has(e.v + "," + e.u)) continue;
    const a = node.get(e.u),
      b = node.get(e.v);
    const d = `M${a.x} ${a.y}L${b.x} ${b.y}`;
    roads += d;
    if (e.modes.length > 1) vehicles += d;
  }
  const lines = state.route?.segments || [];
  const route = lines.length
    ? [lines[0].u, ...lines.map((e) => e.v)]
        .map((id) => node.get(id))
        .map((n) => n.x + "," + n.y)
        .join(" ")
    : "";
  const arrows = lines
    .map((e, i) => {
      const a = node.get(e.u),
        b = node.get(e.v);
      if (Math.hypot(b.x - a.x, b.y - a.y) < 16 || i % 2) return "";
      return `<path transform="translate(${(a.x + b.x) / 2} ${(a.y + b.y) / 2}) rotate(${(Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI})" fill="#fff" d="M-5 -3 L4 0 -5 3 Z"/>`;
    })
    .join("");
  const points = g.nodes.filter(
    (n) => n.category !== "路口" || selected.has(n.id) || nearby.has(n.id),
  );
  const pins = [],
    labels = [],
    taken = [];
  const start =
    state.route?.order[0] ??
    Number($("#start")?.value ?? $("#near-start")?.value ?? 0);
  for (const n of [
    ...points.filter((n) => selected.has(n.id)),
    ...points.filter((n) => !selected.has(n.id)),
  ]) {
    const active = selected.has(n.id) || nearby.has(n.id),
      poi = n.category === "建筑";
    const color =
      n.id === start
        ? "#12523e"
        : active
          ? "#b84820"
          : poi
            ? "#4d7959"
            : "#bb8553";
    const pin = `<g class="map-node" data-node="${n.id}"><circle cx="${n.x}" cy="${n.y}" r="${active || n.id === start ? 11 : poi ? 6 : 4.5}" fill="${color}" stroke="white" stroke-width="2"/><title>${esc(n.name)} · ${esc(n.category)}</title></g>`;
    if (active) pins.push(pin);
    else pins.unshift(pin);
    if (!active && n.id !== start && (!poi || n.id > 46 || n.name.length > 10))
      continue;
    const title = (n.id === start ? "起 · " : "") + n.name,
      w = title.length * 18 + 10;
    const x = Math.min(990 - w / 2, Math.max(w / 2 + 10, n.x));
    for (const dy of [-19, 29, -40, 50]) {
      const y = n.y + dy;
      if (
        y < 0 ||
        y > 1000 ||
        taken.some(
          ([cx, cy, cw]) =>
            Math.abs(cx - x) < (cw + w) / 2 && Math.abs(cy - y) < 24,
        )
      )
        continue;
      taken.push([x, y, w]);
      labels.push(
        `<text x="${x}" y="${y}" text-anchor="middle" font-size="${active ? 21 : 17}" font-weight="${active ? 700 : 500}" fill="${active ? "#8e351a" : "#244c40"}" stroke="#fffcf6" stroke-width="5" paint-order="stroke" pointer-events="none">${esc(title)}</text>`,
      );
      break;
    }
  }
  const scale = base.scale > 1.6 ? 200 : 100;
  return `<rect x="-1000" y="-1000" width="3000" height="3000" fill="#e9eee4"/><polygon points="${polygon(base.boundary)}" fill="#f1f1e6" stroke="#839a83" stroke-width="2" stroke-dasharray="7 5"/>${land}
    <g stroke-linecap="round" fill="none"><path d="${roads}" stroke="#c8ccb9" stroke-width="6"/><path d="${roads}" stroke="#fff" stroke-width="4"/>
    <path d="${vehicles}" stroke="#6b9e9a" stroke-width="3"/>${route ? `<polyline points="${route}" stroke="#fff" stroke-width="12"/><polyline data-route="true" points="${route}" stroke="#d75a2b" stroke-width="8" stroke-linejoin="round"/>` : ""}</g>
    ${arrows}${pins.join("")}${labels.join("")}
    <g transform="translate(45 40)" fill="#315042"><text x="0" y="0" font-size="18">N ↑</text><path d="M0 25v6h${scale / base.scale}v-6" stroke="#315042" stroke-width="3" fill="none"/><text y="54" font-size="17">${scale} m</text></g>`;
}
