import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { entrar } from "../api";
import { Marca } from "../Marca";

// Contas fictícias criadas pelo seed, com senha pública no README.
const DEMONSTRACAO = [
  ["gestor@demo.com", "Entrar como gestor"],
  ["analista@demo.com", "Entrar como analista"],
];

export function Login({ aoEntrar }: { aoEntrar: () => void }) {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const login = useMutation({
    mutationFn: (conta: { email: string; senha: string }) => entrar(conta.email, conta.senha),
    onSuccess: aoEntrar,
  });

  return (
    <main className="login">
      <section className="login-formulario">
        <p className="login-marca">
          <Marca />
          Confere NF
        </p>
        <h1>Pague só o que foi pedido e entregue.</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            login.mutate({ email, senha });
          }}
        >
          <label>
            E-mail
            <input
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Senha
            <input
              type="password"
              autoComplete="current-password"
              required
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
            />
          </label>
          {login.error && (
            <p className="erro" role="alert">
              {login.error.message}
            </p>
          )}
          <button className="botao" disabled={login.isPending}>
            {login.isPending ? "Entrando…" : "Entrar"}
          </button>
        </form>
        <div className="login-demo">
          <p>Só quer conhecer? Use uma conta de demonstração.</p>
          {DEMONSTRACAO.map(([conta, nome]) => (
            <button
              key={conta}
              className="botao secundario"
              disabled={login.isPending}
              onClick={() => login.mutate({ email: conta, senha: "demo1234" })}
            >
              {nome}
            </button>
          ))}
        </div>
      </section>

      <section className="vias" aria-hidden="true">
        <div className="via pedido">
          <b>Pedido</b>
          <span>
            Toner preto <i>50 un.</i>
          </span>
          <span>
            Combinado <i>R$ 100,00</i>
          </span>
        </div>
        <div className="via recebido">
          <b>Recebimento</b>
          <span>
            Toner preto <i>50 un.</i>
          </span>
          <span>
            Conferido em <i>06/12</i>
          </span>
        </div>
        <div className="via nota">
          <b>Nota fiscal 202</b>
          <span>
            Toner preto <i>50 un.</i>
          </span>
          <span>
            Cobrado <i className="caneta">R$ 112,00</i>
          </span>
        </div>
      </section>
    </main>
  );
}
