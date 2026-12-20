// Keep a stable first visible work when the queue adds new results.
const strip = { tab: 0, anchor: "", offset: 0, key: "", missing: new Set() };
const filters = [
  () => true,
  (j) => isPic(j.cfg),
  (j) => !isPic(j.cfg),
  (j) => j.liked,
];
const works = () => done().filter(filters[strip.tab]);
const modelName = (c) =>
  isPic(c)
    ? "H3-Image · " + (c.image_model || "INT8")
    : c.video_model || "FL2VA";
const fileName = (j) => j.output_name || j.id + ext(j.id);
function followLatest(old) {
  const first = done()[0];
  return (
    first &&
    first.id !== old?.id &&
    !strip.tab &&
    !strip.offset &&
    (!selected || selected === old?.id) &&
    document.querySelector("#player video")?.paused !== false &&
    $("drawer").hidden &&
    $("zoom").hidden &&
    $("menu").hidden
  );
}
function locateWork(id) {
  if (!filters[strip.tab](find(id))) strip.tab = 0;
  const list = works(),
    i = list.findIndex((j) => j.id === id);
  const start = list.findIndex((j) => j.id === strip.anchor);
  if (start < 0 || i < start || i >= start + 4)
    strip.anchor = list[Math.floor(i / 4) * 4]?.id || "";
}
function reconcile() {
  const list = works();
  if (selected && !list.some((j) => j.id === selected)) {
    selected = "";
    $("player").innerHTML = emptyPlayer;
    ["menu", "zoom", "drawer"].forEach(hidePanel);
  }
  if (!selected && list.length)
    return play(list[Math.min(strip.offset, list.length - 1)].id, false);
  gallery();
}
function gallery() {
  const list = works(),
    j = find(selected);
  for (const id of [
    "reuse",
    "like",
    "download",
    "extend",
    "removeWork",
    "info",
  ])
    $(id).disabled = !j;
  $("like").classList.toggle("liked", !!j?.liked);
  $("like").title = j?.liked ? "取消收藏" : "收藏";
  $("workLabel").textContent = j
    ? [modelName(j.cfg), resLabel(j.cfg)].join(" · ")
    : "";
  document.querySelectorAll("#filters .tabs button").forEach((b, i) => {
    b.classList.toggle("onTab", i === strip.tab);
    b.setAttribute("aria-pressed", String(i === strip.tab));
  });
  const index = list.findIndex((item) => item.id === strip.anchor);
  const start = (strip.offset =
    index >= 0 ? index : Math.max(0, Math.min(strip.offset, list.length - 4)));
  const page = list.slice(start, start + 4);
  strip.anchor = page[0]?.id || "";
  $("range").textContent = list.length
    ? start + 1 + "–" + (start + page.length) + " / " + list.length
    : "0 / 0";
  $("prev").disabled = !start;
  $("next").disabled = start + 4 >= list.length;
  $("latest").disabled = !list.length;
  for (const id of data.missing_previews || []) strip.missing.add(id);
  for (const id of data.present_previews || []) strip.missing.delete(id);
  const key = JSON.stringify(
    page.map((o) => [o.id, o.liked, strip.missing.has(o.id)]),
  );
  const r = $("recent");
  if (key !== strip.key) {
    strip.key = key;
    r.replaceChildren();
    if (!page.length) r.innerHTML = '<div class="empty">暂无作品</div>';
    for (const o of page) {
      const b = document.createElement("button"),
        pic = isPic(o.cfg);
      b.className = "thumb";
      b.title = fileName(o);
      const img = new Image();
      img.alt = "正在加载";
      img.dataset.kind = pic ? "image" : "video";
      img.onerror = () => {
        img.alt = "预览不可用";
        // A still-running 1.3.1 server can serve the updated static UI.
        if (
          data.missing_previews === undefined &&
          /^[a-f0-9]{32}$/.test(o.id)
        ) {
          img.onerror = null;
          if (pic) img.src = mediaRoot + o.id + ".png";
          else {
            const video = document.createElement("video");
            video.muted = true;
            video.preload = "metadata";
            video.src = mediaRoot + o.id + ".mp4#t=0.1";
            img.replaceWith(video);
          }
        }
      };
      if (!strip.missing.has(o.id))
        img.src = "/api/thumbnail/" + encodeURIComponent(o.id) + scopeQuery;
      else img.alt = "原文件缺失";
      b.innerHTML =
        (pic ? "" : "<i>▶ 视频</i>") +
        (o.liked ? "<b>★</b>" : "") +
        "<span>" +
        esc(resLabel(o.cfg) || "") +
        "</span>";
      b.prepend(img);
      b.onclick = () => play(o.id);
      b.oncontextmenu = (e) => {
        e.preventDefault();
        play(o.id);
        openWorkMenu(e, o);
      };
      r.append(b);
    }
  }
  r.querySelectorAll("button").forEach((b, i) =>
    b.classList.toggle("sel", page[i].id === selected),
  );
}
function slide(count) {
  const list = works(),
    n = strip.offset + count;
  if (n >= list.length || (!strip.offset && count < 0)) return;
  strip.anchor = list[Math.max(0, n)]?.id || "";
  gallery();
  $("recent").animate(
    [
      { transform: "translateX(" + Math.sign(count) * 5 + "%)", opacity: 0.6 },
      {},
    ],
    { duration: 180 },
  );
}
function initGallery() {
  const r = $("recent");
  $("info").onclick = workDetails;
  $("prev").onclick = () => slide(-4);
  $("next").onclick = () => slide(4);
  $("latest").onclick = () => {
    strip.anchor = "";
    strip.offset = 0;
    if (works().length) play(works()[0].id);
  };
  document.querySelectorAll("#filters .tabs button").forEach(
    (b, i) =>
      (b.onclick = () => {
        strip.tab = i;
        strip.anchor = "";
        strip.offset = 0;
        if (works().length) play(works()[0].id);
        else reconcile();
      }),
  );
  let lastWheel = 0;
  r.onwheel = (e) => {
    if (!e.deltaY) return;
    e.preventDefault();
    if (Date.now() - lastWheel > 160) {
      lastWheel = Date.now();
      const k = Math.sign(e.deltaY);
      if (!$(k > 0 ? "next" : "prev").disabled) slide(k);
    }
  };
  r.ondragstart = (e) => e.preventDefault();
  r.onpointerdown = (e) => {
    if (e.button !== 0) return;
    const start = e.clientX;
    r.onpointermove = (u) => {
      if (u.buttons === 1 && Math.abs(u.clientX - start) > 20)
        r.setPointerCapture(u.pointerId);
    };
    r.onpointerup = (u) => {
      r.onpointermove = null;
      if (r.hasPointerCapture(u.pointerId)) {
        const k = Math.sign(start - u.clientX);
        if (k && !$(k > 0 ? "next" : "prev").disabled) slide(k);
      }
    };
  };
  $("player").ondblclick = () => {
    if (selected && picId(selected)) openZoom();
  };
  document.addEventListener("pointerdown", (e) => {
    if (!$("menu").contains(e.target)) $("menu").hidden = true;
  });
  document.addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]")) return;
    if (e.key === "Escape") {
      for (const id of ["zoom", "menu", "drawer"])
        if (!$(id).hidden) {
          hidePanel(id);
          break;
        }
    } else if (!$("zoom").hidden && ["ArrowLeft", "ArrowRight"].includes(e.key))
      moveImage(e.key === "ArrowLeft" ? -1 : 1);
  });
}
function hidePanel(id) {
  $(id).hidden = true;
  $(id).replaceChildren();
}
async function copyValue(value) {
  try {
    await navigator.clipboard.writeText(String(value));
    toast("已复制");
  } catch {
    toast("复制失败，请检查剪贴板权限");
  }
}
function openWorkMenu(e, j) {
  const m = $("menu");
  m.replaceChildren();
  for (const [label, fn] of [
    ["复制种子", () => copyValue(j.cfg.seed ?? "")],
    ["复制提示词", () => copyValue(j.cfg.prompt)],
    ["复用参数", () => reuse(j.id)],
    ["打开所在目录", () => post(j.id + "/folder")],
    [j.liked ? "取消收藏" : "收藏", () => $("like").click()],
    ["下载", () => $("download").click()],
    ["删除", () => deleteWork(j.id)],
  ]) {
    const b = document.createElement("button");
    b.textContent = label;
    b.onclick = async () => {
      hidePanel("menu");
      if (j.id !== selected) return;
      try {
        await fn();
      } catch (err) {
        toast(err.message);
      }
    };
    m.append(b);
  }
  m.hidden = false;
  m.style.left = Math.min(e.clientX, innerWidth - m.offsetWidth - 10) + "px";
  m.style.top = Math.min(e.clientY, innerHeight - m.offsetHeight - 10) + "px";
}
function workDetails() {
  const j = find(selected);
  if (!j) return;
  const c = j.cfg,
    d = $("drawer"),
    refs = [
      ...new Set(
        [
          c.first,
          c.last,
          ...(c.images || []),
          ...(c.videos || []),
          ...(c.audios || []),
          c.source && c.source + ".mp4",
        ].filter(Boolean),
      ),
    ];
  d.hidden = false;
  const rows = {
    生成时间:
      j.end || j.created
        ? new Date((j.end || j.created) * 1000).toLocaleString()
        : "—",
    执行耗时: j.end && j.start ? time(j.end - j.start) : "—",
    模型: modelName(c),
    分辨率: [resLabel(c), c.ratio].filter(Boolean).join(" · "),
    生成方式: c.mode,
    采样步数: c.steps,
    ...(!isPic(c)
      ? { 速度: c.speed, 声音: c.sound, 时长: c.duration && c.duration + " 秒" }
      : {}),
  };
  d.innerHTML = `<div class="gallery-row"><h2>作品信息</h2><button class="push" id="closeWork">关闭</button></div>
<p>${esc(fileName(j))}</p><p id="workPath">读取中…</p>
<div class="meta">${Object.entries(rows)
    .map(([k, v]) => `<div><small>${k}</small>${esc(v ?? "—")}</div>`)
    .join("")}</div>
<p>随机种子　${esc(c.seed ?? "—")} <button id="copySeed">复制种子</button></p><hr>
<h3>原始提示词</h3><p>${esc(c.original_prompt || c.prompt || "—")}</p>
${c.original_prompt ? `<h3>AI 扩写</h3><p>${esc(c.prompt)}</p>` : ""}
<h3>参考素材</h3>${refs.map((n) => `<p><a href="${mediaRoot + encodeURIComponent(n)}" target="_blank" rel="noopener">${esc(n)}</a></p>`).join("") || "无"}`;
  $("closeWork").onclick = () => hidePanel("drawer");
  $("copySeed").onclick = () => copyValue(c.seed ?? "");
  const path = $("workPath");
  post(j.id + "/info")
    .then((o) => {
      path.textContent =
        o.path +
        " · " +
        (o.size == null ? "原文件缺失" : (o.size / 1048576).toFixed(2) + " MB");
    })
    .catch((err) => (path.textContent = err.message));
}
function moveImage(k) {
  const pics = works().filter((j) => isPic(j.cfg));
  const next = pics[pics.findIndex((j) => j.id === selected) + k];
  if (next) {
    play(next.id);
    openZoom();
  }
}
function openZoom() {
  const z = $("zoom"),
    btn = (id, t, i) =>
      `<button id="${id}" title="${t || i}">${icon(i)}${t}</button>`;
  let x = 0,
    y = 0,
    scale = 1;
  function paint() {
    let im = $("large");
    im.style.transform = `translate(-50%,-50%) translate(${x}px,${y}px) scale(${scale})`;
    $("pct").textContent = Math.round(scale * 100) + "%";
  }

  z.hidden = false;
  z.innerHTML = `<img draggable="false" id="large" src="${mediaRoot + encodeURIComponent(selected)}.png"><div class="tools">${esc(fileName(find(selected)))}<div class="space"></div>${btn("exitZoom", "关闭", "x")}</div><div class="tools" id="scale">${btn("fit", "适应窗口", "maximize")}${btn("minus", "", "minus")}<span id="pct"></span>${btn("plus", "", "plus")}${btn("actual", "原始大小", "scan")}</div><button class="side" style="left:2%" id="backPic">❮</button><button class="side" style="right:2%" id="forwardPic">❯</button>`;
  let im = $("large");
  im.onload = $("fit").onclick = () => {
    if (!im.naturalWidth || im !== $("large")) return;
    x = y = 0;
    scale = Math.min(
      innerWidth / im.naturalWidth,
      innerHeight / im.naturalHeight,
    );
    paint();
  };
  $("actual").onclick = () => {
    scale = 1;
    x = y = 0;
    paint();
  };
  $("exitZoom").onclick = () => hidePanel("zoom");
  im.onpointerdown = (e) => {
    im.setPointerCapture(e.pointerId);
    im.onpointermove = (u) => {
      x += u.movementX;
      y += u.movementY;
      paint();
    };
    im.onpointerup = () => (im.onpointermove = null);
  };
  for (let [id, k] of [
    ["plus", 1],
    ["minus", -1],
  ])
    $(id).onclick = () => {
      scale = Math.max(0.1, Math.min(5, scale * 1.25 ** k));
      paint();
    };
  im.onerror = () => {
    if (im !== $("large")) return;
    hidePanel("zoom");
    toast("原图不可用");
  };
  z.onwheel = (e) => {
    e.preventDefault();
    $(e.deltaY > 0 ? "minus" : "plus").click();
  };
  $("backPic").onclick = () => moveImage(-1);
  $("forwardPic").onclick = () => moveImage(1);
  icons();
}
