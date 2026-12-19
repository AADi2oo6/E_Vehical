import { PageHeader } from "@/components/common/PageHeader";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { API_BASE_URL } from "@/lib/api";

export function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Inspect runtime configuration and environment variable references. Secrets are never stored in the frontend."
        badge="Environment"
      />

      <Card>
        <CardHeader>
          <CardTitle>Frontend Connection</CardTitle>
          <CardDescription>
            Configure via <code>frontend/.env</code> (copied from{" "}
            <code>frontend/.env.example</code>).
          </CardDescription>
        </CardHeader>
        <CardContent className="max-w-xl space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="api-base-url">VITE_API_BASE_URL</Label>
            <Input id="api-base-url" value={API_BASE_URL} readOnly />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="app-name">VITE_APP_NAME</Label>
            <Input
              id="app-name"
              value={import.meta.env.VITE_APP_NAME || "VoltRoute AI"}
              readOnly
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Backend Security Notes</CardTitle>
          <CardDescription>
            Required secrets must be supplied locally in <code>backend/.env</code>.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li>
              <code className="text-foreground">DATABASE_URL</code> — PostgreSQL + PostGIS
              connection URI.
            </li>
            <li>
              <code className="text-foreground">REDIS_URL</code> — Redis cache and job broker URI.
            </li>
            <li>
              <code className="text-foreground">JWT_SECRET_KEY</code> — Strong random secret
              generated locally.
            </li>
            <li>
              <code className="text-foreground">CORS_ORIGINS</code> — Allowed frontend origin list.
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
