const refTypes = [
  ["images", "图片", "Picture", 9, "image/*", "image"],
  ["videos", "视频", "Video", 3, ".mp4,.mov,.mkv,.webm", "film"],
  [
    "audios",
    "音频",
    "Audio",
    3,
    ".wav,.mp3,.flac,.m4a,.ogg,.aac,.mp4,.mov",
    "music",
  ],
];
const editing = () => cfg.mode === "图片编辑";
function addEditImage(name) {
  if (cfg.images.length >= 9 || importing) return toast("请等待导入完成，最多 9 张图片");
  cfg.images.push(name);
  draw();
}
function makeBase(i) {
  const order = cfg.images.map((_, j) => j);
  order.unshift(order.splice(i, 1)[0]);
  cfg.images = order.map(j => cfg.images[j]);
  const p = $("prompt");
  p.value = p.value.replace(/<Picture (\d+)>/g, (t,n) =>
    order.includes(+n-1) ? "<Picture " + (order.indexOf(+n-1)+1) + ">" : t);
  draw();
}
const isRef = () => cfg.video_model === "Ref2VA" && !isPic(cfg);
const refCount = () =>
  refTypes.reduce((sum, [k]) => sum + (cfg[k]?.length || 0), 0);
let importing = false;
const videoDrafts = new Map();
function changeVideoModel(value) {
  if (value === cfg.video_model) return;
  const prompt = $("prompt");
  videoDrafts.set(cfg.video_model || "FL2VA", prompt.value);
  prompt.value = videoDrafts.get(value) ?? prompt.value.replace(/<(Picture|Video|Audio) [0-9]+>/g, "");
  cfg.video_model = value;
  cfg.mode = value === "Ref2VA" ? "参考生视频" : "文生视频";
  cfg.source = "";
  if (isRef() && cfg.speed === "极速") {
    cfg.speed = "标准";
    $("steps").value = videoSteps;
  }
  draw();
}
function modelOptions(pic) {
  const model = $("model");
  model.replaceChildren();
  if (pic) {
    model.add(new Option("MiniMax H3-Image · INT8", "INT8"));
    model.add(new Option("MiniMax H3-Image · BF16", "BF16"));
    model.value = cfg.image_model || "INT8";
  }
  else {
    model.add(new Option("FL2VA · 文本 / 首尾帧", "FL2VA"));
    model.add(new Option("Ref2VA · 多模态参考", "Ref2VA"));
    model.value = cfg.video_model || "FL2VA";
  }
  model.disabled = importing;
  model.onchange = () => {
    if (!pic) return changeVideoModel(model.value);
    cfg.image_model = model.value;
    availability();
  };
}
function insertTag(t) {
  const p = $("prompt");
  p.setRangeText(t + " ", p.selectionStart, p.selectionEnd, "end");
  p.focus();
  p.oninput();
}
async function importRefs(k, files, limit) {
  if (!files.length || importing) return;
  if (files.length + cfg[k].length > limit || refCount() + files.length > 12)
    return toast("素材数量超限，同一任务最多 12 个");
  const current = cfg;
  importing = true;
  draw();
  try {
    for (const file of files) {
      const fd = new FormData();
      fd.append("file", file);
      const name = await post(k === "images" ? "upload" : "reference/" + k, fd);
      current[k].push(name);
    }
  } catch (e) {
    toast(e.message);
  } finally {
    importing = false;
    if (isPic(current)) refresh();
    draw();
  }
}
function drawRefs() {
  const root = $("refs");
  root.replaceChildren();
  root.hidden = !isRef() && !editing();
  if (root.hidden) return;
  for (const [k] of refTypes) cfg[k] ??= [];
  root.innerHTML =
    '<div class="refbar"></div><div class="refstrip"></div><small></small>';
  const bar = root.firstChild,
    strip = bar.nextSibling;
  if (editing()) {
    const library = document.createElement("button");
    library.textContent = "素材库";
    library.onclick = () => panel(6);
    const recent = document.createElement("button");
    recent.textContent = "加入当前图片";
    recent.onclick = () => picId(selected) ? addEditImage(selected + ".png") : toast("请先选中一张已生成的图片");
    library.disabled = recent.disabled = importing || cfg.images.length >= 9;
    bar.append(library, recent);
  }
  for (const [k, label, tag, limit, accept, symbol] of editing() ? refTypes.slice(0,1) : refTypes) {
    const b = document.createElement("button");
    b.innerHTML = icon(symbol) + label + " " + cfg[k].length + "/" + limit;
    b.disabled = importing || cfg[k].length >= limit || refCount() >= 12;
    b.onclick = () => {
      const f = document.createElement("input");
      f.type = "file";
      f.accept = accept;
      f.multiple = true;
      f.onchange = () => importRefs(k, Array.from(f.files), limit);
      f.click();
    };
    if (editing()) bar.prepend(b);
    else bar.append(b);
    cfg[k].forEach((name, i) => {
      const item = document.createElement("div"),
        t = "<" + tag + " " + (i + 1) + ">";
      const media = document.createElement(
        k === "images" ? "img" : k === "videos" ? "video" : "audio",
      );
      media.src = mediaRoot + encodeURIComponent(name);
      if (k !== "images") {
        media.controls = true;
        media.preload = "metadata";
      }
      item.append(media);
      if (editing()) {
        const base = document.createElement("button");
        base.className = "base";
        base.textContent = i ? "设为底图" : "底图";
        base.disabled = importing || !i;
        base.onclick = () => makeBase(i);
        item.append(base);
      }
      const add = document.createElement("button");
      add.textContent = t;
      add.title = "插入提示词";
      add.onclick = () => insertTag(t);
      const del = document.createElement("button");
      del.textContent = "×";
      del.title = "移除" + t;
      del.disabled = importing;
      del.onclick = () => {
        cfg[k].splice(i, 1);
        const p = $("prompt");
        p.value = p.value.replace(
          new RegExp("<" + tag + " (\\d+)>", "g"),
          (match, n) =>
            +n === i + 1
              ? ""
              : +n > i + 1
                ? "<" + tag + " " + (n - 1) + ">"
                : match,
        );
        draw();
      };
      item.append(add, del);
      strip.append(item);
    });
  }
  root.lastChild.textContent = importing
    ? "正在导入参考素材…"
    : editing() ? "首张为底图，其余为参考图。点击图片编号插入提示词。"
    : "共 " +
      refCount() +
      "/12 · 点击编号插入提示词 · 音视频 2–15 秒，视频声音请另加音频";
  icons();
}
