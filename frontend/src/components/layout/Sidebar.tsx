import type { ComponentType } from "react";
import {
  BarChart3,
  BatteryCharging,
  CalendarClock,
  FlaskConical,
  LayoutDashboard,
  MapPin,
  Package,
  Route,
  Settings,
  Truck,
  Workflow,
  X,
  Zap,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

export interface NavItem {
  label: string;
  to: string;
  icon: ComponentType<{ className?: string }>;
  group: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard, group: "Operations" },
  { label: "Fleet", to: "/fleet", icon: Truck, group: "Operations" },
  { label: "Deliveries", to: "/deliveries", icon: Package, group: "Operations" },
  { label: "Allocation", to: "/allocation", icon: Workflow, group: "Optimization" },
  { label: "Route Optimizer", to: "/route-optimizer", icon: Route, group: "Optimization" },
  {
    label: "Battery Intelligence",
    to: "/battery-intelligence",
    icon: BatteryCharging,
    group: "Energy",
  },
  { label: "Charging Stations", to: "/charging-stations", icon: MapPin, group: "Energy" },
  { label: "Charging Scheduler", to: "/charging-scheduler", icon: CalendarClock, group: "Energy" },
  { label: "Simulation", to: "/simulation", icon: FlaskConical, group: "Insights" },
  { label: "Analytics", to: "/analytics", icon: BarChart3, group: "Insights" },
  { label: "Settings", to: "/settings", icon: Settings, group: "System" },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const groups = Array.from(new Set(NAV_ITEMS.map((item) => item.group)));

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-sidebar-border bg-sidebar transition-transform duration-200 lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/15 text-primary ring-1 ring-primary/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-foreground">VoltRoute AI</p>
              <p className="text-[11px] text-muted-foreground">EV Fleet Intelligence</p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
          {groups.map((group) => (
            <div key={group} className="space-y-1">
              <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/70">
                {group}
              </p>
              {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={onClose}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                        isActive
                          ? "bg-primary/15 text-primary ring-1 ring-primary/25"
                          : "text-muted-foreground hover:bg-accent hover:text-foreground",
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="border-t border-sidebar-border p-4">
          <div className="rounded-lg border border-border/80 bg-card/60 px-3 py-2.5">
            <p className="text-xs font-medium text-foreground">Foundation v0.1.0</p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              Optimization engines disabled in Section 1
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
