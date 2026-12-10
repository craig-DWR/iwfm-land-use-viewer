"""Shared viewer renderer with compatible current and historical imagery modes."""

import json
from pathlib import Path

from model_configuration import prepare_template
from viewer_presentation import validate_design_tokens, viewer_styles


def render_viewer(*, imagery="current", design_tokens=None):
    """Render one imagery mode with validated shared presentation settings."""
    if imagery not in ("current", "historical-naip"):
        raise ValueError(f"Unsupported imagery mode: {imagery!r}; use current or historical-naip")
    assets = Path(__file__).parent / "viewer_assets"
    html = (assets / "base.html").read_text(encoding="utf-8")
    panel_layout = (assets / "panel_layout.html").read_text(encoding="utf-8").strip()
    html = _replace_main_layout(html, panel_layout)
    if design_tokens is None:
        from viewer_presentation import load_design_tokens

        design_tokens = load_design_tokens()
    validate_design_tokens(design_tokens)
    fragments = json.loads((assets / "imagery.json").read_text(encoding="utf-8"))[imagery]
    for name, fragment in fragments.items():
        marker = "@@IMAGERY_" + name.upper() + "@@"
        if html.count(marker) != 1:
            raise ValueError(f"Shared viewer template must contain exactly one {marker}")
        html = html.replace(marker, fragment)
    if "@@IMAGERY_" in html:
        raise ValueError("Unresolved imagery fragment in shared viewer template")
    header_marker = '<span id="status"></span></header>'
    if html.count(header_marker) != 1:
        raise ValueError("Shared viewer template must contain exactly one About insertion point")
    about_markup = (assets / "about_panel.html").read_text(encoding="utf-8").strip()
    # The About markup places the map-coverage status element after the dataset version.
    if about_markup.count('<span id="status"></span>') != 1:
        raise ValueError("About panel markup must contain exactly one status element")
    html = html.replace(header_marker, about_markup + "</header>", 1)
    style_marker = "@@PRESENTATION_STYLES@@"
    script_marker = "@@ABOUT_PANEL_SCRIPT@@"
    if html.count(style_marker) != 1 or html.count(script_marker) != 1:
        raise ValueError("Shared viewer template must contain one presentation and About marker")
    html = html.replace(style_marker, viewer_styles(design_tokens), 1)
    theme_script = (assets / "canvas_theme.js").read_text(encoding="utf-8").strip()
    about_script = (assets / "about_panel.js").read_text(encoding="utf-8").strip()
    html = html.replace(script_marker, theme_script + "\n" + about_script, 1)
    html = prepare_template(html)
    html = _replace_legacy_boundary_drawing(html)
    for source, replacement, description in _CANVAS_THEME_REPLACEMENTS:
        html = _replace_once(html, source, replacement, description)
    interaction_marker = "@@L43_INTERACTIONS@@"
    if html.count(interaction_marker) != 1:
        raise ValueError("Shared viewer template must contain exactly one L4.3 interaction marker")
    interactions = (assets / "l43_interactions.js").read_text(encoding="utf-8").strip()
    html = html.replace(interaction_marker, interactions, 1)
    return html


def _replace_main_layout(html, panel_layout):
    """Use the maintained panel markup while retaining the shared viewer shell."""
    opening = "<main>"
    closing = "</main>"
    if html.count(opening) != 1 or html.count(closing) != 1:
        raise ValueError("Shared viewer template must contain exactly one main layout")
    start = html.index(opening)
    end = html.index(closing, start) + len(closing)
    if end <= start:
        raise ValueError("Shared viewer template has an invalid main layout")
    return html[:start] + panel_layout + html[end:]


