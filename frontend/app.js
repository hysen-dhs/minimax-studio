const $ = (id) => document.getElementById(id),
  icon = (n) => '<i data-lucide="' + n + '"></i>',
  icons = () => lucide.createIcons(),
  esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");
let expanding = false, expansionId = "", expansionStart = 0;
function expansionStatus() {
  const elapsed = Math.floor((Date.now() - expansionStart) / 1000);
  const clock = [Math.floor(elapsed / 60), elapsed % 60].map(v => String(v).padStart(2,"0")).join(":");
  $("expand").textContent = expanding ? "扩写中 " + clock : data.pe_busy ? "扩写中…" : "AI 扩写";
  $("stopExpansion").hidden = !expanding;
  $("opt").hidden = cfg.mode === "文生图" && (!cfg.original_prompt || expanding);
  $("opt").textContent = cfg.mode === "文生图" ? "撤销扩写" : "模板润色";
  $("opt").title = cfg.mode === "文生图" ? "恢复扩写前的原文" : "本地模板润色，可撤销";
}
let data = { jobs: [], assets: [] },
  selected = "",
  view = -1,
  slot = "first",
  timer,
  paused = false;
const names = [
    "视频创作",
    "素材库",
    "任务队列",
    "历史记录",
    "系统监控",
    "设置",
    "选择素材",
  ],
  symbols = ["video", "images", "layers", "history", "monitor"];
$("nav").innerHTML = symbols
  .map(
    (s, i) =>
      '<button title="' +
      names[i] +
      '" class="' +
      (!i ? "active" : "") +
      '" onclick="panel(' +
      i +
      ')">' +
      icon(s) +
      names[i] +
      (i == 2 ? '<small id="badge">0</small>' : "") +
      "</button>",
  )
  .join("");
const versionButton = document.createElement("button");
versionButton.id = "studioVersion";
versionButton.title = "查看版本说明";
versionButton.textContent = "版本说明";
$("nav").append(versionButton);

async function loadVersion() {
  try {
    const response = await fetch("/api/version", { cache: "no-store" });
    if (!response.ok) throw Error();
    const { version, history } = await response.json();
    const releases = history.map(({ version: number, date, changes }) => {
      const group = document.createElement("section");
      const title = document.createElement("h3");
      title.textContent = (version === number ? "当前版本 " : "") + "v" + number;
      const time = document.createElement("time");
      time.textContent = date;
      title.append(time);
      const list = document.createElement("ul");
      for (const change of changes) {
        const li = document.createElement("li");
        li.textContent = change;
        list.append(li);
      }
      group.append(title, list);
      return group;
    });
    $("releaseList").replaceChildren(...releases);
    versionButton.textContent = "Studio v" + version;
    return true;
  } catch {
    versionButton.textContent = "版本说明";
    return false;
  }
}
versionButton.onclick = async () => {
  if (!$("releaseList").childElementCount && !(await loadVersion()))
    return toast("无法读取版本信息，请检查 Studio 服务");
  $("releaseDialog").showModal();
};
loadVersion();

const options = {
  mode: ["文生视频", "图生视频", "首尾帧"],
  res: ["480P", "720P", "1080P"],
  ratio: ["16:9", "9:16", "1:1"],
  duration: [5, 10, 15, 20, 25, 30],
  speed: ["标准", "极速", "超极速"],
  sound: ["模型原声", "仅环境音", "完全静音"],
};
let cfg = {
  mode: "文生视频",
  res: "720P",
  ratio: "16:9",
  duration: 5,
  speed: "标准",
  first: "",
  last: "",
};
const videoModes = options.mode,
  videoRes = options.res;
