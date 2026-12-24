import { useState } from "react";
import { data, moeda, numero, type Execucao, type Passo } from "../api";

const TITULOS: Record<string, string> = {
  buscar_pedido: "Leu o pedido",
  buscar_recebimento: "Conferiu o recebimento",
  historico_precos: "Comparou com preços antigos",
  verificar_duplicidade: "Procurou cobrança repetida",
  trava_de_seguranca: "A trava de segurança agiu",
};

const RECOMENDACOES = {
  aprovar: ["Aprovar a nota", "bom"],
  contestar: ["Contestar com o fornecedor", "ruim"],
  escalar: ["Levar ao gestor", "atencao"],
} as const;

interface Achados {
  erro?: string;
  motivo?: string;
  encontrado?: boolean;
  itens?: { codigo: string; quantidade: number; preco_unitario: number }[];
  datas?: string[];
  quantidades?: Record<string, number>;
  precos?: { data: string; nota: string; preco_unitario: number }[];
  notas_anteriores?: { numero: string }[];
  nota_identica?: string | null;
}

/** Traduz a resposta de cada ferramenta para frases curtas. */
function descrever({ ferramenta, resultado }: Passo): string[] {
  const r = resultado as Achados;
  if (r.erro) return [r.erro];
  switch (ferramenta) {
    case "buscar_pedido":
      return r.encontrado
        ? (r.itens ?? []).map(
            (i) => `${i.codigo}: ${numero(i.quantidade)} un. a ${moeda(i.preco_unitario)}`,
          )
        : ["Este fornecedor não tem um pedido com esse número"];
    case "buscar_recebimento":
      return r.encontrado
        ? Object.entries(r.quantidades ?? {}).map(
            ([codigo, qtd]) => `${codigo}: ${numero(qtd)} un. recebidas`,
          )
        : ["Nenhuma entrega registrada"];
    case "historico_precos":
      return r.precos?.length
        ? r.precos.map((p) => `${data(p.data)}, nota ${p.nota}: ${moeda(p.preco_unitario)}`)
        : ["Nenhuma compra anterior aprovada"];
    case "verificar_duplicidade": {
      if (r.nota_identica) return [`Mesmos itens e valores da nota ${r.nota_identica}`];
      const total = r.notas_anteriores?.length ?? 0;
      return [total ? "Há outras notas nesta compra, nenhuma igual" : "Nada parecido encontrado"];
    }
    case "trava_de_seguranca":
      return [r.motivo ?? ""];
    default:
      return [JSON.stringify(resultado)];
  }
}

function Email({ texto }: { texto: string }) {
  const [aviso, setAviso] = useState("Copiar e-mail");
  return (
    <div className="email">
      <div className="linha">
        <h3>E-mail para o fornecedor</h3>
        <button
          className="botao-texto"
          onClick={() =>
            navigator.clipboard.writeText(texto).then(
              () => setAviso("Copiado"),
              () => setAviso("Selecione o texto para copiar"),
            )
          }
        >
          {aviso}
        </button>
      </div>
      <p>{texto}</p>
    </div>
  );
}

export function Analise({ execucao }: { execucao: Execucao }) {
  const [texto, classe] = RECOMENDACOES[execucao.recomendacao];
  return (
    <>
      <p className={`recomendacao ${classe}`}>{texto}</p>
      <p className="justificativa">{execucao.justificativa}</p>
      <h3>O que o agente verificou</h3>
      <ol className="passos">
        {execucao.passos.map((passo, i) => (
          <li key={i}>
            <b>{TITULOS[passo.ferramenta] ?? passo.ferramenta}</b>{" "}
            <span className="alvo">{Object.values(passo.argumentos).join(", ")}</span>
            {descrever(passo).map((frase, j) => (
              <p key={j}>{frase}</p>
            ))}
          </li>
        ))}
      </ol>
      {execucao.email_rascunho && <Email key={execucao.id} texto={execucao.email_rascunho} />}
      <p className="origem">
        {execucao.modelo === "demonstracao"
          ? "Modo demonstração: roteiro fixo, sem IA."
          : `Analisado pelo modelo ${execucao.modelo}.`}
      </p>
    </>
  );
}
