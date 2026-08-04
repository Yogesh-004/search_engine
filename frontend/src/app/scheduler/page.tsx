"use client";

import { useCallback, useEffect, useState } from "react";
import { Play } from "lucide-react";
import { DashboardShell } from "@/components/dashboard-shell";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { SchedulerRun, SchedulerStatus } from "@/lib/types";

export default function SchedulerPage() {
  const [status, setStatus] = useState<SchedulerStatus | null>(null);
  const [runs, setRuns] = useState<SchedulerRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setStatus(await api.schedulerStatus());
      setRuns(await api.schedulerRuns());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load scheduler");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const triggerPages = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.triggerPages();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Trigger failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Scheduler</h1>
          <p className="text-sm text-muted-foreground">
            Celery beat dispatch — career pages every 30s, per-source cadence by
            priority (P1 30s … P4 30m).
          </p>
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {!status && !error && (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-16 w-full" />
            ))}
          </div>
        )}

        {status && (
          <div className="grid grid-cols-3 gap-6">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-muted-foreground">
                  Due career pages
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold">{status.due_pages}</div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-muted-foreground">
                  Due sources
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold">{status.due_sources}</div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-muted-foreground">
                  Next wake-up
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold">
                  {status.wakeup_after != null ? `${status.wakeup_after}s` : "—"}
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        <div className="flex justify-end">
          <Button onClick={() => void triggerPages()} disabled={busy}>
            <Play className="mr-1 size-4" />
            Trigger due pages now
          </Button>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent runs</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                No scrape runs recorded yet.
              </p>
            ) : (
              <ul className="space-y-2 text-sm">
                {runs.map((run) => (
                  <li
                    key={run.run_id}
                    className="flex items-center justify-between rounded-md border px-3 py-2"
                  >
                    <div className="max-w-72 truncate font-medium">{run.url}</div>
                    <div className="flex items-center gap-3 text-muted-foreground">
                      <span className="text-xs">
                        {run.jobs_found} jobs · {timeAgo(run.started_at)}
                      </span>
                      <span
                        className={
                          run.status === "failed" ? "text-destructive" : "text-emerald-600"
                        }
                      >
                        {run.status}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}