import { api } from "../api.js";
import { t } from "../i18n.js";
import {
  FieldError, documentTypeLabel, emptyState, errorState, fieldLabel, formField, h, icon,
  illustration, showFieldErrors, templateDescription, templateImage, templateTitle, toast,
  withBusy,
} from "../ui.js";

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
  const options = templates.map((template) => {
    const image = templateImage(template.name);
    const button = h("button", {
      class: "template-option", type: "button", "aria-pressed": "false",
      onClick: () => {
        options.forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
        formArea.replaceChildren(templateForm(template, extracted));
      },
    },
      image ? illustration(image, 56) : icon("create-document", 40),
      h("div", {},
        h("strong", {}, templateTitle(template.name)),
        h("span", {}, templateDescription(template.name, template.description)),
      ),
    );
    return button;
  });

  view.append(h("div", { class: "template-options" }, options), formArea);
  if (options.length) options[0].click();
}

function templateForm(template, extractedDocuments) {
  const schema = template.fields;
  const required = new Set(schema.required || []);
  const fields = Object.entries(schema.properties).map(([key, prop]) =>
    schemaField(key, prop, required.has(key), schema.$defs || {}));

  const errorBox = h("div", { class: "form-error", role: "alert", hidden: true });
  const resultArea = h("div", {});
  const formatSelect = h("select", { id: "output-format" },
    h("option", { value: "pdf" }, "PDF"),
    h("option", { value: "docx" }, t("generate.docxEditable")),
  );
  const submit = h("button", { class: "btn", type: "submit" }, t("generate.submit"));

  const showError = (message) => {
    errorBox.textContent = message;
    errorBox.hidden = false;
  };

  const prefill = extractedDocuments.length
    ? h("div", { class: "field", style: "max-width: 420px" },
      h("label", { for: "prefill" }, t("generate.prefill")),
      h("select", {
        id: "prefill",
        onChange: async (event) => {
          if (!event.target.value) return;
          try {
            const extraction = await api.getExtraction(event.target.value);
            const filled = fields.filter((field) => field.fill(extraction.data[field.key])).length;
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

  const form = h("form", {
    class: "card",
    novalidate: true,
    onSubmit: async (event) => {
      event.preventDefault();
      errorBox.hidden = true;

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

      resultArea.replaceChildren(h("div", { class: "card" }, emptyState(
        icon("printer", 56), t("generate.generatingTitle"), t("generate.generatingText"))));
      await withBusy(submit, t("generate.generating"), async () => {
        try {
          const generated = await api.generate(template.name, data, formatSelect.value);
          resultArea.replaceChildren(generatedResult(generated));
          resultArea.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } catch (error) {
          resultArea.replaceChildren();
          const marked = showFieldErrors(fields, error.fieldMessages || {});
          showError(marked ? t("validation.fixFields") : error.message);
        }
      });
    },
  },
    h("h2", {}, templateTitle(template.name)),
    h("p", { class: "muted small" }, t("common.requiredNote")),
    prefill,
    errorBox,
    h("div", { class: "form-grid" }, fields.map((field) => field.element)),
    h("div", { class: "form-grid" },
      h("div", { class: "field" }, h("label", { for: "output-format" }, t("generate.format")), formatSelect)),
    submit,
  );

  return h("div", {}, form, resultArea);
}

/** Build an input from a JSON-schema property. Lists are edited as JSON. */
function schemaField(key, prop, isRequired, defs) {
  const variants = prop.anyOf || [prop];
  const main = variants.find((v) => v.type !== "null") || prop;
  const type = main.type || (main.$ref ? "object" : "string");
  const description = prop.description || main.description || "";
  const isDate = /YYYY-MM-DD/.test(description);
  const complex = type === "array" || type === "object";
  const numeric = type === "number" || type === "integer";
  const id = `gen-${key}`;

  let input;
  if (complex) {
    const example = type === "array" ? arrayExample(main, defs) : "{}";
    input = h("textarea", { id, class: "code", rows: 4, placeholder: example });
  } else if (numeric) {
    input = h("input", { id, type: "number", step: "any", inputmode: "decimal" });
  } else {
    input = h("input", { id, type: isDate ? "date" : "text" });
  }
  if (prop.default !== undefined && prop.default !== null && typeof prop.default !== "object") {
    input.value = prop.default;
  }

  const field = formField(input, fieldLabel(key), {
    required: isRequired, wide: complex, hint: complex ? t("common.json") : "",
  });
  return {
    key,
    ...field,
    fill(value) {
      if (value === undefined || value === null) return false;
      input.value = complex ? JSON.stringify(value, null, 2) : value;
      field.setError("");
      return true;
    },
    read() {
      // A number input reports "" for text it cannot parse; badInput tells the two apart.
      if (numeric && input.validity.badInput) throw new FieldError(key, t("validation.number"));
      const raw = input.value.trim();
      if (raw === "") {
        if (isRequired) throw new FieldError(key, t("validation.required"));
        return undefined;
      }
      if (complex) {
        try {
          return JSON.parse(raw);
        } catch {
          throw new FieldError(key, t("validation.json"));
        }
      }
      return numeric ? Number(raw) : raw;
    },
  };
}

function arrayExample(schema, defs) {
  const ref = schema.items?.$ref?.split("/").pop();
  const itemSchema = ref ? defs[ref] : null;
  if (!itemSchema?.properties) return "[]";
  const example = Object.fromEntries(Object.keys(itemSchema.properties).map((k) => [k, "…"]));
  return JSON.stringify([example]);
}

export function generatedResult(generated) {
  const filename = `${generated.template_name}.${generated.format}`;
  const path = `/documents/generated/${generated.id}/download`;
  return h("div", { class: "result-banner success" },
    illustration("approved", 48),
    h("div", { style: "flex: 1" },
      h("strong", {}, t("generate.done")),
      h("p", { class: "small" }, `${templateTitle(generated.template_name)} · ${generated.format.toUpperCase()}`),
    ),
    h("div", { class: "actions" },
      generated.format === "pdf" && h("button", {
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
}
