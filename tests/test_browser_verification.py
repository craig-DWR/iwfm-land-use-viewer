import json
import os
import re
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen

import export_landuse_standalone
from model_configuration import prepare_template
from synthetic_inputs import create_adapter_inputs, create_two_element_mesh
from test_snapshot_deployment import make_snapshot


ROOT = Path(__file__).resolve().parents[1]
GROUP_LABEL = '<img src=x onerror=window.__xss=true> & "quoted" Ω <span>literal</span> init();'
API_MARKER = (
    "async function api(path){let r=await fetch(path);"
    "if(!r.ok)throw Error(await r.text());return r.json()}"
)
STARTUP_MARKER = "init().catch(e=>{$('status').textContent='Error: '+e.message;console.error(e)});"


_BROWSER_PROBE = r"""
(async()=>{
  const assertions=[];
  const check=(name,passed,actual='')=>assertions.push({
    name,passed:!!passed,actual:String(actual)
  });
  const waitFor=async(test,name)=>{
    const deadline=Date.now()+10000;
    while(Date.now()<deadline){
      if(test())return;
      await new Promise(resolve=>setTimeout(resolve,25));
    }
    throw Error('Timed out waiting for '+name);
  };
  const valueFor=(row,group)=>{
    const key=group.id||group.codes.join(',');
    return row?.values instanceof Map?row.values.get(key):row?.[group.name];
  };
  const parseCsv=text=>text.replace(/^\uFEFF/,'').trim().split(/\r?\n/).map(line=>{
    const fields=[];let field='',quoted=false;
    for(let i=0;i<line.length;i++){
      const character=line[i];
      if(quoted&&character==='"'&&line[i+1]==='"'){field+='"';i++}
      else if(character==='"')quoted=!quoted;
      else if(character===','&&!quoted){fields.push(field);field=''}
      else field+=character;
    }
    fields.push(field);return fields;
  });
  const pointer=(x,y,shiftKey=false)=>{
    const canvas=$('map');
    canvas.setPointerCapture=()=>{};
    canvas.onpointerdown({button:0,pointerId:41,offsetX:x,offsetY:y,shiftKey});
    canvas.onpointerup({button:0,pointerId:41,offsetX:x,offsetY:y,shiftKey});
  };
  try{
    await waitFor(()=>typeof manifest!=='undefined'&&manifest&&geometry.length===2&&
      typeof $('map').onpointerdown==='function',
      'synthetic manifest and geometry');
    const parameters=new URLSearchParams(location.search);
    const deployment=parameters.get('deployment');
    const imagery=parameters.get('imagery');
    const groupLabel=manifest.model_configuration.groups[0].label;
    check('two synthetic elements',manifest.count===2&&geometry.length===2,
      `${manifest.count}/${geometry.length}`);
    check('independent source intervals',
      JSON.stringify(manifest.dates.nonponded)!==JSON.stringify(manifest.dates.urban),
      JSON.stringify(manifest.dates));
    check('expected synthetic IDs and labels',
      manifest.codes.nonponded.join('|')==='nonponded:OR|nonponded:GR|nonponded:AL'&&
      manifest.labels['nonponded:OR']==='Shared'&&
      manifest.labels['nonponded:GR']==='Shared'&&
      manifest.labels['nonponded:AL']==='date');
    const declaredModel='Fixture <img src=x onerror=window.__xss=true> & "declared"';
    $('about-toggle').click();
    await waitFor(()=>!$('about-panel').hidden&&
      $('about-model').textContent===declaredModel,'dataset About details');
    check('About uses literal owner-declared text and verified manifest facts',
      $('about-toggle').getAttribute('aria-expanded')==='true'&&
      $('about-model').textContent===declaredModel&&
      $('about-model').querySelector('img')===null&&
      $('viewer-title').textContent===declaredModel+' land use inputs'&&
      $('dataset-summary').textContent==='synthetic'&&
      $('status').textContent==='Display years 2019–2019'&&
      $('dataset-status').textContent==='development'&&
      !($('viewer-title').textContent+$('dataset-line').textContent).includes('browser-fixture')&&
      $('about-dataset-id').textContent==='browser-fixture'&&
      $('about-toggle').textContent.trim()==='About this viewer and dataset'&&
      $('about-source-coverage').childElementCount===Object.keys(manifest.dates).length&&
      $('about-map-coverage').textContent==='2019–2019'&&
      $('about-dataset-schema').textContent==='Version 1'&&
      $('about-project-schema').textContent==='Version 2'&&
      $('about-interface').textContent==='Version 1.0'&&
      $('about-token-schema').textContent==='Version 1'&&
      $('about-token-asset').textContent.startsWith('explicit override · SHA-256 ')&&
      $('about-software').textContent==='Not defined'&&
      $('about-revision').textContent==='Not recorded'&&
      manifest.project_schema_version===2&&window.__xss!==true,
      JSON.stringify({model:$('about-model').textContent,
        headerLine:$('dataset-line').textContent.replace(/\s+/g,' ').trim(),
        toggle:$('about-toggle').textContent.trim(),
        coverage:$('about-map-coverage').textContent,
        sourceCount:$('about-source-coverage').childElementCount}));
    check('shared token override controls the rendered header',
      getComputedStyle(document.querySelector('header')).backgroundColor==='rgb(16, 32, 48)',
      getComputedStyle(document.querySelector('header')).backgroundColor);
    check('shared token override controls rendered control styling',
      getComputedStyle($('go')).backgroundColor==='rgb(225, 210, 195)',
      getComputedStyle($('go')).backgroundColor);
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('About panel closes with Escape and returns keyboard focus',
      $('about-panel').hidden&&document.activeElement===$('about-toggle'),
      `${$('about-panel').hidden}/${document.activeElement?.id}`);
    await waitFor(()=>$('maplegend')?.textContent.includes('acres'),
      'map legend initialization');
    check('configured generic model initializes without rice categories',
      $('metric').value==='group:ag'&&
      !Object.values(manifest.codes).flat().some(code=>/^RI_|rice/i.test(code))&&
      manifest.model_configuration.groups[0].color==='#123456',
      `${$('metric').value}/${Object.values(manifest.codes).flat().join('|')}`);
    const pixel=(canvas,x,y)=>[...canvas.getContext('2d').getImageData(x,y,1,1).data]
      .slice(0,3).join(',');
    const canvas=$('map');
    check('map canvas is rendered',canvas.width>0&&canvas.height>0,
      `${canvas.width}x${canvas.height}`);
    const imageryControl=$('imageryyear');
    if(imagery==='historical-naip'){
      const selectedYear=$('year').value;
      $('aerial').checked=false;
      $('aerial').dispatchEvent(new Event('change',{bubbles:true}));
      imageryControl.value='2020';
      imageryControl.dispatchEvent(new Event('change',{bubbles:true}));
      await new Promise(resolve=>setTimeout(resolve,30));
      check('historical imagery changes independently',
        imageryControl.value==='2020'&&$('year').value===selectedYear,
        `imagery=${imageryControl.value}, land-use=${$('year').value}`);
    }else{
      $('aerial').checked=false;
      $('aerial').dispatchEvent(new Event('change',{bubbles:true}));
      check('current mode has no historical imagery selector',imageryControl===null);
    }
    await waitFor(()=>pixel($('map'),1,1)==='42,59,76','map background token');
    check('shared token override controls the rendered map canvas background',
      pixel($('map'),1,1)==='42,59,76',pixel($('map'),1,1));
    const legend=$('maplegend');
    check('configured legend text remains literal',
      legend.querySelector('img')===null&&legend.textContent.startsWith(groupLabel)&&
      window.__xss!==true,legend.textContent);

    const points=geometry.flatMap(item=>item.xy.map(screen));
    const bounds={
      left:Math.min(...points.map(point=>point[0]))-4,
      right:Math.max(...points.map(point=>point[0]))+4,
      top:Math.min(...points.map(point=>point[1]))-4,
      bottom:Math.max(...points.map(point=>point[1]))+4
    };
    $('boxselect').click();
    const map=$('map');
    map.setPointerCapture=()=>{};
    map.onpointerdown({button:0,pointerId:42,offsetX:bounds.left,
      offsetY:bounds.top,shiftKey:false});
    map.onpointermove({offsetX:bounds.right,offsetY:bounds.bottom});
    map.onpointerup({offsetX:bounds.right,offsetY:bounds.bottom,shiftKey:false});
    await waitFor(()=>selectedIds.size===2&&selectedData,'box selection');
    check('box selects both elements',
      [...selectedIds].sort((a,b)=>a-b).join(',')==='1,2'&&selectedData.count===2,
      [...selectedIds].sort((a,b)=>a-b).join(','));
    $('clearselection').click();
    await waitFor(()=>selectedData===null,'selection clear');

    const first=geometry.find(item=>item.id===1);
    const center=first.xy.reduce((sum,point)=>[sum[0]+point[0]/first.xy.length,
      sum[1]+point[1]/first.xy.length],[0,0]);
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData,
      'single-element map selection');
    check('canvas hit-testing selects element 1',
      selectedIds.size===1&&selectedIds.has(1),[...selectedIds]);
    await waitFor(()=>pixel($('chart'),1,1)==='245,230,215','chart background token');
    check('shared token override controls the rendered chart canvas background',
      pixel($('chart'),1,1)==='245,230,215',pixel($('chart'),1,1));
    check('July 1 map date and source endpoints are retained',
      $('valuedate').textContent==='Areas on July 1, 2019'&&
      $('periods').textContent.includes('Input intervals covering July 1, 2019')&&
      selectedData.periods.nonponded.effective==='2019-10-01'&&
      selectedData.periods.urban.effective==='2020-04-01',
      $('periods').textContent);
    const second=geometry.find(item=>item.id===2);
    const secondCenter=second.xy.reduce((sum,point)=>[sum[0]+point[0]/second.xy.length,
      sum[1]+point[1]/second.xy.length],[0,0]);
    pointer(...screen(secondCenter),true);
    await waitFor(()=>selectedIds.size===2&&selectedData?.count===2,
      'shift-click selection addition');
    check('shift-click adds a second element',
      selectedIds.size===2&&selectedIds.has(1)&&selectedIds.has(2),
      [...selectedIds].sort((a,b)=>a-b));
    pointer(...screen(center),true);
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(2)&&selectedData?.count===1,
      'shift-click selection removal');
    check('shift-click removes an already selected element',
      selectedIds.size===1&&selectedIds.has(2),[...selectedIds]);
    pointer(...screen(center),true);
    await waitFor(()=>selectedIds.size===2&&selectedData?.count===2,
      'shift-click selection restoration');
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData?.count===1,
      'single-element selection restoration');

    const coordinates=geometry.flatMap(item=>item.xy);
    const domain=[
      Math.min(...coordinates.map(point=>point[0])),
      Math.min(...coordinates.map(point=>point[1])),
      Math.max(...coordinates.map(point=>point[0])),
      Math.max(...coordinates.map(point=>point[1]))
    ];
    const fitScale=Math.min(($('map').clientWidth-30)/(domain[2]-domain[0]),
      ($('map').clientHeight-30)/(domain[3]-domain[1]));
    $('zoomin').click();
    check('zoom control changes the current map scale',view.scale>fitScale,view.scale);
    $('resetzoom').click();
    check('reset view restores the complete geometry extent',
      Math.abs(view.scale-fitScale)<1e-12&&
      Math.abs(view.x-($('map').clientWidth/2-(domain[0]+domain[2])*fitScale/2))<1e-9&&
      Math.abs(view.y-($('map').clientHeight/2+(domain[1]+domain[3])*fitScale/2))<1e-9,
      JSON.stringify({scale:view.scale,expected:fitScale}));

    const chooseMode=async nextMode=>{
      $('mode').value=nextMode;
      $('mode').dispatchEvent(new Event('change',{bubbles:true}));
      await waitFor(()=>mode()===nextMode&&selectedData===null,'mode '+nextMode);
    };
    await chooseMode('region');
    pointer(...screen(center));
    await waitFor(()=>selectedData&&selectedData.count===2,'subregion selection');
    check('subregion selection retains both elements',
      selectedData.count===2&&$('element').textContent.includes('Subregion 1'),
      $('element').textContent);
    await chooseMode('subbasin');
    pointer(...screen(center));
    await waitFor(()=>selectedData&&selectedData.count===2,'zone selection');
    check('configured zone assignment is selectable',
      selectedData.count===2&&$('element').textContent.includes('Fixture zone'),
      $('element').textContent);
    await chooseMode('element');
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData,
      'element selection after geographic modes');

    const categories=new Set(manifest.codes.nonponded);
    document.querySelectorAll('.cat').forEach(input=>{
      input.checked=categories.has(input.value);
    });
    $('nonpondedgroup').checked=false;
    renderDetail();
    const separate=chartState.groupsNow;
    const actualRow=chartState.rows.find(row=>row.date==='2019-01-01');
    check('duplicate labels keep three technical chart series',
      separate.length===3&&separate[0].name==='Shared'&&
      separate[1].name==='Shared'&&separate[2].name==='date'&&actualRow&&
      valueFor(actualRow,separate[0])===11&&valueFor(actualRow,separate[1])===22&&
      valueFor(actualRow,separate[2])===33,
      actualRow&&separate.map(group=>[group.id,valueFor(actualRow,group)]));
    check('detail table preserves duplicate-label values',
      [...$('values').querySelectorAll('tr')].slice(1).map(row=>
        row.querySelectorAll('td')[1].textContent).join(',')==='11.00,22.00,33.00',
      $('values').textContent);
    chartReadout('2019-07-01','Map date');
    check('chart readout retains duplicate series',
      ($('charttip').textContent.match(/Shared:/g)||[]).length===2&&
      $('charttip').textContent.includes('11 acres')&&
      $('charttip').textContent.includes('22 acres'),
      $('charttip').textContent);
    hoverChart({offsetX:100});
    check('chart hover updates the readout',
      $('charttip').textContent.startsWith('Chart cursor:'),
      $('charttip').textContent);

    const syntheticGroups=[
      {id:'nonponded:OR',name:'Shared',codes:['nonponded:OR']},
      {id:'nonponded:GR',name:'Shared',codes:['nonponded:GR']},
      {id:'nonponded:AL',name:'date',codes:['nonponded:AL']},
      {id:'group:ag',name:'Combined',codes:['nonponded:OR','nonponded:GR']}
    ];
    const syntheticRows=chartRows({series:{nonponded:[
      {effective:'2019-10-01',values:[10,20,30]}
    ]}},syntheticGroups);
    const firstRow=syntheticRows.find(row=>row.date==='2019-01-01');
    check('chart structural dates and 10/20/30 series values are distinct',
      firstRow?.date==='2019-01-01'&&
      valueFor(firstRow,syntheticGroups[0])===10&&
      valueFor(firstRow,syntheticGroups[1])===20&&
      valueFor(firstRow,syntheticGroups[2])===30&&
      valueFor(firstRow,syntheticGroups[3])===30,
      firstRow&&syntheticGroups.map(group=>[group.id,valueFor(firstRow,group)]));
    const coverageGroups=[
      {id:'nonponded:OR',name:'Nonponded',codes:['nonponded:OR']},
      {id:'urban:urban',name:'Urban',codes:['urban:urban']}
    ];
    const coverageRows=chartRows({series:{
      nonponded:[
        {effective:'2019-10-01',values:[10,20,30]},
        {effective:'2020-01-01',values:[0,0,0]}
      ],
      urban:[
        {effective:'2019-04-01',values:[5]},
        {effective:'2020-04-01',values:[0]}
      ]
    }},coverageGroups);
    const coverageRow=coverageRows.find(row=>row.date==='2020-01-01');
    check('missing coverage stays distinct from a covered zero',
      valueFor(coverageRow,coverageGroups[0])===null&&
      valueFor(coverageRow,coverageGroups[1])===0,
      coverageRow&&coverageGroups.map(group=>valueFor(coverageRow,group)));

    $('nonpondedgroup').checked=true;
    renderDetail();
    const combined=chartState.groupsNow.find(group=>group.id==='group:ag');
    const combinedRow=chartState.rows.find(row=>row.date==='2019-01-01');
    check('configured grouping sums by category ID',
      !!combined&&valueFor(combinedRow,combined)===33,
      combined&&valueFor(combinedRow,combined));
    chartReadout('2019-07-01','Map date');
    check('group label remains literal in chart readout',
      $('charttip').querySelector('img')===null&&
      $('charttip').textContent.includes(groupLabel)&&window.__xss!==true,
      $('charttip').textContent);

    manifest.model_configuration.groups=[
      ...manifest.model_configuration.groups,
      {
        id:'group:overlap',label:'Overlapping crops',
        members:['nonponded:GR','nonponded:AL'],color:'#654321',
        chart_toggle:'rice',minimum_members:2
      }
    ];
    $('rice').checked=true;
    $('nonpondedgroup').checked=true;
    renderDetail();
    const overlapping=chartState.groupsNow;
    const overlapRow=chartState.rows.find(row=>row.date==='2019-01-01');
    const overlapCodes=overlapping.flatMap(group=>group.codes);
    check('overlapping configured groups honor first-match precedence once',
      overlapping.map(group=>group.id).join('|')==='group:ag|nonponded:AL'&&
      overlapCodes.length===3&&new Set(overlapCodes).size===3&&
      valueFor(overlapRow,overlapping[0])===33&&
      valueFor(overlapRow,overlapping[1])===33,
      overlapping.map(group=>[group.id,group.codes,
        overlapRow&&valueFor(overlapRow,group)]));

    const literalCategoryLabel='Land use — "quoted" & <span>literal</span> init();';
    manifest.labels['nonponded:OR']='constructor';
    manifest.labels['nonponded:GR']='__proto__';
    manifest.labels['nonponded:AL']=literalCategoryLabel;
    $('nonpondedgroup').checked=false;
    $('rice').checked=false;
    renderDetail();
    const identityGroups=chartState.groupsNow;
    const identityRow=chartState.rows.find(row=>row.date==='2019-01-01');
    check('property-like and literal category labels preserve distinct series',
      identityGroups.map(group=>group.name).join('|')===
        `constructor|__proto__|${literalCategoryLabel}`&&
      identityGroups.map(group=>valueFor(identityRow,group)).join(',')==='11,22,33',
      identityGroups.map(group=>[group.id,group.name,
        identityRow&&valueFor(identityRow,group)]));
    chartReadout('2019-07-01','Map date');
    check('Unicode, quoted, ampersand, and markup-like labels remain literal',
      $('values').querySelector('img')===null&&
      $('charttip').querySelector('img')===null&&
      $('charttip').textContent.includes(literalCategoryLabel)&&
      $('values').textContent.includes(literalCategoryLabel)&&
      window.__xss!==true,$('charttip').textContent);

    $('nonpondedgroup').checked=false;
    renderDetail();
    $('exportscope').value='charted';
    const originalCreate=URL.createObjectURL;
    const originalRevoke=URL.revokeObjectURL;
    const originalClick=HTMLAnchorElement.prototype.click;
    URL.createObjectURL=blob=>{window.__downloadBlob=blob;return 'blob:l41-test'};
    URL.revokeObjectURL=()=>{};
    HTMLAnchorElement.prototype.click=function(){window.__downloadName=this.download};
    exportCsv();
    const csv=await window.__downloadBlob.text();
    const csvRows=parseCsv(csv),csvHeader=csvRows[0];
    const codeColumn=csvHeader.indexOf('category_codes');
    const acreageColumn=csvHeader.indexOf('acres');
    const intervalColumn=csvHeader.indexOf('interval_start_inclusive');
    const firstInterval=new Map(csvRows.slice(1)
      .filter(row=>row[intervalColumn]==='2019-01-01')
      .map(row=>[row[codeColumn],Number(row[acreageColumn])]));
    check('charted CSV retains duplicate-label categories and values',
      window.__downloadName.endsWith('charted_categories.csv')&&
      firstInterval.get('nonponded:OR')===11&&
      firstInterval.get('nonponded:GR')===22&&
      firstInterval.get('nonponded:AL')===33,
      [...firstInterval]);
    await exportChart();
    const png=window.__downloadBlob;
    const pngBytes=new Uint8Array(await png.arrayBuffer());
    check('PNG chart export produces image bytes',
      png.type==='image/png'&&pngBytes.length>100&&
      [137,80,78,71].every((byte,index)=>pngBytes[index]===byte),
      `${png.type}, ${pngBytes.length} bytes`);
    URL.createObjectURL=originalCreate;
    URL.revokeObjectURL=originalRevoke;
    HTMLAnchorElement.prototype.click=originalClick;
    $('clearselection').click();
    check('clear selection resets map, detail, chart, and export state',
      selectedIds.size===0&&selectedData===null&&chartState===null&&
      $('values').querySelectorAll('tr').length===0&&$('exportcsv').disabled,
      JSON.stringify({selectedIds:[...selectedIds],
        hasDetail:!!selectedData,hasChart:!!chartState}));
    check('no uncaught browser errors',window.__browserErrors.length===0,
      window.__browserErrors.join(' | '));
    window.__browserTestReport={
      deployment,imagery,passed:assertions.every(assertion=>assertion.passed),
      assertions,errors:window.__browserErrors
    };
  }catch(error){
    assertions.push({name:'browser probe completed',passed:false,
      actual:error.stack||String(error)});
    window.__browserTestReport={
      deployment:new URLSearchParams(location.search).get('deployment'),
      imagery:new URLSearchParams(location.search).get('imagery'),
      passed:false,assertions,errors:window.__browserErrors||[]
    };
  }
  const output=document.createElement('pre');
  output.id='browser-test-result';
  output.textContent=JSON.stringify(window.__browserTestReport);
  document.body.append(output);
})()
"""


