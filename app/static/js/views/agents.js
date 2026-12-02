import { api } from "../api.js";
import {
  documentTypeLabel, emptyState, fieldLabel, formatDate, h, icon, illustration, statusBadge,
  templateTitle, toast, withBusy,
} from "../ui.js";
import { errorState } from "./documents.js";
import { generatedResult } from "./generate.js";

const ACTIVE = new Set(["pending", "running"]);
const POLL_MS = 2000;

const TOOL_LABELS = {
  get_document_info: "Consultou o documento",
  extract_document: "Extraiu os dados do documento",
  list_templates: "Consultou os modelos disponíveis",
  validate_template_data: "Validou os dados do modelo",
  generate_document: "Solicitou a geração do documento",
};

// ---------- List + new task ----------

export async function renderAgents(view) {
  const listCard = h("div", { class: "card" }, h("div", { class: "state" }, "Carregando…"));
  const newTaskCard = h("div", { class: "card" });

  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, "Agentes"),
        h("p", {}, "Descreva o que precisa. O agente lê os documentos, prepara o resultado e pede sua aprovação antes de gerar qualquer arquivo."),
      ),
    ),
    newTaskCard,
    h("h2", {}, "Tarefas"),
    listCard,
  );

  try {
    newTaskCard.append(...newTaskForm(await api.listDocuments()));
  } catch (error) {
    newTaskCard.replaceChildren(errorState(error));
  }

  let timer = null;
  async function refresh() {
    if (location.hash !== "#/agentes") return;
    const active = await loadTasks(listCard);
    timer = active ? setTimeout(refresh, POLL_MS * 1.5) : null;
  }
  await refresh();
  return () => clearTimeout(timer);
}

function newTaskForm(documents) {
  const request = h("textarea", {
    id: "agent-request", rows: 3, maxLength: 4000,
    placeholder: "Ex.: Gere um relatório financeiro desta nota fiscal para a empresa Acme.",
  });
  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const checkboxes = documents.map((doc) => ({
    id: doc.id,
    input: h("input", { type: "checkbox", value: doc.id }),
    doc,
  }));
  const submit = h("button", { class: "btn", type: "submit" }, "Iniciar tarefa");

  const documentList = documents.length
    ? h("div", { class: "form-grid" }, checkboxes.map(({ input, doc }) =>
      h("label", { class: "checkbox" }, input,
        h("span", {}, doc.original_filename,
          doc.document_type && h("span", { class: "muted small" }, ` · ${documentTypeLabel(doc.document_type)}`)))))
    : h("p", { class: "muted small" }, "Nenhum documento enviado. ",
      h("a", { href: "#/documentos" }, "Envie documentos"), " para o agente poder usá-los.");

  return [
    h("div", { class: "card-header" },
      illustration("workflow", 44),
      h("h2", {}, "Nova tarefa"),
    ),
    h("form", {
      novalidate: true,
      onSubmit: async (event) => {
        event.preventDefault();
        errorBox.hidden = true;
        const text = request.value.trim();
        if (text.length < 3) {
          errorBox.textContent = "Descreva a tarefa.";
          errorBox.hidden = false;
          return;
        }
        const ids = checkboxes.filter((c) => c.input.checked).map((c) => c.id);
        await withBusy(submit, "Iniciando…", async () => {
          try {
            const task = await api.executeAgent(text, ids);
            location.hash = `#/agentes/${task.id}`;
          } catch (error) {
            errorBox.textContent = error.message;
            errorBox.hidden = false;
          }
        });
      },
    },
      errorBox,
      h("div", { class: "field" }, h("label", { for: "agent-request" }, "O que o agente deve fazer?"), request),
      h("div", { class: "field" }, h("label", {}, "Documentos que o agente pode usar"), documentList),
      submit,
    ),
  ];
}

/** Render the task list. Returns true when some task is still running. */
async function loadTasks(card) {
  let tasks;
  try {
    tasks = await api.listTasks();
  } catch (error) {
    card.replaceChildren(errorState(error));
    return false;
  }

  if (!tasks.length) {
    card.replaceChildren(emptyState(
      icon("process", 56),
      "Nenhuma tarefa ainda",
      "Crie uma tarefa acima para automatizar um fluxo de documentos.",
    ));
    return false;
  }

  card.replaceChildren(h("div", { class: "table-wrap" },
    h("table", {},
      h("thead", {}, h("tr", {},
        h("th", {}, "Pedido"), h("th", {}, "Status"), h("th", {}, "Criada em"))),
      h("tbody", {}, tasks.map((task) => h("tr", {},
        h("td", {}, h("a", { class: "filename", href: `#/agentes/${task.id}` }, truncate(task.request, 110))),
        h("td", {}, statusBadge(task.status)),
        h("td", { class: "small muted" }, formatDate(task.created_at)),
      ))),
    ),
  ));
  return tasks.some((task) => ACTIVE.has(task.status));
}

// ---------- Task detail ----------

export async function renderAgentTask(view, id) {
  let timer = null;
  const stillHere = () => location.hash === `#/agentes/${id}`;

  async function load() {
    let task;
    try {
      task = await api.getTask(id);
    } catch (error) {
      if (stillHere()) view.replaceChildren(backLink(), errorState(error));
      return;
    }
    if (!stillHere()) return; // user navigated away while the request was in flight
    view.replaceChildren(...taskView(task, load));
    if (ACTIVE.has(task.status)) timer = setTimeout(load, POLL_MS);
  }

  await load();
  return () => clearTimeout(timer);
}

function backLink() {
  return h("a", { class: "back", href: "#/agentes" }, "← Agentes");
}

