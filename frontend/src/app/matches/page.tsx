"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-context";
import { DashboardShell } from "@/components/dashboard-shell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import {
  formatDate,
  formatSalary,
  priorityBadge,
} from "@/lib/format";
import type { MatchResult } from "@/lib/types";

export default function MatchesPage() {
  const { user } = useAuth();
  const [matches, setMatches] = useState<MatchResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (userId: number) => {
    setMatches(null);
    setError(null);
    try {
      setMatches(await api.matches(userId, 0, 50));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load matches");
    }
  }, []);

  useEffect(() => {
    if (user) void load(user.id);
  }, [user, load]);

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Matches</h1>
          <p className="text-sm text-muted-foreground">
            Top-scoring jobs for your profile (embedding 40% · skills 25% ·
            filters 20% · seniority 15%).
          </p>
        </div>

        {error && (
          <Card>
            <CardHeader>
              <CardTitle>Unable to load matches</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              {error}. Make sure your profile has skills and an embedding.
            </CardContent>
          </Card>
        )}

        {!matches && !error && (
          <div className="space-y-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-28 w-full" />
            ))}
          </div>
        )}

        {matches && matches.length === 0 && (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No matches yet. Update your profile in the AI pipeline first.
            </CardContent>
          </Card>
        )}

        {matches?.map((match) => {
          const badge = priorityBadge(match.priority);
          return (
            <Card key={match.job.id}>
              <CardContent className="space-y-3 pt-6">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="font-semibold">{match.job.title}</div>
                    <div className="text-sm text-muted-foreground">
                      {match.job.company_name} · {match.job.remote ? "Remote" : match.job.location || "—"} ·{" "}
                      {formatSalary(
                        match.job.salary_min,
                        match.job.salary_max,
                        match.job.salary_currency,
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge variant={badge.variant}>{badge.label}</Badge>
                    <div className="text-right">
                      <div className="text-xl font-bold">{Math.round(match.score)}%</div>
                      <div className="text-[10px] text-muted-foreground">match</div>
                    </div>
                  </div>
                </div>

                <Progress value={match.score} className="h-2" />

                <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-muted-foreground">
                  <span>Embedding {Math.round(match.breakdown.embedding * 100)}%</span>
                  <span>Skills {Math.round(match.breakdown.skills * 100)}%</span>
                  <span>Filters {Math.round(match.breakdown.filters * 100)}%</span>
                  <span>Seniority {Math.round(match.breakdown.seniority * 100)}%</span>
                  <span>Interview {match.interview_difficulty.toFixed(1)}/5</span>
                  <span>Posted {formatDate(match.job.published_at)}</span>
                </div>

                {match.missing_skills.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1 text-xs">
                    <span className="text-muted-foreground">Missing:</span>
                    {match.missing_skills.map((skill) => (
                      <Badge key={skill} variant="outline" className="text-[10px]">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                )}

                {match.job.apply_url && (
                  <Button
                    size="sm"
                    variant="outline"
                    render={
                      <a href={match.job.apply_url} target="_blank" rel="noreferrer" />
                    }
                  >
                    Apply
                  </Button>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </DashboardShell>
  );
}