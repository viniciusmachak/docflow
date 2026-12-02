// Build form inputs from a template's JSON schema (as produced by Pydantic).
import { getLanguage, has, t } from "./i18n.js";
import { FieldError, fieldLabel, formField, h } from "./ui.js";

/** Resolve the non-null variant of a property (Pydantic writes optionals as anyOf [..., null]). */
function resolve(prop, defs) {
  const main = (prop.anyOf || [prop]).find((v) => v.type !== "null") || prop;
  if (main.$ref) return { ...defs[main.$ref.split("/").pop()], kind: "object" };
  return main;
}

function kindOf(prop, defs) {
  const main = resolve(prop, defs);
  if (main.enum) return "enum";
  if (main.type === "array") {
    const item = main.items?.$ref ? defs[main.items.$ref.split("/").pop()] : main.items;
    return item?.type === "object" || item?.properties ? "rows" : "list";
  }
  if (main.type === "number" || main.type === "integer") return "number";
  if (main.format === "date") return "date";
  if (prop.multiline) return "multiline";
  return "text";
}

export function enumLabel(field, value) {
  return has(`enums.${field}.${value}`) ? t(`enums.${field}.${value}`) : value;
}

/**
 * Create a field controller: { key, group, element, setError, read, fill, clear }.
 * read() returns undefined for "not provided" so server defaults apply.
 */
export function schemaField(key, prop, required, defs, onChange = () => {}) {
  const kind = kindOf(prop, defs);
  const main = resolve(prop, defs);
  const builder = { rows: rowsField, list: listField }[kind] || simpleField;
  const field = builder({ key, prop, main, kind, required, defs, onChange });
  return { key, group: prop.group || "other", kind, ...field };
}

// ---------- Simple inputs ----------

function simpleField({ key, prop, main, kind, required, onChange }) {
  const id = `gen-${key}`;
  let input;
  if (kind === "enum") {
    input = h("select", { id },
      !required && prop.default == null ? h("option", { value: "" }, t("common.none")) : null,
      main.enum.map((value) => h("option", { value }, enumLabel(key, value))));
  } else if (kind === "multiline") {
    input = h("textarea", { id, rows: 3 });
  } else if (kind === "number") {
    input = h("input", {
      id, type: "number", inputmode: "decimal",
      step: main.type === "integer" ? "1" : "any",
      min: main.minimum ?? main.exclusiveMinimum, max: main.maximum,
    });
  } else {
    input = h("input", { id, type: kind === "date" ? "date" : "text" });
  }

  const reset = () => {
    input.value = prop.default != null && typeof prop.default !== "object" ? prop.default : "";
  };
  reset();
  input.addEventListener("input", onChange);

  const field = formField(input, fieldLabel(key), { required, wide: kind === "multiline" });
  return {
    ...field,
    read() {
      if (kind === "number" && input.validity.badInput) throw new FieldError(key, t("validation.number"));
      const raw = input.value.trim();
      if (raw === "") {
        if (required && prop.default == null) throw new FieldError(key, t("validation.required"));
        return undefined;
      }
      if (kind === "number") return Number(raw);
      return raw;
    },
    fill(value) {
      if (value === undefined || value === null || typeof value === "object") return false;
      input.value = kind === "date" ? String(value).slice(0, 10) : value;
      field.setError("");
      onChange();
      return true;
    },
    clear() {
      reset();
      field.setError("");
    },
  };
}

// ---------- List of strings: one per line ----------

function listField({ key, required, onChange }) {
  const input = h("textarea", { id: `gen-${key}`, rows: 3 });
  input.addEventListener("input", onChange);
  const field = formField(input, fieldLabel(key), { required, wide: true, hint: `(${t("generate.onePerLine")})` });
  return {
    ...field,
    read() {
      const lines = input.value.split("\n").map((line) => line.trim()).filter(Boolean);
      if (!lines.length) {
        if (required) throw new FieldError(key, t("validation.required"));
        return undefined;
      }
      return lines;
    },
    fill(value) {
      if (!Array.isArray(value)) return false;
      input.value = value.join("\n");
      field.setError("");
      return true;
    },
    clear() {
      input.value = "";
      field.setError("");
    },
  };
}

// ---------- List of objects: editable table ----------