_UNCONFIGURED_BROWSER_PROBE = r"""
(async()=>{
  const assertions=[];
  const check=(name,passed,actual='')=>assertions.push({
    name,passed:!!passed,actual:String(actual)
  });
  const waitFor=async(test,name)=>{
    const deadline=Date.now()+10000;
    while(Date.now()<deadline){
      if(test())return;
      await new Promise(resolve=>setTimeout(resolve,25));
    }
    throw Error('Timed out waiting for '+name+'; status='+$('status')?.textContent+
      ', manifestCodes='+JSON.stringify(typeof manifest==='undefined'?null:manifest?.codes)+
      ', geometryCount='+(typeof geometry==='undefined'?'missing':geometry.length)+
      ', mapHandler='+typeof $('map').onpointerdown);
  };
  const valueFor=(row,group)=>{
    const key=group.id||group.codes.join(',');
    return row?.values instanceof Map?row.values.get(key):row?.[group.name];
  };
  const parseCsv=text=>text.replace(/^\uFEFF/,'').trim().split(/\r?\n/).map(line=>{
    const fields=[];let field='',quoted=false;
    for(let i=0;i<line.length;i++){
      const character=line[i];
      if(quoted&&character==='"'&&line[i+1]==='"'){field+='"';i++}
      else if(character==='"')quoted=!quoted;
      else if(character===','&&!quoted){fields.push(field);field=''}
      else field+=character;
    }
    fields.push(field);return fields;
  });
  const pointer=(x,y)=>{
    const canvas=$('map');
    canvas.setPointerCapture=()=>{};
    canvas.onpointerdown({button:0,pointerId:51,offsetX:x,offsetY:y,shiftKey:false});
    canvas.onpointerup({button:0,pointerId:51,offsetX:x,offsetY:y,shiftKey:false});
  };
  try{
    await waitFor(()=>typeof manifest!=='undefined'&&manifest&&geometry.length===2&&
      typeof $('map').onpointerdown==='function',
      'unconfigured manifest and geometry');
    const parameters=new URLSearchParams(location.search);
    const deployment=parameters.get('deployment');
    const imagery=parameters.get('imagery');
    check('ordinary unconfigured categories remain available',
      !manifest.model_configuration&&manifest.codes.urban.join('|')==='U'&&
      manifest.labels.U==='Urban'&&
      new Set(Object.values(manifest.labels)).size===Object.keys(manifest.labels).length,
      JSON.stringify({configuration:!!manifest.model_configuration,
        codes:manifest.codes.urban,labels:manifest.labels}));
    $('metric').value='U';
    $('metric').dispatchEvent(new Event('change',{bubbles:true}));
    await waitFor(()=>mapValues[1]===14&&mapValues[2]===24,
      'latest-year element map values');
    const latestMap=await api('/api/map?year=1993&mode=element&codes=U&percent=0');
    check('latest-year map matches values for its ending interval',
      latestMap.values[1]===14&&latestMap.values[2]===24&&
      (deployment!=='unconfigured-local'||
        latestMap.effective?.urban==='1993-10-01'),
      JSON.stringify(latestMap));
    const riceGroup=grouped(manifest.codes.ponded);
    check('unconfigured rice categories retain the built-in group',
      riceGroup.length===1&&riceGroup[0].name==='All rice'&&
      riceGroup[0].codes.join('|')==='RI_FL|RI_NFL|RI_NDC',
      riceGroup.map(group=>[group.name,group.codes]));
    $('percent').checked=true;
    $('percent').dispatchEvent(new Event('change',{bubbles:true}));
    await waitFor(()=>mapValues[1]===140&&mapValues[2]===120,
      'percentage map values');
    check('map percentages use the known 10- and 20-acre denominators',
      mapValues[1]===140&&mapValues[2]===120,JSON.stringify(mapValues));
    $('percent').checked=false;
    $('percent').dispatchEvent(new Event('change',{bubbles:true}));
    const changeYear=async year=>{
      $('year').value=String(year);
      $('year').dispatchEvent(new Event('change',{bubbles:true}));
      await waitFor(()=>mapValues[1]===(year===1990?11:14)&&
        mapValues[2]===(year===1990?21:24),'map year '+year);
    };
    await waitFor(()=>mapValues[1]===14&&mapValues[2]===24,
      'acreage map after percentage mode');
    await changeYear(1990);
    check('changing the display year changes map values',
      mapValues[1]===11&&mapValues[2]===21,JSON.stringify(mapValues));
    $('percent').checked=true;
    $('percent').dispatchEvent(new Event('change',{bubbles:true}));
    await waitFor(()=>mapValues[1]===110&&mapValues[2]===105,
      '1990 acreage percentages');
    check('1990 percentages use the same known element-acreage denominators',
      mapValues[1]===110&&mapValues[2]===105,JSON.stringify(mapValues));
    $('percent').checked=false;
    $('percent').dispatchEvent(new Event('change',{bubbles:true}));
    await waitFor(()=>mapValues[1]===11&&mapValues[2]===21,
      '1990 acreage values after percentage mode');
    const first=geometry.find(item=>item.id===1);
    const center=first.xy.reduce((sum,point)=>[sum[0]+point[0]/first.xy.length,
      sum[1]+point[1]/first.xy.length],[0,0]);
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData&&chartState,
      'unconfigured element chart');
    const urbanGroups=grouped(['U']);
    const firstYearRow=chartState.rows.find(row=>row.date==='1990-01-01');
    check('unconfigured chart groups retain category identity and expected value',
      urbanGroups.length===1&&urbanGroups[0].name==='Urban'&&
      urbanGroups[0].codes.join('|')==='U'&&valueFor(firstYearRow,urbanGroups[0])===11,
      JSON.stringify({groups:urbanGroups.map(group=>[group.name,group.codes]),
        value:firstYearRow&&valueFor(firstYearRow,urbanGroups[0])}));
    await changeYear(1993);
    await waitFor(()=>chartState?.selectedDate==='1993-07-01',
      'updated unconfigured chart map date');
    const latestYearRow=chartState.rows.find(row=>row.date==='1992-10-01');
    check('unconfigured chart follows a display-year change',
      selectedData.acres===10&&valueFor(latestYearRow,chartState.groupsNow[0])===14,
      JSON.stringify({acres:selectedData.acres,
        mapDate:chartState.selectedDate,
        intervalStart:latestYearRow?.date,
        value:latestYearRow&&valueFor(latestYearRow,chartState.groupsNow[0])}));

    const originalCreate=URL.createObjectURL;
    const originalRevoke=URL.revokeObjectURL;
    const originalClick=HTMLAnchorElement.prototype.click;
    try{
      URL.createObjectURL=blob=>{window.__downloadBlob=blob;return 'blob:l41-unconfigured'};
      URL.revokeObjectURL=()=>{};
      HTMLAnchorElement.prototype.click=function(){window.__downloadName=this.download};
      $('exportscope').value='charted';
      await exportCsv();
      const csvRows=parseCsv(await window.__downloadBlob.text());
      const header=csvRows[0];
      const codeColumn=header.indexOf('category_codes');
      const acreageColumn=header.indexOf('acres');
      const intervalColumn=header.indexOf('interval_start_inclusive');
      const intervalEndColumn=header.indexOf('interval_end_exclusive');
      const latestInterval=new Map(csvRows.slice(1)
        .filter(row=>row[intervalColumn]==='1992-10-01')
        .map(row=>[row[codeColumn],
          [Number(row[acreageColumn]),row[intervalEndColumn]]]));
      check('unconfigured CSV export preserves category and year values',
        latestInterval.get('U')?.[0]===14&&
        latestInterval.get('U')?.[1]==='1993-10-01'&&
        window.__downloadName.endsWith('charted_categories.csv'),
        JSON.stringify({name:window.__downloadName,header,csvRows,latest:[...latestInterval]}));
    }finally{
      URL.createObjectURL=originalCreate;
      URL.revokeObjectURL=originalRevoke;
      HTMLAnchorElement.prototype.click=originalClick;
    }
    check('no uncaught browser errors',window.__browserErrors.length===0,
      window.__browserErrors.join(' | '));
    window.__browserTestReport={
      deployment,imagery,passed:assertions.every(assertion=>assertion.passed),
      assertions,errors:window.__browserErrors
    };
  }catch(error){
    assertions.push({name:'browser probe completed',passed:false,
      actual:error.stack||String(error)});
    window.__browserTestReport={
      deployment:new URLSearchParams(location.search).get('deployment'),
      imagery:new URLSearchParams(location.search).get('imagery'),
      passed:false,assertions,errors:window.__browserErrors||[]
    };
  }
  const output=document.createElement('pre');
  output.id='browser-test-result';
  output.textContent=JSON.stringify(window.__browserTestReport);
  document.body.append(output);
})()
"""


