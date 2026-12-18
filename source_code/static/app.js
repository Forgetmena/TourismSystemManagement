"use strict";
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const TAGS = ["自然", "人文", "摄影", "美食", "运动", "校园"];
const state = {
  user: null,
  page: "discover",
  dest: 221,
  map: null,
  route: null,
  near: [],
  tab: "route",
  media: [],
  labMedia: [],
  allDest: [],
};
let authRegister = false,
  toastTimer,
  renderSerial = 0;
async function api(path, data) {
  const response = await fetch(
    path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Travel-Request": "1",
          },
          body: JSON.stringify(data),
        },
  );
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401) showLogin();
    throw Error(result.error || "请求失败");
  }
  return result;
}
function params(path, p) {
  return path + "?" + new URLSearchParams(p);
}
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").classList.remove("show"), 4200);
}
function bind(s, event, fn) {
  const el = $(s);
  if (el)
    el.addEventListener(event, (e) => {
      const result = fn(e);
      if (result?.catch) result.catch((x) => toast(x.message));
    });
}
function loading() {
  $("#view").innerHTML = '<div class="loading">正在整理旅程…</div>';
}
function modal(html) {
  $("#modal-body").innerHTML = html;
  $("#modal").showModal();
  $$(".close-modal").forEach((b) => (b.onclick = () => $("#modal").close()));
}
function modalHead(title) {
  return `<div class="modal-head"><h2>${esc(title)}</h2><button class="close-modal" aria-label="关闭">×</button></div>`;
}
$("#modal").addEventListener("click", (e) => {
  if (e.target === $("#modal")) $("#modal").close();
});
function showLogin() {
  $("#login-screen").classList.remove("hidden");
  $("#app").classList.add("hidden");
}
async function enter(user) {
  state.user = user;
  $("#user-label").textContent = user.username;
  $("#login-screen").classList.add("hidden");
  $("#app").classList.remove("hidden");
  state.allDest = await api("/api/catalog");
  state.allDest = [
    ...state.allDest.filter((d) => d.osm),
    ...state.allDest.filter((d) => !d.osm),
  ];
  if (!state.allDest.some((d) => d.id === state.dest))
    state.dest = state.allDest[0].id;
  await navigate("discover");
}
bind("#auth-form", "submit", async (e) => {
  e.preventDefault();
  const button = $("#auth-submit");
  button.disabled = true;
  try {
    await enter(
      await api(authRegister ? "/api/register" : "/api/login", {
        username: $("#username").value,
        password: $("#password").value,
      }),
    );
  } finally {
    button.disabled = false;
  }
});
bind("#auth-switch", "click", () => {
  authRegister = !authRegister;
  $("#auth-title").textContent = authRegister ? "创建旅行账号" : "欢迎回来";
  $("#auth-submit").textContent = authRegister ? "创建并登录" : "登录行迹 →";
  $("#auth-switch").textContent = authRegister
    ? "已有账号？返回登录"
    : "还没有账号？创建新账号";
  $("#password").autocomplete = authRegister
    ? "new-password"
    : "current-password";
});
bind("#logout", "click", async () => {
  await api("/api/logout", {});
  state.user = null;
  showLogin();
});
$$("nav button").forEach(
  (b) =>
    (b.onclick = () => navigate(b.dataset.page).catch((e) => toast(e.message))),
);
bind("#profile", "click", () => {
  let selected = new Set(state.user.interests);
  modal(
    modalHead("你的旅行偏好") +
      '<p class="muted">选择感兴趣的主题，让目的地和日记推荐更贴近你。</p><div id="interest-chips">' +
      TAGS.map(
        (t) =>
          `<button class="chip ${selected.has(t) ? "selected" : ""}" data-tag="${t}">${t}</button>`,
      ).join("") +
      '</div><button class="primary" id="save-profile">保存偏好</button>',
  );
  $$("#interest-chips button").forEach(
    (b) =>
      (b.onclick = () => {
        selected.has(b.dataset.tag)
          ? selected.delete(b.dataset.tag)
          : selected.add(b.dataset.tag);
        b.classList.toggle("selected");
      }),
  );
  bind("#save-profile", "click", async () => {
    state.user = await api("/api/profile", { interests: [...selected] });
    $("#modal").close();
    toast("兴趣偏好已保存");
    await navigate(state.page);
  });
});
async function navigate(page) {
  const serial = ++renderSerial;
  state.page = page;
  $$("nav button").forEach((b) =>
    b.classList.toggle("active", b.dataset.page === page),
  );
  $("#breadcrumb").textContent = $(
    `nav button[data-page="${page}"]`,
  ).textContent.trim();
  loading();
  try {
    await { discover, map: mapPage, diaries, lab, about }[page](serial);
  } catch (e) {
    if (serial === renderSerial)
      $("#view").innerHTML =
        `<div class="page"><div class="empty">${esc(e.message)}<br><button class="secondary" id="retry">重新加载</button></div></div>`;
    bind("#retry", "click", () => navigate(page));
    throw e;
  }
}
const tagsHTML = (tags) =>
  tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("");
