// Thin client for the DocFlow AI API. The JWT is kept in localStorage.
import { has, t } from "./i18n.js";

const TOKEN_KEY = "docflow_token";

// Pydantic error types → friendly validation messages.
const VALIDATION_MESSAGES = {
  missing: "validation.required",
  string_too_short: "validation.required",
  float_parsing: "validation.number",
  float_type: "validation.number",
  int_parsing: "validation.number",
  int_type: "validation.number",
  string_type: "validation.text",
  date_from_datetime_parsing: "validation.date",
  list_type: "validation.list",
  json_invalid: "validation.json",
};

export class ApiError extends Error {
  /**
   * @param {string} code stable error code (translated through errors.<code>)
   * @param {number} status HTTP status (0 = network failure)
   * @param {{field: string, type: string}[]} fieldErrors per-field problems, if any
   * @param {string} detail raw server message, used only to fill parameters
   */
  constructor(code, status, fieldErrors = [], detail = "") {
    // No argument on purpose: an own `message` property would hide the translated getter below.
    super();
    this.code = code;
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.detail = detail;
  }

  /** Message for people, in the current language. */
  get message() {
    const max = this.detail.match(/(\d+)\s*MB/)?.[1] || "10";
    return has(`errors.${this.code}`) ? t(`errors.${this.code}`, { max }) : t("errors.generic");
  }

  /** Map of top-level field name → translated message. */
  get fieldMessages() {
    const result = {};
    for (const { field, type } of this.fieldErrors) {
      const name = field.split(".")[0];
      if (!result[name]) result[name] = t(VALIDATION_MESSAGES[type] || "validation.invalid");
    }
    return result;
  }
}

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  set token(value) {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  },
};

let onUnauthorized = () => {};
export function setUnauthorizedHandler(handler) { onUnauthorized = handler; }

async function send(path, { method = "GET", json, form } = {}) {
  const headers = {};
  let body;
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form;
  }

  let response;
  try {
    response = await fetch(path, { method, headers, body });
  } catch {
    throw new ApiError("network", 0);
  }

  if (response.status === 401 && auth.token) {
    auth.token = null;
    onUnauthorized();
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

async function toApiError(response) {
  let data = {};
  try {
    data = await response.json();
  } catch { /* not JSON */ }

  // Request validation by FastAPI: detail is a list of Pydantic errors.
  if (Array.isArray(data.detail)) {
    const fieldErrors = data.detail.map((e) => ({
      field: e.loc.filter((part) => part !== "body").join("."),
      type: e.type,
    }));
    return new ApiError("validation_error", response.status, fieldErrors);
  }

  const code = data.code || fallbackCode(response.status);
  return new ApiError(code, response.status, data.errors || [], data.detail || "");
}

function fallbackCode(status) {
  if (status === 401) return "unauthorized";
  if (status === 404) return "not_found";
  if (status >= 500) return "internal_error";
  return "generic";
}

async function json(path, options) {
  const response = await send(path, options);
  return response.status === 204 ? null : response.json();
}

export const api = {
  register: (email, password) => json("/auth/register", { method: "POST", json: { email, password } }),
  // OAuth2 password flow expects form-encoded fields.
  login: (email, password) =>
    json("/auth/login", { method: "POST", form: new URLSearchParams({ username: email, password }) }),
  me: () => json("/auth/me"),
  authConfig: () => json("/auth/config"),
  demoLogin: () => json("/auth/demo", { method: "POST" }),

  listDocuments: () => json("/documents?limit=100"),
  getDocument: (id) => json(`/documents/${id}`),
  uploadDocument: (file) => {
    const form = new FormData();
    form.append("file", file);
    return json("/documents/upload", { method: "POST", form });
  },
  deleteDocument: (id) => json(`/documents/${id}`, { method: "DELETE" }),
  extract: (id) => json(`/documents/${id}/extract`, { method: "POST" }),
  getExtraction: (id) => json(`/documents/${id}/extraction`),
  saveExtraction: (id, data) => json(`/documents/${id}/extraction`, { method: "PUT", json: { data } }),

  listTemplates: () => json("/templates"),
  generate: (templateName, data, outputFormat, language = "pt", style = "modern") =>
    json("/documents/generate", {
      method: "POST",
      json: { template_name: templateName, data, output_format: outputFormat, language, style },
    }),
  listGenerated: () => json("/documents/generated?limit=100"),

  executeAgent: (request, documentIds) =>
    json("/agents/execute", { method: "POST", json: { request, document_ids: documentIds } }),
  listTasks: () => json("/agents/tasks?limit=100"),
  getTask: (id) => json(`/agents/tasks/${id}`),
  deleteTask: (id) => json(`/agents/tasks/${id}`, { method: "DELETE" }),
  reviewTask: (id, approved, comment) =>
    json(`/agents/tasks/${id}/approve`, { method: "POST", json: { approved, comment } }),

  /** Fetch a protected file and return a temporary object URL (e.g. for an inline preview). */
  async fileUrl(path) {
    const response = await send(path);
    return URL.createObjectURL(await response.blob());
  },

  /** Fetch a protected file and open (preview) or save it in the browser. */
  async openFile(path, filename, { inline = false } = {}) {
    const response = await send(path);
    const url = URL.createObjectURL(await response.blob());
    if (inline) {
      window.open(url, "_blank", "noopener");
    } else {
      const link = Object.assign(document.createElement("a"), { href: url, download: filename });
      link.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },
};
