import { Sidebar } from "@/components/layout/Sidebar";
import { EvidenceExplorerPage } from "@/components/pages/EvidenceExplorerPage";

export default function EvidencePage() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <EvidenceExplorerPage />
      </main>
    </div>
  );
}
