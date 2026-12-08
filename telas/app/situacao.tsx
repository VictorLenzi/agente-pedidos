import { STATUS } from "@/lib/formato";

export const Situacao = ({ status }: { status: string }) => (
  <span className={`etiqueta ${status}`}>{STATUS[status] ?? status}</span>
);
