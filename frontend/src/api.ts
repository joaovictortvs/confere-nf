export type Status = "pendente" | "aprovada" | "contestada";

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  perfil: "analista" | "gestor";
}

export interface NotaResumo {
  id: number;
  numero: string;
  fornecedor: string;
  pedido: string | null;
  data_emissao: string;
  valor_total: number;
  status: Status;
  divergencias: number;
  tipos_divergencia: string[];
  valor_divergencia: number;
}

export interface Execucao {
  id: number;
  modelo: string;
  recomendacao: "aprovar" | "contestar" | "escalar";
  justificativa: string;
  email_rascunho: string | null;
  passos: Passo[];
}

export interface Passo {
  ferramenta: string;
  argumentos: Record<string, string>;
  resultado: Record<string, unknown>;
}

export interface NotaDetalhe extends NotaResumo {
  chave: string;
  comparacao: {
    codigo: string;
    descricao: string;
    qtd_nota: number;
    qtd_pedido: number | null;
    qtd_recebida: number | null;
    preco_nota: number;
    preco_pedido: number | null;
  }[];
  lista_divergencias: { tipo: string; descricao: string; valor_impacto: number }[];
  execucoes: Execucao[];
  aprovacoes: { usuario: string; decisao: Status; justificativa: string; criado_em: string }[];
}

export interface Indicadores {
  pendentes: number;
  pendentes_com_divergencia: number;
  valor_em_divergencia: number;
  valor_contestado: number;
}

const CHAVE = "confere-nf-token";
export const temToken = () => sessionStorage.getItem(CHAVE) !== null;
export const sair = () => {
  sessionStorage.removeItem(CHAVE);
  window.location.assign("/");
};

async function chamar<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem(CHAVE);
  const headers = new Headers(opcoes.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let resposta: Response;
  try {
    resposta = await fetch(`/api${caminho}`, { ...opcoes, headers });
  } catch {
    throw new Error("Sem conexão com o servidor. Tente novamente.");
  }
  if (resposta.status === 401 && token) sair();
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    const detalhe = corpo?.detail;
    throw new Error(
      typeof detalhe === "string" ? detalhe : "Não foi possível concluir. Tente novamente.",
    );
  }
  return corpo as T;
}

export async function entrar(email: string, senha: string) {
  const dados = await chamar<{ access_token: string }>("/login", {
    method: "POST",
    body: new URLSearchParams({ username: email, password: senha }),
  });
  sessionStorage.setItem(CHAVE, dados.access_token);
}

export const api = {
  eu: () => chamar<Usuario>("/eu"),
  indicadores: () => chamar<Indicadores>("/indicadores"),
  notas: (status: Status | "") =>
    chamar<NotaResumo[]>(`/notas${status ? `?status=${status}` : ""}`),
  nota: (id: string) => chamar<NotaDetalhe>(`/notas/${id}`),
  enviar: (arquivo: File) => {
    const corpo = new FormData();
    corpo.append("arquivo", arquivo);
    return chamar<NotaDetalhe>("/notas", { method: "POST", body: corpo });
  },
  analisar: (id: string) => chamar<Execucao>(`/notas/${id}/analise`, { method: "POST" }),
  decidir: (id: string, decisao: Status, justificativa: string) =>
    chamar<NotaDetalhe>(`/notas/${id}/decisao`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decisao, justificativa }),
    }),
};

export const moeda = (v: number) =>
  v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const numero = (v: number) => v.toLocaleString("pt-BR", { maximumFractionDigits: 4 });
export const data = (iso: string) => iso.slice(0, 10).split("-").reverse().join("/");
