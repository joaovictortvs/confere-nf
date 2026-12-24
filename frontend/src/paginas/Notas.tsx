import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, data, moeda, type Indicadores, type Status } from "../api";
import { nomeDivergencia, nomeStatus } from "../textos";

const FILTROS: [Status | "", string][] = [
  ["pendente", "Pendentes"],
  ["contestada", "Contestadas"],
  ["aprovada", "Aprovadas"],
  ["", "Todas"],
];

function Resumo({ painel }: { painel: Indicadores }) {
  const { pendentes, pendentes_com_divergencia: comProblema } = painel;
  return (
    <div className="resumo">
      {comProblema > 0 ? (
        <>
          <h1>
            {moeda(painel.valor_em_divergencia)} <span>em divergência</span>
          </h1>
          <p>
            {comProblema} de {pendentes} {pendentes === 1 ? "nota pendente" : "notas pendentes"}{" "}
            {comProblema === 1 ? "precisa" : "precisam"} de atenção.
          </p>
        </>
      ) : (
        <>
          <h1>{pendentes ? "Tudo confere até aqui" : "Nenhuma nota esperando"}</h1>
          <p>
            {pendentes
              ? `${pendentes} ${pendentes === 1 ? "nota pronta" : "notas prontas"} para aprovar.`
              : "Envie o XML de uma nota para compará-la com o pedido e o recebimento."}
          </p>
        </>
      )}
      {painel.valor_contestado > 0 && (
        <p>{moeda(painel.valor_contestado)} já contestados com fornecedores.</p>
      )}
    </div>
  );
}

export function Notas() {
  const [filtro, setFiltro] = useState<Status | "">("pendente");
  const [arrastando, setArrastando] = useState(false);
  const [falhas, setFalhas] = useState<string[]>([]);
  const campo = useRef<HTMLInputElement>(null);
  const navegar = useNavigate();
  const cache = useQueryClient();
  const painel = useQuery({ queryKey: ["indicadores"], queryFn: api.indicadores });
  const notas = useQuery({ queryKey: ["notas", filtro], queryFn: () => api.notas(filtro) });

  const envio = useMutation({
    mutationFn: async (arquivos: File[]) => {
      // Um de cada vez e em ordem: a nota repetida é a que chega depois.
      const ordenados = [...arquivos].sort((a, b) => a.name.localeCompare(b.name));
      const ids: number[] = [];
      const erros: string[] = [];
      for (const arquivo of ordenados) {
        try {
          ids.push((await api.enviar(arquivo)).id);
        } catch (erro) {
          erros.push(`${arquivo.name}: ${(erro as Error).message}`);
        }
      }
      return { ids, erros };
    },
    onSuccess: ({ ids, erros }, arquivos) => {
      setFalhas(erros);
      cache.invalidateQueries({ queryKey: ["notas"] });
      cache.invalidateQueries({ queryKey: ["indicadores"] });
      if (arquivos.length === 1 && ids.length === 1) navegar(`/notas/${ids[0]}`);
      else if (ids.length) setFiltro("pendente");
    },
  });

  const enviar = (lista: FileList | null) => {
    if (lista?.length && !envio.isPending) envio.mutate([...lista]);
  };
  const soltar = (e: DragEvent) => {
    e.preventDefault();
    setArrastando(false);
    enviar(e.dataTransfer.files);
  };

  return (
    <>
      <div className="abertura">
        {painel.data ? <Resumo painel={painel.data} /> : <div className="resumo" />}
        <div
          className={`envio ${arrastando ? "ativo" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={soltar}
        >
          <input
            ref={campo}
            type="file"
            accept=".xml"
            multiple
            hidden
            aria-label="Arquivos XML das notas"
            onChange={(e) => {
              enviar(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            className="botao"
            onClick={() => campo.current?.click()}
            disabled={envio.isPending}
          >
            {envio.isPending ? "Conferindo…" : "Enviar XML"}
          </button>
          <p>ou arraste um ou mais arquivos para cá</p>
        </div>
      </div>

      {falhas.length > 0 && (
        <div className="erro" role="alert">
          {falhas.map((f) => (
            <p key={f}>{f}</p>
          ))}
        </div>
      )}
      {painel.error && <p className="erro">{painel.error.message}</p>}

      <div className="filtros" role="group" aria-label="Filtrar por situação">
        {FILTROS.map(([valor, nome]) => (
          <button key={nome} aria-pressed={filtro === valor} onClick={() => setFiltro(valor)}>
            {nome}
          </button>
        ))}
      </div>

      {notas.error && <p className="erro">{notas.error.message}</p>}
      {notas.isPending && <p className="vazio">Carregando notas…</p>}
      {notas.data?.length === 0 && (
        <p className="vazio">
          Nenhuma nota nesta lista. Para testar, envie os arquivos da pasta “exemplos”.
        </p>
      )}
      {!!notas.data?.length && (
        <div className="rolagem">
          <table className="lista">
            <thead>
              <tr>
                <th>Nota</th>
                <th>Fornecedor</th>
                <th>Conferência</th>
                <th className="num">Em divergência</th>
                <th className="num">Valor da nota</th>
                {filtro === "" && <th>Situação</th>}
              </tr>
            </thead>
            <tbody>
              {notas.data.map((n) => (
                <tr key={n.id}>
                  <td>
                    <Link to={`/notas/${n.id}`}>{n.numero}</Link>
                    <small>{data(n.data_emissao)}</small>
                  </td>
                  <td>
                    {n.fornecedor}
                    <small>{n.pedido ? `Pedido ${n.pedido}` : "Pedido não informado"}</small>
                  </td>
                  <td>
                    {n.tipos_divergencia.length ? (
                      <span className="marcador ruim">
                        {n.tipos_divergencia.map(nomeDivergencia).join(", ")}
                      </span>
                    ) : (
                      <span className="marcador bom">Tudo confere</span>
                    )}
                  </td>
                  <td className="num">
                    {n.divergencias ? moeda(n.valor_divergencia) : <span className="nada">–</span>}
                  </td>
                  <td className="num forte">{moeda(n.valor_total)}</td>
                  {filtro === "" && <td>{nomeStatus[n.status]}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
