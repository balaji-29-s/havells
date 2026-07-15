import { Sidebar } from "@/components/layout/Sidebar";
import { SystemHealthPage } from "@/components/pages/SystemHealthPage";

export default function HealthPage() {
  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <SystemHealthPage />
      </main>
    </div>
  );
}
