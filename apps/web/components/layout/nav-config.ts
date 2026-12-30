import {
  Building2,
  ChartColumnBig,
  GitCompareArrows,
  Layers,
  LayoutDashboard,
  Ruler,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";

export interface WorkspaceNavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
}

export const WORKSPACE_NAV: WorkspaceNavItem[] = [
  {
    label: "Overview",
    href: "/",
    icon: LayoutDashboard,
    description: "Project KPIs, model health, quantities, and recent revisions",
  },
  {
    label: "Projects",
    href: "/projects",
    icon: Building2,
    description: "Project registry, linked BIM models, and IFC ingestion",
  },
  {
    label: "Model Explorer",
    href: "/models",
    icon: Layers,
    description: "Filter elements by category, level, and type and inspect properties",
  },
  {
    label: "Quantities & Cost",
    href: "/quantities",
    icon: Ruler,
    description: "Traceable IFC quantity takeoff with canonical units",
  },
  {
    label: "Quality & Validation",
    href: "/quality",
    icon: ShieldCheck,
    description: "Information requirement checks and model quality findings",
  },
  {
    label: "Model Versions",
    href: "/versions",
    icon: GitCompareArrows,
    description: "Revision history and version-to-version comparison",
  },
  {
    label: "Analytics",
    href: "/analytics",
    icon: ChartColumnBig,
    description: "Cross-category distributions, levels, and material breakdown",
  },
];
