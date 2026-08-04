"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCcw } from "lucide-react";
import { DashboardShell } from "@/components/dashboard-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { JobSource } from "@/lib/types";

export default function SourcesPage() {
  const [sources, setSources] = useState<JobSource[] | null>(null);
  const [syncing, setSyncing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setSources(await api.jobSources());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sources");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const sync = async (slug: string) => {
    setSyncing(slug);
    setError(null);
    try {
      await api.syncSource(slug);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(null);
    }
  };

  const priorityLabel = (p: number) =>
    p === 1 ? "P1 · 30s" : p === 2 ? "P2 · 2m" : p === 3 ? "P3 · 10m" : "P4 · 30m";

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Sources</h1>
          <p className="text-sm text-muted-foreground">
            Job board connectors and ATS integrations with their polling cadence.
          </p>
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {!sources && !error && (
          <div className="space-y-2">
            {Array.from({ length: 10 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        )}

        {sources && sources.length === 0 && (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No sources seeded. Run the seed script to populate the registry.
            </CardContent>
          </Card>
        )}

        {sources && sources.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{sources.length} sources</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Source</TableHead>
                    <TableHead>Priority</TableHead>
                    <TableHead>Jobs found</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Last run</TableHead>
                    <TableHead className="text-right">Sync</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sources.map((source) => (
                    <TableRow key={source.id}>
                      <TableCell>
                        <div className="font-medium">{source.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {source.slug}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{priorityLabel(source.priority)}</Badge>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {source.jobs_found}
                      </TableCell>
                      <TableCell>
                        {source.last_status === "failed" ? (
                          <Badge variant="destructive">failed</Badge>
                        ) : source.last_status ? (
                          <Badge variant="default">{source.last_status}</Badge>
                        ) : (
                          <Badge variant="outline">never</Badge>
                        )}
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {timeAgo(source.last_run_at)}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={syncing === source.slug || !source.enabled}
                          onClick={() => void sync(source.slug)}
                        >
                          <RefreshCcw
                            className={`mr-1 size-3.5 ${
                              syncing === source.slug ? "animate-spin" : ""
                            }`}
                          />
                          {syncing === source.slug ? "Syncing…" : "Sync"}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardShell>
  );
}