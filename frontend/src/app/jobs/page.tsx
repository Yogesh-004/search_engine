"use client";

import { useCallback, useEffect, useState } from "react";
import { ExternalLink, Search } from "lucide-react";
import { DashboardShell } from "@/components/dashboard-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { formatDate, formatSalary } from "@/lib/format";
import type { Job } from "@/lib/types";

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [query, setQuery] = useState("");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (q: string, remote: boolean) => {
    setJobs(null);
    setError(null);
    try {
      const params: Record<string, string> = { limit: "100" };
      if (q) params.q = q;
      if (remote) params.remote = "true";
      setJobs(await api.jobs(params));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load jobs");
    }
  }, []);

  useEffect(() => {
    void load("", false);
  }, [load]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    void load(query, remoteOnly);
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Jobs</h1>
          <p className="text-sm text-muted-foreground">
            Collected from all connected sources.
          </p>
        </div>

        <form onSubmit={submit} className="flex gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              className="pl-9"
              placeholder="Search title, company, skills…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <Button
            type="button"
            variant={remoteOnly ? "default" : "outline"}
            onClick={() => {
              const next = !remoteOnly;
              setRemoteOnly(next);
              void load(query, next);
            }}
          >
            Remote only
          </Button>
          <Button type="submit">Search</Button>
        </form>

        {error && <p className="text-sm text-destructive">{error}</p>}

        {!jobs && !error && (
          <div className="space-y-2">
            {Array.from({ length: 8 }).map((_, i) => (
              <Skeleton key={i} className="h-14 w-full" />
            ))}
          </div>
        )}

        {jobs && jobs.length === 0 && (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No jobs yet. Start the pipeline or sync a source from the Sources page.
            </CardContent>
          </Card>
        )}

        {jobs && jobs.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                {jobs.length} job{jobs.length === 1 ? "" : "s"}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Title</TableHead>
                    <TableHead>Company</TableHead>
                    <TableHead>Location</TableHead>
                    <TableHead>Salary</TableHead>
                    <TableHead>Skills</TableHead>
                    <TableHead>Posted</TableHead>
                    <TableHead />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {jobs.map((job) => (
                    <TableRow key={job.id}>
                      <TableCell className="font-medium">{job.title}</TableCell>
                      <TableCell>{job.company_name}</TableCell>
                      <TableCell className="text-muted-foreground">
                        {job.remote ? "🌍 " : ""}
                        {job.location || "—"}
                      </TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">
                        {formatSalary(
                          job.salary_min,
                          job.salary_max,
                          job.salary_currency,
                        )}
                      </TableCell>
                      <TableCell>
                        <div className="flex max-w-56 flex-wrap gap-1">
                          {job.skills.slice(0, 4).map((skill) => (
                            <Badge key={skill} variant="secondary" className="text-[10px]">
                              {skill}
                            </Badge>
                          ))}
                          {job.skills.length > 4 && (
                            <Badge variant="outline" className="text-[10px]">
                              +{job.skills.length - 4}
                            </Badge>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDate(job.published_at)}
                      </TableCell>
                      <TableCell>
                        {job.apply_url && (
                          <Button
                            variant="ghost"
                            size="icon"
                            render={
                              <a href={job.apply_url} target="_blank" rel="noreferrer" />
                            }
                          >
                            <ExternalLink className="size-4" />
                          </Button>
                        )}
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
