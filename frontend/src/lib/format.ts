export function formatSalary(
  min: number | null,
  max: number | null,
  currency: string | null,
): string {
  if (min === null && max === null) return "—";
  const fmt = (v: number) => {
    const value = currency === "INR" ? v : v;
    if (currency === "INR") {
      if (value >= 1_000_000) return `₹${(value / 1_000_000).toFixed(1)}M`;
      if (value >= 1_000) return `₹${(value / 1_000).toFixed(0)}K`;
    }
    return `${currency ? currency + " " : ""}${value.toLocaleString()}`;
  };
  if (min !== null && max !== null && min !== max) return `${fmt(min)} – ${fmt(max)}`;
  return fmt((min ?? max) as number);
}

export function formatNumber(n: number | null | undefined): string {
  return (n ?? 0).toLocaleString();
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(iso);
}

export function priorityBadge(
  priority: string,
): { label: string; variant: "default" | "secondary" | "destructive" | "outline" } {
  switch (priority) {
    case "critical":
      return { label: "Critical", variant: "destructive" };
    case "high":
      return { label: "High", variant: "default" };
    case "medium":
      return { label: "Medium", variant: "secondary" };
    default:
      return { label: "Low", variant: "outline" };
  }
}
