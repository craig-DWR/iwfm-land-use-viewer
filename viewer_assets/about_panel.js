(() => {
  const toggle = document.getElementById("about-toggle");
  const panel = document.getElementById("about-panel");
  const error = document.getElementById("about-error");
  let loading = false;
  let loaded = false;

  if (!toggle || !panel || !error) {
    throw new Error("The shared viewer template is missing its About panel elements");
  }

  const setText = (id, value) => {
    const element = document.getElementById(id);
    if (!element) throw new Error(`The shared viewer template is missing #${id}`);
    element.textContent = value || "Not recorded";
  };

  // Header fields stay empty, rather than showing a placeholder, when nothing is declared.
  const setHeaderText = (id, value) => {
    const element = document.getElementById(id);
    if (!element) throw new Error(`The shared viewer template is missing #${id}`);
    element.textContent = value || "";
  };

  function showSourceCoverage(dates) {
    const list = document.getElementById("about-source-coverage");
    if (!list) throw new Error("The shared viewer template is missing source coverage details");
    list.replaceChildren();
    for (const [source, endpoints] of Object.entries(dates || {})) {
      const item = document.createElement("li");
      item.textContent = endpoints.length
        ? `${source}: ${endpoints[0]} through ${endpoints.at(-1)}`
        : `${source}: no normalized endpoints recorded`;
      list.append(item);
    }
    if (!list.childElementCount) {
      const item = document.createElement("li");
      item.textContent = "No source endpoint coverage recorded";
      list.append(item);
    }
  }

  function showSnapshotSourceCoverage(sourceEndpoints) {
    const list = document.getElementById("about-snapshot-source-coverage");
    if (!list) throw new Error("The shared viewer template is missing snapshot coverage details");
    list.replaceChildren();
    for (const [source, endpoints] of Object.entries(sourceEndpoints || {})) {
      const item = document.createElement("li");
      item.textContent = endpoints.length
        ? `${source}: ${endpoints[0]} through ${endpoints.at(-1)} (${endpoints.length} endpoints)`
        : `${source}: no normalized endpoints recorded`;
      list.append(item);
    }
    if (!list.childElementCount) {
      const item = document.createElement("li");
      item.textContent = "No separate snapshot endpoint metadata; see the source list above";
      list.append(item);
    }
  }

  function exportCoverageLabel(coverage, manifest) {
    const start =
      coverage?.effective?.chart_start || `${manifest.start_year}-01-01`;
    const end = coverage?.effective?.chart_end_exclusive;
    if (!coverage?.effective) return `From ${start}; all retained source intervals`;
    if (!end) return `From ${start}; independent source tails retained`;
    const lastIncluded = new Date(Date.parse(`${end}T00:00:00Z`) - 86400000)
      .toISOString()
      .slice(0, 10);
    return `${start} through ${lastIncluded} (end exclusive ${end})`;
  }

  async function loadAboutDetails() {
    if (loaded || loading) return;
    loading = true;
    toggle.setAttribute("aria-busy", "true");
    error.hidden = true;
    try {
      if (typeof window.api !== "function") {
        throw new Error("Viewer data API is not available");
      }
      const manifest = await window.api("/api/manifest");
      const dataset = manifest.dataset || {};
      const modelTitle = dataset.model || manifest.model_configuration?.model_title;
      if (modelTitle) {
        setText(
          "viewer-title",
          dataset.model ? `${dataset.model} land use inputs` : modelTitle
        );
        document.title = `${modelTitle} land use viewer`;
      }
      // The model already appears in the title and the dataset ID is shown in About.
      setHeaderText("dataset-summary", dataset.version_label);
      setHeaderText("dataset-status", dataset.status);
      setText("about-model", dataset.model);
      setText("about-dataset-id", dataset.dataset_id);
      setText("about-version-label", dataset.version_label);
      setText(
        "about-dataset-schema",
        dataset.version === undefined ? null : `Version ${dataset.version}`
      );
      setText("about-status", dataset.status);
      setText("about-status-note", dataset.status_note);
      const qualification = dataset.geographic_qualification;
      const geographicSection = document.getElementById("about-geographic-qualification");
      const geographicText = document.getElementById("about-geographic-text");
      if (!geographicSection || !geographicText) {
        throw new Error("The shared viewer template is missing geographic interpretation details");
      }
      geographicText.textContent = qualification?.about || "";
      geographicSection.hidden = !qualification?.about;
      setText(
        "about-project-schema",
        manifest.project_schema_version === undefined
          ? null
          : `Version ${manifest.project_schema_version}`
      );
      setText(
        "about-map-coverage",
        Number.isInteger(manifest.start_year) && Number.isInteger(manifest.last_year)
          ? `${manifest.start_year}–${manifest.last_year}`
          : null
      );
      const snapshotCoverage = manifest.snapshot_coverage || {};
      const snapshotMapYears = snapshotCoverage.map_display_years;
      setText(
        "about-snapshot-map-coverage",
        snapshotMapYears && Number.isInteger(snapshotMapYears.start_year)
          ? `${snapshotMapYears.start_year}–${snapshotMapYears.end_year}`
          : `${manifest.start_year}–${manifest.last_year}`
      );
      setText(
        "about-export-coverage",
        exportCoverageLabel(manifest.export_coverage, manifest)
      );
      const reader = manifest.input_reader || {};
      setText(
        "about-reader",
        reader.name && reader.version ? `${reader.name} ${reader.version}` : null
      );
      const software = manifest.viewer_software || {};
      setText(
        "about-software",
        software.name
          ? `${software.name}${software.version ? ` ${software.version}` : ""}`
          : null
      );
      const provenance = manifest.portable_provenance || {};
      const revisionLabel = revision => {
        if (revision?.status !== "available" || !revision.revision) return "Unavailable";
        const workingTree = revision.dirty === true
          ? "modified working tree"
          : revision.dirty === false
            ? "clean working tree"
            : "working-tree state unavailable";
        return `${revision.revision} (${workingTree})`;
      };
      setText("about-revision", revisionLabel(provenance.build_revision));
      setText("about-export-revision", revisionLabel(provenance.export_revision));
      setText("about-serving-revision", revisionLabel(provenance.serving_revision));
      setText(
        "about-provenance",
        provenance.snapshot_build_provenance === "available"
          ? "Available and matched to this snapshot; original inputs were not reverified"
          : "Unavailable; original inputs were not reverified"
      );
      const presentation = manifest.viewer_presentation || {};
      setText(
        "about-interface",
        presentation.interface_standard_version
          ? `Version ${presentation.interface_standard_version}`
          : null
      );
      setText(
        "about-token-schema",
        presentation.design_token_schema_version
          ? `Version ${presentation.design_token_schema_version}`
          : null
      );
      setText(
        "about-token-asset",
        presentation.design_tokens_sha256
          ? `${presentation.source || "unspecified"} · SHA-256 ` +
              presentation.design_tokens_sha256.slice(0, 12)
          : null
      );
      showSourceCoverage(manifest.dates);
      showSnapshotSourceCoverage(snapshotCoverage.source_endpoints);
      loaded = true;
    } catch (loadError) {
      setHeaderText("dataset-summary", "Dataset details unavailable");
      error.textContent = `Unable to load viewer details: ${loadError.message}`;
      error.hidden = false;
    } finally {
      loading = false;
      toggle.removeAttribute("aria-busy");
    }
  }

  toggle.addEventListener("click", async () => {
    const expanded = toggle.getAttribute("aria-expanded") === "true";
    toggle.setAttribute("aria-expanded", String(!expanded));
    panel.hidden = expanded;
    if (!expanded) await loadAboutDetails();
  });

  document.addEventListener(
    "pointerdown",
    (event) => {
      if (panel.hidden || panel.contains(event.target) || toggle.contains(event.target)) return;
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
    },
    true,
  );

  document.addEventListener("DOMContentLoaded", () => loadAboutDetails(), { once: true });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
      toggle.focus();
    }
  });
})();
