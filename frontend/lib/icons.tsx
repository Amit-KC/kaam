import {
  AirVent,
  Briefcase,
  Hammer,
  PaintRoller,
  Wrench,
  Zap,
  type LucideIcon,
  type LucideProps,
} from "lucide-react";
import { createElement } from "react";

// Category icons are stored by lucide name in the API (`category.icon`).
const ICONS: Record<string, LucideIcon> = { Wrench, Zap, AirVent, Hammer, PaintRoller };

export function CategoryIcon({ name, ...props }: { name?: string } & LucideProps) {
  return createElement((name && ICONS[name]) || Briefcase, { "aria-hidden": true, ...props });
}
