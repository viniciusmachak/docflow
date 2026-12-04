import { api } from "../api.js";
import { LANGUAGES, has, t } from "../i18n.js";
import {
  confirmDialog, documentTypeLabel, emptyState, errorState, fieldLabel, formatDate, h, icon,
  illustration, loader, skeleton, statusBadge, styleName, templateTitle, toast, withBusy,
} from "../ui.js";
import { generatedResult } from "./generate.js";

const ACTIVE = new Set(["pending", "running"]);
const POLL_MS = 2000;

const errorText = (code, fallback) =>
  code && has(`errors.${code}`) ? t(`errors.${code}`) : fallback || t("errors.generic");

// ---------- List + new task ----------

export async function renderAgents(view) {
  const listCard = h("div", { class: "card" }, skeleton());
  const newTaskCard = h("div", { class: "card" });

  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, t("agents.title")),
        h("p", {}, t("agents.subtitle")),
      ),
    ),
    newTaskCard,
    h("h2", {}, t("agents.tasks")),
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
    id: "agent-request", rows: 3, maxLength: 4000, placeholder: t("agents.requestPlaceholder"),
  });
  const requestError = h("div", { class: "field-error", id: "agent-request-error", hidden: true });
  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const checkboxes = documents.map((doc) => ({
    id: doc.id,
    input: h("input", { type: "checkbox", value: doc.id }),
    doc,
  }));
  const submit = h("button", { class: "btn", type: "submit" }, t("agents.start"));

  const documentList = documents.length
    ? h("div", { class: "form-grid" }, checkboxes.map(({ input, doc }) =>
      h("label", { class: "checkbox" }, input,
        h("span", {}, doc.original_filename,
          doc.document_type && h("span", { class: "muted small" }, ` · ${documentTypeLabel(doc.document_type)}`)))))
    : h("p", { class: "muted small" }, t("agents.noDocuments"),
      h("a", { href: "#/documentos" }, t("agents.uploadFirst")), t("agents.noDocumentsTail"));

  const setRequestError = (message) => {
    requestError.textContent = message || "";
    requestError.hidden = !message;
    request.classList.toggle("invalid", Boolean(message));
    if (message) request.setAttribute("aria-describedby", "agent-request-error");
    else request.removeAttribute("aria-describedby");
  };
  request.addEventListener("input", () => setRequestError(""));

  return [
    h("div", { class: "card-header" }, illustration("workflow", 44), h("h2", {}, t("agents.newTask"))),
    h("form", {
      novalidate: true,
      onSubmit: async (event) => {
        event.preventDefault();
        errorBox.hidden = true;
        const text = request.value.trim();
        if (text.length < 3) {
          setRequestError(t("agents.requestMissing"));
          request.focus();
          return;
        }
        const ids = checkboxes.filter((c) => c.input.checked).map((c) => c.id);
        await withBusy(submit, t("agents.starting"), async () => {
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
      h("div", { class: "field" },
        h("label", { for: "agent-request", class: "required" }, t("agents.request")), request, requestError),
      h("div", { class: "field" }, h("label", {}, t("agents.documents")), documentList),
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
    card.replaceChildren(emptyState(icon("process", 56), t("agents.emptyTitle"), t("agents.emptyText")));
    return false;
  }

  card.replaceChildren(h("div", { class: "table-wrap" },
    h("table", {},
      h("thead", {}, h("tr", {},
        h("th", {}, t("agents.colRequest")), h("th", {}, t("agents.colStatus")),
        h("th", {}, t("agents.colCreated")), h("th", { "aria-label": t("common.actions") }))),
      h("tbody", {}, tasks.map((task) => h("tr", {},
        h("td", {}, h("a", { class: "filename", href: `#/agentes/${task.id}` }, truncate(task.request, 110))),
        h("td", {}, statusBadge(task.status)),
        h("td", { class: "small muted" }, formatDate(task.created_at)),
        h("td", {}, !ACTIVE.has(task.status) && h("div", { class: "actions" },
          deleteButton(task, () => loadTasks(card)))),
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
  return h("a", { class: "back", href: "#/agentes" }, t("agents.back"));
}

function taskView(task, reload) {
  return [
    backLink(),
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, t("agents.taskTitle")),
        h("p", {}, formatDate(task.created_at), " ", statusBadge(task.status)),
      ),
      !ACTIVE.has(task.status) && deleteButton(task, () => { location.hash = "#/agentes"; }),
    ),
    h("div", { class: "card" }, h("h3", {}, t("agents.requestLabel")), h("p", { style: "margin: 0" }, task.request)),
    statusPanel(task, reload),
    h("div", { class: "card" },
      h("h2", {}, t("agents.steps")),
      task.steps.length
        ? h("ol", { class: "timeline" }, task.steps.map(stepItem))
        : h("p", { class: "muted" }, t(ACTIVE.has(task.status) ? "agents.waitingFirst" : "agents.noSteps")),
    ),
  ];
}

function statusPanel(task, reload) {
  switch (task.status) {
    case "pending":
    case "running":
      return h("div", { class: "card" }, loader(null),
        h("div", { style: "text-align: center" }, h("strong", {}, t("agents.working")),
          h("p", { class: "small muted" }, t("agents.autoRefresh"))));
    case "awaiting_approval":
      return approvalPanel(task, reload);
    case "completed":
      if (task.result?.generated_document_id) {
        const args = lastGenerationArgs(task);
        return generatedResult({
          id: task.result.generated_document_id,
          format: task.result.format,
          template_name: task.result.template_name || args.template_name || "document",
          language: args.language || "pt",
          style: args.style || "modern",
        }, { preview: true });
      }
      return h("div", { class: "result-banner success" },
        illustration("approved", 44),
        h("div", {}, h("strong", {}, t("agents.completed")),
          task.result?.summary && h("p", {}, task.result.summary)));
    case "rejected":
      return h("div", { class: "result-banner neutral" },
        h("div", {}, h("strong", {}, t("agents.rejected")),
          task.reviewer_comment && h("p", { class: "small" },
            t("agents.reviewerComment", { comment: task.reviewer_comment }))));
    case "failed":
      return h("div", { class: "result-banner danger" },
        icon("server-down", 40),
        h("div", {}, h("strong", {}, t("agents.failed")),
          h("p", { class: "small" }, errorText(task.error_code, task.error))));
    default:
      return null;
  }
}

function lastGenerationArgs(task) {
  const step = [...task.steps].reverse().find((s) => s.tool === "generate_document");
  return step?.arguments || {};
}

function approvalPanel(task, reload) {
  const {
    template_name: templateName, data = {}, output_format: format = "pdf",
    language = "pt", style = "modern",
  } = task.pending_action?.arguments || {};
  const comment = h("textarea", {
    id: "review-comment", rows: 2, maxLength: 2000, placeholder: t("common.optional"),
  });
  const approve = h("button", { class: "btn btn-success", type: "button" }, t("agents.approve"));
  const reject = h("button", { class: "btn btn-danger", type: "button" }, t("agents.reject"));

  async function decide(approved, button) {
    if (!approved) {
      const confirmed = await confirmDialog({
        title: t("agents.rejectTitle"),
        message: t("agents.rejectText"),
        confirmLabel: t("agents.reject"),
        danger: true,
      });
      if (!confirmed) return;
    }
    await withBusy(button, t(approved ? "agents.approving" : "agents.rejecting"), async () => {
      try {
        await api.reviewTask(task.id, approved, comment.value.trim() || null);
        toast(t(approved ? "agents.approved" : "agents.rejectedToast"), "success");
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
        h("h2", { style: "margin: 0" }, t("agents.approvalTitle")),
        h("p", { class: "small", style: "margin: 0" },
          t("agents.approvalText", {
            template: templateTitle(templateName),
            format: String(format).toUpperCase(),
            language: LANGUAGES[language] || language,
            style: styleName(style),
          })),
      ),
    ),
    h("div", { class: "card", style: "margin-bottom: 1rem" }, h("table", {}, h("tbody", {}, rows))),
    h("div", { class: "field" }, h("label", { for: "review-comment" }, t("agents.comment")), comment),
    h("div", { class: "actions", style: "justify-content: flex-start" }, approve, reject),
  );
}

/** Show a list of objects (e.g. invoice items) as a small table; other objects as JSON. */
function valueView(value) {
  if (value === null || value === undefined || value === "") return t("common.none");
  if (typeof value !== "object") return String(value);
  const isRecordList = Array.isArray(value) && value.length && value.every((v) => v && typeof v === "object");
  if (!isRecordList) return h("pre", {}, JSON.stringify(value, null, 2));
  const columns = [...new Set(value.flatMap(Object.keys))];
  return h("table", { class: "mini-table" },
    h("thead", {}, h("tr", {}, columns.map((c) => h("th", {}, fieldLabel(c))))),
    h("tbody", {}, value.map((row) => h("tr", {}, columns.map((c) => h("td", {}, row[c] ?? t("common.none")))))),
  );
}

function stepItem(step) {
  const failed = Boolean(step.result?.error);
  const waiting = step.result?.status === "awaiting_approval";
  const toolLabel = has(`agents.tools.${step.tool}`) ? t(`agents.tools.${step.tool}`) : step.tool;
  return h("li", { class: failed ? "error" : waiting ? "waiting" : "" },
    h("div", { class: "step-title" }, toolLabel),
    h("div", { class: "small muted" }, formatDate(step.at),
      failed ? t("agents.stepError", { error: step.result.error })
        : waiting ? t("agents.stepWaiting") : ""),
    h("details", {},
      h("summary", {}, t("common.details")),
      h("pre", {}, JSON.stringify({ arguments: step.arguments, result: step.result }, null, 2)),
    ),
  );
}

function deleteButton(task, onDeleted) {
  return h("button", {
    class: "btn btn-danger btn-sm", type: "button",
    onClick: async () => {
      const confirmed = await confirmDialog({
        title: t("agents.deleteTitle"),
        message: t("agents.deleteText"),
        confirmLabel: t("common.delete"),
        danger: true,
      });
      if (!confirmed) return;
      try {
        await api.deleteTask(task.id);
        toast(t("agents.deleted"), "success");
        onDeleted();
      } catch (error) {
        toast(error.message, "error");
      }
    },
  }, t("common.delete"));
}

function truncate(text, max) {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}
