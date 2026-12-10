(function installL43Interactions() {
  const $ = (id) => document.getElementById(id);
  const mapLayerEdges = { domain: [], subregions: [], subbasins: [] };
  let lastChartSize = { width: 0, height: 0 };
  let chartResizeObserver = null;
  const original = {
    clearSelection: window.clearSelection,
    init: window.init,
    initGeometry: window.initGeometry,
    renderDetail: window.renderDetail,
  };

  function zoneLabel(zoneId) {
    const key = String(zoneId);
    const configuration = window.zoneConfiguration?.() || { singular: "Zone" };
    const configured = window.zoneName?.(key) || manifest.subbasins?.[key];
    const label = String(configured || `${configuration.singular} ${key}`).replace(
      /\s+\(ZoneBudget(?:\s+ID)?\s+-?\d+\)\s*$/i,
      "",
    );
    return label || `${configuration.singular} ${key}`;
  }

  function zoneNavigationLabel(zoneId) {
    const label = zoneLabel(zoneId);
    const matchingIds = Object.keys(manifest.subbasins || {}).filter(
      (candidate) => zoneLabel(candidate) === label,
    );
    return matchingIds.length > 1 ? `${label} · ZoneBudget ID ${zoneId}` : label;
  }

  function zoneTitle(zoneId) {
    const key = String(zoneId);
    const name = zoneLabel(key);
    if (key === "-99") return name;
    const singular = window.zoneConfiguration?.().singular || "Zone";
    return name.toLowerCase().startsWith(`${singular.toLowerCase()} `)
      ? name
      : `${singular} ${name}`;
  }

  function geometryEdges() {
    const edges = new Map();
    for (const element of geometry) {
      for (let index = 0; index < element.xy.length; index += 1) {
        const start = element.xy[index];
        const end = element.xy[(index + 1) % element.xy.length];
        const startKey = `${start[0].toFixed(3)},${start[1].toFixed(3)}`;
        const endKey = `${end[0].toFixed(3)},${end[1].toFixed(3)}`;
        const key = startKey < endKey ? `${startKey}|${endKey}` : `${endKey}|${startKey}`;
        let edge = edges.get(key);
        if (!edge) {
          edge = { start, end, count: 0 };
          edges.set(key, edge);
        }
        edge.count += 1;
      }
    }
    return [...edges.values()].filter((edge) => edge.count === 1);
  }

  function edgeKey(start, end) {
    const startKey = `${start[0].toFixed(3)},${start[1].toFixed(3)}`;
    const endKey = `${end[0].toFixed(3)},${end[1].toFixed(3)}`;
    return startKey < endKey ? `${startKey}|${endKey}` : `${endKey}|${startKey}`;
  }

  function collectBoundaryLayers() {
    const domain = geometryEdges();
    const domainKeys = new Set(domain.map((edge) => edgeKey(edge.start, edge.end)));
    mapLayerEdges.domain = domain;
    mapLayerEdges.subregions = regionEdges
      .map(([start, end]) => ({ start, end }))
      .filter((edge) => !domainKeys.has(edgeKey(edge.start, edge.end)));
    mapLayerEdges.subbasins = subbasinEdges.map(([start, end]) => ({ start, end }));
  }

  function drawEdgeLayer(context, edges, color, halo, width, haloWidth, dash) {
    if (!edges.length) return;
    context.beginPath();
    for (const edge of edges) {
      const start = screen(edge.start);
      const end = screen(edge.end);
      context.moveTo(start[0], start[1]);
      context.lineTo(end[0], end[1]);
    }
    context.setLineDash(dash);
    context.strokeStyle = halo;
    context.lineWidth = haloWidth;
    context.stroke();
    context.strokeStyle = color;
    context.lineWidth = width;
    context.stroke();
    context.setLineDash([]);
  }

  function drawL43Boundaries() {
    const context = $("map").getContext("2d");
    const ratio = window.devicePixelRatio || 1;
    context.save();
    context.setTransform(ratio, 0, 0, ratio, 0, 0);

    if ($("domainboundary")?.checked) {
      drawEdgeLayer(
        context,
        mapLayerEdges.domain,
        tokenColor("map-boundary"),
        tokenColor("map-overlay-background"),
        tokenNumber("map-boundary-width"),
        tokenNumber("map-boundary-halo-width"),
        [],
      );
    }
    if ($("boundaries").checked) {
      drawEdgeLayer(
        context,
        mapLayerEdges.subregions,
        tokenColor("map-boundary"),
        tokenColor("map-overlay-background"),
        tokenNumber("map-boundary-width"),
        tokenNumber("map-boundary-halo-width"),
        tokenDashPattern("map-subregion-boundary-dash"),
      );
    }
    if ($("subbasinboundaries").checked) {
      drawEdgeLayer(
        context,
        mapLayerEdges.subbasins,
        tokenColor("map-subbasin"),
        tokenColor("map-subbasin-halo"),
        tokenNumber("map-subbasin-boundary-width"),
        tokenNumber("map-subbasin-boundary-halo-width"),
        [],
      );
    }
    if (mode() !== "element" && selectedEdges.length) {
      drawEdgeLayer(
        context,
        selectedEdges.map(([start, end]) => ({ start, end })),
        tokenColor("map-selection"),
        tokenColor("map-overlay-background"),
        tokenNumber("map-selection-width"),
        tokenNumber("map-selection-halo-width"),
        [],
      );
    }
    context.restore();
  }

  function describeSelectedGeography() {
    if (!selectedData) return null;
    const selectionMode = selectedData.selectionMode;
    const selectionIds = new Set(selectedData.selectionIds || []);
    const members = geometry.filter((element) => {
      if (selectionMode === "element") return selectionIds.has(element.id);
      if (selectionMode === "region") return element.region === selectedData.selectionKey;
      return element.subbasin === selectedData.selectionKey;
    });
    const regions = [...new Set(members.map((element) => element.region))].sort((a, b) => a - b);
    const zones = [
      ...new Set(
        members
          .map((element) => element.subbasin)
          .filter((zoneId) => zoneId !== null && zoneId !== undefined),
      ),
    ].sort((a, b) => a - b);
    const elements = members.map((element) => element.id).sort((a, b) => a - b);
    const title =
      selectionMode === "region"
        ? `Subregion ${selectedData.selectionKey}`
        : selectionMode === "subbasin"
        ? zoneTitle(selectedData.selectionKey)
          : elements.length === 1
            ? `Element ${elements[0]}`
            : `${elements.length} selected elements`;
    const geographicLabels = zones.map((zoneId) => ({
      label: zoneLabel(zoneId),
      zoneId,
    }));
    return {
      elements,
      geographicLabels,
      regions,
      selectionMode,
      title,
      zoneIds: zones,
    };
  }

  function updateSelectionContext() {
    const info = describeSelectedGeography();
    const context = $("selectioncontext");
    const basinContext = $("basincontext");
    context.hidden = !info;
    basinContext.hidden = true;
    if (!info) {
      const currentMode = mode();
      $("element").textContent =
        currentMode === "subbasin"
          ? `Select by ${window.zoneConfiguration().singular.toLowerCase()}`
          : currentMode === "region"
            ? "Select a subregion"
            : "Select an element";
      context.textContent = "";
      return;
    }
    $("element").textContent = info.title;
    const details = [];
    if (info.regions.length) {
      details.push(
        `Subregion${info.regions.length === 1 ? "" : "s"}: ${info.regions.join(", ")}`,
      );
    }
    const zoneTerms = window.zoneConfiguration?.() || {
      singular: "Zone",
      plural: "Zones",
    };
    if (info.geographicLabels.length === 1 && info.selectionMode !== "subbasin") {
      details.push(info.geographicLabels[0].label);
    } else if (info.geographicLabels.length > 1) {
      details.push(`${info.geographicLabels.length} ${zoneTerms.plural.toLowerCase()}`);
    }
    details.push(
      `${selectedData.acres.toLocaleString(undefined, { maximumFractionDigits: 1 })} acres`,
    );
    context.replaceChildren(document.createTextNode(details.join(" · ")));
    if (info.geographicLabels.length) {
      const identities = document.createElement("details");
      identities.className = "selection-geography";
      const summary = document.createElement("summary");
      summary.textContent = `${zoneTerms.plural} and internal IDs (${info.geographicLabels.length})`;
      const list = document.createElement("ul");
      for (const { label, zoneId } of info.geographicLabels) {
        const item = document.createElement("li");
        item.textContent = `${label} · ZoneBudget ID ${zoneId}`;
        list.append(item);
      }
      identities.append(summary, list);
      context.append(identities);
    }
  }

  function updateGeographicOptions() {
    const currentMode = mode();
    const field = $("goto");
    const list = $("gotooptions");
    list.replaceChildren();

    if (currentMode === "subbasin") {
      const zones = Object.keys(manifest.subbasins || {})
        .map((zoneId) => ({ zoneId, label: zoneNavigationLabel(zoneId) }))
        .sort(
          (left, right) =>
            left.label.localeCompare(right.label) ||
            Number(left.zoneId) - Number(right.zoneId),
        );
      for (const zone of zones) {
        list.append(new Option(zone.label, zone.label));
      }
      const singular = window.zoneConfiguration?.().singular || "zone";
      field.placeholder = `Type a ${singular.toLowerCase()} name or identifier`;
      field.setAttribute(
        "aria-label",
        `Navigate to a ${singular.toLowerCase()} by name or identifier`,
      );
    } else {
      const identifiers = [
        ...new Set(
          geometry.map((element) =>
            currentMode === "region" ? element.region : element.id,
          ),
        ),
      ].sort((a, b) => a - b);
      for (const identifier of identifiers) {
        const label = currentMode === "region" ? `Subregion ${identifier}` : `Element ${identifier}`;
        list.append(new Option(label, String(identifier)));
      }
      field.placeholder =
        currentMode === "region" ? "Type a subregion ID" : "Type an element ID";
      field.setAttribute(
        "aria-label",
        currentMode === "region" ? "Navigate to a subregion" : "Navigate to an element",
      );
    }
    $("golabel").textContent =
      currentMode === "region"
        ? "Go to subregion"
        : currentMode === "subbasin"
          ? `Go to ${window.zoneConfiguration?.().singular.toLowerCase() || "zone"}`
          : "Go to element";
    field.setAttribute("inputmode", currentMode === "subbasin" ? "text" : "numeric");
  }

  function navigationTarget(rawValue) {
    const raw = rawValue.trim();
    if (mode() !== "subbasin") {
      const identifier = Number(raw.replace(/^(element|subregion)\s+/i, ""));
      return Number.isInteger(identifier) ? identifier : null;
    }
    const match = raw.match(/ZoneBudget ID\s+(-?\d+)\s*$/i);
    if (match) return Number(match[1]);
    for (const zoneId of Object.keys(manifest.subbasins || {})) {
      if (
        raw === zoneId ||
        raw === zoneLabel(zoneId) ||
        raw === zoneNavigationLabel(zoneId) ||
        raw === zoneTitle(zoneId) ||
        raw === manifest.subbasins[zoneId] ||
        raw === manifest.subbasin_ids?.[zoneId]
      ) {
        return Number(zoneId);
      }
    }
    return null;
  }

  function zoomToElements(elements) {
    if (!elements.length) return false;
    const points = elements.flatMap((element) => element.xy);
    const bounds = [
      Math.min(...points.map((point) => point[0])),
      Math.min(...points.map((point) => point[1])),
      Math.max(...points.map((point) => point[0])),
      Math.max(...points.map((point) => point[1])),
    ];
    const canvas = $("map");
    const width = Math.max(bounds[2] - bounds[0], 1e-12);
    const height = Math.max(bounds[3] - bounds[1], 1e-12);
    view.scale = Math.min((canvas.clientWidth - 60) / width, (canvas.clientHeight - 60) / height);
    const centerX = (bounds[0] + bounds[2]) / 2;
    const centerY = (bounds[1] + bounds[3]) / 2;
    view.x = canvas.clientWidth / 2 - centerX * view.scale;
    view.y = canvas.clientHeight / 2 + centerY * view.scale;
    draw();
    return true;
  }

  function navigateToGeography() {
    const field = $("goto");
    const status = $("navigation-status");
    const identifier = navigationTarget(field.value);
    const elements =
      identifier === null
        ? []
        : geometry.filter((element) => featureId(element) === identifier);
    if (!elements.length) {
      status.textContent = "No matching element, subregion, or subbasin was found.";
      field.focus();
      return;
    }
    status.textContent = "";
    zoomToElements(elements);
    select(identifier);
  }

  function zoomToSelection() {
    const info = describeSelectedGeography();
    if (!info) return;
    const elements = geometry.filter((element) => {
      if (info.selectionMode === "element") return info.elements.includes(element.id);
      if (info.selectionMode === "region") {
        return element.region === selectedData.selectionKey;
      }
      return element.subbasin === selectedData.selectionKey;
    });
    zoomToElements(elements);
  }

  function initializePanelBehavior() {
    const mapAppearance = $("mapappearance");
    const appearanceSummary = mapAppearance.querySelector("summary");
    $("domainboundary").addEventListener("change", () => draw());
    $("zoomselection").addEventListener("click", zoomToSelection);

    $("go").addEventListener(
      "click",
      (event) => {
        event.preventDefault();
        event.stopImmediatePropagation();
        navigateToGeography();
      },
      true,
    );
    $("goto").addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        navigateToGeography();
      }
    });
    document.addEventListener("pointerdown", (event) => {
      if (mapAppearance.open && !mapAppearance.contains(event.target)) {
        mapAppearance.open = false;
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && mapAppearance.open) {
        mapAppearance.open = false;
        appearanceSummary.focus();
      }
    });
    updatePanelVisibility();
  }

  function updatePanelVisibility() {
    const hasSelection = Boolean(selectedData);
    const hasSeries = Boolean(chartState?.groupsNow.length && chartState.rows.length > 1);
    $("chart-empty").hidden = hasSeries;
    $("chart-empty").textContent = hasSelection
      ? "Choose one or more chart categories to display the history."
      : "Select a map feature to view its land-use history.";
    $("chartwrap").hidden = !hasSeries;
    $("legend").hidden = !hasSeries;
    $("chart-value-notes").hidden = !hasSeries;
    $("exportcontrols").hidden = !hasSelection;
    $("inputdates").hidden = !hasSelection;
    $("map-date-values").hidden = !hasSelection;
    $("selectiontools").hidden = !hasSelection;
  }

  function chartRowAt(date) {
    return chartState.rows.filter((row) => row.date <= date).at(-1) || chartState.rows[0];
  }

  function renderSourceIntervals(date) {
    const sources = [
      ...new Set(
        chartState.groupsNow.flatMap((group) =>
          group.codes
            .map((code) =>
              Object.keys(manifest.codes).find((source) =>
                manifest.codes[source].includes(code),
              ),
            )
            .filter(Boolean),
        ),
      ),
    ].sort();
    const intervals = sources.map((source) => {
      const records = selectedData.series[source] || [];
      const endIndex = records.findIndex((record) => record.effective > date);
      if (endIndex < 0) return `${source}: no input coverage`;
      const end = records[endIndex].effective;
      if (endIndex === 0) {
        const sourceCoverage = manifest.export_coverage?.sources?.[source];
        const sourceStart = sourceCoverage?.first_interval_start;
        const chartStart = manifest.export_coverage?.effective?.chart_start;
        return sourceStart
          ? `${source}: original interval ${sourceStart} to ${end}; viewer begins ${chartStart}`
          : manifest.export_coverage?.restricted
            ? `${source}: preceding source endpoint not retained; viewer begins ${chartStart}`
            : `${source}: first retained interval through ${end} (exclusive end)`;
      }
      const start = records[endIndex - 1].effective;
      return `${source}: ${start} inclusive to ${end} exclusive`;
    });
    const summary = $("source-intervals").querySelector("summary");
    summary.textContent = `Source intervals · ${displayDate(date)}`;
    const items = intervals.map((interval) => {
      const item = document.createElement("li");
      item.textContent = interval;
      return item;
    });
    if (!items.length) {
      const item = document.createElement("li");
      item.textContent = "Choose chart categories to inspect intervals.";
      items.push(item);
    }
    $("source-interval-list").replaceChildren(...items);
  }

  // The floating tooltip lists every series only while it stays small beside
  // the cursor; otherwise it names the date and refers to the table below.
  const TOOLTIP_ALWAYS_LIST_SERIES = 3;
  const TOOLTIP_MAXIMUM_LISTED_SERIES = 5;
  const TOOLTIP_MAXIMUM_PLOT_SHARE = 0.3;
  const TOOLTIP_CURSOR_GAP_PX = 12;
  const TOOLTIP_PLOT_INSET_PX = 4;
  const TOOLTIP_SAMPLE_STEP_PX = 3;
  const LEGEND_DATE_LABELS = {
    map: "Map date",
    active: "Inspected date",
    retained: "Last inspected",
  };

  function acreageText(value) {
    const magnitude = Math.abs(value);
    const digits = magnitude >= 100 || value === 0 ? 0 : magnitude >= 1 ? 1 : 2;
    const text = value.toLocaleString(undefined, { maximumFractionDigits: digits });
    return value !== 0 && Number(text.replace(/[^\d.-]/g, "")) === 0 ? "<0.01" : text;
  }

  function percentageText(value, areaAcres) {
    if (!(areaAcres > 0)) return "—";
    const percentage = (100 * value) / areaAcres;
    if (percentage > 0 && percentage < 0.05) return "<0.1";
    return percentage.toLocaleString(undefined, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    });
  }

  function shortDate(date) {
    return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    });
  }

  function seriesSample(group) {
    const sample = document.createElement("span");
    sample.className = "chart-series-sample";
    const color = seriesColor(group);
    sample.style.backgroundColor = color;
    sample.dataset.seriesColor = color;
    sample.setAttribute("aria-hidden", "true");
    return sample;
  }

  function duplicateSeriesNames(groups = chartState.groupsNow) {
    const labels = groups.map((group) => group.name);
    return new Set(labels.filter((name, index) => labels.indexOf(name) !== index));
  }

  function chartSeriesDisplayName(group, groups = chartState.groupsNow) {
    return duplicateSeriesNames(groups).has(group.name)
      ? `${group.name} (${group.codes.join(", ")})`
      : group.name;
  }

  function tableCell(tag, text, className) {
    const cell = document.createElement(tag);
    if (className) cell.className = className;
    cell.textContent = text;
    return cell;
  }

  function chartValueTable(row) {
    const table = document.createElement("table");
    table.className = "chart-value-table";
    const head = document.createElement("thead");
    const headings = document.createElement("tr");
    const sampleHeading = tableCell("th", "", "chart-value-sample");
    sampleHeading.setAttribute("aria-label", "Series");
    headings.append(
      sampleHeading,
      tableCell("th", "Category"),
      tableCell("th", "Acres", "chart-value-number"),
      tableCell("th", "% of selected area", "chart-value-number"),
    );
    head.append(headings);
    const body = document.createElement("tbody");
    for (const { group, value } of chartDisplayGroups(row)) {
      const covered = value !== null && value !== undefined;
      const tableRow = document.createElement("tr");
      tableRow.dataset.groupId = group.id || group.codes.join(",");
      if (!covered) tableRow.className = "chart-value-unavailable";
      const sampleCell = document.createElement("td");
      sampleCell.className = "chart-value-sample";
      sampleCell.append(seriesSample(group));
      const nameCell = tableCell(
        "td",
        chartSeriesDisplayName(group),
        "chart-value-name",
      );
      tableRow.append(
        sampleCell,
        nameCell,
        tableCell("td", covered ? acreageText(value) : "No coverage", "chart-value-number"),
        tableCell(
          "td",
          covered ? percentageText(value, chartState.areaAcres) : "—",
          "chart-value-number",
        ),
      );
      body.append(tableRow);
    }
    table.append(head, body);
    return table;
  }

  function chartDisplayGroups(row) {
    return chartState.groupsNow
      .map((group, index) => ({ group, index, value: chartValue(row, group) }))
      .sort((left, right) => {
        const rank = (value) =>
          value === null || value === undefined ? 2 : value > 0 ? 0 : 1;
        const rankDifference = rank(left.value) - rank(right.value);
        if (rankDifference) return rankDifference;
        if (left.value > 0 && right.value > 0 && left.value !== right.value) {
          return right.value - left.value;
        }
        return left.index - right.index;
      });
  }

  function sortMapDateTable() {
    if (!chartState) return;
    const body = $("values").tBodies[0];
    if (!body || body.rows.length !== chartState.groupsNow.length + 1) return;
    const rows = [...body.rows];
    const mapDateRow = chartRowAt(chartState.selectedDate);
    for (const { index } of chartDisplayGroups(mapDateRow)) {
      body.append(rows[index + 1]);
    }
  }

  // legendState is "map", "active" (inspection in progress), or "retained"
  // (the pointer or keyboard focus left the chart after inspecting a date).
  function renderChartLegend(date, legendState) {
    const legend = $("legend");
    legend.dataset.state = legendState;
    const row = chartRowAt(date);
    if (!row || !chartState.groupsNow.length) {
      legend.textContent = "Choose chart categories to inspect values.";
      return;
    }
    const heading = document.createElement("div");
    heading.className = "chart-legend-date";
    const label = document.createElement("span");
    label.textContent = `${LEGEND_DATE_LABELS[legendState]}: `;
    const value = document.createElement("strong");
    value.textContent = displayDate(date);
    heading.append(label, value);
    if (legendState !== "map") {
      const reset = document.createElement("button");
      reset.type = "button";
      reset.className = "chart-legend-reset";
      reset.textContent = "Show map date";
      reset.addEventListener("click", resetChartInspection);
      heading.append(reset);
    }
    legend.replaceChildren(heading, chartValueTable(row));
  }

  function chartTipContent(date, listSeries) {
    const tip = $("charttip");
    const heading = document.createElement("strong");
    heading.className = "chart-tip-date";
    heading.textContent = shortDate(date);
    const count = chartState.groupsNow.length;
    if (!listSeries) {
      const summary = document.createElement("span");
      summary.className = "chart-tip-summary";
      summary.textContent = `${count} series · values below chart`;
      tip.replaceChildren(heading, summary);
      tip.dataset.mode = "summary";
      return;
    }
    const unit = document.createElement("span");
    unit.className = "chart-tip-unit";
    unit.textContent = " · acres";
    heading.append(unit);
    const row = chartRowAt(date);
    const rows = chartDisplayGroups(row).map(({ group, value }) => {
      const item = document.createElement("div");
      item.className = "chart-tip-row";
      const name = document.createElement("span");
      name.className = "chart-tip-name";
      name.textContent = chartSeriesDisplayName(group);
      const measurement = document.createElement("span");
      measurement.className = "chart-tip-value";
      measurement.textContent =
        value === null || value === undefined ? "No coverage" : acreageText(value);
      item.append(seriesSample(group), name, measurement);
      return item;
    });
    tip.replaceChildren(heading, ...rows);
    tip.dataset.mode = "values";
  }

  function plotBounds(layout) {
    return {
      left: layout.margin.left,
      right: layout.width - layout.margin.right,
      top: layout.margin.top,
      bottom: layout.height - layout.margin.bottom,
    };
  }

  // Counts sampled points of the stepped series that a candidate tooltip box
  // would hide, so placement can prefer the emptiest part of the plot.
  function chartTipObstruction(layout, box) {
    let hidden = 0;
    const span = layout.end - layout.start;
    for (let x = box.left; x <= box.left + box.width; x += TOOLTIP_SAMPLE_STEP_PX) {
      if (x < layout.margin.left || x > layout.width - layout.margin.right) continue;
      const fraction = (x - layout.margin.left) / Math.max(layout.plotWidth, 1);
      const milliseconds = layout.start + fraction * span;
      const date = new Date(Math.min(milliseconds, layout.end - 1)).toISOString().slice(0, 10);
      const row = chartRowAt(date);
      for (const group of chartState.groupsNow) {
        const value = chartValue(row, group);
        if (value === null || value === undefined) continue;
        const y = layout.y(value);
        if (y >= box.top && y <= box.top + box.height) hidden += 1;
      }
    }
    return hidden;
  }

  // Candidate boxes sit on either side of the cursor within the given bounds,
  // so neither the cursor line nor its value markers are covered. Returns
  // null when no candidate fits.
  function chartTipPlacement(layout, cursorX, width, height, bounds) {
    const lefts = [cursorX + TOOLTIP_CURSOR_GAP_PX, cursorX - TOOLTIP_CURSOR_GAP_PX - width].filter(
      (left) => left >= bounds.left + TOOLTIP_PLOT_INSET_PX && left + width <= bounds.right - TOOLTIP_PLOT_INSET_PX,
    );
    const tops = [
      bounds.top + TOOLTIP_PLOT_INSET_PX,
      bounds.bottom - TOOLTIP_PLOT_INSET_PX - height,
      (bounds.top + bounds.bottom - height) / 2,
    ].filter((top) => top >= bounds.top && top + height <= bounds.bottom);
    let best = null;
    for (const left of lefts) {
      for (const top of tops) {
        const hidden = chartTipObstruction(layout, { left, top, width, height });
        if (!best || hidden < best.hidden) best = { left, top, hidden };
      }
    }
    return best;
  }

  function showChartTip(date) {
    const tip = $("charttip");
    const chart = $("chart");
    const layout = chartLayout(
      chart.clientWidth,
      chart.clientHeight,
      chartState,
      chart.getContext("2d"),
    );
    const cursorX = layout.x(date);
    const plotArea = Math.max(layout.plotWidth * layout.plotHeight, 1);
    tip.hidden = false;
    tip.setAttribute("aria-hidden", "false");
    const count = chartState.groupsNow.length;
    const plot = plotBounds(layout);
    const canvas = { left: 0, right: layout.width, top: 0, bottom: layout.height };
    // Prefer the plot interior; compact charts may extend into the axis
    // margins rather than cover the cursor.
    const placeBesideCursor = () =>
      chartTipPlacement(layout, cursorX, tip.offsetWidth, tip.offsetHeight, plot) ||
      chartTipPlacement(layout, cursorX, tip.offsetWidth, tip.offsetHeight, canvas);
    let placement = null;
    if (count <= TOOLTIP_ALWAYS_LIST_SERIES) {
      chartTipContent(date, true);
      placement = placeBesideCursor();
    } else if (count <= TOOLTIP_MAXIMUM_LISTED_SERIES) {
      chartTipContent(date, true);
      const comfortable = tip.offsetWidth * tip.offsetHeight <= TOOLTIP_MAXIMUM_PLOT_SHARE * plotArea;
      placement = comfortable
        ? chartTipPlacement(layout, cursorX, tip.offsetWidth, tip.offsetHeight, plot)
        : null;
    }
    if (!placement) {
      chartTipContent(date, false);
      placement = placeBesideCursor();
    }
    if (!placement) {
      // Very narrow charts: keep the summary at the top of the plot on the
      // side away from the cursor.
      const roomOnRight = cursorX < (plot.left + plot.right) / 2;
      placement = {
        left: Math.max(
          0,
          roomOnRight
            ? plot.right - TOOLTIP_PLOT_INSET_PX - tip.offsetWidth
            : plot.left + TOOLTIP_PLOT_INSET_PX,
        ),
        top: plot.top + TOOLTIP_PLOT_INSET_PX,
      };
    }
    tip.style.left = `${chart.offsetLeft + chart.clientLeft + placement.left}px`;
    tip.style.top = `${chart.offsetTop + chart.clientTop + placement.top}px`;
  }

  function hideChartTip() {
    $("charttip").hidden = true;
    $("charttip").setAttribute("aria-hidden", "true");
  }

  function updateChartReadout(date, heading = "Chart inspection") {
    if (!chartState || !selectedData) return;
    const isMapDate = heading === "Map date";
    $("chart").dataset.inspectionDate = isMapDate ? "" : date;
    $("chart").dataset.inspectionState = isMapDate ? "map" : "active";
    renderSourceIntervals(date);
    renderChartLegend(date, isMapDate ? "map" : "active");
    if (isMapDate) hideChartTip();
    else showChartTip(date);
  }

  // Leaving the chart keeps the last inspected values, clearly labelled, until
  // Escape, the reset button, or a new selection restores the map date.
  function retainChartInspection() {
    hideChartTip();
    const date = $("chart").dataset.inspectionDate;
    if (!chartState || !selectedData || !date) return;
    $("chart").dataset.inspectionState = "retained";
    renderChartLegend(date, "retained");
    paintSharedChart(date);
  }

  function resetChartInspection() {
    if (!chartState || !selectedData) return;
    updateChartReadout(chartState.selectedDate, "Map date");
    paintSharedChart();
  }

  // Rounded axis limit with readable 1, 2, 2.5 or 5 x 10^n tick steps. The
  // smallest limit giving four to six intervals is preferred so the plot keeps
  // modest headroom (for example, a 222,214-acre peak uses 0-250,000 by
  // 50,000) instead of a fixed four-interval scale that can nearly double it.
  const ACREAGE_AXIS_HEADROOM = 1.04;
  const ACREAGE_STEP_FACTORS = [1, 2, 2.5, 5];

  function niceAcreageScale(values) {
    const peak = Math.max(0, ...values.filter((value) => value !== null && value !== undefined));
    if (peak === 0) return { maximum: 1, step: 0.25, intervals: 4 };
    const target = peak * ACREAGE_AXIS_HEADROOM;
    const choose = (minimumIntervals, maximumIntervals) => {
      let best = null;
      const firstExponent = Math.floor(Math.log10(target / maximumIntervals)) - 1;
      for (let exponent = firstExponent; exponent <= firstExponent + 3; exponent += 1) {
        for (const factor of ACREAGE_STEP_FACTORS) {
          const step = factor * 10 ** exponent;
          const intervals = Math.max(1, Math.ceil(target / step - 1e-9));
          if (intervals < minimumIntervals || intervals > maximumIntervals) continue;
          const maximum = intervals * step;
          const better = !best
            || maximum < best.maximum
            || (maximum === best.maximum
              && ((best.factor === 2.5 && factor !== 2.5)
                || ((best.factor === 2.5) === (factor === 2.5) && intervals < best.intervals)));
          if (better) best = { maximum, step, intervals, factor };
        }
      }
      return best && { maximum: best.maximum, step: best.step, intervals: best.intervals };
    };
    return choose(4, 6) || choose(3, 8);
  }

  const ACREAGE_AXIS_TITLE = "Acreage (acres)";
  const TICK_LABEL_OFFSET = 8;

  // Full font-box height, so text drawn with a middle baseline stays within it.
  function textBlockHeight(context, text) {
    const metrics = context.measureText(text);
    const fontBox = (metrics.fontBoundingBoxAscent || 0) + (metrics.fontBoundingBoxDescent || 0);
    const glyphBox = (metrics.actualBoundingBoxAscent || 0) + (metrics.actualBoundingBoxDescent || 0);
    return Math.ceil(
      Math.max(fontBox, glyphBox) || Number(/(\d+(?:\.\d+)?)px/.exec(context.font)?.[1]) || 12,
    );
  }

  function acreageTickText(value, step) {
    let digits = 0;
    while (digits < 8 && Number(step.toFixed(digits)) !== step) digits += 1;
    return value.toLocaleString(undefined, {
      maximumFractionDigits: digits,
    });
  }

  function temporalTicks(rows, plotWidth, context) {
    const firstYear = Number(rows[0].date.slice(0, 4));
    const lastYear = Number(rows.at(-1).date.slice(0, 4));
    const span = lastYear - firstYear;
    if (span <= 0) return [firstYear];
    const labelSpacing = context.measureText(String(lastYear)).width + 12;
    const maximumTicks = Math.max(2, Math.floor(plotWidth / labelSpacing) + 1);
    const roughStep = span / (maximumTicks - 1);
    const magnitude = 10 ** Math.floor(Math.log10(roughStep));
    const fraction = roughStep / magnitude;
    const step = Math.max(
      1,
      (fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10) * magnitude,
    );
    const ticks = [firstYear];
    for (let year = Math.ceil((firstYear + 1) / step) * step; year < lastYear; year += step) {
      if (((year - ticks.at(-1)) * plotWidth) / span >= labelSpacing) ticks.push(year);
    }
    if (((lastYear - ticks.at(-1)) * plotWidth) / span >= labelSpacing) ticks.push(lastYear);
    return ticks;
  }

  function chartLayout(width, height, state, context, style = null) {
    const values = state.rows.flatMap((row) =>
      state.groupsNow.map((group) => chartValue(row, group)),
    );
    const scale = niceAcreageScale(values);
    const tickFont = style?.tickFont || tokenFont("chart-tick");
    const axisTitleFont = style?.axisTitleFont || tickFont;
    context.font = axisTitleFont;
    const axisTitleHeight = textBlockHeight(context, ACREAGE_AXIS_TITLE);
    context.font = tickFont;
    let tickWidth = 0;
    for (let index = 0; index <= scale.intervals; index += 1) {
      tickWidth = Math.max(
        tickWidth,
        context.measureText(acreageTickText(index * scale.step, scale.step)).width,
      );
    }
    // The rotated axis title, a gap and the right-aligned tick labels are
    // stacked horizontally so they cannot overlap at any tick-label width.
    const axisTitlePad = style?.axisTitlePad ?? 2;
    const margin = {
      left: Math.max(
        style?.leftMarginMinimum ?? 46,
        Math.ceil(
          axisTitlePad
            + axisTitleHeight
            + (style?.axisTitleGap ?? 6)
            + tickWidth
            + TICK_LABEL_OFFSET,
        ),
      ),
      right: style?.rightMargin ?? 12,
      top: style?.topMargin ?? 16,
      bottom: style?.bottomMargin ?? 36,
    };
    const plotWidth = Math.max(0, width - margin.left - margin.right);
    const plotHeight = Math.max(0, height - margin.top - margin.bottom);
    const start = Date.parse(state.rows[0].date);
    const end = Date.parse(state.rows.at(-1).date);
    return {
      axisTitleHeight,
      axisTitlePad,
      end,
      intervals: scale.intervals,
      margin,
      maximum: scale.maximum,
      plotHeight,
      plotWidth,
      start,
      step: scale.step,
      ticks: temporalTicks(state.rows, plotWidth, context),
      width,
      height,
      x(date) {
        return margin.left + ((Date.parse(date) - start) / Math.max(end - start, 1)) * plotWidth;
      },
      y(value) {
        return height - margin.bottom - (value / scale.maximum) * plotHeight;
      },
    };
  }

  function paintChartAxes(context, layout, style = null) {
    const { height, intervals, margin, plotHeight, plotWidth, step, ticks, width } = layout;
    const tickFont = style?.tickFont || tokenFont("chart-tick");
    const axisTitleFont = style?.axisTitleFont || tickFont;
    context.font = tickFont;
    context.textAlign = "right";
    for (let index = 0; index <= intervals; index += 1) {
      const y = height - margin.bottom - (index * plotHeight) / intervals;
      context.strokeStyle = index ? tokenColor("chart-grid") : tokenColor("chart-baseline");
      context.lineWidth = tokenNumber("chart-grid-width");
      context.beginPath();
      context.moveTo(margin.left, y);
      context.lineTo(width - margin.right, y);
      context.stroke();
      context.fillStyle = tokenColor("chart-labels");
      const value = index * step;
      context.fillText(
        acreageTickText(value, step),
        margin.left - TICK_LABEL_OFFSET,
        y + (style?.yTickBaselineOffset ?? 4),
      );
    }
    context.save();
    context.translate(
      layout.axisTitlePad + layout.axisTitleHeight / 2,
      margin.top + plotHeight / 2,
    );
    context.rotate(-Math.PI / 2);
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillStyle = tokenColor("chart-labels");
    context.font = axisTitleFont;
    context.fillText(ACREAGE_AXIS_TITLE, 0, 0);
    context.restore();

    context.font = tickFont;
    context.textAlign = "center";
    context.fillStyle = tokenColor("chart-labels");
    for (const year of ticks) {
      // A tick at the exclusive chart endpoint would otherwise be clipped.
      const halfLabel = context.measureText(String(year)).width / 2;
      const tickX = Math.min(
        Math.max(layout.x(`${year}-01-01`), halfLabel + 2),
        width - halfLabel - 2,
      );
      context.fillText(
        year,
        tickX,
        height - margin.bottom + (style?.xTickBaselineOffset ?? 16),
      );
    }
    context.font = axisTitleFont;
    context.fillText(
      "Calendar year",
      margin.left + plotWidth / 2,
      height - (style?.xAxisTitleBottomOffset ?? 5),
    );
  }

  function paintChartSeries(context, layout, state, style = null) {
    for (const group of state.groupsNow) {
      context.strokeStyle = seriesColor(group);
      context.lineWidth = style?.seriesLineWidth ?? tokenNumber("chart-series-width");
      context.beginPath();
      let drawing = false;
      for (let index = 0; index < state.rows.length; index += 1) {
        const row = state.rows[index];
        const value = chartValue(row, group);
        const x = layout.x(row.date);
        const previous = index ? chartValue(state.rows[index - 1], group) : null;
        if (value === null || value === undefined) {
          if (drawing && previous !== null && previous !== undefined) {
            context.lineTo(x, layout.y(previous));
          }
          drawing = false;
          continue;
        }
        if (!drawing || previous === null || previous === undefined) {
          context.moveTo(x, layout.y(value));
          drawing = true;
          continue;
        }
        context.lineTo(x, layout.y(previous));
        context.lineTo(x, layout.y(value));
      }
      context.stroke();
    }
  }

  function paintChartCursor(context, layout, state, inspectedDate) {
    context.save();
    context.strokeStyle = tokenColor("chart-cursor");
    context.lineWidth = tokenNumber("chart-cursor-width");
    context.setLineDash([4, 4]);
    context.beginPath();
    context.moveTo(layout.x(state.selectedDate), layout.margin.top);
    context.lineTo(layout.x(state.selectedDate), layout.height - layout.margin.bottom);
    context.stroke();
    context.setLineDash([]);
    if (inspectedDate) {
      const row = chartRowAt(inspectedDate);
      const x = layout.x(inspectedDate);
      context.strokeStyle = tokenColor("primary-text");
      context.beginPath();
      context.moveTo(x, layout.margin.top);
      context.lineTo(x, layout.height - layout.margin.bottom);
      context.stroke();
      for (const group of state.groupsNow) {
        const value = chartValue(row, group);
        if (value === null || value === undefined) continue;
        context.beginPath();
        context.arc(x, layout.y(value), tokenNumber("chart-marker-radius"), 0, 2 * Math.PI);
        context.fillStyle = seriesColor(group);
        context.fill();
        context.strokeStyle = tokenColor("chart-marker-outline");
        context.lineWidth = tokenNumber("chart-cursor-width");
        context.stroke();
      }
    }
    context.restore();
  }

  function paintSharedChart(inspectedDate = null, output = null) {
    const state = output?.state || chartState;
    if (!state?.rows.length) return;
    const canvas = output?.canvas || $("chart");
    const ratio = output?.dpr || (output?.canvas ? 1 : window.devicePixelRatio || 1);
    const width = output?.width || canvas.clientWidth;
    const height = output?.height || canvas.clientHeight;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    const context = canvas.getContext("2d");
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.fillStyle = tokenColor("chart-background");
    context.fillRect(0, 0, width, height);
    const style = output?.style || null;
    const layout = chartLayout(width, height, state, context, style);
    if (canvas === $("chart")) lastChartSize = { width, height };
    paintChartAxes(context, layout, style);
    if (state.rows.length > 1 && layout.plotWidth > 0 && layout.plotHeight > 0) {
      paintChartSeries(context, layout, state, style);
      if (output?.showCursor !== false) {
        paintChartCursor(context, layout, state, inspectedDate);
      }
    }
  }

  function inspectChartAt(date, heading) {
    updateChartReadout(date, heading);
    paintSharedChart(date);
  }

  function inspectChartPointer(event) {
    if (!chartState || chartState.rows.length < 2) return;
    const chart = $("chart");
    const layout = chartLayout(
      chart.clientWidth,
      chart.clientHeight,
      chartState,
      chart.getContext("2d"),
    );
    const x = Math.max(layout.margin.left, Math.min(layout.width - layout.margin.right, event.offsetX));
    const fraction = (x - layout.margin.left) / Math.max(layout.plotWidth, 1);
    const milliseconds = layout.start + fraction * (layout.end - layout.start);
    const date = new Date(Math.min(milliseconds, layout.end - 1)).toISOString().slice(0, 10);
    inspectChartAt(date, "Chart cursor");
  }

  function installChartKeyboardInspection() {
    $("chart").addEventListener("keydown", (event) => {
      if (!chartState || chartState.rows.length < 2) return;
      const rows = chartState.rows;
      const currentDate = $("chart").dataset.inspectionDate || chartState.selectedDate;
      const exclusiveEnd = rows.at(-1).date;
      const lastAvailableDate = new Date(Date.parse(exclusiveEnd) - 1)
        .toISOString()
        .slice(0, 10);
      let nextDate;
      if (event.key === "ArrowLeft") {
        nextDate =
          rows.filter((row) => row.date < currentDate && row.date < exclusiveEnd).at(-1)?.date ||
          rows[0].date;
      } else if (event.key === "ArrowRight") {
        nextDate =
          rows.find((row) => row.date > currentDate && row.date < exclusiveEnd)?.date ||
          (lastAvailableDate > currentDate ? lastAvailableDate : currentDate);
      } else if (event.key === "Home") nextDate = rows[0].date;
      else if (event.key === "End") nextDate = lastAvailableDate;
      else if (event.key === "Escape") {
        resetChartInspection();
        event.preventDefault();
        return;
      } else {
        return;
      }
      inspectChartAt(nextDate, "Keyboard inspection");
      event.preventDefault();
    });
    $("chart").addEventListener("pointerleave", retainChartInspection);
    $("chart").addEventListener("blur", retainChartInspection);
  }

  function featureDescription(element) {
    if (mode() === "region") return `Subregion ${element.region}`;
    if (mode() === "subbasin") {
      return zoneTitle(element.subbasin);
    }
    return `Element ${element.id}`;
  }

  function positionMapTooltip(event) {
    const element = hit(event.offsetX, event.offsetY);
    const tooltip = $("tooltip");
    if (!element) {
      tooltip.style.display = "none";
      return;
    }
    const key = featureId(element);
    const value = mapValues[key];
    const heading = document.createElement("strong");
    heading.textContent = featureDescription(element);
    const thematicValue = document.createElement("div");
    const category = $("metric").selectedOptions[0].textContent;
    const displayValue =
      value === null || value === undefined
        ? "No coverage"
        : `${value.toLocaleString(undefined, {
            maximumFractionDigits: 1,
          })} ${$("percent").checked ? "% of selected area" : "acres"}`;
    thematicValue.textContent = `${category}: ${displayValue}`;
    tooltip.replaceChildren(heading, thematicValue);
    tooltip.style.display = "block";
    const canvas = $("map");
    const x = event.offsetX + 12;
    const y = event.offsetY + 12;
    tooltip.style.left = `${Math.max(4, Math.min(x, canvas.clientWidth - tooltip.offsetWidth - 4))}px`;
    tooltip.style.top = `${Math.max(4, Math.min(y, canvas.clientHeight - tooltip.offsetHeight - 4))}px`;
  }

  function installMapInteractions() {
    let previousMode = mode();
    // Set the overlay before the mode-change handler redraws the map.
    $("mode").addEventListener("change", () => {
      const nextMode = mode();
      if (nextMode === previousMode) return;
      previousMode = nextMode;
      const overlay = nextMode === "subbasin" ? $("subbasinboundaries")
        : nextMode === "region" ? $("boundaries") : null;
      if (overlay && !overlay.disabled) overlay.checked = true;
    }, { capture: true });

    const canvas = $("map");
    const originalPointerMove = canvas.onpointermove;
    canvas.onpointermove = function onMapPointerMove(event) {
      originalPointerMove.call(this, event);
      positionMapTooltip(event);
    };
    canvas.addEventListener("pointerleave", () => {
      $("tooltip").style.display = "none";
      hovered = null;
      draw();
    });
    $("chart").onpointermove = inspectChartPointer;
    installChartKeyboardInspection();
    chartResizeObserver = new ResizeObserver(scheduleChartResize);
    chartResizeObserver.observe($("chart"));
    window.addEventListener("resize", scheduleChartResize);
  }

  function scheduleChartResize() {
    if (!chartState || $("chartwrap").hidden) return;
    const chart = $("chart");
    const size = { width: chart.clientWidth, height: chart.clientHeight };
    if (size.width === lastChartSize.width && size.height === lastChartSize.height) return;
    const state = chart.dataset.inspectionState || "map";
    const date = chart.dataset.inspectionDate || chartState.selectedDate;
    paintSharedChart(state === "map" ? null : date);
    if (state === "active") showChartTip(date);
    else hideChartTip();
  }

  function setBoxToolHint() {
    const hint = $("toolhint");
    hint.hidden = !boxZoom && !boxSelect;
    hint.textContent = boxSelect
      ? "Select elements: drag a box. Hold Shift to add. Escape cancels."
      : "Zoom window: drag a box to zoom. Escape cancels.";
    $("boxzoom").setAttribute("aria-pressed", String(boxZoom));
    $("boxselect").setAttribute("aria-pressed", String(boxSelect));
    $("map").classList.toggle("boxzoom", boxZoom || boxSelect);
  }

  window.chartReadout = updateChartReadout;
  window.chartSeriesDisplayName = chartSeriesDisplayName;
  window.paintChart = paintSharedChart;
  window.niceAcreageScale = niceAcreageScale;
  window.chartAxisLayout = chartLayout;
  window.hoverChart = inspectChartPointer;
  window.updateGoToOptions = updateGeographicOptions;
  window.drawL43Boundaries = drawL43Boundaries;
  window.initSubbasinReference = () => {
    $("subbasinreference").hidden = true;
  };
  window.refreshSelectionContext = updateSelectionContext;
  window.syncBoxTools = setBoxToolHint;
  window.initGeometry = function initializeGeometryWithBoundaryLayers(...args) {
    const result = original.initGeometry.apply(this, args);
    collectBoundaryLayers();
    draw();
    return result;
  };
  window.renderDetail = function renderDetailWithCompactState(...args) {
    const result = original.renderDetail.apply(this, args);
    updatePanelVisibility();
    if (chartState) sortMapDateTable();
    return result;
  };
  window.clearSelection = function clearSelectionAndPanel(...args) {
    const result = original.clearSelection.apply(this, args);
    $("chart").dataset.inspectionDate = "";
    $("chart").dataset.inspectionState = "map";
    updatePanelVisibility();
    return result;
  };
  window.init = async function initializeL43Viewer(...args) {
    await original.init.apply(this, args);
    installMapInteractions();
    updatePanelVisibility();
  };

  initializePanelBehavior();
})();
