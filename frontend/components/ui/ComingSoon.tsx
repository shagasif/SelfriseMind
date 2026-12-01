import Link from "next/link";
import { Card } from "@/components/ui/Card";

export function ComingSoon({
  title,
  phase,
  description,
}: {
  title: string;
  phase: string;
  description: string;
}) {
  return (
    <Card className="max-w-2xl">
      <span className="inline-flex items-center rounded-full bg-[#899B86]/20 px-3 py-1 text-xs font-semibold text-[#3F5D3C]">
        {phase} · Coming Soon
      </span>
      <h1 className="mt-4 text-2xl font-bold text-[#633D55]">{title}</h1>
      <p className="mt-2 text-sm text-[#4B3A44] leading-relaxed">{description}</p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link
          href="/workspaces"
          className="inline-flex items-center rounded-lg bg-[#633D55] px-4 py-2 text-sm font-medium text-white hover:bg-[#513046]"
        >
          Go to My Workspaces
        </Link>
        <Link
          href="/dashboard"
          className="inline-flex items-center rounded-lg border border-[#633D55]/30 bg-white px-4 py-2 text-sm font-medium text-[#633D55] hover:bg-[#F5EFEC]"
        >
          Back to Dashboard
        </Link>
      </div>
    </Card>
  );
}
