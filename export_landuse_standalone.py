#!/usr/bin/env python3
"""Export a single HTML viewer without losing timestamps or stored float32 acreages.
python export_landuse_standalone.py --data landuse_explorer --viewer c2vsim_landuse_explorer_naip.py --html landuse_standalone_naip.html
Requires Python standard library. Open output in a current Edge/Chrome/Firefox browser.
"""

import argparse
import array
import base64
import gzip
import importlib.util
import json
import os
import sqlite3
import shutil
import sys
from contextlib import closing
from pathlib import Path

from viewer_metadata import load_dataset_configuration, validate_dataset_configuration
from viewer_presentation import presentation_token_asset, resolve_viewer_presentation
from viewer_coverage import prepare_export_manifest
from viewer_provenance import (
    build_export_provenance,
    portable_metadata,
    read_snapshot_provenance,
    snapshot_software_metadata,
    source_revision,
    validate_snapshot_payload,
)
from viewer_publication import (
    publish_file_pair,
    temporary_directory,
    validate_distinct_output_paths,
    validate_output_path,
)

API = r"""
const embeddedCache=new Map();let embeddedGeometry,embeddedIndex,embeddedAreas;
async function embeddedBytes(key){
  if(!embeddedCache.has(key))embeddedCache.set(key,(async()=>{
    if(typeof DecompressionStream==='undefined')throw Error('This viewer needs a current browser with gzip decompression support.');
    const encoded=document.getElementById('data-'+key).textContent.trim(),raw=atob(encoded),bytes=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
    return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  })());return embeddedCache.get(key);
}
async function embeddedSource(source){
  const [dictionary,indices]=await Promise.all([embeddedBytes(source+'-values'),embeddedBytes(source+'-indices')]);
  return {values:new Float32Array(dictionary),indices:new Uint32Array(indices),columns:manifest.codes[source].length,dates:manifest.dates[source]};
}
function embeddedPeriods(year){
  year=Number(year);if(!Number.isInteger(year)||year<manifest.start_year||year>manifest.last_year)throw Error('Year outside input coverage');
  const day=`${year}-07-01`,result={};
  for(const [source,dates] of Object.entries(manifest.dates)){
    const effective=dates.find(d=>d>day);if(!effective)throw Error('No input coverage for '+source);
    const i=dates.indexOf(effective),raw=new Date(Date.parse(effective+'T00:00:00Z')-86400000).toISOString().slice(0,10)+' 24:00';
    const coverage=manifest.export_coverage?.sources?.[source];
    result[source]={effective,raw,start:i?dates[i-1]:(coverage?.first_interval_start||null),
      opening_endpoint_retained:!manifest.export_coverage?.restricted||i>0||!!coverage?.first_interval_start};
  }return result;
}
async function embeddedDetail(ids,year){
  const periods=embeddedPeriods(year),series={};
  for(const source of Object.keys(manifest.codes)){
    const d=await embeddedSource(source),n=d.columns,N=embeddedGeometry.length;
    series[source]=d.dates.map((effective,t)=>{
      const values=new Array(n).fill(0);
      for(const id of ids){const offset=d.indices[t*N+embeddedIndex.get(id)]*n;for(let k=0;k<n;k++)values[k]+=d.values[offset+k]}
      const coverage=manifest.export_coverage?.sources?.[source];
      const record={effective,values};
      if(coverage?.chart_end_exclusive&&effective===coverage.last_included_endpoint){
        record.chart_effective=coverage.chart_end_exclusive;
      }
      return record;
    });
  }
  return {ids,acres:ids.reduce((sum,id)=>sum+embeddedAreas.element.get(id).acres,0),count:ids.length,series,periods};
}
async function api(path){
  const u=new URL(path,'https://standalone.invalid'),route=u.pathname;
  if(route==='/api/manifest')return JSON.parse(document.getElementById('data-manifest').textContent);
  if(route==='/api/geometry'){
    embeddedGeometry=JSON.parse(new TextDecoder().decode(await embeddedBytes('geometry')));
    embeddedIndex=new Map(embeddedGeometry.map((g,i)=>[g.id,i]));
    embeddedAreas={element:new Map(),region:new Map(),subbasin:new Map()};
    for(const g of embeddedGeometry)for(const [mode,id] of [['element',g.id],['region',g.region],['subbasin',g.subbasin]]){
      let a=embeddedAreas[mode].get(id)||{acres:0,count:0,region:g.region,ids:[]};a.acres+=g.acres;a.count++;a.ids.push(g.id);embeddedAreas[mode].set(id,a);
    }return embeddedGeometry;
  }
  if(route==='/api/map'){
    const periods=embeddedPeriods(u.searchParams.get('year')),mode=u.searchParams.get('mode')||'element',codes=u.searchParams.get('codes').split(','),pct=u.searchParams.get('percent')==='1',values={};
    if(!embeddedAreas[mode])throw Error('Unknown mode');
    const valid=new Set(Object.values(manifest.codes).flat());if(codes.some(c=>!valid.has(c)))throw Error('Unknown category');
    for(const source of Object.keys(manifest.codes)){
      const columns=codes.filter(c=>manifest.codes[source].includes(c)).map(c=>manifest.codes[source].indexOf(c));if(!columns.length)continue;
      const d=await embeddedSource(source),t=d.dates.indexOf(periods[source].effective),N=embeddedGeometry.length;
      for(let i=0;i<N;i++){
        const g=embeddedGeometry[i],id=mode==='element'?g.id:mode==='region'?g.region:g.subbasin,offset=d.indices[t*N+i]*d.columns;let sum=0;
        for(const k of columns)sum+=d.values[offset+k];values[id]=(values[id]||0)+sum;
      }
    }
    if(pct)for(const id of Object.keys(values)){const acres=embeddedAreas[mode].get(Number(id)).acres;values[id]=acres?100*values[id]/acres:0}
    return {values,effective:Object.fromEntries(Object.entries(periods).map(([s,p])=>[s,p.effective]))};
  }
  if(route==='/api/elements'){
    const ids=[...new Set(u.searchParams.get('ids').split(',').map(Number))].sort((a,b)=>a-b);
    if(!ids.length||ids.length>500||ids.some(id=>!embeddedIndex.has(id)))throw Error('Unknown or oversized selection');
    return embeddedDetail(ids,u.searchParams.get('year'));
  }
  const match=route.match(/^\/api\/(element|region|subbasin)\/(-?\d+)$/);
  if(match){
    const mode=match[1],id=Number(match[2]),info=embeddedAreas[mode].get(id);if(!info)throw Error('Unknown selection');
    const result=await embeddedDetail(info.ids,u.searchParams.get('year'));
    return {...result,id,region:`Subregion ${info.region}`,name:mode==='subbasin'?zoneName(id):null};
  }
  throw Error('Unknown data path: '+path);
}
"""


