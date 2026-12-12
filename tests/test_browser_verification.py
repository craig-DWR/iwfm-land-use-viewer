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
from contextlib import closing, contextmanager
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen

import export_landuse_standalone
from model_configuration import prepare_template, resolve_configuration
from synthetic_inputs import create_adapter_inputs, create_two_element_mesh
from test_snapshot_deployment import make_independent_period_snapshot, make_snapshot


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
  const dispatchPointer=(canvas,type,x,y,shiftKey=false,pointerId=41)=>{
    const rect=canvas.getBoundingClientRect();
    canvas.dispatchEvent(new PointerEvent(type,{
      bubbles:true,cancelable:true,pointerId,pointerType:'mouse',button:0,shiftKey,
      clientX:rect.left+x,clientY:rect.top+y
    }));
  };
  const pointer=(x,y,shiftKey=false)=>{
    const canvas=$('map');
    canvas.setPointerCapture=()=>{};
    dispatchPointer(canvas,'pointerdown',x,y,shiftKey);
    dispatchPointer(canvas,'pointerup',x,y,shiftKey);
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
    const declaredVersion=
      'Synthetic regression reference for desktop and narrow browser interaction checks';
    const aboutButton=$('about-toggle');
    const aboutBounds=aboutButton.getBoundingClientRect();
    const aboutHit=document.elementFromPoint(
      aboutBounds.x+aboutBounds.width/2,aboutBounds.y+aboutBounds.height/2
    );
    check('About control center is an unobstructed pointer target',
      aboutHit===aboutButton&&aboutBounds.width>0&&aboutBounds.height>0,
      `${aboutHit?.id}/${aboutBounds.width}x${aboutBounds.height}`);
    $('about-toggle').click();
    await waitFor(()=>!$('about-panel').hidden&&
      $('about-model').textContent===declaredModel,'dataset About details');
    check('About uses literal owner-declared text and verified manifest facts',
      $('about-toggle').getAttribute('aria-expanded')==='true'&&
      $('about-model').textContent===declaredModel&&
      $('about-model').querySelector('img')===null&&
      $('viewer-title').textContent===declaredModel+' land use inputs'&&
      $('dataset-summary').textContent===declaredVersion&&
      $('about-version-label').textContent===declaredVersion&&
      $('status').textContent==='Display years 2019–2019'&&
      $('dataset-status').textContent==='development'&&
      !($('viewer-title').textContent+$('dataset-line').textContent).includes('browser-fixture')&&
      $('about-dataset-id').textContent==='browser-fixture'&&
      $('about-toggle').textContent.trim()==='About this viewer and dataset'&&
      $('about-source-coverage').childElementCount===Object.keys(manifest.dates).length&&
      $('about-map-coverage').textContent==='2019–2019'&&
      $('about-dataset-schema').textContent==='Version 1'&&
      !$('about-geographic-qualification').hidden&&
      $('about-geographic-text').textContent===manifest.dataset.geographic_qualification.about&&
      !$('about-geographic-text').querySelector('img')&&
      $('about-project-schema').textContent==='Version 2'&&
      $('about-interface').textContent==='Version 1.0'&&
      $('about-token-schema').textContent==='Version 1'&&
      $('about-token-asset').textContent.startsWith('explicit override · SHA-256 ')&&
      $('about-software').textContent==='IWFM Land Use Viewer'&&
      /^[0-9a-f]{12} \((clean|modified) working tree\)$/.test($('about-revision').textContent)&&
      /^(Unavailable|[0-9a-f]{12} \((clean|modified) working tree\))$/.test($('about-export-revision').textContent)&&
      /^(Unavailable|[0-9a-f]{12} \((clean|modified) working tree\))$/.test($('about-serving-revision').textContent)&&
      $('about-provenance').textContent.startsWith('Available and matched to this snapshot')&&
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
    $('about-toggle').click();
    let outsidePointerReachedTarget=false;
    $('mode').addEventListener('pointerdown',event=>{
      outsidePointerReachedTarget=true;
      window.__outsidePointerDefaultPrevented=event.defaultPrevented;
    },{once:true});
    $('mode').dispatchEvent(new PointerEvent('pointerdown',{
      bubbles:true,cancelable:true,pointerType:'mouse'
    }));
    check('About dismisses outside its panel without consuming the intended pointer event',
      $('about-panel').hidden&&$('about-toggle').getAttribute('aria-expanded')==='false'&&
      outsidePointerReachedTarget&&!window.__outsidePointerDefaultPrevented,
      `${$('about-panel').hidden}/${outsidePointerReachedTarget}/`+
        `${window.__outsidePointerDefaultPrevented}`);
    await waitFor(()=>$('maplegend')?.textContent.includes('acres'),
      'map legend initialization');
    const geographicLegend=$('geographiclegend');
    const initialBoundaryIds=[...geographicLegend.querySelectorAll('[data-boundary-id]')]
      .map(entry=>entry.dataset.boundaryId);
    const domainEntry=geographicLegend.querySelector('[data-boundary-id="domain"]');
    const domainLines=domainEntry?.querySelectorAll('svg line');
    check('geographic legend reflects displayed boundaries and preserves thematic legend',
      !geographicLegend.hidden&&initialBoundaryIds.includes('domain')&&
      !initialBoundaryIds.includes('zones')&&
      $('maplegend').textContent.includes(groupLabel)&&
      domainLines?.[0].getAttribute('stroke')===tokenColor('map-overlay-background')&&
      domainLines?.[0].getAttribute('stroke-width')==='5'&&
      domainLines?.[1].getAttribute('stroke')===tokenColor('map-domain-boundary')&&
      domainLines?.[1].getAttribute('stroke-width')==='3.5'&&
      domainEntry.querySelector('svg').getAttribute('aria-hidden')==='true',
      JSON.stringify({initialBoundaryIds,domainStyles:Array.from(domainLines||[])
        .map(line=>[line.getAttribute('stroke'),line.getAttribute('stroke-width')])}));
    check('configured generic model initializes without rice categories',
      $('metric').value==='group:ag'&&
      !Object.values(manifest.codes).flat().some(code=>/^RI_|rice/i.test(code))&&
      manifest.model_configuration.groups[0].color==='#123456',
      `${$('metric').value}/${Object.values(manifest.codes).flat().join('|')}`);
    const mapAppearance=$('mapappearance');
    const collapsedAppearanceWidth=mapAppearance.getBoundingClientRect().width;
    mapAppearance.open=true;
    const mapAppearanceBounds=mapAppearance.getBoundingClientRect();
    const opacityBounds=$('opacity').getBoundingClientRect();
    mapAppearance.open=false;
    check('map appearance controls fit the compact map overlay',
      mapAppearance.parentElement===$('mapwrap')&&
      !mapAppearance.open&&
      mapAppearance.querySelector('#domainboundary')!==null&&
      collapsedAppearanceWidth<170&&
      mapAppearanceBounds.width<=260&&
      opacityBounds.width>=mapAppearanceBounds.width-80&&
      opacityBounds.right<=mapAppearanceBounds.right+1,
      JSON.stringify({collapsedWidth:collapsedAppearanceWidth,
        width:mapAppearanceBounds.width,
        opacityWidth:opacityBounds.width,open:mapAppearance.open}));
    const appearanceSummary=mapAppearance.querySelector('summary');
    mapAppearance.open=true;
    $('opacity').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));
    check('map appearance remains open while its controls are used',
      mapAppearance.open,mapAppearance.open);
    document.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));
    check('outside pointer dismisses map appearance',
      !mapAppearance.open,!mapAppearance.open);
    mapAppearance.open=true;
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('Escape dismisses map appearance and returns focus to its summary',
      !mapAppearance.open&&document.activeElement===appearanceSummary,
      `${mapAppearance.open}/${document.activeElement?.textContent}`);
    check('geographic navigation is an accessible primary-panel combobox',
      $('goto').closest('.geographic-navigation')!==null&&
      $('goto').getAttribute('role')==='combobox'&&
      $('goto').getAttribute('aria-controls')==='gotooptions'&&
      $('gotooptions').getAttribute('role')==='listbox'&&
      $('gotooptions').children.length===2&&
      $('map').tabIndex===0,
      `${$('gotooptions').children.length}/${$('map').tabIndex}`);
    check('zoom window has a distinct magnifier and dashed-box icon',
      $('boxzoom').getAttribute('aria-label')==='Zoom to window'&&
      $('boxzoom').title==='Zoom to window — drag a rectangle on the map'&&
      $('boxzoom').querySelector('svg rect[stroke-dasharray]')!==null&&
      $('boxzoom').querySelector('svg circle')!==null&&
      $('boxselect').querySelector('svg path')!==null,
      `${$('boxzoom').title}/${$('boxzoom').querySelector('svg')?.outerHTML}`);
    const pixel=(canvas,x,y)=>[...canvas.getContext('2d').getImageData(x,y,1,1).data]
      .slice(0,3).join(',');
    const canvas=$('map');
    check('map canvas is rendered',canvas.width>0&&canvas.height>0,
      `${canvas.width}x${canvas.height}`);
    const mapContext=canvas.getContext('2d');
    const originalCanvasMethods={
      beginPath:mapContext.beginPath,
      lineTo:mapContext.lineTo,
      stroke:mapContext.stroke
    };
    const selectedStrokeSegments=[];
    let currentPathSegments=0;
    mapContext.beginPath=function(){
      currentPathSegments=0;
      return originalCanvasMethods.beginPath.call(this);
    };
    mapContext.lineTo=function(...args){
      currentPathSegments++;
      return originalCanvasMethods.lineTo.apply(this,args);
    };
    mapContext.stroke=function(...args){
      if(String(this.strokeStyle).toLowerCase()===
          tokenColor('map-selection').toLowerCase()){
        selectedStrokeSegments.push(currentPathSegments);
      }
      return originalCanvasMethods.stroke.apply(this,args);
    };
    const originalSelectedIds=selectedIds;
    selectedIds=new Set(geometry.map(element=>element.id));
    window.drawL43Boundaries();
    const uniqueSelectedEdges=new Set();
    let selectedElementEdgeCount=0;
    for(const element of geometry){
      if(!selectedIds.has(element.id))continue;
      selectedElementEdgeCount+=element.xy.length;
      for(let index=0;index<element.xy.length;index++){
        const start=element.xy[index],end=element.xy[(index+1)%element.xy.length];
        const a=`${start[0].toFixed(3)},${start[1].toFixed(3)}`;
        const b=`${end[0].toFixed(3)},${end[1].toFixed(3)}`;
        uniqueSelectedEdges.add(a<b?`${a}|${b}`:`${b}|${a}`);
      }
    }
    selectedIds=originalSelectedIds;
    mapContext.beginPath=originalCanvasMethods.beginPath;
    mapContext.lineTo=originalCanvasMethods.lineTo;
    mapContext.stroke=originalCanvasMethods.stroke;
    draw();
    check('selected element edges are stroked once, including shared internal edges',
      selectedElementEdgeCount>uniqueSelectedEdges.size&&
      selectedStrokeSegments.length===1&&
      selectedStrokeSegments[0]===uniqueSelectedEdges.size,
      JSON.stringify({selectedElementEdgeCount,uniqueEdgeCount:uniqueSelectedEdges.size,
        selectedStrokeSegments}));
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
    const domainPixelsBeforeTokenChange=new Uint8Array($('map').getContext('2d')
      .getImageData(0,0,$('map').width,$('map').height).data);
    document.documentElement.style.setProperty('--colors-map-domain-boundary','#112233');
    document.documentElement.style.setProperty('--map-domain-boundary-width','4.5px');
    draw();
    const domainPixelsAfterTokenChange=new Uint8Array($('map').getContext('2d')
      .getImageData(0,0,$('map').width,$('map').height).data);
    const changedDomainEntry=$('geographiclegend')
      .querySelector('[data-boundary-id="domain"]');
    const changedDomainLines=changedDomainEntry?.querySelectorAll('svg line');
    check('token-only domain style changes reach map rendering and legend swatch',
      domainPixelsBeforeTokenChange.some((value,index)=>
        value!==domainPixelsAfterTokenChange[index])&&
      changedDomainLines?.[1].getAttribute('stroke')==='#112233'&&
      changedDomainLines?.[1].getAttribute('stroke-width')==='4.5',
      JSON.stringify({color:changedDomainLines?.[1].getAttribute('stroke'),
        width:changedDomainLines?.[1].getAttribute('stroke-width')}));
    document.documentElement.style.removeProperty('--colors-map-domain-boundary');
    document.documentElement.style.removeProperty('--map-domain-boundary-width');
    draw();
    const mapPixels=Array.from($('map').getContext('2d')
      .getImageData(0,0,$('map').width,$('map').height).data);
    $('domainboundary').checked=false;
    draw();
    const withoutDomainBoundary=$('map').getContext('2d')
      .getImageData(0,0,$('map').width,$('map').height).data;
    const domainBoundaryPixelsChanged=mapPixels.some((value,index)=>
      value!==withoutDomainBoundary[index]);
    $('domainboundary').checked=true;
    draw();
    check('model-domain outline toggle redraws the overlay',
      domainBoundaryPixelsChanged,domainBoundaryPixelsChanged);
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
    dispatchPointer(map,'pointerdown',bounds.left,bounds.top,false,42);
    dispatchPointer(map,'pointermove',bounds.right,bounds.bottom,false,42);
    dispatchPointer(map,'pointerup',bounds.right,bounds.bottom,false,42);
    await waitFor(()=>selectedIds.size===2&&selectedData,'box selection');
    check('box selects both elements',
      [...selectedIds].sort((a,b)=>a-b).join(',')==='1,2'&&selectedData.count===2,
      [...selectedIds].sort((a,b)=>a-b).join(','));
    $('clearselection').click();
    await waitFor(()=>selectedData===null,'selection clear');

    const first=geometry.find(item=>item.id===1);
    const center=first.xy.reduce((sum,point)=>[sum[0]+point[0]/first.xy.length,
      sum[1]+point[1]/first.xy.length],[0,0]);
    const hoverElement=()=>dispatchPointer(map,'pointermove',...screen(center));
    const mapTooltip=$('tooltip');
    const expectedMapValue=()=>mapValues[1].toLocaleString(undefined,{maximumFractionDigits:1});
    hoverElement();
    check('map tooltip shows the literal thematic label and displayed acreage',
      mapTooltip.querySelector('strong')?.textContent==='Element 1'&&
      mapTooltip.lastElementChild?.textContent===`${groupLabel}: ${expectedMapValue()} acres`&&
      !mapTooltip.querySelector('img'),mapTooltip.textContent);
    const previousMapValues=mapValues;
    $('percent').click();
    await waitFor(()=>mapValues!==previousMapValues,'percent map values');
    hoverElement();
    check('map tooltip uses the displayed percentage instead of acres',
      mapTooltip.lastElementChild?.textContent===
        `${groupLabel}: ${expectedMapValue()} % of selected area`,mapTooltip.textContent);
    const percentageMapValues=mapValues;
    $('percent').click();
    await waitFor(()=>mapValues!==percentageMapValues,'restore acreage map values');
    map.dispatchEvent(new PointerEvent('pointerleave'));
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData,
      'single-element map selection');
    check('canvas hit-testing selects element 1',
      selectedIds.size===1&&selectedIds.has(1),[...selectedIds]);
    const firstElement=geometry.find(item=>item.id===1);
    const selectedCoordinates=firstElement.xy;
    const selectedBounds=[
      Math.min(...selectedCoordinates.map(point=>point[0])),
      Math.min(...selectedCoordinates.map(point=>point[1])),
      Math.max(...selectedCoordinates.map(point=>point[0])),
      Math.max(...selectedCoordinates.map(point=>point[1]))
    ];
    const previousScale=view.scale;
    $('zoomselection').click();
    const selectedScreen=selectedCoordinates.map(screen);
    const selectedScreenBounds={
      left:Math.min(...selectedScreen.map(point=>point[0])),
      right:Math.max(...selectedScreen.map(point=>point[0])),
      top:Math.min(...selectedScreen.map(point=>point[1])),
      bottom:Math.max(...selectedScreen.map(point=>point[1]))
    };
    const selectedMapRect=$('map').getBoundingClientRect();
    const selectedOverlays=[
      $('mapcontrols'),$('toolhint'),$('maplegendstack'),$('mapappearance'),
      $('attribution')
    ].filter(element=>element&&!element.hidden&&element.getClientRects().length);
    const selectedOverlayCollisions=selectedOverlays.filter(element=>{
      const rect=element.getBoundingClientRect();
      return selectedScreenBounds.left<rect.right-selectedMapRect.left&&
        selectedScreenBounds.right>rect.left-selectedMapRect.left&&
        selectedScreenBounds.top<rect.bottom-selectedMapRect.top&&
        selectedScreenBounds.bottom>rect.top-selectedMapRect.top;
    }).map(element=>element.id);
    check('selected-geography zoom fits the feature clear of visible map overlays',
      Math.abs(view.scale-previousScale)>1e-12&&selectedScreenBounds.left>=0&&
      selectedScreenBounds.top>=0&&
      selectedScreenBounds.right<=$('map').clientWidth&&
      selectedScreenBounds.bottom<=$('map').clientHeight&&
      selectedOverlayCollisions.length===0,
      JSON.stringify({viewScale:view.scale,previousScale,selectedScreenBounds,
        selectedOverlayCollisions}));
    $('resetzoom').click();
    $('goto').value='Element 2';
    $('go').click();
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(2)&&selectedData,
      'navigate to an element');
    check('geographic navigation selects by element identity',
      selectedIds.size===1&&selectedIds.has(2)&&
      $('selectioncontext').textContent.includes('Subregion'),
      $('selectioncontext').textContent);
    $('goto').value='Element 1';
    $('go').click();
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData,
      'return to the first element');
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
      const previousValues=mapValues;
      $('mode').value=nextMode;
      $('mode').dispatchEvent(new Event('change',{bubbles:true}));
      await waitFor(()=>mode()===nextMode&&selectedData===null&&mapValues!==previousValues,
        'mode '+nextMode);
    };
    const boundaryStates=()=>['domainboundary','boundaries','subbasinboundaries']
      .map(id=>Number($(id).checked)).join(',');
    $('domainboundary').click();
    $('boundaries').click();
    await chooseMode('region');
    check('entering subregion mode activates only its overlay',
      boundaryStates()==='0,1,0'&&$('element').textContent==='Select a subregion',
      `${boundaryStates()}/${$('element').textContent}`);
    // Temporarily give the fixture's neighboring elements distinct subregions
    // so the map has an interior subregion boundary to draw.
    const neighboringElement=geometry.find(item=>item.id===2);
    const originalRegion=neighboringElement.region;
    neighboringElement.region=2;
    initGeometry();
    const regionEntry=$('geographiclegend')
      .querySelector('[data-boundary-id="subregions"]');
    const regionLines=regionEntry?.querySelectorAll('svg line');
    check('subregion legend sample uses the rendered configured line style',
      !!regionEntry&&regionLines?.[1].getAttribute('stroke')===tokenColor('map-boundary')&&
      regionLines?.[1].getAttribute('stroke-dasharray')===
        tokenDashPattern('map-subregion-boundary-dash').join(' '),
      JSON.stringify({label:regionEntry?.textContent,
        dash:regionLines?.[1].getAttribute('stroke-dasharray')}));
    const canvasPixels=()=>canvas.getContext('2d')
      .getImageData(0,0,canvas.width,canvas.height).data;
    const regionPixels=canvasPixels();
    $('boundaries').click();
    check('the activated subregion overlay is painted and can be turned off',
      canvasPixels().some((value,index)=>value!==regionPixels[index])&&
        !$('geographiclegend').querySelector('[data-boundary-id="subregions"]'),
      boundaryStates());
    neighboringElement.region=originalRegion;
    initGeometry();
    $('goto').value='Subregion 1';
    $('go').click();
    await waitFor(()=>selectedData&&selectedData.count===2,'subregion selection');
    check('subregion selection retains both elements',
      selectedData.count===2&&$('element').textContent.includes('Subregion 1'),
      $('element').textContent);
    await chooseMode('subbasin');
    check('entering the configured zone mode activates only its overlay',
      boundaryStates()==='0,0,1'&&$('element').textContent==='Select by test zone',
      `${boundaryStates()}/${$('element').textContent}`);
    const zoneEntry=$('geographiclegend')
      .querySelector('[data-boundary-id="zones"]');
    const zoneLines=zoneEntry?.querySelectorAll('svg line');
    check('configured zone legend uses generic terminology and renderer styles',
      !!zoneEntry&&zoneEntry.textContent.includes('Test zone boundaries')&&
      zoneLines?.[1].getAttribute('stroke')===tokenColor('map-subbasin')&&
      zoneLines?.[1].getAttribute('stroke-width')===
        String(tokenNumber('map-subbasin-boundary-width')),
      JSON.stringify({label:zoneEntry?.textContent,
        style:[zoneLines?.[1].getAttribute('stroke'),
          zoneLines?.[1].getAttribute('stroke-width')]}));
    const qualification=zoneEntry.querySelector('.boundary-qualification');
    const qualificationSummary=qualification.querySelector('summary');
    qualification.open=true;
    qualificationSummary.focus();
    draw();
    const redrawnQualification=$('geographiclegend')
      .querySelector('.boundary-qualification');
    check('unchanged geographic legend preserves nodes, disclosure, and focus',
      redrawnQualification===qualification&&
      redrawnQualification.querySelector('summary')===qualificationSummary&&
      redrawnQualification.open&&document.activeElement===qualificationSummary,
      `${redrawnQualification===qualification}/${redrawnQualification?.open}/`+
        `${document.activeElement?.textContent}`);
    const zonePixels=canvasPixels();
    $('subbasinboundaries').click();
    check('the activated zone overlay is painted and can be turned off',
      canvasPixels().some((value,index)=>value!==zonePixels[index])&&
        !$('geographiclegend').querySelector('[data-boundary-id="zones"]'),
      boundaryStates());
    await chooseMode('subbasin');
    const zoneMapValues=mapValues;
    $('year').dispatchEvent(new Event('change',{bubbles:true}));
    await waitFor(()=>mapValues!==zoneMapValues,'zone map redraw after year control change');
    for(const metric of ['nonponded:OR','group:ag']){
      const previousValues=mapValues;
      $('metric').value=metric;
      $('metric').dispatchEvent(new Event('change',{bubbles:true}));
      await waitFor(()=>mapValues!==previousValues,'zone map redraw after thematic change');
    }
    $('zoomin').click();
    $('opacity').dispatchEvent(new Event('input',{bubbles:true}));
    $('goto').value='FIXTURE';
    $('goto').dispatchEvent(new Event('input',{bubbles:true}));
    check('geographic search filters names without resolving a partial match',
      $('gotooptions').children.length===1&&
      $('gotooptions').querySelector('[role="option"]')?.textContent
        .includes('Fixture zone')&&
      $('navigation-status').textContent==='',
      `${$('gotooptions').children.length}/${$('gotooptions').textContent}`);
    $('go').click();
    check('Go does not silently resolve a partial geographic name',
      !selectedData&&
      $('navigation-status').textContent.includes('Choose the listed geographic result'),
      $('navigation-status').textContent);
    $('goto').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));
    $('goto').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
    check('keyboard selection commits the displayed geographic result',
      $('goto').value.includes('Fixture zone')&&$('gotooptions').hidden,
      `${$('goto').value}/${$('gotooptions').hidden}`);
    $('go').click();
    await waitFor(()=>selectedData&&selectedData.count===2,'zone selection');
    const selectionAvoidsMapOverlays=()=>{
      const selectedElements=geometry.filter(element=>element.subbasin===1);
      const points=selectedElements.flatMap(element=>element.xy.map(screen));
      const target={
        left:Math.min(...points.map(point=>point[0])),
        right:Math.max(...points.map(point=>point[0])),
        top:Math.min(...points.map(point=>point[1])),
        bottom:Math.max(...points.map(point=>point[1]))
      };
      const mapBounds=$('map').getBoundingClientRect();
      const overlays=[
        $('mapcontrols'),$('toolhint'),$('maplegendstack'),$('mapappearance'),
        $('attribution')
      ].filter(element=>element&&!element.hidden&&element.getClientRects().length);
      const collisions=overlays.filter(element=>{
        const rect=element.getBoundingClientRect();
        return target.left<rect.right-mapBounds.left&&
          target.right>rect.left-mapBounds.left&&
          target.top<rect.bottom-mapBounds.top&&
          target.bottom>rect.top-mapBounds.top;
      }).map(element=>element.id);
      return {target,collisions};
    };
    const navigationFit=selectionAvoidsMapOverlays();
    $('zoomselection').click();
    const selectionFit=selectionAvoidsMapOverlays();
    check('geographic navigation and zoom-to-selection fit outside visible map overlays',
      navigationFit.collisions.length===0&&selectionFit.collisions.length===0,
      JSON.stringify({navigationFit,selectionFit}));
    check('configured zone assignment is selectable',
      selectedData.count===2&&$('element').textContent.includes('Fixture zone'),
      $('element').textContent);
    check('map updates do not reactivate manually hidden geographic boundaries',
      boundaryStates()==='0,0,0'&&$('geographiclegend').hidden,
      `${boundaryStates()}/${$('geographiclegend').hidden}`);
    check('manual overlay overrides survive updates and zone selection',
      boundaryStates()==='0,0,0',boundaryStates());
    check('configured geographic names and official identifiers lead the visible label',
      $('element').textContent.includes('Fixture zone (5-022.11)')&&
      !$('element').textContent.includes('ZoneBudget ID')&&
      $('gotooptions').querySelector('[role="option"]')?.textContent.includes('5-022.11')&&
      $('selectioncontext').textContent.includes('ZoneBudget ID 1'),
      `${$('element').textContent}/${$('gotooptions').querySelector('[role="option"]')?.textContent}/`+
        `${$('selectioncontext').textContent}`);
    check('generic model terminology is used in the geographic selector',
      $('mode').querySelector('[value="subbasin"]').textContent==='Test zone'&&
      !$('selectioncontext').textContent.includes('Subbasin'),
      `${$('mode').querySelector('[value="subbasin"]').textContent}/`+
        `${$('selectioncontext').textContent}`);
    await chooseMode('element');
    check('element mode preserves overlay settings and uses the element prompt',
      boundaryStates()==='0,0,0'&&$('element').textContent==='Select an element',
      `${boundaryStates()}/${$('element').textContent}`);
    $('subbasinboundaries').disabled=true;
    await chooseMode('subbasin');
    check('mode activation respects a disabled boundary control',
      boundaryStates()==='0,0,0',boundaryStates());
    await chooseMode('element');
    $('subbasinboundaries').disabled=false;
    $('domainboundary').click();
    $('boundaries').click();
    const assignedZones=manifest.subbasins;
    manifest.subbasins={};
    applyZonePresentation();
    draw();
    check('models without zone assignments omit zone legend and disable the control',
      $('subbasinboundaries').disabled&&
      !$('geographiclegend').querySelector('[data-boundary-id="zones"]')&&
      $('mode').querySelector('[value="subbasin"]').disabled,
      `${$('subbasinboundaries').disabled}/${$('geographiclegend').textContent}`);
    $('domainboundary').checked=false;
    $('boundaries').checked=false;
    draw();
    check('geographic legend hides when no applicable boundary is drawn',
      $('geographiclegend').hidden&&
      $('geographiclegend').querySelectorAll('[data-boundary-id]').length===0,
      `${$('geographiclegend').hidden}/${$('geographiclegend').childElementCount}`);
    manifest.subbasins=assignedZones;
    applyZonePresentation();
    draw();
    pointer(...screen(center));
    await waitFor(()=>selectedIds.size===1&&selectedIds.has(1)&&selectedData,
      'element selection after geographic modes');
    const firstGeometry=geometry.find(item=>item.id===1);
    const originalZoneId=firstGeometry.subbasin;
    const originalUnassignedName=manifest.subbasins['-99'];
    firstGeometry.subbasin=-99;
    manifest.subbasins['-99']='Unassigned (ZoneBudget -99)';
    refreshSelectionContext();
    const visibleSelectionText=[...$('selectioncontext').childNodes]
      .filter(node=>node.nodeType===Node.TEXT_NODE)
      .map(node=>node.textContent).join('');
    check('reserved unassigned ID stays in expandable technical geography',
      $('selectioncontext').textContent.includes('Unassigned')&&
      !visibleSelectionText.includes('ZoneBudget ID -99')&&
      $('selectioncontext').querySelector('.selection-geography')?.textContent
        .includes('ZoneBudget ID -99'),
      $('selectioncontext').textContent);
    firstGeometry.subbasin=null;
    refreshSelectionContext();
    check('missing geographic assignment remains distinct from an unassigned ID',
      !$('selectioncontext').textContent.includes('undefined')&&
      !$('selectioncontext').querySelector('.selection-geography')&&
      !$('selectioncontext').textContent.includes('Unassigned'),
      $('selectioncontext').textContent);
    firstGeometry.subbasin=originalZoneId;
    if(originalUnassignedName===undefined)delete manifest.subbasins['-99'];
    else manifest.subbasins['-99']=originalUnassignedName;
    refreshSelectionContext();

    $('syncchart').checked=true;
    $('metric').value='group:ag';
    syncChart();
    const matchedRow=chartState.rows.find(row=>row.date==='2019-01-01');
    const matchedGroup=chartState.groupsNow[0];
    check('map matching selects and combines configured nonponded members',
      document.querySelectorAll('.cat:checked').length===2&&
      matchedGroup?.id==='group:ag'&&valueFor(matchedRow,matchedGroup)===33,
      chartState.groupsNow.map(group=>[group.id,group.codes,
        matchedRow&&valueFor(matchedRow,group)]));
    $('nonpondedgroup').click();
    const separateRow=chartState.rows.find(row=>row.date==='2019-01-01');
    check('disabled combination expands an exact matched group into its constituents',
      !$('nonpondedgroup').checked&&
      document.querySelectorAll('.cat:checked').length===2&&
      chartState.groupsNow.map(group=>group.id).join('|')===
        'nonponded:OR|nonponded:GR'&&
      chartState.groupsNow.map(group=>valueFor(separateRow,group)).join(',')==='11,22',
      chartState.groupsNow.map(group=>[group.id,group.codes,
        separateRow&&valueFor(separateRow,group)]));
    $('nonpondedgroup').click();
    const recombinedRow=chartState.rows.find(row=>row.date==='2019-01-01');
    check('recombination sums each selected crop once',
      chartState.groupsNow.length===1&&
      chartState.groupsNow[0].id==='group:ag'&&
      new Set(chartState.groupsNow.flatMap(group=>group.codes)).size===2&&
      valueFor(recombinedRow,chartState.groupsNow[0])===33,
      chartState.groupsNow.map(group=>[group.id,group.codes,
        recombinedRow&&valueFor(recombinedRow,group)]));
    $('nonpondedgroup').click();
    $('syncchart').click();
    $('metric').value='nonponded:AL';
    $('metric').dispatchEvent(new Event('change',{bubbles:true}));
    await new Promise(resolve=>setTimeout(resolve,0));
    check('unmatched map-category changes do not replace manual chart selection',
      !$('syncchart').checked&&$('metric').value==='nonponded:AL'&&
      chartState.groupsNow.map(group=>group.id).join('|')===
        'nonponded:OR|nonponded:GR',
      chartState.groupsNow.map(group=>group.id));
    $('syncchart').click();
    check('enabling map matching selects the chosen individual category',
      $('syncchart').checked&&$('metric').value==='nonponded:AL'&&
      chartState.groupsNow.map(group=>group.id).join('|')==='nonponded:AL'&&
      document.querySelectorAll('.cat:checked').length===1,
      chartState.groupsNow.map(group=>group.id));
    $('metric').value='group:ag';
    $('metric').dispatchEvent(new Event('change',{bubbles:true}));
    check('map-group changes preserve a disabled combination preference',
      !$('nonpondedgroup').checked&&
      chartState.groupsNow.map(group=>group.id).join('|')===
        'nonponded:OR|nonponded:GR'&&
      document.querySelectorAll('.cat:checked').length===2,
      chartState.groupsNow.map(group=>group.id));
    $('nonpondedgroup').click();
    document.querySelector('.cat[value="nonponded:OR"]').click();
    check('manual chart-category changes retain the selected combination setting',
      $('nonpondedgroup').checked&&
      chartState.groupsNow.map(group=>group.id).join('|')==='nonponded:GR',
      chartState.groupsNow.map(group=>group.id));
    document.querySelector('.cat[value="nonponded:OR"]').click();
    $('goto').value='2';
    $('go').click();
    await waitFor(()=>selectedData?.selectionIds?.[0]===2,'second element selection');
    check('geographic changes preserve chart combination and series identity',
      $('nonpondedgroup').checked&&
      chartState.groupsNow.map(group=>group.id).join('|')==='group:ag'&&
      new Set(chartState.groupsNow.flatMap(group=>group.codes)).size===2,
      chartState.groupsNow.map(group=>[group.id,group.codes]));
    $('goto').value='1';
    $('go').click();
    await waitFor(()=>selectedData?.selectionIds?.[0]===1,'first element reselection');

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
        row.querySelectorAll('td')[1].textContent).join(',')==='33.00,22.00,11.00',
      $('values').textContent);
    chartReadout('2019-07-01','Map date');
    check('map-date readout stays in the legend until chart inspection',
      $('charttip').hidden&&$('legend').textContent.startsWith('Map date:'),
      `${$('charttip').hidden}/${$('legend').textContent.slice(0,30)}`);
    const sourceIntervalDetails=$('inputdates').querySelector('#source-intervals');
    check('source intervals are available in expandable input details',
      !!sourceIntervalDetails&&sourceIntervalDetails.querySelector('summary')&&
      /inclusive|exclusive/.test(sourceIntervalDetails.textContent)&&
      !sourceIntervalDetails.open,
      sourceIntervalDetails?.textContent);
    check('chart readouts omit detailed source intervals',
      !/inclusive|exclusive|first retained interval/.test(
        $('charttip').textContent+$('legend').textContent),
      `${$('charttip').textContent}/${$('legend').textContent}`);
    const legendRows=()=>[...$('legend').querySelectorAll('tbody tr')].map(row=>
      [...row.querySelectorAll('td')].slice(1).map(cell=>cell.textContent));
    check('dynamic legend is a compact value table with the date shown once',
      $('legend').querySelectorAll('.chart-legend-date').length===1&&
      [...$('legend').querySelectorAll('thead th')].map(cell=>cell.textContent)
        .join('|')==='|Category|Acres|% of selected area'&&
      $('legend').querySelectorAll('tbody .chart-series-sample').length===3,
      $('legend').innerHTML.slice(0,300));
    check('legend table retains duplicate series with category IDs',
      legendRows().map(row=>row[0]).join('|')===
        'date|Shared (nonponded:GR)|Shared (nonponded:OR)'&&
      legendRows().map(row=>row[1]).join(',')==='33,22,11'&&
      chartState.groupsNow.map(group=>group.id).join('|')===
        'nonponded:OR|nonponded:GR|nonponded:AL',
      legendRows());
    chartReadout('2019-07-01','Chart cursor');
    const tooltipRows=()=>[...$('charttip').querySelectorAll('.chart-tip-row')].map(row=>[
      row.querySelector('.chart-tip-name').textContent,
      row.querySelector('.chart-tip-value').textContent,
      row.querySelector('.chart-series-sample').dataset.seriesColor
    ]);
    const tableDisplayRows=()=>[...$('legend').querySelectorAll('tbody tr')].map(row=>[
      row.cells[1].textContent.replace(/ Category IDs (.+)$/,' ($1)'),
      row.cells[2].textContent,
      row.querySelector('.chart-series-sample').dataset.seriesColor
    ]);
    check('tooltip matches table order, values, colors, and duplicate category IDs',
      JSON.stringify(tooltipRows())===JSON.stringify(tableDisplayRows())&&
      tooltipRows().length===3,tooltipRows());
    const sourceGroups=chartState.groupsNow;
    const sourceRows=chartState.rows;
    const orderedGroups=[
      {id:'small',name:'Shared',codes:['nonponded:OR'],color:'#112233'},
      {id:'large',name:'Large',codes:['nonponded:GR'],color:'#223344'},
      {id:'tie-first',name:'Tie',codes:['nonponded:AL'],color:'#334455'},
      {id:'tie-second',name:'Tie',codes:['nonponded:OR'],color:'#445566'},
      {id:'zero',name:'Covered zero',codes:['nonponded:GR'],color:'#556677'},
      {id:'unavailable',name:'Unavailable',codes:['nonponded:AL'],color:'#667788'}
    ];
    chartState.groupsNow=orderedGroups;
    chartState.rows=[{date:'2019-07-01',values:new Map([
      ['small',4],['large',12],['tie-first',7],['tie-second',7],
      ['zero',0],['unavailable',null]
    ])}];
    chartReadout('2019-07-01','Chart cursor');
    const orderedRows=[...$('legend').querySelectorAll('tbody tr')];
    check('readout sorts positive acreage, stable ties, covered zero, then unavailable',
      orderedRows.map(row=>row.dataset.groupId).join('|')===
        'large|tie-first|tie-second|small|zero|unavailable'&&
      chartState.groupsNow===orderedGroups&&
      chartState.groupsNow.map(group=>group.id).join('|')===
        'small|large|tie-first|tie-second|zero|unavailable'&&
      orderedRows.every(row=>{
        const group=orderedGroups.find(item=>item.id===row.dataset.groupId);
        return row.querySelector('.chart-series-sample').dataset.seriesColor===group.color;
      }),
      orderedRows.map(row=>[row.dataset.groupId,
        row.querySelector('.chart-series-sample').dataset.seriesColor]));
    chartState.groupsNow=sourceGroups;
    chartState.rows=sourceRows;
    chartReadout('2019-07-01','Map date');
    paintChart();
    const valueNotes=$('chart-value-notes');
    check('stepped-interval explanation is in collapsed About these values',
      valueNotes?.tagName==='DETAILS'&&!valueNotes.open&&
      valueNotes.querySelector('summary').textContent==='About these values'&&
      /inclusive/.test(valueNotes.textContent)&&/No coverage/.test(valueNotes.textContent)&&
      !/inclusive|exclusive/.test($('legend').textContent),
      valueNotes?.textContent);
    const originalReadoutGroups=chartState.groupsNow;
    const originalRows=chartState.rows;
    const originalSelectedDate=chartState.selectedDate;
    const cursorX=Math.round($('chart').clientWidth/2);
    const tipFits=()=>{
      const tip=$('charttip'),chart=$('chart');
      const left=tip.offsetLeft-chart.offsetLeft-chart.clientLeft;
      const top=tip.offsetTop-chart.offsetTop-chart.clientTop;
      return getComputedStyle(tip).overflowY==='visible'&&
        tip.scrollHeight<=tip.clientHeight+1&&
        left>=0&&left+tip.offsetWidth<=chart.clientWidth&&
        top>=0&&top+tip.offsetHeight<=chart.clientHeight&&
        (left>cursorX+6||left+tip.offsetWidth<cursorX-6);
    };
    // 1-3 series always list values; 4-5 list values only when they fit
    // comfortably, so the compact test chart may fall back to the summary.
    for(const [count,modes] of [[1,['values']],[2,['values']],[5,['values','summary']],[20,['summary']]]){
      chartState.groupsNow=Array.from({length:count},(_,index)=>{
        return {
          id:`readout-${index}`,
          name:`Series ${index+1}`,
          codes:['nonponded:OR'],
          color:`hsl(${index*37%360} 65% 42%)`
        };
      });
      chartState.rows=originalRows.map((row,rowIndex)=>({
        date:row.date,
        values:new Map(chartState.groupsNow.map((group,index)=>
          [group.id,100+count-index+rowIndex]))
      }));
      const context=$('chart').getContext('2d');
      const originalArc=context.arc;
      let markerCount=0;
      context.arc=function(...arguments_){
        markerCount++;
        return originalArc.apply(this,arguments_);
      };
      hoverChart({offsetX:cursorX});
      context.arc=originalArc;
      const mode=$('charttip').dataset.mode;
      check(`floating tooltip for ${count} series is compact, unscrolled, and clear of the cursor`,
        !$('charttip').hidden&&modes.includes(mode)&&
        $('charttip').querySelectorAll('.chart-tip-row').length===(mode==='values'?count:0)&&
        (mode==='values'||$('charttip').textContent.includes(`${count} series · values below chart`))&&
        legendRows().every(row=>row[1]!=='No coverage')&&markerCount===count&&
        $('legend').querySelectorAll('tbody tr').length===count&&tipFits(),
        [mode,$('charttip').textContent,$('charttip').offsetLeft,$('charttip').offsetTop,
          $('charttip').offsetWidth,$('charttip').offsetHeight,cursorX,
          $('chart').offsetLeft,$('chart').offsetTop,$('chart').clientWidth,$('chart').clientHeight,
          getComputedStyle($('charttip')).overflowY,$('charttip').scrollHeight,
          $('charttip').clientHeight,markerCount]);
    }
    chartState.groupsNow=originalReadoutGroups;
    chartState.rows=originalRows;
    chartState.selectedDate=originalSelectedDate;
    chartState.groupsNow=[
      {id:'nonponded:OR',name:'Nonponded',codes:['nonponded:OR']},
      {id:'urban:urban',name:'Urban',codes:['urban:urban']}
    ];
    chartState.rows=chartRows({series:{
      nonponded:[
        {effective:'2019-10-01',values:[10,20,30]},
        {effective:'2020-01-01',values:[0,0,0]}
      ],
      urban:[
        {effective:'2019-04-01',values:[5]},
        {effective:'2020-04-01',values:[0]}
      ]
    }},chartState.groupsNow);
    chartReadout('2020-01-01','Chart cursor');
    check('legend keeps covered-zero and unavailable series',
      legendRows().map(row=>row.slice(0,2).join('/')).join('|')==='Urban/0|Nonponded/No coverage'&&
      legendRows()[1][2]==='—'&&
      $('legend').querySelectorAll('tbody tr.chart-value-unavailable').length===1,
      legendRows());
    check('tooltip shows covered zero before unavailable, matching the table',
      tooltipRows().length===2&&JSON.stringify(tooltipRows())===JSON.stringify(tableDisplayRows()),
      tooltipRows());
    chartState.groupsNow=originalReadoutGroups;
    chartState.rows=originalRows;
    chartState.selectedDate=originalSelectedDate;
    chartReadout('2019-07-01','Map date');
    paintChart();
    const axisGroups=chartState.groupsNow;
    const axisRows=chartState.rows;
    const axisDate=chartState.selectedDate;
    chartState.groupsNow=[
      {id:'small-acreage',name:'Small acreage',codes:['nonponded:OR'],color:'#123456'}
    ];
    chartState.rows=[
      ['2000-01-01',0.002],['2005-01-01',0.004],['2010-01-01',0.006],
      ['2015-01-01',0.008],['2020-01-01',0.006],['2024-01-01',0.002]
    ].map(([date,value])=>({date,values:new Map([['small-acreage',value]])}));
    chartState.selectedDate='2012-07-01';
    const axisCanvas=$('chart');
    const originalChartWidth=axisCanvas.style.width;
    const axisContext=axisCanvas.getContext('2d');
    const originalAxisFillText=axisContext.fillText;
    let capturedTicks=[];
    let capturedAcreageLabels=[];
    axisContext.fillText=function(text,x,y,...rest){
      if(/^\d{4}$/.test(String(text)))capturedTicks.push({text:String(text),x,
        half:this.measureText(String(text)).width/2});
      if(String(text).includes('0.00'))capturedAcreageLabels.push(String(text));
      return originalAxisFillText.call(this,text,x,y,...rest);
    };
    for(const width of [240,372]){
      axisCanvas.style.width=`${width}px`;
      capturedTicks=[];
      capturedAcreageLabels=[];
      paintChart();
      const positions=capturedTicks.map(tick=>tick.x);
      check(`year ticks remain separated at ${width}px chart width`,
        positions.length>=2&&positions.every((position,index)=>
          index===0||position-positions[index-1]>=36),
        capturedTicks);
      check(`year tick labels stay within the ${width}px canvas`,
        (width===240||capturedTicks.at(-1)?.text==='2024')&&
        capturedTicks.every(tick=>tick.x-tick.half>=0&&tick.x+tick.half<=width),
        JSON.stringify(capturedTicks));
      if(width===240)check('small positive acreage receives distinguishable tick precision',
        capturedAcreageLabels.includes('0.002')&&
        capturedAcreageLabels.includes('0.004')&&
        !capturedAcreageLabels.includes('0.0'),
        capturedAcreageLabels);
    }
    axisContext.fillText=originalAxisFillText;
    axisCanvas.style.width=originalChartWidth;
    chartState.groupsNow=axisGroups;
    chartState.rows=axisRows;
    chartState.selectedDate=axisDate;
    chartReadout('2019-07-01','Map date');
    paintChart();
    const inspectionRows=chartState.rows;
    const inspectionGroups=chartState.groupsNow;
    const inspectionMapDate=chartState.selectedDate;
    chartState.selectedDate='2019-07-01';
    chartReadout(chartState.selectedDate,'Map date');
    paintChart();
    $('chart').focus();
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
    const nextBoundary=inspectionRows.find(row=>
      row.date>'2019-07-01'&&row.date<inspectionRows.at(-1).date)?.date;
    check('ArrowRight advances to the next exact source boundary',
      $('chart').dataset.inspectionDate===nextBoundary&&
      !$('charttip').hidden&&$('legend').dataset.state==='active'&&
      $('legend').textContent.startsWith('Inspected date:'),
      `${$('chart').dataset.inspectionDate}/${$('legend').textContent.slice(0,40)}`);
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft',bubbles:true}));
    const previousBoundary=inspectionRows.filter(row=>
      row.date<nextBoundary&&row.date<inspectionRows.at(-1).date).at(-1)?.date;
    check('ArrowLeft moves to the previous exact source boundary',
      $('chart').dataset.inspectionDate===previousBoundary,
      `${$('chart').dataset.inspectionDate}/${previousBoundary}`);
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
    const finalCoveredDate=new Date(Date.parse(inspectionRows.at(-1).date)-1)
      .toISOString().slice(0,10);
    check('End stops on the final covered day before the exclusive endpoint',
      $('chart').dataset.inspectionDate===finalCoveredDate&&
      $('chart').dataset.inspectionDate<inspectionRows.at(-1).date,
      `${$('chart').dataset.inspectionDate}/${inspectionRows.at(-1).date}`);
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'Home',bubbles:true}));
    check('Home returns to the first chart boundary',
      $('chart').dataset.inspectionDate===inspectionRows[0].date,
      `${$('chart').dataset.inspectionDate}/${inspectionRows[0].date}`);
    chartReadout('2019-10-01','Chart cursor');
    paintChart('2019-10-01');
    const originalChartHeight=$('chart').style.height;
    const originalClientHeight=$('chart').clientHeight;
    const resizedClientHeight=originalClientHeight+24;
    const resizedStyleHeight=parseFloat(getComputedStyle($('chart')).height)+24;
    const resizedCanvasHeight=Math.round(
      resizedClientHeight*(window.devicePixelRatio||1));
    $('chart').style.height=`${resizedStyleHeight}px`;
    window.dispatchEvent(new Event('resize'));
    const hasTooltipReadout=()=> $('charttip').dataset.mode==='values'
      ? $('charttip').querySelectorAll('.chart-tip-row').length===chartState.groupsNow.length
      : $('charttip').dataset.mode==='summary'&&
        $('charttip').textContent.includes('values below chart');
    const expectedTooltipDate=new Date('2019-10-01T00:00:00Z').toLocaleDateString(
      'en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
    await waitFor(()=> $('chart').clientHeight===resizedClientHeight&&
      $('chart').height===resizedCanvasHeight&&
      $('chart').dataset.inspectionDate==='2019-10-01'&&
      hasTooltipReadout(),'chart resize inspection state');
    check('chart resize preserves the inspected date, tooltip, and value readout',
      $('chart').dataset.inspectionDate==='2019-10-01'&&
      $('chart').height===resizedCanvasHeight&&
      hasTooltipReadout()&&
      $('legend').textContent.startsWith('Inspected date:')&&
      $('charttip').querySelector('.chart-tip-date')?.textContent
        .startsWith(expectedTooltipDate),
      JSON.stringify({
        height:$('chart').clientHeight,
        canvasHeight:$('chart').height,
        expectedCanvasHeight:resizedCanvasHeight,
        date:$('chart').dataset.inspectionDate,
        state:$('chart').dataset.inspectionState,
        mode:$('charttip').dataset.mode,
        heading:$('charttip').querySelector('.chart-tip-date')?.textContent,
        expectedTooltipDate
      }));
    $('chart').style.height=originalChartHeight;
    window.dispatchEvent(new Event('resize'));
    await waitFor(()=> $('chart').clientHeight===originalClientHeight&&
      $('chart').height===Math.round(
        originalClientHeight*(window.devicePixelRatio||1))&&
      $('chart').dataset.inspectionDate==='2019-10-01',
      'chart resize restoration');
    check('chart resize restoration repaints at the original height',
      $('chart').height===Math.round(originalClientHeight*(window.devicePixelRatio||1)),
      `${$('chart').height}/${originalClientHeight}`);
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('chart keyboard inspection restores the map date',
      $('chart').dataset.inspectionDate===''&&$('charttip').hidden&&
      $('legend').dataset.state==='map'&&
      $('legend').textContent.startsWith('Map date:')&&
      chartState.selectedDate===inspectionMapDate,
      `${$('chart').dataset.inspectionDate}/${$('charttip').hidden}`);
    chartState.rows=inspectionRows;
    chartState.groupsNow=inspectionGroups;
    chartState.selectedDate=inspectionMapDate;
    hoverChart({offsetX:100});
    check('chart hover shows the inspected date in tooltip and legend',
      !$('charttip').hidden&&$('legend').dataset.state==='active'&&
      $('charttip').querySelector('.chart-tip-date')!==null&&
      $('legend').textContent.includes(displayDate($('chart').dataset.inspectionDate)),
      $('charttip').textContent);
    check('source interval details follow the inspected date',
      sourceIntervalDetails.querySelector('summary').textContent.includes(
        displayDate($('chart').dataset.inspectionDate)),
      sourceIntervalDetails.querySelector('summary').textContent);
    const inspectedDate=$('chart').dataset.inspectionDate;
    const inspectedRows=JSON.stringify(legendRows());
    $('chart').dispatchEvent(new PointerEvent('pointerleave'));
    check('pointer exit hides the tooltip and retains labelled inspected values',
      $('charttip').hidden&&$('legend').dataset.state==='retained'&&
      $('legend').textContent.startsWith(`Last inspected: ${displayDate(inspectedDate)}`)&&
      JSON.stringify(legendRows())===inspectedRows&&
      $('chart').dataset.inspectionDate===inspectedDate,
      `${$('charttip').hidden}/${$('chart').dataset.inspectionDate}/${$('legend').textContent.slice(0,40)}`);
    $('legend').querySelector('.chart-legend-reset').click();
    check('Show map date button restores map-date values',
      $('chart').dataset.inspectionDate===''&&$('legend').dataset.state==='map'&&
      $('legend').querySelector('.chart-legend-reset')===null,
      `${$('chart').dataset.inspectionDate}/${$('legend').textContent.slice(0,30)}`);
    hoverChart({offsetX:100});
    $('chart').dispatchEvent(new PointerEvent('pointerleave'));
    $('chart').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('Escape restores map-date values after pointer inspection',
      $('chart').dataset.inspectionDate===''&&$('legend').textContent.startsWith('Map date:'),
      `${$('chart').dataset.inspectionDate}/${$('legend').textContent.slice(0,30)}`);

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
    const originalModelGroups=manifest.model_configuration.groups;
    for(const toggleGroup of [
      {id:'group:rice-fixture',label:'Rice fixture group',chart_toggle:'rice'},
      {id:'group:refuge-fixture',label:'Refuge fixture group',chart_toggle:'refuge'},
      {id:'group:native-fixture',label:'Native fixture group',chart_toggle:'native'}
    ]){
      toggleGroup.members=['nonponded:OR','nonponded:GR'];
      toggleGroup.minimum_members=2;
      toggleGroup.color='#654321';
      const control=$(toggleGroup.chart_toggle);
      const priorChecked=control.checked;
      const priorDisabled=control.disabled;
      control.disabled=false;
      manifest.model_configuration.groups=[toggleGroup];
      $('metric').add(new Option(toggleGroup.label,toggleGroup.id));
      $('metric').value=toggleGroup.id;
      control.checked=false;
      const separateGroups=grouped(toggleGroup.members);
      check(`${toggleGroup.chart_toggle} off expands the exact map group`,
        separateGroups.length===2&&
        separateGroups.map(group=>group.id).join('|')==='nonponded:OR|nonponded:GR',
        separateGroups.map(group=>group.id));
      control.checked=true;
      const enabledGroups=grouped(toggleGroup.members);
      const enabledRow=chartRows(selectedData,enabledGroups)
        .find(row=>row.date==='2019-01-01');
      check(`${toggleGroup.chart_toggle} on combines each member once`,
        enabledGroups.length===1&&enabledGroups[0].id===toggleGroup.id&&
        new Set(enabledGroups.flatMap(group=>group.codes)).size===2&&
        valueFor(enabledRow,enabledGroups[0])===33,
        enabledGroups.map(group=>[group.id,group.codes,
          enabledRow&&valueFor(enabledRow,group)]));
      control.checked=priorChecked;
      control.disabled=priorDisabled;
      [...$('metric').options].find(option=>option.value===toggleGroup.id)?.remove();
    }
    manifest.model_configuration.groups=originalModelGroups;
    $('metric').value='group:ag';
    chartReadout('2019-07-01','Map date');
    check('group label remains literal in chart legend',
      $('legend').querySelector('img')===null&&
      $('legend').textContent.includes(groupLabel)&&window.__xss!==true,
      $('legend').textContent);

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
    hoverChart({offsetX:100});
    check('Unicode, quoted, ampersand, and markup-like labels remain literal',
      $('values').querySelector('img')===null&&
      $('charttip').querySelector('img')===null&&
      $('legend').querySelector('img')===null&&
      ($('charttip').textContent.includes(literalCategoryLabel)||
        $('charttip').dataset.mode==='summary')&&
      $('legend').textContent.includes(literalCategoryLabel)&&
      $('values').textContent.includes(literalCategoryLabel)&&
      window.__xss!==true,$('charttip').textContent);
    chartReadout(chartState.selectedDate,'Map date');

    $('nonpondedgroup').checked=false;
    renderDetail();
    const originalCreate=URL.createObjectURL;
    const originalRevoke=URL.revokeObjectURL;
    const originalClick=HTMLAnchorElement.prototype.click;
    URL.createObjectURL=blob=>{window.__downloadBlob=blob;return 'blob:l41-test'};
    URL.revokeObjectURL=()=>{};
    HTMLAnchorElement.prototype.click=function(){window.__downloadName=this.download};
    $('exportcsv').click();
    check('CSV scope control exposes accessible keyboard-operable choices',
      $('exportcsv').getAttribute('aria-expanded')==='true'&&
      !$('csv-scope-options').hidden&&
      document.activeElement===$('export-chart-csv')&&
      $('csv-scope-options').getAttribute('role')==='group',
      `${$('exportcsv').getAttribute('aria-expanded')}/${document.activeElement?.id}`);
    const menuTargets=['export-chart-csv','export-all-csv'].map(id=>{
      const option=$(id),rect=option.getBoundingClientRect();
      const hit=document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
      const panel=$('detail').getBoundingClientRect();
      return {
        id,
        hit:hit?.id,
        withinPanel:rect.left>=panel.left&&rect.right<=panel.right&&
          rect.top>=panel.top&&rect.bottom<=panel.bottom,
        withinViewport:rect.left>=0&&rect.right<=innerWidth&&
          rect.top>=0&&rect.bottom<=innerHeight
      };
    });
    check('rendered CSV options are fully visible and receive pointer hit tests',
      menuTargets.every(target=>target.hit===target.id&&target.withinPanel&&
        target.withinViewport),
      JSON.stringify(menuTargets));
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('Escape closes the CSV menu and restores focus',
      $('csv-scope-options').hidden&&$('exportcsv').getAttribute('aria-expanded')==='false'&&
        document.activeElement===$('exportcsv'),
      document.activeElement?.id);
    $('exportcsv').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
    check('keyboard activation opens the menu and focuses its first option',
      !$('csv-scope-options').hidden&&document.activeElement===$('export-chart-csv'),
      document.activeElement?.id);
    document.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));
    check('outside pointer closes the menu without leaving it expanded',
      $('csv-scope-options').hidden&&$('exportcsv').getAttribute('aria-expanded')==='false',
      $('exportcsv').getAttribute('aria-expanded'));
    $('exportcsv').click();
    $('export-chart-csv').click();
    const csv=await window.__downloadBlob.text();
    const csvRows=parseCsv(csv),csvHeader=csvRows[0];
    const codeColumn=csvHeader.indexOf('category_codes');
    const acreageColumn=csvHeader.indexOf('acres');
    const intervalColumn=csvHeader.indexOf('interval_start_inclusive');
    const firstCsvRow=csvRows[1];
    const analyticalColumns=csvHeader.slice(0,8).join('|');
    const expectedAnalyticalColumns=[
      'interval_start_inclusive','interval_end_exclusive','category_name',
      'series_identity','category_codes','acres',
      'percent_of_selected_area_percent','coverage_status'
    ].join('|');
    const hasDeclaredMetadata=
      firstCsvRow[csvHeader.indexOf('model_name')]==='Fixture <img src=x onerror=window.__xss=true> & "declared"' &&
      firstCsvRow[csvHeader.indexOf('dataset_id')]==='browser-fixture' &&
      firstCsvRow[csvHeader.indexOf('dataset_declaration_schema_version')]==='1' &&
      firstCsvRow[csvHeader.indexOf('geographic_qualification_about')]==
        manifest.dataset.geographic_qualification.about &&
      firstCsvRow[csvHeader.indexOf('geographic_qualification_legend')]==
        manifest.dataset.geographic_qualification.legend &&
      firstCsvRow[csvHeader.indexOf('geographic_qualification_figure')]==
        manifest.dataset.geographic_qualification.figure;
    const revisionValuePattern=/^Not recorded$|^[0-9a-f]{12} \((clean|modified) working tree\)$/;
    const hasRevisionMetadata=
      /^[0-9a-f]{12} \((clean|modified) working tree\)$/.test(
        firstCsvRow[csvHeader.indexOf('viewer_build_revision')])&&
      revisionValuePattern.test(firstCsvRow[csvHeader.indexOf('viewer_export_revision')])&&
      revisionValuePattern.test(firstCsvRow[csvHeader.indexOf('viewer_serving_revision')]);
    check('CSV is analytical-first and carries declared, revision and selection metadata',
      analyticalColumns===expectedAnalyticalColumns&&hasDeclaredMetadata&&hasRevisionMetadata&&
      firstCsvRow[csvHeader.indexOf('selection_type')]==='element'&&
      firstCsvRow[csvHeader.indexOf('export_scope')]==='charted_categories',
      JSON.stringify({columns:csvHeader.slice(0,8),firstCsvRow}));
    const firstInterval=new Map(csvRows.slice(1)
      .filter(row=>row[intervalColumn]==='2019-01-01')
      .map(row=>[row[codeColumn],Number(row[acreageColumn])]));
    check('charted CSV retains duplicate-label categories and values',
      window.__downloadName.includes('_charted-categories_')&&
      window.__downloadName.startsWith('l41-test_')&&
      window.__downloadName.includes('_landuse_')&&
      firstInterval.get('nonponded:OR')===11&&
      firstInterval.get('nonponded:GR')===22&&
      firstInterval.get('nonponded:AL')===33&&
      $('csv-scope-options').hidden&&
      document.activeElement===$('exportcsv'),
      JSON.stringify([...firstInterval]));
    const exportedInfo=selectedGeography();
    const identityColumn=csvHeader.indexOf('selection_identity');
    const countColumn=csvHeader.indexOf('selected_element_count');
    check('analytical CSV states a compact selection identity instead of repeated element IDs',
      !csvHeader.includes('element_ids')&&identityColumn>=0&&countColumn>=0&&
      csvRows.slice(1).every(row=>row[identityColumn]===exportedInfo.identity.text&&
        row[countColumn]===String(exportedInfo.members.length))&&
      /^element:\d+\|elements:1\|fnv1a64:[0-9a-f]{16}$/.test(exportedInfo.identity.text),
      JSON.stringify({header:csvHeader,identity:exportedInfo.identity}));
    const orderedIdentity=selectionIdentity('elements',null,[2,1,2]);
    check('selection identity ignores member order and duplicates but distinguishes scope',
      orderedIdentity.text===selectionIdentity('elements',null,[1,2]).text&&
      orderedIdentity.text.startsWith('elements|elements:2|fnv1a64:')&&
      selectionIdentity('subbasin',1,[1,2]).text.startsWith('subbasin:1|elements:2|')&&
      selectionIdentity('subbasin',1,[1,2]).hash!==orderedIdentity.hash&&
      selectionIdentity('region',1,[1,2]).hash!==orderedIdentity.hash&&
      fnv1a64('')==='cbf29ce484222325'&&fnv1a64('a')==='af63dc4c8601ec8c',
      JSON.stringify({orderedIdentity,zone:selectionIdentity('subbasin',1,[1,2])}));
    window.__downloadBlob=null;
    $('exportelements').click();
    const elementRows=parseCsv(await window.__downloadBlob.text());
    const elementHeader=elementRows[0];
    const elementCell=(row,name)=>row[elementHeader.indexOf(name)];
    check('Element IDs CSV lists each selected element once with the analytical identity',
      elementHeader.slice(0,4).join('|')==='selection_identity|element_id|subregion_id|zone_type'&&
      elementRows.length-1===exportedInfo.members.length&&
      elementRows.slice(1).every(row=>elementCell(row,'selection_identity')===exportedInfo.identity.text&&
        elementCell(row,'selected_element_count')===String(exportedInfo.members.length)&&
        elementCell(row,'export_content')==='element_membership'&&
        elementCell(row,'zone_assignment_status')==='assigned'&&
        elementCell(row,'zone_name')==='Fixture zone (5-022.11)'&&
        elementCell(row,'geographic_qualification_about')===
          manifest.dataset.geographic_qualification.about&&
        elementCell(row,'geographic_qualification_legend')===
          manifest.dataset.geographic_qualification.legend&&
        elementCell(row,'geographic_qualification_figure')===
          manifest.dataset.geographic_qualification.figure&&
        elementCell(row,'viewer_build_revision')===firstCsvRow[
          csvHeader.indexOf('viewer_build_revision')])&&
      elementRows.slice(1).map(row=>elementCell(row,'element_id')).join(',')===
        exportedInfo.members.map(element=>element.id).join(',')&&
      window.__downloadName.includes('_element-ids')&&
      !/_\d{4}-\d{2}-\d{2}-to-/.test(window.__downloadName)&&
      $('exportstatus').textContent.includes('element IDs'),
      JSON.stringify({name:window.__downloadName,rows:elementRows}));
    const originalSubbasins=manifest.subbasins;
    const assignmentElement={...geometry[0]};
    const assigned=zoneAssignment(assignmentElement).zone_assignment_status;
    assignmentElement.subbasin=-99;
    const unassigned=zoneAssignment(assignmentElement).zone_assignment_status;
    assignmentElement.subbasin=null;
    const missing=zoneAssignment(assignmentElement);
    manifest.subbasins={};
    const unconfigured=zoneAssignment(geometry[0]);
    manifest.subbasins=originalSubbasins;
    check('element membership distinguishes assigned, unassigned and unconfigured zones',
      assigned==='assigned'&&unassigned==='unassigned'&&
      missing.zone_assignment_status==='unassigned'&&missing.zone_id===''&&
      unconfigured.zone_assignment_status==='zones_not_configured'&&
      unconfigured.zone_type===''&&unconfigured.zone_id==='',
      JSON.stringify({assigned,unassigned,missing,unconfigured}));
    const membershipData={...selectedData,
      ids:[...exportedInfo.members.map(element=>element.id),999]};
    check('membership count disagreement blocks exports instead of writing partial membership',
      selectedMembers(membershipData).error?.includes('membership mismatch')===true,
      selectedMembers(membershipData).error);
    const originalPrefix=manifest.model_configuration.export_filename_prefix;
    const originalDataset=manifest.dataset;
    manifest.model_configuration.export_filename_prefix='C2VSimFG_v1_5_landuse';
    manifest.dataset={...originalDataset,model:'C2VSimFG',
      dataset_id:'c2vsimfg-v1.5-regression-reference'};
    const legacyName=exportFilename(exportedInfo,'element_ids','csv');
    manifest.model_configuration.export_filename_prefix='c2vsimfg_V1_5_LANDUSE';
    const mixedCaseLegacyName=exportFilename(exportedInfo,'element_ids','csv');
    manifest.model_configuration.export_filename_prefix='Basin_Study_2026';
    const customName=exportFilename(exportedInfo,'element_ids','csv');
    manifest.dataset={...originalDataset,model:'IWFM-Study',
      dataset_id:'generic-model-reference'};
    manifest.model_configuration.export_filename_prefix=originalPrefix;
    const genericModelName=exportFilename(exportedInfo,'element_ids','csv');
    manifest.model_configuration.export_filename_prefix=originalPrefix;
    manifest.dataset=originalDataset;
    check('filenames canonicalize model names and suppress redundant legacy prefixes',
      legacyName.startsWith(
        'C2VSimFG_c2vsimfg-v1-5-regression-reference_landuse_'
      )&&mixedCaseLegacyName.startsWith(
        'C2VSimFG_c2vsimfg-v1-5-regression-reference_landuse_'
      )&&customName.startsWith(
        'basin-study-2026_C2VSimFG_c2vsimfg-v1-5-regression-reference_landuse_'
      )&&genericModelName.startsWith(
        'l41-test_IWFM-Study_generic-model-reference_landuse_'
      ),
      JSON.stringify({legacyName,mixedCaseLegacyName,customName,genericModelName}));
    const filenameRows=[{date:'2019-01-01'},{date:'2020-01-01'}];
    const sharedSubbasin={
      type:'subbasin',selectionId:42,title:'Shared',elementIds:[1],regions:[5]
    };
    const firstSubbasin=exportFilename(
      sharedSubbasin,'charted_categories','csv',filenameRows
    );
    const secondSubbasin=exportFilename(
      {...sharedSubbasin,selectionId:43},'charted_categories','csv',filenameRows
    );
    const longElementIds=Array.from({length:500},(_,index)=>index+1);
    const longSelection=exportFilename(
      {type:'elements',elementIds:longElementIds},
      'charted_categories','csv',filenameRows
    );
    const reorderedLongSelection=exportFilename(
      {type:'elements',elementIds:[...longElementIds].reverse()},
      'charted_categories','csv',filenameRows
    );
    check('filenames preserve duplicate-name geography IDs and stable long selections',
      firstSubbasin!==secondSubbasin&&longSelection===reorderedLongSelection&&
        /_elements-500-[0-9a-f]{12}_/.test(longSelection)&&longSelection.length<220&&
        firstSubbasin.includes('_test-zone-42_'),
      JSON.stringify({firstSubbasin,secondSubbasin,longSelection}));
    const periodFilename=(start,endExclusive)=>exportFilename(
      sharedSubbasin,'chart','csv',[{date:start},{date:endExclusive}]
    );
    const filenamePeriods={
      unrestricted:periodFilename('2015-01-01','2025-04-01'),
      startOnly:periodFilename('2015-01-01','2025-04-01'),
      bounded:periodFilename('2015-01-01','2024-10-01'),
      singleMonth:periodFilename('2020-05-01','2020-06-01'),
      partialMonth:periodFilename('2020-05-15','2020-06-01'),
      membership:exportFilename(sharedSubbasin,'element_ids','csv')
    };
    check('filenames use inclusive natural periods and omit periods for membership',
      filenamePeriods.unrestricted.endsWith('_2015-01-to-2025-03.csv')&&
      filenamePeriods.startOnly.endsWith('_2015-01-to-2025-03.csv')&&
      filenamePeriods.bounded.endsWith('_2015-01-to-2024-09.csv')&&
      filenamePeriods.singleMonth.endsWith('_2020-05-to-2020-05.csv')&&
      filenamePeriods.partialMonth.endsWith('_2020-05-15-to-2020-05-31.csv')&&
      !/_\d{4}-\d{2}/.test(filenamePeriods.membership),
      JSON.stringify(filenamePeriods));
    const geographyFooter=chartFigureMetadata(
      {...exportedInfo,type:'subbasin'},chartState
    ).footer;
    check('geographic technical figures retain the configured qualification',
      geographyFooter.includes(manifest.dataset.geographic_qualification.figure),
      geographyFooter);
    const originalFigureNote=manifest.dataset.figure_note;
    const originalStatusNote=manifest.dataset.status_note;
    const originalGeographicFigure=manifest.dataset.geographic_qualification.figure;
    const originalGeographicLegend=manifest.dataset.geographic_qualification.legend;
    const requiredGeographicFigure=
      'Subbasin boundaries are approximated using model elements. '
        +'Acreages may differ from those published in Bulletin 118.';
    manifest.dataset.geographic_qualification.figure=requiredGeographicFigure;
    const exactGeographyFooter=chartFigureMetadata(
      {...exportedInfo,type:'subbasin'},chartState
    ).footer;
    check('technical figure supports the required concise geographic disclosure',
      exactGeographyFooter.includes(requiredGeographicFigure),exactGeographyFooter);
    manifest.dataset.geographic_qualification.figure=originalGeographicFigure;
    delete manifest.dataset.figure_note;
    const noFigureNoteFooter=chartFigureMetadata(
      {...exportedInfo,type:'subbasin'},chartState
    ).footer;
    check('technical figures do not substitute the dataset status note for a figure note',
      !noFigureNoteFooter.includes(originalStatusNote)&&
      !noFigureNoteFooter.some(note=>note.includes('Dataset limitations are not recorded.')),
      noFigureNoteFooter);
    delete manifest.dataset.geographic_qualification.figure;
    const longGeographicFallback=
      'Synthetic boundary qualification remains limited to this model-element representation. '
        .repeat(12).trim();
    manifest.dataset.geographic_qualification.legend=longGeographicFallback;
    const genericQualificationFooter=chartFigureMetadata(
      {...exportedInfo,type:'subbasin'},chartState
    ).footer;
    const fallbackFigure=planTechnicalFigure(
      document.createElement('canvas').getContext('2d'),
      chartFigureMetadata({...exportedInfo,type:'subbasin'},chartState),
      chartState.groupsNow
    );
    check('geographic figure qualifications fall back and wrap when no figure note is declared',
      !genericQualificationFooter.includes(originalStatusNote)&&
      genericQualificationFooter.includes(longGeographicFallback)&&
      fallbackFigure.footer.height>PNG_FIGURE.footerLineHeight&&
      fallbackFigure.footer.lines.join(' ').includes(longGeographicFallback),
      JSON.stringify({footer:genericQualificationFooter,lines:fallbackFigure.footer.lines}));
    const gapGroup={id:'synthetic-gap',codes:['synthetic-gap']};
    const gapKey=chartSeriesKey(gapGroup);
    const completeFigureState={
      groupsNow:[gapGroup],
      rows:[
        {date:'2019-01-01',values:new Map([[gapKey,0]])},
        {date:'2019-02-01',values:new Map([[gapKey,0]])}
      ]
    };
    const unavailableFigureState={
      ...completeFigureState,
      rows:[
        {date:'2019-01-01',values:new Map([[gapKey,null]])},
        {date:'2019-02-01',values:new Map([[gapKey,0]])}
      ]
    };
    const figureInfo={type:'element',title:'Synthetic element',acres:1,regions:[]};
    const gapText=
      'Gaps in the plotted series indicate unavailable input coverage; a covered zero is distinct.';
    const completeFooter=chartFigureMetadata(figureInfo,completeFigureState).footer;
    const unavailableFooter=chartFigureMetadata(figureInfo,unavailableFigureState).footer;
    check('technical figures disclose gaps only when plotted intervals lack coverage',
      !completeFooter.includes(gapText)&&unavailableFooter.includes(gapText),
      JSON.stringify({completeFooter,unavailableFooter}));
    const earlierCoverageGroup={id:'earlier-coverage',codes:['earlier-coverage']};
    const laterCoverageGroup={id:'later-coverage',codes:['later-coverage']};
    const unequalCoverageState={
      groupsNow:[earlierCoverageGroup,laterCoverageGroup],
      rows:[
        {date:'2019-01-01',values:new Map([
          [chartSeriesKey(earlierCoverageGroup),0],
          [chartSeriesKey(laterCoverageGroup),null]
        ])},
        {date:'2019-02-01',values:new Map([
          [chartSeriesKey(earlierCoverageGroup),0],
          [chartSeriesKey(laterCoverageGroup),0]
        ])},
        {date:'2019-03-01',values:new Map([
          [chartSeriesKey(earlierCoverageGroup),0],
          [chartSeriesKey(laterCoverageGroup),0]
        ])}
      ]
    };
    const unequalCoverageNote=
      'Plotted source coverage differs: begins January 1, 2019 to February 1, 2019. '
        +'Intervals are not extrapolated.';
    const unequalCoverageMetadata=chartFigureMetadata(figureInfo,unequalCoverageState);
    check('technical figure footer identifies unequal source coverage and non-extrapolation',
      unequalCoverageMetadata.footer.includes(unequalCoverageNote)&&
      !unequalCoverageMetadata.context.includes(unequalCoverageNote),
      JSON.stringify(unequalCoverageMetadata));
    manifest.dataset.figure_note=originalFigureNote;
    manifest.dataset.status_note=originalStatusNote;
    manifest.dataset.geographic_qualification.figure=originalGeographicFigure;
    manifest.dataset.geographic_qualification.legend=originalGeographicLegend;
    const preciseRecord={...selectedData.series.nonponded[0],
      values:[...selectedData.series.nonponded[0].values]};
    preciseRecord.values[manifest.codes.nonponded.indexOf('nonponded:OR')]=Math.fround(0.1);
    const preciseData={...selectedData,series:{...selectedData.series,
      nonponded:[preciseRecord,...selectedData.series.nonponded.slice(1)]}};
    const preciseResult=makeSeriesCsv(preciseData,[{
      id:'nonponded:OR',name:'Shared',codes:['nonponded:OR']
    }],selectedGeography(),'charted_categories');
    const preciseRows=parseCsv(preciseResult.text);
    const preciseRow=preciseRows.find(row=>
      row[preciseRows[0].indexOf('interval_start_inclusive')]==='2019-01-01');
    const preciseValue=preciseRow?.[preciseRows[0].indexOf('acres')];
    check('CSV serializes available float32 acreage precision without decimal rounding',
      preciseValue===String(Math.fround(0.1)),preciseValue);
    const combinedRows=parseCsv(makeSeriesCsv(selectedData,[{
      id:'group:ag',name:'Combined',codes:['nonponded:OR','nonponded:GR']
    }],selectedGeography(),'charted_categories').text);
    const combinedIdentityColumn=combinedRows[0].indexOf('series_identity');
    check('combined CSV series identity preserves its configured namespace',
      combinedRows.length>1&&combinedRows.slice(1).every(row=>
        row[combinedIdentityColumn]==='group:ag'&&
        !row[combinedIdentityColumn].startsWith('group:group:')),
      combinedRows.slice(1).map(row=>row[combinedIdentityColumn]));
    const originalConfirm=window.confirm;
    const originalSelectedGeography=selectedGeography;
    const formulaRiskValues=[
      '=1','+1','-1','@SUM','＝1','＋1','－1','＠SUM',
      '\t','\r','\n','\t=1','\r=1','\n=1',' \t=1','\uFEFF@SUM','\u200B=1',
      ' \t',' \n',' \r','\u200B\t'
    ];
    const formulaRiskResults=formulaRiskValues.map(value=>
      csvFormulaRisks([{category_name:value}]).columns.includes('category_name')
    );
    const geographicFormulaRisk=csvFormulaRisks([{
      geographic_qualification_about:'\u200B=1+1',
      geographic_qualification_legend:'\t@SUM',
      geographic_qualification_figure:'\n+2'
    }]);
    const harmlessRisk=csvFormulaRisks([{
      category_name:'North, "Canal"\nDistrict',
      selection_name:'Canal district',
      acres:-4
    }]);
    check('formula-risk detection covers ASCII, full-width, tabs, line breaks and invisible prefixes',
      formulaRiskResults.every(Boolean)&&harmlessRisk.count===0&&
      [
        'geographic_qualification_about',
        'geographic_qualification_legend',
        'geographic_qualification_figure'
      ].every(column=>geographicFormulaRisk.columns.includes(column)),
      JSON.stringify({
        formulaRiskValues,formulaRiskResults,harmlessRisk,geographicFormulaRisk
      }));
    selectedGeography=()=>({...originalSelectedGeography(),title:'=Selection label'});
    let formulaWarning='';
    manifest.labels['nonponded:OR']='=1+1';
    renderDetail();
    window.__downloadBlob=null;
    window.confirm=message=>{formulaWarning=message;return false};
    $('exportcsv').click();
    $('export-all-csv').click();
    check('formula-risk CSV is canceled without modifying or downloading values',
      formulaWarning.includes('spreadsheet software')&&
      formulaWarning.includes('category_name')&&
      formulaWarning.includes('selection_name')&&
      window.__downloadBlob===null&&
      $('exportstatus').textContent.includes('canceled'),
      formulaWarning);
    window.confirm=()=>true;
    $('exportcsv').click();
    $('export-all-csv').click();
    const formulaRows=parseCsv(await window.__downloadBlob.text());
    const formulaHeader=formulaRows[0];
    check('all-category CSV carries complete geographic interpretation metadata',
      formulaRows.slice(1).length>0&&
      formulaRows.slice(1).every(row=>
        row[formulaHeader.indexOf('geographic_qualification_about')]===
          manifest.dataset.geographic_qualification.about&&
        row[formulaHeader.indexOf('geographic_qualification_legend')]===
          manifest.dataset.geographic_qualification.legend&&
        row[formulaHeader.indexOf('geographic_qualification_figure')]===
          manifest.dataset.geographic_qualification.figure),
      formulaRows[1]?.slice(-8));
    check('confirmed formula-risk CSV preserves source text and uses a portable name',
      formulaRows.some(row=>
        row[formulaHeader.indexOf('category_name')]==='=1+1'&&
        row[formulaHeader.indexOf('selection_name')]==='=Selection label')&&
      /^[A-Za-z0-9-]+(?:_[A-Za-z0-9-]+)*\.csv$/.test(window.__downloadName)&&
      window.__downloadName.includes('_landuse_')&&
      window.__downloadName.includes('_all-categories_'),
      `${window.__downloadName}/${formulaRows.find(row=>
        row[formulaHeader.indexOf('category_name')]==='=1+1')?.[formulaHeader.indexOf('category_name')]}`);
    window.confirm=originalConfirm;
    selectedGeography=originalSelectedGeography;
    manifest.labels['nonponded:OR']='constructor';
    renderDetail();
    manifest.labels['nonponded:OR']='Shared';
    manifest.labels['nonponded:GR']='Shared';
    renderDetail();
    const originalFillRect=CanvasRenderingContext2D.prototype.fillRect;
    const originalFillText=CanvasRenderingContext2D.prototype.fillText;
    const originalPaint=paintChart;
    let sharedExportBackground=false;
    let paintedPlot;
    const figureText=[];
    const figureFonts=new Set();
    CanvasRenderingContext2D.prototype.fillRect=function(...args){
      originalFillRect.apply(this,args);
      if(this.canvas!==$('chart')&&this.canvas!==$('map')&&
        this.canvas.width>1&&this.canvas.height>1){
        const background=[...this.getImageData(1,1,1,1).data].slice(0,3).join(',');
        if(background==='245,230,215')sharedExportBackground=true;
      }
    };
    CanvasRenderingContext2D.prototype.fillText=function(text,...args){
      if(this.canvas.width>=1200){
        figureText.push(String(text));
        figureFonts.add(this.font);
      }
      return originalFillText.call(this,text,...args);
    };
    paintChart=(hover,output)=>{
      if(output)paintedPlot={hover,state:output.state,style:output.style};
      return originalPaint(hover,output);
    };
    try{
      await exportChart();
    }finally{
      CanvasRenderingContext2D.prototype.fillRect=originalFillRect;
      CanvasRenderingContext2D.prototype.fillText=originalFillText;
      paintChart=originalPaint;
    }
    const png=window.__downloadBlob;
    const pngBytes=new Uint8Array(await png.arrayBuffer());
    const pngHeader=new DataView(
      pngBytes.buffer,pngBytes.byteOffset,pngBytes.byteLength
    );
    const figureStyles=[...figureFonts];
    check('PNG chart export produces image bytes',
      png.type==='image/png'&&pngBytes.length>100&&
      [137,80,78,71].every((byte,index)=>pngBytes[index]===byte),
      `${png.type}, ${pngBytes.length} bytes`);
    check('PNG chart export uses the shared tokenized plot painter',
      sharedExportBackground&&paintedPlot?.hover===null&&
        paintedPlot.state===chartState&&
        paintedPlot.style.tickFont.startsWith('17px')&&
        paintedPlot.style.axisTitleFont.startsWith('19px')&&
        paintedPlot.style.seriesLineWidth===tokenNumber('chart-series-width')*1.5,
      JSON.stringify({sharedExportBackground,paintedPlot,figureStyles}));
    check('PNG figure uses export typography, a complete legend, and inclusive/exclusive dates',
      pngHeader.getUint32(16)===1440&&pngHeader.getUint32(20)>=1000&&
        figureStyles.some(font=>font.includes('30px'))&&
        figureStyles.some(font=>font.startsWith('20px'))&&
        figureStyles.some(font=>font.startsWith('19px'))&&
        figureStyles.some(font=>font.startsWith('17px'))&&
        figureStyles.some(font=>font.startsWith('15px'))&&
        figureText.some(text=>text.startsWith('Land use history — '))&&
        figureText.some(text=>text.includes('January 2019–September 2020'))&&
        figureText.join(' ').includes('Synthetic fixture; no operational inputs.')&&
        figureText.join(' ').includes('Dataset status: development.')&&
        (figureText.join(' ').includes(
          'Gaps in the plotted series indicate unavailable input coverage; a covered zero is distinct.'
        )===chartState.rows.slice(0,-1).some(row=>
          chartState.groupsNow.some(group=>{
            const value=chartValue(row,group);
            return value===null||value===undefined;
          })
        ))&&
        figureText.join(' ').includes('UTC. See CSV for detailed provenance.')&&
        !figureText.some(text=>text.includes('Map date')||text==='Chart series')&&
        figureText.includes('Shared (nonponded:OR)')&&
        figureText.includes('Shared (nonponded:GR)'),
      JSON.stringify({dimensions:[pngHeader.getUint32(16),pngHeader.getUint32(20)],
        figureText,figureStyles}));
    const scales=[0,0.004,137,222214,1000000].map(value=>window.niceAcreageScale([value]));
    check('acreage axis uses readable rounded maxima with four to six intervals',
      JSON.stringify(scales[0])===JSON.stringify({maximum:1,step:0.25,intervals:4})&&
      scales[3].maximum===250000&&scales[3].step===50000&&
      scales.slice(1).every(scale=>scale.intervals>=4&&scale.intervals<=6)&&
      scales.slice(1).every((scale,index)=>scale.maximum>=[0.004,137,222214,1000000][index]),
      JSON.stringify(scales));
    const planCanvas=document.createElement('canvas');
    planCanvas.width=1440;planCanvas.height=100;
    const planContext=planCanvas.getContext('2d');
    const plan=planTechnicalFigure(planContext,
      chartFigureMetadata(selectedGeography(),chartState),chartState.groupsNow);
    const planBlocks=['title','subtitle','context','legend','plot','footer']
      .map(name=>({name,top:plan[name].top,bottom:plan[name].bottom}));
    check('technical figure blocks are measured and do not overlap',
      planBlocks.every((block,index)=>block.bottom>=block.top&&
        (index===0||block.top>=planBlocks[index-1].bottom))&&
      plan.height>=planBlocks.at(-1).bottom,
      JSON.stringify({height:plan.height,planBlocks}));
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
    const rect=canvas.getBoundingClientRect();
    for(const type of ['pointerdown','pointerup']){
      canvas.dispatchEvent(new PointerEvent(type,{
        bubbles:true,cancelable:true,pointerId:51,pointerType:'mouse',button:0,
        clientX:rect.left+x,clientY:rect.top+y
      }));
    }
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
      $('exportcsv').click();
      $('export-chart-csv').click();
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
        window.__downloadName.includes('_landuse_')&&
        window.__downloadName.includes('_charted-categories_'),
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
    const toggleElement=$('about-toggle');
    const toggleBounds=toggleElement.getBoundingClientRect();
    const toggleHit=document.elementFromPoint(
      toggleBounds.x+toggleBounds.width/2,toggleBounds.y+toggleBounds.height/2
    );
    Object.assign(metrics,{viewport:[width,height],narrow,header,toggle});
    check('header and About control are visible',
      header.top>=0&&header.bottom<=height&&toggle.width>0&&
      toggle.left>=0&&toggle.right<=width,JSON.stringify({header,toggle}));
    check('About control center remains pointer-hit-testable',
      toggleHit===toggleElement,
      `${toggleHit?.id}/${toggle.width}x${toggle.height}`);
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
    const explore=$('explore-panel');
    metrics.explorePanel={height:explore.clientHeight,scrollHeight:explore.scrollHeight,
      categoryHeight:$('categories').clientHeight,
      categoryScrollHeight:$('categories').scrollHeight};
    if(!narrow)check('primary explore controls do not require panel scrolling',
      explore.scrollHeight<=explore.clientHeight+1,
      JSON.stringify(metrics.explorePanel));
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
    canvas.dispatchEvent(new PointerEvent('pointerdown',{
      bubbles:true,cancelable:true,pointerId:43,pointerType:'mouse',button:0,
      clientX:canvas.getBoundingClientRect().left+x,
      clientY:canvas.getBoundingClientRect().top+y
    }));
    canvas.dispatchEvent(new PointerEvent('pointerup',{
      bubbles:true,cancelable:true,pointerId:43,pointerType:'mouse',button:0,
      clientX:canvas.getBoundingClientRect().left+x,
      clientY:canvas.getBoundingClientRect().top+y
    }));
    await waitFor(()=>selectedData&&chartState,'layout chart selection');
    await waitFor(()=>$('exportcontrols').hidden===false&&
      $('exportcsv').disabled===false,'CSV control readiness');
    $('exportcontrols').scrollIntoView({block:'end',inline:'nearest'});
    $('exportcsv').click();
    const csvMenuTargets=['export-chart-csv','export-all-csv'].map(id=>{
      const option=$(id),rect=option.getBoundingClientRect();
      const hit=document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
      return {
        id,
        hit:hit?.id,
        withinViewport:rect.left>=0&&rect.right<=innerWidth&&
          rect.top>=0&&rect.bottom<=innerHeight
      };
    });
    metrics.csvMenu={placement:$('csv-scope-options').dataset.placement,
      targets:csvMenuTargets};
    check('CSV menu remains visible and pointer-hit-testable at the responsive panel edge',
      !$('csv-scope-options').hidden&&
        csvMenuTargets.every(target=>target.hit===target.id&&target.withinViewport),
      JSON.stringify(metrics.csvMenu));
    const detailPanel=$('detail');
    if(detailPanel.scrollHeight>detailPanel.clientHeight){
      detailPanel.scrollTop=Math.min(
        detailPanel.scrollHeight-detailPanel.clientHeight,
        detailPanel.scrollTop+1
      );
    }else{
      window.scrollTo(0,window.scrollY+1);
    }
    document.dispatchEvent(new Event('scroll'));
    window.dispatchEvent(new Event('resize'));
    const resizedCsvMenu=['export-chart-csv','export-all-csv'].every(id=>{
      const option=$(id),rect=option.getBoundingClientRect();
      return rect.left>=0&&rect.right<=innerWidth&&
        rect.top>=0&&rect.bottom<=innerHeight&&
        document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)?.id===id;
    });
    check('open CSV menu repositions on viewport changes without losing hit targets',
      resizedCsvMenu,resizedCsvMenu);
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    check('responsive CSV menu closes with Escape and restores trigger focus',
      $('csv-scope-options').hidden&&document.activeElement===$('exportcsv'),
      document.activeElement?.id);
    const exportButtons=['exportcsv','exportelements','exportpng'].map(id=>{
      $(id).scrollIntoView({block:'nearest',inline:'nearest'});
      const rect=$(id).getBoundingClientRect(),panel=$('detail').getBoundingClientRect();
      return {id,hit:document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)?.id,
        withinPanel:rect.left>=panel.left-1&&rect.right<=panel.right+1,
        width:rect.width};
    });
    metrics.exportButtons=exportButtons;
    check('chart CSV, element IDs and PNG actions remain visible pointer targets',
      exportButtons.every(button=>button.hit===button.id&&button.withinPanel&&button.width>=40),
      JSON.stringify(exportButtons));
    window.scrollTo(0,0);
    const chart=box('chart');
    metrics.chart=chart;
    check('chart has a usable rendered size',chart.width>=240&&chart.height>=150,
      JSON.stringify(chart));
    const selectedPanel=()=>{
      const detail=$('detail');
      const bounds={
        height:detail.clientHeight,scrollHeight:detail.scrollHeight,
        chart:box('chart'),downloads:box('exportcontrols'),legend:box('legend')
      };
      return bounds;
    };
    metrics.selectedPanel=selectedPanel();
    if(width===1536)check('one-series history and downloads fit without right-panel scrolling',
      metrics.selectedPanel.scrollHeight<=metrics.selectedPanel.height+1&&
      metrics.selectedPanel.chart.bottom<=box('detail').bottom&&
      metrics.selectedPanel.downloads.bottom<=box('detail').bottom&&
      metrics.selectedPanel.legend.bottom<=box('detail').bottom,
      JSON.stringify(metrics.selectedPanel));
    if(width===1536){
      $('syncchart').click();
      $('clear').click();
      for(const category of [...document.querySelectorAll('.cat')].slice(0,3)){
        category.click();
      }
      if($('nonpondedgroup').checked)$('nonpondedgroup').click();
      await waitFor(()=>chartState?.groupsNow.length===3,
        'three-series selected chart');
      metrics.threeSeriesPanel=selectedPanel();
      check('three-series history and downloads fit without right-panel scrolling',
        metrics.threeSeriesPanel.scrollHeight<=metrics.threeSeriesPanel.height+1&&
        metrics.threeSeriesPanel.chart.bottom<=box('detail').bottom&&
        metrics.threeSeriesPanel.downloads.bottom<=box('detail').bottom&&
        metrics.threeSeriesPanel.legend.bottom<=box('detail').bottom,
        JSON.stringify(metrics.threeSeriesPanel));
    }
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


