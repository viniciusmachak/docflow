import { api } from "../api.js";
import { LANGUAGES, t } from "../i18n.js";
import {
  emptyState, errorState, formatDate, h, icon, listFilters, styleName, templateTitle,
  templateVisual, toast, unique,
} from "../ui.js";

export async function renderHistory(view) {
  const card = h("div", { class: "card" }, h("div", { class: "state" }, t("common.loading")));
  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, t("history.title")),
        h("p", {}, t("history.subtitle")),
      ),
      h("a", { class: "btn", href: "#/gerar" }, t("generate.submit")),
    ),
    card,
  );

  let generated;
  try {
    generated = await api.listGenerated();
  } catch (error) {
    card.replaceChildren(errorState(error));
    return;
  }

  if (!generated.length) {
    card.replaceChildren(emptyState(icon("printer", 64), t("history.emptyTitle"), t("history.emptyText")));
    return;
  }

  const tableArea = h("div", {});
  const filters = listFilters({
    searchPlaceholder: t("filters.search"),
    selects: [
      { key: "template", all: t("history.allTemplates"),
        options: unique(generated.map((g) => g.template_name)).map((name) => [name, templateTitle(name)]) },
      { key: "source", all: t("history.allSources"),
        options: unique(generated.map((g) => g.source)).map((s) => [s, t(s === "agent" ? "history.agent" : "history.manual")]) },
    ],
    onChange: (state) => {
      const visible = generated.filter((item) =>
        templateTitle(item.template_name).toLowerCase().includes(state.query)
        && (!state.template || item.template_name === state.template)
        && (!state.source || item.source === state.source));
      filters.setCount(visible.length, generated.length);
      tableArea.replaceChildren(visible.length
        ? historyTable(visible)
        : h("p", { class: "state" }, t("filters.noResults")));
    },
  });
  card.replaceChildren(filters.element, tableArea);
  filters.apply();
}

function historyTable(items) {
  const rows = items.map((item) => {
    const filename = `${item.template_name}.${item.format}`;
    const path = `/documents/generated/${item.id}/download`;
    return h("tr", {},
      h("td", {}, h("div", { class: "cell-with-icon" },
        templateVisual(item.template_name, 28),
        h("span", { class: "filename" }, templateTitle(item.template_name)))),
      h("td", {}, item.language ? LANGUAGES[item.language] || item.language : t("common.none")),
      h("td", {}, styleName(item.style)),
      h("td", {}, h("span", { class: "badge badge-neutral" }, item.format.toUpperCase())),
      h("td", {}, item.source === "agent"
        ? h("a", { href: `#/agentes/${item.agent_task_id}` }, t("history.agent"))
        : t("history.manual")),
      h("td", { class: "small muted" }, formatDate(item.created_at)),
      h("td", {}, h("div", { class: "actions" },
        item.format === "pdf" && h("button", {
          class: "btn btn-secondary btn-sm", type: "button",
          onClick: () => api.openFile(`${path}?inline=true`, filename, { inline: true })
            .catch((e) => toast(e.message, "error")),
        }, t("common.preview")),
        h("button", {
          class: "btn btn-sm", type: "button",
          onClick: () => api.openFile(path, filename).catch((e) => toast(e.message, "error")),
        }, t("common.download")),
      )),
    );
  });

  return h("div", { class: "table-wrap" },
    h("table", {},
      h("thead", {}, h("tr", {},
        h("th", {}, t("history.colTemplate")), h("th", {}, t("history.colLanguage")),
        h("th", {}, t("history.colStyle")), h("th", {}, t("history.colFormat")),
        h("th", {}, t("history.colSource")), h("th", {}, t("history.colGenerated")),
        h("th", { "aria-label": t("common.actions") }),
      )),
      h("tbody", {}, rows),
    ),
  );
}