def _replace_legacy_boundary_drawing(html):
    """Route boundary rendering through the shared, role-aware canvas painter."""
    start_marker = (
        "for(const [enabled,edges] of "
        "[[$('boundaries').checked,regionEdges],[$('subbasinboundaries').checked,subbasinEdges]])"
    )
    end_marker = "ctx.lineWidth=2.5;ctx.stroke()}"
    if html.count(start_marker) != 1 or html.count(end_marker) != 1:
        raise ValueError("Shared viewer template has unsupported map-boundary drawing markers")
    start = html.index(start_marker)
    end = html.index(end_marker, start) + len(end_marker)
    if end <= start:
        raise ValueError("Shared viewer template has invalid map-boundary drawing markers")
    replacement = "if(window.drawL43Boundaries)window.drawL43Boundaries();"
    return html[:start] + replacement + html[end:]


_CANVAS_THEME_REPLACEMENTS = (
    (
        "const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');"
        "ctx.font='18px system-ui';",
        "const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');"
        "ctx.font=tokenFont('export-meta');",
        "PNG chart metadata font",
    ),
    (
        "ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);"
        "ctx.fillStyle='#14394a';ctx.font='bold 28px system-ui';"
        "ctx.fillText(modelTitle()+' · '+info.title,margin,44);",
        "ctx.fillStyle=tokenColor('chart-background');"
        "ctx.fillRect(0,0,canvas.width,canvas.height);"
        "ctx.fillStyle=tokenColor('header-background');"
        "ctx.font=tokenFont('export-title','bold');"
        "ctx.fillText(modelTitle()+' · '+info.title,margin,44);",
        "PNG chart title and background",
    ),
    (
        "ctx.fillStyle='#425965';ctx.font='18px system-ui';"
        "metaLines.forEach((line,i)=>ctx.fillText(line,margin,80+i*27));",
        "ctx.fillStyle=tokenColor('secondary-text');"
        "ctx.font=tokenFont('export-meta');"
        "metaLines.forEach((line,i)=>ctx.fillText(line,margin,80+i*27));",
        "PNG chart metadata styling",
    ),
    (
        "ctx.fillStyle='#182836';item.lines.forEach((line,k)=>ctx.fillText(line,x+34,y+k*25))",
        "ctx.fillStyle=tokenColor('primary-text');"
        "item.lines.forEach((line,k)=>ctx.fillText(line,x+34,y+k*25))",
        "PNG chart legend text",
    ),
    (
        "ctx.fillStyle='#49616c';ctx.font='15px system-ui';"
        "ctx.fillText('IWFM input intervals end at their timestamps; "
        "the chart does not extrapolate beyond input coverage.',margin,canvas.height-23);",
        "ctx.fillStyle=tokenColor('secondary-text');ctx.font=tokenFont('export-note');"
        "ctx.fillText('IWFM input intervals end at their timestamps; "
        "the chart does not extrapolate beyond input coverage.',margin,canvas.height-23);",
        "PNG chart note styling",
    ),
    (
        "ctx.fillStyle='#edf2f0';ctx.fillRect(0,0,w,h)",
        "ctx.fillStyle=tokenColor('map-background');ctx.fillRect(0,0,w,h)",
        "map canvas background",
    ),
    (
        "ctx.fillStyle=v>0?`rgb(${Math.round(236-180*t)},"
        "${Math.round(238-65*t)},${Math.round(231-94*t)})`:'#e3e8e8';",
        "ctx.fillStyle=v>0?tokenRampColor(t):tokenColor('map-zero');",
        "map acreage ramp",
    ),
    (
        "ctx.strokeStyle='#758a9066';ctx.lineWidth=.45;",
        "ctx.strokeStyle=tokenColor('map-element-edge')+'66';"
        "ctx.lineWidth=tokenNumber('map-element-edge-width');",
        "map element edge",
    ),
    (
        "ctx.strokeStyle=selectedIds.has(key)?'#d4372f':'#164f68';"
        "ctx.lineWidth=selectedIds.has(key)?3:2;",
        "ctx.strokeStyle=selectedIds.has(key)?tokenColor('map-selection'):tokenColor('map-hover');"
        "ctx.lineWidth=selectedIds.has(key)?tokenNumber('map-selection-width'):"
        "tokenNumber('map-hover-width');",
        "map element selection",
    ),
    (
        "ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='#fff';ctx.fillRect(0,0,w,h);",
        "ctx.setTransform(dpr,0,0,dpr,0,0);"
        "ctx.fillStyle=tokenColor('chart-background');ctx.fillRect(0,0,w,h);",
        "chart canvas background",
    ),
    (
        "ctx.font='11px system-ui';ctx.textAlign='right';",
        "ctx.font=tokenFont('chart-tick');ctx.textAlign='right';",
        "chart tick font",
    ),
    (
        "ctx.strokeStyle=i?'#e1e7eb':'#aabac3';ctx.beginPath();"
        "ctx.moveTo(left,yy);ctx.lineTo(w-right,yy);ctx.stroke();"
        "ctx.fillStyle='#4c626b';ctx.fillText(fmt(i*step),left-7,yy+4)",
        "ctx.strokeStyle=i?tokenColor('chart-grid'):tokenColor('chart-baseline');"
        "ctx.lineWidth=tokenNumber('chart-grid-width');ctx.beginPath();"
        "ctx.moveTo(left,yy);ctx.lineTo(w-right,yy);ctx.stroke();"
        "ctx.fillStyle=tokenColor('chart-labels');ctx.fillText(fmt(i*step),left-7,yy+4)",
        "chart axes and grid",
    ),
    (
        "ctx.textAlign='left';ctx.fillStyle='#4c626b';ctx.fillText('acres',4,11);",
        "ctx.textAlign='left';ctx.fillStyle=tokenColor('chart-labels');ctx.fillText('acres',4,11);",
        "chart unit label",
    ),
    (
        "let xx=x(yr+'-01-01');ctx.fillStyle='#4c626b';ctx.textAlign='center';ctx.fillText(yr,xx,h-8)",
        "let xx=x(yr+'-01-01');ctx.fillStyle=tokenColor('chart-labels');"
        "ctx.textAlign='center';ctx.fillText(yr,xx,h-8)",
        "chart year labels",
    ),
    (
        "ctx.strokeStyle='#8899a0';ctx.setLineDash([4,4]);",
        "ctx.strokeStyle=tokenColor('chart-cursor');"
        "ctx.lineWidth=tokenNumber('chart-cursor-width');ctx.setLineDash([4,4]);",
        "chart map-date cursor",
    ),
    (
        "ctx.strokeStyle=seriesColor(g);ctx.lineWidth=2.3;",
        "ctx.strokeStyle=seriesColor(g);ctx.lineWidth=tokenNumber('chart-series-width');",
        "chart series width",
    ),
    (
        "ctx.strokeStyle='#182836';ctx.lineWidth=1;ctx.beginPath();",
        "ctx.strokeStyle=tokenColor('primary-text');"
        "ctx.lineWidth=tokenNumber('chart-cursor-width');ctx.beginPath();",
        "chart hover cursor",
    ),
    (
        "ctx.arc(xx,y(value),3.5,0,2*Math.PI);ctx.fillStyle=seriesColor(g);"
        "ctx.fill();ctx.strokeStyle='#fff';ctx.lineWidth=1;ctx.stroke()",
        "ctx.arc(xx,y(value),tokenNumber('chart-marker-radius'),0,2*Math.PI);"
        "ctx.fillStyle=seriesColor(g);ctx.fill();"
        "ctx.strokeStyle=tokenColor('chart-marker-outline');"
        "ctx.lineWidth=tokenNumber('chart-cursor-width');ctx.stroke()",
        "chart hover markers",
    ),
)


def _replace_once(html, source, replacement, description):
    count = html.count(source)
    if count != 1:
        raise ValueError(
            f"Shared viewer template {description} marker must occur exactly once; found {count}"
        )
    return html.replace(source, replacement, 1)