function statsHTML(s) {
  return `<div class="stats">${[
    ["◈", s.destinations, "个目的地"],
    ["⌁", s.edges.toLocaleString(), "条有向道路"],
    ["▤", s.diaries, "篇旅行故事"],
    ["◎", s.users, "位旅行者"],
  ]
    .map(
      (a) =>
        `<div class="stat"><span class="stat-symbol">${a[0]}</span><div><strong>${a[1]}</strong><small>${a[2]}</small></div></div>`,
    )
    .join("")}</div>`;
}
const heroGraphic = `<svg viewBox="0 0 450 260" fill="none" aria-hidden="true"><path d="M145 280C5 186 70 71 187 67c131-4 145-70 253-13" stroke="#c0cdb4" stroke-width="60"/><path d="M155 280C15 184 80 90 190 92c130 0 145-70 253-13" stroke="#9eaf8c"/><path d="M175 280C43 177 105 117 201 118c119 0 134-71 242-13" stroke="#aabb99"/><path d="M194 280C90 183 131 147 218 148c102 0 115-71 225-13" stroke="#b2c2a2"/><path d="M37 211C65 107 168 198 235 120S362 87 405 39" stroke="#436f50" stroke-width="2" stroke-dasharray="5 7"/><circle cx="109" cy="156" r="6" fill="#648453" stroke="#fff" stroke-width="3"/><circle cx="255" cy="104" r="8" fill="#315d40" stroke="#fff" stroke-width="4"/><circle cx="386" cy="56" r="5" fill="#cc9964" stroke="#fff" stroke-width="3"/><text x="270" y="94" font-size="10" fill="#69805c">下一站，心之所向</text></svg>`;
async function discover(serial) {
  const stats = await api("/api/stats");
  if (serial !== renderSerial) return;
  $("#view").innerHTML =
    `<div class="page"><div class="hero"><div><span class="eyebrow">CURATED FOR YOUR NEXT ADVENTURE</span><h1>下一站，<br>去你向往的地方。</h1><p>从热度、口碑和兴趣出发，发现值得停留的目的地。<br>用一条好路线，串起旅途中的小惊喜。</p></div><div class="hero-graphic">${heroGraphic}</div><span class="hero-code">EXPLORE WITH INTENTION ↗</span></div>${statsHTML(stats)}<div class="real-strip"><b>北京开放路网</b>${state.allDest
      .filter((d) => d.osm)
      .map(
        (d) =>
          `<button class="secondary" data-site="${d.id}">${esc(d.name)} ↗</button>`,
      )
      .join(
        "",
      )}<small>© OpenStreetMap 贡献者</small></div><form id="dest-search" class="toolbar"><input id="dest-q" aria-label="目的地关键词" placeholder="搜索名称、城市、兴趣；空格组合多个关键词"><select id="dest-kind" aria-label="目的地类型"><option value="">全部目的地</option><option>景区</option><option>校园</option></select><select id="dest-sort" aria-label="推荐排序"><option value="heat">按热度推荐</option><option value="rating">按评价推荐</option><option value="interest">按我的兴趣</option></select><input class="small-input" id="dest-k" type="number" min="1" max="500" value="10" aria-label="Top K"><button class="primary">探索 →</button></form><div class="section-line"><h3>为你发现 <span class="muted">/ 精选目的地</span></h3><span id="dest-count"></span></div><div id="dest-list" class="dest-grid"></div><div id="dest-algorithm" class="algorithm-note"></div></div>`;
  $$("[data-site]").forEach(
    (b) =>
      (b.onclick = async () => {
        state.dest = Number(b.dataset.site);
        await api("/api/visit", { dest_id: state.dest });
        await navigate("map");
      }),
  );
  bind("#dest-search", "submit", (e) => {
    e.preventDefault();
    return loadDest();
  });
  await loadDest();
}
async function loadDest() {
  const r = await api(
    params("/api/destinations", {
      q: $("#dest-q").value,
      kind: $("#dest-kind").value,
      sort: $("#dest-sort").value,
      limit: $("#dest-k").value,
    }),
  );
  $("#dest-count").textContent =
    `找到 ${r.total} 处，展示前 ${r.items.length} 处`;
  $("#dest-algorithm").textContent =
    r.algorithm + "。搜索词以空格连接时为 AND 查询。";
  $("#dest-list").innerHTML =
    r.items
      .map(
        (d, i) =>
          `<article class="dest-card"><div class="card-art art${i % 6}"><span class="place-type">${esc(d.kind)} / ${esc(d.city)}</span><span class="art-number">${String(i + 1).padStart(2, "0")}</span></div><div class="card-body"><h3>${esc(d.name)}</h3><div class="card-meta"><span>${d.osm ? "开放路网" : "模拟" + esc(d.kind)} · ${d.node_count || 100} 个地图节点</span><span class="rating">${d.rating ? "★ " + d.rating.toFixed(2) : "暂无评分"}</span></div><div class="tags">${tagsHTML(d.tags)}</div><div class="card-bottom"><span>热度 ${d.heat.toLocaleString()}</span><button data-go="${d.id}">规划行程 ↗</button></div></div></article>`,
      )
      .join("") ||
    '<div class="empty">暂未找到目的地，试试更短的关键词。</div>';
  $$("[data-go]").forEach(
    (b) =>
      (b.onclick = async () => {
        state.dest = Number(b.dataset.go);
        await api("/api/visit", { dest_id: state.dest });
        await navigate("map");
      }),
  );
}
function destOptions(selected) {
  return state.allDest
    .map(
      (d) =>
        `<option value="${d.id}" ${d.id === Number(selected) ? "selected" : ""}>${esc(d.name)}</option>`,
    )
    .join("");
}
function nodeOptions(selected) {
  return state.map.nodes
    .map(
      (n) =>
        `<option value="${n.id}" ${n.id === Number(selected) ? "selected" : ""}>${esc(n.name)} · ${esc(n.category)}</option>`,
    )
    .join("");
}
async function mapPage(serial) {
  const data = await api("/api/map?dest_id=" + state.dest);
  if (serial !== renderSerial) return;
  state.map = data;
  state.route = null;
  state.near = [];
  $("#view").innerHTML =
    `<div class="page"><div class="page-title"><div><h2>把向往，连成路线。</h2><p>${data.basemap ? "按实际路网计算里程，交通方式与通行速度为教学设定。" : "按模拟道路的长度和拥挤情况计算行程。"}</p></div><div class="split-head"><select id="map-dest" aria-label="切换地图">${destOptions(state.dest)}</select></div></div><div class="map-layout"><section class="panel map-controls"><div class="tabs"><button data-tab="route" class="active">路线规划</button><button data-tab="near">周边设施</button><button data-tab="traffic">拥挤设置</button></div><div id="map-form"></div></section><section class="panel map-panel"><div class="map-head"><h3>${esc(data.destination.name)}</h3><span>${data.basemap ? "开放路网 · 北向上" : "有向道路图 / 模拟"}</span></div><div class="map-canvas"><svg id="map-svg" viewBox="-25 -25 1050 1050" role="img" aria-label="可交互道路地图"></svg><div class="map-tools"><button id="zoom-in" aria-label="放大">+</button><button id="zoom-out" aria-label="缩小">−</button><button id="zoom-reset" aria-label="重置地图">⌂</button></div><div id="map-tooltip" class="map-tooltip">点击地图节点查看信息；可拖拽、缩放地图</div></div><div class="map-legend"><span><i></i>建筑 / 景点</span><span><i style="background:#c5935f"></i>服务设施</span><span><i style="background:#c4cfb6"></i>路口</span><span><i style="background:#d76e43"></i>规划路线 →</span></div></section></div><div class="algorithm-note">${data.basemap ? `共 ${data.nodes.length} 个道路节点、${data.edges.length} 条有向边。地点按附近道路节点定位，最大偏移 ${data.basemap.max_offset} 米。里程不含道路外接入距离。车行范围和通行系数为模拟设定。` : `模拟道路图 · ${data.nodes.length} 个节点 · ${data.edges.length} 条有向边。`}</div></div>`;
  if (data.basemap) {
    $(".map-legend").innerHTML =
      `<span>● 建筑 / 景点</span><span style="color:#996336">● 服务设施</span><span style="color:#367c79">━ ${data.destination.kind === "校园" ? "自行车" : "电瓶车"}教学线路</span><span style="color:#b74820">━ 规划路线</span><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap 贡献者 · ODbL</a>`;
    $(".map-panel").insertAdjacentHTML(
      "beforeend",
      `<p class="map-source">${data.basemap.buildings} 处建筑与景点，${data.basemap.poi_count - data.basemap.buildings} 处服务设施。图标表示在路网上的接入点。单击设为起点，滚轮缩放，拖动查看周边。</p>`,
    );
  }
  bind("#map-dest", "change", async () => {
    state.dest = Number($("#map-dest").value);
    await mapPage(renderSerial);
  });
  $$("[data-tab]").forEach(
    (b) =>
      (b.onclick = () => {
        state.tab = b.dataset.tab;
        mapForm();
      }),
  );
  state.tab = "route";
  checkedTargets = new Set([
    data.basemap
      ? 1
      : (data.nodes.find((n) => n.id === 19)?.id ?? data.nodes[1].id),
  ]);
  mapForm();
  drawMap();
  setupMapInteractions();
}
function mapForm() {
  const g = state.map;
  $$("[data-tab]").forEach((b) =>
    b.classList.toggle("active", b.dataset.tab === state.tab),
  );
  if (state.tab === "route") {
    $("#map-form").innerHTML =
      `<label>当前位置<select id="start">${nodeOptions(0)}</select></label><label>查找目标<input id="target-search" placeholder="输入建筑或设施名称"></label><div id="chosen" class="chosen"></div><div id="targets" class="target-list"></div><div class="inline"><label>优化目标<select id="strategy"><option value="distance">最短距离</option><option value="time">最短时间</option></select></label><label>交通方式<select id="mode"><option value="walk">步行</option><option value="${g.destination.kind === "校园" ? "bike" : "cart"}">${g.destination.kind === "校园" ? "仅自行车" : "仅电瓶车"}</option><option value="mixed">混合交通</option></select></label></div><div class="inline"><label>出发时段<select id="hour">${Array.from({ length: 24 }, (_, i) => `<option ${i === 12 ? "selected" : ""}>${i}</option>`).join("")}</select></label><label>多点算法<select id="method"><option value="auto">精确规划</option><option value="loop">闭环游览</option><option value="heuristic">近似游览</option></select></label></div><button class="primary full" id="plan">规划我的路线 →</button><p class="studio-note">单目标默认单程；多目标自动返回起点。最多30个目标。精确规划在超过12个目标时使用分支限界，搜索达到上限会提示。近似游览不保证最优。时段采用出发时静态拥挤快照。</p><div id="route-result" class="route-result"></div>`;
    renderTargets(g.nodes);
    let seq = 0;
    bind("#target-search", "input", async () => {
      const request = ++seq;
      const items = await api(
        params("/api/nodes", {
          dest_id: state.dest,
          q: $("#target-search").value,
        }),
      );
      if (request === seq && $("#targets") && state.map === g)
        renderTargets(items);
    });
    bind("#plan", "click", async () => {
      const b = $("#plan");
      b.disabled = true;
      state.route = null;
      drawMap();
      $("#route-result").textContent = "正在计算路线…";
      try {
        const r = await api("/api/route", {
          dest_id: state.dest,
          start: Number($("#start").value),
          targets: [...checkedTargets],
          strategy: $("#strategy").value,
          mode: $("#mode").value,
          hour: Number($("#hour").value),
          method: $("#method").value,
        });
        if (!b.isConnected) return;
        state.route = r;
        state.near = [];
        drawMap();
        const names = new Map(g.nodes.map((n) => [n.id, n.name]));
        $("#route-result").innerHTML =
          `<div><strong>${(r.distance / 1000).toFixed(2)}</strong> 公里　<strong>${(r.seconds / 60).toFixed(1)}</strong> 分钟</div><p class="subtle">${esc(r.algorithm)}</p><div class="route-steps">${r.order.map((i) => esc(names.get(i))).join(" → ")}</div><p class="subtle">${r.segments.length} 段道路 · ${[...new Set(r.segments.map((e) => ({ walk: "步行", bike: "自行车", cart: "电瓶车" })[e.mode]))].join(" + ")}</p>`;
        $("#route-result").innerHTML +=
          "<details><summary>逐段查看道路和交通方式</summary>" +
          r.segments
            .map(
              (e) =>
                `<p>${esc(names.get(e.u))} → ${esc(names.get(e.v))}<br>${{ walk: "步行", cart: "电瓶车", bike: "自行车" }[e.mode]} · ${e.length} 米 · 通行系数 ${e.congestion}</p>`,
            )
            .join("") +
          "</details>";
      } catch (err) {
        if (b.isConnected) $("#route-result").textContent = err.message;
      } finally {
        b.disabled = false;
      }
    });
  } else if (state.tab === "near") {
    $("#map-form").innerHTML =
      `<label>以此处为中心<select id="near-start">${nodeOptions(0)}</select></label><label>道路距离范围（米）<input id="radius" type="number" value="500" min="0" max="100000"></label><label>服务设施类别<select id="near-category"><option value="">全部服务设施</option>${g.categories.map((c) => `<option>${c}</option>`).join("")}</select></label><label>设施名称或类别<input id="near-q" placeholder="如：咖啡馆 / 卫生间"></label><button class="primary full" id="find-near">寻找周边设施 →</button><div id="near-result" class="route-result"></div>`;
    bind("#find-near", "click", async () => {
      const r = await api(
        params("/api/nearby", {
          dest_id: state.dest,
          start: $("#near-start").value,
          radius: $("#radius").value,
          category: $("#near-category").value,
          q: $("#near-q").value,
        }),
      );
      state.near = r.items;
      state.route = null;
      drawMap();
      $("#near-result").innerHTML =
        `<p class="subtle">找到 ${r.items.length} 处 · 按道路距离升序</p>` +
        r.items
          .map(
            (n) =>
              `<div class="near-item"><span>${esc(n.name)}</span><b>${n.distance} 米</b></div>`,
          )
          .join("");
    });
  } else {
    $("#map-form").innerHTML =
      `<p class="studio-note">修改一条有向道路的拥挤系数。实际速度 = 理想速度 × 拥挤系数。值越小越拥挤；反向道路独立设置。</p><label>起点<select id="traffic-u">${nodeOptions(0)}</select></label><label>道路终点<select id="traffic-v"></select></label><label>拥挤系数（0 &lt; c ≤ 1）<input id="congestion" type="number" min="0.01" max="1" step="0.01" value="0.8"></label><button class="primary full" id="save-traffic">更新道路数据</button>`;
    function roads() {
      const edges = g.edges.filter(
        (e) => e.u === Number($("#traffic-u").value),
      );
      $("#traffic-v").innerHTML = edges
        .map(
          (e) =>
            `<option value="${e.v}">${esc(g.nodes.find((n) => n.id === e.v).name)} / 当前 ${e.congestion}</option>`,
        )
        .join("");
    }
    roads();
    bind("#traffic-u", "change", roads);
    bind("#save-traffic", "click", async () => {
      const u = Number($("#traffic-u").value),
        v = Number($("#traffic-v").value),
        congestion = Number($("#congestion").value);
      await api("/api/traffic", { dest_id: state.dest, u, v, congestion });
      g.edges.find((e) => e.u === u && e.v === v).congestion = congestion;
      state.route = null;
      drawMap();
      roads();
      toast("拥挤系数已保存，重新规划即可比较路线");
    });
  }
}
let checkedTargets = new Set();
function chosenSummary() {
  const names = new Map(state.map.nodes.map((n) => [n.id, n.name]));
  $("#chosen").innerHTML =
    "已选 " +
    checkedTargets.size +
    " 处 " +
    [...checkedTargets]
      .map(
        (i) =>
          `<button data-drop="${i}" aria-label="取消${esc(names.get(i))}">${esc(names.get(i))} ×</button>`,
      )
      .join("");
  $$("[data-drop]").forEach(
    (b) =>
      (b.onclick = () => {
        checkedTargets.delete(+b.dataset.drop);
        const c = $('#targets input[value="' + b.dataset.drop + '"]');
        if (c) c.checked = false;
        chosenSummary();
      }),
  );
}
function renderTargets(nodes) {
  const previous = $("#targets input");
  if (previous)
    $$("#targets input").forEach((i) => {
      i.checked
        ? checkedTargets.add(Number(i.value))
        : checkedTargets.delete(Number(i.value));
    });
  $("#targets").innerHTML = nodes
    .filter(
      (n) =>
        !state.map.basemap ||
        n.category !== "路口" ||
        $("#target-search").value.trim(),
    )

    .map(
      (n) =>
        `<label class="check-row"><input type="checkbox" value="${n.id}" ${checkedTargets.has(n.id) ? "checked" : ""}>${esc(n.name)}<span class="muted">${esc(n.category)}</span></label>`,
    )
    .join("");
  $$("#targets input").forEach(
    (i) =>
      (i.onchange = () => {
        i.checked
          ? checkedTargets.add(Number(i.value))
          : checkedTargets.delete(Number(i.value));
        chosenSummary();
      }),
  );
  chosenSummary();
}
let viewBox = [-25, -25, 1050, 1050];
function drawMap() {
  const g = state.map,
    svg = $("#map-svg");
  if (!svg) return;
  const nodes = new Map(g.nodes.map((n) => [n.id, n]));
  const directions = new Set(g.edges.map((e) => e.u + "," + e.v));
  const selected = new Set(state.route?.order || []),
    near = new Set(state.near.map((n) => n.id));
  svg.innerHTML = g.basemap
    ? offlineMap(g, selected, near)
    : `<defs><marker id="route-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#d26d42"/></marker><marker id="road-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0 0L10 5L0 10z" fill="#bac8af"/></marker></defs><path d="M 150 -50 C 380 300 -50 600 300 1050" fill="none" stroke="#d4e1ce" stroke-width="95"/><path d="M -50 700 Q 700 560 1050 800" fill="none" stroke="#d6e4df" stroke-width="65"/>` +
      g.edges
        .filter((e) => e.u < e.v || !directions.has(e.v + "," + e.u))
        .map((e) => {
          const a = nodes.get(e.u),
            b = nodes.get(e.v);
          return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" class="road ${Math.abs(e.v - e.u) === 11 ? "oneway" : ""}" ${!directions.has(e.v + "," + e.u) ? 'marker-end="url(#road-arrow)"' : ""}/>`;
        })
        .join("") +
      (state.route?.segments || [])
        .map((e) => {
          const a = nodes.get(e.u),
            b = nodes.get(e.v);
          return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="#d26d42" stroke-width="5" stroke-linecap="round" marker-end="url(#route-arrow)" opacity=".9"><title>${esc(a.name)} → ${esc(b.name)}，${e.mode}，${e.length}米</title></line>`;
        })
        .join("") +
      g.nodes
        .map((n) => {
          const active = selected.has(n.id) || near.has(n.id);
          const color = active
            ? "#d26d42"
            : n.category === "建筑"
              ? "#638356"
              : n.category === "路口"
                ? "#c4cfb6"
                : "#c5935f";
          return `<g class="map-node" data-node="${n.id}"><circle cx="${n.x}" cy="${n.y}" r="${active ? 10 : n.category === "路口" ? 4 : 7}" fill="${color}" stroke="#fff" stroke-width="2"/><title>${esc(n.name)}（${esc(n.category)}）</title>${n.category === "建筑" || active ? `<text x="${n.x}" y="${n.y + 23}" text-anchor="middle" font-size="12" fill="#617453">${esc(n.name)}</text>` : ""}</g>`;
        })
        .join("");
  $$("[data-node]").forEach(
    (el) =>
      (el.onclick = () => {
        const n = nodes.get(Number(el.dataset.node));
        $("#map-tooltip").textContent =
          `${n.name} · ${n.category} — ${n.description}`;
        if ($("#start")) {
          $("#start").value = n.id;
          toast("当前位置已设为 " + n.name);
        }
        if ($("#near-start")) $("#near-start").value = n.id;
        if ($("#start") || $("#near-start")) {
          state.route = null;
          state.near = [];
          if ($("#route-result")) $("#route-result").textContent = "";
          if ($("#near-result")) $("#near-result").textContent = "";
          drawMap();
        }
      }),
  );
}
function setupMapInteractions() {
  viewBox = [-25, -25, 1050, 1050];
  const svg = $("#map-svg");
  const apply = () => svg.setAttribute("viewBox", viewBox.join(" "));
  function zoom(f, cx = 0.5, cy = 0.5) {
    const w = Math.max(200, Math.min(1800, viewBox[2] * f)),
      h = w;
    viewBox[0] += (viewBox[2] - w) * cx;
    viewBox[1] += (viewBox[3] - h) * cy;
    viewBox[2] = w;
    viewBox[3] = h;
    apply();
  }
  bind("#zoom-in", "click", () => zoom(0.8));
  bind("#zoom-out", "click", () => zoom(1.25));
  bind("#zoom-reset", "click", () => {
    viewBox = [-25, -25, 1050, 1050];
    apply();
  });
  svg.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      zoom(
        e.deltaY > 0 ? 1.1 : 0.9,
        (e.clientX - r.left) / r.width,
        (e.clientY - r.top) / r.height,
      );
    },
    { passive: false },
  );
  let drag;
  svg.addEventListener("pointerdown", (e) => {
    if (e.target.closest(".map-node")) return;
    drag = [e.clientX, e.clientY, ...viewBox];
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const r = svg.getBoundingClientRect();
    viewBox[0] = drag[2] - ((e.clientX - drag[0]) * viewBox[2]) / r.width;
    viewBox[1] = drag[3] - ((e.clientY - drag[1]) * viewBox[3]) / r.height;
    apply();
  });
  svg.addEventListener("pointerup", () => (drag = null));
}
async function diaries(serial) {
  if (serial !== renderSerial) return;
  $("#view").innerHTML =
    `<div class="page"><div class="page-title"><div><span class="eyebrow green">STORIES WORTH KEEPING</span><h2>把走过的路，写成故事。</h2><p>遇见他人的风景，也留下自己的旅行记忆。</p></div><button class="primary" id="new-diary">＋ 写日记</button></div><form class="toolbar" id="diary-search"><input id="diary-q" placeholder="正文全文检索，空格连接多个关键词" aria-label="全文检索"><input id="diary-title" placeholder="日记标题精确查询" aria-label="精确标题"><input id="diary-dest" list="destination-hints" placeholder="目的地名称或城市" aria-label="日记目的地"><datalist id="destination-hints">${state.allDest.map((d) => `<option value="${esc(d.name)}"></option>`).join("")}</datalist><select id="diary-sort" aria-label="日记排序"><option value="heat">按浏览热度</option><option value="rating">按评分</option><option value="interest">按我的兴趣</option></select><select id="diary-k" aria-label="日记数量"><option>10</option><option>30</option><option>100</option><option>500</option></select><button class="primary">检索</button></form><div class="section-line"><h3>旅途的片段</h3><span id="diary-count"></span></div><div id="diary-list" class="diary-grid"></div><div id="pager" class="modal-actions"></div><div class="algorithm-note">精确标题使用手写哈希表；全文使用字 / 二元组倒排索引筛选，再用 KMP 验证。浏览一次增加一次热度，每个账号对每篇日记仅保留一条有效评分。</div></div>`;
  bind("#new-diary", "click", () => editDiary());
  bind("#diary-search", "submit", (e) => {
    e.preventDefault();
    return loadDiaries();
  });
  await loadDiaries();
}
async function loadDiaries(page = 1) {
  const r = await api(
    params("/api/diaries", {
      q: $("#diary-q").value,
      title: $("#diary-title").value,
      destination: $("#diary-dest").value,
      page,
      sort: $("#diary-sort").value,
      limit: $("#diary-k").value,
    }),
  );
  if (!$("#diary-count")) return;
  const pages = Math.max(1, Math.ceil(r.total / Number($("#diary-k").value)));
  $("#pager").innerHTML =
    `<button id="prev-page" class="secondary" ${page <= 1 ? "disabled" : ""}>上一页</button><span>第 ${page} / ${pages} 页</span><button class="secondary" id="next-page" ${page >= pages ? "disabled" : ""}>下一页</button>`;
  bind("#prev-page", "click", () => loadDiaries(page - 1));
  bind("#next-page", "click", () => loadDiaries(page + 1));
  $("#diary-count").textContent =
    `${r.total} 篇匹配 · 展示 ${r.items.length} 篇`;
  $("#diary-list").innerHTML =
    r.items
      .map(
        (d) =>
          `<article class="panel diary-card" tabindex="0" role="button" data-diary="${d.id}"><div class="diary-topline"><span>${esc(d.destination)}</span><span>${d.created.slice(0, 10)}</span></div><h3>${esc(d.title)}</h3><p>${esc(d.preview)}…</p><div class="tags">${tagsHTML(d.tags)}</div><div class="diary-footer"><span>◎ ${esc(d.author_name)}</span><span>◉ ${d.heat}　<span class="rating">★ ${d.rating.toFixed(1)}</span></span></div></article>`,
      )
      .join("") ||
    '<div class="empty">没有匹配的故事，试试其他关键词，或写下第一篇。</div>';
  $$("[data-diary]").forEach((b) => {
    b.onclick = () =>
      openDiary(Number(b.dataset.diary)).catch((e) => toast(e.message));
    b.onkeydown = (e) => {
      if (e.key === "Enter") b.click();
    };
  });
}
function mediaHTML(ids) {
  return ids
    .map((mid) =>
      /\.(mp4|webm)$/.test(mid)
        ? `<video src="/media/${esc(mid)}" controls></video>`
        : `<a href="/media/${esc(mid)}" target="_blank" rel="noopener"><img src="/media/${esc(mid)}" alt="旅行照片"></a>`,
    )
    .join("");
}
async function openDiary(id) {
  const d = await api("/api/diary?id=" + id);
  modal(
    modalHead(d.title) +
      `<div class="diary-topline"><span>${esc(d.author_name)} / ${esc(d.destination)}</span><span>浏览 ${d.heat} · 评分 ${d.rating.toFixed(2)}（${d.rating_count}人）</span></div><div class="tags">${tagsHTML(d.tags)}</div><div class="diary-content">${esc(d.content)}</div><div class="media-grid">${mediaHTML(d.media)}</div><div class="algorithm-note">Huffman 存储：${d.compression.raw} → ${d.compression.packed} 字节（含频率表），比值 ${d.compression.ratio}。<a href="/api/compressed?id=${id}" download>下载 .huf</a></div><div class="modal-actions"><select id="rate-score" aria-label="日记评分" style="width:150px">${[1, 2, 3, 4, 5].map((s) => `<option value="${s}" ${s === (d.my_rating || 5) ? "selected" : ""}>${s} 星</option>`).join("")}</select><button class="primary" id="rate-diary">${d.my_rating ? "更新我的评分" : "为日记评分"}</button>${d.author === state.user.id ? '<button class="secondary" id="edit-diary">编辑</button><button class="secondary danger" id="delete-diary">删除</button>' : ""}</div>`,
  );
  bind("#rate-diary", "click", async () => {
    await api("/api/rate", { id, score: Number($("#rate-score").value) });
    toast("评分已保存，同一账号不会重复计分");
    $("#modal").close();
    await loadDiaries();
  });
  bind("#edit-diary", "click", () => {
    $("#modal").close();
    editDiary(d);
  });
  bind("#delete-diary", "click", () => {
    modal(
      modalHead("删除这篇日记？") +
        '<p>删除后正文、检索索引和评分将一起移除。</p><button class="primary danger" id="confirm-delete">确认删除</button>',
    );
    bind("#confirm-delete", "click", async () => {
      await api("/api/diary/delete", { id });
      $("#modal").close();
      await loadDiaries();
      toast("日记已删除");
    });
  });
}
function editDiary(d = {}) {
  state.media = [...(d.media || [])];
  modal(
    modalHead(d.id ? "编辑旅行日记" : "写一篇旅行日记") +
      `<form id="editor"><label>日记标题<input id="edit-title" maxlength="100" required value="${esc(d.title || "")}"></label><label>目的地<select id="edit-dest">${destOptions(d.dest_id || state.dest)}</select></label><label>故事正文<textarea id="edit-content" rows="8" maxlength="100000" required placeholder="今天看到了什么，想留下什么？">${esc(d.content || "")}</textarea></label><div class="tags">${TAGS.map((t) => `<label class="check-row"><input name="edit-tag" type="checkbox" value="${t}" ${(d.tags || []).includes(t) ? "checked" : ""}>${t}</label>`).join("")}</div><label>照片或视频（每个不超过20MB）<input id="edit-upload" type="file" accept="image/jpeg,image/png,image/gif,image/webp,video/mp4,video/webm" multiple></label><div class="media-grid" id="edit-media"></div><button class="primary" id="save-diary">保存到我的日记</button></form>`,
  );
  const refresh = () => {
    $("#edit-media").innerHTML = state.media
      .map(
        (mid) =>
          `<div class="media-wrap">${mediaHTML([mid])}<button type="button" class="remove-media" data-remove="${esc(mid)}" aria-label="移除附件">×</button></div>`,
      )
      .join("");
    $$("[data-remove]").forEach(
      (b) =>
        (b.onclick = () => {
          state.media = state.media.filter((i) => i !== b.dataset.remove);
          refresh();
        }),
    );
  };
  refresh();
  bind("#edit-upload", "change", async () => {
    const button = $("#save-diary");
    button.disabled = true;
    try {
      for (const file of $("#edit-upload").files) {
        if (state.media.length >= 10) throw Error("最多10个附件");
        const media = await upload(file);
        state.media.push(media.id);
        refresh();
      }
    } finally {
      button.disabled = false;
    }
  });
  bind("#editor", "submit", async (e) => {
    e.preventDefault();
    $("#save-diary").disabled = true;
    try {
      await api("/api/diary", {
        id: d.id || 0,
        title: $("#edit-title").value,
        content: $("#edit-content").value,
        dest_id: Number($("#edit-dest").value),
        tags: $$('input[name="edit-tag"]:checked').map((i) => i.value),
        media: state.media,
      });
      $("#modal").close();
      await loadDiaries();
      toast("旅行日记已保存，并更新检索索引");
    } finally {
      if ($("#save-diary")) $("#save-diary").disabled = false;
    }
  });
}
async function upload(file) {
  if (file.size > 20_000_000) throw Error("单个文件不能超过20MB");
  const data = await new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",")[1]);
    r.onerror = reject;
    r.readAsDataURL(file);
  });
  return api("/api/upload", { name: file.name, mime: file.type, data });
}
async function lab(serial) {
  const conf = await api("/api/ai-config");
  if (serial !== renderSerial) return;
  state.labMedia = [];
  $("#view").innerHTML =
    `<div class="page"><div class="page-title"><div><span class="eyebrow green">TURN MEMORIES INTO MOTION</span><h2>让照片，再次出发。</h2><p>把旅行照片和文字，变成一段可以带走的动态记忆。</p></div></div><div class="lab-layout"><section class="panel"><h3>你的旅行素材</h3><label>旅途描述<textarea id="anim-text" rows="5" maxlength="4000" placeholder="描述目的地、沿途景色和你的心情…"></textarea></label><div class="upload-zone">＋ 添加最多4张旅行照片<input type="file" id="anim-upload" accept="image/jpeg,image/png,image/webp" multiple></div><div id="anim-media" class="media-grid"></div><label>生成方式<select id="anim-provider"><option value="offline">离线模板动画</option><option value="local" ${conf.local ? "" : "disabled"}>本地 AI 看图生成 · SmolVLM ${conf.local ? "" : "（缺少模型文件）"}</option><option value="model" ${conf.configured ? "" : "disabled"}>云端模型分镜 ${conf.configured ? "· " + esc(conf.model) : "· 尚未配置"}</option></select></label><p class="studio-note">本地 AI 模式从照片生成英文画面描述，按景物选择平移或推拉镜头。每行旅途文字对应一幕标题。模板模式无需模型。选择云端模型后才会向配置的服务发送所选素材。</p><button class="primary full" id="generate-animation">生成旅行动画 →</button></section><section class="panel"><div class="section-line"><h3>动态记忆预览</h3><span>GIF / 640 × 400</span></div><div class="preview-box" id="anim-preview"><div><span style="font-size:50px">⌁</span><p>你的下一段动态记忆，<br>从这里开始。</p></div></div><div id="anim-scenes"></div><p class="studio-note">${conf.deepseek ? "已启用 DeepSeek。只有选择云端模型并点击生成后，所选照片与文字才会发送到 DeepSeek。" : "可使用 DeepSeek 启动脚本启用云端中文分镜。默认使用本地功能。"}</p></section></div></div>`;
  bind("#anim-upload", "change", async () => {
    const b = $("#generate-animation");
    b.disabled = true;
    try {
      for (const file of $("#anim-upload").files) {
        if (state.labMedia.length >= 4) throw Error("最多选择4张照片");
        state.labMedia.push((await upload(file)).id);
      }
      $("#anim-media").innerHTML = mediaHTML(state.labMedia);
    } finally {
      b.disabled = false;
    }
  });
  bind("#generate-animation", "click", async () => {
    const b = $("#generate-animation");
    b.disabled = true;
    b.textContent = "正在生成，请稍候…";
    try {
      const r = await api("/api/animation", {
        description: $("#anim-text").value,
        media: state.labMedia,
        provider: $("#anim-provider").value,
      });
      $("#anim-preview").innerHTML =
        `<img src="${esc(r.url)}" alt="生成的旅行分镜动画">`;
      $("#anim-scenes").innerHTML =
        '<p class="studio-note">' +
        r.scenes
          .map((s, i) => `${i + 1}. ${esc(s.title)}：${esc(s.caption)}`)
          .join("<br>") +
        `</p><a class="primary" href="${esc(r.url)}" download="旅行记忆.gif">下载 GIF 动画 ↓</a>`;
      $("#anim-scenes").innerHTML +=
        '<button class="secondary" id="draft-from-film">生成日记草稿</button>';
      bind("#draft-from-film", "click", async () => {
        const description = $("#anim-text").value;
        const photos = [...state.labMedia];
        const caption = [...new Set(r.scenes.map((s) => s.caption))].join("\n");
        const destination = state.allDest.find((d) => d.id === state.dest);
        await navigate("diaries");
        editDiary({
          title: (destination?.name || "旅行") + " · 影像日记",
          dest_id: state.dest,
          content: [description, caption].filter(Boolean).join("\n\n"),
          media: [...photos, r.id],
        });
      });
      toast(
        r.provider === "offline" ? "离线模板动画已生成" : "模型分镜动画已生成",
      );
    } finally {
      b.disabled = false;
      b.textContent = "生成旅行动画 →";
    }
  });
}
async function about(serial) {
  const s = await api("/api/stats");
  if (serial !== renderSerial) return;
  $("#view").innerHTML =
    `<div class="page"><div class="page-title"><div><span class="eyebrow green">BUILT ON DATA STRUCTURES</span><h2>每一段路线，都有算法可循。</h2><p>数据规模、核心算法与实现边界，清晰可查。</p></div></div>${statsHTML(s)}<section class="panel"><h3>核心算法一览</h3><table class="data-table"><thead><tr><th>功能</th><th>自行实现的数据结构 / 算法</th><th>时间复杂度 / 说明</th></tr></thead><tbody>${[
      [
        "目的地与日记 Top-K",
        "最小二叉堆 + 归并排序",
        "O(n log K + K log K)，不全量排序",
      ],
      ["标题精确查找", "开放寻址哈希表", "平均 O(1)，最坏 O(n)；标题长度另计"],
      [
        "名称、类别、正文检索",
        "字 / 二元组倒排索引 + KMP",
        "与倒排表和候选正文长度有关；高频词最坏线性",
      ],
      [
        "最短路径与周边设施",
        "有向邻接表 + 堆 Dijkstra",
        "O((V+E) log V)；周边排序 O(m log m)",
      ],
      ["多点闭环游览", "Held–Karp 动态规划", "O(t²·2ᵗ)，≤12个目标精确"],
      [
        "较多目标闭环",
        "最近邻 + 有向 2-opt",
        "精确模式采用分支限界，近似模式最多改进20轮",
      ],
      [
        "无损日记存储",
        "字节频率表 + Huffman 树",
        "O(L + σ log σ)，频率表计入文件大小",
      ],
    ]
      .map((r) => "<tr>" + r.map((c) => `<td>${c}</td>`).join("") + "</tr>")
      .join(
        "",
      )}</tbody></table></section><div class="about-grid" style="margin-top:20px"><section class="panel"><h3>路网与数据来源</h3><p>其中 ${s.osm_count} 张地图来自 OpenStreetMap 公开路网，保留了道路折线、建筑轮廓和服务设施。其余为教学样例。<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap 贡献者 · ODbL 1.0</a></p><p>通行权限、速度和拥挤系数是教学参数。数据与媒体保存在程序旁 data 文件夹；请勿删除以免丢失新增日记。</p></section><section class="panel"><h3>验证与扩展</h3><p>运行 source_code/tests 中的自动测试；运行 tools/benchmark.py 可比较堆Top-K与全量归并排序、Dijkstra与Bellman–Ford、精确与近似多点路线。</p><p>真实道路数据可按 document 中的JSON格式批量导入。算法性能结果、需求逐条对应、用户手册及报告均随源码交付。本地双模型的同题回答和计时保存在实验记录中。</p></section></div></div>`;
}
(async () => {
  try {
    await enter(await api("/api/me"));
  } catch {
    showLogin();
  }
})();
