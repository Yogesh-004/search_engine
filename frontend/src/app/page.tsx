"use client";

import {
  Building2,
  Briefcase,
  Radio,
  Sparkles,
  TrendingUp,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatNumber } from "@/lib/format";
import { api } from "@/lib/api";
import { useEffect, useState } from "react";

interface Stat {
  label: string;
  value: number;
  icon: LucideIcon;
  hint: string;
}

function StatCard({ stat }: { stat: Stat }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {stat.label}
        </CardTitle>
        <stat.icon className="size-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{formatNumber(stat.value)}</div>
        <p className="text-xs text-muted-foreground">{stat.hint}</p>
      </CardContent>
    </Card>
  );
}

export default function OverviewPage() {
  const [overview, setOverview] = useState<Stat[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .overview()
      .then((data) => {
        setOverview([
          { label: "Total jobs", value: data.total_jobs, icon: Briefcase, hint: "in database" },
          { label: "Jobs today", value: data.jobs_today, icon: TrendingUp, hint: "last 24h" },
          { label: "Sources", value: data.sources, icon: Workflow, hint: "active connectors" },
          { label: "Companies", value: data.new_companies, icon: Building2, hint: "tracked" },
          { label: "Career pages", value: data.careertrackers, icon: Radio, hint: "monitored" },
          { label: "Pending notifications", value: data.pending_notifications, icon: Sparkles, hint: "in queue" },
        ]);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed"));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Overview</h1>
        <p className="text-sm text-muted-foreground">
          Job collection, AI processing and matching at a glance.
        </p>
      </div>

      {error && (
        <Card>
          <CardHeader>
            <CardTitle>Unable to load data</CardTitle>
            <CardDescription>
              {error} — is the API gateway running on :8000?
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {!overview && !error && (
        <div className="grid grid-cols-2 gap-6 md:grid-cols-3 xl:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      )}

      {overview && (
        <div className="grid grid-cols-2 gap-6 md:grid-cols-3 xl:grid-cols-6">
          {overview.map((stat) => (
            <StatCard key={stat.label} stat={stat} />
          ))}
        </div>
      )}
    </div>
  );
}
