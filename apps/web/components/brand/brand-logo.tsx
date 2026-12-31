import Image from "next/image";

import { cn } from "@/lib/utils/cn";

const LOGO_RATIO = 320 / 800;

export function BrandLockup({
  width = 200,
  onDarkSurface = false,
  className,
}: {
  width?: number;
  onDarkSurface?: boolean;
  className?: string;
}) {
  const height = Math.round(width * LOGO_RATIO);
  if (onDarkSurface) {
    return (
      <Image
        src="/branding/logo/REKA-primary-dark.svg"
        alt="REKA"
        width={width}
        height={height}
        unoptimized
        style={{ width, height: "auto", aspectRatio: "5 / 2" }}
        className={cn("block max-w-none select-none", className)}
      />
    );
  }
  return (
    <>
      <Image
        src="/branding/logo/REKA-primary-dark.svg"
        alt="REKA"
        width={width}
        height={height}
        unoptimized
        style={{ width, height: "auto", aspectRatio: "5 / 2" }}
        className={cn("hidden max-w-none select-none dark:block", className)}
      />
      <Image
        src="/branding/logo/REKA-primary-light.svg"
        alt="REKA"
        width={width}
        height={height}
        unoptimized
        style={{ width, height: "auto", aspectRatio: "5 / 2" }}
        className={cn("block max-w-none select-none dark:hidden", className)}
      />
    </>
  );
}

export function BrandMark({
  size = 32,
  variant = "app-icon",
  alt = "",
  className,
}: {
  size?: number;
  variant?: "app-icon" | "monogram" | "favicon-simplified";
  alt?: string;
  className?: string;
}) {
  const src =
    variant === "monogram"
      ? "/branding/logo/REKA-monogram.svg"
      : variant === "favicon-simplified"
        ? "/branding/icons/favicon-simplified.svg"
        : "/branding/icons/REKA-app-icon-512.svg";
  return (
    <Image
      src={src}
      alt={alt}
      aria-hidden={alt === "" ? true : undefined}
      width={size}
      height={size}
      unoptimized
      style={{ width: size, height: size }}
      className={cn("shrink-0 select-none rounded-md", className)}
    />
  );
}