def encode(data: bytes) -> str:
    """Gzip (level 9, fixed zero timestamp) and base64-encode bytes for an HTML script block."""
    return base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")


def embedded_snapshot_blocks(
    connection: sqlite3.Connection, manifest: dict, snapshot_dates: dict | None = None
) -> list[str]:
    """Encode geometry and selected source intervals as HTML script blocks."""
    elements = connection.execute(
        "SELECT id,region,subbasin,acres,xy FROM elements ORDER BY id"
    ).fetchall()
    geometry = [
        dict(id=element_id, region=region, subbasin=zone, acres=acres, xy=json.loads(xy))
        for element_id, region, zone, acres, xy in elements
    ]
    element_positions = {element[0]: i for i, element in enumerate(elements)}
    element_count = len(elements)
    blocks = []
    blocks.append(
        '<script id="data-manifest" type="application/json">'
        + json.dumps(manifest, separators=(",", ":")).replace("<", "\\u003c")
        + "</script>"
    )

    def add(key, block):
        payload = encode(block)
        blocks.append(f'<script id="data-{key}" type="application/octet-stream">{payload}</script>')
        return len(payload)

    add("geometry", json.dumps(geometry, separators=(",", ":")).encode())
    # Each source keeps its own endpoints; dictionary reuse changes storage, not coverage.
    for source, codes in manifest["codes"].items():
        original_dates = (snapshot_dates or manifest["dates"])[source]
        dates = [
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT effective FROM areas WHERE source=? ORDER BY effective",
                (source,),
            )
        ]
        if dates != original_dates:
            raise ValueError("Manifest/database dates disagree: " + source)
        selected_dates = manifest["dates"][source]
        date_indices = {endpoint: t for t, endpoint in enumerate(selected_dates)}
        indices = array.array("I", [0]) * (element_count * len(selected_dates))
        dictionary = {}
        values = bytearray()
        seen = 0
        for endpoint, element_id, blob in connection.execute(
            "SELECT effective,element,vals FROM areas "
            "WHERE source=? AND effective>=? AND effective<=? ORDER BY effective,element",
            (source, selected_dates[0], selected_dates[-1]),
        ):
            if len(blob) != 4 * len(codes):
                raise ValueError("Unexpected value size")
            index = dictionary.get(blob)
            if index is None:
                index = len(dictionary)
                dictionary[blob] = index
                values.extend(blob)
            indices[date_indices[endpoint] * element_count + element_positions[element_id]] = index
            seen += 1
        if seen != len(indices):
            raise ValueError("Missing source records")
        if sys.byteorder != "little":
            indices.byteswap()
        size = add(source + "-values", values) + add(source + "-indices", indices.tobytes())
        print(
            f"{source}: {seen:,} records -> {len(dictionary):,} unique vectors; embedded {size / 1048576:.2f} MiB",
            flush=True,
        )
    return blocks