# Representative widths follow the L4.2 acceptance viewports; they are not fixed layouts.
_LAYOUT_VIEWPORTS = ((1366, 768), (1536, 864), (1920, 1080), (640, 900))

_VIEWPORT_PROBE = r"""
(()=>{
  const parameters=new URLSearchParams(location.search);
  const output=document.createElement('pre');
  output.id='browser-test-result';
  output.textContent=JSON.stringify({
    deployment:parameters.get('deployment'),imagery:parameters.get('imagery'),passed:true,
    assertions:[{name:'viewport measured',passed:true,actual:innerWidth+'x'+innerHeight}],
    metrics:{viewport:[innerWidth,innerHeight]},errors:[]
  });
  document.body.append(output);
})()
"""

_LAYOUT_BROWSER_PROBE = r"""
(async()=>{
  const assertions=[];
  const check=(name,passed,actual='')=>assertions.push({
    name,passed:!!passed,actual:String(actual)
  });
  const waitFor=async(test,name)=>{
    const deadline=Date.now()+10000;
    while(Date.now()<deadline){
      if(test())return;
      await new Promise(resolve=>setTimeout(resolve,25));
    }
    throw Error('Timed out waiting for '+name);
  };
  const box=target=>{
    const rect=(typeof target==='string'?$(target):target).getBoundingClientRect();
    return {left:Math.round(rect.left),top:Math.round(rect.top),
      right:Math.round(rect.right),bottom:Math.round(rect.bottom),
      width:Math.round(rect.width),height:Math.round(rect.height)};
  };
  const metrics={};
  try{
    await waitFor(()=>typeof manifest!=='undefined'&&manifest&&geometry.length===2&&
      typeof $('map').onpointerdown==='function'&&
      $('maplegend')?.textContent.includes('acres'),'layout initialization');
    const width=innerWidth,height=innerHeight;
    const narrow=width<=Number.parseFloat(tokenValue('layout-narrow-breakpoint'));
    const header=box(document.querySelector('header'));
    const toggle=box('about-toggle');
    Object.assign(metrics,{viewport:[width,height],narrow,header,toggle});
    check('header and About control are visible',
      header.top>=0&&header.bottom<=height&&toggle.width>0&&
      toggle.left>=0&&toggle.right<=width,JSON.stringify({header,toggle}));
    await waitFor(()=>$('dataset-status').textContent!=='','header dataset declaration');
    const title=box('viewer-title'),line=box('dataset-line');
    const statusStyle=getComputedStyle($('dataset-status'));
    Object.assign(metrics,{title,line});
    check('dataset information follows the title and status is outlined',
      (narrow?line.top>=title.bottom-1:line.left>=title.right&&line.right<=toggle.left)&&
      statusStyle.borderTopStyle==='solid'&&statusStyle.display!=='none',
      JSON.stringify({title,line,toggle,border:statusStyle.borderTopStyle}));
    check('page has no horizontal overflow',
      document.documentElement.scrollWidth<=width+1,
      document.documentElement.scrollWidth);
    const controls=['mode','year','metric'].map(box);
    metrics.controls=controls;
    check('principal controls are visible without scrolling',
      controls.every(rect=>rect.width>0&&rect.top>=header.bottom-1&&rect.bottom<=height),
      JSON.stringify(controls));
    const map=box('map');
    metrics.map=map;
    check('map workspace has a usable rendered size',
      map.width>=(narrow?240:400)&&map.height>=250,JSON.stringify(map));
    if(!narrow)check('desktop map fits below the header within the viewport',
      map.top>=header.bottom-1&&map.bottom<=height+1,JSON.stringify(map));
    if(!narrow)check('desktop workspace fits without page scrolling',
      document.documentElement.scrollHeight<=height+1,
      document.documentElement.scrollHeight);
    if(narrow)check('narrow map follows a bounded control panel',
      map.top<=height*1.25,JSON.stringify(map));
    const first=geometry.find(item=>item.id===1);
    const center=first.xy.reduce((sum,point)=>[sum[0]+point[0]/first.xy.length,
      sum[1]+point[1]/first.xy.length],[0,0]);
    const canvas=$('map');
    canvas.setPointerCapture=()=>{};
    const [x,y]=screen(center);
    canvas.onpointerdown({button:0,pointerId:43,offsetX:x,offsetY:y,shiftKey:false});
    canvas.onpointerup({button:0,pointerId:43,offsetX:x,offsetY:y,shiftKey:false});
    await waitFor(()=>selectedData&&chartState,'layout chart selection');
    const chart=box('chart');
    metrics.chart=chart;
    check('chart has a usable rendered size',chart.width>=240&&chart.height>=150,
      JSON.stringify(chart));
    $('about-toggle').click();
    await waitFor(()=>!$('about-panel').hidden&&
      $('about-model').textContent!=='Not recorded','About panel opening');
    const panel=$('about-panel'),about=box(panel);
    metrics.about=about;
    check('About panel is anchored below the header and inside the viewport',
      about.top>=header.bottom-1&&about.bottom<=height+1&&
      about.left>=0&&about.right<=width+1,JSON.stringify(about));
    panel.scrollTop=panel.scrollHeight;
    const last=box('about-source-coverage');
    check('complete About content can be scrolled into view',
      panel.scrollTop+panel.clientHeight>=panel.scrollHeight-1&&
      last.bottom<=about.bottom+1,
      JSON.stringify({scrollTop:panel.scrollTop,client:panel.clientHeight,
        scrollHeight:panel.scrollHeight,last}));
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('Escape closes the About panel and restores focus',
      panel.hidden&&document.activeElement===$('about-toggle'),
      document.activeElement?.id);
    check('no uncaught browser errors',window.__browserErrors.length===0,
      window.__browserErrors.join(' | '));
  }catch(error){
    assertions.push({name:'layout probe completed',passed:false,
      actual:error.stack||String(error)});
  }
  const parameters=new URLSearchParams(location.search);
  window.__browserTestReport={
    deployment:parameters.get('deployment'),imagery:parameters.get('imagery'),
    passed:assertions.length>0&&assertions.every(assertion=>assertion.passed),
    assertions,metrics,errors:window.__browserErrors||[]
  };
  const output=document.createElement('pre');
  output.id='browser-test-result';
  output.textContent=JSON.stringify(window.__browserTestReport);
  document.body.append(output);
})()
"""


