(() => {
  "use strict";

  const state = {
    models: [],
    query: "",
  };

  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function formatPrice(value) {
    if (typeof value !== "number" || !Number.isFinite(value)) return "See site";
    let digits = 2;
    if (value < 0.1) digits = 4;
    else if (value < 1) digits = 3;
    const formatted = value.toFixed(digits).replace(/\.?0+$/, "");
    return `$${formatted}`;
  }

  function rateLabel(tier) {
    if (!tier) return "";
    return (
      {
        off_peak: "off-peak base",
        "0_272k": "≤272K context base",
        "272k_plus": ">272K context base",
        standard: "standard base",
      }[tier] || `${tier} base`
    );
  }

  function formatDate(iso) {
    if (!iso) return "—";
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return iso.slice(0, 10);
    return date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    });
  }

  function matchesQuery(model, query) {
    if (!query) return true;
    const haystack = [
      model.name,
      model.vendor,
      ...(model.tags || []),
      ...(model.groups || []),
    ]
      .join(" ")
      .toLowerCase();
    return query
      .toLowerCase()
      .split(/\s+/)
      .filter(Boolean)
      .every((term) => haystack.includes(term));
  }

  function makePriceCell(model, key) {
    const cell = el("td", "num");
    const value = model[key];
    const wrapper = el("div");
    wrapper.append(el("span", "price", formatPrice(value)));
    if (model.rate_tier && typeof value === "number") {
      wrapper.append(el("span", "price-note", rateLabel(model.rate_tier)));
    } else if (typeof value !== "number") {
      wrapper.append(el("span", "price-note", "catalog has no base coefficient"));
    }
    cell.append(wrapper);
    return cell;
  }

  function renderRows() {
    const tbody = document.getElementById("priceRows");
    if (!tbody) return;
    tbody.replaceChildren();
    const query = state.query.trim();
    const rows = state.models.filter((model) => matchesQuery(model, query));

    if (!rows.length) {
      const row = el("tr");
      const cell = el("td", "empty-cell", `No models match “${query}”. Try another term.`);
      cell.colSpan = 5;
      row.append(cell);
      tbody.append(row);
    } else {
      const fragment = document.createDocumentFragment();
      rows.forEach((model) => {
        const row = el("tr");

        const modelCell = el("td");
        const link = el("a", "model-link", model.name);
        link.href = model.market_url;
        link.target = "_blank";
        link.rel = "noopener";
        link.title = `Open ${model.name} on the official model market`;
        modelCell.append(link);
        if (model.tags && model.tags.length) {
          const tags = el("div", "model-tags");
          model.tags.slice(0, 4).forEach((tag) => tags.append(el("span", "", tag)));
          modelCell.append(tags);
        }
        row.append(modelCell);

        row.append(el("td", "vendor-cell", model.vendor || "Other"));
        row.append(makePriceCell(model, "base_input_per_million"));
        row.append(makePriceCell(model, "base_output_per_million"));

        const routesCell = el("td", "routes");
        const count = (model.groups || []).length;
        const pill = el("span", "route-pill", String(count));
        pill.title = (model.groups || []).join(" · ");
        pill.setAttribute(
          "aria-label",
          `${count} route group${count === 1 ? "" : "s"}: ${(model.groups || []).join(", ")}`,
        );
        routesCell.append(pill);
        row.append(routesCell);

        fragment.append(row);
      });
      tbody.append(fragment);
    }

    const countNode = document.getElementById("resultCount");
    if (countNode) {
      countNode.textContent = query
        ? `Showing ${rows.length} of ${state.models.length} models`
        : `Showing ${state.models.length} listed models`;
    }
  }

  function updateSnapshot(snapshot) {
    const stats = snapshot.stats || {};
    document.querySelectorAll("[data-stat]").forEach((node) => {
      const key = node.getAttribute("data-stat");
      if (key && stats[key] !== undefined) node.textContent = String(stats[key]);
    });
    const heroCount = document.getElementById("heroModelCount");
    if (heroCount && stats.models) heroCount.textContent = String(stats.models);

    const prettyDate = formatDate(snapshot.fetched_at);
    ["snapshotDate", "snapshotStamp", "footerStamp"].forEach((id) => {
      const node = document.getElementById(id);
      if (node) node.textContent = prettyDate;
    });
    const search = document.getElementById("modelSearch");
    if (search && stats.models) search.placeholder = `Filter ${stats.models} models…`;
  }

  async function boot() {
    const search = document.getElementById("modelSearch");
    if (search) {
      search.addEventListener("input", () => {
        state.query = search.value;
        renderRows();
      });
    }

    try {
      const response = await fetch("./prices.json", { cache: "no-store" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const snapshot = await response.json();
      if (!Array.isArray(snapshot.models)) throw new Error("Missing models array");
      state.models = snapshot.models;
      updateSnapshot(snapshot);
      renderRows();
    } catch (error) {
      const tbody = document.getElementById("priceRows");
      if (tbody) {
        tbody.replaceChildren();
        const row = el("tr");
        const cell = el("td", "empty-cell");
        cell.colSpan = 5;
        cell.append(document.createTextNode("The snapshot could not load. "));
        const link = el("a", "model-link", "Open the live model market ↗");
        link.href =
          "https://ai-apibridge.org/pricing?utm_source=devkit&utm_medium=github_pages&utm_campaign=price_fallback";
        link.target = "_blank";
        link.rel = "noopener";
        cell.append(link);
        row.append(cell);
        tbody.append(row);
      }
      console.error("Price snapshot failed to load:", error);
    }
  }

  async function copyText(text, button) {
    if (!text) return;
    const original = button.textContent;
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select & copy";
    }
    window.setTimeout(() => {
      button.textContent = original;
    }, 1600);
  }

  document.addEventListener("DOMContentLoaded", () => {
    const snippet = document.getElementById("snippet");
    const copySnippet = document.getElementById("copySnippet");
    if (snippet && copySnippet) {
      copySnippet.addEventListener("click", () => {
        copyText(snippet.innerText, copySnippet);
      });
    }
    document.querySelectorAll("[data-copy-target]").forEach((button) => {
      button.addEventListener("click", () => {
        const target = document.getElementById(button.getAttribute("data-copy-target"));
        if (target) copyText(target.innerText, button);
      });
    });
    boot();
  });
})();
