// DOM helpers. User data is always inserted as text, never as HTML.
import { has, locale, t } from "./i18n.js";

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "style") el.style.cssText = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2).toLowerCase(), value);
    else if (key in el && typeof value !== "string") el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

const IMAGES = "/app/images";

/** Monochrome icon recolored with the current text color. */
export function icon(name, size = 20, extraClass = "") {
  return h("span", {
    class: `icon ${extraClass}`.trim(),
    style: `--src: url(${IMAGES}/${name}.png); --size: ${size}px`,
    "aria-hidden": "true",
  });
}

/** Full-color illustration. */
export function illustration(name, size = 96) {
  return h("img", {
    class: "illustration",
    src: `${IMAGES}/${name}.png`,
    alt: "",
    style: `--size: ${size}px`,
  });
}

/**
 * Animated typewriter loader with an optional caption.
 * From Uiverse.io by Nawsome - https://uiverse.io/Nawsome/kind-mole-87
 * MIT License, Copyright (c) Nawsome
 */
export function loader(caption = t("common.loading")) {
  return h("div", { class: "loader-state", role: "status" },
    h("div", { class: "typewriter", "aria-hidden": "true" },
      h("div", { class: "slide" }, h("i")),
      h("div", { class: "paper" }),
      h("div", { class: "keyboard" }),
    ),
    caption && h("span", {}, caption),
  );
}

/** Placeholder rows shaped like a table, for lists that load in under a second. */
export function skeleton(rows = 4) {
  return h("div", { class: "skeleton", role: "status", "aria-label": t("common.loading") },
    h("div", { class: "skeleton-bar title" }),
    Array.from({ length: rows }, () => h("div", { class: "skeleton-row" },
      h("div", { class: "skeleton-bar" }), h("div", { class: "skeleton-bar" }),
      h("div", { class: "skeleton-bar" }), h("div", { class: "skeleton-bar" }))),
  );
}

export function emptyState(visual, title, text, ...actions) {
  return h("div", { class: "state" }, visual, h("h3", {}, title), text && h("p", {}, text), ...actions);
}

export function errorState(error) {
  return emptyState(icon("server-down", 64), t("common.somethingWrong"), error.message);
}

export function toast(message, type = "info") {
  const el = h("div", { class: `toast ${type}`, role: type === "error" ? "alert" : "status" },
    h("span", {}, message),
    h("button", {
      class: "toast-close", type: "button", "aria-label": t("common.close"),
      onClick: () => el.remove(),
    }, "×"),
  );
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), type === "error" ? 8000 : 4000);
}

// ---------- Confirmation dialog (replaces window.confirm) ----------

/**
 * Accessible modal built on <dialog>. Resolves true when confirmed.
 * @param {{title: string, message: string, confirmLabel?: string, danger?: boolean}} options
 */
export function confirmDialog({ title, message, confirmLabel, danger = false }) {
  return new Promise((resolve) => {
    const confirmButton = h("button", { class: danger ? "btn btn-danger-solid" : "btn", type: "button" },
      confirmLabel || t("common.confirm"));
    const cancelButton = h("button", { class: "btn btn-secondary", type: "button" }, t("common.cancel"));
    const dialog = h("dialog", { class: "dialog", "aria-labelledby": "dialog-title" },
      h("div", { class: "dialog-body" },
        danger && h("span", { class: "dialog-icon" }, "!"),
        h("div", {},
          h("h2", { id: "dialog-title" }, title),
          h("p", {}, message),
        ),
      ),
      h("div", { class: "dialog-actions" }, cancelButton, confirmButton),
    );

    const close = (result) => {
      dialog.close();
      dialog.remove();
      resolve(result);
    };
    confirmButton.addEventListener("click", () => close(true));
    cancelButton.addEventListener("click", () => close(false));
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); close(false); });
    dialog.addEventListener("click", (event) => { if (event.target === dialog) close(false); });

    document.body.append(dialog);
    dialog.showModal();
    cancelButton.focus(); // safest default for destructive actions
  });
}

// ---------- Form fields with inline error messages ----------

/**
 * Wrap an input with its label and an error slot.
 * @returns {{element: HTMLElement, setError: (message?: string) => void}}
 */
