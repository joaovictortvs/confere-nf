import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, data, moeda, type Status } from "../api";

const FILTROS: [Status | "", string][] = [
  ["pendente", "Pendentes"],
  ["contestada", "Contestadas"],
  ["aprovada", "Aprovadas"],
  ["", "Todas"],
];

export function Notas() {
  const [filtro, setFiltro] = useState<Status | "">("pendente");
  const arquivo = useRef<HTMLInputElement>(null);
  const navegar = useNavigate();
  const cache = useQueryClient();
  const painel = useQuery({ queryKey: ["indicadores"], queryFn: api.indicadores });
  const notas = useQuery({ queryKey: ["notas", filtro], queryFn: () => api.notas(filtro) });
  const envio = useMutation({
    mutationFn: api.enviar,
    onSuccess: (nota) => {
      cache.invalidateQueries({ queryKey: ["notas"] });
      cache.invalidateQueries({ queryKey: ["indicadores"] });
      navegar(`/notas/${nota.id}`);
    },
  });

  return (
    <>
      <div className="titulo">
        <h1>Notas fiscais</h1>
        <input
          ref={arquivo}
          type="file"
          accept=".xml"
          hidden
          aria-label="Arquivo XML da nota"
          onChange={(e) => {
            const escolhido = e.target.files?.[0];
            if (escolhido) envio.mutate(escolhido);
            e.target.value = "";
          }}
        />
        <button onClick={() => arquivo.current?.click()} disabled={envio.isPending}>
          {envio.isPending ? "Enviando…" : "Enviar XML"}
        </button>
      </div>
      {envio.error && (
        <p className="erro" role="alert">
          {envio.error.message}
        </p>
      )}

      {painel.data && (
        <dl className="indicadores">
          <div>
            <dt>Aguardando decisão</dt>
            <dd>{painel.data.pendentes}</dd>
          </div>
          <div>
            <dt>Com divergência</dt>
            <dd>{painel.data.pendentes_com_divergencia}</dd>
          </div>
          <div>
            <dt>Valor em divergência</dt>
            <dd>{moeda(painel.data.valor_em_divergencia)}</dd>
          </div>
          <div>
            <dt>Valor contestado</dt>
            <dd>{moeda(painel.data.valor_contestado)}</dd>
          </div>
        </dl>
      )}

      <div className="filtros" role="group" aria-label="Filtrar por situação">
        {FILTROS.map(([valor, nome]) => (
          <button key={nome} aria-pressed={filtro === valor} onClick={() => setFiltro(valor)}>
            {nome}
          </button>
        ))}
      </div>

      {notas.error && <p className="erro">{notas.error.message}</p>}
      {notas.isPending && <p className="vazio">Carregando…</p>}
      {notas.data?.length === 0 && (
        <p className="vazio">Nenhuma nota aqui. Envie um XML da pasta “exemplos” para começar.</p>
      )}
      {!!notas.data?.length && (
        <div className="rolagem">
          <table>
            <thead>
              <tr>
                <th>Nota</th>
                <th>Fornecedor</th>
                <th>Pedido</th>
                <th>Emissão</th>
                <th className="num">Valor</th>
                <th>Conferência</th>
                <th>Situação</th>
              </tr>
            </thead>
            <tbody>
              {notas.data.map((n) => (
                <tr key={n.id}>
                  <td>
                    <Link to={`/notas/${n.id}`}>{n.numero}</Link>
                  </td>
                  <td>{n.fornecedor}</td>
                  <td>{n.pedido ?? "—"}</td>
                  <td>{data(n.data_emissao)}</td>
                  <td className="num">{moeda(n.valor_total)}</td>
                  <td>
                    {n.divergencias ? (
                      <span className="selo ruim">
                        {n.divergencias} {n.divergencias === 1 ? "divergência" : "divergências"}
                      </span>
                    ) : (
                      <span className="selo bom">Confere</span>
                    )}
                  </td>
                  <td>{n.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
