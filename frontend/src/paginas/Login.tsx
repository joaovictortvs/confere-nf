import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { entrar } from "../api";

export function Login({ aoEntrar }: { aoEntrar: () => void }) {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const login = useMutation({ mutationFn: () => entrar(email, senha), onSuccess: aoEntrar });

  return (
    <main className="login">
      <h1>Confere NF</h1>
      <p>Compare notas fiscais com pedidos e recebimentos antes de pagar.</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          login.mutate();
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
        <button disabled={login.isPending}>{login.isPending ? "Entrando…" : "Entrar"}</button>
      </form>
    </main>
  );
}
