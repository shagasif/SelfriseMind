import type { ReactNode } from "react";

type Tone = "error" | "success" | "info";

const TONE_CLASSES: Record<Tone, string> = {
  error: "bg-[#FDF2F4] border-[#8B2635]/30 text-[#8B2635]",
  success: "bg-[#F2F6F1] border-[#899B86]/50 text-[#3F5D3C]",
  info: "bg-[#F7F3F1] border-[#D8C8C0] text-[#4B3A44]",
};

export function Alert({
  tone = "info",
  children,
  className = "",
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-xl border px-4 py-3 text-sm ${TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </div>
  );
}
