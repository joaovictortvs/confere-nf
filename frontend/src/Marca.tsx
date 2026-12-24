/** Três vias sobrepostas: pedido, recebimento e nota. */
export function Marca() {
  return (
    <svg className="simbolo" viewBox="0 0 28 28" aria-hidden="true">
      <rect x="10" y="2" width="15" height="19" rx="1.5" fill="var(--via-pedido)" />
      <rect x="6.5" y="4.5" width="15" height="19" rx="1.5" fill="var(--via-recebido)" />
      <rect x="3" y="7" width="15" height="19" rx="1.5" fill="#fff" />
      <path d="M6.5 16.5l3 3 5-6" fill="none" stroke="var(--carbono)" strokeWidth="2.4" />
    </svg>
  );
}