def discover_browsers():
    requested = os.environ.get("IWFM_LAND_USE_BROWSER")
    if requested:
        executable = Path(requested)
        if not executable.is_file():
            resolved = shutil.which(requested)
            if resolved:
                executable = Path(resolved)
        if not executable.is_file():
            raise RuntimeError(
                f"IWFM_LAND_USE_BROWSER does not name an installed browser: {requested}"
            )
        return [(executable.stem, executable)]

    candidates = []
    for variable, vendor, product, executable_name in (
        ("ProgramFiles", "Google", "Chrome", "chrome.exe"),
        ("ProgramFiles(x86)", "Google", "Chrome", "chrome.exe"),
        ("ProgramFiles", "Microsoft", "Edge", "msedge.exe"),
        ("ProgramFiles(x86)", "Microsoft", "Edge", "msedge.exe"),
    ):
        base = os.environ.get(variable)
        if base:
            candidates.append((Path(base) / vendor / product / "Application" / executable_name))
    for name in ("chrome.exe", "chrome", "msedge.exe", "msedge"):
        resolved = shutil.which(name)
        if resolved:
            candidates.append(Path(resolved))

    browsers = []
    seen = set()
    for executable in candidates:
        key = str(executable.resolve()).casefold()
        if executable.is_file() and key not in seen:
            seen.add(key)
            browsers.append((executable.stem, executable))
    if not browsers:
        raise RuntimeError(
            "Headless browser verification requires an installed Chrome or Edge executable; "
            "no browser was discovered."
        )
    return browsers