export function formField(input, label, { required = false, wide = false, hint = "" } = {}) {
  const errorId = `${input.id}-error`;
  const error = h("div", { class: "field-error", id: errorId, hidden: true });
  const element = h("div", { class: wide ? "field wide" : "field" },
    h("label", { for: input.id, class: required ? "required" : "" }, label,
      hint && h("span", { class: "hint" }, ` ${hint}`)),
    input,
    error,
  );
  return {
    element,
    setError(message) {
      error.textContent = message || "";
      error.hidden = !message;
      input.classList.toggle("invalid", Boolean(message));
      if (message) input.setAttribute("aria-describedby", errorId);
      else input.removeAttribute("aria-describedby");
    },
  };
}

/** Show per-field messages; returns true when at least one field was marked. */
export function showFieldErrors(fields, messages) {
  let marked = false;
  for (const field of fields) {
    const message = messages[field.key];
    field.setError(message);
    if (message && !marked) {
      field.element.querySelector("input, textarea, select")?.focus();
      marked = true;
    }
  }
  return marked;
}

/** Error raised by client-side form checks, tied to one field. */
export class FieldError extends Error {
  constructor(key, message) {
    super(message);
    this.key = key;
  }
}

// ---------- Labels ----------

export function statusBadge(status) {
  const tones = {
    uploaded: "neutral", extracted: "success", failed: "danger", pending: "neutral",
    running: "info", awaiting_approval: "warning", completed: "success", rejected: "danger",
  };
  const label = has(`status.${status}`) ? t(`status.${status}`) : status;
  return h("span", { class: `badge badge-${tones[status] || "neutral"}` }, label);
}

export const documentTypeLabel = (type) =>
  type ? (has(`docTypes.${type}`) ? t(`docTypes.${type}`) : type) : t("common.none");

// Color illustrations are shown as-is; "icon:" entries are monochrome and use the accent color.
const TEMPLATE_VISUALS = {
  employment_declaration: "hr",
  financial_report: "analysis",
  payment_receipt: "invoice",
  service_contract: "contractor",
  quotation: "budget",
  payment_reminder: "notification",
  meeting_minutes: "meeting",
};

export function templateVisual(name, size = 56) {
  const visual = TEMPLATE_VISUALS[name] || "icon:documents";
  return visual.startsWith("icon:")
    ? h("span", { class: "template-icon" }, icon(visual.slice(5), Math.round(size * 0.75)))
    : illustration(visual, size);
}

export const styleName = (style) => (style && has(`styles.${style}.name`) ? t(`styles.${style}.name`) : t("common.none"));
export const templateTitle = (name) =>
  has(`templates.${name}.title`) ? t(`templates.${name}.title`) : name;
export const templateDescription = (name, fallback = "") =>
  has(`templates.${name}.description`) ? t(`templates.${name}.description`) : fallback;

/** Translated field label; unknown fields fall back to a readable version of the key. */
export function fieldLabel(key) {
  if (has(`fields.${key}`)) return t(`fields.${key}`);
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatDate(iso) {
  return new Date(iso).toLocaleString(locale(), { dateStyle: "short", timeStyle: "short" });
}

export function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** Disable a button and show a working label while an async action runs. */
export async function withBusy(button, label, action) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await action();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

// ---------- List filters (search + selects) ----------

export const unique = (values) => [...new Set(values)];

/**
 * Search box plus optional selects. Calls onChange({query, ...selectValues}) on every change.
 * @returns {{element: HTMLElement, apply: () => void, setCount: (shown: number, total: number) => void}}
 */
export function listFilters({ searchPlaceholder, selects = [], onChange }) {
  const state = { query: "" };
  const count = h("span", { class: "filter-count small muted" });
  const search = h("input", {
    type: "search", class: "search", placeholder: searchPlaceholder, "aria-label": searchPlaceholder,
    onInput: () => { state.query = search.value.trim().toLowerCase(); onChange(state); },
  });
  const controls = selects.filter((s) => s.options.length > 1).map((select) => {
    state[select.key] = "";
    return h("select", {
      "aria-label": select.all,
      onChange: (event) => { state[select.key] = event.target.value; onChange(state); },
    }, h("option", { value: "" }, select.all), select.options.map(([value, label]) => h("option", { value }, label)));
  });
  return {
    element: h("div", { class: "filters" }, search, controls, count),
    apply: () => onChange(state),
    setCount: (shown, total) => { count.textContent = t("filters.count", { shown, total }); },
  };
}
