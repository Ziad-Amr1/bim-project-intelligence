import type { ReactNode } from "react";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-[1600px] space-y-5">{children}</div>;
}