def _query_browser_version(name, executable):
    """Read the browser's version banner; headless tests verify it launches."""
    result = subprocess.run(
        [str(executable), "--version"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    version = (result.stdout + result.stderr).strip()
    if not re.search(r"\b\d+(?:\.\d+){2,}\b", version):
        detail = version or f"process exited with code {result.returncode} without a version"
        raise RuntimeError(f"Could not query {name} version: {detail}")
    return version, result.returncode


def _instrument_html(html, probe=_BROWSER_PROBE):
    prelude = (
        "<script>window.__browserErrors=[];"
        "addEventListener('error',event=>{if(event.message)"
        "window.__browserErrors.push(event.message)},true);"
        "addEventListener('unhandledrejection',event=>"
        "window.__browserErrors.push(String(event.reason)));</script>"
    )
    if html.count("</header>") != 1 or html.count("</html>") != 1:
        raise AssertionError("Browser fixture template markers must each occur exactly once")
    html = html.replace("</header>", prelude + "</header>", 1)
    return html.replace("</html>", f"<script>{probe}</script></html>", 1)


class _ResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self._reading = False
        self.content = []

    def handle_starttag(self, tag, attrs):
        if tag == "pre" and dict(attrs).get("id") == "browser-test-result":
            self._reading = True

    def handle_endtag(self, tag):
        if tag == "pre" and self._reading:
            self._reading = False

    def handle_data(self, data):
        if self._reading:
            self.content.append(data)


class BrowserVersionTests(unittest.TestCase):
    def test_version_banner_is_accepted_when_browser_returns_nonzero(self):
        result = SimpleNamespace(
            stdout="Microsoft Edge 158.0.4370.45",
            stderr="",
            returncode=1,
        )
        with patch.object(subprocess, "run", return_value=result):
            version, exit_code = _query_browser_version("msedge", Path("msedge.exe"))
        self.assertEqual(version, "Microsoft Edge 158.0.4370.45")
        self.assertEqual(exit_code, 1)

    def test_missing_version_banner_is_rejected(self):
        result = SimpleNamespace(stdout="", stderr="", returncode=0)
        with patch.object(subprocess, "run", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "without a version"):
                _query_browser_version("msedge", Path("msedge.exe"))


def _parse_report(document):
    parser = _ResultParser()
    parser.feed(document)
    if not parser.content:
        raise AssertionError("Headless browser did not return a test report")
    return json.loads("".join(parser.content))


def _free_port():
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        return connection.getsockname()[1]


def _add_default_rice_values(snapshot, manifest):
    codes = ["RI_FL", "RI_NFL", "RI_NDC"]
    dates = manifest["dates"]["urban"]
    manifest["dates"]["ponded"] = dates
    manifest["codes"]["ponded"] = codes
    manifest["labels"].update(
        {
            "RI_FL": "Rice flood",
            "RI_NFL": "Rice non-flood",
            "RI_NDC": "Rice double crop",
        }
    )
    with sqlite3.connect(snapshot / "landuse.sqlite") as connection:
        for date_index, effective in enumerate(dates):
            for element_id, first_value in ((1, 1.0), (2, 2.0)):
                values = [first_value + date_index + offset for offset in range(len(codes))]
                connection.execute(
                    "INSERT INTO areas VALUES (?,?,?,?)",
                    (
                        "ponded",
                        effective,
                        element_id,
                        struct.pack("<" + "f" * len(values), *values),
                    ),
                )
    (snapshot / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


@contextmanager
def _serve_static(directory, probe=_BROWSER_PROBE):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def do_GET(self):
            path = Path(self.translate_path(self.path))
            if path.suffix.lower() not in {".html", ".htm"}:
                return super().do_GET()
            try:
                html = path.read_text(encoding="utf-8")
            except OSError:
                return super().do_GET()
            payload = _instrument_html(html, probe).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    started = False
    try:
        thread.start()
        started = True
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        if started:
            server.shutdown()
        server.server_close()
        if started:
            thread.join(timeout=5)
            if thread.is_alive():
                raise AssertionError("Static browser test server did not stop cleanly")


@contextmanager
def _serve_viewer(script, snapshot, probe=_BROWSER_PROBE):
    port = _free_port()
    process = subprocess.Popen(
        [
            sys.executable,
            "-S",
            "-B",
            str(ROOT / script),
            "serve",
            "--output",
            str(snapshot),
            "--port",
            str(port),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        backend = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if process.poll() is not None:
                error = process.stderr.read() if process.stderr else ""
                raise AssertionError(f"Viewer server exited before starting: {error}")
            try:
                with urlopen(backend + "/", timeout=0.25) as response:
                    response.read()
                break
            except (OSError, URLError):
                time.sleep(0.05)
        else:
            raise AssertionError("Viewer server did not start before the timeout")

        class ProxyHandler(SimpleHTTPRequestHandler):
            def do_GET(self):
                try:
                    with urlopen(backend + self.path, timeout=5) as response:
                        payload = response.read()
                        status = response.status
                        content_type = response.headers.get("Content-Type", "application/json")
                except Exception as error:
                    self.send_error(502, str(error))
                    return
                if self.path.split("?", 1)[0] == "/":
                    html = _instrument_html(payload.decode("utf-8"), probe)
                    payload = html.encode("utf-8")
                    content_type = "text/html; charset=utf-8"
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format, *args):
                return

        proxy = ThreadingHTTPServer(("127.0.0.1", 0), ProxyHandler)
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        started = False
        try:
            thread.start()
            started = True
            yield f"http://127.0.0.1:{proxy.server_port}"
        finally:
            if started:
                proxy.shutdown()
            proxy.server_close()
            if started:
                thread.join(timeout=5)
                if thread.is_alive():
                    raise AssertionError("Viewer browser test proxy did not stop cleanly")
    finally:
        _stop_process(process)


def _stop_process(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    if process.stderr:
        process.stderr.close()


class BrowserVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browsers = discover_browsers()
        cls.temporary = tempfile.TemporaryDirectory(prefix="iwfm-l41-browser-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.directory = Path(cls.temporary.name)
        cls.outputs = cls.directory / "outputs"
        cls.outputs.mkdir()
        unconfigured = cls.outputs / "unconfigured"
        unconfigured.mkdir()
        cls.unconfigured_snapshot = unconfigured / "snapshot"
        _add_default_rice_values(
            cls.unconfigured_snapshot, make_snapshot(cls.unconfigured_snapshot)
        )
        fixture = cls.directory / "input"
        fixture.mkdir()
        rootzone = create_adapter_inputs(fixture)
        _, _, preprocessor = create_two_element_mesh(fixture)
        zone_definition = fixture / "ZoneDef_fixture.dat"
        zone_definition.write_text("1 / ZEXTENT\n1 Fixture zone\n1 1\n2 1\n", encoding="utf-8")
        configuration = {
            "version": 1,
            "model_title": "L4.1 Synthetic Browser Fixture",
            "export_filename_prefix": "L41_test",
            "categories": {
                "nonponded:OR": {"label": "Shared"},
                "nonponded:GR": {"label": "Shared"},
                "nonponded:AL": {"label": "date"},
            },
            "groups": [
                {
                    "id": "group:ag",
                    "label": GROUP_LABEL,
                    "members": ["nonponded:OR", "nonponded:GR"],
                    "color": "#123456",
                    "chart_toggle": "nonpondedgroup",
                    "minimum_members": 2,
                }
            ],
            "initial_map_category": "group:ag",
            "zones": {
                "singular": "Test zone",
                "plural": "Test zones",
                "names": {"1": "Fixture zone"},
            },
        }
        config_path = fixture / "presentation.json"
        config_path.write_text(json.dumps(configuration), encoding="utf-8")
        dataset_config = fixture / "dataset.json"
        dataset_config.write_text(
            json.dumps(
                {
                    "version": 1,
                    "model": 'Fixture <img src=x onerror=window.__xss=true> & "declared"',
                    "dataset_id": "browser-fixture",
                    "version_label": "synthetic",
                    "status": "development",
                    "status_note": "Synthetic owner declaration for browser checks.",
                }
            ),
            encoding="utf-8",
        )
        tokens = json.loads(
            (ROOT / "viewer_assets" / "design_tokens.json").read_text(encoding="utf-8")
        )
        tokens["colors"]["header_background"] = "#102030"
        tokens["colors"]["map_background"] = "#2A3B4C"
        tokens["colors"]["chart_background"] = "#F5E6D7"
        tokens["colors"]["button_background"] = "#E1D2C3"
        token_path = fixture / "design-tokens.json"
        token_path.write_text(json.dumps(tokens), encoding="utf-8")

        cls.modes = {
            "current": "c2vsim_landuse_explorer_expanded.py",
            "historical-naip": "c2vsim_landuse_explorer_naip.py",
        }
        import c2vsim_landuse_explorer_expanded as current
        import c2vsim_landuse_explorer_naip as historical

        modules = {"current": current, "historical-naip": historical}
        for imagery, script in cls.modes.items():
            snapshot = cls.outputs / imagery / "snapshot"
            snapshot.parent.mkdir()
            args = SimpleNamespace(
                input=str(fixture),
                output=str(snapshot),
                start_year=2019,
                utm_zone=10,
                reader="iwfm-io",
                rootzone_main=str(rootzone),
                preprocessor_main=str(preprocessor),
                simulation_main=None,
                zone_definition=str(zone_definition),
                coverage_start="2018-10-01",
                model_config=str(config_path),
                dataset_config=str(dataset_config),
                design_tokens=str(token_path),
                project_schema_version=2,
            )
            modules[imagery].build(args)
            standalone = cls.outputs / imagery / "standalone.html"
            result = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "-B",
                    str(ROOT / "export_landuse_standalone.py"),
                    "--data",
                    str(snapshot),
                    "--viewer",
                    str(ROOT / script),
                    "--html",
                    str(standalone),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(
                    f"Standalone {imagery} export failed:\n{result.stdout}\n{result.stderr}"
                )
            static = cls.outputs / imagery / "static"
            result = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "-B",
                    str(ROOT / script),
                    "export-web",
                    "--output",
                    str(snapshot),
                    "--web-output",
                    str(static),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(
                    f"Static {imagery} export failed:\n{result.stdout}\n{result.stderr}"
                )

            unconfigured_output = unconfigured / imagery
            unconfigured_output.mkdir()
            standalone = unconfigured_output / "standalone.html"
            result = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "-B",
                    str(ROOT / "export_landuse_standalone.py"),
                    "--data",
                    str(cls.unconfigured_snapshot),
                    "--viewer",
                    str(ROOT / script),
                    "--html",
                    str(standalone),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(
                    f"Unconfigured standalone {imagery} export failed:\n"
                    f"{result.stdout}\n{result.stderr}"
                )
            static = unconfigured_output / "static"
            result = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "-B",
                    str(ROOT / script),
                    "export-web",
                    "--output",
                    str(cls.unconfigured_snapshot),
                    "--web-output",
                    str(static),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(
                    f"Unconfigured static {imagery} export failed:\n"
                    f"{result.stdout}\n{result.stderr}"
                )

        versions = []
        for name, executable in cls.browsers:
            version, exit_code = _query_browser_version(name, executable)
            versions.append(
                {
                    "name": name,
                    "executable": str(executable),
                    "version": version,
                    "version_exit_code": exit_code,
                }
            )
        print("HEADLESS_BROWSER_DISCOVERY " + json.dumps(versions, sort_keys=True))

    def test_synthetic_interactions_in_all_deployment_modes(self):
        failures = []
        static_root = self.outputs
        with _serve_static(static_root) as static_base:
            for name, executable in self.browsers:
                for imagery, script in self.modes.items():
                    snapshot = self.outputs / imagery / "snapshot"
                    with _serve_viewer(script, snapshot) as local_base:
                        report = self._run_page(
                            name,
                            executable,
                            local_base + "/",
                            "local",
                            imagery,
                        )
                        if not report["passed"]:
                            failures.append(report)
                    for deployment, url in (
                        (
                            "standalone",
                            f"{static_base}/{imagery}/standalone.html",
                        ),
                        (
                            "static",
                            f"{static_base}/{imagery}/static/index.html",
                        ),
                    ):
                        report = self._run_page(
                            name,
                            executable,
                            url,
                            deployment,
                            imagery,
                        )
                        if not report["passed"]:
                            failures.append(report)
        self.assertFalse(
            failures,
            "Headless browser regressions:\n" + json.dumps(failures, indent=2),
        )

    def test_unconfigured_multiyear_snapshot_in_all_deployment_modes(self):
        failures = []
        with _serve_static(self.outputs, _UNCONFIGURED_BROWSER_PROBE) as static_base:
            for name, executable in self.browsers:
                for imagery, script in self.modes.items():
                    with _serve_viewer(
                        script, self.unconfigured_snapshot, _UNCONFIGURED_BROWSER_PROBE
                    ) as local_base:
                        report = self._run_page(
                            name, executable, local_base + "/", "unconfigured-local", imagery
                        )
                        if not report["passed"]:
                            failures.append(report)
                    for deployment, url in (
                        (
                            "unconfigured-standalone",
                            f"{static_base}/unconfigured/{imagery}/standalone.html",
                        ),
                        (
                            "unconfigured-static",
                            f"{static_base}/unconfigured/{imagery}/static/index.html",
                        ),
                    ):
                        report = self._run_page(name, executable, url, deployment, imagery)
                        if not report["passed"]:
                            failures.append(report)
        self.assertFalse(
            failures,
            "Unconfigured snapshot browser regressions:\n" + json.dumps(failures, indent=2),
        )

    def test_standalone_viewer_opens_from_a_file_url(self):
        failures = []
        for name, executable in self.browsers:
            for imagery in self.modes:
                standalone = self.outputs / imagery / "standalone.html"
                browser_file = self.outputs / imagery / "standalone-browser-test.html"
                browser_file.write_text(
                    _instrument_html(standalone.read_text(encoding="utf-8")),
                    encoding="utf-8",
                )
                report = self._run_page(
                    name,
                    executable,
                    browser_file.resolve().as_uri(),
                    "standalone-file",
                    imagery,
                )
                if not report["passed"]:
                    failures.append(report)
        self.assertFalse(
            failures,
            "Direct-file standalone browser regressions:\n" + json.dumps(failures, indent=2),
        )

    def test_representative_responsive_layouts(self):
        failures = []
        cases = [("current", size) for size in _LAYOUT_VIEWPORTS]
        cases += [("historical-naip", _LAYOUT_VIEWPORTS[0]), ("historical-naip", (640, 900))]
        calibration = self.outputs / "viewport-calibration.html"
        calibration.write_text(
            f"<!doctype html><html><body><script>{_VIEWPORT_PROBE}</script></body></html>",
            encoding="utf-8",
        )
        for name, executable in self.browsers:
            # Headless window sizes include browser insets; calibrate to CSS viewport sizes.
            measured = self._run_page(
                name, executable, calibration.resolve().as_uri(), "viewport", "none"
            )["metrics"]["viewport"]
            insets = (1600 - measured[0], 1000 - measured[1])
            for imagery, (width, height) in cases:
                standalone = self.outputs / imagery / "standalone.html"
                browser_file = self.outputs / imagery / f"layout-{width}x{height}.html"
                browser_file.write_text(
                    _instrument_html(standalone.read_text(encoding="utf-8"), _LAYOUT_BROWSER_PROBE),
                    encoding="utf-8",
                )
                report = self._run_page(
                    name,
                    executable,
                    browser_file.resolve().as_uri(),
                    f"layout-{width}x{height}",
                    imagery,
                    window_size=(width + insets[0], height + insets[1]),
                )
                viewport = report["metrics"].get("viewport")
                if (
                    not report["passed"]
                    or not viewport
                    or abs(viewport[0] - width) > 2
                    or abs(viewport[1] - height) > 2
                ):
                    failures.append(report)
        self.assertFalse(
            failures,
            "Responsive layout regressions:\n" + json.dumps(failures, indent=2),
        )

    def _run_page(
        self, browser_name, executable, url, deployment, imagery, window_size=(1600, 1000)
    ):
        url += f"?deployment={deployment}&imagery={imagery}"
        try:
            with tempfile.TemporaryDirectory(prefix="iwfm-l41-profile-") as profile:
                result = subprocess.run(
                    [
                        str(executable),
                        "--headless=new",
                        "--disable-gpu",
                        "--disable-background-networking",
                        "--disable-component-update",
                        "--disable-sync",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                        f"--user-data-dir={profile}",
                        f"--window-size={window_size[0]},{window_size[1]}",
                        "--virtual-time-budget=15000",
                        "--dump-dom",
                        url,
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=60,
                )
        except subprocess.TimeoutExpired as error:
            raise AssertionError(
                f"{browser_name} timed out for {deployment}/{imagery} after 60 seconds"
            ) from error
        if result.returncode:
            raise AssertionError(
                f"{browser_name} failed for {deployment}/{imagery} "
                f"(exit {result.returncode}):\n{result.stderr[-3000:]}"
            )
        report = _parse_report(result.stdout)
        report["browser"] = browser_name
        print("HEADLESS_BROWSER_RESULT " + json.dumps(report, sort_keys=True))
        self.assertEqual(report["deployment"], deployment)
        self.assertEqual(report["imagery"], imagery)
        self.assertTrue(report["assertions"], report)
        return report

    def test_standalone_embedded_manifest_preserves_startup_like_text(self):
        for imagery in self.modes:
            html = (self.outputs / imagery / "standalone.html").read_text(encoding="utf-8")
            match = re.search(
                r'<script id="data-manifest" type="application/json">(.*?)</script>',
                html,
                re.DOTALL,
            )
            self.assertIsNotNone(match)
            manifest = json.loads(match.group(1))
            self.assertEqual(manifest["model_configuration"]["groups"][0]["label"], GROUP_LABEL)

    def test_standalone_template_rejects_missing_or_duplicate_markers(self):
        markers = (
            API_MARKER,
            STARTUP_MARKER,
            "</header>",
        )
        template = "\n".join(markers)
        for marker in markers:
            for changed in (
                template.replace(marker, "", 1),
                template.replace(marker, marker + marker, 1),
            ):
                with self.subTest(marker=marker, count=changed.count(marker)):
                    with self.assertRaisesRegex(ValueError, "Unsupported viewer template"):
                        export_landuse_standalone._prepare_standalone_html(changed, [])

    def test_shared_template_rejects_missing_or_duplicate_markers(self):
        rendered = (ROOT / "viewer_assets" / "base.html").read_text(encoding="utf-8")
        fragments = json.loads(
            (ROOT / "viewer_assets" / "imagery.json").read_text(encoding="utf-8")
        )["current"]
        for name, fragment in fragments.items():
            marker = "@@IMAGERY_" + name.upper() + "@@"
            self.assertEqual(rendered.count(marker), 1)
            rendered = rendered.replace(marker, fragment)
        marker = "function active(){"
        self.assertEqual(rendered.count(marker), 1)
        for changed in (
            rendered.replace(marker, "", 1),
            rendered.replace(marker, marker + marker, 1),
        ):
            with self.subTest(count=changed.count(marker)):
                with self.assertRaisesRegex(ValueError, "Unsupported viewer template marker"):
                    prepare_template(changed)


if __name__ == "__main__":
    unittest.main()