const isPic = (c) => ["文生图", "图片编辑"].includes(c?.mode);
const picId = (id) => isPic(find(id)?.cfg);
const ext = (id) => (picId(id) ? ".png" : ".mp4");
const navImage = document.createElement("button");
navImage.innerHTML = icon("image") + "图片创作";
navImage.title = "图片创作";
navImage.onclick = () => switchType(true);
$("nav").firstElementChild.after(navImage);
let videoSteps = 20;
function switchType(pic) {
  if (pic === isPic(cfg)) return;
  quantity = 1;
  customQty = false;
  if (pic && cfg.speed === "标准") videoSteps = $("steps").value;
  cfg.images = []; cfg.videos = []; cfg.audios = [];
  cfg.first = cfg.last = "";
  cfg.video_model = "FL2VA";
  delete cfg.original_prompt;
  cfg.mode = pic ? "文生图" : "文生视频";
  cfg.res = pic ? "2K" : "720P";
  cfg.speed = "标准";
  if (
    $("prompt").value === $("prompt").defaultValue ||
    !$("prompt").value.trim() ||
    $("prompt").value === "晨雾笼罩山湖，木舟停在岸边，清晨的暖光穿过薄雾。"
  )
    $("prompt").value = pic
      ? "晨雾笼罩山湖，木舟停在岸边，清晨的暖光穿过薄雾。"
      : $("prompt").defaultValue;
  $("steps").value = pic ? 6 : videoSteps;
  draw();
}
function sizeError() {
  if (cfg.res !== "自定义") return "";
  const { width: w, height: h } = cfg;
  if (![w, h].every((n) => Number.isInteger(n) && n >= 512 && n <= 8192))
    return "宽高各需 512–8192 的整数";
  if (Math.max(w, h) > 4 * Math.min(w, h)) return "长边最多为短边的 4 倍";
  if (Math.ceil(w / 32) * Math.ceil(h / 32) * 1024 > 20000000)
    return "对齐画布超过 2000 万像素";
  return "";
}
function customInfo() {
  const { width: w, height: h } = cfg;
  const msg =
    sizeError() ||
    [
      w + " × " + h + " px",
      ((w * h) / 1e6).toFixed(2) + " MP",
      w % 32 || h % 32 ? "居中裁边" : "原尺寸",
    ].join(" · ");
  $("size").textContent = $("dimensions").textContent = msg;
  $("dimensions").style.color = sizeError() ? "#ff967e" : "";
  availability();
}
function customControls() {
  cfg.width ??= 1920;
  cfg.height ??= 1080;
  const box = $("ratio");
  box.previousElementSibling.textContent = "宽 × 高";
  box.classList.add("custom");
  box.innerHTML =
    '<input id="width" type="number" aria-label="宽度" min="512" max="8192"><button type="button" id="swap" title="交换宽高">⇄</button><input id="height" type="number" aria-label="高度" min="512" max="8192"><small id="dimensions" aria-live="polite"></small>';
  for (const key of ["width", "height"]) {
    $(key).value = cfg[key];
    $(key).oninput = () => {
      cfg[key] = Number($(key).value);
      customInfo();
    };
  }
  $("swap").onclick = () => {
    [cfg.width, cfg.height] = [cfg.height, cfg.width];
    draw();
  };
  customInfo();
}
const resLabel = (c) => (c.res === "自定义" ? c.width + "×" + c.height : c.res);
let quantity = 1,
  customQty = false;
function drawQuantity() {
  const unit = isPic(cfg) ? "张" : "条";
  const row = document.createElement("label");
  row.innerHTML =
    '<span>生成数量</span><div class="group" id="quantity"></div>';
  $("choices").append(row);
  const box = $("quantity");
  for (const n of [1, 2, 4, 8, 0]) {
    const btn = document.createElement("button");
    btn.textContent = n ? n + unit : "自定义";
    if (customQty ? !n : n === quantity) btn.className = "chosen";
    btn.onclick = () => {
      customQty = !n;
      quantity = n || quantity || 1;
      draw();
      if (!n) $("qtyInput").select();
    };
    box.append(btn);
  }
  if (customQty) {
    box.insertAdjacentHTML(
      "beforeend",
      "<div>" +
        unit +
        '数（1–32）<input id="qtyInput" aria-label="自定义数量" type="number" min="1" max="32" step="1"></div>',
    );
    $("qtyInput").value = quantity;
    $("qtyInput").oninput = () => {
      quantity = $("qtyInput").valueAsNumber;
      availability();
    };
  }
}
const validQty = () =>
  Number.isInteger(quantity) && quantity >= 1 && quantity <= 32;
