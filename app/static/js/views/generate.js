import { api } from "../api.js";
import { schemaField } from "../form-fields.js";
import { LANGUAGES, getLanguage, has, t } from "../i18n.js";
import {
  FieldError, documentTypeLabel, emptyState, errorState, h, icon, illustration, loader, showFieldErrors,
  styleName, templateDescription, templateTitle, templateVisual, toast, withBusy,
} from "../ui.js";

const STYLES = ["classic", "modern", "minimal"];
const CATEGORY_ORDER = ["all", "hr", "finance", "legal", "sales", "admin"];

// Where to look in extracted data when a template field has a different name.
const PREFILL_ALIASES = {
  employment_declaration: { employee_name: "full_name", employee_document: "document_number" },
  financial_report: { company_name: "customer" },
  payment_receipt: {
    payee_name: "supplier", payee_document: "tax_id", payer_name: "customer",
    amount: "total_amount", payment_date: "issue_date", description: "summary",
  },
  service_contract: {
    contractor_name: (d) => d.parties?.[0], provider_name: (d) => d.parties?.[1],
    services: "summary",
  },
  quotation: { company_name: "supplier", client_name: "customer", quote_number: "invoice_number" },
  payment_reminder: {
    creditor_name: "supplier", creditor_tax_id: "tax_id", debtor_name: "customer",
    amount: "total_amount", original_due_date: "due_date",
  },
};

export async function renderGenerate(view) {
  view.append(
    h("div", { class: "page-header" },
      h("div", {},
        h("h1", {}, t("generate.title")),
        h("p", {}, t("generate.subtitle")),
      ),
    ),
  );

  let templates;
  let documents;
  try {
    [templates, documents] = await Promise.all([api.listTemplates(), api.listDocuments()]);
  } catch (error) {
    view.append(errorState(error));
    return;
  }
  const extracted = documents.filter((doc) => doc.status === "extracted");

  const formArea = h("div", {});
  const gallery = h("div", { class: "template-options" });
  let category = "all";
  let query = "";
  let selected = null;

  function select(template) {
    selected = template.name;
    renderGallery();
    formArea.replaceChildren(templateForm(template, extracted));
  }

  function renderGallery() {
    const visible = templates.filter((template) => {
      const text = `${templateTitle(template.name)} ${templateDescription(template.name)}`.toLowerCase();
      return (category === "all" || template.category === category) && text.includes(query);
    });
    gallery.replaceChildren(...(visible.length
      ? visible.map((template) => h("button", {
        class: "template-option", type: "button",
        "aria-pressed": String(template.name === selected),
        onClick: () => select(template),
      },
        templateVisual(template.name, 52),
        h("div", {},
          h("span", { class: "template-category" }, t(`categories.${template.category}`)),
          h("strong", {}, templateTitle(template.name)),
          h("span", {}, templateDescription(template.name, template.description)),
        ),
      ))
      : [h("p", { class: "muted" }, t("generate.noTemplates"))]));
  }

  const categories = CATEGORY_ORDER.filter((c) => c === "all" || templates.some((tp) => tp.category === c));
  const chips = h("div", { class: "chips", role: "group" }, categories.map((c) => h("button", {
    type: "button", class: "chip", "aria-pressed": String(c === category),
    onClick: (event) => {
      category = c;
      chips.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(chip === event.currentTarget)));
      renderGallery();
    },
  }, t(`categories.${c}`))));
  const search = h("input", {
    type: "search", class: "search", placeholder: t("generate.search"), "aria-label": t("generate.search"),
    onInput: (event) => { query = event.target.value.trim().toLowerCase(); renderGallery(); },
  });

  view.append(h("div", { class: "toolbar" }, chips, search), gallery, formArea);
  if (templates.length) select(templates[0]);
}

