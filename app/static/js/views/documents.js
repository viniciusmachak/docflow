import { api } from "../api.js";
import {
  confirmAction, documentTypeLabel, emptyState, fieldLabel, formatDate, formatSize, h, icon,
  illustration, statusBadge, toast, withBusy,
} from "../ui.js";

const ACCEPT = ".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff";

// ---------- List ----------

export async function renderDocuments(view) {
  const listCard = h("div", { class: "card" }, h("div", { class: "state" }, "Carregando…"));

  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, "Documentos"),
        h("p", {}, "Envie documentos para extrair os dados automaticamente."),
      ),
    ),
    h("div", { class: "card" }, uploadZone(() => loadList(listCard))),
    listCard,
  );
  await loadList(listCard);
}

function uploadZone(onUploaded) {
  const input = h("input", { type: "file", accept: ACCEPT, multiple: true, hidden: true });
  const zone = h("div", { class: "dropzone", role: "button", tabindex: "0" },
    icon("upload", 44),
    h("p", {}, h("strong", {}, "Arraste arquivos aqui"), " ou clique para selecionar"),
    h("p", { class: "small" }, "PDF, DOCX, PNG, JPG ou TIFF · até 10 MB"),
    input,
  );

  async function upload(files) {
    for (const file of files) {
      try {
        await api.uploadDocument(file);
        toast(`"${file.name}" enviado.`, "success");
      } catch (error) {
        toast(`${file.name}: ${error.message}`, "error");
      }
    }
    onUploaded();
  }

  zone.addEventListener("click", () => input.click());
  zone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") input.click(); });
  input.addEventListener("change", () => { upload([...input.files]); input.value = ""; });
  zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("dragover"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    zone.classList.remove("dragover");
    upload([...e.dataTransfer.files]);
  });
  return zone;
}

async function loadList(card) {
  let documents;
  try {
    documents = await api.listDocuments();
  } catch (error) {
    card.replaceChildren(errorState(error));
    return;
  }

  if (!documents.length) {
    card.replaceChildren(emptyState(
      illustration("folder", 110),
      "Nenhum documento ainda",
      "Envie uma nota fiscal, contrato ou documento escaneado para começar.",
    ));
    return;
  }

  const rows = documents.map((doc) => {
    const extracted = doc.status === "extracted";
    const extractButton = h("button", {
      class: extracted ? "btn btn-secondary btn-sm" : "btn btn-sm",
      type: "button",
      onClick: async () => {
        if (extracted) return (location.hash = `#/documentos/${doc.id}`);
        await withBusy(extractButton, "Extraindo…", async () => {
          try {
            await api.extract(doc.id);
            toast("Dados extraídos.", "success");
            location.hash = `#/documentos/${doc.id}`;
          } catch (error) {
            toast(error.message, "error");
            loadList(card);
          }
        });
      },
    }, extracted ? "Ver dados" : "Extrair dados");

    return h("tr", {},
      h("td", {},
        h("a", { class: "filename", href: `#/documentos/${doc.id}` }, doc.original_filename),
        h("div", { class: "small muted" }, formatSize(doc.size_bytes)),
      ),
      h("td", {}, documentTypeLabel(doc.document_type)),
      h("td", {}, statusBadge(doc.status)),
      h("td", { class: "small muted" }, formatDate(doc.created_at)),
      h("td", {}, h("div", { class: "actions" },
        extractButton,
        h("button", {
          class: "btn btn-secondary btn-sm", type: "button",
          onClick: () => downloadOriginal(doc).catch((e) => toast(e.message, "error")),
        }, "Baixar"),
        h("button", {
          class: "btn btn-danger btn-sm", type: "button",
          onClick: () => removeDocument(doc, () => loadList(card)),
        }, "Excluir"),
      )),
    );
  });

  card.replaceChildren(
    h("div", { class: "table-wrap" },
      h("table", {},
        h("thead", {}, h("tr", {},
          h("th", {}, "Arquivo"), h("th", {}, "Tipo"), h("th", {}, "Status"),
          h("th", {}, "Enviado em"), h("th", { "aria-label": "Ações" }),
        )),
        h("tbody", {}, rows),
      ),
    ),
  );
}

function downloadOriginal(doc, inline = false) {
  return api.openFile(`/documents/${doc.id}/file${inline ? "?inline=true" : ""}`, doc.original_filename, { inline });
}

async function removeDocument(doc, onDone) {
  if (!confirmAction(`Excluir "${doc.original_filename}"? Esta ação não pode ser desfeita.`)) return;
  try {
    await api.deleteDocument(doc.id);
    toast("Documento excluído.", "success");
    onDone();
  } catch (error) {
    toast(error.message, "error");
  }
}

// ---------- Detail + extraction review ----------

