import Image from "next/image";
import Link from "next/link";

import { BrandLockup, BrandMark } from "@/components/brand/brand-logo";
import { Button } from "@/components/ui/button";

export default function LoginPage() {
  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden px-4 py-10">
      <Image
        src="/branding/backgrounds/bg-dark-architectural.svg"
        alt=""
        aria-hidden="true"
        width={1920}
        height={1080}
        unoptimized
        className="pointer-events-none absolute inset-0 hidden h-full w-full object-cover dark:block"
      />
      <Image
        src="/branding/backgrounds/bg-light-architectural.svg"
        alt=""
        aria-hidden="true"
        width={1920}
        height={1080}
        unoptimized
        className="pointer-events-none absolute inset-0 block h-full w-full object-cover dark:hidden"
      />

      <div className="relative z-10 grid w-full max-w-4xl overflow-hidden rounded-2xl border border-border bg-surface shadow-modal md:grid-cols-[1.15fr_1fr]">
        <div className="flex min-h-[360px] flex-col justify-between bg-[#110F1C] px-8 py-10 text-[#F3F1ED]">
          <div>
            <BrandLockup width={256} onDarkSurface />
            <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-[#A4A0BA]">
              BIM Project Intelligence Platform
            </p>
          </div>

          <ul className="mt-10 space-y-2.5 text-xs text-[#F3F1ED]" aria-label="Brand pillars">
            {["Architecture & BIM", "Data & Intelligence", "Project & Build"].map((pillar) => (
              <li key={pillar} className="flex items-center gap-2.5">
                <span className="size-1.5 shrink-0 rotate-45 bg-[#8B5CF6]" aria-hidden="true" />
                <span>{pillar}</span>
              </li>
            ))}
          </ul>

          <p className="mt-8 text-[11px] text-[#A4A0BA]">Local alpha pre-release · v0.2.0-alpha.1</p>
        </div>

        <div className="flex flex-col justify-center p-8">
          <BrandMark size={40} className="mb-4 rounded-xl" />
          <h1 className="text-xl font-semibold tracking-tight text-foreground">REKA Workspace Access</h1>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            Authentication is not enabled in this local development build. Open the workspace directly.
          </p>
          <Button asChild size="lg" className="mt-6 w-full">
            <Link href="/">Continue to Project Overview</Link>
          </Button>
          <p className="mt-4 text-xs text-muted-foreground">
            Single-user local session · BIM Project Intelligence Platform
          </p>
        </div>
      </div>
    </div>
  );
}
