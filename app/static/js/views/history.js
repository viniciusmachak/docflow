import { api } from "../api.js";
import { emptyState, formatDate, h, icon, templateTitle, toast } from "../ui.js";
import { errorState } from "./documents.js";

export async function renderHistory(view) {
  const card = h("div", { class: "card" }, h("div", { class: "state" }, "Carregando…"));
  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, "Histórico"),
        h("p", {}, "Todos os documentos gerados, por você ou pelos agentes."),
      ),
      h("a", { class: "btn", href: "#/gerar" }, "Gerar documento"),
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
    card.replaceChildren(emptyState(
      icon("printer", 64),
      "Nenhum documento gerado",
      "Os documentos que você ou os agentes gerarem aparecerão aqui.",
    ));
    return;
  }

  const rows = generated.map((item) => {
    const filename = `${item.template_name}.${item.format}`;
    const path = `/documents/generated/${item.id}/download`;
    return h("tr", {},
      h("td", { class: "filename" }, templateTitle(item.template_name)),
      h("td", {}, h("span", { class: "badge badge-neutral" }, item.format.toUpperCase())),
      h("td", {}, item.source === "agent"
        ? h("a", { href: `#/agentes/${item.agent_task_id}` }, "Agente")
        : "Manual"),
      h("td", { class: "small muted" }, formatDate(item.created_at)),
      h("td", {}, h("div", { class: "actions" },
        item.format === "pdf" && h("button", {
          class: "btn btn-secondary btn-sm", type: "button",
          onClick: () => api.openFile(`${path}?inline=true`, filename, { inline: true })
            .catch((e) => toast(e.message, "error")),
        }, "Visualizar"),
        h("button", {
          class: "btn btn-sm", type: "button",
          onClick: () => api.openFile(path, filename).catch((e) => toast(e.message, "error")),
        }, "Baixar"),
      )),
    );
  });

  card.replaceChildren(h("div", { class: "table-wrap" },
    h("table", {},
      h("thead", {}, h("tr", {},
        h("th", {}, "Modelo"), h("th", {}, "Formato"), h("th", {}, "Origem"),
        h("th", {}, "Gerado em"), h("th", { "aria-label": "Ações" }),
      )),
      h("tbody", {}, rows),
    ),
  ));
}
