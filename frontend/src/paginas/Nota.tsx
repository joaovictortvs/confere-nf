import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, data, moeda, numero, type Execucao, type Status, type Usuario } from "../api";

const FERRAMENTAS: Record<string, string> = {
  buscar_pedido: "Consultou o pedido",
  buscar_recebimento: "Consultou o recebimento",
  historico_precos: "Consultou o histórico de preços",
  verificar_duplicidade: "Procurou cobranças repetidas",
  trava_de_seguranca: "Trava de segurança acionada",
};
const RECOMENDACOES = {
  aprovar: ["Aprovar", "bom"],
  contestar: ["Contestar com o fornecedor", "ruim"],
  escalar: ["Levar ao gestor", "atencao"],
} as const;

function Analise({ execucao }: { execucao: Execucao }) {
  const [texto, classe] = RECOMENDACOES[execucao.recomendacao];
  return (
    <>
      <p>
        <span className={`selo ${classe}`}>{texto}</span>
      </p>
      <p>{execucao.justificativa}</p>
      <h3>O que o agente verificou</h3>
      <ol className="passos">
        {execucao.passos.map((passo, i) => (
          <li key={i}>
            <details>
              <summary>
                {FERRAMENTAS[passo.ferramenta] ?? passo.ferramenta}{" "}
                <code>{Object.values(passo.argumentos).join(", ")}</code>
              </summary>
              <pre>{JSON.stringify(passo.resultado, null, 2)}</pre>
            </details>
          </li>
        ))}
      </ol>
      {execucao.email_rascunho && (
        <>
          <h3>Rascunho de e-mail</h3>
          <pre className="email">{execucao.email_rascunho}</pre>
        </>
      )}
      <p className="legenda">
        {execucao.modelo === "demonstracao"
          ? "Modo demonstração: roteiro fixo, sem LLM."
          : `Modelo: ${execucao.modelo}`}
      </p>
    </>
  );
}

export function Nota({ perfil }: { perfil?: Usuario["perfil"] }) {
  const { id = "" } = useParams();
  const [justificativa, setJustificativa] = useState("");
  const cache = useQueryClient();
  const consulta = useQuery({ queryKey: ["nota", id], queryFn: () => api.nota(id) });
  const atualizar = () => cache.invalidateQueries();
  const analise = useMutation({ mutationFn: () => api.analisar(id), onSuccess: atualizar });
  const decisao = useMutation({
    mutationFn: (d: Status) => api.decidir(id, d, justificativa),
    onSuccess: atualizar,
  });

  if (consulta.error) return <p className="erro">{consulta.error.message}</p>;
  if (!consulta.data) return <p className="vazio">Carregando…</p>;
  const nota = consulta.data;
  const execucao = nota.execucoes[0];
  const pendente = nota.status === "pendente";
  const soGestor = nota.divergencias > 0 && perfil !== "gestor";
  const semTexto = justificativa.trim().length < 3;

  return (
    <>
      <Link to="/">← Todas as notas</Link>
      <div className="titulo">
        <h1>Nota {nota.numero}</h1>
        <strong className="total">{moeda(nota.valor_total)}</strong>
      </div>
      <p className="legenda">
        {nota.fornecedor} · {nota.pedido ? `Pedido ${nota.pedido}` : "Sem pedido informado"} ·
        Emitida em {data(nota.data_emissao)} · {nota.status}
      </p>

      <div className="rolagem">
        <table>
          <thead>
            <tr>
              <th>Item</th>
              <th className="num">Pedido</th>
              <th className="num">Recebido</th>
              <th className="num">Cobrado</th>
              <th className="num">Preço combinado</th>
              <th className="num">Preço cobrado</th>
            </tr>
          </thead>
          <tbody>
            {nota.comparacao.map((l, i) => (
              <tr key={i}>
                <td>
                  {l.descricao}
                  <br />
                  <code>{l.codigo}</code>
                </td>
                <td className="num">{l.qtd_pedido === null ? "—" : numero(l.qtd_pedido)}</td>
                <td className="num">{l.qtd_recebida === null ? "—" : numero(l.qtd_recebida)}</td>
                <td
                  className={`num ${l.qtd_recebida !== null && l.qtd_nota > l.qtd_recebida ? "difere" : ""}`}
                >
                  {numero(l.qtd_nota)}
                </td>
                <td className="num">{l.preco_pedido === null ? "—" : moeda(l.preco_pedido)}</td>
                <td
                  className={`num ${l.preco_pedido !== null && l.preco_nota > l.preco_pedido ? "difere" : ""}`}
                >
                  {moeda(l.preco_nota)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="colunas">
        <section>
          <h2>Divergências</h2>
          {nota.lista_divergencias.length === 0 ? (
            <p>
              <span className="selo bom">Tudo confere</span>
            </p>
          ) : (
            <ul className="divergencias">
              {nota.lista_divergencias.map((d, i) => (
                <li key={i}>
                  {d.descricao}
                  <strong>{moeda(d.valor_impacto)}</strong>
                </li>
              ))}
            </ul>
          )}

          <h2>Decisão</h2>
          {pendente ? (
            <>
              <label>
                Justificativa
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={justificativa}
                  onChange={(e) => setJustificativa(e.target.value)}
                />
              </label>
              <div className="acoes">
                <button
                  disabled={semTexto || soGestor || decisao.isPending}
                  onClick={() => decisao.mutate("aprovada")}
                >
                  Aprovar nota
                </button>
                <button
                  className="secundario"
                  disabled={semTexto || decisao.isPending}
                  onClick={() => decisao.mutate("contestada")}
                >
                  Contestar nota
                </button>
              </div>
              {soGestor && (
                <p className="legenda">Só um gestor pode aprovar notas com divergências.</p>
              )}
              {decisao.error && (
                <p className="erro" role="alert">
                  {decisao.error.message}
                </p>
              )}
            </>
          ) : (
            nota.aprovacoes.map((a, i) => (
              <p key={i}>
                <strong>
                  {a.usuario} registrou: {a.decisao}
                </strong>
                <br />
                {a.justificativa}
              </p>
            ))
          )}
        </section>

        <section>
          <div className="titulo">
            <h2>Análise do agente</h2>
            {pendente && (
              <button
                className="secundario"
                disabled={analise.isPending}
                onClick={() => analise.mutate()}
              >
                {analise.isPending ? "Analisando…" : execucao ? "Analisar de novo" : "Analisar"}
              </button>
            )}
          </div>
          {analise.error && (
            <p className="erro" role="alert">
              {analise.error.message}
            </p>
          )}
          {execucao ? (
            <Analise execucao={execucao} />
          ) : (
            <p className="vazio">O agente ainda não analisou esta nota.</p>
          )}
        </section>
      </div>
    </>
  );
}