export async function renderDocument(view, id) {
  let doc;
  try {
    doc = await api.getDocument(id);
  } catch (error) {
    view.append(backLink(), errorState(error));
    return;
  }

  const dataCard = h("div", { class: "card" });
  const canPreview = doc.content_type === "application/pdf" || doc.content_type.startsWith("image/");

  view.append(
    backLink(),
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, doc.original_filename),
        h("p", {}, documentTypeLabel(doc.document_type), " · ", formatSize(doc.size_bytes), " · ",
          formatDate(doc.created_at), " ", statusBadge(doc.status)),
      ),
      h("div", { class: "actions" },
        canPreview && h("button", {
          class: "btn btn-secondary", type: "button",
          onClick: () => downloadOriginal(doc, true).catch((e) => toast(e.message, "error")),
        }, "Visualizar"),
        h("button", {
          class: "btn btn-secondary", type: "button",
          onClick: () => downloadOriginal(doc).catch((e) => toast(e.message, "error")),
        }, "Baixar"),
        h("button", {
          class: "btn btn-danger", type: "button",
          onClick: () => removeDocument(doc, () => (location.hash = "#/documentos")),
        }, "Excluir"),
      ),
    ),
    dataCard,
  );

  if (doc.status === "extracted") {
    await showExtraction(dataCard, doc);
  } else {
    showNotExtracted(dataCard, doc);
  }
}

function backLink() {
  return h("a", { class: "back", href: "#/documentos" }, "← Documentos");
}

function showNotExtracted(card, doc) {
  const button = h("button", { class: "btn", type: "button", onClick: () => runExtraction(card, doc) },
    doc.status === "failed" ? "Tentar novamente" : "Extrair dados");
  card.replaceChildren(emptyState(
    icon("search-document", 64),
    doc.status === "failed" ? "A extração falhou" : "Dados ainda não extraídos",
    "A IA vai ler o documento, identificar o tipo e extrair as informações principais.",
    button,
  ));
}

async function runExtraction(card, doc) {
  card.replaceChildren(emptyState(
    illustration("scanning", 90),
    "Lendo o documento…",
    "Isso pode levar alguns segundos. Documentos escaneados passam por OCR.",
  ));
  try {
    await api.extract(doc.id);
    toast("Dados extraídos.", "success");
    doc.status = "extracted";
    await showExtraction(card, doc);
  } catch (error) {
    toast(error.message, "error");
    doc.status = "failed";
    showNotExtracted(card, doc);
  }
}

async function showExtraction(card, doc) {
  let extraction;
  try {
    extraction = await api.getExtraction(doc.id);
  } catch (error) {
    card.replaceChildren(errorState(error));
    return;
  }

  const inputs = Object.entries(extraction.data).map(([key, value]) => fieldEditor(key, value));
  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const saveButton = h("button", { class: "btn", type: "submit" }, "Salvar correções");

  const form = h("form", {
    novalidate: true,
    onSubmit: async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      let data;
      try {
        data = Object.fromEntries(inputs.map((field) => [field.key, field.read()]));
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
        return;
      }
      await withBusy(saveButton, "Salvando…", async () => {
        try {
          await api.saveExtraction(doc.id, data);
          toast("Correções salvas.", "success");
          await showExtraction(card, doc);
        } catch (error) {
          errorBox.textContent = error.message;
          errorBox.hidden = false;
        }
      });
    },
  },
    errorBox,
    h("div", { class: "form-grid" }, inputs.map((field) => field.element)),
    h("div", { class: "actions", style: "justify-content: flex-start" },
      saveButton,
      h("button", {
        class: "btn btn-secondary", type: "button",
        onClick: () => {
          if (confirmAction("Extrair novamente? As correções manuais serão substituídas.")) {
            runExtraction(card, doc);
          }
        },
      }, "Extrair novamente"),
    ),
  );

  card.replaceChildren(
    h("div", { class: "card-header" },
      illustration("data-extraction", 44),
      h("div", {},
        h("h2", {}, "Dados extraídos"),
        h("div", { class: "small muted" },
          documentTypeLabel(extraction.document_type),
          extraction.used_ocr ? " · lido com OCR" : "",
          extraction.corrected_by_user ? " · revisado manualmente" : "",
        ),
      ),
    ),
    h("p", { class: "muted small" }, "Revise os valores e corrija o que for necessário antes de usar os dados."),
    form,
  );
}

/** One editable field. Lists and objects are edited as JSON. */
function fieldEditor(key, value) {
  const id = `field-${key}`;
  const isComplex = value !== null && typeof value === "object";
  const isNumber = typeof value === "number";

  const input = isComplex
    ? h("textarea", { id, class: "code", rows: Math.min(10, JSON.stringify(value, null, 2).split("\n").length + 1) })
    : h("input", { id, type: "text", inputmode: isNumber ? "decimal" : undefined });
  input.value = isComplex ? JSON.stringify(value, null, 2) : value ?? "";

  return {
    key,
    element: h("div", { class: isComplex ? "field wide" : "field" },
      h("label", { for: id }, fieldLabel(key),
        isComplex ? h("span", { class: "hint" }, " (JSON)") : null),
      input,
    ),
    read() {
      const raw = input.value.trim();
      if (isComplex) {
        try {
          return JSON.parse(raw || (Array.isArray(value) ? "[]" : "{}"));
        } catch {
          throw new Error(`"${fieldLabel(key)}" não é um JSON válido.`);
        }
      }
      if (raw === "") return null;
      if (isNumber) {
        const number = Number(raw.replace(",", "."));
        if (Number.isNaN(number)) throw new Error(`"${fieldLabel(key)}" deve ser um número.`);
        return number;
      }
      return raw;
    },
  };
}

export function errorState(error) {
  return emptyState(icon("server-down", 64), "Algo deu errado", error.message);
}
