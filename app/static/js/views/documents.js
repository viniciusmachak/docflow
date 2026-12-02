import { api } from "../api.js";
import { t } from "../i18n.js";
import {
  FieldError, confirmDialog, listFilters, unique, documentTypeLabel, emptyState, errorState, fieldLabel, formField,
  formatDate, formatSize, h, icon, illustration, showFieldErrors, statusBadge, toast, withBusy,
} from "../ui.js";

const ACCEPT = ".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff";
const MAX_UPLOAD_MB = 10;

// ---------- List ----------

export async function renderDocuments(view) {
  const listCard = h("div", { class: "card" }, h("div", { class: "state" }, t("common.loading")));

  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, t("documents.title")),
        h("p", {}, t("documents.subtitle")),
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
    h("p", {}, h("strong", {}, t("documents.dropTitle")), t("documents.dropOr")),
    h("p", { class: "small" }, t("documents.dropHint", { max: MAX_UPLOAD_MB })),
    input,
  );

  async function upload(files) {
    for (const file of files) {
      if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
        toast(`${file.name}: ${t("errors.file_too_large", { max: MAX_UPLOAD_MB })}`, "error");
        continue;
      }
      try {
        await api.uploadDocument(file);
        toast(t("documents.uploaded", { name: file.name }), "success");
      } catch (error) {
        toast(`${file.name}: ${error.message}`, "error");
      }
    }
    onUploaded();
  }

  zone.addEventListener("click", () => input.click());
  zone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      input.click();
    }
  });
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
      illustration("folder", 110), t("documents.emptyTitle"), t("documents.emptyText")));
    return;
  }

  const tableArea = h("div", {});
  const filters = listFilters({
    searchPlaceholder: t("filters.searchFiles"),
    selects: [
      { key: "status", all: t("filters.allStatuses"),
        options: unique(documents.map((d) => d.status)).map((s) => [s, t(`status.${s}`)]) },
      { key: "type", all: t("filters.allTypes"),
        options: unique(documents.map((d) => d.document_type).filter(Boolean))
          .map((type) => [type, documentTypeLabel(type)]) },
    ],
    onChange: (state) => {
      const visible = documents.filter((doc) =>
        doc.original_filename.toLowerCase().includes(state.query)
        && (!state.status || doc.status === state.status)
        && (!state.type || doc.document_type === state.type));
      filters.setCount(visible.length, documents.length);
      tableArea.replaceChildren(visible.length
        ? documentsTable(visible, card)
        : h("p", { class: "state" }, t("filters.noResults")));
    },
  });
  card.replaceChildren(filters.element, tableArea);
  filters.apply();
}

function documentsTable(documents, card) {
  const rows = documents.map((doc) => {
    const extracted = doc.status === "extracted";
    const extractButton = h("button", {
      class: extracted ? "btn btn-secondary btn-sm" : "btn btn-sm",
      type: "button",
      onClick: async () => {
        if (extracted) return (location.hash = `#/documentos/${doc.id}`);
        await withBusy(extractButton, t("documents.extracting"), async () => {
          try {
            await api.extract(doc.id);
            toast(t("documents.extracted"), "success");
            location.hash = `#/documentos/${doc.id}`;
          } catch (error) {
            toast(error.message, "error");
            loadList(card);
          }
        });
      },
    }, t(extracted ? "documents.viewData" : "documents.extract"));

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
        }, t("common.download")),
        h("button", {
          class: "btn btn-danger btn-sm", type: "button",
          onClick: () => removeDocument(doc, () => loadList(card)),
        }, t("common.delete")),
      )),
    );
  });

  return h("div", { class: "table-wrap" },
    h("table", {},
      h("thead", {}, h("tr", {},
        h("th", {}, t("documents.colFile")), h("th", {}, t("documents.colType")),
        h("th", {}, t("documents.colStatus")), h("th", {}, t("documents.colUploaded")),
        h("th", { "aria-label": t("common.actions") }),
      )),
      h("tbody", {}, rows),
    ),
  );
}

function downloadOriginal(doc, inline = false) {
  return api.openFile(
    `/documents/${doc.id}/file${inline ? "?inline=true" : ""}`, doc.original_filename, { inline });
}

async function removeDocument(doc, onDone) {
  const confirmed = await confirmDialog({
    title: t("documents.deleteTitle"),
    message: t("documents.deleteText", { name: doc.original_filename }),
    confirmLabel: t("common.delete"),
    danger: true,
  });
  if (!confirmed) return;
  try {
    await api.deleteDocument(doc.id);
    toast(t("documents.deleted"), "success");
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
        }, t("common.preview")),
        h("button", {
          class: "btn btn-secondary", type: "button",
          onClick: () => downloadOriginal(doc).catch((e) => toast(e.message, "error")),
        }, t("common.download")),
        h("button", {
          class: "btn btn-danger", type: "button",
          onClick: () => removeDocument(doc, () => (location.hash = "#/documentos")),
        }, t("common.delete")),
      ),
    ),
    dataCard,
  );

  if (doc.status === "extracted") await showExtraction(dataCard, doc);
  else showNotExtracted(dataCard, doc);
}

