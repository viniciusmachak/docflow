// DOM helpers. User data is always inserted as text, never as HTML.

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

export function emptyState(visual, title, text, ...actions) {
  return h("div", { class: "state" }, visual, h("h3", {}, title), text && h("p", {}, text), ...actions);
}

export function toast(message, type = "info") {
  const el = h("div", { class: `toast ${type}`, role: type === "error" ? "alert" : "status" }, message);
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), type === "error" ? 7000 : 4000);
}

const STATUS = {
  uploaded: ["Enviado", "neutral"],
  extracted: ["Extraído", "success"],
  failed: ["Falhou", "danger"],
  pending: ["Na fila", "neutral"],
  running: ["Executando", "info"],
  awaiting_approval: ["Aguardando aprovação", "warning"],
  completed: ["Concluído", "success"],
  rejected: ["Rejeitado", "danger"],
};

export function statusBadge(status) {
  const [label, tone] = STATUS[status] || [status, "neutral"];
  return h("span", { class: `badge badge-${tone}` }, label);
}

const DOCUMENT_TYPES = {
  invoice: "Nota fiscal",
  receipt: "Recibo",
  contract: "Contrato",
  id_document: "Documento de identidade",
  other: "Outro",
};

export const documentTypeLabel = (type) => (type ? DOCUMENT_TYPES[type] || type : "—");

export const TEMPLATE_INFO = {
  employment_declaration: {
    title: "Declaração de vínculo empregatício",
    description: "Confirma o cargo e os dados de contratação de um funcionário.",
    image: "contract",
  },
  financial_report: {
    title: "Relatório financeiro",
    description: "Resumo de uma nota fiscal: fornecedor, valores, itens e vencimentos.",
    image: "analysis",
  },
};

export const templateTitle = (name) => TEMPLATE_INFO[name]?.title || name;

const FIELD_LABELS = {
  employee_name: "Nome do funcionário",
  employee_document: "Documento do funcionário (CPF)",
  position: "Cargo",
  start_date: "Data de admissão",
  salary: "Salário",
  company_name: "Empresa",
  company_tax_id: "CNPJ da empresa",
  company_address: "Endereço da empresa",
  city: "Cidade",
  issue_date: "Data de emissão",
  due_date: "Vencimento",
  supplier: "Fornecedor",
  customer: "Cliente",
  tax_id: "CNPJ / CPF",
  invoice_number: "Número da nota",
  currency: "Moeda",
  total_amount: "Valor total",
  items: "Itens",
  notes: "Observações",
  prepared_on: "Data do relatório",
  merchant: "Estabelecimento",
  date: "Data",
  payment_method: "Forma de pagamento",
  title: "Título",
  parties: "Partes",
  end_date: "Data de término",
  value: "Valor",
  summary: "Resumo",
  full_name: "Nome completo",
  document_number: "Número do documento",
  birth_date: "Data de nascimento",
  issuer: "Órgão emissor",
  entries: "Campos",
  description: "Descrição",
  quantity: "Quantidade",
  unit_price: "Preço unitário",
  total: "Total",
  key: "Campo",
};

export const fieldLabel = (key) => FIELD_LABELS[key] || humanize(key);

export function formatDate(iso) {
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** Turn snake_case field names into readable labels. */
export function humanize(key) {
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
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

export function confirmAction(message) {
  return window.confirm(message);
}
