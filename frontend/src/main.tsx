import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import "@fontsource-variable/archivo/wdth.css";
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { api, sair, temToken } from "./api";
import { Marca } from "./Marca";
import { Login } from "./paginas/Login";
import { Nota } from "./paginas/Nota";
import { Notas } from "./paginas/Notas";
import "./estilo.css";

const cliente = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

function App() {
  const [logado, setLogado] = useState(temToken);
  const { data: usuario } = useQuery({ queryKey: ["eu"], queryFn: api.eu, enabled: logado });

  if (!logado) return <Login aoEntrar={() => setLogado(true)} />;

  return (
    <>
      <header className="topo">
        <Link to="/" className="marca">
          <Marca />
          Confere NF
        </Link>
        {usuario && (
          <span className="usuario">
            {usuario.nome}
            <small>{usuario.perfil === "gestor" ? "Gestor" : "Analista"}</small>
          </span>
        )}
        <button className="botao-texto" onClick={sair}>
          Sair
        </button>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Notas />} />
          <Route path="/notas/:id" element={<Nota perfil={usuario?.perfil} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={cliente}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