function backLink() {
  return h("a", { class: "back", href: "#/documentos" }, t("documents.back"));
}

function showNotExtracted(card, doc, error = null) {
  const failed = doc.status === "failed";
  const button = h("button", { class: "btn", type: "button", onClick: () => runExtraction(card, doc) },
    t(failed ? "documents.retry" : "documents.extract"));
  card.replaceChildren(emptyState(
    icon("search-document", 64),
    t(failed ? "documents.failedTitle" : "documents.notExtractedTitle"),
    error ? error.message : t("documents.notExtractedText"),
    button,
  ));
}

async function runExtraction(card, doc) {
  card.replaceChildren(emptyState(
    illustration("scanning", 90), t("documents.readingTitle"), t("documents.readingText")));
  try {
    await api.extract(doc.id);
    toast(t("documents.extracted"), "success");
    doc.status = "extracted";
    await showExtraction(card, doc);
  } catch (error) {
    doc.status = "failed";
    showNotExtracted(card, doc, error);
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

  const fields = Object.entries(extraction.data).map(([key, value]) => fieldEditor(key, value));
  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const saveButton = h("button", { class: "btn", type: "submit" }, t("documents.save"));

  const showError = (message) => {
    errorBox.textContent = message;
    errorBox.hidden = false;
  };

  const form = h("form", {
    novalidate: true,
    onSubmit: async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      showFieldErrors(fields, {});

      let data;
      try {
        data = Object.fromEntries(fields.map((field) => [field.key, field.read()]));
      } catch (error) {
        if (error instanceof FieldError) {
          showFieldErrors(fields, { [error.key]: error.message });
          return;
        }
        throw error;
      }

      await withBusy(saveButton, t("documents.saving"), async () => {
        try {
          await api.saveExtraction(doc.id, data);
          toast(t("documents.saved"), "success");
          await showExtraction(card, doc);
        } catch (error) {
          const marked = showFieldErrors(fields, error.fieldMessages || {});
          showError(marked ? t("validation.fixFields") : error.message);
        }
      });
    },
  },
    errorBox,
    h("div", { class: "form-grid" }, fields.map((field) => field.element)),
    h("div", { class: "actions", style: "justify-content: flex-start" },
      saveButton,
      h("button", {
        class: "btn btn-secondary", type: "button",
        onClick: async () => {
          const confirmed = await confirmDialog({
            title: t("documents.reextractTitle"),
            message: t("documents.reextractText"),
            confirmLabel: t("documents.reextractConfirm"),
          });
          if (confirmed) runExtraction(card, doc);
        },
      }, t("documents.reextract")),
    ),
  );

  card.replaceChildren(
    h("div", { class: "card-header" },
      illustration("data-extraction", 44),
      h("div", {},
        h("h2", {}, t("documents.dataTitle")),
        h("div", { class: "small muted" },
          documentTypeLabel(extraction.document_type),
          extraction.used_ocr ? t("documents.readWithOcr") : "",
          extraction.corrected_by_user ? t("documents.reviewed") : "",
        ),
      ),
    ),
    h("p", { class: "muted small" }, t("documents.reviewHint")),
    form,
  );
}

/** One editable field. Lists and objects are edited as JSON. */
function fieldEditor(key, value) {
  const id = `field-${key}`;
  const isComplex = value !== null && typeof value === "object";
  const isNumber = typeof value === "number";

  const input = isComplex
    ? h("textarea", {
      id, class: "code", rows: Math.min(10, JSON.stringify(value, null, 2).split("\n").length + 1),
    })
    : h("input", { id, type: "text", inputmode: isNumber ? "decimal" : undefined });
  input.value = isComplex ? JSON.stringify(value, null, 2) : value ?? "";

  const field = formField(input, fieldLabel(key), {
    wide: isComplex, hint: isComplex ? t("common.json") : "",
  });
  return {
    key,
    ...field,
    read() {
      const raw = input.value.trim();
      if (isComplex) {
        try {
          return JSON.parse(raw || (Array.isArray(value) ? "[]" : "{}"));
        } catch {
          throw new FieldError(key, t("validation.json"));
        }
      }
      if (raw === "") return null;
      if (isNumber) {
        const number = Number(raw.replace(",", "."));
        if (Number.isNaN(number)) throw new FieldError(key, t("validation.number"));
        return number;
      }
      return raw;
    },
  };
}
