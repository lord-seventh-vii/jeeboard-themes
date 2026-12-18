"""Generate original, resource-only Gboard theme candidates.

The metadata shape and CSS identifiers follow publicly documented community
Gboard v3 theme examples. No third-party images, stylesheets or APK files
are copied. Actual rendering and import still require a device test.
"""
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
OUT.mkdir(exist_ok=True)
data = json.loads((ROOT / "catalog/designs.json").read_text())
assert len(data["themes"]) == 500
assert len({t["id"] for t in data["themes"]}) == 500

def zbytes(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, content in sorted(entries.items()):
            assert re.fullmatch(r"[A-Za-z0-9_.-]+", name)
            info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, content)
    return out.getvalue()

def luminance(c):
    vals = [int(c[i:i+2], 16)/255 for i in (1,3,5)]
    vals = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in vals]
    return sum(v*w for v,w in zip(vals, (.2126,.7152,.0722)))

def mix(a,b,f):
    return "#" + "".join(f"{round(int(a[i:i+2],16)*(1-f)+int(b[i:i+2],16)*f):02x}" for i in (1,3,5))

def theme(t):
    bg,key,fg,toolbar,accent,accentfg = (t[k] for k in ("background","keyBackground","keyText","toolbarText","accent","accentText"))
    assert all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (bg,key,fg,toolbar,accent,accentfg))
    assert re.fullmatch(r"[a-z0-9-]+", t["id"])
    pressed=mix(key,fg,.18)
    apressed=mix(accent,accentfg,.18)
    radius=5 if t["category"].startswith("Minimal") else 14 if "Glass" in t["category"] else 9
    defs={
        "color_header":bg,"color_base":bg,"color_icon_action":toolbar,
        "color_action_default":toolbar,"color_icon":fg,"color_label":fg,
        "color_label_dynamic":fg,"color_label_header_active":toolbar,
        "color_label_header_inactive":toolbar,"color_label_function_key":fg,
        "color_label_space_key":fg,"color_state_label_candidate":toolbar,
        "color_state_label_candidate_selected":accentfg,
        "color_popup_label":fg,"color_popup_background":key,
        "color_state_action":accent,"color_state_action_pressed":apressed,
        "color_state_key":key,"color_state_key_pressed":pressed,
        "color_state_key_dark":key,"color_state_key_dark_pressed":pressed,
        "color_state_key_transparent":bg,"color_state_key_transparent_pressed":pressed,
        "color_state_space_bar":key,"color_state_space_bar_pressed":pressed,
        "color_keyboard_separator":bg,"color_keyboard_top_separator":bg,
        "default_action_key_background_color":accent,
        "default_action_key_background_color_pressed":apressed,
        "default_pill_shaped_key_color":key,
        "default_pill_shaped_key_color_pressed":pressed,
        "default_pill_shaped_key_label_color":fg,
        "default_pill_shaped_key_label_color_pressed":fg,
        "default_pill_shaped_key_icon_color":fg,
        "default_pill_shaped_key_icon_color_pressed":fg,
        "default_borderless_space_bar_color":key,
        "default_borderless_space_bar_color_pressed":pressed,
        "default_background_corner_radius":radius,
    }
    css="\n".join(f"@def {k} {v};" for k,v in defs.items())+"\n"
    css+=".space_bar { background_color: @default_borderless_space_bar_color; background_corner_radius: 30; }\n"
    css+=".space_bar:pressed { background_color: @default_borderless_space_bar_color_pressed; background_corner_radius: 30; }\n"
    meta={"format_version":3,"id":"jeeboard_"+t["id"].replace("-","_"),"name":t["name"],"is_light_theme":luminance(bg)>.45,"lock_key_border":False,"prefer_key_border":True,"style_sheets":["jeeboard.css"]}
    return zbytes({"metadata.json":json.dumps(meta,ensure_ascii=False).encode(),"jeeboard.css":css.encode()})

packs=defaultdict(list)
for t in data["themes"]:
    packs[t["id"].split("-")[0]].append((t,theme(t)))
catalog={"schemaVersion":1,"source":"https://github.com/lord-seventh-vii/jeeboard-themes","status":"experimental; import and rendering untested","packs":[]}
for group,items in sorted(packs.items()):
    filename=f"jeeboard-{group}-v1.zip"
    entries={t["id"]+".zip":b for t,b in items}
    entries["pack.meta"]=("name=JeeBoard "+items[0][0]["category"]+"\nauthor=JeeBoard\n").encode()
    blob=zbytes(entries)
    assert len(blob)<16*1024*1024
    (OUT/filename).write_bytes(blob)
    catalog["packs"].append({"name":"JeeBoard "+items[0][0]["category"],"author":"JeeBoard","fileName":filename,"url":"https://github.com/lord-seventh-vii/jeeboard-themes/releases/download/themes-v1/"+filename,"sha256":hashlib.sha256(blob).hexdigest(),"bytes":len(blob),"themes":[{"name":t["name"],"entry":t["id"]+".zip","preview":None,"preferKeyBorder":True} for t,b in items]})
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        assert z.testzip() is None
        for t,b in items:
            with zipfile.ZipFile(io.BytesIO(z.read(t["id"]+".zip"))) as inner:
                assert inner.testzip() is None
                assert set(inner.namelist())=={"metadata.json","jeeboard.css"}
                assert json.loads(inner.read("metadata.json"))["format_version"]==3
assert sum(len(p["themes"]) for p in catalog["packs"])==500
(OUT/"experimental-catalog.json").write_text(json.dumps(catalog,indent=2)+"\n")
print("Generated and structurally checked 500 resource-only candidate ZIPs in 10 packs. Device test pending.")