function rowsField({ key, main, required, defs, onChange }) {
  const itemSchema = defs[main.items.$ref.split("/").pop()];
  const columns = Object.entries(itemSchema.properties).map(([name, prop]) => ({
    name, prop, kind: kindOf(prop, defs), required: (itemSchema.required || []).includes(name),
  }));
  // Show a computed line total when the item has quantity and price but no total of its own.
  const computeTotal = columns.some((c) => c.name === "quantity")
    && columns.some((c) => c.name === "unit_price")
    && !columns.some((c) => c.name === "total");

  const body = h("tbody", {});
  const subtotal = h("strong", {});
  const error = h("div", { class: "field-error", hidden: true, id: `gen-${key}-error` });
  const rows = [];

  const numberFormat = (value) =>
    new Intl.NumberFormat(getLanguage() === "pt" ? "pt-BR" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
      .format(value);

  function updateTotals() {
    if (!computeTotal) return;
    let sum = 0;
    for (const row of rows) {
      const qty = Number(row.inputs.quantity.value) || 0;
      const price = Number(row.inputs.unit_price.value) || 0;
      row.totalCell.textContent = qty && price ? numberFormat(qty * price) : "";
      sum += qty * price;
    }
    subtotal.textContent = numberFormat(sum);
  }

  function addRow(values = {}) {
    const inputs = {};
    const cells = columns.map((column) => {
      const type = column.kind === "number" ? "number" : column.kind === "date" ? "date" : "text";
      const input = h("input", {
        type, step: type === "number" ? "any" : undefined, inputmode: type === "number" ? "decimal" : undefined,
        "aria-label": fieldLabel(column.name),
      });
      const value = values[column.name];
      if (value !== undefined && value !== null) input.value = type === "date" ? String(value).slice(0, 10) : value;
      input.addEventListener("input", () => { updateTotals(); onChange(); });
      inputs[column.name] = input;
      return h("td", { class: column.name === "description" || column.name === "task" ? "col-wide" : "" }, input);
    });
    const totalCell = h("td", { class: "row-total" });
    const row = { inputs, totalCell, element: null };
    const remove = h("button", {
      type: "button", class: "btn btn-danger btn-sm row-remove", "aria-label": t("generate.removeRow"),
      title: t("generate.removeRow"),
      onClick: () => {
        rows.splice(rows.indexOf(row), 1);
        row.element.remove();
        if (!rows.length) addRow();
        updateTotals();
        onChange();
      },
    }, "×");
    row.element = h("tr", {}, cells, computeTotal ? totalCell : null, h("td", {}, remove));
    rows.push(row);
    body.append(row.element);
    updateTotals();
  }

  function setRows(list) {
    rows.splice(0).forEach((row) => row.element.remove());
    (list?.length ? list : [{}]).forEach((values) => addRow(values));
  }
  setRows([]);

  const element = h("div", { class: "field wide" },
    h("label", { class: required ? "required" : "" }, fieldLabel(key)),
    h("div", { class: "table-wrap rows-editor" },
      h("table", {},
        h("thead", {}, h("tr", {},
          columns.map((c) => h("th", { class: c.required ? "required" : "" }, fieldLabel(c.name))),
          computeTotal ? h("th", { class: "row-total" }, fieldLabel("total")) : null,
          h("th", { "aria-label": t("common.actions") }))),
        body,
      ),
    ),
    h("div", { class: "rows-footer" },
      h("button", { type: "button", class: "btn btn-secondary btn-sm", onClick: () => { addRow(); onChange(); } },
        t("generate.addRow")),
      computeTotal ? h("span", {}, `${t("generate.subtotal")}: `, subtotal) : null,
    ),
    error,
  );

  const setError = (message) => {
    error.textContent = message || "";
    error.hidden = !message;
  };

  return {
    element,
    setError,
    read() {
      const items = [];
      rows.forEach((row, index) => {
        const values = {};
        for (const column of columns) {
          const input = row.inputs[column.name];
          if (column.kind === "number" && input.validity.badInput) {
            throw new FieldError(key, t("generate.rowError", { row: index + 1, field: fieldLabel(column.name) }));
          }
          const raw = input.value.trim();
          if (raw !== "") values[column.name] = column.kind === "number" ? Number(raw) : raw;
        }
        if (!Object.keys(values).length) return; // ignore empty rows
        const missing = columns.find((c) => c.required && values[c.name] === undefined);
        if (missing) {
          throw new FieldError(key, t("generate.rowError", { row: index + 1, field: fieldLabel(missing.name) }));
        }
        items.push(values);
      });
      if (!items.length) {
        if (required) throw new FieldError(key, t("validation.required"));
        return undefined;
      }
      return items;
    },
    fill(value) {
      if (!Array.isArray(value) || !value.length) return false;
      setRows(value.filter((v) => v && typeof v === "object"));
      setError("");
      return true;
    },
    clear() {
      setRows([]);
      setError("");
    },
  };
}
