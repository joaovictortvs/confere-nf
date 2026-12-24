import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, data, moeda, numero, type NotaDetalhe, type Status, type Usuario } from "../api";
import { nomeDivergencia, nomeStatus } from "../textos";
import { Analise } from "./Analise";

const VAZIO = <span className="nada">–</span>;

function Comparacao({ nota }: { nota: NotaDetalhe }) {
  return (
    <div className="rolagem">
      <table className="comparacao">
        <thead>
          <tr>
            <th rowSpan={2} scope="col">
              Item
            </th>
            <th colSpan={2} scope="colgroup" className="pedido">
              Pedido
            </th>
            <th scope="colgroup" className="recebido">
              Recebimento
            </th>
            <th colSpan={2} scope="colgroup" className="nota">
              Nota fiscal
            </th>
          </tr>
          <tr>
            <th className="num pedido">Quantidade</th>
            <th className="num pedido">Preço</th>
            <th className="num recebido">Quantidade</th>
            <th className="num nota">Quantidade</th>
            <th className="num nota">Preço</th>
          </tr>
        </thead>
        <tbody>
          {nota.comparacao.map((l, i) => {
            const limite = Math.min(l.qtd_pedido ?? Infinity, l.qtd_recebida ?? Infinity);
            const precoDifere = l.preco_pedido !== null && l.preco_nota > l.preco_pedido;
            return (
              <tr key={i}>
                <th scope="row">
                  {l.descricao}
                  <small>{l.codigo}</small>
                </th>
                <td className="num pedido">
                  {l.qtd_pedido === null ? VAZIO : numero(l.qtd_pedido)}
                </td>
                <td className="num pedido">
                  {l.preco_pedido === null ? VAZIO : moeda(l.preco_pedido)}
                </td>
                <td className="num recebido">
                  {l.qtd_recebida === null ? VAZIO : numero(l.qtd_recebida)}
                </td>
                <td className="num nota">
                  <span className={l.qtd_nota > limite ? "caneta" : ""}>{numero(l.qtd_nota)}</span>
                </td>
                <td className="num nota">
                  <span className={precoDifere ? "caneta" : ""}>{moeda(l.preco_nota)}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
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
  if (!consulta.data) return <p className="vazio">Carregando nota…</p>;
  const nota = consulta.data;
  const execucao = nota.execucoes[0];
  const pendente = nota.status === "pendente";
  const soGestor = nota.divergencias > 0 && perfil !== "gestor";
  const semTexto = justificativa.trim().length < 3;

  // A ação mais provável vem primeiro e em destaque.
  const aprovar = (
    <button
      key="aprovar"
      className={nota.divergencias ? "botao secundario" : "botao"}
      disabled={semTexto || soGestor || decisao.isPending}
      onClick={() => decisao.mutate("aprovada")}
    >
      Aprovar nota
    </button>
  );
  const contestar = (
    <button
      key="contestar"
      className={nota.divergencias ? "botao" : "botao secundario"}
      disabled={semTexto || decisao.isPending}
      onClick={() => decisao.mutate("contestada")}
    >
      Contestar nota
    </button>
  );

  return (
    <>
      <Link to="/" className="voltar">
        Todas as notas
      </Link>
      <div className="cabecalho">
        <div>
          <h1>Nota {nota.numero}</h1>
          <p>{nota.fornecedor}</p>
        </div>
        {!pendente && (
          <span className={`carimbo ${nota.status} ${decisao.isSuccess ? "batendo" : ""}`}>
            {nomeStatus[nota.status]}
          </span>
        )}
        <dl>
          <div>
            <dt>Emissão</dt>
            <dd>{data(nota.data_emissao)}</dd>
          </div>
          <div>
            <dt>Pedido</dt>
            <dd>{nota.pedido ?? "Não informado"}</dd>
          </div>
          <div>
            <dt>Total da nota</dt>
            <dd>{moeda(nota.valor_total)}</dd>
          </div>
        </dl>
      </div>

      <Comparacao nota={nota} />

      <div className="colunas">
        <div>
          <section>
            <h2>Divergências</h2>
            {nota.lista_divergencias.length === 0 ? (
              <p className="marcador bom">Preços e quantidades conferem.</p>
            ) : (
              <ul className="divergencias">
                {nota.lista_divergencias.map((d, i) => (
                  <li key={i}>
                    <div>
                      <b>{nomeDivergencia(d.tipo)}</b>
                      <p>{d.descricao}</p>
                    </div>
                    <strong>{moeda(d.valor_impacto)}</strong>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            <div className="linha">
              <h2>Análise do agente</h2>
              {pendente && execucao && (
                <button
                  className="botao-texto"
                  disabled={analise.isPending}
                  onClick={() => analise.mutate()}
                >
                  {analise.isPending ? "Analisando…" : "Analisar de novo"}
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
            ) : pendente ? (
              <>
                <p className="convite">
                  O agente consulta o pedido, as entregas e as compras anteriores, e sugere o que
                  fazer. A decisão continua sendo sua.
                </p>
                <button
                  className="botao"
                  disabled={analise.isPending}
                  onClick={() => analise.mutate()}
                >
                  {analise.isPending ? "Analisando…" : "Analisar nota"}
                </button>
              </>
            ) : (
              <p className="convite">Esta nota foi decidida sem análise do agente.</p>
            )}
          </section>
        </div>

        <aside className="canhoto">
          <h2>Decisão</h2>
          {pendente ? (
            <>
              <label>
                Justificativa
                <textarea
                  rows={4}
                  maxLength={1000}
                  value={justificativa}
                  onChange={(e) => setJustificativa(e.target.value)}
                  aria-describedby="ajuda-decisao"
                />
              </label>
              <p id="ajuda-decisao" className="ajuda">
                {soGestor
                  ? "Só um gestor pode aprovar notas com divergências."
                  : "Escreva o motivo para liberar os botões. Ele fica no histórico."}
              </p>
              {nota.divergencias > 0 ? [contestar, aprovar] : [aprovar, contestar]}
              {decisao.error && (
                <p className="erro" role="alert">
                  {decisao.error.message}
                </p>
              )}
            </>
          ) : (
            nota.aprovacoes.map((a, i) => (
              <div key={i}>
                <p>
                  <b>{nomeStatus[a.decisao]}</b> por {a.usuario} em {data(a.criado_em)}
                </p>
                <blockquote>{a.justificativa}</blockquote>
              </div>
            ))
          )}
        </aside>
      </div>
    </>
  );
}