_RESTRICTED_COVERAGE_PROBE = r"""
(async()=>{
  const query=new URLSearchParams(location.search);
  const deployment=query.get('deployment');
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
  async function verifyMultiyear(startOnly){
    const lastYear=startOnly?1993:1992;
    const chartEnd=startOnly?'1994-10-01':'1993-01-01';
    const effective=manifest.export_coverage.effective;
    check('snapshot, viewer common coverage and chart boundary are distinct',
      manifest.snapshot_coverage.common_map_end==='1994-01-01'&&
      manifest.coverage_end===(startOnly?'1994-01-01':chartEnd)&&
      effective.common_end_exclusive===manifest.coverage_end&&
      effective.chart_end_exclusive===(startOnly?null:chartEnd)&&
      [...$('year').options].map(option=>+option.value).join(',')===
        (startOnly?'1991,1992,1993':'1991,1992'),JSON.stringify(effective));
    const mapAt=year=>api(`/api/map?year=${year}&mode=element&codes=P,N&percent=0`);
    const first=await mapAt(1991),last=await mapAt(lastYear);
    check('first July map uses different ponded and nonponded boundaries',
      first.values[1]===140&&first.values[2]===142&&
      first.effective.ponded==='1991-10-01'&&first.effective.nonponded==='1991-09-01',
      JSON.stringify(first));
    check('last July map reports expected acres and source boundaries',
      last.values[1]===(startOnly?200:170)&&last.values[2]===(startOnly?202:172)&&
      last.effective.ponded===`${lastYear}-10-01`&&
      last.effective.nonponded===(startOnly?'1994-06-01':'1992-12-15'),
      JSON.stringify(last));
    for(const year of [1990,lastYear+1]){
      let message;
      try{await mapAt(year)}catch(error){message=error.message}
      check(`map rejects year ${year}`,message==='Year outside input coverage',message);
    }

    await select(1);
    await select(2,true);
    $('nonpondedgroup').checked=true;
    document.querySelectorAll('.cat').forEach(box=>{box.checked=['P','N','V'].includes(box.value)});
    renderDetail();
    const series=chartState.groupsNow;
    const group=series.find(item=>item.id==='group:irrigated');
    const native=series.find(item=>item.codes.join()==='V');
    const beginning=chartState.rows[0];
    check('January 1 chart aggregates two elements and both group members, preserving zero',
      selectedData.ids.join()==='1,2'&&selectedData.acres===30&&
      beginning.date==='1991-01-01'&&chartValue(beginning,group)===282&&
      chartValue(beginning,native)===0&&
      manifest.export_coverage.sources.ponded.first_interval_start==='1990-10-01'&&
      manifest.export_coverage.sources.nonponded.first_interval_start==='1990-04-01',
      JSON.stringify([...beginning.values]));
    const rowAt=date=>chartState.rows.find(row=>row.date===date);
    check('chart applies the nonponded step before the ponded step',
      chartValue(rowAt('1991-09-01'),group)===302&&
      chartValue(rowAt('1991-10-01'),group)===322,
      JSON.stringify(chartState.rows.slice(0,3)));
    check('chart ends at the effective boundary, with independent tails when unbounded',
      chartState.rows.at(-1).date===chartEnd&&
      chartValue(chartState.rows.at(-1),group)===null&&
      (!startOnly||(manifest.dates.ponded.at(-1)===chartEnd&&
        manifest.dates.nonponded.at(-1)==='1994-06-01'&&
        manifest.dates.native.at(-1)==='1994-01-01'&&
        manifest.dates.urban.at(-1)==='1994-02-01')),
      JSON.stringify(manifest.dates));

    const originalDownload=downloadBlob,originalPaint=paintChart;
    let downloaded,painted;
    downloadBlob=(blob,name)=>{downloaded={blob,name}};
    paintChart=(hover,output)=>{
      if(output)painted={hover,state:output.state};
      return originalPaint(hover,output);
    };
    try{
      for(const [scope,button] of [
        ['charted_categories','export-chart-csv'],
        ['all_categories','export-all-csv']
      ]){
        downloaded=null;
        $('exportcsv').click();
        $(button).click();
        const [header,...rows]=parseCsv(await downloaded.blob.text());
        const index=name=>header.indexOf(name);
        const start=index('interval_start_inclusive'),end=index('interval_end_exclusive');
        const codes=index('category_codes'),acres=index('acres');
        const cell=(date,category)=>rows.find(row=>row[start]===date&&row[codes]===category)?.[acres];
        const final=chartEnd;
        check(`CSV ${scope} scope preserves endpoints, known acres, and coverage distinctions`,
          rows[0][start]==='1991-01-01'&&rows.at(-1)[end]===final&&
          rows.every(row=>row[start]<row[end]&&row[start]>='1991-01-01'&&row[end]<=final)&&
          cell('1991-01-01','V')==='0'&&
          (scope==='charted_categories'?cell('1991-01-01','P;N')==='282':
            cell('1991-01-01','P')==='41'&&cell('1991-01-01','N')==='241')&&
          (!startOnly||(scope==='charted_categories'?cell('1994-01-01','V')===''&&
            cell('1994-06-01','P;N')==='':
            cell('1994-06-01','N')===''&&cell('1994-06-01','P')==='101')),
          JSON.stringify({scope,first:rows.slice(0,4),last:rows.slice(-4)}));
      }
      const coverageNote=plottedCoverageNote(chartState);
      check('figure notes independent plotted source endings only when they differ',
        startOnly
          ?coverageNote==='Plotted source coverage differs: ends December 31, 1993 to May 31, 1994. '
            +'Intervals are not extrapolated.'
          :coverageNote==='',
        coverageNote);
      $('nonpondedgroup').checked=false;
      document.querySelectorAll('.cat').forEach(box=>{box.checked=box.value==='P'});
      renderDetail();
      const chart=$('chart');
      chart.focus();
      chart.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
      const finalDay=startOnly?'1994-09-30':'1992-12-31';
      const finalRow=chartState.rows.at(-2);
      check('keyboard reaches the final covered day without extrapolation',
        chart.dataset.inspectionDate===finalDay&&chartState.rows.at(-1).date===chartEnd&&
        chartValue(finalRow,chartState.groupsNow[0])===(startOnly?101:81),
        `${chart.dataset.inspectionDate}/${JSON.stringify([...finalRow.values])}`);
      const originalFillText=CanvasRenderingContext2D.prototype.fillText;
      const exportedText=[];
      const plotTicks=[];
      CanvasRenderingContext2D.prototype.fillText=function(text,...args){
        if(this.canvas.width>=1400)exportedText.push(String(text));
        else if(/^\d{4}$/.test(String(text)))plotTicks.push({text:String(text),x:args[0],
          half:this.measureText(String(text)).width/2,canvasWidth:this.canvas.width});
        return originalFillText.call(this,text,...args);
      };
      try{
        await exportChart();
      }finally{
        CanvasRenderingContext2D.prototype.fillText=originalFillText;
      }
      const signature=[...new Uint8Array(await downloaded.blob.slice(0,8).arrayBuffer())];
      const pngHeader=new DataView(await downloaded.blob.slice(16,24).arrayBuffer());
      const pngWidth=pngHeader.getUint32(0),pngHeight=pngHeader.getUint32(4);
      check('PNG paints the restricted chart state without the inspection cursor',
        downloaded.blob.type==='image/png'&&signature.join()==='137,80,78,71,13,10,26,10'&&
        painted?.hover===null&&painted.state===chartState&&
        painted.state.rows[0].date==='1991-01-01'&&
        painted.state.rows.at(-1).date===chartEnd,
        `${downloaded.name}/${signature}`);
      const figureText=exportedText.join(' ');
      check('PNG technical figure has the declared width and concise chart context',
        pngWidth===1440&&pngHeight>=1000&&
        figureText.includes('Land use history — ')&&
        figureText.includes('Selected area: ')&&
        !figureText.includes('Chart series')&&
        !figureText.includes('Map date')&&
        !figureText.includes('Land-use history'),
        JSON.stringify({pngWidth,pngHeight,exportedText}));
      check('PNG year labels, including a tick at the chart end, stay within the plot canvas',
        plotTicks.length>=2&&
        (!chartEnd.endsWith('-01-01')||plotTicks.at(-1).text===chartEnd.slice(0,4))&&
        plotTicks.every(tick=>tick.x-tick.half>=0&&tick.x+tick.half<=tick.canvasWidth),
        JSON.stringify(plotTicks));
    }finally{downloadBlob=originalDownload;paintChart=originalPaint}
  }
  async function verifySingleYear(){
    const effective=manifest.export_coverage?.effective;
    check('manifest distinguishes snapshot history and bounded chart coverage',
      manifest.start_year===2019&&manifest.last_year===2019&&
      effective?.chart_start==='2019-01-01'&&
      effective?.chart_end_exclusive==='2020-01-01'&&
      manifest.snapshot_coverage?.source_endpoints?.urban?.length===2,
      JSON.stringify({years:[manifest.start_year,manifest.last_year],effective,
        snapshotEndpoints:manifest.snapshot_coverage?.source_endpoints?.urban}));
    $('about-toggle').click();
    await waitFor(()=>$('about-export-coverage').textContent.includes('2020-01-01'),
      'restricted About coverage details');
    check('About distinguishes retained snapshot and exported chart coverage',
      $('about-map-coverage').textContent==='2019–2019'&&
      $('about-snapshot-map-coverage').textContent==='2019–2019'&&
      $('about-export-coverage').textContent===
        '2019-01-01 through 2019-12-31 (end exclusive 2020-01-01)'&&
      $('about-snapshot-source-coverage').childElementCount===
        Object.keys(manifest.snapshot_coverage.source_endpoints).length,
      `${$('about-snapshot-map-coverage').textContent}/${$('about-export-coverage').textContent}`);
    const urban=manifest.dates.urban;
    const firstBoundary=manifest.export_coverage.sources.urban.first_interval_start;
    const endRecord=manifest.export_coverage.sources.urban.last_included_endpoint;
    check('original source endpoints and crossing-boundary interval remain identified',
      urban.join('|')==='2019-04-01|2020-04-01'&&
      firstBoundary===null&&endRecord==='2020-04-01'&&
      manifest.export_coverage.restricted===true,
      JSON.stringify({urban,firstBoundary,endRecord}));
    const urbanCode=manifest.codes.urban[0];
    const map=await api(`/api/map?year=2019&mode=element&codes=${encodeURIComponent(urbanCode)}&percent=0`);
    check('first and last included July map query stays within the selected period',
      map.values[1]===0&&map.values[2]===20&&
      map.effective.urban==='2020-04-01'&&manifest.last_year===2019,
      JSON.stringify(map));

    const element=geometry.find(item=>item.id===1);
    const center=element.xy.reduce((sum,point)=>[
      sum[0]+point[0]/element.xy.length,sum[1]+point[1]/element.xy.length
    ],[0,0]);
    const mapCanvas=$('map'),mapPoint=screen(center),mapRect=mapCanvas.getBoundingClientRect();
    mapCanvas.setPointerCapture=()=>{};
    for(const type of ['pointerdown','pointerup']){
      mapCanvas.dispatchEvent(new PointerEvent(type,{
        bubbles:true,pointerId:51,pointerType:'mouse',button:0,
        clientX:mapRect.left+mapPoint[0],clientY:mapRect.top+mapPoint[1]
      }));
    }
    await waitFor(()=>selectedData&&chartState,'selected element chart');
    document.querySelectorAll('.cat').forEach(box=>{box.checked=box.value===urbanCode});
    renderDetail();
    const dates=chartState.rows.map(row=>row.date);
    const boundaryValue=chartState.rows.find(row=>row.date==='2019-04-01')?.values.get(urbanCode);
    const exclusiveValue=chartState.rows.at(-1)?.values.get(urbanCode);
    check('chart includes a clipped exclusive boundary and no later display dates',
      dates.join('|')==='2019-01-01|2019-04-01|2020-01-01'&&
      boundaryValue===0&&exclusiveValue===null,
      JSON.stringify({dates,boundaryValue,exclusiveValue}));

    const chart=$('chart'),rect=chart.getBoundingClientRect();
    chart.dispatchEvent(new PointerEvent('pointermove',{
      bubbles:true,pointerType:'mouse',clientX:rect.left+rect.width*.7,
      clientY:rect.top+rect.height*.5
    }));
    const pointerDate=chart.dataset.inspectionDate;
    chart.focus();
    chart.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
    check('pointer and keyboard inspection remain before the exclusive end',
      pointerDate>='2019-01-01'&&pointerDate<'2020-01-01'&&
      chart.dataset.inspectionDate==='2019-12-31'&&
      $('legend').textContent.includes('December 31, 2019'),
      `${pointerDate}/${chart.dataset.inspectionDate}/${$('legend').textContent}`);

    const info=selectedGeography();
    const csvRows=parseCsv(
      makeSeriesCsv(selectedData,chartState.groupsNow,info,'charted_categories').text
    );
    const header=csvRows[0],startIndex=header.indexOf('interval_start_inclusive'),
      endIndex=header.indexOf('interval_end_exclusive');
    check('CSV interval boundaries never include data beyond the export period',
      csvRows.slice(1).length===2&&csvRows.slice(1).every(row=>
        row[startIndex]>='2019-01-01'&&row[endIndex]<='2020-01-01')&&
      csvRows.at(-1)[endIndex]==='2020-01-01',
      JSON.stringify(csvRows));
  }
  try{
    await waitFor(()=>manifest&&geometry.length===2,'restricted standalone startup');
    if(deployment==='restricted-standalone-file')await verifySingleYear();
    else await verifyMultiyear(deployment==='start-only-standalone-file');
    check('no uncaught browser errors',window.__browserErrors.length===0,
      window.__browserErrors.join(' | '));
    window.__browserTestReport={
      deployment,imagery:query.get('imagery'),
      passed:assertions.every(assertion=>assertion.passed),assertions,
      errors:window.__browserErrors
    };
  }catch(error){
    assertions.push({name:'restricted coverage probe completed',passed:false,
      actual:error.stack||error.message});
    window.__browserTestReport={deployment,imagery:query.get('imagery'),passed:false,
      assertions,errors:window.__browserErrors};
  }
  const output=document.createElement('pre');
  output.id='browser-test-result';
  output.textContent=JSON.stringify(window.__browserTestReport);
  document.body.append(output);
})();
"""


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
        period_snapshot = cls.outputs / "period-snapshot"
        period_manifest = make_independent_period_snapshot(period_snapshot)
        period_configuration = {
            "version": 1,
            "initial_map_category": "group:irrigated",
            "groups": [
                {
                    "id": "group:irrigated",
                    "label": "Irrigated fixture",
                    "members": ["P", "N"],
                    "color": "#267747",
                    "chart_toggle": "nonpondedgroup",
                    "minimum_members": 2,
                }
            ],
        }
        period_manifest["model_configuration"] = resolve_configuration(
            period_configuration,
            [
                SimpleNamespace(
                    id=code,
                    source=source,
                    label=period_manifest["labels"][code],
                    acreage_column=column,
                    code=code,
                    legacy_alias=None,
                )
                for source, codes in period_manifest["codes"].items()
                for column, code in enumerate(codes, start=1)
            ],
        )
        (period_snapshot / "manifest.json").write_text(
            json.dumps(period_manifest), encoding="utf-8"
        )
        with closing(sqlite3.connect(period_snapshot / "landuse.sqlite")) as connection, connection:
            connection.execute(
                "UPDATE areas SET vals=? WHERE source='native' AND effective='1991-12-01'",
                (struct.pack("<f", 0),),
            )
        for deployment, end in (("bounded-multiyear", 1992), ("start-only", None)):
            export_landuse_standalone.export(
                period_snapshot,
                ROOT / "c2vsim_landuse_explorer_expanded.py",
                cls.outputs / f"{deployment}.html",
                export_start_year=1991,
                export_end_year=end,
            )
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
                "names": {"1": "Fixture zone (5-022.11)"},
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
                    "version_label": (
                        "Synthetic regression reference for desktop and narrow "
                        "browser interaction checks"
                    ),
                    "status": "development",
                    "status_note": "Synthetic owner declaration for browser checks.",
                    "figure_note": "Synthetic fixture; no operational inputs.",
                    "geographic_qualification": {
                        "about": "Synthetic model-element boundaries; not official geography.",
                        "legend": "Synthetic model-element boundary representation.",
                        "figure": "Synthetic zone acreage is illustrative.",
                    },
                }
            ),
            encoding="utf-8",
        )
        tokens = json.loads(
            (ROOT / "viewer_assets" / "design_tokens.json").read_text(encoding="utf-8")
        )
        tokens["colors"]["header_background"] = "#102030"
        tokens["colors"]["map_domain_boundary"] = "#224466"
        tokens["map"]["domain_boundary_width_px"] = 3.5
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
            restricted = cls.outputs / imagery / "restricted.html"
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
                    str(restricted),
                    "--export-start-year",
                    "2019",
                    "--export-end-year",
                    "2019",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(
                    f"Restricted standalone {imagery} export failed:\n"
                    f"{result.stdout}\n{result.stderr}"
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

    def test_restricted_standalone_coverage_in_actual_browsers(self):
        failures = []
        for name, executable in self.browsers:
            for imagery in self.modes:
                standalone = self.outputs / imagery / "restricted.html"
                browser_file = self.outputs / imagery / "restricted-browser-test.html"
                browser_file.write_text(
                    _instrument_html(
                        standalone.read_text(encoding="utf-8"),
                        _RESTRICTED_COVERAGE_PROBE,
                    ),
                    encoding="utf-8",
                )
                report = self._run_page(
                    name,
                    executable,
                    browser_file.resolve().as_uri(),
                    "restricted-standalone-file",
                    imagery,
                )
                if not report["passed"]:
                    failures.append(report)
            for case in ("bounded-multiyear", "start-only"):
                standalone = self.outputs / f"{case}.html"
                browser_file = self.outputs / f"{case}-browser-test.html"
                browser_file.write_text(
                    _instrument_html(
                        standalone.read_text(encoding="utf-8"), _RESTRICTED_COVERAGE_PROBE
                    ),
                    encoding="utf-8",
                )
                report = self._run_page(
                    name,
                    executable,
                    browser_file.resolve().as_uri(),
                    f"{case}-standalone-file",
                    "current",
                )
                if not report["passed"]:
                    failures.append(report)
        self.assertFalse(
            failures,
            "Restricted standalone coverage browser regressions:\n"
            + json.dumps(failures, indent=2),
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