function templateForm(template, extractedDocuments) {
  const schema = template.fields;
  const required = new Set(schema.required || []);
  const fields = Object.entries(schema.properties).map(([key, prop]) =>
    schemaField(key, prop, required.has(key), schema.$defs || {}));

  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const resultArea = h("div", {});
  const showError = (message) => {
    errorBox.textContent = message;
    errorBox.hidden = false;
  };
  const resetErrors = () => {
    errorBox.hidden = true;
    showFieldErrors(fields, {});
  };

  // ----- Sections, in the order their first field appears -----
  const groups = [...new Set(fields.map((field) => field.group))];
  const sections = groups.map((group) => h("fieldset", { class: "form-section" },
    h("legend", {}, has(`groups.${group}`) ? t(`groups.${group}`) : group),
    h("div", { class: "form-grid" },
      fields.filter((field) => field.group === group).map((field) => field.element)),
  ));

  // ----- Prefill helpers -----
  function fillFrom(data, aliases = {}) {
    let filled = 0;
    for (const field of fields) {
      const alias = aliases[field.key];
      const value = data[field.key] ?? (typeof alias === "function" ? alias(data) : data[alias]);
      if (field.fill(value)) filled += 1;
    }
    return filled;
  }

  const prefill = extractedDocuments.length
    ? h("div", { class: "field prefill" },
      h("label", { for: "prefill" }, t("generate.prefill")),
      h("select", {
        id: "prefill",
        onChange: async (event) => {
          if (!event.target.value) return;
          try {
            const extraction = await api.getExtraction(event.target.value);
            const filled = fillFrom(extraction.data, PREFILL_ALIASES[template.name]);
            toast(filled ? t("generate.filled", { count: filled }) : t("generate.noMatch"),
              filled ? "success" : "info");
          } catch (error) {
            toast(error.message, "error");
          }
        },
      },
      h("option", { value: "" }, t("generate.select")),
      extractedDocuments.map((doc) =>
        h("option", { value: doc.id }, `${doc.original_filename} (${documentTypeLabel(doc.document_type)})`)),
      ),
    )
    : null;

  // ----- Document options -----
  const languageSelect = h("select", { id: "doc-language" },
    Object.entries(LANGUAGES).map(([code, name]) => h("option", { value: code }, name)));
  languageSelect.value = getLanguage();
  const formatSelect = h("select", { id: "output-format" },
    h("option", { value: "pdf" }, "PDF"),
    h("option", { value: "docx" }, t("generate.docxEditable")),
  );
  let style = "modern";
  const styleCards = STYLES.map((name) => h("button", {
    type: "button", class: `style-option style-${name}`, "aria-pressed": String(name === style),
    onClick: (event) => {
      style = name;
      styleCards.forEach((card) => card.setAttribute("aria-pressed", String(card === event.currentTarget)));
    },
  },
    h("span", { class: "style-sample", "aria-hidden": "true" },
      h("span", { class: "style-sample-title" }, "Aa"),
      h("span", { class: "style-sample-bar" }), h("span", { class: "style-sample-line" }),
      h("span", { class: "style-sample-line short" })),
    h("span", {}, h("strong", {}, t(`styles.${name}.name`)), h("small", {}, t(`styles.${name}.description`))),
  ));

  const submit = h("button", { class: "btn btn-lg", type: "submit" }, t("generate.submit"));

  const form = h("form", {
    novalidate: true,
    onSubmit: async (event) => {
      event.preventDefault();
      resetErrors();

      // Check every field first so all problems show at once.
      const data = {};
      const problems = {};
      for (const field of fields) {
        try {
          const value = field.read();
          if (value !== undefined) data[field.key] = value;
        } catch (error) {
          if (!(error instanceof FieldError)) throw error;
          problems[error.key] = error.message;
        }
      }
      if (showFieldErrors(fields, problems)) {
        showError(t("validation.fixFields"));
        return;
      }

      resultArea.replaceChildren(h("div", { class: "card" }, loader(null),
        h("div", { class: "state", style: "padding-top: 0" },
          h("h3", {}, t("generate.generatingTitle")), h("p", {}, t("generate.generatingText")))));
      resultArea.scrollIntoView({ behavior: "smooth", block: "nearest" });
      await withBusy(submit, t("generate.generating"), async () => {
        try {
          const generated = await api.generate(template.name, data, formatSelect.value, languageSelect.value, style);
          resultArea.replaceChildren(generatedResult(generated, { preview: true }));
          resultArea.scrollIntoView({ behavior: "smooth", block: "start" });
        } catch (error) {
          resultArea.replaceChildren();
          const marked = showFieldErrors(fields, error.fieldMessages || {});
          showError(marked ? t("validation.fixFields") : error.message);
          errorBox.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      });
    },
  },
    h("div", { class: "card" },
      h("div", { class: "form-title" },
        templateVisual(template.name, 44),
        h("div", { style: "flex: 1" },
          h("h2", {}, templateTitle(template.name)),
          h("p", { class: "muted small" }, templateDescription(template.name, template.description)),
        ),
        h("div", { class: "actions" },
          h("button", {
            type: "button", class: "btn btn-secondary btn-sm",
            onClick: () => {
              fields.forEach((field) => field.clear());
              resetErrors();
              fillFrom(template.example);
              toast(t("generate.exampleFilled"), "info");
            },
          }, t("generate.fillExample")),
          h("button", {
            type: "button", class: "btn btn-secondary btn-sm",
            onClick: () => { fields.forEach((field) => field.clear()); resetErrors(); },
          }, t("generate.clear")),
        ),
      ),
      h("p", { class: "muted small" }, t("common.requiredNote")),
      prefill,
      errorBox,
      sections,
    ),
    h("div", { class: "card" },
      h("h2", {}, t("generate.options")),
      h("div", { class: "form-grid" },
        h("div", { class: "field" }, h("label", { for: "doc-language" }, t("generate.docLanguage")), languageSelect),
        h("div", { class: "field" }, h("label", { for: "output-format" }, t("generate.format")), formatSelect),
      ),
      h("div", { class: "field" },
        h("label", {}, t("generate.style")),
        h("div", { class: "style-options", role: "group" }, styleCards)),
      submit,
    ),
  );

  return h("div", {}, form, resultArea);
}

/**
 * Banner with preview/download actions. With `preview`, a PDF is shown inline below it.
 * @param {{id: string, format: string, template_name: string, language?: string, style?: string}} generated
 */
export function generatedResult(generated, { preview = false } = {}) {
  const filename = `${generated.template_name}.${generated.format}`;
  const path = `/documents/generated/${generated.id}/download`;
  const isPdf = generated.format === "pdf";
  const meta = [templateTitle(generated.template_name), generated.format.toUpperCase()];
  if (generated.language) meta.push(LANGUAGES[generated.language] || generated.language);
  if (generated.style) meta.push(styleName(generated.style));

  const banner = h("div", { class: "result-banner success" },
    illustration("approved", 48),
    h("div", { style: "flex: 1" },
      h("strong", {}, t("generate.done")),
      h("p", { class: "small" }, meta.join(" · ")),
    ),
    h("div", { class: "actions" },
      isPdf && h("button", {
        class: "btn btn-secondary", type: "button",
        onClick: () => api.openFile(`${path}?inline=true`, filename, { inline: true })
          .catch((e) => toast(e.message, "error")),
      }, t("common.preview")),
      h("button", {
        class: "btn", type: "button",
        onClick: () => api.openFile(path, filename).catch((e) => toast(e.message, "error")),
      }, t("common.download")),
    ),
  );
  if (!preview || !isPdf) return banner;

  const frame = h("iframe", { class: "pdf-preview", title: t("generate.previewTitle") });
  api.fileUrl(`${path}?inline=true`)
    .then((url) => { frame.src = url; })
    .catch((e) => toast(e.message, "error"));
  return h("div", {}, banner, h("div", { class: "card" }, h("h2", {}, t("generate.previewTitle")), frame));
}
