import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "outline" | "danger";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

const VARIANT_CLASSES: Record<Variant, string> = {
  primary:
    "bg-[#633D55] text-white hover:bg-[#513046] border border-transparent",
  secondary:
    "bg-[#899B86] text-white hover:bg-[#768873] border border-transparent",
  outline:
    "bg-white text-[#633D55] border border-[#633D55]/30 hover:bg-[#F5EFEC]",
  danger:
    "bg-[#8B2635] text-white hover:bg-[#731D2A] border border-transparent",
};

export function Button({
  variant = "primary",
  className = "",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-medium transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${className}`}
      {...props}
    />
  );
}
