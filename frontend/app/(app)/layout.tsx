import { Suspense, type ReactNode } from "react";
import { AppShell } from "@/components/layout/AppShell";

export default function ProtectedAppLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-[#F5EFEC]">
          <div className="rounded-xl bg-white border border-[#D8C8C0] px-6 py-4 text-sm text-[#633D55] shadow-sm">
            Loading your learning space...
          </div>
        </div>
      }
    >
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