function taskView(task, reload) {
  return [
    backLink(),
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, "Tarefa do agente"),
        h("p", {}, formatDate(task.created_at), " ", statusBadge(task.status)),
      ),
    ),
    h("div", { class: "card" }, h("h3", {}, "Pedido"), h("p", { style: "margin: 0" }, task.request)),
    statusPanel(task, reload),
    h("div", { class: "card" },
      h("h2", {}, "Etapas executadas"),
      task.steps.length
        ? h("ol", { class: "timeline" }, task.steps.map(stepItem))
        : h("p", { class: "muted" }, ACTIVE.has(task.status) ? "Aguardando a primeira etapa…" : "Nenhuma etapa registrada."),
    ),
  ];
}

function statusPanel(task, reload) {
  switch (task.status) {
    case "pending":
    case "running":
      return h("div", { class: "result-banner neutral" },
        h("span", { style: "color: var(--accent)" }, icon("process", 40, "spin")),
        h("div", {}, h("strong", {}, "O agente está trabalhando…"),
          h("p", { class: "small" }, "Esta página atualiza sozinha.")));
    case "awaiting_approval":
      return approvalPanel(task, reload);
    case "completed":
      if (task.result?.generated_document_id) {
        return generatedResult({
          id: task.result.generated_document_id,
          format: task.result.format,
          template_name: task.pending_action?.arguments?.template_name
            || lastGenerationTemplate(task) || "documento",
        });
      }
      return h("div", { class: "result-banner success" },
        illustration("approved", 44),
        h("div", {}, h("strong", {}, "Concluído"),
          task.result?.summary && h("p", {}, task.result.summary)));
    case "rejected":
      return h("div", { class: "result-banner neutral" },
        h("div", {}, h("strong", {}, "Rejeitado — nenhum documento foi gerado."),
          task.reviewer_comment && h("p", { class: "small" }, `Comentário: ${task.reviewer_comment}`)));
    case "failed":
      return h("div", { class: "result-banner danger" },
        icon("server-down", 40),
        h("div", {}, h("strong", {}, "A tarefa falhou"),
          h("p", { class: "small" }, task.error || "Erro desconhecido.")));
    default:
      return null;
  }
}

function lastGenerationTemplate(task) {
  const step = [...task.steps].reverse().find((s) => s.tool === "generate_document");
  return step?.arguments?.template_name;
}

function approvalPanel(task, reload) {
  const { template_name: templateName, data = {}, output_format: format = "pdf" } =
    task.pending_action?.arguments || {};
  const comment = h("textarea", { id: "review-comment", rows: 2, maxLength: 2000, placeholder: "Opcional" });
  const approve = h("button", { class: "btn btn-success", type: "button" }, "Aprovar e gerar");
  const reject = h("button", { class: "btn btn-danger", type: "button" }, "Rejeitar");

  async function decide(approved, button) {
    await withBusy(button, approved ? "Gerando…" : "Rejeitando…", async () => {
      try {
        await api.reviewTask(task.id, approved, comment.value.trim() || null);
        toast(approved ? "Aprovado. Documento gerado." : "Tarefa rejeitada.", "success");
      } catch (error) {
        toast(error.message, "error");
      }
    });
    reload();
  }
  approve.addEventListener("click", () => decide(true, approve));
  reject.addEventListener("click", () => decide(false, reject));

  const rows = Object.entries(data).map(([key, value]) => h("tr", {},
    h("th", { style: "width: 35%; text-transform: none; letter-spacing: 0" }, fieldLabel(key)),
    h("td", {}, valueView(value)),
  ));

  return h("div", { class: "approval" },
    h("div", { class: "approval-header" },
      icon("waiting", 48),
      h("div", {},
        h("h2", { style: "margin: 0" }, "Sua aprovação é necessária"),
        h("p", { class: "small", style: "margin: 0" },
          `O agente quer gerar: ${templateTitle(templateName)} (${String(format).toUpperCase()}). Revise os dados antes de aprovar.`),
      ),
    ),
    h("div", { class: "card", style: "margin-bottom: 1rem" }, h("table", {}, h("tbody", {}, rows))),
    h("div", { class: "field" }, h("label", { for: "review-comment" }, "Comentário"), comment),
    h("div", { class: "actions", style: "justify-content: flex-start" }, approve, reject),
  );
}

/** Show a list of objects (e.g. invoice items) as a small table; other objects as JSON. */
function valueView(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value !== "object") return String(value);
  const isRecordList = Array.isArray(value) && value.length && value.every((v) => v && typeof v === "object");
  if (!isRecordList) return h("pre", {}, JSON.stringify(value, null, 2));
  const columns = [...new Set(value.flatMap(Object.keys))];
  return h("table", { class: "mini-table" },
    h("thead", {}, h("tr", {}, columns.map((c) => h("th", {}, fieldLabel(c))))),
    h("tbody", {}, value.map((row) => h("tr", {}, columns.map((c) => h("td", {}, row[c] ?? "—"))))),
  );
}

function stepItem(step) {
  const failed = Boolean(step.result?.error);
  const waiting = step.result?.status === "awaiting_approval";
  return h("li", { class: failed ? "error" : waiting ? "waiting" : "" },
    h("div", { class: "step-title" }, TOOL_LABELS[step.tool] || step.tool),
    h("div", { class: "small muted" }, formatDate(step.at),
      failed ? ` · erro: ${step.result.error}` : waiting ? " · aguardando aprovação" : ""),
    h("details", {},
      h("summary", {}, "Detalhes"),
      h("pre", {}, JSON.stringify({ argumentos: step.arguments, resultado: step.result }, null, 2)),
    ),
  );
}

function truncate(text, max) {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}