def _replace_template_marker(template: str, marker: str, replacement: str, name: str) -> str:
    count = template.count(marker)
    if count != 1:
        raise ValueError(
            f"Unsupported viewer template {name} marker: expected exactly one, found {count}"
        )
    return template.replace(marker, replacement, 1)


def _prepare_standalone_html(template: str, blocks: list[str]) -> str:
    api_marker = (
        "async function api(path){let r=await fetch(path);"
        "if(!r.ok)throw Error(await r.text());return r.json()}"
    )
    startup_marker = (
        "init().catch(e=>{$('status').textContent='Error: '+e.message;console.error(e)});"
    )
    html = _replace_template_marker(template, api_marker, API, "API")
    if html.count(startup_marker) != 1:
        raise ValueError(
            "Unsupported viewer template startup marker: expected exactly one, "
            f"found {html.count(startup_marker)}"
        )
    return _replace_template_marker(
        html,
        "</header>",
        "\n".join(blocks) + "\n</header>",
        "embedded-data insertion",
    )


def export(
    data: Path,
    viewer: Path,
    html: Path,
    *,
    dataset_config: Path | None = None,
    design_tokens: Path | None = None,
    export_start_year: int | None = None,
    export_end_year: int | None = None,
    overwrite: bool = False,
    keep_backup: bool = False,
) -> None:
    """Write one self-contained HTML viewer from an existing snapshot.

    ``data`` is the snapshot directory, ``viewer`` the entry-point script whose
    imagery template (``HTML``) and ``reconcile_dates`` are used, and ``html``
    the output file. Without bounds, every stored interval is embedded. With
    bounds, source records are selected from the interval active on January 1
    through the interval active on December 31 of the inclusive end year.
    Original IWFM endpoints and float32 acreage vectors are preserved.
    For each source, every distinct float32 acreage vector is stored
    once in a dictionary block (``<source>-values``), and a little-endian
    uint32 index block (``<source>-indices``) gives each endpoint and element
    its dictionary position (endpoint-major, elements in ID order). Blocks are
    gzip-compressed and base64-encoded. Raises ValueError if the manifest and
    database dates disagree, a stored vector has an unexpected size, records
    are missing, or the viewer template is unsupported.
    """
    data = Path(data).resolve()
    viewer = Path(viewer).resolve()
    if keep_backup and not overwrite:
        raise ValueError("--keep-backup requires --overwrite")
    html = Path(os.path.abspath(html))
    sidecar = html.with_name(html.name + ".provenance.json")
    repository = Path(__file__).resolve().parent
    design_tokens_override = Path(design_tokens).resolve() if design_tokens is not None else None
    protected_paths = [
        data,
        data / "landuse.sqlite",
        data / "manifest.json",
        data / "snapshot-provenance.json",
        viewer,
        repository,
        dataset_config.resolve() if dataset_config is not None else None,
        design_tokens_override,
    ]
    html = validate_output_path(
        html,
        protected_paths,
        setting="--html",
        allow_existing=overwrite,
        expected_kind="file",
    )
    sidecar = validate_output_path(
        sidecar,
        [html, *protected_paths],
        setting="--html provenance sidecar",
        allow_existing=overwrite,
        expected_kind="file",
    )
    validate_distinct_output_paths((html, sidecar), setting="--html and provenance sidecar")
    if html.suffix.lower() not in (".html", ".htm"):
        raise ValueError(f"--html: use an .html or .htm filename: {html}")

    spec = importlib.util.spec_from_file_location("viewer_template", viewer)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load viewer entry point: {viewer}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    snapshot_manifest = module.reconcile_dates(
        json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    )
    validate_snapshot_payload(data, snapshot_manifest)
    provenance_status, build_record = read_snapshot_provenance(data)
    manifest = prepare_export_manifest(snapshot_manifest, export_start_year, export_end_year)
    if dataset_config is not None:
        manifest["dataset"] = load_dataset_configuration(dataset_config)
    elif manifest.get("dataset") is not None:
        manifest["dataset"] = validate_dataset_configuration(manifest["dataset"])
    design_tokens_origin, design_tokens_path = presentation_token_asset(manifest, design_tokens)
    tokens, presentation = resolve_viewer_presentation(manifest, design_tokens)
    manifest["viewer_presentation"] = presentation
    revision = source_revision(repository)
    manifest["viewer_software"] = snapshot_software_metadata(build_record)
    manifest["portable_provenance"] = portable_metadata(
        build_record=build_record, export_revision=revision
    )
    with closing(
        sqlite3.connect(f"file:{data / 'landuse.sqlite'}?mode=ro", uri=True)
    ) as connection:
        blocks = embedded_snapshot_blocks(
            connection, manifest, snapshot_dates=snapshot_manifest["dates"]
        )
    renderer = getattr(module, "render_viewer", None)
    if callable(renderer) and hasattr(module, "IMAGERY_MODE"):
        template = renderer(
            imagery=module.IMAGERY_MODE,
            design_tokens=tokens,
        )
    else:
        if design_tokens is not None:
            raise ValueError("The selected viewer does not support design-token overrides")
        template = module.HTML
    output = _prepare_standalone_html(template, blocks)
    html.parent.mkdir(parents=True, exist_ok=True)
    stage = temporary_directory(html.parent, ".iwfm-standalone-stage-")
    failure = None
    try:
        staged_html = stage / "viewer.html"
        staged_sidecar = stage / "viewer.html.provenance.json"
        staged_html.write_text(output, encoding="utf-8")
        export_record = build_export_provenance(
            manifest=manifest,
            snapshot_directory=data,
            snapshot_provenance_status=provenance_status,
            snapshot_provenance=build_record,
            repository=repository,
            design_tokens_path=design_tokens_path,
            design_tokens_origin=design_tokens_origin,
            configuration_paths={
                "dataset_declaration": dataset_config.resolve()
                if dataset_config is not None
                else None
            },
            imagery=getattr(module, "IMAGERY_MODE", "unknown"),
            export_html=staged_html,
            viewer_revision=revision,
        )
        staged_sidecar.write_text(
            json.dumps(export_record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        backup_paths = publish_file_pair(
            (staged_html, staged_sidecar),
            (html, sidecar),
            overwrite=overwrite,
            keep_backup=keep_backup,
            protected_paths=protected_paths,
            setting="--html and provenance sidecar",
        )
    except Exception as error:
        failure = error
        raise
    finally:
        if stage.exists():
            try:
                shutil.rmtree(stage)
            except OSError as cleanup_error:
                detail = f"standalone staging cleanup failed at {stage}: {cleanup_error}"
                if failure is not None:
                    detail = f"{failure}; {detail}"
                raise RuntimeError(detail) from cleanup_error
    print(f"Wrote {html}: {html.stat().st_size / 1048576:.2f} MiB", flush=True)
    for backup in backup_paths:
        print(f"Previous viewer artifact retained at: {backup}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--viewer", type=Path, required=True)
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace the existing HTML and provenance sidecar after successful validation",
    )
    parser.add_argument(
        "--keep-backup",
        action="store_true",
        help="Retain the previous HTML and provenance sidecar after overwrite",
    )
    parser.add_argument("--dataset-config", type=Path)
    parser.add_argument("--design-tokens", type=Path)
    parser.add_argument("--export-start-year", type=int)
    parser.add_argument("--export-end-year", type=int)
    arguments = parser.parse_args()
    try:
        export(
            arguments.data,
            arguments.viewer,
            arguments.html,
            dataset_config=arguments.dataset_config,
            design_tokens=arguments.design_tokens,
            export_start_year=arguments.export_start_year,
            export_end_year=arguments.export_end_year,
            overwrite=arguments.overwrite,
            keep_backup=arguments.keep_backup,
        )
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))
