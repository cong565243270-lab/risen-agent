/* RiSen host navigation extension: rendered by the existing dashboard React tree.
 * It is inserted into the exact pinned Octop 1.0.3 browser bundle, instance only.
 */
window.__RISEN_FREIGHT_SIDEBAR__ = true;
const RISEN_FREIGHT_BASE = "/apps/freight/desk";
const RISEN_FREIGHT_CHILDREN = [
  ["customer-service", "客服工作台", "M21 15a4 4 0 0 1-4 4H9l-6 3 1-6a5 5 0 0 1-1-3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v8ZM8 9h8M8 13h5"],
  ["tracking", "订单轨迹", "M12 2 2 7v10l10 5 10-5V7L12 2Zm0 20V12m10-5-10 5L2 7m5-2 10 5"],
  ["exceptions", "异常工单", "M3 4h18v5a3 3 0 0 0 0 6v5H3v-5a3 3 0 0 0 0-6V4Zm12 1v2m0 4v2m0 4v2"],
  ["knowledge", "物流知识库", "M12 6C9 3 5 3 2 4v15c3-1 7-1 10 2 3-3 7-3 10-2V4c-3-1-7-1-10 2Zm0 0v15"],
  ["monitor", "运行监控", "M3 3h18v14H3zM12 17v4m-5 0h10M7 12l3-3 3 2 4-5"],
  ["integrations", "接入管理", "M4 6h9m4 0h3M4 12h3m4 0h9M4 18h9m4 0h3M17 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM11 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM17 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z"],
];

function RiSenFreightNav({item, onNavigate, isMobile, t}) {
  const path = useLocation().pathname;
  const within = path === RISEN_FREIGHT_BASE || path.startsWith(RISEN_FREIGHT_BASE + "/");
  const current = within ? (path.slice(RISEN_FREIGHT_BASE.length + 1) || "customer-service") : "";
  const [open, setOpen] = reactExports.useState(true);
  reactExports.useEffect(() => { if (within) setOpen(true); }, [path, within]);
  const jsx = jsxRuntimeExports.jsx, jsxs = jsxRuntimeExports.jsxs;
  function visit(code) {
    if (current === code) return;
    const event = new CustomEvent("risen:before-freight-navigation", {cancelable:true, detail:{code}});
    if (!window.dispatchEvent(event)) return;
    onNavigate(RISEN_FREIGHT_BASE + "/" + code);
  }
  const parent = jsxs("button", {
    type: "button", className: sidebar.navItemMain, "aria-expanded": open, "aria-controls": "risen-freight-children",
    style: {color:"var(--fn-sidebar-item-text)", fontSize:typeSize(14,isMobile), fontWeight:within?550:400, paddingRight:12},
    onClick:()=>setOpen(v=>!v),
    children: [
      jsx("span",{style:{display:"flex",flexShrink:0,alignItems:"center"},children:item.icon}),
      jsx("span",{style:{flex:1,textAlign:"left",whiteSpace:"nowrap"},children:navItemLabel(item,t)}),
      jsx(ChevronDown,{size:13,strokeWidth:1.8,"aria-hidden":true,style:{flexShrink:0,transform:open?"none":"rotate(-90deg)",transition:"transform .15s"}})
    ]
  });
  return jsxs("div", {"data-risen-freight-parent":"true","data-nav-key":item.key,children:[
    jsx("div",{className:sidebar.navItemRow,style:{background:within?"var(--fn-sidebar-item-hover)":"transparent"},children:parent}),
    open ? jsx("div",{id:"risen-freight-children",role:"group","aria-label":"物流工作台子功能",style:{padding:"3px 0 5px 17px",marginLeft:9,borderLeft:"1px solid var(--fn-sidebar-border)",display:"flex",flexDirection:"column",gap:2},children:RISEN_FREIGHT_CHILDREN.map(([code,label,d])=>{
      const selected=current===code;
      return jsx("div",{className:sidebar.navItemRow,style:{background:selected?"var(--fn-sidebar-item-active-bg)":"transparent"},onMouseEnter:e=>{if(!selected)e.currentTarget.style.background="var(--fn-sidebar-item-hover)";},onMouseLeave:e=>{if(!selected)e.currentTarget.style.background="transparent";},children:jsxs("button",{
        type:"button",className:sidebar.navItemMain,"data-risen-freight-child":code,"aria-current":selected?"page":undefined,
        style:{color:selected?"var(--fn-sidebar-item-active-text)":"var(--fn-sidebar-item-text)",fontSize:typeSize(13,isMobile),fontWeight:selected?550:400,paddingLeft:9,paddingRight:5,minHeight:35,gap:8},
        onClick:()=>visit(code),
        children:[jsx("svg",{viewBox:"0 0 24 24",width:16,height:16,fill:"none",stroke:"currentColor",strokeWidth:1.75,strokeLinecap:"round",strokeLinejoin:"round","aria-hidden":true,style:{flexShrink:0},children:jsx("path",{d})}),
          jsx("span",{style:{overflow:"hidden",whiteSpace:"nowrap",textOverflow:"ellipsis"},children:label})]
      })},code);
    })}) : null
  ]});
}
