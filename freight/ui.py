from .store import ROOT


def render(page):
    web = ROOT / "freight/web"
    return (
        (web / (page + ".html"))
        .read_text(encoding="utf-8")
        .replace("/*STYLE*/", (web / "style.css").read_text(encoding="utf8"))
        .replace("/*SCRIPT*/", (web / (page + ".js")).read_text(encoding="utf8"))
    )


def native_module():
    import json
    web = ROOT / "freight/web"
    css = (web / "style.css").read_text(encoding="utf8")
    css = css.replace("body {", ":host {", 1).replace("@media", "@container")
    css += """
:host { display:block; height:100%; min-height:0; container-type:inline-size; position:relative; }
#app { position:relative; height:100%; overflow:hidden; }
.sidebar { position:absolute; }
.stage { height:100%; overflow:auto; }
#toast { position:absolute; }
#app[data-risen-host-sidebar="true"] > .stage { margin-left:0; max-width:none; width:100%; }
@container (max-width:760px) {
  #app { overflow:auto; }
  .sidebar { position:sticky; }
  .stage { height:auto; overflow:visible; }
}
"""
    return ("const NATIVE_STYLE = " + json.dumps(css, ensure_ascii=False) + ";\n"
            + (web / "desk.js").read_text(encoding="utf8") + "\n"
            + (web / "native.js").read_text(encoding="utf8"))
