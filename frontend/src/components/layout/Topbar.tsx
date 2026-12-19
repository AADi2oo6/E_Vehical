import { Menu, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface TopbarProps {
  onMenuClick: () => void;
  apiStatus: "checking" | "online" | "offline";
}

export function Topbar({ onMenuClick, apiStatus }: TopbarProps) {
  const statusVariant =
    apiStatus === "online" ? "success" : apiStatus === "offline" ? "warning" : "outline";
  const statusLabel =
    apiStatus === "online"
      ? "API Online"
      : apiStatus === "offline"
        ? "API Disconnected"
        : "Checking API…";

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/85 px-4 backdrop-blur-md lg:px-6">
      <div className="flex items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={onMenuClick}
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </Button>
        <div className="relative hidden w-72 sm:block md:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            placeholder="Search vehicles, deliveries, stations…"
            className="pl-9"
            aria-label="Global search"
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Badge variant={statusVariant} className="gap-1.5">
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              apiStatus === "online"
                ? "bg-emerald-400"
                : apiStatus === "offline"
                  ? "bg-amber-400"
                  : "bg-muted-foreground"
            }`}
          />
          {statusLabel}
        </Badge>
        <div className="flex h-8 w-8 items-center justify-center rounded-full border border-border bg-secondary text-xs font-semibold text-secondary-foreground">
          VR
        </div>
      </div>
    </header>
  );
}