function availability() {
  const blocked = isPic(cfg) && !(cfg.image_model === "BF16" ? data.bf16_ready : data.image_ready);
  const busy = expanding || data.pe_busy;
  $("expand").hidden = !expanding && cfg.mode !== "文生图";
  $("expand").disabled = !!busy || !data.pe_ready;
  expansionStatus();
  $("expand").title = data.pe_ready ? "27B 本地扩写，预览后应用" : "PE 权重或工作流未就绪";
  $("generate").disabled = !!busy || blocked || importing || !!sizeError() || !validQty();
  $("generate").lastChild.nodeValue = blocked
    ? "图片权重未就绪"
    : isPic(cfg)
      ? validQty() && quantity > 1
        ? "生成 " + quantity + " 张图片"
        : "生成图片"
      : validQty() && quantity > 1
        ? "生成 " + quantity + " 条视频"
        : "生成视频";
}
function draw() {
  const pic = isPic(cfg);
  options.mode = pic ? ["文生图", "图片编辑"] : videoModes;
  options.res = pic ? ["1K", "2K", "4K", "自定义"] : videoRes;
  $("nav").firstElementChild.classList.toggle("active", !pic);
  navImage.classList.toggle("active", pic);
  document.querySelector("#form h2").textContent = pic
    ? "图片生成"
    : "视频生成";
  $("form").classList.toggle("videoForm", !pic);
  cfg.sound ??= "模型原声";
  modelOptions(pic);
  options.speed = isRef() ? ["标准", "超极速"] : ["标准", "极速", "超极速"];
  $("mode").style.display = isRef() ? "none" : "";
  drawRefs();
  updateExtend();
  $("prompt").placeholder = pic
    ? "描述画面或需要修改的内容…"
    : "描述场景、镜头运动与声音…";
  availability();
  $("choices").innerHTML = ["分辨率", "画面比例", "时长", "生成模式", "声音"]
    .map(
      (t, i) =>
        "<label><span>" +
        t +
        '</span><div class="group" id="' +
        Object.keys(options)[i + 1] +
        '"></div></label>',
    )
    .join("");
  for (const [k, values] of Object.entries(options)) {
    $(k).innerHTML = values
      .map(
        (v, i) =>
          '<button class="' +
          (cfg[k] === v ? "chosen" : "") +
          '" onclick="choose(\'' +
          k +
          "'," +
          i +
          ')">' +
          (v === "图片编辑" ? "<span>图片编辑</span> · 多图参考" : v) +
          (k == "duration" ? "秒" : "") +
          "</button>",
      )
      .join("");
  }
  $("duration").innerHTML += "<small>ⓘ　超过15秒自动分段续写</small>";
  if (cfg.sound === "仅环境音")
    $("sound").innerHTML += "<small>提示词引导，仍可能出现人声或音乐</small>";
  if (cfg.sound === "完全静音")
    $("sound").innerHTML += "<small>成片无音轨，续写时整条静音</small>";
  for (const k of ["duration", "speed", "sound"])
    $(k).parentElement.style.display = pic ? "none" : "";
  $("speed").style.gridTemplateColumns =
    "repeat(" + options.speed.length + ",1fr)";
  $("pics").innerHTML = (
    isRef() || pic || cfg.mode == "文生视频"
      ? []
      : cfg.mode == "图生视频"
        ? ["first"]
        : ["first", "last"]
  )
    .map(
      (k) =>
        '<button class="upload" onclick="slot=\'' +
        k +
        "';panel(6)\">" +
        (cfg[k]
          ? '<img src="' + mediaRoot + cfg[k] + '">'
          : "+ " + (pic ? "参考图" : k == "first" ? "首帧" : "尾帧")) +
        "</button>",
    )
    .join("");
  if (pic) $("res").style.gridTemplateColumns = "repeat(4,1fr)";
  let [w, h] = {
    自定义: [0, 0],
    "1K": cfg.ratio === "1:1" ? [1024, 1024] : [1344, 768],
    "2K": cfg.ratio === "1:1" ? [2048, 2048] : [2688, 1504],
    "4K": cfg.ratio === "1:1" ? [4096, 4096] : [4096, 2304],
    "480P": [864, 480],
    "720P": [1280, 704],
    "1080P": [1920, 1088],
  }[cfg.res];
  $("size").textContent =
    "实际尺寸 " +
    (cfg.ratio == "9:16"
      ? h + "×" + w
      : (cfg.ratio == "1:1" ? h : w) + "×" + h) +
    (pic
      ? " · PNG · 固定 6 步"
      : " · 24 fps" +
        (cfg.speed === "超极速"
          ? " · 固定 4 步"
          : cfg.speed === "极速"
            ? " · 固定 8 步"
            : ""));
  if (cfg.res === "自定义") customControls();
  drawQuantity();
  $("steps").disabled = pic || cfg.speed !== "标准";
  if (!pic && cfg.speed !== "标准")
    $("steps").value = cfg.speed === "超极速" ? 4 : 8;
  $("count").textContent = $("prompt").value.length + " / 2000";
}
function choose(k, i) {
  if (k === "speed" && cfg.speed === "标准") videoSteps = $("steps").value;
  cfg[k] = options[k][i];
  if (k === "speed" && cfg.speed === "标准") $("steps").value = videoSteps;
  draw();
}
$("prompt").oninput = () => {
  $("count").textContent = $("prompt").value.length + " / 2000";
};
$("expand").onclick = async () => {
  const p = $("prompt"), before = p.value, result = $("caption");
  if (!before.trim()) return toast("先输入画面描述");
  expanding = true;
  expansionStart = Date.now();
  expansionId = crypto.randomUUID().replaceAll("-", "");
  $("stopExpansion").disabled = false;
  const timerId = setInterval(expansionStatus, 500);
  availability();
  try {
    const reply = await post("expand", { prompt: before, request_id: expansionId });
    if (cfg.mode !== "文生图" || p.value !== before)
      return toast("输入已改变，已保留当前内容");
    result.value = reply.prompt;
    result.oninput = () => {
      $("expCount").textContent = result.value.length + " / 2000";
      $("applyCaption").disabled = !result.value.trim() || result.value.length > 2000;
    };
    result.oninput();
    $("applyCaption").onclick = () => {
      cfg.original_prompt = before;
      p.value = result.value.trim();
      p.oninput();
      $("expansion").close();
      expansionStatus();
      toast("已应用，点击撤销扩写可恢复原文");
    };
    $("expansion").showModal();
  } catch (error) {
    toast(error.message);
  } finally {
    clearInterval(timerId);
    expanding = false;
    availability();
  }
};
$("stopExpansion").onclick = async () => {
  const id = expansionId;
  $("stopExpansion").disabled = true;
  try {
    await post("expand/" + id + "/cancel");
  } catch (error) {
    if (expanding && id === expansionId) {
      $("stopExpansion").disabled = false;
      toast(error.message);
    }
  }
};
let original, optimized;
$("opt").onclick = () => {
  let p = $("prompt");
  if (!p.value.trim()) return toast("先输入画面描述");
  if (cfg.mode === "文生图") {
    if (cfg.original_prompt) {
      p.value = cfg.original_prompt;
      delete cfg.original_prompt;
      p.oninput();
      expansionStatus();
    }
    return;
  }
  if (p.value === optimized) {
    p.value = original;
    optimized = null;
    toast("已撤销润色");
  } else {
    original = p.value;
    optimized = (
      original +
      "\n" +
      (isPic(cfg)
        ? "主体清晰，构图平衡，细节自然，光影层次分明。"
        : original.includes("镜头")
          ? "保持主体细节和光线方向一致，运动自然连贯。"
          : "镜头缓慢推进，主体清晰，光影自然，环境音与画面同步。")
    ).slice(0, 2000);
    p.value = optimized;
    toast("已用本地模板润色，再点一次撤销");
  }
  draw();
};
function toast(t) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = t;
  timer = setTimeout(() => ($("toast").hidden = true), 4000);
}
async function post(path, body = {}) {
  let form = body instanceof FormData,
    r = await fetch("/api/" + path + scopeQuery, {
      method: "POST",
      headers: {
        "X-Studio": "1",
        ...(form ? {} : { "Content-Type": "application/json" }),
      },
      body: form ? body : JSON.stringify(body),
    });
  if (!r.ok) {
    let e = await r.json();
    throw Error(
      typeof e.detail == "string" ? e.detail : "请检查参数或上传文件",
    );
  }
  return r.json();
}
const find = (id) => data.jobs.find((j) => j.id == id),
  done = () => data.jobs.filter((j) => j.state == "已完成"),
  time = (s) =>
    Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
