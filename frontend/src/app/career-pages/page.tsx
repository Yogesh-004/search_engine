"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";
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
import { Label } from "@/components/ui/label";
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
import type { CareerPage } from "@/lib/types";

export default function CareerPagesPage() {
  const [pages, setPages] = useState<CareerPage[] | null>(null);
  const [companyName, setCompanyName] = useState("");
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setPages(await api.careerPages());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load pages");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const addPage = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const detected = await api.detectCareerPage(url);
      const company = await api.createCompany({
        name: companyName,
        career_url: url,
        website: detected.final_url,
      });
      await api.addCareerPage({
        company_id: company.id,
        url,
        ats_type_id: detected.ats_slug ? undefined : undefined,
      });
      setCompanyName("");
      setUrl("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add page");
    } finally {
      setBusy(false);
    }
  };

  const check = async (id: number) => {
    setBusy(true);
    try {
      await api.checkCareerPage(id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold">Career Pages</h1>
          <p className="text-sm text-muted-foreground">
            Company career pages monitored by the scheduler. Adding a page
            auto-detects its ATS and creates the company record.
          </p>
        </div>

        <form onSubmit={addPage} className="flex items-end gap-3">
          <div className="flex-1 space-y-2">
            <Label htmlFor="company-name">Company name</Label>
            <Input
              id="company-name"
              required
              placeholder="Acme AI"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
            />
          </div>
          <div className="flex-1 space-y-2">
            <Label htmlFor="page-url">Career page URL</Label>
            <Input
              id="page-url"
              type="url"
              required
              placeholder="https://careers.acme.com/jobs"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={busy}>
            <Plus className="mr-1 size-4" />
            Add page
          </Button>
        </form>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {!pages && !error && (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-14 w-full" />
            ))}
          </div>
        )}

        {pages && pages.length === 0 && (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No career pages monitored yet.
            </CardContent>
          </Card>
        )}

        {pages && pages.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{pages.length} pages</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Company</TableHead>
                    <TableHead>URL</TableHead>
                    <TableHead>ATS</TableHead>
                    <TableHead>Polling</TableHead>
                    <TableHead>Last check</TableHead>
                    <TableHead />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {pages.map((page) => (
                    <TableRow key={page.id}>
                      <TableCell className="font-medium">
                        {page.company_name || `#${page.company_id}`}
                      </TableCell>
                      <TableCell className="max-w-72 truncate">
                        <a
                          href={page.url}
                          target="_blank"
                          rel="noreferrer"
                          className="hover:underline"
                        >
                          {page.url}
                        </a>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary">{page.ats_slug || "unknown"}</Badge>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {page.check_interval_seconds}s
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {timeAgo(page.last_checked_at)}
                        {page.last_status === "failed" && (
                          <Badge variant="destructive" className="ml-2 text-[10px]">
                            failed
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void check(page.id)}
                          disabled={busy}
                        >
                          Check now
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
