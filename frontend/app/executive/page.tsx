import { Sidebar } from "@/components/layout/Sidebar";
import { ExecutiveSummaryPage } from "@/components/pages/ExecutiveSummaryPage";

export default function Executive() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <ExecutiveSummaryPage />
      </main>
    </div>
  );
}
