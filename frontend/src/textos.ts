import type { Status } from "./api";

const DIVERGENCIAS: Record<string, string> = {
  preco: "Preço acima do combinado",
  quantidade: "Quantidade a mais",
  duplicidade: "Cobrança repetida",
  sem_pedido: "Sem pedido",
  sem_recebimento: "Sem recebimento",
  item_fora_do_pedido: "Item não pedido",
  fornecedor_divergente: "Fornecedor diferente",
  valor_total: "Total não fecha",
};

export const nomeDivergencia = (tipo: string) => DIVERGENCIAS[tipo] ?? tipo;

export const nomeStatus: Record<Status, string> = {
  pendente: "Pendente",
  aprovada: "Aprovada",
  contestada: "Contestada",
};