async function generate(source = "") {
  if (importing) return toast("请等待素材导入完成");
  if (editing() && !cfg.images.length) return toast("请先添加要编辑的图片");
  if (isRef() && !refCount()) return toast("请先添加图片、视频或音频");
  if (isRef() && source) return toast("继续生成使用 FL2VA，请先切换模型");
  if (!validQty()) return toast("请输入 1–32 的整数");
  if (sizeError()) return toast(sizeError());
  if (!data.online) return toast("请等待 ComfyUI 启动");
  if (
    data.ram[1] < 32 &&
    !confirm(
      "当前系统内存不足 32 GB，加载模型可能失败或导致卡顿。确定仍要提交吗？",
    )
  )
    return;
  if (
    source &&
    !confirm(
      "从当前作品末帧继续生成 " +
        cfg.duration +
        " 秒，分别生成 " +
        quantity +
        " 条续写视频。沿用原片尺寸。" +
        (cfg.sound === "完全静音" ? "新成片全程静音，原文件不变。" : "声音设置仅用于新增片段。") +
        "继续吗？",
    )
  )
    return;
  try {
    await post("jobs", {
      ...cfg,
      original_prompt: cfg.mode === "文生图" ? cfg.original_prompt || "" : "",
      video_model: isRef() ? "Ref2VA" : "FL2VA",
      images: isRef() || editing() ? cfg.images : [],
      first: editing() ? cfg.images[0] : isPic(cfg) ? "" : cfg.first,
      videos: isRef() ? cfg.videos : [],
      audios: isRef() ? cfg.audios : [],
      quantity,
      prompt: $("prompt").value,
      steps: +$("steps").value,
      seed: +$("seed").value,
      source,
    });
    toast("已加入 " + quantity + " 个任务");
    refresh();
  } catch (e) {
    toast(e.message);
  }
}
$("generate").onclick = () => generate();
function updateExtend(){
  $("extend").lastChild.nodeValue=isRef()?"用作参考":picId(selected)?"用作首帧":"继续生成";
}
$("extend").onclick = async () => {
  if(isRef()){
    const id=selected,pic=picId(id), k=pic?"images":"videos";
    if(importing)return;
    try{
      const r=await fetch(mediaRoot+id+ext(id));
      if(!r.ok)throw Error("作品文件不可用");
      if(!isRef())return;
      const blob=await r.blob();
      if(isRef())await importRefs(k,[new File([blob],id+ext(id),{type:blob.type})],pic?9:3);
    }catch(e){toast(e.message)}
    return;
  }
  if (picId(selected)) {
    switchType(false);
    cfg.video_model = "FL2VA";
    cfg.mode = "图生视频";
    cfg.first = selected + ".png";
    draw();
    toast("已设为视频首帧");
    return;
  }
  if (isPic(cfg)) switchType(false);
  generate(selected);
};
$("download").onclick = () => {
  const id = selected,
    suffix = ext(id),
    fallback = find(id)?.output_name?.slice(0, -suffix.length) || "H3-" + id;
  function download(name) {
    const a = document.createElement("a");
    a.href = mediaRoot + id + suffix;
    a.download = name + suffix;
    a.click();
  }

  view = 7;
  $("title").textContent = picId(id) ? "下载图片" : "下载视频";
  $("content").innerHTML =
    '<form id="savePic"><label>文件名<input id="picName" autocomplete="off" maxlength="180" autofocus> ' +
    suffix +
    '</label><small>留空使用默认文件名，原文件保留在作品库。</small><div><button type="button" id="dismiss">取消</button><button class="chosen">下载</button></div></form>';
  const input = $("picName");
  input.value = fallback;
  input.placeholder = fallback;
  $("dismiss").onclick = () => $("dialog").close();
  input.oninput = () => input.setCustomValidity("");
  $("savePic").onsubmit = (e) => {
    e.preventDefault();
    const name =
      input.value
        .trim()
        .replace(picId(id) ? /(\.png)+$/i : /(\.mp4)+$/i, "")
        .trim() || fallback;
    if (
      /[<>:"/\\|?*\x00-\x1f]|\.$/.test(name) ||
      /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i.test(name)
    ) {
      input.setCustomValidity("请使用有效的 Windows 文件名");
      input.reportValidity();
      return;
    }
    download(name);
    $("dialog").close();
  };
  $("dialog").showModal();
  input.select();
};
$("like").onclick = async () => {
  await post(selected + "/like");
  refresh();
};
function showPrompts(id) {
  const c = find(id).cfg;
  const box = $("promptVersions");
  box.replaceChildren();
  for (const [label, value] of [["原始提示词",c.original_prompt],["扩写后生成用词",c.prompt]]) {
    const row = document.createElement("div"), text = document.createElement("p");
    row.className = "between";
    row.textContent = label;
    text.textContent = value;
    const copy = document.createElement("button"), use = document.createElement("button");
    copy.textContent = "复制";
    copy.onclick = async () => {
      try { await navigator.clipboard.writeText(value); copy.textContent = "已复制"; }
      catch { copy.textContent = "请手动复制"; }
    };
    use.textContent = "使用";
    use.onclick = () => {
      $("promptHistory").close();
      reuse(id);
      if (value === c.original_prompt) $("opt").click();
    };
    row.append(copy,use);
    box.append(row,text);
  }
  $("promptHistory").showModal();
}
function reuse(id) {
  const c = find(id).cfg;
  switchType(isPic(c));
  cfg = structuredClone(c);
  if (editing() && !cfg.images?.length && c.first) cfg.images = [c.first];
  quantity = 1;
  customQty = false;
  $("prompt").value = c.prompt;
  $("seed").value = c.seed;
  $("steps").value = c.steps;
  if (!isPic(c) && c.speed === "标准") videoSteps = c.steps;
  draw();
  $("dialog").close();
  toast("已复用生成参数与种子");
}
$("reuse").onclick = () => reuse(selected);
const emptyPlayer = $("player").innerHTML;
function play(id, closePanel = true) {
  if (!find(id)) return;
  selected = id;
  $("download").lastChild.nodeValue = picId(id) ? "下载图片" : "下载视频";
  updateExtend();
  $("player").innerHTML = picId(id)
    ? '<img style="object-fit:contain" src="' + mediaRoot + id + '.png">'
    : '<video controls autoplay muted playsinline src="' + mediaRoot +
      id +
      '.mp4"></video>';
  if (closePanel) $("dialog").close();
  gallery();
}
let galleryKey = "";
function gallery() {
  let list = done().slice(0, 4);
  for (const b of ["reuse", "like", "download", "extend", "removeWork"])
    $(b).disabled = !selected;
  $("like").classList.toggle("liked", !!find(selected)?.liked);
  let key = selected + JSON.stringify(list.map((j) => j.id));
  if (key == galleryKey) return;
  galleryKey = key;
  $("recent").innerHTML =
    list
      .map(
        (j) =>
          '<button class="thumb ' +
          (j.id == selected ? "sel" : "") +
          '" onclick="play(\'' +
          j.id +
          (picId(j.id)
            ? '\')"><img style="width:100%;height:100%;object-fit:cover" src="' + mediaRoot +
              j.id +
              '.png"><span>'
            : '\')"><video muted preload="metadata" src="' + mediaRoot +
              j.id +
              '.mp4#t=0.1"></video><span>') +
          resLabel(j.cfg) +
          "</span></button>",
      )
      .join("") ||
    '<div class="empty">还没有作品，生成的图片和视频会出现在这里</div>';
}
async function upload(f) {
  if (!f) return;
  let fd = new FormData();
  fd.append("file", f);
  try {
    let n = await post("upload", fd);
    if (view == 6) pick(n);
    await refresh();
    if (view == 1) panel(1);
  } catch (e) {
    alert(e.message);
  }
}
function pick(n) {
  if (editing()) addEditImage(n);
  else cfg[slot] = n;
  draw();
  $("dialog").close();
}
$("removeWork").onclick = () => deleteWork(selected);
async function deleteWork(id) {
  const j = find(id);
  if (!j) return;
  const what =
    "确定永久删除这件作品的磁盘原文件、历史记录和生成参数吗？已下载的副本不受影响。";
  if (
    !confirm(
      what +
        "\n\n" +
        new Date(j.created * 1000).toLocaleString() +
        " · " +
        resLabel(j.cfg) +
        "\n" +
        j.cfg.prompt.slice(0, 60),
    )
  )
    return;
  try {
    await post(id + "/delete");
    data.jobs = data.jobs.filter((item) => item.id !== id);
    reconcile();
    if ($("dialog").open && view === 3) panel(3);
    toast("已删除作品记录");
  } catch (e) {
    alert(e.message);
  }
  await refresh();
}
function reconcile() {
  if (selected && !find(selected)) {
    selected = "";
    $("player").innerHTML = emptyPlayer;
  }
  if (!selected && done().length) play(done()[0].id, false);
  gallery();
}
async function cancel(id) {
  if (confirm("确定取消该任务？")) {
    await post(id + "/cancel");
    await refresh();
  }
}
function panel(i) {
  if (!i) {
    switchType(false);
    $("dialog").close();
    return;
  }
  view = i;
  $("title").textContent = names[i];
  let body = "";
  if (i == 1 || i == 6)
    body =
      '<label>导入图片<input type="file" accept="image/*" onchange="upload(this.files[0])"></label>' +
      data.assets
        .map(
          (n) =>
            '<div><img src="' + mediaRoot +
            n +
            '"><button onclick="' +
            (i == 1
              ? "switchType(false);slot='first';cfg.video_model='FL2VA';cfg.mode='图生视频';"
              : "") +
            "pick('" +
            n +
            "')\">" +
            (i == 1 ? "用作首帧" : "选择图片") +
            "</button>" +
            (i === 1 ? "<button onclick=\"useReference('images','" + n + "')\">用于 Ref2VA</button>" : "") +
            "</div>",
        )
        .join("");
  if (i === 1) {
    for (const [kind,tag] of [["videos","video"],["audios","audio"]]) {
      for (const name of data[kind] || []) {
        body += `<div><${tag} controls preload="metadata" src="${mediaRoot}${name}"></${tag}><button onclick="useReference('${kind}','${name}')">用于 Ref2VA</button></div>`;
      }
    }
  }
  if (i == 2 || i == 3)
    body =
      data.jobs
        .filter((j) => i == 3 || ["运行中", "排队中"].includes(j.state))
        .map(
          (j) =>
            "<div><p>" +
            esc(j.cfg.prompt.slice(0, 60)) +
            "<br><small>" +
            new Date(j.created * 1000).toLocaleString() +
            " · " +
            resLabel(j.cfg) +
            " · " +
            (isPic(j.cfg)
              ? j.cfg.mode + " · " + (j.cfg.image_model || "INT8") +
                (j.total > 1 ? " " + j.ordinal + "/" + j.total + " 张" : "")
              : (j.cfg.video_model || "FL2VA") +
                " · " +
                j.cfg.speed +
                " · " +
                j.cfg.duration +
                "秒 · " + (options.sound.includes(j.cfg.sound) ? j.cfg.sound : "模型原声") +
                (j.total > 1 ? " " + j.ordinal + "/" + j.total + " 条" : "")) +
            " · " +
            j.state +
            " " +
            (j.liked ? "♥" : "") +
            " " +
            esc(j.error || "") +
            "</small></p>" +
            (j.cfg.original_prompt ? `<button onclick="showPrompts('${j.id}')">提示词</button>` : "") +
            (j.state == "已完成"
              ? "<button onclick=\"play('" + j.id + "')\">查看</button>"
              : "") +
            (["运行中", "排队中"].includes(j.state)
              ? "<button onclick=\"cancel('" + j.id + "')\">取消</button>"
              : "<button onclick=\"reuse('" + j.id + "')\">复用参数</button>") +
            (j.state === "已完成"
              ? `<button class="danger" onclick="deleteWork('${j.id}')">删除</button>`
              : "") +
            "</div>",
        )
        .join("") || "<p>暂无任务</p>";
  if (i === 2 && data.queue?.length) {
    body = data.queue.map(j => {
      const current = j.project === projectId;
      const task = current && find(j.id);
      const label = task ? esc(task.cfg.prompt.slice(0,60)) : "切换至该项目查看详情";
      const cancelButton = current ? "<button onclick=\"cancel('" + j.id + "')\">取消</button>" : "";
      return "<div><p>" + esc(j.owner) + " · " + esc(j.cfg.mode) + " · " + esc(j.state) +
        "<br><small>" + label + "</small></p>" + cancelButton + "</div>";
    }).join("");
  }
  if (i == 4)
    body =
      "<p>" +
      esc($("hw").innerText) +
      "</p><p>当前存储盘剩余 " +
      data.free +
      " GB</p><p>服务状态 · " +
      $("online").textContent +
      '</p><button id="free">释放模型缓存</button>';
  if (i == 5)
    body =
      '<p>H3 视频 FP8 · 图片 INT8 / BF16</p><a href="http://127.0.0.1:8188" target="_blank">打开 ComfyUI ↗</a><p>输出目录　' +
      esc(workspace ? workspace.path + "/生成结果" : "F:/AIGC/output/Studio") + '</p><label>字号比例<input type="range" min="85" max="125" value="' +
      (localStorage.scale || 100) +
      '" oninput="scale(this.value)"></label>';
  $("content").innerHTML = body;
  if ($("free"))
    $("free").onclick = async () => {
      try {
        await post("free");
        $("free").textContent = "已请求释放";
      } catch (e) {
        $("free").textContent = e.message;
      }
    };
  if (!$("dialog").open) $("dialog").showModal();
}
function scale(v) {
  localStorage.scale = v;
  document.documentElement.style.fontSize =
    "clamp(" +
    (13 * v) / 100 +
    "px," +
    (0.86 * v) / 100 +
    "vw," +
    (22 * v) / 100 +
    "px)";
}
scale(localStorage.scale || 100);
let busy = false;
async function refresh() {
  if (busy) return;
  busy = true;
  try {
    let old = done()[0],
      before = data.jobs.map((j) => [j.id, j.state].join()).join("|");
    const response = await fetch("/api/state" + scopeQuery, {cache:"no-store"});
    if (!response.ok) {
      if (projectId && data.online !== false) toast("项目暂不可用，请检查项目目录和磁盘");
      throw Error();
    }
    data = await response.json();
    availability();
    let g = data.gpu,
      r = data.ram,
      run = (data.queue || data.jobs).find((j) => j.state == "运行中"),
      q = (data.queue || data.jobs).filter((j) => j.state == "排队中").length;
    $("online").className = data.online ? "on" : "";
    $("online").textContent = data.online ? "本地服务在线" : "引擎连接中";
    $("badge").textContent = q;
    let metrics = g.length
      ? [
          g[0].replace("NVIDIA GeForce ", ""),
          "GPU " + g[1] + "%",
          "显存 " +
            (+g[2] / 1024).toFixed(1) +
            "/" +
            Math.round(g[3] / 1024) +
            "G",
          g[4] + "°C",
          Math.round(g[5]) + "W",
        ]
      : ["GPU 暂不可用"];
    metrics.push("CPU " + data.cpu + "%", "内存 " + r.join("/") + "G");
    $("hw").innerHTML = metrics
      .map(
        (s, i) =>
          "<span>" +
          icon(
            [
              "cpu",
              "gauge",
              "layers",
              "thermometer",
              "zap",
              "cpu",
              "memory-stick",
            ][i],
          ) +
          esc(s) +
          "</span>",
      )
      .join("");
    const pct = Number.isFinite(run?.pct) ? Math.max(0, Math.min(100, run.pct)) : 0;
    const start = run?.start ?? (run && find(run.id)?.start);
    const elapsed = Date.now() / 1000 - start;
    const remaining = pct > 0 && Number.isFinite(start) && start > 0 && elapsed >= 0
      ? time(elapsed * (100 - pct) / pct)
      : "估算中";
    $("progress").innerHTML =
      "<span>" +
      icon(run ? "loader" : "circle-check") +
      (run
        ? run.total > 1
          ? "生成第 " +
            run.ordinal +
            "/" +
            run.total +
            (isPic(run.cfg) ? " 张" : " 条")
          : "生成中 " + run.part + "/" + run.parts
        : data.jobs[0]?.state || "就绪") +
      '</span><progress max="100" value="' +
      pct +
      '"></progress>' +
      (run
        ? pct +
          "%　剩余 " +
          remaining
        : "") +
      "<span>" +
      icon("layers") +
      "排队 " +
      q +
      "</span>";
    icons();
    if (done()[0] && old?.id != done()[0].id && !$("dialog").open)
      play(done()[0].id);
    reconcile();
    if (
      $("dialog").open &&
      ([2, 4].includes(view) ||
        (view === 3 &&
          before !== data.jobs.map((j) => [j.id, j.state].join()).join("|")))
    )
      panel(view);
  } catch (e) {
    $("online").textContent = "Studio 已断开";
    $("online").className = "";
    data.online = false;
  } finally {
    busy = false;
  }
}
initProjects();
document.querySelector("#view h2").lastChild.nodeValue = "作品预览";
draw();
gallery();
icons();
refresh();
setInterval(refresh, 2000);
