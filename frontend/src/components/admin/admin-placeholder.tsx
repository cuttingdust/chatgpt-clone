import { AdminPageHeader } from "@/components/admin/admin-shell";

export default function AdminPlaceholderPage({
  title,
  phase,
}: {
  title: string;
  phase: string;
}) {
  return (
    <>
      <AdminPageHeader title={title} description={`${phase} — 后端 API 接入后将在此展示数据。`} />
      <div
        className="rounded-lg border border-dashed bg-muted/20 px-6 py-12 text-center"
        data-testid="admin-placeholder"
      >
        <p className="text-sm text-muted-foreground">功能开发中，敬请期待。</p>
      </div>
    </>
  );
}
