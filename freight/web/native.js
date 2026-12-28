export function setup(host) {
  let mounted = null, cleanup = null;
  const ref = (node) => {
    if (node === mounted) return;
    if (cleanup) cleanup();
    cleanup = null;
    mounted = node;
    if (!node) return;
    const root = node.shadowRoot || node.attachShadow({ mode: "open" });
    root.replaceChildren();
    const sheet = document.createElement("style");
    sheet.textContent = NATIVE_STYLE;
    const app = document.createElement("main");
    app.id = "app";
    app.dataset.risenHostSidebar = String(Boolean(window.__RISEN_FREIGHT_SIDEBAR__));
    app.textContent = "正在加载 RiSen 物流工作台…";
    const dialog = document.createElement("dialog");
    dialog.id = "modal";
    const toast = document.createElement("div");
    toast.id = "toast";
    toast.setAttribute("role", "status");
    root.append(sheet, app, dialog, toast);
    cleanup = mountDesk(root, host);
  };
  const props = { ref, style: { flex: 1, width: "100%", minHeight: 0, height: "100%", overflow: "hidden" }, "data-risen-native": "true" };
  return function RiSenFreight() {
    // Octop exposes React for ESM plugins when the chat renderer has loaded.
    const react = window.__OCTOP_REACT__;
    if (react) return react.createElement("div", props);
    // Direct entry on React 18 can precede initialization of the global.
    // A host-rendered intrinsic React element has no independent React runtime.
    const {ref, ...rest} = props;
    return { $$typeof: Symbol.for("react.element"), type: "div", key: null, ref, props: rest, _owner: null };
  };
}
