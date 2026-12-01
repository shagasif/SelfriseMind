import type { ReactNode } from "react";

export function Card({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`rounded-2xl bg-white border border-[#D8C8C0] shadow-sm p-6 ${className}`}
    >
      {children}
    </div>
  );
}
