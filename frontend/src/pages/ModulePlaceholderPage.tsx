import type { ComponentType } from "react";
import { EmptyState } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface ModulePlaceholderPageProps {
  title: string;
  description: string;
  badge: string;
  icon: ComponentType<{ className?: string }>;
  emptyTitle: string;
  emptyDescription: string;
  readinessItems: string[];
}

export function ModulePlaceholderPage({
  title,
  description,
  badge,
  icon,
  emptyTitle,
  emptyDescription,
  readinessItems,
}: ModulePlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <PageHeader title={title} description={description} badge={badge} />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Module Foundation</CardTitle>
            <CardDescription>
              Architecture is provisioned. Engine logic and live integrations will land in future
              sections.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              icon={icon}
              title={emptyTitle}
              description={emptyDescription}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Readiness Checklist</CardTitle>
            <CardDescription>Foundation capabilities wired for this module</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2.5 text-sm text-muted-foreground">
              {readinessItems.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
