// Scope is tab-local. A deliberate switch consumes its destination once.
const workspace = JSON.parse(sessionStorage.getItem("studio.next") || "null");
sessionStorage.removeItem("studio.next");
const projectId = workspace?.id || "";
const scopeQuery = projectId ? "?project=" + encodeURIComponent(projectId) : "";
const mediaRoot = projectId ? "/projects/" + projectId + "/media/" : "/media/";
const draftKey = "studio.draft." + (projectId || "free");

function saveDraft() {
  localStorage.setItem(draftKey, JSON.stringify({
    cfg, quantity, customQty, videoSteps, drafts: [...videoDrafts],
    prompt: $("prompt").value, steps: $("steps").value, seed: $("seed").value,
  }));
}

function initProjects() {
  const trigger = $("project"), menu = $("projectMenu"), dialog = $("projectForm");
  trigger.textContent = workspace?.name || "自由创作";
  trigger.title = workspace?.path || "切换项目";
  const draft = JSON.parse(localStorage.getItem(draftKey) || "null");
  if (draft) {
    ({ cfg, quantity, customQty, videoSteps } = draft);
    for (const [key,value] of draft.drafts) videoDrafts.set(key,value);
    for (const id of ["prompt","seed","steps"]) $(id).value = draft[id];
  }
  window.addEventListener("pagehide", saveDraft);
  function enter(item) {
    saveDraft();
    sessionStorage.setItem("studio.next", JSON.stringify(item));
    location.reload();
  }
  function button(text, fn, hint = "") {
    const el = document.createElement("button");
    el.textContent = text;
    el.title = hint;
    el.onclick = async () => {
      menu.hidePopover();
      try { await fn(); } catch (e) { toast(e.message); }
    };
    menu.append(el);
    return el;
  }
  function form(op, parent) {
    const name = $("projectName"), path = $("projectPath");
    $("projectHeading").textContent = { create:"新建项目", open:"打开本地项目", rename:"重命名项目" }[op];
    name.value = op === "rename" ? workspace.name : "";
    path.value = op === "create" ? parent : "";
    name.parentElement.hidden = name.disabled = op === "open";
    path.parentElement.hidden = path.disabled = op === "rename";
    path.required = op === "open";
    $("pathLabel").textContent = op === "create" ? "存放位置（父目录）" : "已有项目目录或 project.json 路径";
    $("projectNote").textContent = op === "rename" ? "仅更改显示名称，磁盘目录保持不变。" :
      op === "create" ? "将在此位置创建以项目名称命名的文件夹。" : "请粘贴本地路径。";
    $("projectError").textContent = "";
    dialog.onsubmit = async (e) => {
      e.preventDefault();
      const submit = $("saveProject");
      submit.disabled = true;
      try {
        enter(await post("projects/" + op, {id:projectId, name:name.value, path:path.value}));
      } catch (err) {
        $("projectError").textContent = err.message;
      } finally { submit.disabled = false; }
    };
    dialog.showModal();
  }
  trigger.onclick = async () => {
    if (menu.matches(":popover-open")) return menu.hidePopover();
    if (importing) return toast("请等待参考素材导入完成");
    menu.replaceChildren();
    button((projectId ? "" : "✓ ") + "自由创作", () => enter(null));
    try {
      const {items, default:parent} = await (await fetch("/api/projects",{cache:"no-store"})).json();
      button("＋ 新建项目", () => form("create",parent));
      button("打开本地项目…", () => form("open"));
      if (projectId) {
        button("打开所在文件夹", () => post("projects/folder",{id:projectId}));
        button("重命名当前项目", () => form("rename"));
      }
      for (const item of items) {
        const row = document.createElement("div");
        row.append(button((item.id===projectId?"✓ ":"")+item.name,
          async () => enter(await post("projects/select",{id:item.id})), item.path));
        row.append(button("×", async () => {
          if (!confirm("从最近项目中移除「"+item.name+"」？磁盘文件会保留。")) return;
          await post("projects/hide",{id:item.id});
          if (projectId===item.id) enter(null);
        },"从最近项目中移除"));
        menu.append(row);
      }
    } catch { toast("项目列表暂不可用，请检查 Studio 服务"); }
    const box = trigger.getBoundingClientRect();
    menu.style.left = Math.max(6,Math.min(box.left,innerWidth-350))+"px";
    menu.style.top = box.bottom+8+"px";
    menu.showPopover();
  };
}

function useReference(kind,name) {
  changeVideoModelForReference();
  const limit = kind === "images" ? 9 : 3;
  if (cfg[kind].length >= limit || refCount() >= 12) return alert("参考素材数量已达上限");
  cfg[kind].push(name);
  draw();
  $("dialog").close();
}

function changeVideoModelForReference() {
  if (!isRef()) {
    switchType(false);
    changeVideoModel("Ref2VA");
  }
  for (const k of ["images","audios","videos"]) cfg[k] ??= [];
}
